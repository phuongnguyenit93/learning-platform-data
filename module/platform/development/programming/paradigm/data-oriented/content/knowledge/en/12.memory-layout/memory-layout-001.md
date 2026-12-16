# Object Graphs, Indirection, and Scattered Data

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain **object graphs** and distinguish domain relationships from links via **in-memory references**.
2. Describe **indirection** and **pointer chasing**: why accessing `a.next.next.value` can be more expensive than scanning a contiguous data region, even with the same number of computational steps.
3. Recognize the impact of **cache lines, locality, working set, TLB, allocation, and garbage collection** when objects are scattered across the heap.
4. Compare object graphs with **record arrays, ID + lookup tables, edge lists, adjacency lists, and Compressed Sparse Row (CSR)**; determine when each layout makes sense.
5. Write TypeScript examples that build the same graph from contracted data, handle cyclic graphs with iterative algorithms, and create a **CSR structure using typed arrays**.
6. Weigh trade-offs across **correctness, immutability, scattered data, random access, ease of change, and performance**, without assuming SoA/CSR is always faster than objects.
7. Build a fair benchmark that separates **layout conversion cost**, **query cost**, peak memory, and **end-to-end time**.

---

## 1. Why Is an Object Graph a Memory Layout Problem?

In business software, models often represent data using objects that reference one another:

- An `Order` holds a reference to a `Customer`.
- An `Order` has an array of `OrderLine`.
- Each `OrderLine` points to a `Product`.
- A `User` has a `manager`; the manager in turn holds a list of employees.
- A dependency graph contains `Task`s; each task points to subsequent tasks.

This representation has an advantage: **field names are close to the domain language**, and code navigating from one relationship to the next is very intuitive.

```typescript
type Category = {
  id: string;
  title: string;
  parent: Category | null;
  children: Category[];
};

const root: Category = {
  id: "all",
  title: "All",
  parent: null,
  children: []
};

const books: Category = {
  id: "books",
  title: "Books",
  parent: root,
  children: []
};

root.children.push(books);
console.log(root.children[0].parent === root); // true
```

However, these objects are **not necessarily placed next to each other in RAM**. One object may hold a reference to another object; the CPU must find or load the next object before knowing which value to read. With millions of objects and deep traversal paths, allocation overhead, cache misses, and chasing references can become substantial.

**This is not an argument against object-oriented programming.** A small, infrequently traversed object graph is a completely reasonable model. This lesson focuses on when **actual access patterns** make data layout more important than the naturalness of object relationships.

In the spirit of **Data-Oriented Programming (DOP)**, data and processing have explicit contracts; from a **Data-Oriented Design (DOD)** perspective, we also ask: *which bytes does the hot path need, in what order, and through how many levels of indirection must the hardware fetch them?*

### 1.1. A Logical Graph Differs from Physical Byte Layout

Consider a category tree:

```mermaid
flowchart TB
    A["Root Category"] --> B["Books"]
    A --> C["Stationery"]
    B --> D["Technical Books"]
    B --> E["Novels"]
```

The diagram describes **logical relationships**. It does not say that the nodes sit on the same cache line, the same memory page, or even the same allocation region.

You can construct that exact diagram using:

- Individual objects with `children` fields containing references.
- An array of objects with `parentId`.
- Numeric IDs and an index lookup table.
- Contiguous arrays holding children and the start position of each child list.
- Structures in a database, read into a projection tailored to a single use case.

All can represent the same relationships while having different **access paths and update costs**.

## 2. Three Conceptual Levels: Relationship, Reference, and Address

To avoid confusion, distinguish:

| Level | Question | Example |
|---|---|---|
| **Domain relationship** | How does node A relate to B? | "A category has a parent category" |
| **In-program reference** | From A, how does code find B? | `a.parent` or `byId.get(a.parentId)` |
| **Physical memory location** | Where does B's data reside when the CPU reads it? | Near A, in another cache, or needing DRAM access? |

A JavaScript reference is a language-level concept. It is **not guaranteed** to be a raw machine address you can read directly, and the runtime may use pointer compression, hidden classes, object movement, or other internal representations. We use the term **pointer chasing** to describe the performance pattern of having to access memory regions sequentially through references.

### 2.1. Object Graph Form

```typescript
type Employee = {
  id: string;
  manager: Employee | null;
};

const ceo: Employee = { id: "E-0", manager: null };
const lead: Employee = { id: "E-1", manager: ceo };
const dev: Employee = { id: "E-2", manager: lead };

console.log(dev.manager?.manager?.id); // "E-0"
```

Logically, you must read `dev.manager` to find the manager object, then read `lead.manager` to reach the next level. In machine code, the runtime may optimize steps, yet the **data dependency** between reads remains a factor to consider.

### 2.2. ID and Lookup Table Form

```typescript
type EmployeeRow = Readonly<{
  id: string;
  managerId: string | null;
}>;

const employees: ReadonlyArray<EmployeeRow> = [
  { id: "E-0", managerId: null },
  { id: "E-1", managerId: "E-0" },
  { id: "E-2", managerId: "E-1" }
];

const byId = new Map(employees.map(row => [row.id, row] as const));

const engineer = byId.get("E-2");
const manager = engineer?.managerId
  ? byId.get(engineer.managerId)
  : undefined;
```

This approach is not automatically faster: a `Map.get` has overhead, hashing, key comparison, and potentially scattered memory accesses. However, it **decouples identity from object location**, making it easier to build projections or change the internal layout later.

### 2.3. Dense Index Form

If all employees of a snapshot are numbered `0, 1, ..., N-1`, relationships can be represented using an integer index:

```typescript
const managerIndex = new Int32Array([-1, 0, 1]);
// index 0 has no manager, index 1 -> 0, index 2 -> 1.

function findGrandManager(index: number): number {
  const manager = managerIndex[index];
  return manager >= 0 ? managerIndex[manager] : -1;
}

console.log(findGrandManager(2)); // 0
```

Numeric data in a typed array has an explicit layout, but reading `managerIndex[manager]` still **depends on the result of the previous read**. A contiguous layout reduces some costs; it **does not eliminate all dependencies**.

Integer indices also require lifecycle rules: when an entity is deleted and a slot is reused, an old index can point to the wrong new object. In long-lived systems, use **stable IDs**, or **handles consisting of index + generation/version** when reusing slots.

## 3. The Cost of Indirection

**Indirection** occurs when we do not access the final data directly, but instead go through one or more levels of reference:

```text
Direct access by index:
buffer[i] -> a location computed from base + offset

Graph traversal:
node -> children array -> child reference -> child object -> payload

Lookup by ID:
id -> hash/index lookup -> record -> a field of the record
```

Each indirection step may involve:

1. Reading a reference or index.
2. Determining where the next data region lives.
3. Waiting for cache/TLB or memory to serve it if that region is not ready.
4. Reading the needed field of the target object.
5. Continuing to the next step.

If the next step's address is **only known after the current step completes**, it is hard for the CPU to issue multiple memory requests in parallel along the same dependency chain.

### 3.1. Asymptotic Complexity Does Not Tell the Full Cost

| Pattern | Typical Algorithmic Cost | Possible Hardware Issue |
|---|---|---|
| Scanning a contiguous `Float64Array` | \(O(N)\) | Bandwidth-bound for large sets |
| Scanning an array of one million objects | \(O(N)\) | Reading the reference array and object payloads elsewhere |
| Following `node.next` one million times | \(O(N)\) | Dependent load chain, pointer chasing |
| Looking up `Map` for millions of IDs | Expected near \(O(1)\)/lookup | Hashing, metadata, unpredictable accesses, cache misses |
| Traversing CSR adjacency | \(O(V+E)\) for full-graph traversal | Edges are contiguous; node value accesses may be non-sequential |

