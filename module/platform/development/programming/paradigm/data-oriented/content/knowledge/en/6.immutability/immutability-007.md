# Structural Sharing and Persistent Data Structures

In **DATA_ORIENTED_PROGRAMMING**, data is often passed between transformations with an explicit contract: a processing operation takes a value, produces a new value, and does not mutate the old value. A simple way to achieve this is to copy the entire structure on every update. However, if the data is large, copying everything can consume significant CPU, memory, and bandwidth. **Structural sharing** allows multiple versions to share the **unchanged** parts of the data; only the parts that need to change are recreated.

This is the foundation of many **persistent data structures**. They support immutability, change tracking, and multi-version data processing, while introducing their own trade-offs in memory locality, allocations, garbage collection, and performance. This lesson belongs to the **Immutability** chapter: the focus is on accurately understanding data ownership semantics and update costs, rather than assuming every application must adopt an immutable-structure library.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why sharing references to **mutable** objects leaks state, whereas sharing **genuinely immutable** data can be safe.
- Distinguish full copies, **path copying**, *copy-on-write*, and persistent data structures.
- Read and write updates that preserve the previous version, creating only nodes along the path that needs modification.
- Estimate time and allocation volume by tree height; understand when the cost of retaining many versions still grows significantly.
- Evaluate applications to undo/redo, snapshots, event streams, and batch processing; weigh memory, cache, ECS, and SIMD factors when optimizing.

## 2. From Full Copying to Sharing Unchanged Parts

Suppose an editor maintains a list of 100,000 elements. The user edits element 73. If a new version is created by copying the entire array, the cost of each edit is proportional to the element count `n`, even though only one element differs. With many undo/redo steps, keeping full independent copies stores most of the data repeatedly.

If the data is organized as a tree with immutable branches, modifying a leaf only requires creating **nodes on the path from the root to that leaf**. Branches not containing the modified leaf remain referenced by both the old and new versions:

```mermaid
flowchart TB
    O["Version v1 root<br/>key = 4"] --> L["Immutable left branch<br/>key = 2"]
    O --> R1["Old right branch<br/>key = 6, value = C"]
    N["Version v2 root<br/>key = 4 (new node)"] --> L
    N --> R2["New right branch<br/>key = 6, value = C-new"]
    style L fill:#e8f1ff,stroke:#4d76ad
```

The two roots `v1` and `v2` are **two logically independent values**: reading from `v1` still sees `C`, while reading from `v2` sees `C-new`. Both keep a reference to the immutable left branch. Creating `v2` does not modify nodes belonging to `v1`. Once nothing references `v1`, nodes belonging solely to `v1` can be reclaimed by the runtime's memory manager.

**Critical condition:** shared nodes must not be mutated by either side after sharing. If tree elements themselves contain a mutable `Map`, array, or object pointed to by both versions, creating a new root node is not enough to guarantee the old version stays unchanged.

## 3. What Does Persistent Mean?

In data structure theory, *persistent* means **old versions remain accessible after an update creates a new version**. It does **not** mean automatically writing data to disk or surviving process termination. For persistence across restarts, a database, file, serialized snapshot, or separate storage mechanism is still needed.

Example of an immutable API:

```text
v0 = emptyMap()
v1 = v0.set("A", 10)
v2 = v1.set("B", 20)
v3 = v1.set("A", 15)

v1: { A: 10 }
v2: { A: 10, B: 20 }
v3: { A: 15 }
```

`v2` and `v3` **branch from the same v1**; they are not two sequential edits on a single object. Not every version has to be kept: only version roots that remain referenced need to stay alive.

Three levels can be encountered:

| Term | Meaning | Consequence |
| --- | --- | --- |
| **Ephemeral** | Updates in place; old versions are no longer guaranteed | Usually convenient and saves allocations when only current state is needed |
| **Partially persistent** | Old versions can be read, but only the latest version can be updated | Fits linear history |
| **Fully persistent** | Branching updates can be created from any previous version | Fits branching undo/redo and scenario exploration |

Not every immutable API is an optimized persistent structure. For instance, `const next = [...previous]` preserves `previous` and `next` as two independent arrays at the **container** level, yet each update still copies the entire array, and inner objects may still be shared unsafely.

