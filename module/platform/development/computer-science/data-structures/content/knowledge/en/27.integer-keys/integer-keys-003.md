# Sparse Sets and Bidirectional Mapping Between Elements and Positions

A **sparse set** stores a subset of a known integer key universe using two inversely linked arrays: a **dense** array holding active elements at the front of the array, and a **sparse** array mapping each key in the universe to its position in `dense`. By cross-checking the `sparse` position against the `dense` element, membership is verified accurately in O(1). On deletion, the last element of `dense` is moved into the vacated slot and the mapping is updated, so insertion, deletion, and lookup are all O(1) in the direct-access array model.

This lesson belongs to the **Integer Keys** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will construct a sparse set from a finite key universe, explain the bidirectional mapping and the invariants of the two arrays, prove why cross-checking prevents false positives, trace deletion via swap-with-last, and implement `SparseSet` in Python. The final part compares sparse sets with hash sets/dicts, analyzes memory in terms of universe size U and current element count N, and covers limitations regarding key universes and position stability.

## 1. Problem: Subset of an Integer Universe

Suppose a system manages integer IDs from 0 to 999,999, yet at any given moment only a few thousand IDs are active. We need to:

- Check whether an ID currently belongs to the set.
- Add an ID if it is not already present.
- Remove an ID if it is present.
- Find the ID's position in a compact dense array.
- Retrieve the element located at a given position.

A hash set handles membership operations, but a sparse set additionally provides direct mapping between a key and its position in a dense array. This structure is particularly useful when keys are integers from a finite universe and fast operations over a subset of that universe are needed.

Let:

- U be the number of possible keys in the universe.
- N be the number of keys currently in the set, with 0 <= N <= U.

For example, the universe [0, 9] has U = 10, while the set currently holding {2, 5, 8} has N = 3.

## 2. Two Arrays Forming a Sparse Set

A sparse set uses two arrays:

- **dense:** stores active elements in the set at positions 0 through N-1.
- **sparse:** for each key in the universe, stores the candidate position of that key in `dense`.

~~~text
Active set: {2, 5, 8}

dense:
index:  0  1  2
value:  2  5  8

sparse:
key:    0  1  2  3  4  5  6  7  8  9
value:  -  -  0  -  -  1  -  -  2  -

N = 3
~~~

Here `sparse[2] = 0`, `sparse[5] = 1`, and `sparse[8] = 2`. The dash `-` represents a position without a valid mapping yet.

Bidirectional mapping:

- From element to position: `sparse[key]`.
- From position to element: `dense[index]`.

The two arrays do not redundantly store two copies of the same relation: `dense` stores the list of active elements, while `sparse` provides a direct lookup path from the key universe.

## 3. Core Invariants

A sparse set maintains the invariants:

1. 0 <= N <= U.
2. Active elements lie contiguously in `dense[0:N]`.
3. All elements in `dense[0:N]` are unique.
4. For every position i in [0,N), if x = `dense[i]` then `sparse[x] = i`.
5. A key x belongs to the set if and only if position `i = sparse[x]` lies in [0,N) and `dense[i] == x`.

The final condition is the crucial check:

\[
contains(x)\iff
0\le sparse[x]<N
\land dense[sparse[x]]=x.
\]

Checking only `sparse[x] < N` is insufficient, because `sparse[x]` might hold an old value left over after x was deleted. The reverse comparison `dense[sparse[x]] == x` confirms that that position currently holds key x itself.

## 4. Why Is Cross-Checking Necessary?

Suppose `sparse` is initialized to -1. After adding 2, 5, 8:

~~~text
dense  = [2, 5, 8]
sparse = [-1, -1, 0, -1, -1, 1, -1, -1, 2, -1]
N = 3
~~~

If key 6 was never added, `sparse[6]` is still -1, so the check fails.

However, after deleting an element, a `sparse` slot may retain an old position. Therefore, the sparse set does not rely solely on the value in `sparse`; it checks:

1. The position is non-negative.
2. The position is less than N.
3. `dense` at that position equals the queried key.

Thanks to the third condition, a stale mapping can never cause a deleted key to be falsely reported as present.

