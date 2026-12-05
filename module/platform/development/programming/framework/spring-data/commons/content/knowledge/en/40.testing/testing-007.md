# Testing Offset/Keyset Scrolling with Duplicate or Null Values

## 1. The Test Goal Is Completeness Across the Entire Window Chain

In the **Testing** chapter of **SPRING_DATA_COMMONS**, scrolling must be tested as a chain of consecutive queries, not merely as a single fetch of a few records. Abstractions such as `Window` and `ScrollPosition` express the traversal process, while support, query generation, and null handling still depend on the concrete module and store.

A single call returning three right items does not prove that the overall process:

- Does not drop records at the boundary between two windows.
- Does not return the same record twice.
- Properly distinguishes records sharing the same sort value.
- Handles nulls according to the chosen policy.
- Stops accurately when data is exhausted.

Two common risks are sorting that does not establish a total order and cursors lacking enough information to determine the continuation point.

~~~text
Purposeful fixture
  → First window
    → position of the last element
      → Next window
        → ...
          → Compare all IDs against an independent expected result
~~~

This lesson uses a static dataset as the baseline first, then extends to nulls and data changing between calls.

## 2. Distinguish Offset from Keyset

### Offset Identifies Position by the Number of Elements Passed

Offset scrolling continues by position within the sorted result set. The store may need to scan or skip data before the offset; actual cost depends on the engine, indexes, and execution plan.

With a static result set under a stable order:

~~~text
[101, 102, 103] [104, 105, 106] [107, 108]
       window 1       window 2    window 3
~~~

After the first window, the application takes the position of the last item to start the next window.

### Keyset Identifies Position by Sort Key Values

Keyset scrolling uses the sort values at the visited position to form a continuation condition. With ordering `score ASC, id ASC`, the continuation point can be understood as the pair:

~~~text
(score = 10, id = 103)
~~~

If all values are non-null and ordering is ascending, the logical continuation condition is:

~~~sql
score > 10
or (score = 10 and id > 103)
~~~

This is an illustration of comparison logic, not SQL that every module is required to emit.

If the cursor only carried `score = 10`, the condition `score > 10` would drop the remaining records with `score = 10`. Changing it to `score >= 10` could re-return already visited data.

## 3. Duplicate Values Need a Unique Tie-Breaker Key

Suppose we sort only by `score`:

| ID | Score |
| --- | --- |
| 101 | 10 |
| 102 | 10 |
| 103 | 10 |
| 104 | 10 |
| 105 | 20 |

The first four records share the same score. With window size 3, the duplicate group straddles the window boundary, making it well suited to expose continuation bugs.

Use the ordering:

~~~text
score ASC, id ASC
~~~

A unique ID differentiates items sharing the same score. With an unchanging dataset, every item has a deterministic position in this ordering.

Some modules have mechanisms that automatically append an identifier key for keyset scrolling under their own contract. When writing tests, know the effective sort and consider declaring ID explicitly so expectations stay readable. Do not treat one module's implicit behavior as a guarantee across all stores.

### Offset Also Needs Stable Ordering

Offset does not escape duplicate-sort issues. When a database is free to reorder rows sharing the same score between queries, offset can slice groups inconsistently.

Therefore, for both strategies, verify:

1. There is an explicit sort.
2. The sort uniquely orders the results being traversed.
3. Subsequent calls keep the same filter, sort, and data interpretation.
4. Projections return enough data to extract the position when using keyset.

## 4. Exclusive Semantics of `ScrollPosition`

`ScrollPosition` represents a point already passed; continuation is **exclusive**, meaning the item at that point is not fetched again.

The following two offset starting positions are not equivalent:

~~~java
ScrollPosition initial = ScrollPosition.offset();
ScrollPosition afterFirst = ScrollPosition.offset(0L);
~~~

- `offset()` represents the initial position, skipping no elements yet.
- `offset(0L)` represents the position after the element at index 0, so the first element is not returned.

With sorted IDs from 101 to 108 and window size 3:

| Input position | Expected window |
| --- | --- |
| `offset()` | 101, 102, 103 |
| `offset(0L)` | 102, 103, 104 |

When continuing, the approach least prone to manual calculation errors is:

~~~java
ScrollPosition nextPosition = window.positionAt(window.size() - 1);
~~~

Only call `positionAt` when the window contains elements. Do not take the position at index 0 to advance past an entire window unless you specifically intend to skip only the first element of that window.

