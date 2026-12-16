# Copy-on-Write and Batch Updates

## Learning Objectives

After this lesson, you will be able to:

1. Explain **copy-on-write** (COW), how it preserves the data version currently being read, and how it relates to **immutability**.
2. Distinguish **shallow copy**, **deep copy**, **structural sharing**, and **persistent data structures**.
3. Recognize the cost of creating a copy after **every small operation**, and organize **batch updates** so a public version is emitted only when a group of changes finishes.
4. Write TypeScript representing state, operations, and errors as data; execute an ordered batch of changes returning a **new result or error** without mutating the input snapshot.
5. Distinguish in-memory computation atomicity from **storage transactions, concurrency control, and idempotency**.
6. Weigh trade-offs between readability and allocation/copy costs, and know when controlled mutation, columnar memory layout, batch processing, or SIMD is appropriate.

## 1. The Problem: How Do We Update Data While Still Trusting Old Versions?

Suppose an order management UI is displaying a shopping cart. At the same time, other components want to read the total price, inspect edit history, or create test records. If a function updates a quantity by mutating a shared record directly, components holding references to the cart may also observe the new value **without knowing who changed it**.

```typescript
type MutableLine = { sku: string; quantity: number };

const cart = {
  lines: [{ sku: "BOOK", quantity: 1 }]
};

const snapshotForUi = cart; // Same reference, not an independent snapshot yet.

cart.lines[0].quantity = 5;

console.log(snapshotForUi.lines[0].quantity); // 5
```

The `snapshotForUi` variable is named "snapshot" yet actually points to the exact same `cart` object. When multiple places share references, order-dependent update bugs are very hard to track down.

One alternative is **producing a new state when changes happen**, while keeping the old state intact:

```typescript
const original = {
  lines: [{ sku: "BOOK", quantity: 1 }]
};

const updated = {
  ...original,
  lines: original.lines.map(line =>
    line.sku === "BOOK"
      ? { ...line, quantity: 5 }
      : line
  )
};

console.log(original.lines[0].quantity); // 1
console.log(updated.lines[0].quantity);  // 5
```

In the second example, we replace the modified line-item object with a new object; unchanged lines can share references **provided nobody else mutates them directly**. The old state can still be used for comparison, undo, or recomputation.

This is a common approach in **Data-Oriented Programming (DOP)**: data is represented by clear contracts, processing takes input data and returns output data, and mutable state is confined to easily observable places.

> The goal is not "ban every assignment." The goal is that **state published to readers cannot be altered unexpectedly**, while the system can still use controlled updates to save cost.

## 2. How Does Copy-on-Write (COW) Work?

**Copy-on-write (COW)** is a technique that **defers creating a copy until a write operation has the potential to alter shared data**. Multiple readers can use the same source data; when a branch wants to modify it, it allocates the needed data region or structure for the new version and writes there.

A logical model:

```mermaid
flowchart TD
    O["Snapshot S0<br/>published records"] --> R1["Reader A"]
    O --> R2["Reader B"]
    O --> W["Write request"]
    W --> C["Create copy of changed part"]
    C --> M["Edit on copy / draft"]
    M --> N["Publish snapshot S1"]
    O -.-> K["S0 remains usable"]
    N --> R3["Reader C"]
```

In essence:

- **Reads:** do not require creating an independent copy for every read.
- **Writes:** create a new version for the modified part, ensuring readers using the old version do not see unintended changes.
- **Publication:** only expose the new version to shared places once the update satisfies the contract.
- **Lifecycle:** old data regions can be kept while readers still reference them; when no references remain, memory management can reclaim them depending on the runtime.

An operation can start with a new object immediately on write, or a data structure/pipeline can defer copying internally. **COW is a family of techniques**, not necessarily the name of a single language API.

### 2.1. Easily confused terms

| Term | Meaning | Distinction to remember |
|---|---|---|
| **Immutability** | Published values do not change per contract | A property/design direction; does not dictate implementation |
| **Copy-on-write** | Share data on reads; copy when a branch needs to write | An execution strategy that preserves old versions |
| **Shallow copy** | Copies outermost container, keeps references to nested elements | Nested parts can still be mutated via aliases |
| **Deep copy** | Creates copies for all nested data regions needing independence | Can cost time/memory; not always valid for special resources |
| **Structural sharing** | New snapshot reuses unchanged parts of old snapshot | Can reduce the amount of data copied |
| **Persistent data structure** | Structure still allows accessing old versions after updates | Often uses structural sharing; "persistent" here does not mean storing on disk |
| **Batch update** | Groups multiple operations into one contracted processing pass | Can be used with COW, but is not synonymous with COW |

In operating systems, COW is also used when multiple processes share memory pages and only copy a page when written to. In applications, COW can be applied at the level of objects, arrays, tree nodes, or buffers. The idea is the same, though **the unit of copying and enforcement mechanisms differ**.

### 2.2. COW does not automatically make data "deeply immutable"

If a new snapshot reuses child objects from an old snapshot, every holder of references to those child objects must still honor the contract not to mutate them. COW is only safe when writes go through the copy-creating path or an equivalent protection mechanism.