The table describes **likelihoods**, not absolute speed guarantees. A small graph that fits entirely in cache can run very fast; a huge contiguous array can still be limited by DRAM bandwidth.

### 3.2. Visual Example of Memory Paths

```mermaid
flowchart LR
    subgraph G["Object graph: locations may be scattered"]
      A["Node A"] --> B["Node B"]
      B --> C["Node C"]
      C --> D["Node D"]
    end
    subgraph F["Flat data: regular regions"]
      I["indices: 0 1 2 3"]
      W["weights: 2 3 5 7"]
      O["offsets: 0 1 2 3 3"]
    end
```

The diagram is only an **illustrative model**. Objects are not always far apart, and array-based data is not always in L1. The advantage of a flat form is that **address relationships and the number of bytes to read are easier to control**.

## 4. Cache Lines, Locality, and Scattered Data

CPUs typically transfer data between memory and caches in **blocks**, not necessarily one 4- or 8-byte field at a time. Many common CPUs use **64-byte** cache lines, though this is an illustrative value rather than a universal spec across every architecture.

Suppose a contiguous region holds 16 float32 numbers (4 bytes each). With a 64-byte cache line and proper alignment conditions, one line can hold 16 numbers. As a loop reads the 16 numbers sequentially, nearby data is likely already loaded in the same block.

Conversely, if each node holds a 4-byte `weight` field but nodes reside on different cache lines, a single read of `weight` may cause the hardware to bring in many bytes that the processing loop never uses.

### 4.1. Three Forms of Locality

- **Spatial locality:** the bytes needed reside close to each other in address space.
- **Temporal locality:** a recently read data region will soon be reused.
- **Instruction locality:** repeated execution code often benefits from the instruction cache; though this lesson focuses on data caches, it still affects loops.

Organizing data along the access path to **make locality more likely** is a central idea of DOD. However, if an API only reads a single five-line order, converting the entire model into flat structures is very likely not worth the design cost.

### 4.2. Working Set and Hot Data Volume

The **working set** is the set of data accessed repeatedly over a period of time. If a system only needs `positionX` and `velocityX` to update millions of entities, while each entity also holds a name, metadata, and history, most unused fields become **cold data**.

Hot/cold field splitting can separate them:

```text
Hot data (scanned continuously):
entityIndex[] | positionX[] | velocityX[]

Cold data (looked up only when needed):
Map<entityId, { displayName, note, metadata }>
```

Splitting reduces unnecessary reads on the hot path, but requires an **entityIndex ↔ entityId** contract and update/delete rules so data does not go out of sync.

### 4.3. TLB and Memory Pages

CPUs use the **TLB** to cache virtual-to-physical address translations. When a graph spans very many pages, beyond data-cache misses, **TLB misses** and page-table walk work can also appear.

- **Data-cache miss:** a needed cache line is absent from the cache level being checked.
- **TLB miss:** an address translation is absent from the TLB.
- **Page fault:** the virtual memory mechanism must handle a page condition, sometimes involving the OS or I/O.

These three events are **not synonymous**. You should not claim that every read of a scattered node causes a page fault or SSD access. What to remember is that a large footprint and scattered access patterns can hit **multiple layers of memory cost**.

### 4.4. Random Reads Can Still Be the Right Requirement

A social network graph, routing graph, or dependency graph often must follow data-driven edges. You cannot "turn everything into sequential scans" and still solve every problem.

Proper optimization means **reducing unnecessary overhead** in the parts you can control:

- Assigning dense numeric IDs for a snapshot.
- Using contiguous adjacency to scan a node's edges.
- Separating cold payloads from fields needed for traversal.
- Batching instead of making a remote call per edge.
- Reordering or partitioning the graph when the problem allows and measurements show a benefit.

## 5. Issues Specific to Object Graphs: Identity, Aliasing, and Cycles

Performance cost is only one side. An object graph can make **mutable state hard to control** if multiple places share references.

### 5.1. Aliasing: Two Paths to the Same Object

```typescript
type MutableProduct = {
  sku: string;
  priceVnd: number;
};

type MutableLine = {
  product: MutableProduct;
  quantity: number;
};

const product: MutableProduct = {
  sku: "BOOK-7",
  priceVnd: 50_000
};

const orderA: MutableLine = { product, quantity: 1 };
const orderB: MutableLine = { product, quantity: 2 };

orderA.product.priceVnd = 100_000;
console.log(orderB.product.priceVnd); // 100000
```

Both orders hold the same `product` reference. A write through `orderA` affected the read path of `orderB`.

This may be **correct** if both must reflect the current catalog price, but **wrong** if you need to preserve the price at order time. The core issue is **data contract and ownership**, not just memory size.

For historical invoicing, store a **unit-price snapshot** in the order line. To read the current catalog, hold `productId` and look up the appropriate catalog snapshot.

### 5.2. Cycles and Limits of Recursive Traversal

```typescript
type Person = {
  id: string;
  friends: Person[];
};

const a: Person = { id: "A", friends: [] };
const b: Person = { id: "B", friends: [a] };
a.friends.push(b);

// a -> b -> a forms a cycle.
```

A recursive function without a `visited` set can run forever on a cyclic graph. Even on an acyclic graph with large depth, recursion can overflow the call stack.

For general graph traversal, you should have:

- A **set of visited nodes** or visited IDs.
- An **explicit queue/stack** when depth is not safely bounded.
- A clear rule on whether reaching the same node via multiple paths counts **once** or **per path**.
- Stop bounds when input is too large or violates the contract.

### 5.3. JSON and Cyclic Object Graphs

`JSON.stringify(a)` on a cyclic object graph `a ↔ b` will fail without custom conversion logic. The reason is that JSON represents trees of objects/values, not an arbitrary heap-like object reference system.

A data form using **IDs and edge lists** serializes cleanly and explicitly:

```json
{
  "nodes": [
    { "id": "A", "friendIds": ["B"] },
    { "id": "B", "friendIds": ["A"] }
  ]
}
```

Thus the graph still has cycles in its **logical relationships**, while the wire representation needs no infinite object nesting.

### 5.4. Shallow Copy, Deep Copy, and Structural Sharing

`{ ...graphRoot }` only copies the outermost object. If `children` or `friends` are shared, mutating nested elements still affects the old snapshot.

Deep-copying an entire large graph can cost substantial RAM/CPU, must handle cycles, and must preserve **reference identity** for nodes pointed to from multiple places.

One option is:

1. Use stable IDs or dense indices for relationships.
2. Copy only changed containers/records.
3. Keep unchanged parts via **structural sharing** when the contract forbids mutation through aliases.
4. Publish the new snapshot once all invariants are verified.

Do not assume copy-on-write or immutable updates are always faster than mutation: cost depends on write count, retained versions, and storage structure.

## 6. JavaScript/TypeScript: Do Not Infer Physical Addresses from Data Types

In this lesson, examples use TypeScript. Key distinctions:

| Representation | What You Can Assume | What You Should Not Assume |
|---|---|---|
| `{ x, y }` object | Has fields per JS semantics | Object is exactly 16 bytes, adjacent to the next object |
| `Array<Node>` | Has indices and element order | All `Node`s sit contiguously like C structs |
| `Map<string, Node>` | Key lookup and insertion-order iteration per JS Map | Implemented as one specific hash table, one cache line per lookup |
| `Float64Array` | Elements are float64, contiguous typed-array data region | Guaranteed to stay in L1 or every arithmetic op is lossless |
| `Uint32Array` | Elements are 32-bit unsigned integers | Sufficient to represent every ID or index of any arbitrary system |
| `Readonly<T>` | Restricts assignment at TypeScript level | Runtime freezing or preventing mutable aliases |
| `Object.freeze(obj)` | Protects direct properties of the object at runtime per JS contract | Automatically makes all linked objects/typed arrays deeply immutable |

A modern JavaScript engine may use:

- Hidden classes/shapes to optimize property access.
- Inline caches for repeated property accesses.
- Custom object layouts and pointer compression.
- A garbage collector that can move/compact objects.
- A JIT that can inline, eliminate allocations, or optimize loops under certain conditions.

These optimizations make it **impossible to deduce exact cache-miss counts from TypeScript lines**. To know real performance, use a profiler and benchmarks on the target runtime.

### 6.1. Allocation and GC

One million node objects may require one million node data regions, not counting child arrays, lookup tables, ID strings, and metadata. The difference between an object array and a typed array is not just payload bytes, but also:

- Number of allocations.
- Number of references GC must trace.
- Retained heap size.
- Scatter along the read path.
- Cost of building and freeing the model.

Yet "many objects = guaranteed slow" is false. The runtime can optimize aggressively and a small structure may fit entirely in cache. **Measurements and access patterns** decide.

## 7. Choosing a Graph Representation by Operation

| Representation | Neighbor Access | Overhead / Advantages | Suitable Cases |
|---|---|---|---|
| **Object references** | `node.next`, `node.children` | Easy to edit, intuitive API; aliasing, object overhead | Small graphs or continuously changing structure |
| **ID + Map** | `byId.get(id)` | Decouples identity; Map has metadata/hash cost | Business logic, APIs, moderate sets, lookup-heavy |
| **Array-based adjacency list** | `neighborsByIndex[i]` | Groups edges per node; each list has a container | Medium graphs, relatively easy updates |
| **Edge list** | Array of `(from,to)` pairs | Simple for import, batch edge processing | Streaming edges, sort/group, analytics |
| **CSR (Compressed Sparse Row)** | `neighbors[offsets[i] ... offsets[i+1])` | Contiguous edges, few containers; awkward edge updates | Relatively static graphs, many traversals |
| **Adjacency matrix** | `matrix[i][j]` or bitset | Index-based edge check; requires \(O(V^2)\) cells | Small/dense graphs, many membership queries |

**Choose based on workload:**

- Are edges **frequently added/removed**? A mutable adjacency list can be more convenient than rebuilding CSR.
- Is the graph **sparse** (\(E\) much smaller than \(V^2\)) or **dense**?
- Do you traverse all edges many times, or only look up one node per request?
- Must it be serialized over the network, shared across processes, or persisted?
- Must multiple historical versions be retained?
- Does the data exceed RAM limits and require chunked/streaming processing?

### 7.1. Object Graph Does Not Mean "Distributed Data" in Every Sense

The word "scattered" (*phân tán*) in this lesson's title mainly refers to **objects not guaranteed to sit next to each other in memory** (*scattered memory layout*). It does **not** automatically mean a **distributed system** running across multiple machines.

Two concepts must be separated:

- **Scattered in RAM:** locality, indirection, GC, cache/TLB.
- **Distributed across machines/services:** network latency, serialization, RPC, consistency, partial failure.

If reading a relationship from an in-RAM object turns into an API call to fetch a node from another service, cost is usually dominated by **network/I/O and consistency protocols**, not just cache misses.

## 8. Running Example: A Job Dependency Graph Model

We build a **directed** graph for jobs in a pipeline. Each node has:

- `id`: a stable identifier within the snapshot.
- `costUnits`: a non-negative integer describing cost or work units, just to illustrate summation.
- `nextIds`: list of reachable node IDs.

A graph may contain cycles. Problem: **starting from node A, what is the total `costUnits` of distinct reachable nodes?**

We will write two representations:

1. **Object graph** where `next` is an array of object references.
2. **CSR** with numeric arrays `offsets`, `neighbors`, and `costUnits`.

Both use **the same validated data rows**; comparing results verifies correctness before measuring performance.

### 8.1. Raw Data and Error Contract

The TypeScript snippets from `8.1` to `8.7` are written in sequence so they can be combined into a single file.

```typescript
type JobRow = Readonly<{
  id: string;
  costUnits: number;
  nextIds: ReadonlyArray<string>;
}>;

type GraphErrorCode =
  | "INVALID_SHAPE"
  | "INVALID_ID"
  | "INVALID_WEIGHT"
  | "DUPLICATE_ID"
  | "MISSING_REFERENCE"
  | "DUPLICATE_EDGE"
  | "TOO_LARGE"
  | "ROOT_NOT_FOUND"
  | "SUM_OVERFLOW";

type GraphIssue = Readonly<{
  code: GraphErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issue: GraphIssue }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure<T = never>(
  code: GraphErrorCode,
  path: string,
  message: string
): Result<T> {
  return { ok: false, issue: { code, path, message } };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validGraphId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length > 0 &&
    value.length <= 128 &&
    value.trim() === value;
}

function validCostUnits(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= 2_147_483_647;
}
```

Restricting `costUnits` to the signed 32-bit integer range allows using `Int32Array` without representation overflow. The value 2,147,483,647 is a data-type bound for the example, **not a general business rule**.

### 8.2. Validating Input Data at the Boundary

Do not use `JSON.parse(text) as JobRow[]` instead of runtime validation: a TypeScript cast does not verify the payload.

```typescript
function parseJobRows(raw: unknown): Result<ReadonlyArray<JobRow>> {
  if (!Array.isArray(raw)) {
    return failure(
      "INVALID_SHAPE",
      "$",
      "Graph must be an array of records."
    );
  }

  // Illustrative limit to prevent excessive allocation from arbitrary input.
  if (raw.length > 1_000_000) {
    return failure(
      "TOO_LARGE",
      "$",
      "Exceeded allowed node count in example."
    );
  }

  const rows: JobRow[] = [];

  for (let i = 0; i < raw.length; i++) {
    const entry: unknown = raw[i];
    const path = "$[" + i + "]";

    if (!isRecord(entry)) {
      return failure(
        "INVALID_SHAPE",
        path,
        "Each node must be an object."
      );
    }

    if (!validGraphId(entry.id)) {
      return failure(
        "INVALID_ID",
        path + ".id",
        "ID must be a normalized string, 1–128 characters long."
      );
    }

    if (!validCostUnits(entry.costUnits)) {
      return failure(
        "INVALID_WEIGHT",
        path + ".costUnits",
        "costUnits must be an integer in the non-negative int32 range."
      );
    }

    if (!Array.isArray(entry.nextIds)) {
      return failure(
        "INVALID_SHAPE",
        path + ".nextIds",
        "nextIds must be an array."
      );
    }

    const nextIds: string[] = [];
    for (let j = 0; j < entry.nextIds.length; j++) {
      const nextId: unknown = entry.nextIds[j];
      if (!validGraphId(nextId)) {
        return failure(
          "INVALID_ID",
          path + ".nextIds[" + j + "]",
          "Invalid edge ID."
        );
      }
      nextIds.push(nextId);
    }

    rows.push({
      id: entry.id,
      costUnits: entry.costUnits,
      nextIds
    });
  }

  return success(rows);
}
```

