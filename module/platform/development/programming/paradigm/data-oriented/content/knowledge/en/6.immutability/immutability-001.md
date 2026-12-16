# Immutable Data, Unchanging References, and Unmodifiable Objects

## Learning Objectives

In programming, the phrase "unchanging" is often used with several different meanings. A variable may not be reassigned while the object it points to still changes. A data type may mark properties as read-only in TypeScript while JavaScript at runtime still allows modification. An object may be frozen at its outer layer while nested arrays and objects continue to mutate.

**Data Oriented Programming** encourages clearly describing data contracts, reducing mutable state, and separating processing operations from the data model. Therefore, understanding immutability accurately helps us determine where writes are allowed, how data is shared, and how to create new versions without unintended side effects.

After this lesson, you will be able to:

- Distinguish between an **unchanging binding**, a **constant reference**, an **immutable object**, and a **deeply immutable structure**.
- Explain the limitations of `const`, `Readonly<T>`, `readonly`, `Object.freeze`, and shallow copies.
- Write transformations that produce new data, preserve inputs, and safely share unchanged parts.
- Recognize special cases such as `Map`, `Set`, `Date`, and `TypedArray`.
- Weigh the benefits for reasoning, testing, and concurrent reads against the costs of copying, memory, and garbage collection.

## 1. Four Frequently Confused Concepts

Let's start with a simple JavaScript object:

```ts
const order = {
  id: "O-401",
  quantity: 2,
};

order.quantity = 3; // Valid
// order = { id: "O-402", quantity: 1 }; // Error: cannot reassign const
```

From this example, we can distinguish four concepts:

| Concept | What does not change? | Example |
| --- | --- | --- |
| **Unchanging binding** | The variable name remains bound to the same value/reference | `const order = ...` |
| **Constant reference** | The variable does not point to another object | `const current = order` |
| **Immutable object** | The observable state of the object cannot be modified after creation | An order snapshot that does not allow changing quantity |
| **Deep immutability** | The object and every substructure belonging to the contract cannot be modified | A snapshot containing the order, the line-items array, and each line item |

In JavaScript, objects are accessed via references. When assigning an object to another variable, we copy the reference, not the entire object:

```ts
const original = { quantity: 2 };
const alias = original;

console.log(original === alias); // true

alias.quantity = 5;
console.log(original.quantity); // 5
```

Both variable names access the same object. Therefore, `const` only forbids reassigning the binding; it does not forbid modifying the object's properties. Similarly, keeping a reference unchanged does not mean the state that the reference leads to is immutable.

A more precise way to express this is:

- **Binding immutability:** do not change where the variable points.
- **Object immutability:** do not change the object's state through any access path belonging to the contract.
- **Snapshot immutability:** all readers of the snapshot observe the same version of the data throughout its usage lifetime.

These are different contracts. When designing an API, you need to state clearly what is being protected.

## 2. Why Does Mutable State Make Reasoning Hard?

Suppose the UI, a report, and an export feature all receive the same order object:

```ts
type Order = {
  id: string;
  status: "draft" | "paid";
  quantity: number;
};

const storedOrder: Order = {
  id: "O-401",
  status: "draft",
  quantity: 2,
};

const detailViewOrder = storedOrder;
const reportOrder = storedOrder;

// A UI handler mutates the data directly.
detailViewOrder.quantity = 4;

console.log(reportOrder.quantity); // 4
```

The report sees the change even though it did not request one. If the report is computed before the UI modifies the data, the result may differ from a report computed afterward. When multiple places hold the same reference, finding the cause of an unexpected value requires tracing every place that has write access.

Immutability helps narrow the question: once a version of data has been created, readers can trust that its contents will not change on their own. When an update is needed, the program creates a new version and switches usage to that version.

```mermaid
flowchart TD
    A["Order version v1"] --> B["UI reads v1"]
    A --> C["Report reads v1"]
    D["Update quantity command"] --> E["Transform function"]
    A --> E
    E --> F["Order version v2"]
    F --> G["New reader reads v2"]
```

Readers already using v1 can still finish their work with the old data. Readers starting after the update receive v2. This makes it clear when data changes and reduces hard-to-predict side effects.

However, immutability alone does not solve every concurrency problem. If two commands are both based on v1, both can produce different versions. The application still needs merge rules, version checks, command serialization, or transactions at the authoritative boundary.

## 3. How Does TypeScript Express Read-Only Intent?

TypeScript provides modifiers that help the compiler catch many unintended write operations.

### `const` only fixes the binding

```ts
const settings = { theme: "light" };
settings.theme = "dark"; // Valid
```

