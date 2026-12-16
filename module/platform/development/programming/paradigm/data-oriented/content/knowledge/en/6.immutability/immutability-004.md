# Defensive Copying at Inputs and Outputs

In **DATA_ORIENTED_PROGRAMMING**, data crossing module boundaries is generally expected to represent a value with clear semantics: given the same inputs, a transformation should produce the same output. This assumption breaks easily when two places hold references to the same mutable array or object. **Defensive copying** is a way to establish data ownership: a module makes appropriate copies when accepting data in and when returning data out, so callers cannot accidentally alter state held by the module.

This lesson belongs to the **Immutability** chapter. We will distinguish copying on input (*copy-in*) and on output (*copy-out*), shallow and deep copying, immutable data, memory costs, and alternatives such as safe sharing or ownership transfer. This is a technique supporting the broader goal of data-oriented programming: clarifying contracts, reducing mutable state, and separating processing from data representation. It does not mean every function must duplicate all data.

## 1. Learning Objectives

After this lesson, you will be able to:

- Detect bugs caused by **aliasing**: multiple references pointing to mutable data.
- Determine when to copy **on input** and **on output** to maintain module invariants.
- Choose among shallow copies, controlled deep copies, immutable objects, shared structures, and ownership transfer.
- Write and test a safe data boundary in TypeScript; contrast it with `List.copyOf` and *unmodifiable views* in Java.
- Weigh allocation counts, memory bandwidth, GC, locality, batch processing, ECS, and SIMD before copying large volumes of data.

## 2. The Core Problem: Same Data with Multiple Implicit Owners

Suppose an invoicing module receives a list of order lines. An error-prone implementation looks like this:

```ts
type Line = { sku: string; quantity: number };

class UnsafeOrder {
  private readonly lines: Line[];

  constructor(lines: Line[]) {
    this.lines = lines; // retains reference to caller's array
  }

  getLines(): Line[] {
    return this.lines; // exposes internal reference directly
  }

  totalQuantity(): number {
    return this.lines.reduce((sum, line) => sum + line.quantity, 0);
  }
}

const source: Line[] = [{ sku: "A", quantity: 2 }];
const order = new UnsafeOrder(source);

source[0].quantity = 20; // modified via input reference
console.log(order.totalQuantity()); // 20, even though order had no update call

const exposed = order.getLines();
exposed.push({ sku: "B", quantity: 3 }); // modified via output reference
console.log(order.totalQuantity()); // 23
```

TypeScript's `private readonly` keywords do not solve this problem: `readonly` prevents code inside the class from reassigning the `lines` variable, but does not prohibit mutating elements in the array. `private` is TypeScript-level access control; here, the reference was leaked through `getLines`, so external code can still mutate it.

The diagram below shows both sides sharing the same object:

```mermaid
flowchart LR
    A["External source<br/>variable"] --> C["Mutable<br/>Line[] array"]
    B["UnsafeOrder.lines"] --> C
    D["getLines() return"] --> C
```

As a result, calling `totalQuantity()` twice on the same `order` can return two different results without any explicit update call on `order`. In programs with multiple asynchronous processing steps, this situation is even harder to track down: one step retains a reference to data that another step alters later.

**Aliasing is not always wrong.** If a value is genuinely immutable or has a clear ownership-transfer contract, sharing references can be completely safe and economical. The problem arises when users do not know who is permitted to modify data, when, and through which path.

## 3. Two Directions of Defensive Copying and Ownership Contracts

| Interface point | Risk | Safeguard | Commitment to publish |
| --- | --- | --- | --- |
| **Input**: caller → module | Caller modifies data after passing it to the module | Copy mutable parts before storing | Subsequent changes by caller do not alter the module's snapshot |
| **Output**: module → caller | Caller modifies returned object and indirectly affects internal state | Return a copy or a truly immutable structure | Caller cannot modify module state through the result |
| **Between internal steps** | Two steps modify a buffer without convention | Single owner, read-only interface, or snapshot | Which step has write permission, and what the data lifetime is |

For example: an inventory report needs to reflect state at a point in time. When generating the report, you can copy the list of products and quantities into a snapshot, and then run summing, sorting, and filtering transformations over that data. If the snapshot contains only immutable values, multiple transformations can share it without copying in every function.

A clear way to state the contract:

> The `OrderSnapshot` constructor accepts a validated list of order lines, copies the necessary data at call time, and retains no references to mutable elements owned by the caller. Each call to `getLines()` returns an independent copy. No method mutates the snapshot after creation.

This contract describes **observable behavior**. It does not mandate a specific data type or library. Inside the module, local variables can still be used while constructing data, as long as unintended shared state is not exposed.

## 4. TypeScript Example: Copying Input and Output Properly

The example below uses order lines consisting of only two primitive values: `sku` as a string and `quantity` as a number. Because `string` and `number` contain no nested objects needing copying, we can copy **the array and each element** without implementing a general recursive copier.

### 4.1. Creating a snapshot without retaining caller references

```ts
type Line = {
  sku: string;
  quantity: number;
};

class OrderSnapshot {
  #lines: Line[];

  constructor(input: readonly Readonly<Line>[]) {
    if (input.length === 0 || input.length > 100) {
      throw new RangeError("Order must have between 1 and 100 lines");
    }

    this.#lines = input.map((line) => {
      const sku = line.sku.trim();

      if (sku.length === 0 || sku.length > 32) {
        throw new RangeError("SKU must be 1 to 32 characters long");
      }
      if (
        !Number.isSafeInteger(line.quantity) ||
        line.quantity < 1 ||
        line.quantity > 1000
      ) {
        throw new RangeError("quantity must be an integer from 1 to 1000");
      }

      // Create a new element, retaining no alias to the original line.
      return { sku, quantity: line.quantity };
    });
  }

  getLines(): Line[] {
    // Copy both the array and each element object.
    return this.#lines.map((line) => ({ ...line }));
  }

  totalQuantity(): number {
    return this.#lines.reduce(
      (sum, line) => sum + line.quantity,
      0
    );
  }
}
```

`#lines` is a JavaScript private field and cannot be accessed directly via normal property lookup from outside the class. The constructor **validates and constructs new data** in the same pass as receiving input, rather than keeping the original array. The `getLines()` method creates a new object for each line; copying only the array (`return [...this.#lines]`) would still let the caller modify `quantity` on the shared elements.

The limits of 100 lines, 32 characters, and 1–1000 units are illustrative rules. In a real application, they must come from the business contract. This example uses an input type checked at the TypeScript level; when receiving untrusted JSON, CSV, or messages, **decode from `unknown` and validate the shape at the boundary before calling the constructor**. TypeScript does not perform that runtime validation.

### 4.2. Testing both directions of reference leakage

```ts
const callerLines: Line[] = [{ sku: " A ", quantity: 2 }];
const snapshot = new OrderSnapshot(callerLines);

callerLines[0].quantity = 999;
callerLines.push({ sku: "B", quantity: 4 });

console.log(snapshot.getLines());
// [{ sku: "A", quantity: 2 }]

const returned = snapshot.getLines();
returned[0].quantity = 5;
returned.push({ sku: "C", quantity: 7 });

console.log(snapshot.totalQuantity()); // 2
console.log(snapshot.getLines());
// [{ sku: "A", quantity: 2 }]
```

On input, the caller is free to modify the old array without affecting the snapshot. On output, the caller is free to modify the copy it received without modifying data inside the snapshot. Returning a copy **does not guarantee the caller won't corrupt their own copy**; it only protects the state owned by the module.

Note: the internal state `#lines` is still an array that can be modified **by code inside the class**. The class provides externally observable immutability by not exposing mutating methods and not leaking references. If a developer adds a method that mutates `#lines`, they must update the snapshot contract or change the implementation.

## 5. How Does Shallow Copying Differ from Deep Copying?

A **shallow copy** creates a new container while keeping references to the nested objects inside. A **deep copy** creates independent objects for the entire portion of the data graph needing protection. However, copying everything is not always required: the necessary copy depth depends on structure and ownership.

```ts
const original = {
  sku: "A",
  metadata: {
    tags: ["fragile"],
  },
};

const shallow = { ...original };
shallow.metadata.tags.push("priority");

console.log(original.metadata.tags);
// ["fragile", "priority"] — still shares metadata and tags
```

For this structure, if the module needs to maintain an independent snapshot, it can copy intentionally:

```ts
type PackageRecord = {
  sku: string;
  metadata: {
    tags: string[];
    expiresAt: Date;
  };
};

function copyPackage(source: PackageRecord): PackageRecord {
  return {
    sku: source.sku,
    metadata: {
      tags: [...source.metadata.tags],
      expiresAt: new Date(source.metadata.expiresAt.getTime()),
    },
  };
}
```