The function checks **shape, representation range, ID length, and node count limit**. It does not yet verify whether target IDs exist or whether edges duplicate: that is the **referential integrity** check when building the graph.

For truly untrusted data, you should also enforce limits on **total payload size, total edge count, depth, and processing deadline** right at the adapter/serializer. The example only checks the edge limit when building CSR in the next step.

### 8.3. Building an Object Graph with Direct References

The builder uses **local** mutation to wire edges after all nodes have been created. It does not publish the graph if duplicate IDs or missing references are detected.

```typescript
type ObjectJob = Readonly<{
  id: string;
  costUnits: number;
  next: ReadonlyArray<ObjectJob>;
}>;

type DraftJob = {
  id: string;
  costUnits: number;
  next: DraftJob[];
};

function buildObjectGraph(
  rows: ReadonlyArray<JobRow>
): Result<ReadonlyMap<string, ObjectJob>> {
  const byId = new Map<string, DraftJob>();

  for (const row of rows) {
    if (byId.has(row.id)) {
      return failure(
        "DUPLICATE_ID",
        row.id,
        "An ID may only have one node."
      );
    }
    byId.set(row.id, {
      id: row.id,
      costUnits: row.costUnits,
      next: []
    });
  }

  for (const row of rows) {
    const node = byId.get(row.id)!;
    const seen = new Set<string>();

    for (const nextId of row.nextIds) {
      if (seen.has(nextId)) {
        return failure(
          "DUPLICATE_EDGE",
          row.id,
          "Duplicate edge in nextIds."
        );
      }
      seen.add(nextId);

      const target = byId.get(nextId);
      if (target === undefined) {
        return failure(
          "MISSING_REFERENCE",
          row.id,
          "Edge points to a non-existent ID."
        );
      }
      node.next.push(target);
    }
  }

  return success(byId);
}
```

**Note:** `ReadonlyMap` and `ReadonlyArray` are TypeScript boundary contracts; internal objects and Maps are **not frozen at runtime**. The function is safe under a "builder is sole owner, consumer is read-only" model as long as nobody casts or uses mutable aliases to mutate the graph.

If you need runtime mutation resistance as well, encapsulate references, expose truly read-only APIs, create snapshots, or use a library/strategy suited for cyclic graphs.

### 8.4. Traversing the Object Graph Non-Recursively

We use BFS with a **head index** queue, avoiding repeated `Array.shift()`. A `Set<ObjectJob>` handles cycles and adds each node's cost only once.

```typescript
function sumReachableObject(
  graph: ReadonlyMap<string, ObjectJob>,
  rootId: string
): Result<number> {
  const root = graph.get(rootId);
  if (root === undefined) {
    return failure(
      "ROOT_NOT_FOUND",
      rootId,
      "Root node does not exist."
    );
  }

  const visited = new Set<ObjectJob>([root]);
  const queue: ObjectJob[] = [root];
  let head = 0;
  let total = 0;

  while (head < queue.length) {
    const node = queue[head++];

    if (!Number.isSafeInteger(total + node.costUnits)) {
      return failure(
        "SUM_OVERFLOW",
        node.id,
        "Sum exceeds safe integer range."
      );
    }
    total += node.costUnits;

    for (const next of node.next) {
      if (visited.has(next)) continue;
      visited.add(next);
      queue.push(next);
    }
  }

  return success(total);
}
```

**The visited set matters:** if A points to B and C, and both B and C point to D, we add D **once**. If the problem requires summing costs **per path**, that is a completely different contract, especially with cycles.

**Memory access path:** each read of `node.next` fetches the reference array; then reads each `ObjectJob` to get its cost and next edge list. Objects can be scattered; `queue` and `visited` also incur extra containers/allocations.

### 8.5. CSR: Storing Adjacency Lists in Numeric Arrays

**Compressed Sparse Row (CSR)** for a directed graph typically uses:

- `offsets`: `V + 1` elements. Edges of node `i` lie in `neighbors[offsets[i] ... offsets[i+1])`.
- `neighbors`: `E` elements of target node indices, with edges of each node sitting adjacent in the array.
- `costUnits`: a cost column indexed by node index.
- `idToIndex`: maps external IDs to dense indices in the snapshot.

Example graph:

```text
A -> B, C
B -> D
C -> D
D -> A
E -> (no edges)

Index:      A=0, B=1, C=2, D=3, E=4
offsets:    [0, 2, 3, 4, 5, 5]
neighbors:  [1, 2, 3, 3, 0]

A: neighbors[0..2) = [1, 2] => B, C
B: neighbors[2..3) = [3]    => D
C: neighbors[3..4) = [3]    => D
D: neighbors[4..5) = [0]    => A
E: neighbors[5..5) = []     => empty
```

CSR generally allows reading a node's edge list as **one contiguous slice**, reducing per-list objects/containers. However, target indices in `neighbors` can still jump randomly when reading `costUnits[neighbor]`. Thus CSR **reduces certain kinds of indirection**, without turning every graph traversal into purely sequential access.

### 8.6. Building CSR with Index and Reference Validation

```typescript
type CsrGraph = Readonly<{
  idToIndex: ReadonlyMap<string, number>;
  ids: ReadonlyArray<string>;
  offsets: Uint32Array;
  neighbors: Uint32Array;
  costUnits: Int32Array;
}>;

function buildCsrGraph(
  rows: ReadonlyArray<JobRow>
): Result<CsrGraph> {
  const n = rows.length;
  if (n > 1_000_000) {
    return failure(
      "TOO_LARGE",
      "$",
      "Exceeded node limit in example."
    );
  }

  const idToIndex = new Map<string, number>();

  for (let i = 0; i < n; i++) {
    const id = rows[i].id;
    if (idToIndex.has(id)) {
      return failure(
        "DUPLICATE_ID",
        id,
        "An ID may only have one node."
      );
    }
    idToIndex.set(id, i);
  }

  const offsets = new Uint32Array(n + 1);
  const costUnits = new Int32Array(n);
  let edgeTotal = 0;

  // Pass 1: validate and compute start positions for each edge list.
  for (let i = 0; i < n; i++) {
    const row = rows[i];
    const seen = new Set<string>();

    for (const nextId of row.nextIds) {
      if (seen.has(nextId)) {
        return failure(
          "DUPLICATE_EDGE",
          row.id,
          "Duplicate edge in nextIds."
        );
      }
      seen.add(nextId);

      if (!idToIndex.has(nextId)) {
        return failure(
          "MISSING_REFERENCE",
          row.id,
          "Edge points to a non-existent ID."
        );
      }
    }

    edgeTotal += row.nextIds.length;
    if (edgeTotal > 5_000_000) {
      return failure(
        "TOO_LARGE",
        row.id,
        "Exceeded edge limit in example."
      );
    }

    offsets[i + 1] = edgeTotal;
    costUnits[i] = row.costUnits;
  }

  // Pass 2: write edges into a contiguous region.
  const neighbors = new Uint32Array(edgeTotal);

  for (let i = 0; i < n; i++) {
    let cursor = offsets[i];

    for (const nextId of rows[i].nextIds) {
      neighbors[cursor++] = idToIndex.get(nextId)!;
    }
  }

  return success({
    idToIndex,
    ids: rows.map(row => row.id),
    offsets,
    neighbors,
    costUnits
  });
}
```

