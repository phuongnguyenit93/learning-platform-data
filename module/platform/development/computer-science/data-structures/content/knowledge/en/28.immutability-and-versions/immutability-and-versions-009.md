# Hash Array Mapped Trie (HAMT) and Immutable Maps

> **Chapter:** Immutability and Versions
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

An *immutable map* allows looking up keys and values without mutating the existing version. When adding, replacing, or deleting a key-value pair, the operation returns a new map; the old map still represents the previous state. A *Hash Array Mapped Trie* (HAMT) is a popular implementation for this contract.

HAMT combines two ideas: using a hash function to route keys along a bounded-depth path, and using a branching trie to locate entries. New versions recreate only the nodes along the changed path; unchanged branches are shared. This retains version history without copying the entire map on every update.

This lesson places HAMT within `COMPUTER_SCIENCE_DATA_STRUCTURES`, where we study arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. The focus here is on node immutability, `get`/`set`/`delete` operations, structural sharing, and time/memory costs when maintaining multiple versions.

## 1. What Is an Immutable Map?

Maps store key-value pairs. Given key `k`, lookup returns the value currently associated with that key. A mutable map can change in place; all aliases pointing to the map typically see the new state.

An immutable map has a different contract:

- After creation, a version retains its exact key-value pairs.
- A `set` or `delete` operation returns a new version.
- The old version remains usable and is never silently updated.
- Multiple versions can share unchanged nodes.
- Looking up in a version does not mutate that version's structure.

For example, if `M0` holds `{"a": 1, "b": 2}`, the operation `M1 = M0.set("a", 9)` creates a new map holding `{"a": 9, "b": 2}`. `M0` still holds `{"a": 1, "b": 2}`.

### 1.1. Container Immutability vs. Payload Immutability

HAMT protects the map structure: nodes, bitmaps, child ordering, and links between nodes are never modified in place. That does not automatically make every stored value deeply immutable.

If a map stores a mutable list as a value, two versions can both reference that list. Mutating the list through one alias causes the observable contents to change in both versions, even though the HAMT topology does not change.

For deep snapshots, keys and values must be immutable, or payloads must be copied/wrapped according to a clear contract. HAMT itself provides persistence for the map structure, without automatically freezing the entire inner object graph.

### 1.2. Why Not Just Use a Read-Only View?

A read-only view typically only blocks write operations through a single reference. The owner of the backing map can still update it, and a live view can observe those changes.

A persistent HAMT provides stable versions: when creating a new version, a new root is returned, while the old root continues pointing to the old state. There is no need to keep a mutable map underneath and merely hide write methods.

## 2. From Hash to Trie

Standard tries follow characters or bits of the key. HAMT first hashes the key and then splits the hash output into bit groups. Each bit group selects a branch at one trie level.

Suppose a hash has `w` bits and each level consumes `r` bits. The maximum number of branches at each level is:

`B=2^r`.

With `r=5`, each level has up to 32 branches. A 32-bit hash requires at most `ceil(32/5)=7` levels; a 64-bit hash requires at most `ceil(64/5)=13` levels.

At a level with bit offset `s`, the branch index is:

`slot(h,s)=(h >> s) AND (B-1)`.

Here `h` is the key's hash. Each level uses a different bit chunk to descend deeper into the trie.

### 2.1. Example Splitting a Hash into 5-Bit Chunks

With a 64-bit hash, levels successively inspect bit chunks starting at offsets 0, 5, 10, 15, and so on up to 60. The final level only has 4 significant bits left; slot values at that level remain in the range 0 to 15.

Depth is bounded by hash width, not by element count `n` as in balanced search trees. Using 64-bit hashes and 5-bit chunks, paths have at most 13 levels before handling same-hash collisions.

### 2.2. Why Is It Called a Hash Trie?

The original key does not directly determine branches by its characters or numeric value. The key's hash determines the routing bit chunks. Thus, HAMT preserves the distribution characteristics of a hash table while using a trie structure to support version sharing.