This function copies all parts that **can mutate** in the current structure: the `metadata` object, the `tags` array, and `Date`. If `metadata.extra: { ... }` is added later, the copy contract must be revisited; intentional copying does not automatically keep up with schema changes.

| Technique | What does it copy? | Typical limitations |
| --- | --- | --- |
| `[...array]`, `array.slice()` | Outermost array | Object elements still share references |
| `{ ...object }` | Outermost object, first-level fields | Nested objects, Maps, Sets, Dates, arrays may still be shared |
| `new Map(oldMap)`, `new Set(oldSet)` | New Map/Set container | Objects in keys/values or elements are still shared |
| Branch-by-branch copy per schema | Mutable fields that the module needs to own | Must be maintained when schema changes |
| `structuredClone(value)` | Many *structured-cloneable* data forms, including arrays, objects, Map, Set, Date | Not every value is cloneable; behavior with prototypes/special classes needs review |
| Deep immutability or ownership transfer | May avoid copying on every read | Must genuinely guarantee no other write paths remain |

**Do not treat `JSON.parse(JSON.stringify(value))` as a general deep-copy function.** It can drop `undefined`, alter `Date` representations, turn special numeric values into `null`, omit non-JSON-representable data, and fail on circular references. `structuredClone` handles more data types, yet still does not replace decisions about data domain, class types, and ownership.

`Date` objects illustrate another pitfall: `Object.freeze(new Date(...))` does not make internal operations like `setTime()` immutable. To protect a point in time, store a **primitive timestamp** or copy the `Date` on input/output.

## 6. When Already Truly Immutable, Copy-Out Is Not Strictly Necessary

Another strategy is to **copy on input** and then freeze the entire portion of the graph accessible to the caller. For records containing only primitive values, this can be done explicitly:

```ts
type ImmutableLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type FrozenOrder = Readonly<{
  id: string;
  lines: readonly ImmutableLine[];
}>;

function makeFrozenOrder(
  id: string,
  source: readonly ImmutableLine[]
): FrozenOrder {
  // Assumes id and lines have already passed contract validation.
  const lines = Object.freeze(
    source.map((line) =>
      Object.freeze({ sku: line.sku, quantity: line.quantity })
    )
  );
  return Object.freeze({ id, lines });
}

const source = [{ sku: "A", quantity: 2 }];
const frozen = makeFrozenOrder("O-1", source);
source[0].quantity = 99;

console.log(frozen.lines[0].quantity); // 2
```

`frozen` has its root object, `lines` array, and every line individually frozen with `Object.freeze`. Because leaves are only `string`/`number`, we can return a reference to `frozen.lines` without creating a new copy on every read. **This is deep immutability for the exact structure illustrated**, not a general guarantee for every kind of object. If a mutable `metadata.tags` array is added, that layer must be protected as well.

Key points to remember:

- `readonly` in TypeScript primarily catches improper assignments at **type-check time**; it does not block JavaScript code or cast values at runtime.
- `Object.freeze` by default freezes only the **surface of one object**; it is not recursive and does not automatically make a `Map`/`Set` or `Date` immutable with respect to their internal operations.
- A safely shared immutable structure can be **much cheaper** than copying out on every call, especially when results are large and read by many transformations.

Both strategies are valid depending on the contract: **copy-out** is convenient when the API wants to hand the caller a mutable record; **returning an immutable reference** is convenient when multiple callers only need to read a stable snapshot.

## 7. Java Example: A Copy Is Not the Same as an Unmodifiable View