If you want a property not to be reassigned through that type, use `readonly`:

```ts
type Settings = {
  readonly theme: string;
};

const settings: Settings = { theme: "light" };
// settings.theme = "dark"; // Type-check error
```

For arrays, `readonly T[]` or `ReadonlyArray<T>` disallows calling mutating array methods through that reference:

```ts
const ids: readonly string[] = ["O-401", "O-402"];
// ids.push("O-403"); // Error
// ids[0] = "O-999";  // Error
```

However, `readonly` usually only takes effect at compile time. It does not automatically lock the JavaScript object at runtime. If another alias holds a mutable type, that alias can still modify the same object:

```ts
type MutableProfile = { name: string };
type ReadonlyProfile = Readonly<MutableProfile>;

const mutable: MutableProfile = { name: "An" };
const reader: ReadonlyProfile = mutable;

// reader.name = "Bình"; // Error via reader
mutable.name = "Bình";   // Valid via mutable
console.log(reader.name); // "Bình"
```

Therefore, a read-only type is part of the API contract, not a memory isolation mechanism. To ensure data is truly stable, you must guarantee that no writer is allowed to modify the shared object, or create a separate copy for the reader.

### `Readonly<T>` is shallow

`Readonly<T>` makes direct properties of `T` read-only. It does not automatically make every nested object immutable:

```ts
type Profile = {
  readonly id: string;
  readonly address: {
    city: string;
  };
};

const profile: Profile = {
  id: "U-01",
  address: { city: "Hà Nội" },
};

// profile.id = "U-02"; // Error
profile.address.city = "Đà Nẵng"; // Valid
```

If the contract requires deep read-only guarantees, you can use a recursive type for plain data:

```ts
type DeepReadonly<T> =
  T extends (...args: any[]) => any
    ? T
    : T extends readonly (infer U)[]
      ? readonly DeepReadonly<U>[]
      : T extends object
        ? { readonly [K in keyof T]: DeepReadonly<T[K]> }
        : T;

type ImmutableProfile = DeepReadonly<{
  id: string;
  address: { city: string };
  tags: string[];
}>;

const profile: ImmutableProfile = {
  id: "U-01",
  address: { city: "Hà Nội" },
  tags: ["reader"],
};

// profile.address.city = "Đà Nẵng"; // Type-check error
// profile.tags.push("writer");     // Type-check error
```

This is an illustrative type for plain objects and arrays. For `Map`, `Set`, `Date`, classes with internal state, functions, or buffers, a dedicated contract must be defined. A generic recursive type cannot automatically infer all hidden mutation behaviors inside those types.

## 4. Locking Objects at Runtime: `Object.freeze`

If you need to prevent direct property modifications at runtime, JavaScript provides `Object.freeze`:

```ts
"use strict";

const config = Object.freeze({
  retries: 3,
  mode: "safe",
});

// config.retries = 5; // TypeError in strict mode
```

A frozen object does not allow adding properties, deleting properties, or changing locked data properties. For arrays, mutating operations such as element assignment, `push`, or `pop` also cannot succeed.

The key point is that `Object.freeze` only performs a **shallow freeze**:

```ts
"use strict";

const order = Object.freeze({
  id: "O-402",
  customer: {
    name: "Lan",
  },
});

order.customer.name = "Mai"; // Still modifiable
console.log(order.customer.name); // "Mai"
```

The outer layer of `order` is frozen, but `customer` is another object and has not been frozen. If a reader can access the child object, the observable state of the entire structure can still change.

### Conditional deep freezing

You can write a recursive function to freeze plain objects and arrays, but you must clearly restrict the data domain. The example below handles objects with a standard or null prototype and arrays; it rejects class instances, accessors, and built-in types instead of pretending to lock their internal state:

```ts
function deepFreezePlain(
  value: unknown,
  seen = new WeakSet<object>()
): void {
  if (typeof value === "function") {
    throw new TypeError("Functions are not supported in snapshot data");
  }
  if (value === null || typeof value !== "object") return;

  const object = value as object;
  if (seen.has(object)) return;

  const prototype = Object.getPrototypeOf(object);
  const isArray = Array.isArray(object);
  if (!isArray && prototype !== Object.prototype && prototype !== null) {
    throw new TypeError("Only plain objects and arrays are supported");
  }

  seen.add(object);

  for (const key of Reflect.ownKeys(object)) {
    const descriptor = Object.getOwnPropertyDescriptor(object, key);
    if (!descriptor || !("value" in descriptor)) {
      throw new TypeError("Accessors are not supported in snapshot data");
    }
    deepFreezePlain(descriptor.value, seen);
  }

  Object.freeze(object);
}

const snapshot = {
  id: "O-403",
  lines: [{ sku: "P-01", quantity: 2 }],
};

deepFreezePlain(snapshot);
// snapshot.lines[0].quantity = 5; // Cannot be modified at runtime
```