HAMT is not an ordered search tree by key. Iterating over entries does not produce ascending key order, and predecessor/range queries are not natural operations for this structure.

## 3. Node Types in HAMT

A HAMT needs to represent data entries, trie branches, and the case where multiple keys share the same hash.

### 3.1. Leaf Node

A leaf holds:

- The key's hash.
- The original key.
- The value associated with the key.

Retaining the original key is necessary because hashes can collide. When lookup sees matching hashes, the structure must still compare keys via equality to identify the right entry.

### 3.2. Bitmap-Indexed Node

A branching node can have up to 32 child positions. Always storing a 32-element array in every node would waste memory on sparse nodes. HAMT typically uses a bitmap to indicate which slots currently have children, then stores present children in a compact array.

For slot `i`:

`bit=1 << i`.

If the bitmap has that bit set, the child exists. The child's index in the compact tuple is the number of 1-bits preceding slot `i`:

`position=popcount(bitmap AND (bit-1))`.

For example, the bitmap has slots 1, 4, and 7 set. The child array has only three elements in ascending slot order. Slot 4 sits at index 1 in the array because only one bit is set before it.

### 3.3. Collision Node

Two different keys can produce the exact same full hash. In that case, bit chunks cannot separate them into distinct branches. A collision node holds multiple leaves with the same hash, and lookup continues by comparing original keys.

Collision nodes ensure correctness on hash collisions, though if many keys intentionally or accidentally share the same hash, lookup within a collision node can be linear in the number of keys there.

### 3.4. Dense Array Node

Some implementations convert a bitmap node into a dense array node once its child count grows large enough. A dense node directly stores a child array of size B for faster access; when deletions make the node sparse again, the implementation can compress it back to a bitmap node.

The reference implementation below uses only bitmap-indexed nodes to clarify the core idea. Dense nodes are an implementation optimization, not a requirement for HAMT to work.

## 4. Core Operations

### 4.1. Lookup: `get(key)`

Lookup computes the key's hash, then walks the trie by bit chunks:

1. At a bitmap node, compute the slot from the current bit chunk.
2. Check the corresponding bit in the bitmap.
3. If the bit is unset, the key does not exist.
4. If the bit is set, use `popcount` to find the child in the compact array and descend to the next level.
5. At a leaf, compare the hash and original key.
6. At a collision node, inspect leaves sharing that hash.

Lookup only reads nodes and never modifies bitmaps or child arrays. Because nodes are immutable, multiple readers can share a root without locks protecting against writes to that structure itself.

### 4.2. Insert or Update: `set(key, value)`

`set` computes the hash and follows the trie path just like lookup. Upon reaching the position to modify:

- If there is no child at the slot, create a new leaf and turn on the bit in the bitmap.
- If encountering a leaf with the same hash and same key, create a new leaf containing the new value.
- If encountering a leaf with a different hash, create the bitmap nodes needed to separate both entries at the first differing bit chunk.
- If encountering a collision node with the same hash, replace the matching leaf or append a new leaf to the collision group.
- While unwinding from recursion, recreate ancestor nodes along the path and keep unchanged children intact.

The old version continues using the old nodes. The new version points to the new root, where the modified branch has been recreated.

### 4.3. `delete(key)`

`delete` walks to the leaf by hash and slot. If the key does not exist, it can return the current version itself. If found:

- Remove the leaf from the parent bitmap node.
- Turn off the corresponding bit and omit the child from the compact array.
- If the node has no children left, return empty to the parent.
- If a collision node has only one leaf remaining, the collision node can be replaced by that leaf.
- If a node has only one bitmap child remaining, it cannot always be collapsed upward immediately; the bitmap child must maintain its exact hash depth.

Afterward, ancestor nodes along the path are recreated. Unrelated branches remain shared with the old version.

### 4.4. Why Must Depth Be Preserved?

