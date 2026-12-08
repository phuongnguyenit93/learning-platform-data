# Direct-Address Table for Small Key Universes

When keys are integers within a small bounded range, we can use the key itself as an array index to store presence state or associated data. This organization is called a **direct-address table**. Each key has its own dedicated slot, so searching, inserting, or deleting by key only requires directly accessing the corresponding slot.

A direct-address table is very simple and provides constant-time operations under the array-access model, but the number of slots depends on the entire universe of possible keys, not just the number of keys actually stored. Therefore, this structure works well when the key universe is small and relatively dense; it can waste substantial memory when keys are sparse or span a very wide integer range.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to read invariants and evaluate time and space complexity to choose suitable structures. A direct-address table is an application of arrays: using a simple mapping to trade memory proportional to the key universe for fast, predictable access costs.

## 1. Key Universe and the Direct-Addressing Idea

Let **U** be the set of all valid keys the system can accept. If keys are integers from 0 to U - 1, we can allocate an array of U slots:

~~~text
table[0 ... U - 1]
~~~

Key x is stored at slot `table[x]`. To search for key x, the program reads that exact slot. To insert, it writes to that slot; to delete, it marks the slot empty.

No hash function is needed to locate positions, and there are no collisions between two valid keys: two distinct integer keys always have distinct array indices. This is a fundamental difference from hash tables, where multiple keys can map to the same slot and require collision resolution.

### 1.1. General Key Universe

Keys do not have to start at 0. If keys lie in the closed integer interval [L, H], the number of slots to allocate is:

~~~text
U = H - L + 1
index(x) = x - L
~~~

For example, if valid keys range from 100 to 105, the array has 6 slots. Key 100 is stored at index 0, key 101 at index 1, ..., key 105 at index 5. Subtracting L shifts the actual key universe to a zero-based index range.

The precondition before access is L ≤ x ≤ H. Out-of-universe keys must be rejected, handled in a separate structure, or trigger a resize of the allocated universe according to a clear policy. Negative indices or indices exceeding the array size must never be used.

### 1.2. One Slot Represents One Key

Each slot corresponds to exactly one key. If associated values must be stored, the slot holds that value; if only presence needs to be recorded, the slot can be a single bit or a Boolean value.

Example:

| Key | Array Index | Stored Value |
|---:|---:|---|
| 100 | 0 | "An" |
| 102 | 2 | "Bình" |
| 105 | 5 | "Chi" |

The slots corresponding to keys 101, 103, and 104 are empty. No sequential search is needed to know whether key 102 exists: simply read slot 2.

## 2. Implementing as a Set

If the goal is solely to check whether an integer has appeared, each slot can be a single bit:

- 0 means the key is not in the set.
- 1 means the key is in the set.

With key universe [L, H], the operations are described as follows:

~~~text
create_set(L, H):
    U = H - L + 1
    present = array_of_false(U)

add(x):
    require L <= x <= H
    present[x - L] = true

contains(x):
    if x < L or x > H:
        return false
    return present[x - L]

remove(x):
    require L <= x <= H
    present[x - L] = false
~~~

The `add` operation is idempotent: adding a key already present leaves the slot true. The `remove` operation can also be called repeatedly; removing an absent key does not change the set state.

### 2.1. Step-by-Step Example

Consider the key universe from 0 to 9. Initially all slots are false. Sequentially insert keys 2, 5, and 8:

| Index / Key | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| Initial | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| After add(2), add(5), add(8) | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 |

Results:

- `contains(5)` returns true because slot 5 is set.
- `contains(4)` returns false because slot 4 is unset.
- `remove(5)` sets slot 5 back to 0; afterward `contains(5)` returns false.

Each operation accesses only one position, regardless of whether the set holds 3 keys or 9 keys.

## 3. Implementing as a Key-Value Map

If each key is associated with a record, a direct-address table can use an array of value-holding slots:

~~~text
create_map(L, H):
    U = H - L + 1
    values = array_of_empty(U)

put(x, value):
    require L <= x <= H
    values[x - L] = value

get(x):
    if x < L or x > H:
        return NOT_FOUND
    if values[x - L] is EMPTY:
        return NOT_FOUND
    return values[x - L]