In the example pipeline, `parseJobRows` is the boundary ensuring `costUnits` is in int32 range and `nextIds` has the right type. `buildCsrGraph` takes **validated input**. If the application allows other code to call the builder directly with untrusted data, that public entry point must enforce the contract too.

**Typed array limits:** `Uint32Array` encodes 32-bit unsigned indices; a graph exceeding the index range or memory/runtime limits needs a different representation. The example caps itself at one million nodes / five million edges, far below the maximum range, to focus on the concepts and reduce risk of oversized allocations.

### 8.7. Traversing CSR and Handling Cycles

```typescript
function sumReachableCsr(
  graph: CsrGraph,
  rootId: string
): Result<number> {
  const root = graph.idToIndex.get(rootId);
  if (root === undefined) {
    return failure(
      "ROOT_NOT_FOUND",
      rootId,
      "Root node does not exist."
    );
  }

  const nodeCount = graph.costUnits.length;
  const visited = new Uint8Array(nodeCount);
  const queue = new Uint32Array(nodeCount);

  let head = 0;
  let tail = 0;
  let total = 0;

  visited[root] = 1;
  queue[tail++] = root;

  while (head < tail) {
    const node = queue[head++];

    if (!Number.isSafeInteger(total + graph.costUnits[node])) {
      return failure(
        "SUM_OVERFLOW",
        graph.ids[node],
        "Sum exceeds safe integer range."
      );
    }
    total += graph.costUnits[node];

    const start = graph.offsets[node];
    const end = graph.offsets[node + 1];

    for (let pos = start; pos < end; pos++) {
      const next = graph.neighbors[pos];
      if (visited[next] !== 0) continue;

      visited[next] = 1;   // Mark when pushing into queue.
      queue[tail++] = next;
    }
  }

  return success(total);
}
```

**Why can't the queue overflow `nodeCount`?** Each node is pushed into the queue **at most once** because `visited` is marked right before enqueueing. This relies on valid CSR invariants: edge indices fall within `0..nodeCount-1` and there are no concurrent modifications to the buffers.

`Uint8Array` stores one byte per visited flag and `Uint32Array` stores queue indices. This avoids allocating a wrapper object per queue item; even so, it still needs \(O(V)\) memory for visited and queue per BFS pass.

If you want to reuse buffers across multiple BFS calls, you must define **ownership**, lifecycle, how to reset `visited`, and whether multiple requests run concurrently. Avoid sharing a mutable `visited` array across requests without synchronization.

### 8.8. Running Both Representations on the Same Data

```typescript
const rawGraph: unknown = [
  { id: "A", costUnits: 10, nextIds: ["B", "C"] },
  { id: "B", costUnits: 20, nextIds: ["D"] },
  { id: "C", costUnits: 30, nextIds: ["D"] },
  { id: "D", costUnits: 40, nextIds: ["A"] },
  { id: "E", costUnits: 50, nextIds: [] }
];

const parsed = parseJobRows(rawGraph);

if (!parsed.ok) {
  console.error(parsed.issue);
} else {
  const objectGraph = buildObjectGraph(parsed.value);
  const csrGraph = buildCsrGraph(parsed.value);

  if (objectGraph.ok && csrGraph.ok) {
    const a = sumReachableObject(objectGraph.value, "A");
    const b = sumReachableCsr(csrGraph.value, "A");

    console.log(a); // { ok: true, value: 100 }
    console.log(b); // { ok: true, value: 100 }
  }
}
```

Node `E` is unreachable from `A`, so it is not added. The cycle `D → A` does not loop infinitely thanks to `visited`. Both traversals compute \(10+20+30+40=100\).

**Matching sums do not prove both implementations are always right.** Add tests for empty graphs, missing roots, duplicate edges, missing references, self-loops, multiple paths to one node, very deep graphs, and sums exceeding safe integer range.

## 9. Complexity Analysis: Neither Objects nor CSR Have Magic Big-O

Suppose:

- \(V\) is the number of nodes.
- \(E\) is the number of edges.
- The graph is valid and map lookups have expected average cost near \(O(1)\).

| Task | Object Graph | CSR |
|---|---|---|
| Build from ID + edge lists | Expected \(O(V+E)\) | Expected \(O(V+E)\), plus several data passes |
| BFS traversal from one node | \(O(V_r+E_r)\) over reachable portion | \(O(V_r+E_r)\) over reachable portion |
| Find node by ID | Map key lookup, expected near \(O(1)\) | Map ID → index, expected near \(O(1)\) |
| Scan all edges of a node | Array of references to objects | Contiguous slice in `neighbors` |
| Add/remove edges | Can update the node's reference array | Often requires shifting data or rebuilding |
| Keep old snapshot | Needs ownership/copy/structural sharing | Can publish new buffers, though copy cost is high |
| Payload layout | Runtime-managed objects, possibly scattered | Fixed-width typed arrays |
| Metadata / overhead | Node objects, child arrays, references, Map, GC | Offsets, neighbor indices, IDs/Map, build buffers |

**Key point:** both remain \(O(V+E)\) for a full-graph BFS. CSR can reduce constant factors and improve edge locality; however, if the graph is small or edges change constantly, build/conversion cost can make the object approach more efficient or easier to maintain.

### 9.1. Byte Calculation Example for CSR Columns

For a graph with \(V=1,000,000\) nodes and \(E=4,000,000\) edges, using:

- `offsets: Uint32Array(V + 1)` → \(4(V+1)=4,000,004\) bytes.
- `neighbors: Uint32Array(E)` → \(4E=16,000,000\) bytes.
- `costUnits: Int32Array(V)` → \(4V=4,000,000\) bytes.

Total numeric payload of the **three main CSR buffers**:

\[
M_{\text{CSR-core}}=4(V+1)+4E+4V
\]

\[
=24,000,004\text{ bytes}\approx24\text{ MB (decimal)}
\]

**This figure excludes**:

- `idToIndex` and `ids` strings, as well as source arrays and objects.
- `ArrayBuffer`/typed-array view and runtime overhead.
- Temporary memory used by the builder.
- BFS memory: `visited` at 1 byte/node and `queue` at 4 bytes/node → roughly **5 MB** more for a full-scale BFS.
- Old CSR versions if readers still hold snapshots.

Thus around **29 MB** is only the payload of the three main buffers plus `visited`/`queue` for this example, **not peak RSS or total process heap**. If both the object graph, source data, and CSR are held simultaneously for comparison, peak memory can be considerably larger.

### 9.2. When Is Building CSR Worth the Cost?

Building CSR adds extra passes and allocations. If a request only visits 5 nodes, using system-wide CSR may be wasteful.

CSR is worth considering if:

- The graph is relatively stable.
- There are very many traversals or edge-following queries.
- Measurements show the bottleneck is memory bandwidth/cache misses/allocations.
- Numeric data can be safely represented using dense indices.
- There is a strategy to update and publish new snapshots when the graph changes.

Conversely, if every request continually adds/removes edges, an adjacency list or object graph with clear ownership may be simpler and cheaper overall.

## 10. Data Structures Are Not Just Two Extremes: "Object" and "Flat"

There are several intermediate options:

### 10.1. Array of Structures (AoS)

An array of records:

```typescript
type PositionRecord = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const records: ReadonlyArray<PositionRecord> = [
  { id: 1, x: 0, y: 0, vx: 2, vy: 1 },
  { id: 2, x: 5, y: 8, vx: 1, vy: 3 }
];
```

Each record holds related properties, convenient when a use case reads **many fields of the same entity**. However, `Array<object>` in JavaScript does not guarantee a flat struct array like C/C++.

### 10.2. Structure of Arrays (SoA)

Splitting into numeric columns:

```typescript
type PositionColumns = Readonly<{
  entityIds: Uint32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function advanceX(
  columns: PositionColumns,
  dt: number
): void {
  const n = columns.x.length;

  if (
    columns.vx.length !== n ||
    columns.y.length !== n ||
    columns.vy.length !== n ||
    columns.entityIds.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Mismatched columns or invalid dt");
  }

  for (let i = 0; i < n; i++) {
    columns.x[i] += columns.vx[i] * dt;
  }
}
```

If processing only needs `x` and `vx`, SoA avoids touching cold fields. However, `advanceX` **mutates buffers in place**: only use it with proper ownership; `Readonly<...>` does not freeze typed arrays at runtime.

### 10.3. Chunked/AoSoA

Many entities can be split into small chunks, arranged inside each chunk as SoA or fixed groups of records (AoSoA, Array of Structures of Arrays). This balances:

- Scanning numeric fields in groups.
- Partitioning work across workers.
- Limiting the region to copy on writes.
- Good cache utilization for an appropriately sized working set.

In exchange, there is the cost of locating chunks, managing indices, moving entities between chunks, and preventing invalid ID reuse.

### 10.4. ECS: Entity IDs and Component Storage

In **Entity–Component–System (ECS)**, an entity is typically an ID/handle. Components like Position, Velocity, and Health are stored separately from system logic. When entities sharing components are grouped appropriately, systems can read data sequences suited to their processing.

However:

- ECS does not automatically guarantee locality; storage and query organization decide that.
- ECS does not replace domain invariants, lifecycles, or ID validation.
- Adding/removing components may require moving data across groups/archetypes.
- A CRUD system with a few records usually does not need ECS.

## 11. Reading by Relationship: Graph Traversal, Database Joins, and Batching

In a request showing order details, code might need `Order → Customer → OrderLine → Product`. If each ORM step `order.customer` or `line.product` **triggers a hidden database query**, the biggest issue is usually **I/O round-trips**, not object graph cache misses.

### 11.1. N+1 Queries Differ from Pointer Chasing

```text
Case A — graph is already in RAM:
order.lines[i].product.name
=> reference reads in memory

Case B — lazy loading through ORM:
order.lines[i].product.name
=> may trigger SQL / network queries
```

Both snippets look alike, yet their costs differ by orders of magnitude. Do not optimize heap layout before knowing whether you have an **N+1 query** problem.

Ways to reduce I/O:

- Use **projections** that read only needed fields.
- Controlled **JOIN**s in the database when relational data fits.
- **Batch fetch** multiple IDs in one query instead of one query per record.
- Inspect query plans and indexes matching filter conditions.
- Paginate or stream when datasets are large.

### 11.2. Not Every Graph Should Be Loaded Entirely into RAM

If data resides in a database and a service handles only one order per request, loading millions of orders and building CSR can increase RAM usage, startup time, and sync latency.

A fitting business read flow might be:

```text
Repository fetches a needed aggregate/projection
    -> Adapter validates contract
    -> Pure transformation in RAM
    -> DTO or next state
```

For large graph analytics jobs, the opposite model can make sense: load a snapshot via batch or stream, build reusable indexes, run multiple algorithms, then release.

### 11.3. Contract Between Scattered-in-RAM and Distributed-Across-Services

If edge `A → B` lives in another service, graph traversal can cause **RPC fan-out**, timeouts, or inconsistent data. You need request batching, versioned caches, partial-failure rules, and deadlines. In-process CSR does not solve those problems.

## 12. Immutability, Ownership, and Graph Versioning

Patterns with large graphs often face two opposing needs:

- **Multiple readers:** want a stable snapshot.
- **Writers:** want to add, remove, or change nodes/edges at low cost.

### 12.1. Read-Only Snapshots and Mutable Drafts

One design can:

1. Read or receive graph version `v`.
2. Create an **exclusively owned draft** to apply commands.
3. Validate IDs, edges, invariants, and version.
4. Publish snapshot `v+1` upon completion.
5. Retain old snapshots until no readers remain.

With an object graph, the draft can use copy-on-write along modified objects/containers. With CSR, the simple approach is creating new buffers and publishing atomically; if few edges change on a huge graph, a **chunked/persistent representation** can reduce bytes copied at the expense of higher complexity.

### 12.2. Readonly Is Not Deep Immutability

`ReadonlyMap` only prevents `set`/`delete` at the ordinary TS type level. A `Uint32Array` inside a `Readonly` object can still be written through a reference held by whoever owns the buffer.

Therefore you need:

- A **single owner** for mutable regions.
- Read APIs not leaking writable aliases.
- Explicit parsing/cloning contracts for external input.
- A buffer lifecycle protocol if memory is reused.
- Version/CAS checks when multiple writers update the data source.

### 12.3. An In-RAM Snapshot Does Not Replace Transactions

Two requests both read version 5, and each builds a valid version 6 graph. If both overwrite without checking the version, **lost updates** can occur.

The storage protocol should provide **atomic check-and-write** operations or appropriate transactions; across multiple services, idempotency and partial-failure handling are also needed.

A CSR graph immutable after construction **does not prove** data was read from a consistent database snapshot. When consistency is required, the I/O layer must design isolation/versioning/transactions for reads and writes.

## 13. Batch Optimization: Reducing Overhead While Preserving Order

From an object graph, a query batch might need to traverse 10,000 roots. If each root repeats:

- Reading an external catalog over the network.
- Rebuilding the same ID index.
- Creating many intermediate objects.
- Reallocating shared buffers.

then the repeated overhead can outweigh the traversal itself.

Some options:

- **Build the index once** for the snapshot and reuse it across roots.
- **Batch lookup** many IDs instead of making one request per node.
- **Reuse visited buffers** with clear lifecycles if BFS passes run sequentially.
- **Chunking** the graph to bound the working set.
- **Grouping independent work** by data partition to improve locality and reduce contention.

Yet remember:

- Changing processing order can change results if operations have dependencies.
- Very large batches can raise tail latency and peak memory.
- Reusing mutable buffers across concurrent requests easily causes races.
- Caches/indexes need freshness and versioning policies.

**Batching is a choice about work boundaries**, not a guarantee that every graph traversal becomes faster.

## 14. Concurrency: False Sharing, Ownership, and NUMA

When multiple cores process a large graph, scattered data also affects work partitioning.

### 14.1. False Sharing

Two workers may write to **two different counters** that happen to sit on the same cache line. Cache coherence must coordinate updates to that line, increasing traffic despite no logical contention on a single variable.

Ways to reduce it once measured:

- Give each worker a **local counter**, then reduce.
- Partition the graph into **chunks** with separate write regions.
- Align/pad shared structures if the runtime/ISA supports it and gains are verified.

Padding increases memory footprint and does not always lower total time; do not apply it indiscriminately.

### 14.2. Data Races Differ from Cache Coherence

Hardware cache coherence does not turn `count = count + 1` into an atomic transaction. If two workers modify the same variable, you need atomics/locks or an ownership model.