The slot at each level is extracted from a specific bit chunk. If after deleting a node you arbitrarily collapse a bitmap child upward, that child may be read at the wrong bit offset. Leaves can be collapsed upward more safely because leaves store their full hash and do not depend on level depth; bitmap nodes depend on level position.

This is a key trie invariant: every bitmap node must be interpreted at the exact bit offset corresponding to its depth.

## 5. Structural Sharing and Versions

Suppose a map has root `R0`. When updating one key, HAMT creates a new root `R1`. Only nodes on the path from root to leaf are recreated; remaining branches retain their existing references.

```text
             R0                         R1
          /   |   \                  /   |   \
        A0    B0   C0              A1    B0   C0
         |                            |
        ...                          ...

A1 is the recreated path.
B0 and C0 remain shared between both versions.
```

The illustration shows the root and branch A created new; branches B and C are unchanged and thus shared. No node in `B0` or `C0` is modified.

### 5.1. Benefits of Structural Sharing

- Retains version history without copying the entire map.
- Creates snapshots quickly when most data does not change.
- Supports undo/redo by keeping previous roots.
- Allows old readers to keep reading old versions while a writer creates a new root.
- Reduces allocations compared to copying the entire map on every update.

### 5.2. Memory Still Must Be Managed

Structural sharing does not mean old versions are free. Every node is freed only when no version or reference needs it anymore. If an application keeps old roots indefinitely, nodes used solely by old roots still occupy memory.

A version lifecycle policy is needed: how many snapshots to keep, when to drop history, and how the runtime reclaims unreferenced nodes.

### 5.3. Concurrent Readers and Writers

A reader can grab the current root `R0` and use that root for its entire task. A writer creates `R1` by updating the persistent map and publishing the new root. Readers holding `R0` continue seeing the old version; readers starting after `R1` is published can receive the new version.

Immutable nodes allow multiple readers to traverse the same root without per-node locks. However, publishing the new root must still obey the language/runtime's synchronization or atomic publication rules. If there are multiple writers, locks, compare-and-swap, or equivalent coordination is required to prevent a later writer from overwriting an earlier writer's update. Persistent structures do not automatically resolve update conflicts.

In languages with manual memory management, node reclamation rules must also be added: do not free nodes still in use by old readers. Garbage collection or reference counting can help, yet lifetimes must still be managed properly.

## 6. Time and Memory Complexity

Let:

- `n` be the number of key-value pairs in the map.
- `w` be the number of bits in the hash.
- `r` be the number of bits consumed per level.
- `B=2^r` be the maximum number of slots per node.
- `c` be the number of leaves inspected in a collision node.

The maximum trie depth is:

`d=ceil(w/r)`.

Assuming bit operations, hashing, and key equality take constant time, each level has constant cost since `B` is fixed. Hence lookup costs:

`O(d+c)=O(ceil(w/r)+c)`.

If hashes distribute well, collision nodes are typically small and time is close to `O(w/r)`. With 64-bit hashes and `r=5`, maximum depth is 13, so lookup paths are typically very short in practice.

`set` and `delete` also traverse at most `d` levels and recreate nodes along the path. With fixed `B`, structural update cost is `O(d)` new nodes, plus collision-node handling if present. Updating a collision node may need to copy a tuple of `c` leaves, i.e., `O(c)`.

| Operation | Typical cost | Worst case due to collisions |
|---|---:|---:|
| `get` | `O(w/r)` | `O(w/r+c)` |
| `set` new key | `O(w/r)` new nodes | `O(w/r+c)` |
| update value | `O(w/r)` new nodes | `O(w/r+c)` |
| `delete` | `O(w/r)` new nodes | `O(w/r+c)` |
| Full traversal | `O(n)` | `O(n)` |
| Initial memory | `O(n)` nodes | `O(n)` nodes |
| Extra memory per version | Usually `O(w/r)` nodes | May add `O(c)` when copying collision node |

