# Verifying Immutability and Detecting Mutations Through Shared References

In **DATA_ORIENTED_PROGRAMMING**, clear data representation and reducing mutable state make processing steps easier to verify. However, a function may look like it "does not mutate data" while still exposing **shared references**: the caller mutates an array it passed in, a consumer mutates a returned object, or two systems hold views into the same buffer. When that happens, data in one processing phase can change **after it was already validated**, making results depend on execution order and making bugs hard to reproduce.

**Immutability** is not just adding `readonly`, `final`, or calling `Object.freeze`. It is a **contract about state observability**: after an immutable value is published, every consumer must observe the same logical value for as long as it uses it. To verify that contract, we must trace reference paths that cause aliasing, attempt to mutate data **from both sides of the API**, and understand the limits of cloning/freezing techniques.

This lesson belongs to the **Testing** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Beyond JavaScript/Node.js examples, we will relate to Java/JVM, primitive arrays, batch snapshots, shared structures, ECS, and SIMD to see when memory sharing helps performance and when it breaks correctness.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **contractual immutability**, **non-reassignable bindings**, **shallow immutability**, **deep immutability**, and **exclusive memory ownership**.
- Draw reference graphs and identify when two access paths point to the same object, array, or `ArrayBuffer`.
- Demonstrate why **shallow copies**, `Object.freeze`, or TypeScript's `Readonly<T>` alone do not protect all nested data.
- Design **copy-in/copy-out** APIs, limit public mutable aliases, and publish snapshots only after transformations complete.
- Write test suites using **`node:test` and `node:assert/strict`** to catch source mutation, output mutation, aliasing, and instability of published data.
- Build property-based tests for *input unchanged*, *output independence*, *snapshot stability*, and *functional equivalence*.
- Test tricky cases: typed arrays, `subarray`, `Buffer.slice`, `Date`, `Map`, `Set`, `structuredClone`, and Java records containing arrays.
- Specify concurrency contracts for `SharedArrayBuffer`, workers, ECS chunks, and batch-processing phases without confusing "each worker uses different indices" with "data is immutable".
- Choose appropriate measurements to balance copy overhead, GC, memory retention, locality, and throughput.

## 2. One Object, Multiple References: The Origin of Aliasing

Suppose a record holds a list of tags:

```js
const original = {
  eventId: "EV-1",
  metadata: { tags: ["active"] },
};

const alias = original;
alias.metadata.tags.push("changed");

console.log(original.metadata.tags);
// ["active", "changed"]
```

`alias` and `original` are not two independent copies of data. They are **two names accessing the same object**:

```mermaid
flowchart LR
    A["original"] --> C["Object Event"]
    B["alias"] --> C
    C --> D["metadata object"]
    D --> E["tags array"]
```

The effect of a write along `alias → metadata → tags` is also observed along `original → metadata → tags`. This is **aliasing**. It is not automatically a bug: sharing references can save copies and is very useful when data **is genuinely not mutated**. Bugs happen when an API **promises** a stable value while still allowing an alias to alter it.

Different kinds of sharing:

| Relationship | Example | Risk |
| --- | --- | --- |
| Two variables pointing to one object | `b = a` | Writing through one name shows up through the other |
| Outer object containing inner array | `{ items: source.items }` | Copies outer shell without copying the array |
| Two views sharing one buffer | `bytes.subarray(...)` | Writing to one view changes the other |
| Closure capturing reference | Callback captures `source` | Old data can be mutated or kept alive too long |
| Cache holding mutable snapshot | `cache.set(id, result)` | Another consumer mutates contents being reused |
| Multiple workers sharing memory | `SharedArrayBuffer` | Requires synchronization and publication rules |

The **reference graph**, not merely type names, reveals which places a write path can affect.

## 3. Five Concepts Frequently Conflated

| Concept | What Is Guaranteed | What Is Not Guaranteed |
| --- | --- | --- |
| **Non-reassignable binding** | `const x` in JavaScript cannot be reassigned to another value | Contents of the object `x` points to can still change |
| **Type-level Readonly** | TypeScript `Readonly<T>`, `readonly` prevents many assignments at compile time | JavaScript runtime does not lock objects, and mutable aliases may still exist |
| **Shallow immutability** | Direct properties on an object cannot be reassigned/modified | Inner objects, arrays, or buffers may still be mutable |
| **Deep contractual immutability** | Reachable **published** data cannot be altered via valid APIs | Does not imply native resources, globals, or time are immutable |
| **Exclusive ownership** | Only one owner writes to a region during a phase; other consumers have no write access yet | Owner can still mutate before publishing; requires clear phase boundaries |

A data-oriented design often combines **immutable data at boundaries between phases** with **mutable buffers having a single owner inside compute phases**. You do not need to freeze every addition inside a SIMD loop. What matters is that no observer sees a state advertised as "finished" while it is still being modified.

### Value Immutability Differs from Reference Stability

A reference can stay constant while the memory it points to is updated. For example:

```js
const scores = [10, 20];
scores[0] = 999; // const does not forbid mutating elements.
```

Conversely, a reassigned variable can point sequentially to **immutable values** where each value itself never changes:

```js
let current = Object.freeze({ version: 1, total: 10 });
current = Object.freeze({ version: 2, total: 20 });
```

That is a model of **publishing new snapshots**. A reader holding version 1's snapshot still sees the old value, provided no alias can mutate its inner components.

## 4. Starting from the Contract at the API Boundary

Suppose a service creates a batch snapshot of learning events. The contract can be stated explicitly:

1. **Copy-in:** after snapshot creation succeeds, the caller mutating input objects/arrays **does not alter** the snapshot.
2. **Copy-out or read-only immutable view:** a caller receiving the result **cannot mutate** internal data via public references.
3. **Never expose raw buffers:** if the snapshot contains a mutable byte array, the API returns only **a copy** when the caller needs byte access.
4. **Preserve semantics:** all events have valid IDs and durations, order is preserved, and totals are exact in milliseconds.
5. **Publication point:** once the snapshot is returned, logical data never changes; updates require creating another snapshot.
6. **API-level error atomicity:** if validation fails, do not mutate source data and do not publish a partial result.
7. **Limits:** record counts, payload sizes, and snapshot lifetimes must have policies suited to the workload.

We will test **both directions**:

```text
Mutable input ── createSnapshot ──> Published snapshot
      │                                  │
      ├── Caller tries to mutate input   ├── Consumer tries to mutate returned object
      └── Caller tries to mutate buffer  └── Consumer tries to mutate view/bytes
                                         │
                             Snapshot values must remain unchanged
```

Validation and copying must happen **before** the snapshot reference escapes outward. When data can be concurrently modified by another worker, copying and validating also require a dedicated synchronization protocol; copying alone does not create an atomic snapshot of a `SharedArrayBuffer`.

## 5. `Object.freeze` and Shallow Copies: Two Traps

```js
const source = {
  eventId: "EV-1",
  details: { tags: ["ok"] },
};

const frozen = Object.freeze(source);
frozen.details.tags.push("injected");
console.log(source.details.tags); // ["ok", "injected"]
```

`Object.freeze(source)` locks direct properties of `source`; it **does not recursively lock** `details` or `tags`.

Similarly, the spread operator creates only a **shallow** copy:

```js
const copied = { ...source };
console.log(copied !== source);                // true
console.log(copied.details === source.details); // true

copied.details.tags.push("again");
console.log(source.details.tags);
// ["ok", "injected", "again"]
```

| Technique | What It Achieves | What It Misses |
| --- | --- | --- |
| `const obj = ...` | Prevents reassigning variable name | Does not protect child properties |
| `{...obj}` | Copies top-level object | Pointers to nested objects are still shared |
| `array.slice()` | New array holding elements | Inner object elements are still shared |
| `Object.freeze(obj)` | Forbids writing/deleting/adding direct properties at runtime | Does not freeze children, internal `Map`, `Date`, or buffers |
| `structuredClone(obj)` | Deeply clones many supported data types | Does not clone everything (e.g., functions); semantics and transfers need care |
| **Intentional schema-driven copy** | Explicitly selects fields, ownership, and types to protect | Has copy cost; needs maintenance when schema changes |

There is no universal clone function for every object and resource. For a known business schema, **copying/validating field by field** is easier to test than expecting a library to guess how to handle `Map`, buffers, class instances, getters, or native handles.

## 6. TypeScript `Readonly` Creates No Runtime Barrier

Example:

```ts
type View = Readonly<{
  id: string;
  tags: string[];
}>;

const mutable = { id: "EV-1", tags: ["ok"] };
const view: View = mutable;

// view.id = "EV-2"; // TypeScript reports a type-level error.
view.tags.push("changed"); // Still allowed: tags is string[].
mutable.id = "EV-3";      // Mutable alias still exists.
```

`Readonly<T>` is only **shallow** readonly. You can combine `readonly string[]`, `ReadonlyArray<T>`, or deep-readonly types to improve static checks, yet:

- Types are **erased at JavaScript runtime**; a JavaScript caller is not subject to TypeScript checks.
- Type assertions/`any`, untyped libraries, or data from `JSON.parse` can bypass constraints.
- An alias with a mutable type may be created **before** passing the object through a readonly API.
- Two views over the same `ArrayBuffer` still share bytes even if both properties are declared `readonly`.

**Runtime tests** remain necessary whenever an API must protect data across trust boundaries, workers, plugins, or external libraries.

## 7. `TypedArray`, `subarray`, `slice`, and Shared Buffers

For columnar data, `Uint8Array`, `Int32Array`, and `Float64Array` are useful because element payloads are uniform and easy to scan sequentially. However, **views** can share the exact same byte region:

```js
const raw = Uint8Array.from([10, 20, 30, 40]);
const view = raw.subarray(1, 3); // Does not copy.
const copy = raw.slice(1, 3);    // On Uint8Array: copies.

view[0] = 99;
console.log(raw[1]);  // 99
console.log(copy[0]); // 20
```

Two views over the same `ArrayBuffer` can have different offsets and lengths, yet **mutating bytes in an overlapping region** is observed through both views.

### The `slice` Naming Trap in Node.js

In Node.js, `Buffer` is built on `Uint8Array`, yet `Buffer.prototype.slice()` historically **creates a view** rather than copying like `Uint8Array.prototype.slice()`:

```js
import { Buffer } from "node:buffer";

const source = Buffer.from([1, 2, 3]);
const view = source.slice(0, 2); // Shares memory with source.
view[0] = 8;
console.log(source[0]);         // 8

const independent = Buffer.from(source.subarray(0, 2));
independent[0] = 7;
console.log(source[0]);         // Still 8.
```

When you want an independent byte copy, pick APIs with an explicit **copy** contract: `Uint8Array.from(input)`, `new Uint8Array(input)` when passing a typed array, or `Buffer.from(view)` in Node.js. **Never** assume every method named `slice` on every byte class copies.

### Why Shouldn't You Freeze a Typed Array Directly?

`Object.freeze` is not a universal way to lock buffers. On current compliant JavaScript engines, **freezing a non-empty typed array typically throws `TypeError`** because it has indexed elements that cannot be frozen via standard object mechanics:

```js
const bytes = Uint8Array.from([1, 2]);
// Object.freeze(bytes); // Typically throws TypeError.
```