## 5. Membership in O(1)

For a zero-based key universe, testing x:

~~~python
index = sparse[x]
present = 0 <= index < size and dense[index] == x
~~~

This performs only a fixed number of array accesses and comparisons, independent of N. This is exact membership, not probabilistic like a Bloom filter.

If keys belong to [L,H] instead of [0,U), convert the key into a slot:

\[
slot(x)=x-L,\qquad U=H-L+1.
\]

Then use `sparse[slot(x)]` to look up the position. Elements inside `dense` still store the original key x, keeping cross-checking straightforward.

## 6. Adding an Element

To add x:

1. Check whether x is already present.
2. If already present, leave the structure unchanged.
3. If not present, set the new position to N.
4. Write `dense[N] = x`.
5. Write `sparse[x] = N`.
6. Increment N by 1.

~~~text
Before:
dense = [2, 5, 8]
N = 3

Add 6:
dense[3] = 6
sparse[6] = 3
N = 4

After:
dense = [2, 5, 8, 6]
~~~

No existing elements need to be shifted. Checking membership before inserting keeps addition O(1) and prevents duplicate elements.

## 7. Deleting via Swap-With-Last

Removing an element from the middle of `dense` by shifting all subsequent elements would take O(N). A sparse set uses the **swap-with-last** trick:

1. Find the position i of x using `sparse[x]`.
2. Take the last element `y = dense[N-1]`.
3. Write y into `dense[i]`.
4. Update `sparse[y] = i`.
5. Decrement N by 1.

~~~text
Before:
index:  0  1  2  3
dense:  2  5  8  6
             ^
             remove 5 at i = 1

Move last element 6 to position 1:
dense:  2  6  8  6
sparse[6] = 1
N = 3

Active region:
dense[0:3] = [2, 6, 8]
~~~

Element 6 still appears in the old final slot in the illustration, but that slot lies outside the active region after N decreases. There is no need to clear or reset the `sparse` slot of key 5; cross-checking will detect that the old mapping is no longer valid.

## 8. Why Does Deletion Remain O(1)?

Deletion performs only:

- One lookup of `sparse[x]`.
- One read of the last element `dense[N-1]`.
- One write into `dense[i]`.
- One update to `sparse[y]`.
- One decrement of N.

The number of operations does not depend on the number of elements in the set. Hence deletion is O(1) with direct-access arrays.

Deleting the last element also works properly:

- When i = N-1, y is x itself.
- Writing x back to its old position changes nothing.
- Decrementing N moves that position outside the active region.
- `sparse[x]` may still be N-1, but the new N equals N-1, so the check `index < N` fails.

## 9. Bidirectional Mapping: Element ↔ Position

A sparse set provides two operations:

- `position_of(x)`: returns the position of x in `dense` if x is currently present.
- `element_at(i)`: returns the element at position i if i is within the active region.

~~~text
Element -- sparse --> position -- dense --> element

        sparse[8] = 2
8 ------------------------> 2
                              |
                              | dense[2]
                              v
                              8
~~~

This mapping is very useful for algorithms that maintain a set of active elements while also accessing them by position. However, positions are not stable: deleting an element can move the last element into the newly freed slot.

If another component stores `dense` positions long-term, it must be updated whenever a deletion causes a swap. A sparse set does not guarantee stable indices like IDs.

## 10. Key Universes Not Starting at 0

Many problems use negative integer keys, keys starting at a large number, or codes with a bounded interval:

- Sensor IDs from 100,000 to 199,999.
- Internal IDs from -500 to 499.
- Grid cells encoded as integers in a known range.

Let L be the smallest key. Slot of key x:

\[
slot=x-L.
\]

For example, the universe [-5, 4] has U = 10:

| Key x | Slot x - L |
| ---: | ---: |
| -5 | 0 |
| -2 | 3 |
| 0 | 5 |
| 4 | 9 |

Check `0 <= slot < U` before accessing `sparse`. Never use a negative key directly as a Python index, since negative indices access from the end of the array.

## 11. Implementing SparseSet in Python