Hashing a long key or evaluating equality on complex keys can incur extra cost proportional to key size. The analysis above assumes key hashing runs in constant time or accounts for that cost separately.

### 6.1. Compared to Copying the Entire Map

If copying an entire map of `n` entries on every update, version creation costs `O(n)` time and extra memory. HAMT typically recreates only a path of depth equal to the number of hash bit chunks, i.e., `O(w/r)` new nodes.

In exchange, HAMT has more nodes and pointers than a contiguous array; lookups must traverse several levels and compute bitmap/popcount operations. For small maps or rare updates, a simple copy can be easier to understand and fast enough. HAMT shines when maps are large, multiple versions coexist, and each version differs only slightly.

## 7. Reference Python Implementation

The following example implements a bitmap-indexed HAMT with branching factor 32 and 64-bit hashes. Nodes are declared frozen so they are never modified in place. `set`/`delete` APIs return a new `PersistentHashMap`.

This implementation is meant to illustrate invariants and structural sharing. It is not a production library: it omits dense array nodes, transient builders, stable serialization, and deep allocation optimizations. Keys must be hashable and follow Python's contract: two equal keys must have equal hashes.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator


HASH_BITS = 64
HASH_MASK = (1 << HASH_BITS) - 1
BITS_PER_LEVEL = 5
BRANCHING = 1 << BITS_PER_LEVEL
SLOT_MASK = BRANCHING - 1
MISSING = object()


@dataclass(frozen=True, slots=True)
class Leaf:
    hash_code: int
    key: object
    value: object


@dataclass(frozen=True, slots=True)
class Collision:
    hash_code: int
    entries: tuple[Leaf, ...]


@dataclass(frozen=True, slots=True)
class BitmapNode:
    bitmap: int
    children: tuple[Node, ...]


Node = Leaf | Collision | BitmapNode
Terminal = Leaf | Collision


def hash_key(key: object) -> int:
    """Normalize Python hash into an unsigned 64-bit pattern."""
    return hash(key) & HASH_MASK


def terminal_hash(node: Terminal) -> int:
    return node.hash_code


def merge_terminals(
    left: Terminal,
    right: Terminal,
    shift: int,
) -> BitmapNode:
    """Create a shared branch for two terminals with distinct hashes."""
    left_hash = terminal_hash(left)
    right_hash = terminal_hash(right)

    if left_hash == right_hash:
        raise ValueError("equal hashes must use a collision node")

    if shift >= HASH_BITS:
        raise RuntimeError("distinct 64-bit hashes were not separated")

    left_slot = (left_hash >> shift) & SLOT_MASK
    right_slot = (right_hash >> shift) & SLOT_MASK

    if left_slot == right_slot:
        child = merge_terminals(left, right, shift + BITS_PER_LEVEL)
        return BitmapNode(1 << left_slot, (child,))

    bitmap = (1 << left_slot) | (1 << right_slot)
    if left_slot < right_slot:
        children = (left, right)
    else:
        children = (right, left)

    return BitmapNode(bitmap, children)


def assoc(
    node: Node | None,
    shift: int,
    new_leaf: Leaf,
) -> tuple[Node, bool]:
    """Return (new root, added); added indicates whether the key is new."""
    if node is None:
        return new_leaf, True

    if isinstance(node, Leaf):
        if node.hash_code == new_leaf.hash_code:
            if node.key == new_leaf.key:
                return new_leaf, False
            return Collision(
                node.hash_code,
                (node, new_leaf),
            ), True

        return merge_terminals(node, new_leaf, shift), True

    if isinstance(node, Collision):
        if node.hash_code != new_leaf.hash_code:
            return merge_terminals(node, new_leaf, shift), True

        for index, old_leaf in enumerate(node.entries):
            if old_leaf.key == new_leaf.key:
                entries = (
                    node.entries[:index]
                    + (new_leaf,)
                    + node.entries[index + 1:]
                )
                return Collision(node.hash_code, entries), False

        return Collision(
            node.hash_code,
            node.entries + (new_leaf,),
        ), True

    slot = (new_leaf.hash_code >> shift) & SLOT_MASK
    bit = 1 << slot
    position = (node.bitmap & (bit - 1)).bit_count()

    if (node.bitmap & bit) == 0:
        children = (
            node.children[:position]
            + (new_leaf,)
            + node.children[position:]
        )
        return BitmapNode(node.bitmap | bit, children), True

    child, added = assoc(
        node.children[position],
        shift + BITS_PER_LEVEL,
        new_leaf,
    )
    children = (
        node.children[:position]
        + (child,)
        + node.children[position + 1:]
    )
    return BitmapNode(node.bitmap, children), added