In standard JavaScript, workers do not automatically share heap objects; using `SharedArrayBuffer` and `Atomics` carries its own synchronization model. TypeScript's `Readonly` cannot serve as thread synchronization.

### 14.3. NUMA

On some multi-socket/multi-memory-domain machines, RAM local to a core can be accessed faster than RAM in a remote domain (NUMA). Huge graphs and workers migrating across nodes can be affected.

Even so, optimize at the level of **algorithms, data read, and partitioning** before tuning thread pinning, memory affinity, or NUMA settings. For small services, such tuning is rarely the bottleneck.

## 15. Fair Benchmarking Between Object Graphs and CSR

A good benchmark must answer **a specific question**: on which workload, at what size, and with how much graph reuse does CSR improve the actual goal?

### 15.1. Two Cost Groups to Separate and Recombine

1. **Model build cost:** parsing, validation, building ID indexes, creating node objects or CSR buffers.
2. **Usage cost:** root lookup, BFS/DFS, payload computation, snapshot retention, and GC.

If data is built **once and queried a million times**, query cost dominates. If queried only **once**, build time may dominate.

Report:

\[
T_{\text{end-to-end}} =
T_{\text{decode}}+
T_{\text{validate}}+
T_{\text{build}}+
T_{\text{queries}}+
T_{\text{output}}
\]

In real pipelines, there are also I/O, queuing, resource allocation, and synchronization. **Do not measure only the BFS function** and conclude the application will speed up proportionally.

### 15.2. Metrics to Measure

| Metric | Analytical Value |
|---|---|
| Model build time | Is the cost of converting to CSR worthwhile? |
| BFS time per root set | Does the access pattern favor CSR? |
| Nodes/edges actually visited | Ensuring equivalent work comparison |
| p50/p95/p99 for interactive queries | Did tail latency change? |
| Throughput of independent queries | Does it improve across many roots? |
| Heap/RSS and peak memory | Does holding both models exceed the RAM budget? |
| Allocation rate and GC pauses | Does the object graph create high GC pressure? |
| CPU stalls/cache/TLB counters (if available) | Is the indirection/locality hypothesis supported? |
| Correctness and data errors | Did optimization alter semantics? |

### 15.3. Vary Graph Sizes and Shapes

Do not rely solely on completely random graphs. Test:

- **Long chains:** many sequential nodes, exposing pointer chasing.
- **Stars:** one node with very many edges, scanning a large list.
- **Sparse graphs:** few edges per node.
- **Dense graphs:** many edges, easily increasing bandwidth and memory.
- **Many disconnected components:** roots only traverse a small subset.
- **Many shared nodes:** the same node reached via multiple paths.
- **Frequently changing graphs:** must account for CSR rebuild cost.

Also test different **query-to-update ratios**. A model that is fast for read-heavy workloads may not suit write-heavy workloads.

### 15.4. Illustrative TypeScript Benchmark Harness

Measuring the defined functions without fabricating numbers:

```typescript
type TimedResult = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function timeObjectQueries(
  graph: ReadonlyMap<string, ObjectJob>,
  roots: ReadonlyArray<string>
): TimedResult {
  const started = performance.now();
  let checksum = 0;

  for (const root of roots) {
    const result = sumReachableObject(graph, root);
    if (!result.ok) throw new Error(result.issue.code);
    checksum += result.value;
  }

  return {
    elapsedMs: performance.now() - started,
    checksum
  };
}

function timeCsrQueries(
  graph: CsrGraph,
  roots: ReadonlyArray<string>
): TimedResult {
  const started = performance.now();
  let checksum = 0;

  for (const root of roots) {
    const result = sumReachableCsr(graph, root);
    if (!result.ok) throw new Error(result.issue.code);
    checksum += result.value;
  }

  return {
    elapsedMs: performance.now() - started,
    checksum
  };
}
```

These timing functions cover only the **query phase**, excluding model construction time. Measure `buildObjectGraph` and `buildCsrGraph` separately, then combine according to actual reuse frequency.

Additionally:

- Warm up the JIT before recording results.
- Run multiple iterations and report the distribution, not a single run.
- Alternate benchmark order to reduce cache/JIT artifacts.
- Use the same root set and same data.
- Verify checksums and error paths; if the sum exceeds safe integer range, use an appropriate accumulator/check.
- Measure peak memory as well, not just `elapsedMs`.
- Use an appropriate profiler; do not infer cache-miss rates from speed alone.
- A result in a browser or laptop does not represent every server CPU.

**Never optimize by dropping the `visited` step or sum-overflow check** just to get faster benchmark numbers that break the contract.

## 16. Common Misconceptions

| Misconception | What to Understand Correctly |
|---|---|
| "Object graphs are always slow." | Small graphs, cache-resident graphs, or rarely traversed graphs can fit very well. |
| "An object array in JS is a contiguous array of structs." | Element references are ordered; object layout depends on the runtime. |
| "A JS reference is strictly a 64-bit pointer." | Internal representation is engine-defined; pointer compression may be used. |
| "Switching to ID + Map eliminates indirection." | Map has hashing and its own accesses; dense index/CSR reduces some indirection forms. |
| "CSR makes every access sequential." | Edges are contiguous per node; target node accesses can still be random. |
| "Two \(O(V+E)\) BFS implementations must run at the same speed." | Allocation, cache, TLB, memory bandwidth, and constants differ. |
| "`ReadonlyMap`/`Readonly` makes data truly immutable." | TypeScript only enforces static checks; runtime aliases can still write. |
| "Cyclic object graphs cannot be processed." | Can be traversed with `visited` and iterative algorithms; serialization needs a different format. |
| "Deep-copying a graph is always safe." | Cycles, alias identity, RAM/CPU cost, and special resources exist. |
| "CSR is best for graphs that constantly change." | Edge insertions/deletions may require rebuilding or moving large regions. |
| "A cache miss always hits the SSD." | Usually served from another cache level or RAM; page faults are a different mechanism. |
| "Flat layouts automatically solve N+1 queries." | N+1 is an I/O issue at the ORM/repository layer; needs batch fetch/projections. |
| "ECS and SIMD always speed things up." | Access patterns and execution paths must align; measurement is required. |
| "Using typed arrays makes monetary data exact." | You must choose numeric domain, precision, and overflow per contract. |
| "Benchmarking queries is enough." | If the graph is used only once, build time can matter more. |

## 17. Practical Exercises

### Exercise 1 — Draw the Access Path of an Object Graph

Given the chain `Node A → Node B → Node C → Node D`, where each node contains `next` and `cost`.

**Task:** Draw the dependent reads needed to compute total `cost`. Explain why four nodes belonging to one logical graph do not necessarily sit next to each other in RAM.

**Hint:** To reach the next node, you must read the current node's `next`; object placement is determined by the allocator/runtime.

### Exercise 2 — Calculate CSR Payload

Given \(V=200,000\) nodes and \(E=600,000\) edges. Use `Uint32Array` for offsets/neighbors and `Int32Array` for weights.

**Task:** Calculate the payload bytes for the three main buffers plus `visited` at one byte/node and `queue` at four bytes/node. List at least four kinds of costs not included.

**Hint:** \(4(V+1)+4E+4V=4,000,004\) bytes for CSR core; `visited` + `queue` is \(5V=1,000,000\) bytes. Excludes IDs/Map, source records, runtime overhead, builder/old snapshots.

### Exercise 3 — Find the Bug When Omitting Visited