## 4. The Path Copying Mechanism

Consider a binary search tree whose nodes contain `key`, `value`, `left`, and `right`. Suppose we need to change the value of key `6` in a tree rooted at `4`:

1. Read the old root `4`; determine that key `6` belongs in the right branch.
2. Create a **new node** for key `6` with the updated value; do not modify the old node `6`.
3. Create a **new root node** `4`: point to the new node `6` and **reuse the left branch** `2`.
4. Return the new root reference; the caller retains both old and new roots if desired.

In a tree of height `h`, an insert/update following one search path typically creates at most **O(h)** new nodes, while branches off the path are reused. For a **balanced tree**, `h = O(log n)`; for an **unbalanced** binary search tree, `h` can grow to `O(n)`. Structural sharing by itself does not keep a tree balanced.

**Distinction:** *path copying* is a way of implementing persistence; *copy-on-write* is the principle of deferring copying until a write operation occurs. A copy-on-write buffer may retain only certain snapshots along specific ownership boundaries; it does not inherently offer an API for branching updates from any historical version like a fully persistent structure.

## 5. TypeScript Example: Immutable Search Tree

Let's write a self-contained runnable example to see clearly **which nodes are new and which nodes are shared**. The goal is the versioning and ownership mechanism, not building a production balanced search tree. Each node holds a safe-integer key, a string value, and references to child nodes.

### 5.1. Data types and node constructor

```ts
type Tree = Readonly<{
  key: number;
  value: string;
  left: Tree;
  right: Tree;
}> | null;

function node(
  key: number,
  value: string,
  left: Tree,
  right: Tree
): Exclude<Tree, null> {
  return Object.freeze({ key, value, left, right });
}

function find(tree: Tree, key: number): string | undefined {
  if (!Number.isSafeInteger(key)) {
    throw new RangeError("key must be a safe integer");
  }

  let current = tree;
  while (current !== null) {
    if (key === current.key) return current.value;
    current = key < current.key ? current.left : current.right;
  }
  return undefined;
}
```

This is a specialized tree: `key` is an integer and `value` is a string. These two types contain no mutable substructures, and every node created by `node()` is frozen with `Object.freeze`. Therefore, **if every node is created through this function and there are no external mutation sources**, branches can be safely shared. TypeScript's `Readonly` only enforces type checking at compile time; it does not freeze values received from JavaScript or through type casts.

### 5.2. Update operation producing a new version

```ts
function put(tree: Tree, key: number, value: string): Tree {
  if (!Number.isSafeInteger(key)) {
    throw new RangeError("key must be a safe integer");
  }

  function insert(current: Tree): Tree {
    if (current === null) {
      return node(key, value, null, null);
    }

    if (key === current.key) {
      return current.value === value
        ? current // Unchanged, so reuse the entire node
        : node(current.key, value, current.left, current.right);
    }

    if (key < current.key) {
      const newLeft = insert(current.left);
      return newLeft === current.left
        ? current
        : node(current.key, current.value, newLeft, current.right);
    }

    const newRight = insert(current.right);
    return newRight === current.right
      ? current
      : node(current.key, current.value, current.left, newRight);
  }

  return insert(tree);
}
```

`put` does not reassign any field of the input tree. It follows a single path, constructs nodes bottom-up, and returns a new root. The `newLeft === current.left` and `newRight === current.right` branches avoid allocating unnecessary nodes when an update does not change the value.

### 5.3. Observing old versions and shared references

```ts
const v0: Tree = null;
const v1 = put(
  put(put(v0, 4, "A"), 2, "B"),
  6,
  "C"
);
const v2 = put(v1, 6, "C-new");
const v3 = put(v1, 6, "C-other"); // Branches from v1

console.log(find(v1, 6)); // "C" — old version remains intact
console.log(find(v2, 6)); // "C-new"
console.log(find(v3, 6)); // "C-other"

if (v1 !== null && v2 !== null) {
  console.log(v1 === v2);           // false: new root created
  console.log(v1.left === v2.left); // true: left branch shared
  console.log(v1.right === v2.right); // false: modified branch recreated
}

const unchanged = put(v1, 6, "C");
console.log(unchanged === v1); // true: no new version allocated
```