Do not reconstruct a keyset cursor from only a single duplicate property, and do not replace the position provided by the window with a manually computed page number.

## 5. Baseline Fixture: Duplicate Group Larger Than the Window

Choose window size 3 and the following data:

| ID | Dataset | Score |
| --- | --- | --- |
| 101 | duplicate-case | 10 |
| 102 | duplicate-case | 10 |
| 103 | duplicate-case | 10 |
| 104 | duplicate-case | 10 |
| 105 | duplicate-case | 20 |
| 106 | duplicate-case | 20 |
| 107 | duplicate-case | 20 |
| 108 | duplicate-case | 30 |

Expectation independent of the repository under test:

~~~text
Window 1: [101, 102, 103]
Window 2: [104, 105, 106]
Window 3: [107, 108]

All: [101, 102, 103, 104, 105, 106, 107, 108]
~~~

This fixture exposes:

- Dropping ID 104 if keyset continues only with `score > 10`.
- Repeating IDs 101–103 if using a condition that fails to exclude the visited point.
- Off-by-one offset errors.
- Stopping prematurely when a window is smaller than the requested size.
- Assuming all records with the same score fit inside a single window.

Write fixtures in an order different from the query order so tests do not accidentally rely on insertion order. The oracle remains the ID list derived from requirements, not the output of the query under test itself.

## 6. Sample Repository and Store Scope

The snippets use Java 17, JUnit Jupiter, AssertJ, and a module supporting `Window` and `ScrollPosition`. The example can be implemented using a suitable JPA repository, though not every module or every query form supports scrolling identically.

Assume domain `ScrollItem` has:

~~~text
id: Long, unique and non-null
dataset: String, non-null
score: Integer, nullable
~~~

In a JPA variant, the domain class must be mapped as an entity with a suitable constructor and a schema supporting those fields. IDs in the fixture are application-assigned so test expectations are deterministic; this is not a general requirement of scrolling.

~~~java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.CrudRepository;

public interface ScrollItemRepository
        extends CrudRepository<ScrollItem, Long> {

    Window<ScrollItem> findFirst3ByDatasetOrderByScoreAscIdAsc(
            String dataset,
            ScrollPosition position);

    Window<ScrollItem> findFirst3ByDatasetAndScoreIsNotNullOrderByScoreAscIdAsc(
            String dataset,
            ScrollPosition position);

    Window<ScrollItem> findFirst3ByDatasetAndScoreIsNullOrderByIdAsc(
            String dataset,
            ScrollPosition position);
}
~~~

The three methods serve three purposes:

1. Traverse the combined set, suitable for checking offset and non-null data.
2. Traverse the subset with non-null scores ordered by `score`, `id`.
3. Traverse only the null-score subset while **sorting solely by non-null `id`**.

The third method does not require the cursor to carry a null `score`. `score` is a filter condition, not a sort component of that query.

Before applying this, verify that the module supports the chosen method form, keywords, and scrolling strategy. An interface compiling does not prove the real implementation supports every declaration.

## 7. Window Collector Must Have a Termination Guard

The helper below is meant for integration tests using a real repository and a domain with `getId()`. It records both window boundaries and the flattened ID list.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

record ScrollTrace(
        List<List<Long>> windows,
        List<Long> ids) {
}

static ScrollTrace collectWindows(
        Function<ScrollPosition, Window<ScrollItem>> fetch,
        ScrollPosition initialPosition) {

    List<List<Long>> windows = new ArrayList<>();
    List<Long> ids = new ArrayList<>();
    ScrollPosition position = initialPosition;

    // Limit suited to the small fixture in this lesson.
    for (int step = 0; step < 20; step++) {
        Window<ScrollItem> window = fetch.apply(position);

        if (window.isEmpty()) {
            if (window.hasNext()) {
                throw new AssertionError(
                        "Empty window still reports hasNext");
            }
            return new ScrollTrace(windows, ids);
        }

        List<Long> currentIds = window.getContent().stream()
                .map(ScrollItem::getId)
                .toList();

        windows.add(currentIds);
        ids.addAll(currentIds);

        if (!window.hasNext()) {
            return new ScrollTrace(windows, ids);
        }

        position = window.positionAt(window.size() - 1);
    }

    throw new AssertionError(
            "Window limit exceeded: cursor may not be advancing");
}
~~~

The helper uses `hasNext` and `positionAt` from the window instead of guessing positions from the collected list length.