def find_leaf(
    node: Node | None,
    shift: int,
    hash_code: int,
    key: object,
) -> Leaf | object:
    while node is not None:
        if isinstance(node, Leaf):
            if node.hash_code == hash_code and node.key == key:
                return node
            return MISSING

        if isinstance(node, Collision):
            if node.hash_code != hash_code:
                return MISSING
            for leaf in node.entries:
                if leaf.key == key:
                    return leaf
            return MISSING

        slot = (hash_code >> shift) & SLOT_MASK
        bit = 1 << slot
        if (node.bitmap & bit) == 0:
            return MISSING

        position = (node.bitmap & (bit - 1)).bit_count()
        node = node.children[position]
        shift += BITS_PER_LEVEL

    return MISSING


def without(
    node: Node | None,
    shift: int,
    hash_code: int,
    key: object,
) -> tuple[Node | None, bool]:
    """Delete a key, returning (new root, removed)."""
    if node is None:
        return None, False

    if isinstance(node, Leaf):
        if node.hash_code == hash_code and node.key == key:
            return None, True
        return node, False

    if isinstance(node, Collision):
        if node.hash_code != hash_code:
            return node, False

        entries = tuple(
            leaf for leaf in node.entries
            if leaf.key != key
        )
        if len(entries) == len(node.entries):
            return node, False
        if len(entries) == 0:
            return None, True
        if len(entries) == 1:
            return entries[0], True
        return Collision(node.hash_code, entries), True

    slot = (hash_code >> shift) & SLOT_MASK
    bit = 1 << slot
    if (node.bitmap & bit) == 0:
        return node, False

    position = (node.bitmap & (bit - 1)).bit_count()
    child, removed = without(
        node.children[position],
        shift + BITS_PER_LEVEL,
        hash_code,
        key,
    )
    if not removed:
        return node, False

    if child is None:
        children = (
            node.children[:position]
            + node.children[position + 1:]
        )
        bitmap = node.bitmap & ~bit

        if not children:
            return None, True

        # Only collapse terminals upward; bitmap children must keep their depth.
        if len(children) == 1 and isinstance(
            children[0], (Leaf, Collision)
        ):
            return children[0], True

        return BitmapNode(bitmap, children), True

    children = (
        node.children[:position]
        + (child,)
        + node.children[position + 1:]
    )
    return BitmapNode(node.bitmap, children), True


def iter_leaves(node: Node | None) -> Iterator[Leaf]:
    if node is None:
        return
    if isinstance(node, Leaf):
        yield node
        return
    if isinstance(node, Collision):
        yield from node.entries
        return
    for child in node.children:
        yield from iter_leaves(child)