Freezing **an object holding a `bytes` property** does not lock the array's contents either. If an API requires immutable byte data, **keep the bytes private** and publish only copies or a controlled read interface.

## 8. Broken Example: A "Readonly" Service That Still Leaks Data

```js
function unsafeSnapshot(batch) {
  return Object.freeze({
    id: batch.id,
    events: batch.events,
    payload: batch.payload,
  });
}

const source = {
  id: "B-1",
  events: [{ eventId: "EV-1", durationMs: 10 }],
  payload: Uint8Array.from([1, 2, 3]),
};
const snapshot = unsafeSnapshot(source);

source.events[0].durationMs = 999;
snapshot.payload[0] = 99;

console.log(snapshot.events[0].durationMs); // 999
console.log(source.payload[0]);             // 99
```

The API froze the outer shell yet **kept references** to the source event array and typed array. The bug goes both ways: the caller mutates input after snapshot creation; the consumer mutates output, altering the input. No test that merely calls `unsafeSnapshot` and checks `snapshot.id` can catch this defect.

## 9. API Design: Copy-In, Freeze Plain Data, Copy-Out for Bytes

We build a snapshot for a learning batch. Contract:

- `id` is a non-empty ASCII string of 1 to 32 characters matching the validation pattern.
- `events` is an array of plain objects; each element has `eventId`, `durationMs` as a **non-negative safe integer**, and a `tags` array of strings.
- `payload` is a finite-length `Uint8Array`, **copied in**.
- The snapshot publishes only an event array that has been **copied and frozen down to all nested levels actually present**.
- The byte payload is kept private inside a closure; `copyPayload()` always returns a fresh copy.
- Total duration is computed using `bigint` to sum many safe integers without losing precision.
- All checks execute before returning the snapshot. No mutable references to input are retained.

### 9.1. Why Not Just Call `structuredClone` Then `Object.freeze`?

`structuredClone` can copy many objects and typed arrays, but **top-level freezing is still not deep freezing**, and `Object.freeze` cannot make a typed array immutable. Moreover, `structuredClone` does not preserve arbitrary prototypes/class behaviors the way a domain model might expect. For an API with a clear schema, we can **clone only the fields we store**, validate numeric domains, and control read/write paths in code.

The example below can run with **Node.js 20+**, using **ES modules `.mjs`**, with no external test library installation needed.

## 10. Node.js: Implementing and Testing Snapshots in One File

Save the entire block to `snapshot.test.mjs`; run:

```text
node --test snapshot.test.mjs
```

This is a **source example for self-practice**. The article does not claim the command was executed. The code includes the API, source/caller mutation tests, and a check across multiple dataset sizes.

```js
import test from "node:test";
import assert from "node:assert/strict";

const ID = /^[A-Z0-9-]{1,32}$/;
const MAX_EVENTS = 10_000;
const MAX_BYTES = 4 * 1024 * 1024;

function createSnapshot(input) {
  if (input === null || typeof input !== "object") {
    throw new TypeError("Batch must be an object");
  }
  if (typeof input.id !== "string" || !ID.test(input.id)) {
    throw new TypeError("Invalid batch ID");
  }
  if (!Array.isArray(input.events) ||
      input.events.length > MAX_EVENTS) {
    throw new TypeError("events is not a valid array");
  }
  if (!(input.payload instanceof Uint8Array) ||
      input.payload.byteLength > MAX_BYTES) {
    throw new TypeError("payload is not a valid Uint8Array");
  }

  const ids = new Set();
  const ownedEvents = input.events.map((row) => {
    if (row === null || typeof row !== "object" ||
        typeof row.eventId !== "string" ||
        !ID.test(row.eventId) || ids.has(row.eventId)) {
      throw new TypeError("Invalid or duplicate eventId");
    }
    if (!Number.isSafeInteger(row.durationMs) ||
        row.durationMs < 0) {
      throw new TypeError("Invalid durationMs");
    }
    if (!Array.isArray(row.tags) ||
        !row.tags.every((tag) => typeof tag === "string")) {
      throw new TypeError("Invalid tags");
    }
    ids.add(row.eventId);

    // Copy and freeze every published nested level.
    return Object.freeze({
      eventId: row.eventId,
      durationMs: row.durationMs,
      tags: Object.freeze([...row.tags]),
    });
  });
  Object.freeze(ownedEvents);

  // Copy bytes; never place this reference in the returned object.
  const ownedBytes = Uint8Array.from(input.payload);
  const totalDurationMs = ownedEvents.reduce(
    (sum, row) => sum + BigInt(row.durationMs),
    0n
  );

  return Object.freeze({
    id: input.id,
    events: ownedEvents,
    totalDurationMs,
    payloadLength: ownedBytes.byteLength,
    copyPayload() {
      return ownedBytes.slice(); // Fresh copy, never leaks internal bytes.
    },
  });
}

function fixture() {
  return {
    id: "B-1",
    events: [
      { eventId: "EV-1", durationMs: 10, tags: ["watch"] },
      { eventId: "EV-2", durationMs: 20, tags: ["read"] },
    ],
    payload: Uint8Array.from([1, 2, 3]),
  };
}

test("copy-in: mutating input does not affect snapshot", () => {
  const input = fixture();
  const snapshot = createSnapshot(input);
  input.id = "B-CHANGED";
  input.events[0].durationMs = 999;
  input.events[0].tags.push("changed");
  input.events.push({
    eventId: "EV-3", durationMs: 77, tags: [],
  });
  input.payload[0] = 99;

  assert.equal(snapshot.id, "B-1");
  assert.equal(snapshot.events.length, 2);
  assert.equal(snapshot.events[0].durationMs, 10);
  assert.deepEqual(snapshot.events[0].tags, ["watch"]);
  assert.equal(snapshot.copyPayload()[0], 1);
  assert.equal(snapshot.totalDurationMs, 30n);
});

test("copy-out: cannot mutate data through public API", () => {
  const snapshot = createSnapshot(fixture());

  // ES modules run in strict mode: writing to frozen objects throws.
  assert.throws(() => {
    snapshot.events[0].durationMs = 50;
  }, TypeError);
  assert.throws(() => {
    snapshot.events[0].tags.push("injected");
  }, TypeError);
  assert.throws(() => {
    snapshot.events.push({ eventId: "EV-3" });
  }, TypeError);

  const returnedBytes = snapshot.copyPayload();
  returnedBytes[0] = 255;
  assert.equal(snapshot.copyPayload()[0], 1);
});

test("each snapshot is independent of subsequent changes", () => {
  const input = fixture();
  const oldSnapshot = createSnapshot(input);
  input.events[0].durationMs = 11;
  const newSnapshot = createSnapshot(input);

  assert.equal(oldSnapshot.totalDurationMs, 30n);
  assert.equal(newSnapshot.totalDurationMs, 31n);
  assert.equal(oldSnapshot.events[0].durationMs, 10);
  assert.equal(newSnapshot.events[0].durationMs, 11);
});

test("validation fails before publishing", () => {
  const input = fixture();
  input.events[1].eventId = "EV-1"; // Duplicate ID.
  assert.throws(() => createSnapshot(input), TypeError);

  const another = fixture();
  another.events[0].durationMs = -1;
  assert.throws(() => createSnapshot(another), TypeError);
});

test("empty cases and multiple sizes", () => {
  for (const n of [0, 1, 2, 7, 8, 9, 100]) {
    const input = {
      id: "B-TEST",
      events: Array.from({ length: n }, (_, i) => ({
        eventId: "EV-" + i,
        durationMs: i,
        tags: ["t" + i],
      })),
      payload: Uint8Array.from([n]),
    };
    const expected = BigInt(n) * BigInt(n - 1) / 2n;
    const snapshot = createSnapshot(input);
    assert.equal(snapshot.totalDurationMs, expected);
    assert.equal(snapshot.events.length, n);
    assert.equal(snapshot.copyPayload()[0], n);
  }
});
```