The class below accepts an integer key universe `[min_key, min_key + universe_size - 1]`. The `sparse` array has U slots; `dense` holds only the N active elements. The `contains` method returns `False` for out-of-universe keys, whereas `add` raises an error to avoid silently ignoring invalid data.

~~~python
class SparseSet:
    def __init__(self, universe_size, min_key=0):
        if type(universe_size) is not int or universe_size <= 0:
            raise ValueError("universe_size must be a positive integer")
        if type(min_key) is not int:
            raise TypeError("min_key must be an integer")

        self.universe_size = universe_size
        self.min_key = min_key
        self.max_key = min_key + universe_size - 1

        # sparse[slot] is the candidate position of the key in dense.
        self.sparse = [-1] * universe_size

        # Only dense[0:len(dense)] holds active elements.
        self.dense = []

    def __len__(self):
        return len(self.dense)

    def _slot(self, key):
        if type(key) is not int:
            raise TypeError("Key must be an integer")

        slot = key - self.min_key
        if not 0 <= slot < self.universe_size:
            raise ValueError("Key is outside the declared universe")
        return slot

    def contains(self, key):
        if type(key) is not int:
            return False

        slot = key - self.min_key
        if not 0 <= slot < self.universe_size:
            return False

        index = self.sparse[slot]
        return (
            0 <= index < len(self.dense)
            and self.dense[index] == key
        )

    def add(self, key):
        slot = self._slot(key)
        if self.contains(key):
            return False

        index = len(self.dense)
        self.dense.append(key)
        self.sparse[slot] = index
        return True

    def remove(self, key):
        if not self.contains(key):
            return False

        slot = key - self.min_key
        index = self.sparse[slot]
        last_key = self.dense[-1]

        # Move the last element into the vacated slot.
        self.dense[index] = last_key
        self.sparse[last_key - self.min_key] = index

        # The sparse slot of the removed key is left stale.
        # contains() cross-checks so a stale entry causes no false positive.
        self.dense.pop()
        return True

    def position_of(self, key):
        if not self.contains(key):
            return None
        return self.sparse[key - self.min_key]

    def element_at(self, index):
        if type(index) is not int or not 0 <= index < len(self.dense):
            raise IndexError("Position is outside the active dense region")
        return self.dense[index]

    def __contains__(self, key):
        return self.contains(key)

    def __iter__(self):
        return iter(self.dense)


items = SparseSet(universe_size=10, min_key=100)
assert items.add(102)
assert items.add(105)
assert items.add(109)
assert not items.add(105)  # Do not add duplicates.

assert items.contains(105)
assert items.position_of(109) == 2
assert items.element_at(1) == 105

assert items.remove(105)
assert not items.contains(105)
assert items.contains(109)
assert items.position_of(109) == 1
assert items.element_at(1) == 109

assert not items.remove(105)
assert not items.contains(999)  # Outside universe.
~~~

The `remove` method does not need to set `sparse[slot] = -1`. The old value can remain there, as it cannot pass the `dense[index] == key` check within the active region.

## 12. Checking Invariants After Operations

During development, you can write an invariant-checking helper to catch reverse-mapping bugs:

~~~python
def assert_sparse_set_invariants(sparse_set):
    dense = sparse_set.dense
    sparse = sparse_set.sparse

    assert len(dense) <= sparse_set.universe_size
    assert len(set(dense)) == len(dense)

    for index, key in enumerate(dense):
        slot = key - sparse_set.min_key
        assert 0 <= slot < sparse_set.universe_size
        assert sparse[slot] == index
        assert sparse_set.contains(key)


assert_sparse_set_invariants(items)
~~~

This check takes O(N) because it iterates over `dense` and builds a temporary set, so use it only in tests/debugging, not after every operation on a performance-critical path.

## 13. Proof of Correctness

We prove correctness by induction over the sequence of operations.

**Initial state:** `dense` is empty, N = 0. No index satisfies 0 <= index < N, so every key is considered absent. All invariants hold.

**After add(x):**

- If x is already present, the structure is unchanged.
- If x is absent, write x to `dense[N]`, write `sparse[x] = N`, and increment N.
- All existing elements retain their positions and mappings.
- The new element has a valid bidirectional mapping.
- Since x did not duplicate any existing element, `dense` remains unique.