@dataclass(frozen=True, slots=True)
class PersistentHashMap:
    root: Node | None = None
    size: int = 0

    def get(self, key: object, default: object = None) -> object:
        leaf = find_leaf(self.root, 0, hash_key(key), key)
        if leaf is MISSING:
            return default
        return leaf.value

    def __getitem__(self, key: object) -> object:
        leaf = find_leaf(self.root, 0, hash_key(key), key)
        if leaf is MISSING:
            raise KeyError(key)
        return leaf.value

    def __contains__(self, key: object) -> bool:
        return find_leaf(
            self.root, 0, hash_key(key), key
        ) is not MISSING

    def __len__(self) -> int:
        return self.size

    def set(self, key: object, value: object) -> PersistentHashMap:
        leaf = Leaf(hash_key(key), key, value)
        root, added = assoc(self.root, 0, leaf)
        return PersistentHashMap(
            root=root,
            size=self.size + int(added),
        )

    def delete(self, key: object) -> PersistentHashMap:
        root, removed = without(
            self.root, 0, hash_key(key), key
        )
        if not removed:
            return self
        return PersistentHashMap(
            root=root,
            size=self.size - 1,
        )

    def items(self) -> Iterator[tuple[object, object]]:
        for leaf in iter_leaves(self.root):
            yield leaf.key, leaf.value


# Create multiple versions without modifying previous versions.
empty = PersistentHashMap()
v1 = empty.set("language", "vi")
v2 = v1.set("topic", "HAMT")
v3 = v2.set("language", "en")
v4 = v3.delete("topic")