Note: the example assumes the input is **plain data created inside one isolate and not concurrently written by another worker during copying**. It does not defend against objects with malicious getters/proxies or a `SharedArrayBuffer` being mutated continuously; such sources need separate trust boundaries and snapshot protocols. `Object.freeze` is also not a general security sandbox against adversarial objects.

### Why Does This Example Protect Write Paths?

1. `ownedEvents` is a **new array**, its elements are **new objects**, and `tags` are **new arrays**.
2. The array, elements, and tags are all `Object.freeze`d after copying; no nested mutable object is **published** under this schema.
3. `ownedBytes` is created with `Uint8Array.from`, holding no view into the source buffer.
4. `ownedBytes` lives only in an **unexposed closure**. `copyPayload()` returns `ownedBytes.slice()`, a fresh byte copy.
5. `totalDurationMs` uses `bigint` to avoid safe-integer overflow when summing many `durationMs` values.
6. The tests actively mutate **input after `createSnapshot`**, attempt to mutate **output paths**, and create **a new snapshot** after changes to verify the old snapshot stays unchanged.

Trade-off to consider: keeping `ownedBytes` in a closure means **as long as the snapshot lives, the payload is retained**. Copying protects correctness yet does not automatically reduce retention; you need clear snapshot/cache lifecycles. Each `copyPayload()` call also allocates a new array, so measure cost if called frequently.

## 11. Detecting Aliasing with Active Mutation Tests

A good immutability test does not just compare `actual` against `expected` once. It **actively tries to trigger the bug**:

| Actor | Attempted Action | Expected Observation |
| --- | --- | --- |
| Caller | Mutate a field on input object after API call | Returned snapshot stays unchanged |
| Caller | `push`/`splice` input elements | Snapshot length and order stay unchanged |
| Caller | Mutate nested `tags[]` | Snapshot does not contain the new tag |
| Caller | Mutate bytes in `input.payload` | `snapshot.copyPayload()` still yields old bytes |
| Consumer | Mutate field on `snapshot.events[i]` | Rejected or does not affect internal data |
| Consumer | Mutate returned `events` or `tags` array | Does not alter snapshot |
| Consumer | Mutate typed array returned by accessor | Next read still yields old bytes |
| Second consumer | Read same snapshot after all mutation attempts | Observes exact values from publication time |
| Next batch | Create new snapshot from mutated source | Reflects new values without mutating prior snapshot |

**Never compare two variables pointing to the same object to prove non-mutation.** The following is a **false-safety** test:

```js
const input = { tags: ["ok"] };
const before = input; // Not an independent control snapshot!
input.tags.push("bad");
console.log(before.tags); // ["ok", "bad"], both changed together.
```

A proper control must be an **independent schema-level copy** or a stable value representation, compared before and after. `structuredClone` can help for plain data, but understand its limits with functions, prototypes, transfers, shared buffers, and special resources.

## 12. Deep Freeze Is Not a Solution for Every Object

Many libraries provide `deepFreeze`. For known **plain object trees**, recursive freezing can help. Yet if an object contains:

- Non-empty `Uint8Array`,
- `ArrayBuffer` or shared-buffer views,
- `Map`/`Set`,
- `Date`,
- Classes with private state,
- Getters/setters or `Proxy`,
- Native objects / I/O resources,

a naive recursive freeze can throw, fail to protect internal state, or invoke side-effecting getters.