**After remove(x):**

- If x is absent, the structure is unchanged.
- If x is present at position i, take the last element y.
- Write y into `dense[i]` and update `sparse[y] = i`.
- Decrement N, removing the old final slot from the active region.
- Every element other than y keeps its position; y receives its valid new mapping.
- The old mapping of x is invalidated: if i was the last position, the old index is now outside the active region; if i was not last, `dense[i]` now holds y ≠ x.

Thus, after every operation, the invariants continue to hold. Cross-checking accepts every present element and rejects every absent element.

## 14. Time Complexity

Let U be the key universe size and N be the current number of elements:

| Operation | Complexity |
| --- | --- |
| Initialize sparse array | O(U) |
| contains(x) | O(1) |
| add(x) | O(1) |
| remove(x) | O(1) |
| position_of(x) | O(1) |
| element_at(i) | O(1) |
| Iterate entire set | O(N) |
| Check all invariants | O(U + N) in the checker above |

The core operations use a fixed number of array accesses. In Python, `list.append` is amortized O(1); `pop()` at the end is O(1).

## 15. Space Complexity and the Meaning of "Sparse"

A sparse set uses:

- A `sparse` array of U slots to map every key in the universe.
- A `dense` array of N active elements (plus runtime spare capacity of the list).

Therefore, memory is **O(U + N)**; since N <= U, this can be written as O(U) in terms of the key universe. This structure makes operations fast and keeps `dense` compact relative to active elements, yet the `sparse` array still scales with the entire universe.

The word "sparse" refers to storing only active elements in `dense`, not that every sparse-set variant uses only O(N) space. If U is huge and N is tiny, a U-slot `sparse` array can consume too much memory.

Examples:

| Universe U | Element Count N | Notes |
| ---: | ---: | --- |
| 10,000 | 100 | Sparse set can be suitable |
| 1,000,000 | 5,000 | Can be suitable if the sparse array is acceptable |
| 10^12 | 1,000 | A direct sparse array is infeasible |

For huge universes, consider a hash set/dict, block-paged sparse arrays, or coordinate compression if the key set is known beforehand.

## 16. Sparse Set vs. Hash Set and Dict

| Criterion | Sparse Set | Hash Set | Dict |
| --- | --- | --- | --- |
| Key domain | Integers in a known finite universe | General hashable keys | General hashable keys |
| Membership | O(1) worst-case under array model | O(1) expected | O(1) expected |
| Add/remove | O(1) | O(1) expected | O(1) expected |
| Element → dense position mapping | Direct via sparse | Not built-in | Can be stored manually |
| Position → element mapping | Direct via dense | Not built-in | Requires auxiliary structure |
| Element order | Unstable after deletion | Not dense-index ordered | Preserves insertion order in modern Python |
| Memory | O(U + N) | O(N) expected | O(N) expected |
| Out-of-universe keys | Not directly supported | Supported if hashable | Supported if hashable |

A sparse set is useful when U fits comfortably in memory and very fast bidirectional mapping is needed. Hash sets/dicts are better suited when keys come from a wide, genuinely sparse universe or are not integers in a contiguous interval.

## 17. Dense Positions Are Not Stable IDs

After deletion, the last element can be moved into the deleted position. For example:

~~~text
Before: dense = [10, 20, 30, 40]
Delete 20:
After:  dense = [10, 40, 30]

The position of 40 changes from 3 to 1.
~~~

Therefore:

- Use `position_of(x)` to get the current position.
- Do not cache old positions across multiple deletions/insertions without updating them.
- If elements need stable IDs, use a separate ID and map the ID to data/positions.
- If insertion order must be preserved, a basic sparse set is unsuitable because swap-with-last breaks ordering.

## 18. Practical Applications

Sparse sets are often useful in problems with finite index universes:

- **Entity-component systems (ECS):** store entities possessing a component; the dense array iterates fast, while the sparse array maps entity IDs to positions.
- **Graphs with contiguous vertex numbering:** store active vertices or visited vertices in vertex range V.
- **Search algorithms:** manage open/discovered state sets when state codes are integers in a finite universe.
- **Games and simulations:** manage active object IDs within a bounded ID space.
- **Marked element sets:** fast add/remove/check without reinitializing or clearing an entire flag array every iteration.

When the universe is large yet each round touches few elements, a variant using timestamps or paging can save reset/initialization costs; choose the right structure for the workload.

## 19. Common Mistakes and How to Verify

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Checking only `sparse[x] < N` | Stale index may falsely match a deleted element | Also check `dense[index] == x` and `index >= 0` |
| Deleting by shifting `dense` | Each deletion takes O(N) | Use swap-with-last |
| Forgetting to update `sparse` of the moved element | Bidirectional mapping breaks | Assign `sparse[last_key] = removed_index` |
| Forgetting to decrement N after deletion | Old final slot stays treated as active | Decrement size exactly once |
| Using negative keys directly as indices | Python accesses from the end of the array | Use offset `key - min_key` |
| Choosing too large a universe U | `sparse` array consumes unreasonable memory | Use hash set/dict or paging |
| Assuming dense positions are stable | Old cached positions point to another element | Re-query position or use stable IDs |
| Appending duplicates on insert | `dense` contains duplicates, breaking invariants | Check `contains` before adding |
| Using sparse set for arbitrary keys | No direct slot in the universe | Choose hash set/dict |
| Assuming `dense` always keeps insertion order | Deletion can move the last element into the middle | Do not rely on order or use another structure |

Boundary cases to test:

- A universe with a single key.
- Empty set; adding the first element.
- Adding the same key multiple times.
- Deleting the first, middle, and last elements of `dense`.
- Deleting a nonexistent key.
- Deleting and re-adding the same key.
- Minimum key, maximum key, and out-of-universe keys.
- A universe containing negative keys.
- Deleting the last element after multiple consecutive swaps.

## 20. Selection Workflow and Self-Check Questions

Before using a sparse set:

1. **Identify key universe:** are keys integers within a known [L,H]?
2. **Compute U:** `U = H - L + 1`; check whether a U-slot `sparse` array fits in memory.
3. **Estimate N:** active element count and the ratio N/U.
4. **Check position requirements:** can `dense` positions change after deletion, or must they be stable?
5. **Maintain bidirectional links:** every `dense[i]` must have `sparse[slot] = i`.
6. **Verify membership:** always confirm `index` lies in [0,N) and `dense[index]` equals the key.
7. **Delete via swap:** move the last element into the gap, update `sparse`, then decrement N.
8. **Choose an alternative:** if U is too large or keys do not lie in a contiguous interval, consider a hash set/dict.
9. **Test invariants:** verify membership and bidirectional mapping after randomized add/remove sequences.

### Self-Check Questions

1. Which two arrays does a sparse set use, and what is the role of each?
2. Why must the `sparse` array be sized according to universe U?
3. What is the exact condition to confirm x is in the set?
4. Why is checking only `sparse[x] < N` insufficient?
5. When adding x, in what order are the two arrays updated?
6. Why does deletion by swap-with-last remain O(1)?
7. If the last element of `dense` is deleted, why is there no need to clear the corresponding `sparse` slot?
8. How can a key universe [L,H] with negative keys be supported?
9. How are element-to-position and position-to-element mappings performed?
10. Why are `dense` positions unstable after deletion?
11. A sparse set uses O(U+N) memory; what does this imply when U is huge?
12. When is a hash set/dict more suitable than a sparse set?
13. How does a sparse set differ from a Bloom filter in membership guarantees?
14. Which invariants must be verified after a swap-with-last?
15. Why is a sparse set useful in an entity-component system?

**Key Takeaways:** a sparse set combines `dense` holding N active elements with `sparse` mapping a universe of U keys to dense positions. Membership is exact when `0 <= sparse[slot] < N` and `dense[sparse[slot]] == key`. Addition appends to the end of `dense`; deletion moves the last element into the vacated slot and updates the reverse mapping. Core operations are O(1), but space is O(U + N), so the structure is best suited when the finite integer universe is small enough and dense positions may change after deletion.