The function uses a `WeakSet` to avoid infinite loops when the structure contains circular references. It is only suitable for the stated plain-data contract. If the data contains `Map`, `Set`, `Date`, `TypedArray`, class instances, or accessors, you must handle them according to their specific types or convert them into a plain snapshot format before freezing.

You should not call deep freeze by default on every object in an application. Recursive traversal incurs a cost proportional to the number of objects and properties; large or frequently created structures may incur significant overhead. In many systems, controlling write access through the API and intentionally creating snapshots is sufficient.

### Distinguishing freeze, seal, and preventExtensions

| Mechanism | Add new properties | Delete properties | Reassign existing properties |
| --- | --- | --- | --- |
| `Object.preventExtensions` | No | Possible | Possible if writable |
| `Object.seal` | No | No | Possible if writable |
| `Object.freeze` | No | No | No for frozen data properties |

These mechanisms apply to an object shallowly. They control the shape and descriptors of the object, and do not automatically make referenced resources or internal state immutable.

## 5. Creating New Versions Instead of Modifying Input Data

An immutable transformation takes old data and returns new data. The function does not modify objects owned by the caller.

Using the order example:

```ts
type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  status: "draft" | "paid";
  lines: readonly OrderLine[];
}>;

function withLineQuantity(
  order: Order,
  lineId: string,
  nextQuantity: number
): Order {
  if (!Number.isSafeInteger(nextQuantity) || nextQuantity <= 0) {
    throw new Error("Quantity must be a positive safe integer");
  }

  let found = false;
  const nextLines = order.lines.map((line) => {
    if (line.lineId !== lineId) return line;
    found = true;
    return { ...line, quantity: nextQuantity };
  });

  if (!found) throw new Error("Order line not found");

  return {
    ...order,
    lines: nextLines,
  };
}

const orderV1: Order = {
  id: "O-404",
  status: "draft",
  lines: [
    { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};

const orderV2 = withLineQuantity(orderV1, "L-1", 4);

console.log(orderV1.lines[0].quantity); // 2
console.log(orderV2.lines[0].quantity); // 4
console.log(orderV1 === orderV2); // false
console.log(orderV1.lines === orderV2.lines); // false
console.log(orderV1.lines[1] === orderV2.lines[1]); // true
```

The function creates a new order object, a new lines array, and a new object for the updated line. Unchanged lines are shared by reference. Because `OrderLine` is declared read-only in the contract, recipients must not modify the shared lines.

This approach has three benefits:

1. **Clear history:** v1 still retains the old quantity; v2 reflects the post-update result.
2. **Easy comparison:** it is possible to determine which version was passed into a computation or a render pass.
3. **Safe sharing:** only the changed parts need new allocation, while the remaining immutable parts can be shared.

### Updating an element in an array

For add, filter, or replace operations, you can create a new array:

```ts
const added = [...orderV1.lines, {
  lineId: "L-3",
  sku: "P-03",
  quantity: 1,
  unitPriceVnd: 90_000,
}];

const withoutLine = orderV1.lines.filter((line) => line.lineId !== "L-1");

const replaced = orderV1.lines.map((line) =>
  line.lineId === "L-1"
    ? { ...line, quantity: 5 }
    : line
);
```

These operations do not modify the original array. However, spread and `filter` only create a new array; retained element objects are still shared. That is the desired behavior if those elements are immutable by contract.

For nested objects, copies must be created along the exact changed path. For example, updating a customer's address:

```ts
const nextState = {
  ...state,
  order: {
    ...state.order,
    customer: {
      ...state.order.customer,
      address: {
        ...state.order.customer.address,
        city: "Đà Nẵng",
      },
    },
  },
};
```

Only the objects on the path from `state` to `city` are newly created. Other branches are shared. If a shared branch still has a mutable writer, it can cause multiple versions to be altered; structural sharing is only safe when the shared parts truly are not modified.

## 6. Structural Sharing and Persistent Data Structures

Copying the entire data tree on every update is often expensive. **Structural sharing** is the technique of creating new nodes where changes occur and reusing unchanged nodes.

For example, an order has thousands of lines but only one line is edited. We do not necessarily have to deep-clone all lines. We can create a new array and a new line object while keeping references to the other lines as in the example above.