```js
const map = new Map([["a", 1]]);
Object.freeze(map);
map.set("b", 2);          // Still mutates Map entries.

const date = new Date("2025-06-15T00:00:00.000Z");
Object.freeze(date);
date.setUTCFullYear(2030); // Still mutates Date time state.
```

`Map` and `Date` have **internal slots** updated via their methods; `Object.freeze` only locks ordinary object properties, not internal state.

### Alternatives for `Map` and `Date`

- If an API needs an immutable map, **copy entries** into a private structure and expose only **read operations**, or publish a snapshot as an array of immutable pairs with clear key rules.
- If an immutable timestamp is needed, store validated **epoch milliseconds** in a number/`bigint` or a canonical ISO string instead of returning a reference to a mutable `Date`.
- If forced to return a `Date` for legacy API integration, return `new Date(epochMs)` each time and never retain that reference as internal truth.
- If using persistent collections, check the library's contract and ensure no mutable/unsafe accessor leaks data.

The goal is **protecting the published logical value**, not trying to freeze every runtime object regardless of its nature.

## 13. Property Testing: Invariants Matter More Than a Few Fixtures

Unit tests on two events are a starting point; aliasing bugs often emerge on deep structures, boundary sizes, or when a fast-path branch returns an original reference to "optimize". We can turn the contract into **properties**:

### P1 — Input Unchanged

For every valid input `x`:

```text
stateAfter(createSnapshot(x), x) = stateBefore(x)
```

Snapshot creation must not mutate input, even when part of validation fails. Compare **values of meaningful fields**, not just references or `Object.is` on the root object.

### P2 — Independence from Source

```text
s = createSnapshot(x)
mutate(x)              // Valid mutation on the mutable source.
observe(s) = observe(s before mutate)
```

Specifically generate mutations for **nested arrays**, **typed arrays**, **child objects**, **length changes**, and **replacing entire elements**.

### P3 — Independence from Consumer

```text
s = createSnapshot(x)
y = s.copyPayload()
mutate(y)
observe(s) = observe(s before mutate)
```

If an API exposes a read-only view instead of copying, state the property according to that exact policy: callers are not allowed to write; test that the interface **exposes no write path**. Never call a raw mutable typed array read-only merely via comments.

### P4 — Functional Equivalence

For a pure transformation `f`:

```text
f(x) given the same logical value => same logical result.
x remains unchanged after f(x).
```

If `f` returns a new record yet reuses a mutable nested source array, the result may look right right after the call yet break after a future mutation; combining P2/P3 catches this.

### P5 — Failed Operation Must Not Publish Partial Output

If an invalid record appears at the last element, the API must not leak a half-built snapshot or mutate caller data before throwing. For an **in-place** loop granted write ownership, the contract may differ: it must specify rollback or permit partial updates. Tests must reflect the **real promise** of the API, not impose immutability on every mutable algorithm.

## 14. Generating Data and Mutations to Expand Coverage

A property-based testing strategy can build **controlled data trees** and apply diverse mutations:

```text
Event counts: 0, 1, 2, 7, 8, 9, 100, maximum boundary
Tag counts: 0, 1, many
Payload bytes: 0, 1, a slice at non-zero offset, up to limit
Durations: 0, large positive safe integers
Mutations:
  - modify fields of first/middle/last event
  - push/pop/splice events/tags arrays
  - overwrite bytes at start/end
  - create a subarray and write to overlapping region
  - replace entire events or payload references
```

For each input, the test:

1. Captures an **independent control copy** of valid values before the call.
2. Creates the snapshot, verifying exact values and unchanged source.
3. Applies one or more mutations to the source.
4. Verifies the old snapshot stayed unchanged.
5. Attempts mutations on outputs and buffers returned by the API; verifies no leaks.
6. On failure, records **seed and operation sequence** for exact reproduction.

**Never rely on uncontrolled randomness as the sole test.** Property-testing frameworks can generate and *shrink* counterexamples, yet fixed boundary tests remain essential—especially for aliasing—because bugs at `N = 0`, `N = 1`, or offset subarrays may occur rarely in random data.

### Mutation Testing the Test Suite Itself

We can intentionally plant small bugs in the code to check whether tests catch them:

- Remove `Uint8Array.from(input.payload)` and use `const ownedBytes = input.payload`.
- Remove `[...row.tags]` and use `row.tags` directly.
- Remove `Object.freeze(ownedEvents)`.
- Return `ownedBytes` directly in `copyPayload`.
- Reuse `input.events` as the output array.

If the test suite **stays green** after these edits, the tests do not cover key parts of the contract. In mutation testing, not every code edit is an observable bug; the goal is verifying targeted edits designed to violate **specific properties**, not measuring quality purely by a percentage of "mutants killed".

## 15. Java/JVM: `final`, Records, and Defensive Copies

In Java, `final` prevents reassigning a variable/field, yet does not make the referenced object immutable:

```java
final byte[] raw = {1, 2, 3};
raw[0] = 99; // Valid even though raw is final.
```

`record` gives concise data declarations with `final` component fields, yet **a record with an array component can still leak an alias** if not copied:

```java
record UnsafePacket(byte[] payload) {}

byte[] bytes = {1, 2, 3};
UnsafePacket p = new UnsafePacket(bytes);
bytes[0] = 99;
System.out.println(p.payload()[0]); // 99
```

A safer record must **copy-in and copy-out**.

### Standalone Java 17 Example

Save the full snippet to `DefensiveCopyDemo.java`:

```java
import java.util.Arrays;
import java.util.Objects;

public final class DefensiveCopyDemo {
    record Packet(byte[] payload) {
        Packet {
            Objects.requireNonNull(payload, "payload");
            payload = payload.clone(); // Incoming copy.
        }

        @Override
        public byte[] payload() {
            return payload.clone();    // Outgoing copy.
        }

        int size() {
            return payload.length;     // Do not clone just to measure length.
        }
    }

    public static void main(String[] args) {
        byte[] original = {1, 2, 3};
        Packet packet = new Packet(original);

        original[0] = 99;               // Mutate source.
        if (packet.payload()[0] != 1) {
            throw new AssertionError("Copy-in failed");
        }

        byte[] returned = packet.payload();
        returned[1] = 77;               // Mutate output.
        if (!Arrays.equals(packet.payload(), new byte[] {1, 2, 3})) {
            throw new AssertionError("Copy-out failed");
        }

        System.out.println(packet.size()); // 3
        System.out.println(Arrays.toString(packet.payload()));
        // [1, 2, 3]
    }
}
```

With JDK 17:

```text
javac DefensiveCopyDemo.java
java DefensiveCopyDemo
```

In the record, the `payload()` accessor is overridden to return **a copy**. Declaring `private final byte[]` in a standard class requires the same policy if callers can mutate buffers.

Two points to know:

- `List.copyOf(...)` and `Collections.unmodifiableList(...)` control **structural operations on the list**, yet do not automatically make mutable elements immutable. `List.copyOf` creates a contractually unmodifiable list; if elements are `byte[]`, those arrays can still be mutated via aliases.
- A record containing an array does not automatically get **element-content equality**: generated `equals` compares components by identity for arrays. If the problem needs content equality on `byte[]`, define `equals/hashCode` accordingly; do not rely on bare `record` assuming two byte-equal payloads are equal.

If data is very large, copying on every getter can be too expensive. In that case, consider **memory-ownership design or callback-based processing APIs** instead of returning mutable arrays; make the trade-off between performance and mutation protection explicit.

## 16. Structural Sharing: Not All Reference Sharing Is Wrong

In immutable/persistent data structures, two versions can **point to the same unchanged nodes**:

```text
Snapshot v1 ──> Root v1 ──> Node A (immutable)
                      └──> Node B (immutable)

Snapshot v2 ──> Root v2 ──> Node A (safely shared)
                      └──> Node B' (new node)
```

**Structural sharing** reduces copying when only a small part changes. The core requirement is that **shared nodes genuinely cannot be mutated through any alias** after publication. If an array inside `Node A` stays mutable and leaks out, both v1 and v2 can change simultaneously.

Copy-on-write array example:

```js
const before = Object.freeze([10, 20, 30]);
const after = Object.freeze([
  before[0], 99, before[2],
]);
console.log(before); // [10, 20, 30]
console.log(after);  // [10, 99, 30]
```

With primitive elements, this is simple. With nested object elements, copying the outer array **is not enough** if nested objects can be mutated. Know which nodes can be safely shared and which must be copied.

### Two Invariants to Verify

1. **Old-version stability:** after creating v2, all reads through v1 still yield the published v1 values.
2. **Changed-path isolation:** mutations used to build v2 never write directly into v1 nodes. If a mutable builder exists, it must grant exclusive write ownership and **never reuse published nodes mutably**.

Add tests spanning multiple consecutive versions and mutations at varying depths; bugs often occur when only one level is cloned and deeper references are reused.

## 17. Immutable Data and Concurrency

Two readers reading a genuinely immutable snapshot generally need no locks to protect the **published values**. Yet multiple **writing** workers require ownership, atomics, or proper synchronization.

| Scenario | Under Which Contract Is It Safe? | Risk |
| --- | --- | --- |
| Two workers read one immutable snapshot | No write path to published data | Safe parallel reads |
| One worker writes private buffer; many read old snapshot | Double buffering and post-sync publication | Readers see stable old data |
| Two workers write disjoint ranges of one typed array | Range ownership, phase boundaries, publication sync | False sharing/ordering can still matter |
| One worker mutates `ArrayBuffer` while another reads | Synchronization protocol defining consistent snapshot | Reader may see mixed old/new data |
| Multiple workers mutate one accumulator `Map` | Single owner or synchronized primitive required | Data race, lost updates |
| Reader reads multi-element array via `Atomics` | A full-batch snapshot protocol | Per-element atomics are **not** an atomic array snapshot |

**`SharedArrayBuffer`** lets typed-array views from multiple workers share the same bytes. Copying from shared memory while a writer is still writing can yield an **inconsistent** snapshot, even though the final copied buffer is independent. End write phases with barriers, ownership handoff, properly synchronized versioning, or platform-supported snapshot protocols.

Never rely on `Object.freeze` for **thread safety** of shared memory. Conversely, multiple workers reading a `SharedArrayBuffer` concurrently after writes have finished and been properly published can be beneficial by avoiding large copies.

## 18. ECS, SoA, and SIMD: Testing Multi-Column Ownership

In an **Entity Component System**, the Movement system may read `Velocity` and write `Position`. A columnar storage layout:

```text
entityId[] :   E1   E2   E3   E4 ...
posX[]     :  1.0  2.0  3.0  4.0 ...
velX[]     :  0.1  0.2  0.3  0.4 ...
                same index i
```

During a compute phase, write ownership of `posX` may belong **exclusively to the Movement system**. Once the phase ends, the renderer receives a **stable snapshot** or published versioned data. This combines **controlled internal mutability** with **immutability at phase boundaries**.

A classic aliasing bug:

```js
const xBefore = world.posX; // Only creates an alias, not a snapshot.
movementUpdate(world.posX, world.velX);
// xBefore also sees the new values.
```

To compare before/after, make a copy per contract:

```js
const xBefore = Float32Array.from(world.posX);
movementUpdate(world.posX, world.velX);
// xBefore stays unchanged when posX is updated.
```