delete(x):
    require L <= x <= H
    values[x - L] = EMPTY
~~~

Here, `EMPTY` is a marker indicating the slot holds no value. If any valid value could be `null` or a special sentinel value, do not use that same value as the empty marker. Maintain an additional Boolean array or bitmap to distinguish empty slots from slots holding a valid value.

### 3.1. Updating an Existing Key

In a map, `put(x, value)` normally overwrites the old value at key x. If domain requirements call for keeping multiple records per key, each slot can hold a list or counter instead of a single value. The direct-address table still handles locating by key; the structure inside the slot handles storing multiple values.

For example, if keys are status codes from 0 to 5, each slot can store the event count for that status. When receiving an event with status x, the program increments `counter[x]`. Make sure to define clearly whether counters can overflow and the policy when limits are exceeded.

## 4. Invariants to Maintain

A direct-address table is simple, yet still requires preserving several conditions:

1. **Stable mapping:** a valid key always maps to the exact index x - L throughout the table's lifetime.
2. **Valid indices:** every read or write checks the key universe before accessing the array.
3. **One slot per key:** the slot at index x - L holds only the state or value associated with key x.
4. **Clear empty state:** the program can distinguish an unoccupied slot from a slot holding a valid value.
5. **Consistent updates:** insertion, overwriting, and deletion all use the same mapping rule and empty marker.

If L or H changes, key positions in the array can shift. Therefore, changing the key universe generally requires creating a new table and migrating data according to the new mapping; do not simply edit L and continue using the old array.

### 4.1. Negative Keys and Shifted Universes

With negative integer keys, such as from -20 to 20, the formula `index(x) = x - L` still works:

| Key x | Index x - (-20) |
|---:|---:|
| -20 | 0 |
| -1 | 19 |
| 0 | 20 |
| 7 | 27 |
| 20 | 40 |

The array requires 41 slots. Importantly, compute the index using a sufficiently wide numeric type so that the subtraction and `H - L + 1` do not overflow before bounds checking.

## 5. Time and Space Complexity

Let U = H - L + 1 be the key universe size, n be the number of stored keys, and B be the number of bits used per slot:

| Operation | Complexity | Explanation |
|---|---:|---|
| Table initialization | O(U) | Allocate and initialize U slots |
| contains / get | O(1) | Compute index and read one slot |
| add / put | O(1) | Compute index and write one slot |
| remove / delete | O(1) | Compute index and mark slot empty |
| Scan entire universe | O(U) | Inspect every slot |
| Space | O(U) slots | Reserve space for every key in the universe, including unstored keys |

The O(1) operation time refers to array access time under the standard model and assumes index arithmetic is constant-time. If a slot stores a list of multiple values, operations inside that list may incur extra cost.

If only membership is needed, a bitmap uses roughly U bits instead of U Boolean slots or U references. With a value array, memory is roughly U × size per slot, excluding language or runtime management and alignment overhead.

Notably, memory depends on U, not n. If there are only 100 keys while the universe has one billion values, a direct table would have to reserve space for one billion slots. When U is vastly larger than n, a sparse structure is usually more sensible.

## 6. When Is a Direct-Address Table Effective?

A direct-address table fits when:

- Keys are integers or can be naturally mapped to integers.
- The key universe is small, known beforehand, or clearly bounded.
- Most of the universe is used, or the cost of reserving empty slots is acceptable.
- The application requires low, predictable latency for lookup, insertion, and deletion.
- Keys do not need to be stored inside each slot because the index itself identifies the key.

Practical examples:

- Storing state for error codes in a small code range.
- Tracking days within a fixed calendar interval by day index.
- Flagging contiguous product codes in a small batch.
- Counting occurrences of integer exam scores from 0 to 100.
- Maintaining a set of protocol states with a finite number of codes.

For example, with integer exam scores from 0 to 100, we can create an array of 101 counters. Upon receiving score s, increment `counts[s]`. To find how many examinees scored 90, read `counts[90]` directly. To list all achieved score levels, scan the 101 slots.

## 7. When to Choose Another Structure?

If the key universe is very wide while few keys actually appear, a direct-address table wastes memory. Some alternatives:

| Structure | Typical Memory | Search | When Suitable |
|---|---|---|---|
| Direct-address table | O(U) | O(1) worst-case | Small, dense key universe |
| Hash map | O(n) expected | O(1) average/expected | Sparse keys, large or non-contiguous universe |
| Balanced search tree | O(n) | O(log n) | Need key ordering and range queries |
| Sorted array | O(n) | O(log n) | Rarely changing data, need ordered search |
| Bitmap | O(U) bits | O(1) | Only membership needed on small or medium universe |

### 7.1. Large and Sparse Universes

Suppose keys are integer transaction IDs ranging from 1 to 10^12, yet only tens of thousands of IDs are active. Allocating a slot for every value in the universe is infeasible. A hash map stores only the keys actually present and typically uses memory proportional to n. A balanced tree also stores only existing nodes and additionally supports ordered queries.

### 7.2. Coordinate Compression

If the key set is static and known in advance, we can sort the distinct keys and map them to consecutive indices from 0 to n - 1. This technique is called **coordinate compression**.

For example, the key set {-1000000, 7, 900000000} maps to:

| Original Key | Compressed Index |
|---:|---:|
| -1000000 | 0 |
| 7 | 1 |
| 900000000 | 2 |

After mapping, a small 3-slot array can store the data. However, the system still needs a mechanism to find the compressed index for a given original key. Using binary search on the sorted list takes O(log n); using a hash table for the mapping takes O(1) expected time and requires extra memory. When a new key appears outside the compressed set, rebuilding or an auxiliary structure is required.

Coordinate compression differs from a direct-address table in how the index space is formed: direct addressing uses the entire universe of possible values, whereas coordinate compression assigns indices only to the known distinct keys.

## 8. Comparison with Hash Tables

Both direct-address tables and hash tables support fast key lookup, but their locating mechanisms differ:

- A direct-address table uses deterministic index arithmetic with no collisions between distinct keys in the universe.
- A hash table computes a hash function of the key, can experience collisions, and requires chaining or open addressing.
- A direct table allocates memory by U; a hash table typically allocates memory by the number of keys n along with a load factor.
- A direct table has O(1) worst-case access time in the array model; a hash table typically has O(1) expected or average time and can degrade in the worst case depending on implementation.

If keys are contiguous integers in a small universe, using a direct table is usually simpler than designing a hash function. If keys are strings, UUIDs, or integers from a huge, sparse universe, a hash table is more flexible.

## 9. Common Implementation Pitfalls

### Out-of-Universe Access

Failing to check a key before using it as an index can cause invalid memory access or overwrite the wrong memory region. Always check L ≤ x ≤ H before accessing.

### Overflow When Computing Universe Size

The expression `H - L + 1` can overflow integer types if L and H lie near type limits. Compute it using a sufficiently wide type, verify U can be allocated, and reject configurations exceeding memory capacity.

### Using a Valid Value as the Empty Marker

If -1 is a storable value, -1 cannot represent an empty slot. Use a presence bitmap or a data type with an explicit optional state.

### Confusing Slot Count with Element Count

An array of U slots does not mean the set currently holds U elements. The actual element count is the number of slots marked as holding data. If O(1) element count is needed, maintain a `count` variable and update it only when a slot's presence state changes.

### Scanning an Overly Wide Universe

Looking up a single key is O(1), but enumerating all existing keys by scanning the array still takes O(U). If frequent enumeration is needed and U is much larger than n, additionally maintain a list of active indices or choose a sparse structure; extra memory and update costs will increase.

### Changing the Universe Without Migrating Data

If expanding the universe by allocating a new array, slots must be copied according to the new mapping. Changing only bounds L or H in metadata will cause old data to be read at wrong positions.

## 10. Key Takeaways

A direct-address table maps a key to an array slot via index arithmetic, typically `index(x) = x - L`. When the key universe [L, H] is small, lookup, insertion, update, and deletion all take O(1) time in the array-access model. The structure has no collisions among valid keys and is very easy to implement.

In return, space is O(U) with U = H - L + 1, even for keys that never appear. Therefore, evaluate universe width and key density before choosing it. Small, dense universes suit direct tables; large, sparse universes usually suit hash maps or trees; static, sparse key sets can be coordinate-compressed to use a smaller array.