A **persistent data structure** is a data structure that preserves old versions after updates. The structure often uses trees or tries to share unchanged branches, allowing updates to avoid copying the entire dataset. Immutable collection libraries implement different strategies; check the library's characteristics rather than assuming every operation is O(1).

| Update approach | Typical work | Characteristics |
| --- | --- | --- |
| Array copy with spread | O(n) elements traversed and references copied | Simple, suitable for small/medium arrays |
| Map/filter | Usually O(n) for one pass | Readable and produces a new array |
| Copy-on-write along the path | Creates objects/arrays at affected levels | Shares unchanged parts |
| Persistent tree/trie | Updates nodes along the path | Can be efficient for large collections, at the cost of more complex structure and API |
| In-place modification of a private buffer | Writes only the region that needs updating | Efficient when exclusive ownership is guaranteed |

No single structure is always optimal. For an array of a few dozen elements, spread is usually easy to understand and fast enough. For a very large collection updated frequently, measure the cost of creating versions and consider a suitable persistent structure.

### Comparing by identity

In many applications, identity helps detect which part actually changed:

```ts
const oldState = {
  user: { id: "U-01", name: "An" },
  settings: { theme: "light" },
};

const newState = {
  ...oldState,
  user: { ...oldState.user, name: "Bình" },
};

console.log(oldState === newState); // false
console.log(oldState.user === newState.user); // false
console.log(oldState.settings === newState.settings); // true
```

A reader can keep its previous processing result for `settings` if that branch's identity has not changed and the contract guarantees it is immutable. This is one reason state management and UI systems often encourage controlled immutable updates.

Identity is only a reliable signal when nobody secretly mutates the old object. If an object is mutated in place while its identity remains the same, shallow comparison mechanisms may wrongly conclude that the data has not changed.

## 7. Data Types Requiring Special Attention

Not every JavaScript object is protected by `Object.freeze` alone.

### `Map` and `Set`

```ts
const scores = new Map<string, number>();
scores.set("An", 10);

Object.freeze(scores);
scores.set("Bình", 20); // Elements can still be added
console.log(scores.size); // 2
```

`Map` and `Set` store data in internal slots. Freezing the object does not block methods like `set`, `add`, `delete`, or `clear`. TypeScript has `ReadonlyMap` and `ReadonlySet` to express read-only APIs, but another `Map`/`Set` alias can still mutate the same structure.

One way to protect them is to keep the mutable collection inside a module and only expose read operations or separately created snapshots. If a snapshot returns a new `Map`, remember that objects used as keys/values may still be shared by reference.

### `Date`

`Date` has state-mutating methods such as `setTime` and `setFullYear`. Freezing a `Date` object does not stop those methods from changing the internal time value. A safer contract can store timestamps as numbers or normalized ISO strings, and create a new `Date` when manipulation is needed.

### `TypedArray` and `ArrayBuffer`

Elements of a `TypedArray` can be written by index. Multiple views can share the same `ArrayBuffer`. `subarray()` creates a view sharing the memory region, whereas `slice()` creates a copy of the elements. For a non-empty typed array, `Object.freeze` typically throws a `TypeError`; it should not be used as a way to freeze numeric buffers.

In high-performance data processing, modifying a private buffer can be the right choice. Clearly define the owner, the writable index range, when the buffer is published to readers, and how synchronization works across multiple workers. Immutability can be guaranteed at API boundaries or across processing stages, even when an internal working region is updated in place.

### Objects with behavior or external resources

Class instances may hold hidden state, getters/setters, or resources such as sockets and file handles. Freezing properties does not make external resources immutable. For this kind of data, design command APIs with clear ownership, or convert them into plain snapshots for sharing.

## 8. When Is Immutability Especially Useful?

| Scenario | Benefit | How to apply |
| --- | --- | --- |
| Multiple components reading state together | Readers do not see unintended changes | Share immutable snapshots |
| Computations needing repeatable testing | Same inputs produce same outputs | Pure functions, do not mutate arguments |
| Need to keep history or undo/redo | Previous versions remain intact | Create new state and keep references to old versions |
| Asynchronous processing | Readers can finish on a stable snapshot | Capture version at the start of the task |
| Caching or memoization | Stable identity and content enable result reuse | Use structural sharing and appropriate cache keys |
| Sending data across worker/module boundaries | Write-access contracts are easier to determine | Snapshots or independent data messages |

Immutability does not mean all data must be copied before reading. If a buffer is exclusively owned by one task, in-place updates within that task can be safe and efficient. Before publishing the buffer to other readers, the application can end the write phase and transition to a read-only phase.