In Java, the difference between an **unmodifiable view** and an **independent copy** is a frequent source of bugs:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class DefensiveCopyDemo {
    record Line(String sku, int quantity) {}

    public static void main(String[] args) {
        List<Line> input = new ArrayList<>();
        input.add(new Line("A", 2));

        List<Line> view = Collections.unmodifiableList(input);
        List<Line> snapshot = List.copyOf(input);

        input.add(new Line("B", 3));

        System.out.println(view.size());     // 2: view sees the change
        System.out.println(snapshot.size()); // 1: independent container
    }
}
```

`Collections.unmodifiableList(input)` prevents modification through the **view**, but if another place still holds `input`, the data behind the view still changes. `List.copyOf(input)` returns an unmodifiable list with the element contents at call time; an implementation may reuse an already-immutable input list without reallocating, while still preserving container snapshot semantics.

In the example above, `Line` is a `record` containing `String` and `int`, so elements have stable values. If an element has fields like `List`, `Date`, or an object with setters, **`List.copyOf` does not deep-copy each element**. You must construct genuinely immutable records or copy nested parts according to the contract.

This is also why a Java API returning `List.copyOf` might not need an extra copy-out if all elements are safe to share; whereas an API returning `List<MutableObject>` must consider protecting those elements themselves.

## 8. Designing Boundaries with Untrusted Data and I/O

Copying does not equal **validation**. If a client sends `quantity: "abc"`, copying the object merely creates another object that still has the wrong value. At the boundary, decode and validate before or during snapshot creation, and only pass values meeting the contract into domain transformations.

```mermaid
flowchart LR
    A["External payload<br/>unknown"] --> B["Decode + validate"]
    B -->|Valid| C["Create snapshot / copy-in"]
    B -->|Invalid| X["Structured error"]
    C --> D["Pure transformations"]
    D --> E["Immutable result<br/>or copy-out"]
    E --> F["I/O orchestration"]
```

In practice, validation and copying can be combined in a single pass like the constructor in section 4. When there is a risk that input data is mutated **while** validating and copying (such as a buffer shared across threads), ensure a consistent snapshot using locks, version checks, transactions, or ownership-transfer mechanisms. Simply calling a copy function does not create a consistent transaction against a concurrently written source.

Additionally, **copy-out protects in-memory state**, not persisted state automatically. If two requests simultaneously modify an order in a database, the application still needs contention control and transaction rules. Data ownership boundaries and transaction boundaries are related but distinct concerns.

## 9. Testing Defensive Copying Contracts

Tests that only call a read method once often miss aliasing bugs. Intentionally **mutate data at every place where a reference might leak**, and verify that the snapshot stays stable.

| Scenario | Check needed |
| --- | --- |
| Modify an element in the input array after constructor | Internal data keeps its creation-time values |
| `push` or `splice` the input array | Line count in the snapshot stays unchanged |
| Modify a line in the result of `getLines()` | Subsequent calls return old data, unchanged |
| `push` into the result of `getLines()` | Element count in the snapshot stays unchanged |
| Input contains nested arrays/objects/Dates | Copy protects all mutable branches per contract |
| Use `Collections.unmodifiableList` on a still-mutable source list | Test confirms the view reflects changes to the source list |
| Use genuinely immutable data for sharing | No valid update path changes results seen by consumers |
| Invalid data prior to copying | Rejected or normalized strictly per published policy |

A short test for the TypeScript example:

```ts
const outside: Line[] = [{ sku: "A", quantity: 2 }];
const order = new OrderSnapshot(outside);

outside[0].quantity = 9;
outside.push({ sku: "B", quantity: 1 });

const received = order.getLines();
received[0].quantity = 8;
received.push({ sku: "C", quantity: 1 });

console.assert(order.totalQuantity() === 2);
console.assert(order.getLines().length === 1);
console.assert(order.getLines()[0].quantity === 2);
```

For nested structures, test each layer separately; a test comparing only `source !== copy` is **not sufficient** because child objects may still share references. Also test the property: after a snapshot is successfully created, no valid mutation on caller-owned data alters values read from the snapshot.

## 10. Performance: Copying Has a Cost, Sharing Needs a Contract

Defensive copying trades CPU and memory cost for state control. For an array of `n` elements, copying the whole array typically costs **O(n)** over the copied elements and requires proportional memory. Multi-level copying can cost more depending on the number of objects and edges in the data graph. If `getLines()` always copies out a large array and the caller only reads one field, many allocations are unnecessary.

| Strategy | Benefit | Conditions, trade-offs |
| --- | --- | --- |
| Copy-in once, copy-out on demand | Easy to protect internal state when callers need mutable data | Every return of large data costs time/allocations |
| Copy-in then share an immutable snapshot | Repeated reads need almost no copying | Must guarantee **all** reachable branches are immutable |
| Copy-on-write / persistent data structures | Shares unchanged parts across multiple versions | Adds complexity and structural overhead |
| Ownership transfer | Can avoid copying large buffers | Sender must lose write/use access per the transfer mechanism's contract |
| Return a read-only view with bounded lifetime | Avoids copying on hot read paths | Source must not mutate while the view is in use, or synchronization is required |

**Important example with TypedArray:** `subarray` returns a view sharing the backing buffer, whereas `slice` creates a copy of the elements:

```ts
const quantities = new Int32Array([2, 3, 4]);
const sharedView = quantities.subarray(0, 2);
sharedView[0] = 99;
console.log(quantities[0]); // 99: same buffer