In the example above, `v1`, `v2`, and `v3` access the immutable tree through different roots. `v2` and `v3` do not destroy `v1`. The `===` comparison only checks **reference identity**, useful for understanding structural sharing; in business APIs, content equality must be defined separately.

An important limitation: this tree **does not self-balance**. If ascending keys are inserted repeatedly, height can reach `n`, updates become linear, and deep recursion can overflow the stack. In real applications, use balanced trees, persistent vectors, HAMTs, or vetted libraries depending on access patterns.

## 6. Common Persistent Structures

The idea of structural sharing is not limited to binary trees. Many high-branching structures are designed to work with old versions while keeping access relatively fast:

| Structure | Core idea | Well-suited operations | Trade-offs |
| --- | --- | --- | --- |
| Immutable linked list | Create a new head node and share the old **tail** | Prepend `O(1)`, sequential traversal | Accessing index `i` usually requires `O(i)` |
| Persistent balanced search tree | Copy nodes along the search path, rebalance per algorithm | Key lookup and edit `O(log n)` | Many pointer nodes; locality may be worse than arrays |
| Branching persistent vector | Branches store multi-element blocks; update a partial path | Indexed read/update typically `O(log_B n)` | Must manage branch nodes and tail buffer; details depend on implementation |
| HAMT (*Hash Array Mapped Trie*) | Splits hashed keys into bit groups to branch and share nodes | Immutable Map/Set, efficient lookup/update in typical cases | Hashing, collisions, and allocations affect real cost |
| Rope / concatenation tree | Combines text segments and shares unchanged segments | Editing, slicing/joining large text | Requires tree balancing and conversion when rendering continuously |

Here `B` is the branching factor; higher-branching trees are usually shallower than binary trees. Still, **theoretical complexity alone is not enough to choose a structure**: allocation count, pointer overhead, CPU branch prediction, cache misses, GC characteristics, and key distribution also determine performance.

An immutable linked list example can be illustrated as:

```text
old = [B] -> [C] -> [D] -> null
new = [A] ----> old

new: A, B, C, D
old: B, C, D
```

The new node `A` points to the head of the old list; there is **no** need to copy `B`, `C`, `D`. However, appending at the end of a singly linked list holding only a head reference generally does not match the cost of prepending; per-structure characteristics matter more than the label `persistent`.

## 7. How Does Structural Sharing Differ from Shallow Copying?

Creating only a new outer object in JavaScript does not guarantee old data stays immutable:

```ts
const oldState = {
  userId: "U1",
  preferences: { theme: "light" },
};

const nextState = { ...oldState };
nextState.preferences.theme = "dark";

console.log(oldState.preferences.theme); // "dark" — aliasing bug
```

If `preferences` **is mutable**, callers must copy it before updating:

```ts
const safeNext = {
  ...oldState,
  preferences: {
    ...oldState.preferences,
    theme: "dark",
  },
};
```

In the first snippet, `oldState` was already mutated; `safeNext` only shows how to update properly **from an existing source**, not how to restore `oldState` after the bug. In practice, use the second update pattern from the start or keep shared nodes immutable.

**Intentional shallow copying at each changed layer** is also a form of path copying for small object trees. The difference from general-purpose persistent structures lies in **contracts and large-scale implementation**: a persistent library controls node creation, access operations, and branch sharing to preserve immutability across many versions; hand-written chains of spread operators easily miss a nested branch without strict ownership discipline and testing.

Even when the outer tree is immutable, values stored in leaves can still contain `Date`, `Map`, `Set`, `Uint8Array`, or objects that the caller continues mutating. To ensure old versions stay unchanged, use one of these approaches: defensively copy values on input, store genuinely immutable data, or transfer ownership in a controlled way. Standard `Object.freeze` only locks outermost fields; for types with internal state like `Date` or `Map`, their specific semantics must be considered.

## 8. When Are Persistent Data Structures Useful?

**Undo/redo and editors.** Each operation produces a new root; a stack/history only needs to keep references to the needed roots. If a user reverts to an older version and continues editing, a fully persistent structure naturally supports branching. A policy is needed to bound history or evict overly old roots.