In an ECS architecture, systems can be scheduled so that one system writes components during an update phase, and then other systems read the data in the next phase. This creates a phased mutation contract. In batch processing, each batch can own a separate output region and merge results after completion. These designs reduce contention without forcing every internal operation to allocate new objects.

With **SIMD (Single Instruction, Multiple Data)**, a computation can process multiple numeric elements in lanes simultaneously. A pipeline can keep input columns stable for multiple readers and write vectorized results into a separate output buffer. If computing in place to reduce allocations, ensure the task has exclusive write access to that data region and that no reader still needs the old version. SIMD increases computational throughput; it does not provide immutability or solve buffer ownership on its own.

## 9. Costs and Limits of the Immutable Approach

Immutability improves reasoning but can increase costs:

- **Allocation:** creating new objects and arrays increases the number of allocations.
- **Copying:** spread or `map` on large arrays requires traversing elements, even when elements are just references.
- **Garbage collection:** many temporary versions can increase memory collection pressure.
- **Retained memory:** if the application keeps many old snapshots, shared branches stay alive until no references remain.
- **Update complexity:** with deeply nested structures, creating new objects along the path can be verbose without appropriate helpers or libraries.
- **Mutable boundaries:** integrating with inherently mutable APIs, libraries, or buffers still requires conversion and ownership rules.

A balanced approach is to partition the lifecycle:

1. Receive external data and validate the contract.
2. Normalize into a snapshot that can be shared with readers.
3. Process commands using transform functions, creating a new version or writing into a private exclusively owned region.
4. Verify invariants and publish the new version.
5. Clean up old snapshots when no readers need them anymore.

There is no need to deep-clone on every read. Nor is there a need to freeze every object in production if the contract and ownership are already enforced at a trusted boundary. Choose the level of protection appropriate to the risk and cost.

## 10. Verifying Immutability

A good test must check both the **new result** and the **old input**:

```ts
const original: Order = {
  id: "O-405",
  status: "draft",
  lines: [
    { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};

const updated = withLineQuantity(original, "L-1", 3);

if (original.lines[0].quantity !== 2) {
  throw new Error("Function mutated the input");
}
if (updated.lines[0].quantity !== 3) {
  throw new Error("New version has incorrect quantity");
}
if (original === updated || original.lines === updated.lines) {
  throw new Error("Updated structure must have a new identity");
}
if (original.lines[1] !== updated.lines[1]) {
  throw new Error("This example expects sharing unchanged lines");
}
```

Cases that should be added:

| Check | Expected outcome |
| --- | --- |
| Update a valid line | Creates a new version, input remains unchanged |
| Non-existent line ID | Throws an error, does not produce an updated result |
| Zero, negative, or non-integer quantity | Rejected |
| Empty list | Returns an appropriate version or errors per contract |
| Modify a child object | Old versions are not affected |
| Unchanged line | May retain old identity if structural sharing policy allows |
| Shared `Map` or `TypedArray` | Verify writers cannot alter data currently in use by readers |
| Two commands based on the same version | Rules exist to detect conflicts or merge |

You can check freezing at runtime with `Object.isFrozen`, but checking only the outermost object does not prove the whole structure is deeply frozen. Test according to the contract of each data type, while avoiding treating tests as a substitute for clear ownership.

## 11. Practice Exercises

1. **Distinguish binding and object:** explain why `const user = { name: "An" }` still allows modifying `user.name`, but does not allow reassigning `user`.
2. **Find gaps in readonly:** given `type State = Readonly<{ profile: { name: string } }>`. Identify which assignments TypeScript rejects and which remain valid.
3. **Fix a mutable function:** rewrite a function that changes an order line's quantity so that it returns a new object, does not mutate the input, and preserves references to unchanged lines.
4. **Evaluate deep freeze:** explain why `Object.freeze(new Map())` does not prevent `set`, and why a `TypedArray` needs a separate buffer contract.
5. **Choose a strategy:** an application processes tens of millions of numeric values in a hot loop. Propose how to handle buffer ownership, write phases, read phases, and snapshot publication timing. State the measurements needed before deciding between copying and updating in place.

## Key Takeaways

**Immutability is a contract about observable state, not simply a keyword.** `const` fixes the binding, `readonly` helps the compiler check write permissions, `Object.freeze` shallowly locks properties at runtime, and deep immutability requires controlling all substructures and all reference paths that could mutate data. Creating new versions and sharing unchanged structures makes reasoning easier for readers; for large buffers or batch processing, a private mutable region can be used and then published upon completion. Choose the level of immutability based on your system's contracts, ownership, and performance measurements.