The loop limit prevents a broken cursor from hanging the test suite indefinitely. On a larger fixture, choose a limit matching the test dataset. Never treat hitting the loop limit as a successful termination.

When diagnosing failures, log the call count, input position, and first/last IDs of each window. Do not log only the final total element count.

## 8. Test the Same Fixture with Both Strategies

The test snippets below assume the injected repository is a real bean and fixtures have been written and are visible to queries. With JPA, manage test flushing, persistence context, and transactions appropriately; do not replace the repository with a mock.

### Offset with Duplicate Values

~~~java
@Test
void offsetVisitsEveryDuplicateScoreRowOnce() {
    ScrollTrace trace = collectWindows(
            position ->
                    repository.findFirst3ByDatasetOrderByScoreAscIdAsc(
                            "duplicate-case", position),
            ScrollPosition.offset());

    assertThat(trace.windows()).containsExactly(
            List.of(101L, 102L, 103L),
            List.of(104L, 105L, 106L),
            List.of(107L, 108L));

    assertThat(trace.ids()).containsExactly(
            101L, 102L, 103L, 104L,
            105L, 106L, 107L, 108L);
}
~~~

### Keyset with the Same Duplicate Values

~~~java
@Test
void keysetVisitsEveryDuplicateScoreRowOnce() {
    ScrollTrace trace = collectWindows(
            position ->
                    repository.findFirst3ByDatasetOrderByScoreAscIdAsc(
                            "duplicate-case", position),
            ScrollPosition.keyset());

    assertThat(trace.windows()).containsExactly(
            List.of(101L, 102L, 103L),
            List.of(104L, 105L, 106L),
            List.of(107L, 108L));

    assertThat(trace.ids()).containsExactly(
            101L, 102L, 103L, 104L,
            105L, 106L, 107L, 108L);
}
~~~

Asserting the full list simultaneously checks order, count, omissions, and duplicates. Asserting only total size 8 is insufficient: one missing ID plus one duplicated ID still produces 8 items.

Both tests must be checked against an independent oracle. Comparing offset results only against keyset results can miss cases where both implementations are wrong.

### Testing the Initial Position

~~~java
@Test
void explicitOffsetZeroSkipsTheFirstRow() {
    Window<ScrollItem> initial =
            repository.findFirst3ByDatasetOrderByScoreAscIdAsc(
                    "duplicate-case", ScrollPosition.offset());

    Window<ScrollItem> afterIndexZero =
            repository.findFirst3ByDatasetOrderByScoreAscIdAsc(
                    "duplicate-case", ScrollPosition.offset(0L));

    assertThat(initial.getContent())
            .extracting(ScrollItem::getId)
            .containsExactly(101L, 102L, 103L);

    assertThat(afterIndexZero.getContent())
            .extracting(ScrollItem::getId)
            .containsExactly(102L, 103L, 104L);
}
~~~

This test isolates an off-by-one bug often masked by multi-window loops.

## 9. Nulls Create Two Distinct Problems

### Where Nulls Are Ordered

With `score ASC`, the placement of nulls depends on the query, store, and configuration. Do not assume every database or document store places nulls at the same end.

Hints such as `nullsFirst` or `nullsLast` in sorting APIs may be suggestions that a module/store does not support or apply as desired. If null ordering is part of the product contract, implement and test it against the real environment.

### Keyset Continuation Condition

Keyset filtering needs sort keys with values suitable for comparison and cursor extraction. Do not assume a nullable sort property can be continued safely like a normal value.

In SQL, for example:

~~~sql
score > null
score = null
~~~

is not equivalent to comparing a concrete value. Consequently, adding ID to the sort does not by itself resolve comparing a null score.

Depending on the mechanism in use, a module might reject it, fail to extract a keyset, or return unexpected results. Do not write a blanket assertion that every store must throw the same exception type at the same moment.

**With keyset, a safe policy ensures sort-key values in the traversed set are non-null, or uses a null-handling mechanism explicitly supported by the module.**

## 10. Testing Offset on a Fixture Containing Nulls

Add two rows:

| ID | Dataset | Score |
| --- | --- | --- |
| 109 | duplicate-case | null |
| 110 | duplicate-case | null |

With offset, you can verify completeness without yet imposing a cross-store null ordering:

~~~java
@Test
void offsetDoesNotLoseRowsWhenScoresContainNull() {
    ScrollTrace trace = collectWindows(
            position ->
                    repository.findFirst3ByDatasetOrderByScoreAscIdAsc(
                            "duplicate-case", position),
            ScrollPosition.offset());

    assertThat(trace.ids()).containsExactlyInAnyOrder(
            101L, 102L, 103L, 104L, 105L,
            106L, 107L, 108L, 109L, 110L);
}
~~~

This assertion proves the right set of IDs and right occurrence counts in the static fixture. It **does not yet prove a null-first or null-last policy**.

If the application specifies null-last, use a query or traversal plan that actually enforces that policy and add an exact-order assertion. Do not adjust the oracle to match whatever order the database happens to return and call it the product contract.

ID must still break ties within rows sharing the same score, including the null group if the store applies that ordering. Include more than one null row so tie-breaking inside the tied group is not skipped.

## 11. Keyset Policy with Nulls: Split into Two Phases

One option at the application layer is:

~~~text
Phase 1: score IS NOT NULL, sort score ASC, id ASC.
Phase 2: score IS NULL, sort id ASC.
Combined result: phase 1 then phase 2.
~~~

This policy expresses null-last through phase order. In phase 2, the cursor only needs the non-null `id` key; null `score` is never used as a keyset component.

This is an application orchestration design, not a capability that `Window` adds automatically.

~~~java
@Test
void keysetCanVisitNullRowsThroughAnIdSortedSecondPhase() {
    ScrollTrace nonNullPart = collectWindows(
            position ->
                    repository
                            .findFirst3ByDatasetAndScoreIsNotNullOrderByScoreAscIdAsc(
                                    "duplicate-case", position),
            ScrollPosition.keyset());

    ScrollTrace nullPart = collectWindows(
            position ->
                    repository.findFirst3ByDatasetAndScoreIsNullOrderByIdAsc(
                            "duplicate-case", position),
            ScrollPosition.keyset());

    List<Long> combined = new ArrayList<>(nonNullPart.ids());
    combined.addAll(nullPart.ids());

    assertThat(combined).containsExactly(
            101L, 102L, 103L, 104L, 105L,
            106L, 107L, 108L, 109L, 110L);
}
~~~

Additional cases to include:

- No null rows: phase 2 is empty.
- All scores null: phase 1 is empty, phase 2 still traverses everything.
- More null rows than the window size.
- Null group has the exact count of the window size.
- Continuation right at the phase-transition point.

If the API returns a cursor to clients, the application-level cursor must record **which phase it is in**, along with the corresponding position and query context. A phase 1 cursor must not be fed directly into the phase 2 query.

When comparing offset against keyset under the same null-last policy, you can apply the same two phases to both strategies. Do not compare a two-phase ordering against an offset query using a different default null rule and conclude keyset is broken.

### Another Option: Normalized Non-Null Sort Keys

You can design stable sort fields such as:

~~~text
scoreGroup: 0 for non-null score, 1 for null score.
sortScore: actual score value, or a conventional value when score is null.
id: unique tie-breaker key.

Sort: scoreGroup ASC, sortScore ASC, id ASC.
~~~

Every keyset component must have a non-null value and appropriate mapping. Ensure normalized fields stay consistent when writing/updating data.

Do not simply replace null with a sentinel value and ignore the possibility of that sentinel colliding with a real business value. The grouping component preserves the distinction between “no score” and an actual score equal to the sentinel value.

If normalizing via a query expression or projection, also verify the module supports scrolling and keyset extraction for that result shape. Do not assume every custom query supports it.

## 12. Projections Must Include Enough Data to Build the Position

With keyset sorting by `score` and `id`, results must supply the values the infrastructure needs to extract the position.

A projection containing only a label may be able to read data yet lack what is needed to continue by sort keys. How failures manifest depends on the module and projection type.

Tests should execute the full flow:

~~~text
Invoke query → Read window content → Get positionAt → Invoke next window.
~~~

If a test only asserts that the first window contains data, it can miss errors that arise when extracting or using the position.

Keep sort-key data types consistent. Manually encoding cursors into strings in a way that loses timestamp precision, decimal precision, or ID types can introduce boundary errors even when the initial query is right.

## 13. Minimum Test Case Matrix

With window size 3:

| Data | What to verify |
| --- | --- |
| 0 elements | Empty window; do not attempt to read the position of the last element |
| 1 or 2 elements | Partially filled final window is still collected |
| Exactly 3 elements | Does not skip a window or rely on an unnecessary empty call |
| 4 elements | Continues accurately after the first window |
| 6 elements | Case where count is divisible by window size |
| 7 or 8 elements | Stops accurately after the remainder |
| All scores identical | ID orders the entire chain |
| Duplicate group crossing boundary | Remainder of the group is neither dropped nor repeated |
| One or more null scores | Follows the declared null policy |
| All scores null | Exclusion policy or separate phase works properly |
| Descending sort | Continuation condition goes the right direction; does not reuse ASC assumptions |
| Projection with sort keys | Position extraction and continuation succeed |

Do not reuse every ascending-sort assertion for descending sorts. For example, continuation comparison signs reverse; with mixed sorts, each component must be interpreted in its respective direction.

If the module supports backward scrolling, test the backward contract separately. Do not infer that reversing a list on the client is equivalent to backward keyset scrolling.

## 14. Separate Static Data from Mutating Data

The baseline tests above assume the result set does not change between calls. When data changes, offset and keyset behave differently and do not automatically provide a shared snapshot across the traversal session.

### Insert Before the Visited Position

Items 101, 102, 103 have already been read; then a new row arrives ordered before them.

- Offset can shift positions and re-return an already-read row.
- Keyset continues past 103's key pair, avoiding that offset shift when the relevant rows' sort keys have not changed.
- The new row positioned ahead of the cursor may not appear in the remainder of the keyset session.

### Delete Before the Visited Position

Items 101, 102, 103 have already been read; then 101 is deleted and the change becomes visible to the next query.

- Offset can skip an unread row as positions shift up.
- Keyset based on continuation key values does not shift by the deleted row count in the same way.

### Update Sort Key or Null Status

If a row's score changes, the row can move from before the cursor to after it, or vice versa. With a two-phase design, toggling score between null and non-null can also move the row between phases.

Keyset does not automatically guarantee zero omissions or zero duplicates in all such scenarios. If the product needs a consistent snapshot, design snapshots, data versions, immutable sort keys, or another mechanism suited to the store.

Concurrent mutation tests must specify clearly:

- When the mutating operation committed.
- Whether the subsequent query can see that commit.
- Whether test isolation and transactions hide the change.
- Whether the product contract is traversing a snapshot or traversing live-changing data.

Do not set expectations contradicting the chosen contract and then treat every difference as a scrolling bug.

## 15. Environment and Failure Diagnosis

A mock repository only returns a pre-built `Window`; it does not verify continuation queries, null handling, or real keyset extraction. Run core cases against a real repository and properly configured store.

If production depends on specific collation, data types, or null ordering, the test environment must be representative enough to catch those differences.

| Symptom | Cause to check |
| --- | --- |
| Rest of duplicate-score group missing | Cursor missing tie-breaker key or wrong continuation condition |
| First element always skipped | Using `offset(0L)` instead of initial position |
| Repeat at start of next window | Wrong position reuse or non-exclusive comparison |
| Fails only when calling `positionAt` | Missing sort key in projection or unable to extract values |
| Fails only when nulls appear | Nullable keyset key or unimplemented null policy |
| Total count matches but wrong IDs | Assertions only check counts without checking identity |
| Flaky pass/fail tests | Missing total order, shared data, or concurrent mutations |
| Loop never terminates | Cursor not advancing or helper ignoring termination signal |

Fixtures must be isolated, scoped clearly by dataset, and cleaned up via a store-appropriate mechanism. With fixed IDs like in the example, do not run tests writing the same IDs into a shared database in conflicting ways.

Do not generalize a JPA test's rollback into a cleanup mechanism for every document, graph, or reactive store.

## 16. Practice Exercises

1. Build a fixture with a score-10 group of at least four rows and window size 3.
2. Run offset and keyset, comparing each window and the full ID list against an independent oracle.
3. Distinguish `offset()` from `offset(0L)` with a dedicated test.
4. Add multiple null rows and choose a policy: exclude from traversal, split into phases, or normalize keys.
5. Test that policy when all scores are null.
6. If using a projection, continue across at least two windows instead of reading only the first window.
7. Simulate an insert, delete, or score change between two reads and describe the behavior under your chosen consistency contract.

A valuable scrolling test suite must prove traversal across window boundaries. Duplicates require a tie-breaker key; nulls require an explicit policy; changing data requires a consistency contract suited to the store.