**Snapshots serving multiple read steps.** A report, filter, and analyzer can read the same immutable version without interfering with each other. This makes it possible to model transformations as `newView = transform(oldView)`; resulting state is clearer than multiple tasks mutating a shared `Map`.

**Parallel and asynchronous processing.** Two workers can safely read immutable nodes, provided no write paths remain to the shared data. However, *publishing the current version*, resolving concurrent updates, and writing durable data still require synchronization/transactions; persistence alone does not solve lost updates.

**Testing and tracing.** You can retain `before` and `after` to compare outputs and simulate changes. Reference comparison helps identify reused branches, though it does not prove two trees with different roots have different contents. Verify invariants by business values.

**Auditable data.** Keeping multiple versions in RAM does not replace a secure audit log or durable persistence system. If legal or business rules require retaining history across restarts, design dedicated storage, version identifiers, schemas, and retention policies.

## 9. Memory and Time: Saving Work Does Not Mean Free

For a structure with `n` elements and `k` updates, we can make a rough comparison:

| Strategy | Work for one small change | Memory retaining history | Access characteristics |
| --- | --- | --- | --- |
| Full array copy on every edit | Typically `O(n)` elements copied | If keeping all versions: roughly `O(k·n)` references/values, depending on elements | Contiguous array, sequential reads usually cache-friendly |
| Balanced persistent tree with path copying | Typically `O(log n)` new nodes | Base tree `O(n)`, plus `O(k log n)` nodes if keeping `k` single updates | Tree lookup, more pointer indirection |
| In-place update on a mutable structure | Can be `O(1)` for indexed arrays, or structure-dependent | Does not keep history unless explicitly snapshotted | Fewer allocations when only current state is needed |

These expressions are **model estimates**: they assume each version modifies few elements, the tree is balanced, and no operation rewrites the entire dataset. If updating nodes in bulk, multiple versions still retain large amounts of data. `k` updates does not necessarily mean `k` retained versions: if old roots are dropped, the runtime can reclaim unreferenced data.

There are two common risks:

1. **Retaining roots too long:** a `history` variable storing all versions can prevent GC from reclaiming many old branches. A snapshot whose root looks tiny in reference size can still keep an entire large node graph alive behind it.
2. **Memory fragmentation:** many small objects and pointers can cause cache misses and increase GC pressure, performing worse than contiguous numeric arrays when scanning millions of elements. Reducing the count of copied elements does not guarantee shorter runtime.

Therefore, measure `allocations/update`, post-GC memory, update time, lookup time, sequential scan time, p95/p99 latency, and retained version count under representative workloads. Compare against mutable arrays/Maps with bounded snapshots; never assume persistent structures win every benchmark.

## 10. Connection to Batch Processing, ECS, and SIMD

Persistent structures fit when **multiple versions must coexist** or when an immutability contract helps prevent shared-state bugs. However, the hot path of a simulation, numeric table, or ECS may require updating millions of values in a single pass. If each element triggers a separate path-copying pass, allocation and node-access overhead can be too high.

A practical organization is keeping **immutable contracts at boundaries** while using mutable buffers with exclusive ownership inside the processing scope:

1. Receive a snapshot or base version and validate the data contract.
2. Group a batch's changes and execute them inside a data region **exclusively owned** by that step; or use the persistent library's *transient/builder* mode if supported.
3. Publish the result as a new immutable version, and stop mutating memory shared with readers.

Some persistent structure libraries offer a **transient** mode that lets you batch multiple edits and then produce an immutable version, avoiding rebuilding separate paths for every single element. This is a **library-specific feature**, not an automatic property of every persistent structure. Ensure the builder is never shared and is no longer used for writes once the result has been published.

In **ECS**, many systems scan component columns of uniform layout; **structure of arrays (SoA)** layout can improve locality. For **SIMD**, contiguous numeric data favors vectorization far more than pointer-heavy trees. You can use persistent structures to store configuration, entity lists, or boundary snapshots, while heavy numeric computations in batches can use contiguous arrays. **Business data representation** and **physical layout inside compute steps** can differ as long as conversions are measured and preserve contracts.

## 11. Testing Immutability and Structural Sharing