Note `Float32Array` has `float32` precision; floating-point comparisons must account for rounding and FMA semantics when switching scalar/SIMD algorithms. Also, **copying beforehand** only solves aliasing; it does not prove Movement computes accurately.

### ECS Invariants to Test

- **Row alignment:** `posX[i]` and `velX[i]` must belong to the same entity, not merely come from equal-length arrays.
- **No stale indices:** if a sparse set or archetype chunk uses `swap-remove` or moves entities, dense positions can change.
- **Generational handles:** reusing an ID/index must never let an old handle point to a new entity.
- **Do not mutate snapshots being read:** the renderer never sees half old frame, half new frame if the contract requires consistent snapshots.
- **System/worker write ownership:** two systems never update the same component without defined ordering/synchronization.
- **Do not leak views to pooled buffers:** if a chunk is reused for another entity, old snapshots must not silently change contents.

In SIMD loops, uniform layouts and contiguous access aid vectorization, yet **SIMD does not fix aliasing bugs**. On the contrary, vector stores to an overlapping region can overwrite data a later iteration needs to read. Test loop-carried independence and input/output aliasing before optimizing.

## 19. Batch Processing, Buffer Pooling, and Snapshot Lifecycles

In **read → validate → transform → write** pipelines, a common way to reduce allocations is **reusing batch buffers**. This causes bugs if consumers still retain references:

```text
Producer: fills buffer A with batch 1
Consumer: keeps view of buffer A as "batch 1 snapshot"
Producer: clears/refills buffer A with batch 2
Consumer: reads batch 1 but receives bytes from batch 2  ← BUG
```

Possible contracts to choose from:

1. **Copy on publish:** producer creates an independent snapshot and is then free to reuse the original buffer.
2. **Ownership transfer:** producer hands the buffer to the consumer; only after consumer release/ACK can the buffer return to the pool.
3. **Reference counting/lease:** buffer is reused only after all consumers return their leases, with explicit synchronization.
4. **Double/triple buffering:** producer writes to a fresh region while readers read the old region; swap published pointers at a safe boundary.

Never treat a seemingly read-only **view** like `subarray` or `ByteBuffer.asReadOnlyBuffer()` as an immutable copy: the view may **prevent the consumer from writing through it**, yet the backing owner can still mutate the data. They guard one **write direction**, not automatically the **stability of read data**.

### Three Crucial Lifecycle Tests

- **Reuse test:** hold batch 1's snapshot, reuse the buffer for batch 2, verify snapshot 1 is unchanged.
- **Cancellation test:** cancel a consumer mid-way; the buffer must not return to the pool prematurely if another consumer still uses it.
- **Retention test:** after consumers finish, registries/queues must not retain thousands of old snapshots needlessly; cloning for immutability yet retaining forever still causes memory retention.

Immutability and memory management are not opposites, yet must be designed together: **excessive copying** raises GC/bandwidth costs, while **improper sharing** breaks correctness. Measurements matter only after all contracts are verified.

## 20. Measuring Performance Without Weakening Tests

Never optimize by removing copies or freezes just because a microbenchmark shows they take time. Separate the costs:

| Variant | Data Rule | What to Measure | Risk |
| --- | --- | --- | --- |
| Copy-in + copy-out | Protects snapshot from all public aliases | Byte copies, allocations, GC | High cost when payloads are huge and accessors called often |
| Copy-in + read via operation API | Private buffer, no raw view exposed | API overhead, cache locality | API must be expressive enough for workload |
| Ownership transfer | Zero copies after handoff | Latency, throughput, buffer hold time | Must enforce old owner never reuses buffer |
| Immutable/persistent structure | Shares unmodifiable nodes | Allocations along changed paths, retained snapshots | Holding old versions long increases memory |
| Buffer pooling | Reuses memory regions | Peak RSS/heap, GC, leased buffer count | Premature reuse causes aliasing/stale data |
| In-place single owner | One worker writes during phase | Hot-loop throughput, locality/SIMD | Needs snapshot/sync before readers access |

Useful metrics: `bytes copied/request`, `allocations/s`, GC pauses, peak heap/RSS, leased buffers, retained snapshots, throughput, p95 latency, and contract test failure rates.

**Measurement note:** `Object.freeze` does not create a copy; cloning increases cost with copied data size. If you benchmark a copying version against an alias-returning version without noting the contract difference, they are **not equivalent drop-in implementations**. Speed comparisons are meaningful only when both meet the same data-integrity guarantees, or when ownership terms were explicitly revised and published.

## 21. Test Matrix for an Immutable Data API

| Test Type | Input / Action | Invariant to Verify |
| --- | --- | --- |
| Empty input | 0 events, 0-byte payload | Valid snapshot and no aliasing |
| Nested objects | Multi-level nested metadata/tags | No path mutates published data |
| Mutate input fields | Mutate directly after snapshot creation | Snapshot keeps old values |
| Mutate input arrays | Push/splice/sort | Snapshot keeps old elements and order |
| Byte views | `subarray`, `Buffer.slice` | No reference leaked to protected backing |
| Returned result | Try mutating snapshot fields/arrays | Mutation rejected or has no internal effect |
| Byte-returning accessor | Mutate first copy, read a second time | Second read still yields original bytes |
| `Map`, `Date` | Call mutators after freezing outer shell | Know limitations and choose safe representations |
| Untrusted sources | Wrong types, out-of-range, getters/proxies | Accepted only within schema and trust boundary |
| Late validation failure | Invalid last element | Input stays unchanged; no partial snapshot exposed |
| Snapshot sequence | Create v1, v2, v3 | Old-version stability |
| Shared buffers | Writer mutates while reader snapshots | Proper snapshot/ownership protocol |
| ECS structural changes | Delete/move entities | Old dense index/handle does not read wrong entity |
| Batch pool reuse | Reuse old memory region | Published snapshot stays unchanged |
| Cancellation/retry | Job aborts mid-way then retries | Buffer not returned early; snapshots not retained forever |
| Layout/SIMD optimizations | AoS→SoA, scalar→vector | Equivalent results, input contract still honored |