const independent = quantities.slice(0, 2);
independent[0] = 7;
console.log(quantities[0]); // still 99
```

For buffers passed between workers or processes, some APIs allow **transferring** an `ArrayBuffer` instead of copying; after transfer, the source buffer is *detached* according to that API's semantics. Using `SharedArrayBuffer`, on the other hand, is **true shared memory** and requires proper synchronization. The two mechanisms cannot be treated as providing the same immutability guarantees.

In large-scale data processing, memory layout and locality can matter more than object-level copies:

- **AoS/SoA:** an array of objects `[{sku, quantity}, ...]` is convenient for domain logic; a contiguous array of quantities can be favorable for scanning and batch computation. Converting from AoS to SoA itself also incurs a copy/transformation cost.
- **ECS:** components are typically stored in groups for fast system iteration; if every system makes copies of all components at every step, locality benefits can be lost. Define which system owns write access and when data is stable for reading.
- **SIMD:** uniform operations over contiguous numeric data are vectorizable; cloning many objects before each operation does not improve SIMD by itself.
- **Measurement:** measure p95/p99 latency, throughput, allocated bytes, GC, buffer sizes, and copy time under representative load before changing contracts.

The goal is not `copy everywhere`, but **copying at necessary boundaries**, then enabling safe sharing or in-place processing inside a controlled ownership region. If an algorithm uses local mutable state inside a batch, that still fits data-oriented thinking when ownership and input/output immutability are clearly defined.

## 11. Common Pitfalls

1. **Copying the array but not its elements:** `[...lines]` only protects array additions/removals; the caller can still mutate `lines[0].quantity` if elements are shared.
2. **Thinking `readonly` or `private` is a copy:** they do not create new data. When an object is shared, changes through one alias can be observed through another alias.
3. **Freezing the root object while forgetting nested branches:** `Object.freeze(order)` does not make `order.lines` or an internal `Map`/`Date` immutable in the intended sense.
4. **Treating an unmodifiable view as a snapshot:** a view can reflect source mutations from another path. Distinguish write access through the view from data independence.
5. **Unconditional deep cloning:** can increase GC and memory bandwidth costs while breaking reference relationships or type-specific semantics. Clone only the parts required by the contract.
6. **Copying invalid data and assuming it is safe:** copying protects ownership; validating shape, value domains, and business rules remain separate responsibilities.
7. **Ignoring snapshot timing:** if the source can mutate during copying, the result does not necessarily reflect a consistent point in time.
8. **Re-copying at every processing step:** once a snapshot is immutable, multiple reading transformations can use it together; no extra copies are needed merely to express pure-function intent.

## 12. Applied Exercise

A sensor analytics service receives an array of measurement points `{ timestampMs, temperatureC, tags }`. The data receiver may continue updating or reusing the array after the function call. The service needs to keep a snapshot for reporting and supply results to a user interface.

**Requirements:**

1. Describe the ownership contract on **input** and **output**. What is the caller permitted to modify after handing data to the service?
2. Write `createSensorSnapshot(input)` that copies the array and necessary elements. Pay attention to `tags: string[]` as a mutable nested structure; state validation rules for `timestampMs` and `temperatureC`.
3. Write two read APIs: one returning a mutable copy for temporary UI use and one returning an immutable structure. Compare their contracts and costs.
4. Write tests mutating `input[0].tags` and mutating values in the returned result, verifying that the snapshot remains unchanged.
5. For 500,000 measurement points per batch, propose how to measure allocated bytes and processing time before converting numeric data into columnar arrays to leverage cache, batching, or SIMD.

**Self-check:** a snapshot is protected when **no unintended write path** can alter the data it owns. A shallow copy is only sufficient if inner parts are already immutable or no dangerous aliases remain. A deep copy does not need to be the default strategy when clear ownership or immutable sharing can be established.

**Key takeaway:** defensive copying is a tool for designing **data ownership boundaries**. Copy-in prevents callers from altering received data; copy-out prevents callers from altering internal state through outputs. Determine copy depth from the contract and actual data structure, keep transformations easy to test, and measure performance before optimizing memory layout and allocation counts.