The most important tests come from the **update produces a new version** contract:

| Case | What to assert |
| --- | --- |
| Insert key into empty tree | New root contains key; `null` root is unchanged |
| Update value of an existing key | New version sees new value; old version keeps old value |
| Update one branch | Unrelated branches are shared by reference |
| Call `put` with value equal to old value | Returns the exact old root reference without allocating new nodes |
| Create `v2` and `v3` both from `v1` | Two independent branches; `v1` unchanged |
| Leaf values contain mutable objects | Contract rejects/blocks aliasing or copies/freezes at boundary |
| Pass non-safe-integer key | Fails precondition instead of building an invalid tree |
| Insert many keys in ascending order into unbalanced BST | Recognizes worst-case height and recursion limits |

Example adding assertions after the TypeScript code:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

assert(find(v1, 6) === "C", "v1 must keep old value");
assert(find(v2, 6) === "C-new", "v2 must have new value");
assert(find(v3, 6) === "C-other", "v3 must be independent of v2");
assert(find(v1, 2) === "B", "unmodified branch remains intact");
assert(put(v1, 6, "C") === v1, "noop should reuse root");

if (v1 !== null && v2 !== null) {
  assert(v1.left === v2.left, "left branch must be shared");
}
```

For general structures, add property-based tests: after a sequence of updates, every version still returns accurate values for the operations applied to it; dropping one root does not alter other roots. Performance tests should be separate, run with representative data distributions, and measure both allocations and latency.

## 12. Common Misconceptions

- **Thinking persistent means stored on disk:** persistence here only means **retaining access to old versions in memory**; durable persistence is a separate responsibility.
- **Keeping old versions while sharing mutable child objects:** old and new roots are pointless if both point to an internal object that gets mutated. Every shared part must be protected.
- **Using spread alone and calling it immutable:** single-layer spread does not copy nested branches.
- **Assuming every operation is `O(log n)`:** unbalanced trees can degrade to `O(n)`; different structures have different characteristics for lookup, insert, delete, and traversal.
- **Keeping all history forever:** each version's root keeps reachable nodes alive; you need history-pruning policies, cache bounds, and eviction rules.
- **Believing structural sharing solves concurrency on its own:** reading immutable data is usually safe, yet version publication, conflict resolution, and database updates still require coordination.
- **Optimizing for node count created while ignoring cache/GC:** arrays can scan faster than pointer-heavy trees; benchmarks must reflect real processing paths.
- **Putting persistent structures into every hot loop:** in batch/SIMD computations, contiguous mutable data with exclusive ownership is sometimes a better fit.

## 13. Applied Exercise

A task-board management application has 50,000 tasks. Each operation can change a task's status, add a new task, or undo multiple steps. The system also generates hourly reports and occasionally processes thousands of updates in one batch.

1. Design `createBoard()`, `updateTask(board, id, patch)`, and `getTask(board, id)` so updates produce a new board while the old board remains readable. Specify which data inside `patch` needs validation or defensive copying.
2. Propose how to store history for undo/redo and a policy for bounding version count. Explain what happens when a user edits from an older version, creating a new history branch.
3. Compare copying the entire task array against a persistent Map or balanced tree: number of elements copied, versions retained, per-element read cost, and full-scan cost.
4. If `Task` contains `labels: string[]`, identify aliasing risks and how to eliminate them. Prove with a test: editing a task in the new version does not change the task in the old version.
5. For a batch of 10,000 changes, describe an approach to group updates using an exclusively owned builder/transient or temporary mutable structure. Propose timing, allocation, and cache/GC metrics to inspect before selecting an approach.

**Self-check:** a proper update must produce a **new result** without **writing to old-version data**. Unchanged branches may be shared **if they are genuinely immutable**. Real cost depends on structure, operation distribution, number of still-referenced versions, and memory layout.

**Key takeaway:** structural sharing is a way to share **unchanged parts of data** across multiple versions; persistent data structures preserve the ability to read old versions after updates. Combining clear ownership contracts with transformations that return new results makes designs easier to understand and test. Evaluate access time, allocations, locality, history memory retention, and batch/SIMD requirements before applying them to high-performance paths.