A graph has `A → B` and `B → A`. A developer writes BFS that only enqueues edges without a `visited` set.

**Task:** Analyze what happens. When two paths `A → B → D` and `A → C → D` both reach D, should you count D once or twice in the example's problem?

**Hint:** Without `visited`, a cycle can loop forever. In this problem, each distinct node is added exactly once.

### Exercise 4 — Distinguish Identity and Location

A system maps external ID `U-123` to index 7, then deletes the node and reuses slot 7 for `U-999`.

**Task:** Describe the stale handle bug. Propose a mechanism to keep references safe.

**Hint:** Stable IDs or generation/version per slot. Never let an old handle point to the wrong new entity.

### Exercise 5 — Choose a Layout for Three Scenarios

1. An API looking up details of one 5-line order per request.
2. A job running BFS on a static 5-million-edge graph across tens of thousands of roots.
3. An editor app frequently adding/removing edges on a graph of a few hundred nodes.

**Task:** Choose object graph, ID + Map, CSR, or a hybrid for each case. Explain build, update, and memory costs.

**Hint:** Small APIs prioritize projection and consistency; static graph jobs can test CSR; small write-heavy editors can use adjacency lists or easy-to-manipulate object graphs.

### Exercise 6 — Aliasing and Historical Data

Two invoice lines point to the same `Product` object currently with `priceVnd = 50,000`. Later the price is updated to 60,000.

**Task:** Explain the bug if historical invoices always compute using `line.product.priceVnd`. Redesign the data to distinguish current price from price at order time.

**Hint:** Store `unitPriceVndAtOrder` on the line or versioned price snapshots. Sharing a relationship does not mean every attribute shares temporal semantics.

### Exercise 7 — CSR and Correctness

Given the list:

```text
A -> [B, C]
B -> [D]
C -> [D]
D -> [A]
E -> []
```

**Task:** Write `offsets` and `neighbors` when numbering A=0, B=1, C=2, D=3, E=4. Traverse from A and identify reachable nodes.

**Hint:** `offsets = [0, 2, 3, 4, 5, 5]`, `neighbors = [1, 2, 3, 3, 0]`; reachable nodes are A, B, C, D.

### Exercise 8 — Distinguish TLB, Cache, and Page Fault

A profiler shows cache misses rising as a graph grows from 10,000 to 10 million nodes.

**Task:** Can you conclude with certainty that the machine is reading from SSD on every edge? What other metrics would help identify the bottleneck?

**Hint:** No. You need CPU cycles/stalls, memory bandwidth, LLC misses, TLB misses, page faults, heap/RSS, edges traversed, and query time.

### Exercise 9 — Design a Fair Benchmark

A team measures only BFS on CSR but measures parse + build + BFS for the object graph, then claims CSR is 10x faster.

**Task:** Point out the flaw and propose two ways to report results suited to two workloads: "build once, traverse once" and "build once, traverse 10,000 times".

**Hint:** Always report build and query separately, then sum according to actual frequency. Keep inputs, outputs, and benchmark conditions identical.

### Exercise 10 — Batching and Data Distributed Across Machines

Each edge of a dependency graph points to a job ID in another service, so naive BFS makes thousands of sequential network requests.

**Task:** Why is switching `Node` to `Uint32Array` inside one service insufficient to solve this? Propose improvements at the I/O boundary.

**Hint:** The bottleneck is RPC fan-out/latency. You need batch fetching, projections, versioned caches, traversal limits, timeouts, and a partial-failure strategy.

### Exercise 11 — Snapshots and Edge Updates

A reader holds CSR version 8 while a writer wants to add an edge to the graph.

**Task:** Explain why the writer should not mutate version 8's buffers in place. Describe a strategy to create version 9 and its memory trade-off.

**Hint:** Build a new snapshot then publish, or use chunked/persistent structures with ownership. Old readers must continue seeing version 8's contents; peak memory may include both versions.

### Exercise 12 — AoS, SoA, and Cold Attributes

One million entities have `x, y, vx, vy, displayName, metadata`, while the position system only uses `x` and `vx`.

**Task:** Propose a hot/cold split. Why shouldn't you force `displayName` into numbers and put it in the same typed array? What must be guaranteed about indices?

**Hint:** Numbers in typed arrays for the compute path; names/metadata in a separate store by ID. Must keep the ID ↔ index mapping consistent across insertions/deletions.

## 18. Project Adoption Checklist

Before converting an object graph to a flat form, answer:

1. **What are the logical relationships?** One-to-many, many-to-many, cycles, what ownership and lifecycle?
2. **What are the actual operations?** BFS, DFS, ID lookup, join, numeric payload scan, or adding/removing edges?
3. **How large is the data?** \(V\), \(E\), hot/cold field counts, working set size, number of retained versions.
4. **What is the measured bottleneck?** CPU, memory stalls, bandwidth, GC, network, database, or contention?
5. **Does the current layout have unnecessary indirection?** How many steps through objects/child arrays/hash lookups?
6. **Can IDs/indices preserve identity accurately?** Is generation/version needed?
7. **Are additional indexes required?** If using Map/CSR, how many queries are needed to amortize build cost?
8. **Who owns write access?** Do typed arrays, Maps, and graph snapshots have mutable aliases?
9. **How often do updates happen?** Is an easy-to-edit object list or static CSR more advantageous?
10. **Does computation order change?** What do floating-point rules, "first match wins" logic, or side effects require?
11. **What is peak memory?** Include source, builder, index, visited, queue, and old snapshots.
12. **Have matching results been verified?** Especially with cyclic graphs, shared nodes, missing edges, and oversized data.
13. **Are both build and query measured?** Not just hot-path microbenchmarks.
14. **Is fresh data needed from a database/service?** RAM snapshots and typed arrays do not guarantee consistency on their own.
15. **Is the new complexity worth maintaining?** Keep the simple solution if measured gains are negligible.

## 19. Key Takeaways

- **Object graphs** are convenient for representing relationships directly, but objects are not guaranteed to lie contiguously in memory; many references can lead to pointer chasing.
- **Indirection** creates dependencies on data reads and can increase cache/TLB misses; \(O(N)\) complexity does not reflect full hardware costs.
- **Aliasing and cycles** are both correctness issues and make deep cloning, serialization, GC, and traversal harder; ownership contracts and `visited` tracking are needed.
- **ID + Map, adjacency lists, and CSR** represent the same graph with different trade-offs in mutability, metadata, locality, and build cost.
- **CSR** places edge lists in contiguous segments within typed arrays; it does not guarantee all target node accesses are sequential or faster than an object graph on every workload.
- **SoA, hot/cold splitting, chunking, ECS, and batching** can help large numeric paths read only the needed fields.
- **Immutability and concurrency** must be designed explicitly when retaining multiple snapshots or using shared buffers; `Readonly` does not replace runtime mechanisms.
- **In-RAM layout and data distributed across machines are two different problems**; database/network round-trips usually need I/O solutions, not just layout changes.
- **Optimization requires evidence:** measure build, query, RAM, GC, latency, and correctness; never choose a structure merely because it is called "data-oriented."

When approaching a data graph, start with **correct relationships and contracts**, then look at the **approximate physical data path**: how many reference hops are needed, how many unused bytes are read, whether the hot set fits in cache, and which operations are worth batching. Separating data from behavior, representing by ID, and choosing an appropriate layout can make systems **easier to test, have less hidden state, and run more efficiently** — but only when benefits are confirmed on real workloads.