**A good test must be able to fail on the targeted bug.** Do not only check `Object.isFrozen(snapshot)`: the outer object can be frozen while every nested buffer remains mutable. Test **observable behavior** after attempting to mutate data through all reachable reference paths.

## 22. Common Mistakes

1. **Equating `const` with immutable:** the binding cannot change, yet arrays/objects remain mutable.
2. **Trusting `Readonly<T>` for runtime protection:** TypeScript checks types only at compile time.
3. **Freezing only the outer object:** nested objects/arrays remain mutable via aliases.
4. **Copying with spread and calling it a deep copy:** nested references are still shared.
5. **Using `Array.slice()` to copy a list of objects and assuming elements are independent:** new array, same element objects.
6. **Assuming Node.js `Buffer.slice` makes a byte copy:** it creates a view sharing the backing buffer.
7. **Returning `Uint8Array.subarray` as a "snapshot":** callers can mutate it and owners can overwrite the backing buffer.
8. **Trying to `Object.freeze` a non-empty typed array to lock bytes:** typically throws `TypeError`; freezing a wrapper does not protect bytes either.
9. **Freezing `Map` or `Date` and assuming internal state is immutable:** mutator methods still work.
10. **Using `before = source` as a control:** both variables reference the same object; mutation alters both.
11. **Checking values only right after the function returns:** aliasing bugs often surface only after a later mutation.
12. **Testing only one direction:** test both mutating source after copy-in and mutating returned values via copy-out.
13. **Assuming Java records and `final` fields are deeply immutable:** array components remain mutable unless copied.
14. **Using `List.copyOf` and assuming elements are immutable:** it controls the list, not inner objects.
15. **Assuming `structuredClone` solves every object:** resources, transfers, types, and prototypes have limits.
16. **Sharing persistent structures while exposing mutable nodes:** one mutation can alter multiple versions.
17. **Reusing pooled buffers before consumers return ownership:** old data gets overwritten by the next batch.
18. **Reading `SharedArrayBuffer` while a writer writes and calling it a snapshot:** without synchronization boundaries, reads can be inconsistent.
19. **Testing only `Object.isFrozen` or `===`:** does not prove nested data and buffers remain stable.
20. **Assuming faster SIMD/loops compensate for aliasing bugs:** very fast computations can still return wrong results.
21. **Copying everything endlessly for immutability:** raises allocations, GC, bandwidth, and retention; design proper ownership instead.

## 23. Practice Exercises

A learning analytics system processes **5 million events/day**. Data arrives in batches, each containing `eventId`, `durationMs`, tags, a byte payload, and numeric columns for dashboards. Multiple workers compute in parallel while the dashboard needs a consistent snapshot. To reduce GC, the team wants to reuse `ArrayBuffer` instances from a pool after each batch completes.

1. Draw the reference graph for `request → events[] → event.tags[]` and `request → bytes → ArrayBuffer`. Highlight every alias that could mutate the snapshot.
2. Distinguish **const bindings**, `Readonly<T>`, `Object.freeze`, deep immutability, and exclusive ownership. Give one example where each measure alone is insufficient.
3. Write a version of `createSnapshot` that **fails** to protect nested `tags`, then write a test mutating the source after calling it. Next, fix it with intentional copy-in and freezing.
4. Use `Uint8Array.subarray` and `Buffer.slice` to reproduce a write through a view mutating the source buffer. Write a fix using independent byte copies.
5. Add `metadata: { source: string, flags: string[] }` to the schema. Update both **copy-in code** and **deep mutation tests** so no nested alias leaks.
6. Write four properties: input unchanged, independent from source, independent from consumer, and stable across versions. Describe how to generate boundary data and mutations.
7. Switch the API from copy-out to **ownership transfer**. Write the contract: when ownership transfers, what the old caller must stop doing, when consumers finish, and how pools reuse buffers.
8. For `Map` and `Date`, prove `Object.freeze` does not lock internal state. Design an API that returns only primitives/copies or a read facade.
9. Design Java 17 tests for `record Packet(byte[] payload)`: mutate the source array, mutate the accessor result, and verify the payload remains stable.
10. In ECS, if the renderer holds a view to old `posX[]` while Movement updates in place, propose **double buffering** or snapshot copying. Verify row alignment and handle generations after swap-remove.
11. A worker is cancelled while holding a lease on a buffer pool. Write release rules so the buffer is not returned prematurely; describe a test with two consumers.
12. Propose a benchmark comparing **copy**, **shared immutable**, and **ownership transfer** on the same workload. Measure bytes copied, heap/RSS, GC, p95 latency, throughput, and verify correctness before comparing speed.

**Self-check:** a strong immutability test suite must survive **caller mutating input**, **consumer mutating output**, **buffer reuse**, and **multiple coexisting versions**. If you only call `Object.freeze(snapshot)` and assert `Object.isFrozen(snapshot)`, the test tells you nothing about nested arrays, `Map`, `Date`, or byte views underneath.

**Takeaway:** Immutability is **a contract over observable values and write-ownership lifecycles**, not a keyword. Draw the aliasing graph, copy or transfer ownership at the right boundary, never expose uncontrolled mutable buffers, and test by **actively mutating data through every reachable reference**. In batching, ECS, SoA, and SIMD, buffers may be mutable inside compute phases, yet published snapshots must remain contractually stable. Only optimize performance after those invariants are verified.