assert len(empty) == 0
assert v1["language"] == "vi"
assert v2["language"] == "vi"
assert v3["language"] == "en"
assert "topic" not in v4
assert v2["topic"] == "HAMT"
```

### 7.1. Reading the Bitmap Formula

At a bitmap node, `bit=1 << slot` marks the child at that slot. If the bit is set, the child's position in the compact tuple is:

`position=popcount(bitmap AND (bit-1))`.

The `bit-1` mask has all bits lower than the current slot turned on. Bitwise AND with `bitmap` retains children preceding the slot; `popcount` counts them to compute the tuple index.

### 7.2. Why Does `set` Return a New Root?

The `assoc` function never reassigns fields of old nodes. It creates a new leaf or bitmap node, and then successively returns new parent nodes as recursion unwinds. Children not on the update path have their references copied into the new tuple, thus continuing to share old nodes.

### 7.3. Collision Nodes in the Code

If two keys have the same 64-bit hash but are not equal, the code creates a `Collision`. Lookup inside that node compares each key. This handling is essential so hash collisions do not cause two distinct keys to overwrite each other.

If keys are equal, Python's hash contract requires their hashes to be equal; `assoc` replaces the old leaf with the new leaf without increasing `size`. If keys differ while hashes match, `assoc` adds the leaf to the collision node and increments `size`.

### 7.4. Limitations of the Python Example

- Hashes are normalized to 64 bits within the current process. Hashes of certain types like strings may be randomized across processes; do not use these hashes directly as a persistent cross-run storage format.
- Keys must be hashable and must not mutate state affecting hash/equality while stored in the map.
- Mutable values can still change through aliases. Persistent map structures do not automatically create deep copies.
- The code uses only bitmap nodes; production libraries may add dense nodes, transient updates, collision optimizations, and specialized memory management.
- Child tuples are recreated when updating a node; with branching factor 32, copied references per level are bounded by 32.

## 8. Invariants and Correctness Arguments

A HAMT must maintain the following invariants:

1. Every leaf lies on the exact path determined by the bit chunks of its key's hash.
2. The bitmap has a bit set if and only if the corresponding child is present in the compact tuple.
3. Children in the tuple are ordered by ascending slot.
4. Collision nodes contain only leaves sharing the exact same full hash.
5. Published nodes are never modified in place.
6. Every root represents a valid, structurally independent version.

### 8.1. Correct Lookup

Lookup computes the same hash and same sequence of slots as insert. The bitmap and child tuple map consistently from slots to children. Because insert places a leaf only at a position derived from that exact hash, lookup follows the right path to the leaf or collision node containing the key.

Finally, comparing original keys distinguishes different keys that happen to share a hash. Thus, hash collisions never return the wrong value, provided key equality and hashing follow the contract.

### 8.2. `set` Preserves Old Versions

`set` creates a new leaf and recreates nodes along the path. It does not change the bitmap or child tuple of old nodes. Other branches are re-referenced without modification. Therefore, the old root continues describing the pre-update map, while the new root describes the post-update map.

### 8.3. `delete` Preserves Remaining Mappings

`delete` removes only the leaf matching both hash and key. When removing a child, the bitmap clears the right bit and the tuple omits the right element at the `popcount` index. If the node still has children, slot and child ordering remain consistent. If the node is empty, emptiness propagates up to the parent. If the node has a single terminal child left, that terminal can be collapsed upward because leaves/collisions do not depend on depth.

A solitary bitmap child must not be collapsed arbitrarily because it must be read using the bit chunk of the next level. This rule keeps post-delete lookups at the proper bit offset.

## 9. Collisions, Hash Quality, and Security

HAMT resolves collisions accurately by storing original keys and checking equality. Even so, collisions still impact performance.

If many keys share the same full hash, they sit in the same collision node. Lookup must scan leaves until it finds the key or reaches the end of the list. In the worst case, if `n` keys share a hash, a single lookup can take `O(n)`.

Hashes must distribute well across the bit chunks used at each level. If lower bits or certain bit groups have skewed distributions, the trie can form long shared branches and many local collisions. For adversary-controlled inputs, use attack-resistant hashes or resource limits appropriate for the environment.

Distinguish two issues:

- Collisions do not produce wrong results if leaves retain keys and lookups check equality.
- Collisions can degrade performance and increase collision-node copying cost on updates.

HAMT is an exact map, not a probabilistic filter. It never returns false positives merely because hashes match; it uses the hash to locate candidate regions and confirms with the original key.

## 10. Comparing HAMT with Other Options

| Structure | Lookup | Update | Old versions | Strengths |
|---|---:|---:|---|---|
| Mutable hash table | Expected `O(1)` | Expected `O(1)` in place | Not retained naturally | Simple, usually fast |
| Full hash map copy | Per backing map | `O(n)` to create copy | Yes | Easy snapshot implementation for small maps |
| Persistent HAMT | `O(w/r+c)` | `O(w/r+c)` nodes/collision cost | Yes, structural sharing | Many versions with minimal copying |
| Persistent balanced search tree | `O(log n)` | `O(log n)` new nodes | Yes | Ordered traversal, range queries |
| Read-only view | Per backing structure | Owner can still update | No snapshot guarantee | Restricts write permission via API |

HAMT suits maps needing key-based lookup, versioned updates, and shared snapshots. If key ordering or range queries are needed, persistent balanced trees are usually more natural. If only a single mutable map is needed with no history, a standard hash table usually has less overhead.

## 11. When Should You Use HAMT?

Consider HAMT when:

- The application keeps many versions of a large map.
- Each update changes only a small number of keys.
- Multiple readers need to keep reading old snapshots.
- Undo/redo or state history is desired.
- An exact map structure with structural sharing is needed.
- Traversing a few hash trie levels and node overhead are acceptable.

Do not choose HAMT merely because the word "immutable" sounds safer. If the map is small, a simple copy is easy to understand and fast enough. If key sorting or range queries are needed, consider an ordered tree. If values are mutable and multiple aliases can mutate them, handle payloads separately to achieve deep snapshots.

## 12. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Mutating old nodes during `set` | Old versions are altered | Create new nodes along the path |
| Using hashes without comparing keys | Colliding keys are treated as identical | Keep original key in leaf and check equality on lookup |
| Computing slots from the same bit chunk at every level | Multiple hashes fail to separate | Increment shift by bits per level |
| Mismatched child order relative to bitmap | Lookup descends into wrong child | Use `popcount` for index and preserve slot order |
| Collapsing bitmap child upward to wrong level after `delete` | Reads wrong bit chunk | Only collapse safe terminals or preserve depth |
| Forgetting to decrement `size` on `delete` | Element count becomes wrong | Decrement only when key is found and removed |
| Treating persistent map as deeply immutable | Mutable values still change via aliases | Use immutable payloads or copy per contract |
| Retaining all roots indefinitely | Old nodes are not reclaimed, memory grows | Set a snapshot lifecycle policy |
| Assuming iteration yields key order | Order depends on hash paths | Use an ordered structure if sorting/ranges are needed |
| Using unstable hashes to serialize roots | Cannot reconstruct trie paths in another process | Define stable hashing and a separate serialization format |

## 13. Practice Exercises and Hints

**Exercise 1 — Persistence.** A map has `M0={"x":1}`. After `M1=M0.set("x",2)`, what is the value of `x` in `M0` and `M1`?

*Hint:* `M0` is still 1; `M1` is 2.

**Exercise 2 — Structural sharing.** Why does HAMT not need to copy every branch when replacing one value?

*Hint:* Only nodes on the path from root to leaf change; other branches are immutable and thus shared.

**Exercise 3 — Branching factor.** If each level uses 5 hash bits, how many slots can each node have at most?

*Hint:* `2^5=32` slots.

**Exercise 4 — Depth.** A hash has 64 bits, and each level uses 5 bits. How many levels are needed at most?

*Hint:* `ceil(64/5)=13`.

**Exercise 5 — Bitmap.** A bitmap has slots 1, 4, and 7 enabled. At what index is the child for slot 7 in the compact tuple?

*Hint:* Two set bits precede slot 7, so its 0-based index is 2.

**Exercise 6 — Collision.** Two different keys have the exact same full hash. Why does HAMT still return the right value?

*Hint:* Collision nodes retain each key/value; lookup compares original keys rather than hashes alone.

**Exercise 7 — Hash quality.** If many keys share the same hash, how does lookup cost change?

*Hint:* Lookup must scan the collision node; worst case can be `O(n)`.

**Exercise 8 — Delete.** Why can a solitary bitmap child not always be collapsed upward into its parent after deletion?

*Hint:* A bitmap child depends on depth and the next level's bit chunk; collapsing shifts offsets.

**Exercise 9 — Mutable value.** A persistent map stores a list as a value. An alias appends to the list. What can the versions observe?

*Hint:* Both can see the altered list because the payload is shared even though map nodes are immutable.

**Exercise 10 — Copy comparison.** For a map of `n` elements, what does full copying on every update cost compared to HAMT?

*Hint:* Full copying is usually `O(n)`; HAMT typically recreates `O(w/r)` nodes along the path.

**Exercise 11 — Ordered queries.** Why is HAMT not a natural choice for predecessor queries?

*Hint:* Branching is based on hashes rather than key ordering.

**Exercise 12 — Read-only view.** Does a read-only wrapper around a mutable hash map guarantee a snapshot?

*Hint:* No; the owner can still mutate the backing map and a live view can observe changes.

**Exercise 13 — Size.** When calling `set` on an existing key, how does the new map's size change?

*Hint:* Unchanged; only the value is replaced in the new version.

**Exercise 14 — Version memory.** Why can retaining too many old roots cause memory to grow?

*Hint:* Nodes still referenced solely by old versions cannot be reclaimed yet.

**Exercise 15 — Choosing a structure.** An application needs to save many snapshots of a large configuration where each snapshot differs by only a few keys. Which structure should be considered?

*Hint:* Persistent HAMT can save memory via structural sharing; measure overhead and ensure payloads are immutable.

---

**Key Points:** HAMT is a trie guided by bit chunks of a hash to implement immutable maps. Bitmap-indexed nodes compactly store present branches; `popcount` maps slots to child indices. Leaves hold original keys to handle collisions accurately, while collision nodes hold multiple keys sharing a hash. `set` and `delete` recreate the path from the root to the changed entry, preserving other branches via structural sharing. With a `w`-bit hash and `r` bits per level, maximum depth is `ceil(w/r)`; cost typically scales with level count plus collision cost. HAMT is valuable when many stable map versions are needed, though mutable payloads, poorly distributed hashes, and retaining too many old roots can still cause bugs or increase costs.