For example, a library using proxies/drafts can detect nested updates to copy the exact path; whereas in plain JavaScript, the spread operator `...` **does not automatically track modifications to child objects**.

## 3. Shallow Copy, Deep Copy, and Structural Sharing

### 3.1. Common pitfall with shallow copy

```typescript
const before = {
  user: { name: "An", preferences: { theme: "light" } },
  tags: ["new"]
};

const after = { ...before };
after.user.preferences.theme = "dark";
after.tags.push("featured");

console.log(before.user.preferences.theme); // "dark"
console.log(before.tags); // ["new", "featured"]
```

`after` is a new object, yet `after.user === before.user` and `after.tags === before.tags`. Edits to nested parts affected both variables.

**Fix:** copy every container along the **path to the modified data**, leaving other branches untouched.

```typescript
type UserProfile = Readonly<{
  name: string;
  preferences: Readonly<{
    theme: "light" | "dark";
    locale: string;
  }>;
  tags: ReadonlyArray<string>;
}>;

const profile: UserProfile = {
  name: "An",
  preferences: { theme: "light", locale: "vi-VN" },
  tags: ["new"]
};

const darkProfile: UserProfile = {
  ...profile,
  preferences: {
    ...profile.preferences,
    theme: "dark"
  }
};

console.log(profile.preferences.theme);     // "light"
console.log(darkProfile.preferences.theme); // "dark"
console.log(profile.tags === darkProfile.tags); // true: unchanged branch shared
```

If an element of `tags` is later modified through a mutable alias, both versions can be impacted. Thus **structural sharing must go hand in hand with the rule not to mutate published data**.

### 3.2. Do we need to deep-clone everything?

Not always. Suppose a state holds 100,000 orders and we only change one order's status. Deep-cloning the entire history can waste time and memory needlessly. If old records are kept immutable, the new version can:

- Create a new container for the order collection.
- Create a new record only for the modified order.
- Reuse references to the 99,999 unchanged orders.

That is **structural sharing**. With flat arrays, the container itself usually still has to copy the full list of references. With persistent tree structures (*persistent tree/vector*), an update may only need to copy nodes along the path from the root to the modified element; cost depends on structure and branching factor.

Do not conclude "structural sharing is always O(1)": if using `Array.map` over \(N\) elements, the new array still takes \(O(N)\) work even if most elements keep their original references.

### 3.3. How far do TypeScript Readonly and Object.freeze protect?

- `Readonly<T>` and `ReadonlyArray<T>` are **compile-time type constraints** and do not protect data at runtime.
- `Object.freeze(obj)` usually freezes only the called object **by one level**; child objects still need separate protection if deep freezing is desired.
- A pre-existing mutable reference or data arriving from untyped JavaScript code can still break expectations.
- Types with special behavior like `Map`, `Set`, and typed arrays require separate consideration: freezing a wrapper object does not automatically make all of its contents or backing data immutable.

A real system can combine read-only types, boundary factories/validators, state-owning modules, and runtime checks when needed. **Immutability is a contract across every write path**.

## 4. Why Can Sequential Updates Be Very Expensive?

Consider an array containing \(N\) order lines. Each quantity-change operation uses `map` to produce a new array:

```typescript
type Line = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

function setQuantity(
  lines: ReadonlyArray<Line>,
  sku: string,
  quantity: number
): ReadonlyArray<Line> {
  return lines.map(line =>
    line.sku === sku ? { ...line, quantity } : line
  );
}

const initialLines: ReadonlyArray<Line> = [
  { sku: "BOOK", quantity: 1, unitPriceVnd: 50_000 },
  { sku: "PEN", quantity: 2, unitPriceVnd: 5_000 }
];

const first = setQuantity(initialLines, "BOOK", 3);
const second = setQuantity(first, "PEN", 4);
```

Two calls create **two new arrays**. Performing \(K\) operations on an \(N\)-element array this way traverses and allocates containers repeatedly:

\[
T_{\text{repeated-copy}} = O(KN)
\]

The count of temporary arrays can also grow with the number of operations; the garbage collector must process structures no longer needed. Keeping all \(K\) snapshots for history also consumes extra memory. If only the final result is needed, creating \(K\) intermediate arrays is usually wasted work.

**Quantitative example:** an array of 50,000 lines updated 100 times via `map` must visit roughly \(50,000 \times 100 = 5,000,000\) positions across scans, not counting allocating objects for modified lines and runtime overhead. This is a theoretical traversal count from the code, **not an actual speed benchmark**.

### 4.1. Single updates and multiple updates differ

For a single update, one `map` is usually easy to read and fast enough. For hundreds of small updates, we should ask:

- Does the user need to see **every intermediate state** or only the final state?
- Can operations be applied **within the same transaction boundary**?
- Can we use a **locally owned draft** and publish once?
- If an invalid operation occurs mid-batch, should we **abort the whole batch** or handle operations individually?
- Is it necessary to preserve the **order** of changes, especially "remove then re-add" versus "add then edit"?

Answering these questions determines whether batching is business-correct, not merely technically faster.

## 5. Batch Updates: Process Multiple Commands, Publish One Snapshot

A **batch update** accepts a list of operations and processes them under a deterministic contract. A common design:

```text
Old snapshot + [command 1, command 2, ..., command K]
                      |
                      v
        Validate and process on a local draft
                      |
            +---------+---------+
            |                   |
          Error              Success
            |                   |
   Return error,         Build new snapshot
   discard draft                |
            |              Publish once
  Old snapshot intact
```

A formal expression:

\[
\operatorname{applyBatch}(S,[c_1,\ldots,c_K])
  \rightarrow \operatorname{Result}(S',E)
\]

A batch can contain many changes yet **produce only one public state version**, if that is the chosen business contract.

### 5.1. Potential benefits

- **Fewer container copies:** creates the working copy once instead of once per command.
- **Fewer intermediate allocations:** no need to build multiple snapshots when nothing consumes them.
- **Clarifies function-level result atomicity:** returns final state if all operations are valid; on error, does not return partial state.
- **Easier to test:** same snapshot and same command sequence produce the same result when no external state is read during transformation.
- **Access optimization:** can build shared indexes, process data in batches, or reorder work when ordering does not affect semantics.

### 5.2. What batching does not automatically guarantee

- Does not create a **database transaction** by itself; persistence requires its own mechanism.
- Does not handle external services like payments, sending emails, or inventory reservations by itself.
- Does not guarantee better speed if batches are tiny or local indexes/caches add overhead.
- Does not allow reordering commands arbitrarily; many operations are order-dependent.
- Should not wait indefinitely to accumulate batches for latency-sensitive APIs: batch wait time is also latency.

**An in-memory batch** and **a database write batch** can be two distinct layers. Define clear boundaries before concluding "all-or-nothing."

## 6. Complete TypeScript Example: Copy-on-Write for a Cart Change Batch

Let's build a shopping cart holding product lines. A batch of operations supports **add**, **set quantity**, and **remove**. Operations are applied **in input order**; an error at any step causes the function to return an error and not publish a new state.

### 6.1. Data and result contract

```typescript
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Cart = Readonly<{
  id: string;
  version: number;
  lines: ReadonlyArray<CartLine>;
}>;

type CartCommand =
  | Readonly<{
      type: "add_item";
      line: CartLine;
    }>
  | Readonly<{
      type: "set_quantity";
      sku: string;
      quantity: number;
    }>
  | Readonly<{
      type: "remove_item";
      sku: string;
    }>;

type BatchErrorCode =
  | "INVALID_CART"
  | "INVALID_COMMAND"
  | "DUPLICATE_SKU"
  | "ITEM_NOT_FOUND";

type BatchError = Readonly<{
  code: BatchErrorCode;
  commandIndex: number | null;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: BatchError }>;

function fail(
  code: BatchErrorCode,
  commandIndex: number | null,
  message: string
): Result<never> {
  return {
    ok: false,
    error: { code, commandIndex, message }
  };
}

function isValidSku(sku: unknown): sku is string {
  return typeof sku === "string" && sku.trim().length > 0;
}

function isPositiveInteger(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value > 0;
}

function isValidLine(line: CartLine): boolean {
  return isValidSku(line.sku) &&
    isPositiveInteger(line.quantity) &&
    Number.isSafeInteger(line.unitPriceVnd) &&
    line.unitPriceVnd >= 0;
}

function assertNever(value: never): never {
  throw new Error("Unhandled command type");
}
```

In this example, unit prices are **integers in VND** obtained from a trusted source at the application layer. The batch processor **does not call a catalog to verify prices**, so a real API must verify permissions and prices before constructing `CartCommand`s. TypeScript types do not protect JSON data at runtime; external payloads still need a parser/validator.

### 6.2. Creating a working copy on the first change

```typescript
function applyCartBatch(
  cart: Cart,
  commands: ReadonlyArray<CartCommand>
): Result<Cart> {
  // Validate preconditions of the input restored from storage.
  if (!isValidSku(cart.id) ||
      !Number.isSafeInteger(cart.version) ||
      cart.version < 0 ||
      cart.version >= Number.MAX_SAFE_INTEGER ||
      !Array.isArray(cart.lines)) {
    return fail("INVALID_CART", null, "Cart has an invalid structure");
  }

  const base = new Map<string, CartLine>();
  for (const line of cart.lines) {
    if (!isValidLine(line) || base.has(line.sku)) {
      return fail(
        "INVALID_CART",
        null,
        "Invalid order line or duplicate SKU"
      );
    }
    base.set(line.sku, line);
  }

  // Draft does not exist yet: read-only checks can use base.
  // Creating draft only occurs on the first effective mutation.
  const state: { draft?: Map<string, CartLine> } = {};

  const view = (): ReadonlyMap<string, CartLine> =>
    state.draft ?? base;

  const writable = (): Map<string, CartLine> => {
    if (state.draft === undefined) {
      state.draft = new Map(base);
    }
    return state.draft;
  };

  for (let i = 0; i < commands.length; i++) {
    const command = commands[i];

    switch (command.type) {
      case "add_item": {
        if (!isValidLine(command.line)) {
          return fail(
            "INVALID_COMMAND", i, "Line to add is invalid"
          );
        }
        if (view().has(command.line.sku)) {
          return fail(
            "DUPLICATE_SKU", i, "Product is already in the cart"
          );
        }
        writable().set(command.line.sku, { ...command.line });
        break;
      }

      case "set_quantity": {
        if (!isValidSku(command.sku) ||
            !isPositiveInteger(command.quantity)) {
          return fail(
            "INVALID_COMMAND", i, "Invalid SKU or quantity"
          );
        }

        const current = view().get(command.sku);
        if (current === undefined) {
          return fail(
            "ITEM_NOT_FOUND", i, "SKU not found to update"
          );
        }

        if (current.quantity !== command.quantity) {
          writable().set(command.sku, {
            ...current,
            quantity: command.quantity
          });
        }
        break;
      }

      case "remove_item": {
        if (!isValidSku(command.sku)) {
          return fail(
            "INVALID_COMMAND", i, "Invalid SKU"
          );
        }
        if (!view().has(command.sku)) {
          return fail(
            "ITEM_NOT_FOUND", i, "SKU not found to remove"
          );
        }
        writable().delete(command.sku);
        break;
      }

      default:
        return assertNever(command);
    }
  }

  // Empty batch or only resetting to existing quantities.
  if (state.draft === undefined) {
    return { ok: true, value: cart };
  }

  return {
    ok: true,
    value: {
      ...cart,
      version: cart.version + 1,
      lines: Array.from(state.draft.values())
    }
  };
}
```

**Key points in the implementation:**

1. **The input snapshot is never modified.** `base` is a local index; only `draft` receives `set` or `delete` operations.
2. **Copy on write:** `new Map(base)` runs only on the **first actual change**. Subsequent commands modify the same draft.
3. **Sharing unchanged lines:** old `CartLine` records retain their references; only lines with changed quantity or new lines require new objects.
4. **One new version for the whole batch:** if valid changes occurred, `version` increments by 1, not by the number of commands.
5. **Errors do not corrupt old snapshots:** if the 5th command fails, the draft under construction is discarded; the function returns no partial state. Any I/O must stay **outside** this computation.
6. **No change if no effective operation occurs:** the function returns `cart` itself when no new snapshot is needed; this can help callers using reference comparison.
7. **Command order matters:** `Map` preserves insertion order. Removing and then re-adding an SKU moves that SKU to the end; updating quantity preserves order.

To keep the lesson focused on batching, we assume commands already have valid shapes validated at the API boundary. In plain JavaScript, `null` values or unknown command types could throw exceptions if they slip past validation; a real application needs a parser accepting `unknown` before calling the function. `Map` and `state.draft` here are completely local and never exposed externally.

### 6.3. Testing a multi-operation batch

```typescript
const original: Cart = {
  id: "CART-21",
  version: 7,
  lines: [
    { sku: "BOOK", quantity: 1, unitPriceVnd: 50_000 },
    { sku: "PEN", quantity: 3, unitPriceVnd: 5_000 },
    { sku: "ERASER", quantity: 1, unitPriceVnd: 2_000 }
  ]
};

const commands: ReadonlyArray<CartCommand> = [
  { type: "set_quantity", sku: "BOOK", quantity: 2 },
  { type: "remove_item", sku: "PEN" },
  {
    type: "add_item",
    line: { sku: "BAG", quantity: 1, unitPriceVnd: 90_000 }
  }
];

const result = applyCartBatch(original, commands);

if (result.ok) {
  console.log(result.value.version); // 8
  console.log(result.value.lines.map(line => line.sku));
  // ["BOOK", "ERASER", "BAG"]

  console.log(original.version); // 7
  console.log(original.lines.length); // 3
  console.log(original.lines[0].quantity); // 1

  // ERASER was not modified: same reference across both versions.
  console.log(result.value.lines[1] === original.lines[2]); // true
}
```

Applying multiple commands produces only **one new public cart**. Unchanged records can be shared safely if all components follow the rule not to mutate published snapshots.

### 6.4. What does an error near the end of a batch mean?

```typescript
const invalidBatch: ReadonlyArray<CartCommand> = [
  { type: "set_quantity", sku: "BOOK", quantity: 4 },
  { type: "remove_item", sku: "NOT-EXIST" }
];

const failed = applyCartBatch(original, invalidBatch);

if (!failed.ok) {
  console.log(failed.error.code);         // "ITEM_NOT_FOUND"
  console.log(failed.error.commandIndex); // 1
}

console.log(original.lines[0].quantity); // 1
console.log(original.version);           // 7
```

Even though the first command altered the **temporary draft**, the function does not return an intermediate snapshot. The storage system also **must not persist the draft before validating the entire batch** if an all-or-nothing transaction was promised.

**Known limitation:** the function above increments the version once whenever **any command modified the draft**, even for a sequence like "change quantity to 4 then change back to 1" where the final values match the beginning. If you want to detect **final-state no-ops** to avoid bumping the version, compare the final result with the original snapshot or use an appropriate change-detection mechanism and weigh its cost.

## 7. Complexity Analysis and Memory Cost

Suppose \(N\) is the initial number of order lines and \(K\) is the number of commands.

| Approach | Typical work | Temporary memory | Meaning |
|---|---|---|---|
| Call `map` to copy array after every command | \(O(NK)\) if each command scans the whole array | Many arrays of size \(N\), depending on lifetime | Easy to write, suits a few operations |
| Use a local `Map` for one batch | Expected \(O(N+K)\) with \(O(1)\) average hash lookup | `base`, `draft`, and output array of size \(O(N)\) | Fits many commands on one snapshot |
| Persistent tree/vector | Structure-dependent, often depth-proportional updates, e.g. \(O(\log N)\) | Copies nodes along the path | Keeps many versions with structural sharing |
| Mutate an exclusively owned array in place | Can avoid copying container | Few copies, requires protecting ownership and lifecycle | Fits isolated internal processing regions |

The table is a general analysis. For example, `applyCartBatch` still validates \(N\) lines when building the index, copies the `Map` on the first write, and builds the output array at the end. Therefore it **does not completely avoid \(O(N)\) cost**; it avoids repeating that cost for every command.

With \(N = 50,000\), \(K = 100\):

- Repeated `map` may inspect roughly 5,000,000 positions.
- Indexing then building a new version per batch does a few linear passes over 50,000 elements, plus about 100 `Map` lookup/update operations (average lookup cost, not an absolute worst-case guarantee).
- `Map` memory carries hash-table and entry overhead; actual results also depend on record size, engine, allocator, and GC.

Runtime cannot be inferred accurately from Big-O alone. For \(K=1\), a simple `map` is sometimes faster than building a `Map`. Benchmark real sizes and operation patterns.

### 7.1. Cost of retaining old snapshots

If a program keeps 10,000 versions just to support undo, containers and modified objects stay alive as long as references remain. Structural sharing reduces copying of unchanged branches, yet **does not reduce the cost of storing history to zero**.

A history design can:

- Keep only the \(M\) most recent versions.
- Record a **command log** or deltas when appropriate with a reconstruction mechanism.
- Take periodic snapshots and replay from checkpoints.
- Limit undo entries by memory size or time.

Each choice trades off recovery CPU, memory, determinism requirements, and auditing complexity.

### 7.2. Aliasing issues and silent state bugs

In the example, `CartLine` is immutable by contract. However, if other code retains a mutable reference to an original line item and edits it:

```typescript
const unsafeLine = { sku: "BOOK", quantity: 1, unitPriceVnd: 50_000 };
const cart1: Cart = {
  id: "C-1",
  version: 0,
  lines: [unsafeLine]
};

unsafeLine.quantity = 999; // Alters already-published data!
```

This is a **data ownership bug**. Risk can be reduced by:

- Creating records only through validated functions/factories.
- Never letting callers retain mutable references to internal data.
- Using read-only types and clear module boundaries.
- Deep freezing in test environments when useful, or using an immutability library.
- Copying external data at trusted boundaries before placing it into snapshots.

COW cannot protect itself if a secret write path bypasses all sharing rules.

## 8. Ordered, Conditional, and Atomic Batches

"Batch update" carries several different meanings:

| Contract | What happens if the 4th command fails? | Example usage |
|---|---|---|
| **Atomic all-or-nothing** | No result of the batch is published | Updating multiple fields of a business aggregate |
| **Partial success** | Valid commands can succeed; per-command details must be reported | Importing many independent records |
| **Best effort** | Continues attempting processing and logs errors for failed commands | Administrative jobs with explicit fault-tolerance rules |
| **Ordered transactional** | All or nothing, and result depends on command order | Sequential updates on the same cart |
| **Unordered/commutative aggregation** | Independent operations can be grouped or reordered | Statistical quantity sums grouped by key |

The `applyCartBatch` example uses **ordered + all-or-nothing at the return-value level**. This makes clear why "add SKU then set quantity" differs from "set quantity on non-existent SKU then add," and why "remove then re-add" has a specific order outcome.

**Never reorder commands by SKU to improve locality** if reordering changes the result. Only group/reorder operations proven independent or commutative under the business contract.

### 8.1. Commutativity and coalescing operations

Two independent counter-increment commands can be combined if addition does not overflow and state rules allow it. Conversely:

- `set_quantity("BOOK", 2)` followed by `set_quantity("BOOK", 5)` yields 5.
- Reversing the two commands yields 2.
- `remove_item("BOOK")` followed by `set_quantity("BOOK", 5)` fails because the SKU does not exist.

A batch optimizer cannot arbitrarily change ordering. In multithreaded systems, parallelizing updates requires checking resource conflicts, associativity/commutativity, and aggregation determinism.

### 8.2. Expected errors and error payloads

When a batch fails, the response should include:

- A stable **error code**, e.g. `ITEM_NOT_FOUND`.
- The **command position** that failed, e.g. `commandIndex: 1`, clearly documented as 0-based.
- A **message** for the user or developer.
- If needed, the **field path** or checked snapshot version.

Do not return sensitive data or internal stack traces through public APIs. Authorization errors may need to be masked to avoid leaking resource existence.

## 9. From Pure State Transitions to Safe Persistence

A function returning a new snapshot **does not mean** that snapshot has been saved. In a real application, the use case needs to read the current version, apply the batch, and persist conditionally.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application use case
    participant R as Repository
    participant F as applyCartBatch
    C->>A: Commands + actor + cartId
    A->>A: Validate payload and permissions
    A->>R: Read current cart
    R-->>A: Cart(version = 7)
    A->>F: applyCartBatch(cart, commands)
    F-->>A: Result<Cart(version = 8)>
    A->>R: saveIfVersionMatches(next, expected=7)
    R-->>A: Success or conflict
    A-->>C: Receipt or error
```

A repository interface can be written as:

```typescript
interface CartRepository {
  findById(id: string): Promise<Cart | null>;

  // Adapter must perform an atomic check-and-write.
  saveIfVersionMatches(
    nextCart: Cart,
    expectedVersion: number
  ): Promise<boolean>;
}
```

If two concurrent requests both read version 7 and produce version 8, only one request succeeds in writing when `saveIfVersionMatches` performs an **atomic check and update**. The other request receives a version conflict and can re-read and decide whether to reapply the batch.

**Note on no-ops:** if `applyCartBatch` returns the exact input snapshot because the batch changed no data, the application layer may skip writing per business rules. However, for a "confirm version was checked" operation, a dedicated verification protocol may still be needed rather than assuming state is still fresh without checking.

### 9.1. How does in-memory atomicity differ from database transactions?

- **In memory:** if a function has no side effects and does not publish its draft, an error can discard the draft while keeping the old snapshot intact.
- **In a database:** multiple rows/tables must be updated using transactions or appropriate CAS mechanisms so readers never observe half-applied state.
- **Across multiple services:** databases, inventory, payment gateways, and email do not automatically share one transaction. Outbox, saga/compensation, or idempotency must be designed when required.
- **On retry:** replaying an `add_item` batch may cause duplicate errors or double-add quantities if it is an additive command; intent and idempotency keys must be defined.

An API should never promise "system-wide all-or-nothing" solely because the domain function has result-level atomicity.

### 9.2. Batch updates alone do not solve lost updates

COW preserves old snapshots so readers stay safe. Yet two users can still create two valid branches from the **same version**. With unconditional overwrites, the later writer erases the earlier writer's changes.

Solutions depend on the system:

- **Optimistic concurrency:** check version/ETag on write.
- **Pessimistic locking:** lock the resource scope when needed.
- **Serialize through one owner:** a single thread/actor manages changes for an aggregate.
- **Design commutative transformations:** for certain counters or aggregations, specialized coordination mechanisms can be used.

No single mechanism fits every domain. Money, inventory, and access permissions require stricter consistency contracts than many statistical aggregations.

## 10. Optimizing Batches: Indexes, Ordering, and Memory Bounds

Using `Map` in the example avoids linear search per command, while consuming extra memory. For small datasets, a single `map` pass can be clearer and faster. Distinguish at least three costs:

1. **Allocations:** creating objects, arrays, Maps, and temporary structures.
2. **Memory access:** copying containers, chasing references, locality/cache.
3. **Batch wait time:** if waiting to accumulate \(K\) commands, the sender of the first command may wait longer.

### 10.1. What does batch size affect?

| Batch size | Potential benefits | Potential costs |
|---|---|---|
| Small | Early feedback, less temporary data, narrow failure scope | High per-command overhead |
| Medium | Fewer copies/writes, easier latency balance | Requires tuning batch accumulation thresholds |
| Large | Amortizes overhead well on heavy tasks | Higher peak RAM, wait time, and rollback/retry blast radius |

In streaming or high-request systems, a common policy flushes when **either element count or a timeout is reached**. That ensures small batches still get processed. Avoid unbounded queues, because queued payloads also consume RAM and inflate tail latency.

### 10.2. Do not ignore unused data

If a batch calculating total revenue only needs `sku` and `amount`, loading all 50 fields of a record can cause unnecessary I/O and allocations. **Projection** (fetching only needed columns) can yield gains before shifting algorithms to COW or SIMD.

Some systems store data in columns (Structure of Arrays — SoA) to scan many elements by field, leveraging **data locality**. However, updating an individual business entity may be more convenient with standard records (Array of Structures — AoS). Layout choice depends on **real access patterns**.

### 10.3. What should profiling and benchmarks measure?

For batch updates:

- \(N\): dataset size.
- \(K\): number of commands in the batch, read/update/add/delete ratios.
- Function execution time and end-to-end p50/p95/p99 if queued.
- Bytes allocated, allocation rate, GC pauses, and peak RSS/heap.
- Number of new records, shared references, and retained snapshots.
- Database round-trips and write duration.
- Batch failure rate and number of retried commands.
- Correctness, final state, and output ordering.

Only compare approaches under identical workloads and environments. In JavaScript/TypeScript, warm up the runtime and account for JIT/GC effects when benchmarking. A faster microbenchmark does not necessarily lower API latency if the database dominates total time.

## 11. When Should You Avoid Copy-on-Write Over Entire Data?

COW pays off when multiple readers need snapshots, state history, reference-comparison UIs, and independently testable transformations. However, do not force copying entire structures on every high-performance path.

### 11.1. Large numeric loops: mutation in a clear ownership region

Consider simulating one million particles with positions and velocities. Each frame only needs to update a few numeric columns:

```typescript
type Particles = Readonly<{
  x: Float32Array;
  vx: Float32Array;
}>;

function advanceInPlace(p: Particles, dt: number): void {
  if (p.x.length !== p.vx.length || !Number.isFinite(dt)) {
    throw new Error("Invalid input");
  }

  for (let i = 0; i < p.x.length; i++) {
    p.x[i] += p.vx[i] * dt;
  }
}
```

This is **in-place mutation**, even though the wrapper type is written `Readonly`. `Readonly` does not protect elements inside `Float32Array`; the purpose of the example is to highlight **ownership and update scope**. If no reader needs a snapshot of old positions, copying one million floats every frame can incur unnecessary cost.

If both before-frame and after-frame data are needed, **double buffering** can be used: compute into the destination buffer and swap the current buffer once done. However, the old buffer **must not be reused for writes** while readers still hold the snapshot and expect it to be immutable. A lifecycle protocol, ownership rule, epoch, or separate versioning mechanism is needed.

### 11.2. COW and typed arrays can copy very large backing data

With a typed array, `slice` allocates a new data region and copies elements; this work is linear in the size of the copied slice. Copying a large array every time one index changes can be a poor choice.

Segmented structures, chunked arrays, or persistent vectors can limit the region that must be copied, at the expense of access/metadata complexity. Some numeric workloads accept internal mutation to reduce allocations and preserve locality.

**ECS (Entity–Component–System)** often processes component data by system and entity groups; **SIMD** can increase throughput on suitable numeric operations. These techniques relate to access patterns but **do not guarantee immutability by themselves**. Choose where snapshots bring business value and where local mutation makes sense.

### 11.3. Libraries supporting immutable updates

Some libraries create a **draft** so code can write "assignment-like" operations, and then publish a new version with structural sharing. The benefit is reducing nested copying code; costs can include proxies, change tracking, intermediate objects, and compatibility rules for `Map`/`Set` or special classes.

When using a library, check:

- Which data structures are supported.
- Whether old snapshots are guaranteed not to change at runtime.
- Whether no-ops return the exact same reference.
- Whether patches/inverse patches are generated to support undo.
- Cost on large datasets and large batches of operations.
- How typed arrays and resources outside managed scope are handled.

Libraries reduce boilerplate but **do not replace business contracts, access control, and concurrency control**.

## 12. Batch Update Design Patterns

### 12.1. Reducer applying commands in order

A `reducer` typically has the signature:

\[
\operatorname{reduce}(S,C)\rightarrow\operatorname{Result}(S',E)
\]

A simple approach is calling the reducer repeatedly, though that can allocate many intermediate snapshots. If update volume is large enough, a batch version can be added using an internal draft while keeping the **exact same state transition rules**. Avoid writing two independent rule sets that cause single commands and batches to diverge semantically.

### 12.2. Unit of Work

In business applications, **Unit of Work** tracks changes across multiple entities within a unit of work and persists them at the end of a transaction. It may use COW or change tracking, yet its focus is **coordinating persistence and transactions**.

Do not equate:

- COW draft: an in-memory workspace for building a new version.
- Unit of Work: a unit organizing changes to be saved.
- Database transaction: an infrastructure mechanism guaranteeing transactional properties per engine and isolation level.

The three components can collaborate, but do not replace one another.

### 12.3. Event log and snapshot

Instead of storing every full copy, a system can store a sequence of events or commands with versioning rules:

```text
Snapshot S0
  + event1
  + event2
  + event3
      => Snapshot S3
```

However, an event **describing what happened** differs from a command **requesting what should happen**. Event sourcing brings requirements around ordering, schema versioning, replayability, side effects, and migration handling. Do not adopt event sourcing merely to avoid copying a few arrays.

### 12.4. Short-lived state and long-lived state

Inside a batch function, `draft` can be an exclusively owned mutable `Map`, safe as long as no reference leaks. In memory shared across multiple threads, publishing a new snapshot requires synchronization mechanisms matching the language/runtime. An object assignment in JavaScript is not equivalent to a thread-safe protocol for shared memory; with workers, shared buffers, or native code, examine the specific memory model.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Spread only the outer object then mutate child objects | Old snapshot is also altered via aliases | Copy the path to modified data; protect write access |
| Deep clone every time a single field changes | CPU and memory spike sharply | Structural sharing or batch updates |
| Create a snapshot after every command in a huge batch | Many containers and GC overhead | Use a local draft and publish at batch end |
| Publish draft before all checks succeed | Readers observe intermediate state | Keep draft private, return `Result` at completion |
| Treat COW like a database transaction | Lost updates or partial writes | CAS/versioning, transactions, or proper persistence |
| Reorder commands arbitrarily for speed | Wrong semantics, bugs on unexpected orderings | Preserve order or prove operations commute |
| Use `Readonly` alone and trust runtime safety | Data can still be mutated via aliases | Validation, encapsulation, runtime protection when needed |
| Retain full snapshot history without limits | Retained memory grows unboundedly | Bound history, use checkpoints or change logs |
| Increase batch size without checking p99 | Queue wait and end-to-end latency rise | Measure latency, memory, timeouts, and backpressure |
| Copy large typed arrays for every single element | Memory bandwidth and allocations climb | Owned updates, chunking, or double buffering |
| Use SIMD/ECS for simple CRUD | Complexity increases without solving the bottleneck | Prioritize correctness and profile first |

## 14. Practice Exercises

### Exercise 1 — Find the aliasing bug

Consider:

```typescript
const source = {
  settings: { language: "vi", theme: "light" },
  labels: ["new"]
};
const copy = { ...source };
copy.settings.theme = "dark";
```

**Question:** What is `source.settings.theme` after the operation? Write an update that does not mutate the source. Which branches need copying and which can be shared?

**Hint:** `source.settings.theme` becomes `"dark"` because `settings` is still the same object. Copy the outer object and `settings`; `labels` can be shared when not modified.

### Exercise 2 — Compare traversal counts

A list has \(N = 80,000\) elements and needs \(K = 250\) independent element updates.

**Question:** If each operation calls `map` over the entire list, roughly how many positions are traversed? If using a temporary index and producing the output once, what can the expected complexity look like?

**Hint:** \(80,000\times250=20,000,000\) positions. With an average \(O(1)\) lookup `Map`, a batch design can approach \(O(N+K)\), in exchange for building the index and copying the container.

### Exercise 3 — Apply a batch with an error

A cart contains `BOOK` and `PEN`. The batch is: (1) set `BOOK` to 4, (2) remove `PEN`, (3) remove `NOT-EXIST`.

**Question:** Under an all-or-nothing contract, is a new cart version published? What is the error's `commandIndex`? Does the original cart state change?

**Hint:** The function returns `ITEM_NOT_FOUND` with `commandIndex = 2`. No new snapshot is published; the old cart is unchanged.

### Exercise 4 — Distinguish batch and transaction

Two requests read version 12; each processes a batch on the same cart and tries to save version 13.

**Question:** Is COW enough to prevent a lost update? What must the repository guarantee? If a request fails after sending over the network, what is needed on retry?

**Hint:** COW does not protect against overwrites between two branches. Atomic CAS/version checking is required; idempotency must tie to the intent and processed result to avoid re-running write side effects.

### Exercise 5 — Choose a solution for a game

A simulation updates positions of 500,000 entities every frame. Currently it copies the entire position array before editing 1% of entities, and several systems need to read the previous frame's positions.

**Question:** What should be measured? How can double buffering/chunking be used? Why must we not overwrite a buffer still held by old readers?

**Hint:** Measure frame time, copy bandwidth, allocations/GC, cache misses, and peak memory. Use separated read/write regions or chunked snapshots; reuse a buffer only once readers have finished accessing the old version.

### Exercise 6 — Design tests for no-ops

Call `applyCartBatch(cart, [])` and `applyCartBatch(cart, [{ type: "set_quantity", sku: "BOOK", quantity: 1 }])` when `BOOK` already has quantity 1.

**Question:** Under the example contract, does the result have the same reference as `cart`? Does `version` increment? Next, try two commands "change to 2 then change back to 1" and distinguish **per-operation no-op** from **batch-end no-op**.

**Hint:** The first two batches return the same `cart` and keep `version`; the third batch still created a draft and incremented `version` under the current contract, even though final values may match the start.

## 15. Project Adoption Checklist

Before choosing copy-on-write or batching, check:

1. **Does input have a clear contract?** Are state model, commands, errors, and update ordering defined?
2. **Who owns write access?** Are there mutable aliases or ways to write around state-transition functions?
3. **Do old snapshots need to be kept?** For comparison, undo, concurrency, testing, or merely out of habit?
4. **Does a batch have business meaning?** All-or-nothing, partial success, or best effort?
5. **Does processing contain hidden I/O?** Separate computation from database writes/network calls.
6. **What are the concurrency conditions?** Need version, ETag, CAS, locks, or per-owner serialization?
7. **What are the data and batch sizes?** Measure \(N\), \(K\), update rate, and snapshot retention duration.
8. **Where is the bottleneck?** Compute CPU, copying, memory bandwidth, GC, queues, or database?
9. **Is peak memory sufficient?** Account for draft, index, output array, and retained snapshots.
10. **Were correctness and performance re-measured after changes?** Benchmark the same workload, check p95/p99, memory, and final state.

## 16. Key Takeaways

- **COW** makes copies when writes occur, keeping versions currently being read from changing unexpectedly.
- **Shallow copy is insufficient for nested structures** if child parts can still be mutated through aliases.
- **Structural sharing** lets new snapshots reuse unchanged parts; cost depends on the data structure.
- **Batch updates** group multiple transformations, typically reducing intermediate container copies and producing one public result.
- **Immutable outside, local mutation inside** can be a sound combination when state ownership is clear.
- **All-or-nothing inside a function is not a system-wide transaction**; databases need atomic persistence mechanisms, and concurrent requests need version control.
- **Performance must be measured:** batch size, locality, copy overhead, memory, ECS, and SIMD only pay off in suitable workloads.

When applying Data-Oriented Programming, treat every change as a **contracted transformation**: accept a snapshot and a list of intents, check invariants, compute the result inside an exclusively owned region, and publish the new version at a defined boundary. That is how you maintain **understandability and testability** while keeping a solid foundation to optimize copying, allocations, and memory access.
