# Equating Data-Oriented Programming with Removing All Objects and Data Types

In the **Common Pitfalls** chapter of the **DATA_ORIENTED_PROGRAMMING** module, a very common misconception is: *"Once you do data-oriented programming, you must drop every object, class, interface, type, and enum and replace everything with numeric arrays or raw structures."* From this mindset, a development team might turn a readable domain model into `number[]` without field names, replace a `Money` type with an integer carrying no unit, or strip out all validation hoping the program will run faster.

The result usually goes against the goal: **data becomes harder to understand, bugs become harder to detect, state ownership becomes ambiguous, and performance is not guaranteed to improve**. A more useful approach is to ask: *what contract does the data represent, which transformations are actually needed, which fields do consumers access, and which structure fits each boundary?*

**Data-Oriented Programming (DOP)** focuses on treating clearly structured data and processing operations as first-class design concerns; many DOP approaches favor explicit transformations, limiting hidden state, and making contracts observable. **Data-Oriented Design (DOD)** typically focuses on data layout and actual hardware access patterns—locality, cache, batching, SoA, ECS, SIMD—when performance is needed. The two overlap, but they are **not identical**, and neither establishes a blanket rule "banning all objects and data types."

**Learning objectives:** distinguish *object, class, instance, value, type, schema, memory layout*; understand the benefits of explicit types and runtime validation; recognize the harm of anonymous arrays or `any` data; design pure processing functions with typed DTOs; choose AoS/SoA/ECS by access pattern rather than dogma; build testable conversion boundaries; and analyze TypeScript/Java examples alongside practical exercises.

## 1. The Core Confusion: "Data-Oriented" Does Not Mean "No Objects Allowed"

The following statements are **not equivalent**:

| Statement | Assessment | Reason |
|---|---|---|
| "Treat data as an explicit contract" | Fits DOP | Fields, types, relationships, and invariants are known |
| "Separate processing from data storage when helpful" | Fits DOP | Easy to test and reuse transformations |
| "Optimize layout for hot access patterns" | Fits DOD | Avoids reading unused fields, improves locality when measured |
| "Do not use any JavaScript objects" | **Wrong as a general rule** | Plain objects/records are still a valid way to hold data |
| "Ban TypeScript types / Java records / enums" | **Wrong** | Types make value domains and constraints clearer |
| "Converting all data into `number[]` will be faster" | **Unproven** | Semantic bugs, conversion overhead, and cache effects can make it worse |
| "Every class is bad OOP design" | **Wrong** | Classes can cleanly manage resources, invariants, or adapters |
| "Skip runtime validation because types already exist" | **Wrong** | JSON/DB data is not type-checked at runtime merely by declarations |

**The right criterion is not the number of objects**, but *how explicit the contract is, correctness, how well the structure fits the operations, and measured cost*.

Within a single system, using objects to describe orders on an API, `Map` for fast lookup, `Float64Array` for processing millions of values, and a class to hold a database connection is **completely consistent** with data-oriented thinking.

## 2. Four Concepts Often Lumped Together as "Object" Must Be Separated

The word "object" has multiple meanings depending on language and context:

1. **Named-field value:** `{ id: "A", amount: 100 }` in JavaScript/TypeScript; `record` in Java. It can serve purely as data.
2. **Class instance:** may carry state, methods, identity, access control, and invariants. Some classes are useful; others overly couple data to behavior.
3. **Heap-managed object:** a runtime/memory concept. Dropping the `class` syntax does not eliminate all heap allocations.
4. **Object-oriented design:** how responsibilities are split, encapsulation, inheritance, message dispatch, etc. You cannot infer architecture solely from the presence of the `object` or `new` keyword.

Example:

```ts
type Position = Readonly<{ x: number; y: number }>;

const position: Position = { x: 12, y: 34 };

function translate(
  p: Position,
  dx: number,
  dy: number
): Position {
  return { x: p.x + dx, y: p.y + dy };
}
```

This is **programming with explicit data inputs and outputs**, even though the data is represented as an object. It does not mean every object must hold complex behavior or be mutated in place in memory.

**Conversely**, replacing `Position` with the array `[12,34]` does not automatically make the code "more data-oriented":

```ts
const positionWithoutContract = [12, 34];

// Is 12 x or y? Is it meters, pixels, or longitude?
// Processing functions must rely on invisible positional conventions.
```

## 3. "Data Type" Also Has Different Layers

| Concept | Role | Example |
|---|---|---|
| **Static type** | Compile-time tool supporting constraints and IDEs | TypeScript `type Order`, Java `record Order` |
| **Runtime type** | The form data takes at runtime | `typeof x`, Java runtime class |
| **Schema / wire contract** | Specifies which values JSON/Protobuf/DB accept | `schemaVersion`, required fields, enum |
| **Domain value type** | Business-meaningful name and invariants | `Money`, `OrderId`, `Quantity` |
| **Representation type** | Structure used in hot loops / storage | `Float64Array`, `Int32Array`, SoA, chunk |
| **Type tag / discriminant** | Distinguishes valid data variants | `kind: "created" | "cancelled"` |

A system can **simultaneously** use all of these layers, each at an appropriate boundary. You should not push a raw binary `Float32Array` directly into every business API just because it is the representation used by a performance kernel.

### Specifically in TypeScript

`type` and `interface` declarations serve **pre-runtime** type checking; they do not automatically generate runtime validators. Writing `const order = JSON.parse(text) as Order` **does not verify** that the JSON matches the schema. The claim "DOP drops all types to run fast" is also unfounded: many TypeScript types are erased at compile time and **do not themselves incur runtime checking overhead**.

### Specifically in Java

`record`, `enum`, `sealed interface`, and `class` are still constructs with runtime semantics and allocation depending on context; their costs should not be equated blindly. In hot code, the JVM may inline, scalar-replace, or escape-analyze under specific conditions, but **you must not assume every object has its allocation eliminated**. Measure with JMH/JFR when it is actually a bottleneck.

## 4. Distinguishing DOP, DOD, and OOP Without Creating a False Dichotomy

These three perspectives answer different questions:

| Perspective | Primary Question | Example Choices |
|---|---|---|
| **DOP** | What does the data represent? What do functions take and return? | Schema-backed DTOs, pure functions, explicit results |
| **DOD** | Which data is read together, and at what frequency? | SoA for scan loops, batching, ECS chunks |
| **OOP** | Which component owns which responsibilities and invariants? | Resource-owning classes, service boundaries, strategies |

These are not three mutually exclusive labels. For example, a payment system might:

- Use immutable record forms of `Money`/`Order` to represent contracts.
- Use pure functions to compute totals and validate transformations.
- Use an `OrderRepository` class to manage DB connections, transactions, and infrastructure errors.
- Use columnar tables to aggregate millions of rows in an analytics job.
- Use object projections for JSON responses.

**What should be avoided** is coupling every algorithm to a hard-to-observe mutable object tree *when* it hinders testing or optimization—**not removing object syntax from the entire application**.

## 5. Symptoms of Mechanically Eliminating Objects and Types

A design going off track often shows these signs:

- Every function takes `number[][]` alongside comments like "column 7 is status."
- The system passes `Record<string, any>` through dozens of layers before a typo is caught.
- Monetary values, durations, entity IDs, and array indices are all typed as `number` with no domain names.
- Every state is encoded as `0/1/2/3` without an enum/tag or mapping table.
- The schema exists only in one person's memory, with no validation or versioning.
- Just to be "non-OOP," code is turned into a module full of mutable global variables.
- A hot processing loop uses an optimized data layout, and external APIs are also forced to use raw offsets/buffers.
- When a bug occurs, nobody knows whether `rows[i][3]` is an amount, currency, or timestamp.

### Anti-pattern Example

```ts
// [orderId, currencyCode, priceMinor, qty, deleted]
type RawRow = (number | string)[];

function totalBad(rows: RawRow[]): number {
  let total = 0;
  for (const row of rows) {
    if (row[4]) continue;
    total += Number(row[2]) * Number(row[3]);
  }
  return total;
}
```

Problems:

1. `row[4]` relies on truthiness: `"false"` is also truthy.
2. `row[2]` could be a malformed string producing `NaN`; `Number()` performs no domain validation.
3. Nothing checks currency, so USD and VND can be added together.
4. There is no indication whether amounts are in minor units or major units.
5. A new schema inserting a column shifts the meaning of every offset.
6. There is no length check or record state validation.

**Switching from objects to raw tuples proves no performance improvement whatsoever**, while semantic risk increases immediately even in a tiny example.

## 6. The Alternative: Well-Shaped Data and Explicit Processing

Build a contract for an order without forcing the data to own methods:

```ts
type Currency = "VND" | "USD";

type OrderLine = Readonly<{
  sku: string;
  unitPriceMinor: number; // Integer in minor units.
  quantity: number;       // Positive integer.
}>;

type OrderData = Readonly<{
  orderId: string;
  currency: Currency;
  lines: ReadonlyArray<OrderLine>;
}>;

type Money = Readonly<{
  currency: Currency;
  amountMinor: number;
}>;

function calculateOrderTotal(order: OrderData): Money {
  let total = 0;
  for (const line of order.lines) {
    const sub = line.unitPriceMinor * line.quantity;
    if (!Number.isSafeInteger(sub) || sub < 0) {
      throw new Error("Line subtotal out of safe range");
    }
    if (!Number.isSafeInteger(total + sub)) {
      throw new Error("Order total out of safe range");
    }
    total += sub;
  }
  return { currency: order.currency, amountMinor: total };
}
```

The function takes a value and returns a new value:

```ts
const order: OrderData = {
  orderId: "order-17",
  currency: "VND",
  lines: [
    { sku: "book-1", unitPriceMinor: 200_000, quantity: 2 },
    { sku: "ship", unitPriceMinor: 0, quantity: 1 }
  ]
};

const result = calculateOrderTotal(order);
console.log(result);
// { currency: "VND", amountMinor: 400000 }
```

The strength here does not come from whether `OrderData` is an object or a class. Its strengths are:

- Fields have **names and units**.
- `Currency` restricts declared codes at the type level.
- The calculation function does not read a global `currentCurrency` or implicitly mutate the order.
- Monetary amounts are stored as **integer minor units**, avoiding arbitrary decimal floats for money.
- Arithmetic checks for safe integers before publishing the result.
- Orders in different currencies are never summed into an anonymous number.

**Prerequisite:** data arriving from JSON/APIs must be **validated** before calling the calculation function. The `OrderData` type only expresses the contract for type-checked code; it does not turn untrusted values into valid ones.

## 7. Runtime Validation Creates the Trust Boundary

In TypeScript, `JSON.parse` typically returns data typed as `any` in many APIs; casting immediately can bypass the entire runtime contract. Treat input as `unknown` and convert it into a validated DTO.

```ts
const MAX_LINES = 10_000;
const MAX_QTY = 100_000;

function isPlainRecord(x: unknown): x is Record<string, unknown> {
  if (x === null || typeof x !== "object" ||
      Array.isArray(x)) return false;
  const proto = Object.getPrototypeOf(x);
  return proto === Object.prototype || proto === null;
}

function hasOnlyKeys(
  x: Record<string, unknown>,
  allowed: ReadonlyArray<string>
): boolean {
  return Object.keys(x).every((key) => allowed.includes(key));
}

function token(value: unknown, name: string): string {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(value)) {
    throw new Error(name + ": invalid identifier");
  }
  return value;
}

function parseOrder(value: unknown): OrderData {
  if (!isPlainRecord(value) ||
      !hasOnlyKeys(value, ["orderId", "currency", "lines"])) {
    throw new Error("Invalid order object");
  }
  const orderId = token(value.orderId, "orderId");
  if (value.currency !== "VND" && value.currency !== "USD") {
    throw new Error("Unsupported currency");
  }
  if (!Array.isArray(value.lines) ||
      value.lines.length > MAX_LINES) {
    throw new Error("Invalid lines length");
  }

  const lines: OrderLine[] = [];
  for (let i = 0; i < value.lines.length; i++) {
    // A sparse JS array has holes unlike a valid element.
    if (!Object.prototype.hasOwnProperty.call(value.lines, i)) {
      throw new Error("Sparse lines array not allowed");
    }
    const row: unknown = value.lines[i];
    if (!isPlainRecord(row) ||
        !hasOnlyKeys(row, ["sku", "unitPriceMinor", "quantity"])) {
      throw new Error("Invalid order line");
    }
    const sku = token(row.sku, "sku");
    if (typeof row.unitPriceMinor !== "number" ||
        !Number.isSafeInteger(row.unitPriceMinor) ||
        row.unitPriceMinor < 0 ||
        Object.is(row.unitPriceMinor, -0)) {
      throw new Error("Invalid unit price");
    }
    if (typeof row.quantity !== "number" ||
        !Number.isSafeInteger(row.quantity) ||
        row.quantity <= 0 || row.quantity > MAX_QTY) {
      throw new Error("Invalid quantity");
    }
    lines.push({
      sku,
      unitPriceMinor: row.unitPriceMinor,
      quantity: row.quantity
    });
  }
  return { orderId, currency: value.currency, lines };
}
```

**Example contract:** allows empty orders (total equals 0) as long as ID/currency are valid; disallows lines with `quantity=0` or negative `unitPriceMinor`; rejects unexpected keys to catch schema drift early. If the domain requires at least one line, add `lines.length > 0` and corresponding tests. Never silently alter policy just to avoid an edge case.

Note that this parser is a **simple example**: with `JSON.parse` sources, objects contain plain data, whereas arbitrary objects from a malicious Proxy/getter can trigger side effects when fields are read. Production systems can use proven schema libraries, bound payload sizes **before parsing**, classify errors, and enforce CPU/memory limits. Using objects **does not hinder** designing safe boundaries.

## 8. Testing Data Type Contracts and Processing

The TypeScript examples can live in the same module and use `node:assert/strict`:

```ts
import assert from "node:assert/strict";

const valid = parseOrder({
  orderId: "order-17",
  currency: "VND",
  lines: [
    { sku: "book-1", unitPriceMinor: 200_000, quantity: 2 },
    { sku: "ship", unitPriceMinor: 0, quantity: 1 }
  ]
});

assert.deepStrictEqual(calculateOrderTotal(valid), {
  currency: "VND",
  amountMinor: 400_000
});
assert.deepStrictEqual(calculateOrderTotal(
  parseOrder({ orderId: "empty-1", currency: "USD", lines: [] })
), { currency: "USD", amountMinor: 0 });

assert.throws(() => parseOrder({
  orderId: "bad-1", currency: "VND",
  lines: [{ sku: "x", unitPriceMinor: -1, quantity: 1 }]
}));
assert.throws(() => parseOrder({
  orderId: "bad-2", currency: "VND",
  lines: [{ sku: "x", unitPriceMinor: 10, quantity: 0 }]
}));
assert.throws(() => parseOrder({
  orderId: "bad-3", currency: "EUR", lines: []
}));
assert.throws(() => parseOrder({
  orderId: "bad-4", currency: "VND", lines: [], unexpected: true
}));
assert.throws(() => calculateOrderTotal({
  orderId: "overflow",
  currency: "VND",
  lines: [{
    sku: "x",
    unitPriceMinor: Number.MAX_SAFE_INTEGER,
    quantity: 2
  }]
}));
```

**Two distinct levels of checking:** the parser ensures inputs match the schema/domain; the business function ensures arithmetic does not overflow the safe range. Testing both lets you change storage/layout without breaking semantics. If partners send values larger than safe `number` limits, you need a different representation (such as decimal strings + `bigint`, with clear serialization rules)—not simply dropping types and hoping addition works.

## 9. Discriminated Unions Beat "Arrays of Status Codes"

When data has multiple variants, a straightforward approach is attaching a **discriminant** rather than letting array positions carry meaning according to a hidden "mode":

```ts
type OrderEvent =
  | Readonly<{
      kind: "created";
      orderId: string;
      total: Money;
    }>
  | Readonly<{
      kind: "cancelled";
      orderId: string;
      reason: string;
    }>
  | Readonly<{
      kind: "shipped";
      orderId: string;
      trackingCode: string;
    }>;

function assertNever(value: never): never {
  throw new Error("Unhandled event: " + JSON.stringify(value));
}

function formatEvent(event: OrderEvent): string {
  switch (event.kind) {
    case "created":
      return event.orderId + ": " +
        event.total.amountMinor + " " + event.total.currency;
    case "cancelled":
      return event.orderId + " cancelled: " + event.reason;
    case "shipped":
      return event.orderId + " shipped " + event.trackingCode;
    default:
      return assertNever(event);
  }
}
```

When adding `kind: "returned"` to the union without handling it yet, TypeScript can flag an error at `assertNever` in fully type-checked code paths. **This is a benefit of data types, not an obstacle to DOP.**

At network/file boundaries, runtime validation is still required to reject unknown `kind` values, missing fields, or mismatched field types. A discriminated union does not replace a parser; it makes **already-validated processing** safer and easier to maintain.

## 10. Value and Identity Are Not the Same

A plain object can be used as a **value**: you care about its contents. A business entity also has **identity**: two records with identical contents are not necessarily the same order or entity.

```ts
const a = { x: 1, y: 2 };
const b = { x: 1, y: 2 };

console.log(a === b); // false: different JS references.
console.log(a.x === b.x && a.y === b.y); // true: same value.
```

In ECS, a **slot index** is also not a long-lived entity identifier. During compaction or swap-remove, an entity can change offsets; an ID or handle with a generation preserves identification logic. In persistence or serialization across worlds, a separate **persistent ID** may be needed rather than storing raw runtime slot/generation values.

**Pure functions** can transform values without needing identity; an **entity store** can manage IDs, versions, and update permissions. You cannot replace both with a bare `number` and call it a safe simplification.

## 11. Java Records: Using Objects While Keeping Contracts Explicit

Java 17 has `record`, which helps represent small data types with named fields. The self-contained example below can be saved as `OrderExample.java`. It shows there is **no inherent conflict** between using classes/records and designing processing functions separate from data.

```java
import java.util.List;
import java.util.Objects;

public final class OrderExample {
    enum Currency { VND, USD }

    record Line(String sku, long unitMinor, int quantity) {
        Line {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku");
            }
            if (unitMinor < 0 || quantity <= 0) {
                throw new IllegalArgumentException("price/qty");
            }
        }
    }

    record Order(
        String id,
        Currency currency,
        List<Line> lines
    ) {
        Order {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("orderId");
            }
            Objects.requireNonNull(currency, "currency");
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
        }
    }

    record Money(Currency currency, long minorUnits) {}

    static Money total(Order order) {
        long sum = 0;
        for (Line line : order.lines()) {
            long sub = Math.multiplyExact(
                line.unitMinor(), line.quantity()
            );
            sum = Math.addExact(sum, sub);
        }
        return new Money(order.currency(), sum);
    }

    public static void main(String[] args) {
        Order order = new Order(
            "order-17",
            Currency.VND,
            List.of(
                new Line("book-1", 200_000L, 2),
                new Line("ship", 0L, 1)
            )
        );
        System.out.println(total(order));
        // Money[currency=VND, minorUnits=400000]
    }
}
```

Key takeaways:

- `Order` and `Line` are **objects**, yet they represent data with clear contracts, holding no DB or network connections.
- `List.copyOf` creates a snapshot of the **list structure** and rejects null elements; `Line` is a record holding only primitives/strings, so the example has no mutable inner fields needing deep copying.
- `Math.multiplyExact/addExact` protect against `long` overflow; if the business needs a range larger than 64-bit, choose another type.
- `total` is an explicit processing function that does not need to mutate the records.
- Java objects have runtime costs depending on the workload. This example illustrates **clarity and correctness**; it does not claim to be faster or slower than SoA.

**Do not equate `record` with "deeply immutable" in general.** A record keeps its fields `final`, but a record containing a `byte[]`, a `List` of mutable objects, or a mutable `Map` can still expose internal mutation. Defensive copying or ownership rules are still needed per contract.

## 12. Classes Are Useful at Resource and Infrastructure Boundaries

Not every component should be forced into a "pure function." Database connections, transactions, clocks, file handles, or queues have **lifecycles** and side effects that must be managed. A small class can do this cleanly:

```ts
interface OrderStore {
  find(orderId: string): Promise<OrderData | null>;
  save(order: OrderData): Promise<void>;
}

class OrderService {
  constructor(private readonly store: OrderStore) {}

  async totalById(orderId: string): Promise<Money | null> {
    const order = await this.store.find(orderId);
    if (order === null) return null;
    return calculateOrderTotal(order);
  }
}
```

`OrderService` declares its dependency explicitly via its constructor; the calculation lives in `calculateOrderTotal` and can be tested without a database. If `OrderStore` is an adapter reading SQL/HTTP, it handles transactions, decoding, and validation along the system's data path.

**The right choice is not "class vs. no class."** It is **separating side-effectful boundaries from pure transformations**, reducing hidden state, clarifying ownership, and giving data explicit schemas.

## 13. Do Not Confuse "Typed Data" with "Bloated Object Models"

An OOP system might have an `Order` object taking on every responsibility:

```text
Order
 ├── state and mutable collections
 ├── database / network connections
 ├── authorization checks
 ├── pricing and tax calculation
 ├── cached precomputed values
 ├── JSON / UI formatting
 └── sending emails / auditing
```

The problem here is not **having an `Order` type**; the problem is **one object mixing data, processing, and side effects**, making results hard to reproduce, prone to implicit mutation, and difficult to reuse.

A design that separates layers of responsibility:

```mermaid
flowchart LR
    I["Input JSON / database"] --> V["Parse + validate"]
    V --> D["Schema-explicit OrderData"]
    D --> P["Pure pricing function"]
    P --> R["Money / PricingResult"]
    R --> A["Adapters: DB, HTTP, UI, audit"]
    D --> X["Batch layout adapter if needed"]
    X --> K["SoA kernel / query / aggregation"]
    K --> R
```

Adapters can be classes, functions, or modules depending on the tech stack. **Do not convert the entire architecture into another complex class hierarchy just to avoid the old one.** Weigh the cost of change and the testability of each step.

## 14. Data Types Also Express Business Invariants

A plain `number` value does not tell you:

- Is it money, distance, epoch milliseconds, an index, or an entity ID?
- Can it be negative?
- Must it be a safe integer or can it be a floating-point number?
- Do two values share the same unit?
- Does the value belong to a specific currency or schema version?

If every layer passes raw numbers around, these questions turn into *unwritten conventions*. DOP should make important constraints **visible in the model and boundaries**.

### Type Branding Catches Domain Mix-ups at Compile Time

```ts
declare const orderIdBrand: unique symbol;
declare const entityIdBrand: unique symbol;

type OrderId = string & { readonly [orderIdBrand]: true };
type EntityId = string & { readonly [entityIdBrand]: true };

function parseOrderId(input: unknown): OrderId {
  if (typeof input !== "string" ||
      !/^order-[A-Za-z0-9_-]+$/.test(input)) {
    throw new Error("Invalid OrderId");
  }
  return input as OrderId;
}

function findOrder(id: OrderId): string {
  return id;
}

const orderKey = parseOrderId("order-123");
findOrder(orderKey); // Valid.

// findOrder("order-123"); // TypeScript can flag an error at compile time.
// findOrder(entityKey);   // EntityId is not OrderId.
```

**Limitation:** the brand in this example is a **static type** property, not a tag present on the runtime string. Someone can still bypass checks with `as OrderId`; network data must always pass through a parser/trusted constructor. Brands help prevent mixing IDs in **type-checked code**; they do not replace authorization or runtime schemas.

### Use Wrapper Objects When They Clarify Invariants

Not every type has to be just an alias. A domain may need `DurationMs`, `Latitude`, or `Money` created via smart constructors/validators; an object or record is a reasonable choice if it prevents invalid values from being used. Type decisions should be based on **which bugs you need to prevent**, not on a rule saying "fewer objects is better."

## 15. DOD Chooses Layout Based on Access Patterns, Not Slogans

In DOD, how data is laid out depends on the operations that actually run frequently:

| Access Pattern | Suitable Structure Candidate | Why |
|---|---|---|
| Displaying a full order | AoS-style object/record | Fields are used together |
| Reading a single order by ID | Map/index/DB query | Keyed lookup instead of full scan |
| Scanning positions of 1 million entities | SoA / chunks of hot columns | Avoids pulling cold fields into cache |
| Sequential log processing | Batch / columnar projection | Saves dispatch overhead and enables selective field reads |
| Updating many fields of one entity | AoS / archetype chunk can fit | Fields are accessed together |
| Very sparse density, wide ID range | Sparse set / hash map / index list | Avoids arrays sized by max ID |
| Historical data aggregations | SQL / columnar storage / index | Offloads computation to the right engine |

**No single representation is optimal for every operation.** One piece of data often has multiple *views*: DTOs for APIs, indexes for lookup, tables/columns for analytics, archetype chunks for simulation.

For instance, a set of orders processed one by one by ID does not necessarily belong in SoA. Creating 10 columns just to fetch one order adds overhead with no payoff; conversely, scanning millions of `value` entries can improve if you avoid reading and touching unneeded objects and fields.

## 16. AoS and SoA: Transforming Representation Without Erasing Data Concepts

Consider 2D moving entities. An AoS representation with an explicit schema:

```ts
type Particle = Readonly<{
  entityId: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
}>;

function moveAoS(
  particles: ReadonlyArray<Particle>,
  deltaSeconds: number
): Particle[] {
  if (!Number.isFinite(deltaSeconds) || deltaSeconds < 0) {
    throw new Error("Invalid deltaSeconds");
  }
  return particles.map((p) =>
    p.active ? {
      ...p,
      x: p.x + p.vx * deltaSeconds,
      y: p.y + p.vy * deltaSeconds
    } : p
  );
}
```

This is an explicit processing function in the DOP style. For a simulation with millions of entities, you can prepare an SoA representation:

```text
AoS (each record holds its fields):
  [id,x,y,vx,vy,active], [id,x,y,vx,vy,active], ...

SoA (fields sit in contiguous columns):
  ids    = [ id0, id1, id2, ... ]
  x      = [  x0,  x1,  x2, ... ]
  y      = [  y0,  y1,  y2, ... ]
  vx     = [ vx0, vx1, vx2, ... ]
  vy     = [ vy0, vy1, vy2, ... ]
  active = [   1,   0,   1, ... ]
```

SoA still has **a clear schema**, just arranged differently:

```ts
type ParticleColumns = Readonly<{
  entityIds: Int32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  active: Uint8Array;
}>;

function particlesToColumns(
  particles: ReadonlyArray<Particle>
): ParticleColumns {
  const n = particles.length;
  const data: ParticleColumns = {
    entityIds: new Int32Array(n),
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
    active: new Uint8Array(n)
  };
  for (let i = 0; i < n; i++) {
    const p = particles[i];
    if (!Number.isSafeInteger(p.entityId) ||
        p.entityId < 0 || p.entityId > 2_147_483_647 ||
        typeof p.active !== "boolean" ||
        ![p.x, p.y, p.vx, p.vy].every(Number.isFinite)) {
      throw new Error("Invalid particle");
    }
    data.entityIds[i] = p.entityId;
    data.x[i] = p.x;
    data.y[i] = p.y;
    data.vx[i] = p.vx;
    data.vy[i] = p.vy;
    data.active[i] = p.active ? 1 : 0;
  }
  return data;
}
```

This snippet deliberately uses `Float64Array` to preserve precision matching TypeScript `number` in the sample calculation. If using `Float32Array`, you must **redefine the error tolerance contract**, rather than claiming exact binary64 round-trips.

### Columnar Kernel

```ts
function moveColumns(
  input: ParticleColumns,
  deltaSeconds: number
): ParticleColumns {
  if (!Number.isFinite(deltaSeconds) || deltaSeconds < 0) {
    throw new Error("Invalid deltaSeconds");
  }
  const n = input.x.length;
  if ([input.entityIds, input.y, input.vx, input.vy, input.active]
       .some((col) => col.length !== n)) {
    throw new Error("Column lengths differ");
  }

  const nextX = input.x.slice();
  const nextY = input.y.slice();
  for (let i = 0; i < n; i++) {
    if (input.active[i] !== 1) {
      if (input.active[i] !== 0) {
        throw new Error("Invalid active mask");
      }
      continue;
    }
    nextX[i] = input.x[i] + input.vx[i] * deltaSeconds;
    nextY[i] = input.y[i] + input.vy[i] * deltaSeconds;
  }
  return { ...input, x: nextX, y: nextY };
}

function columnsToParticles(data: ParticleColumns): Particle[] {
  const n = data.x.length;
  if ([data.entityIds, data.y, data.vx, data.vy, data.active]
        .some((col) => col.length !== n)) {
    throw new Error("Column lengths differ");
  }
  const out: Particle[] = [];
  for (let i = 0; i < n; i++) {
    if (data.active[i] !== 0 && data.active[i] !== 1) {
      throw new Error("Invalid active mask");
    }
    out.push({
      entityId: data.entityIds[i],
      x: data.x[i], y: data.y[i],
      vx: data.vx[i], vy: data.vy[i],
      active: data.active[i] === 1
    });
  }
  return out;
}
```

**Important distinction:** `moveColumns` allocates **two new position buffers** and reuses the columns treated as immutable under the input contract. It fits a value-oriented example, but incurs **copy cost**. An optimized production kernel might update owned buffers in-place or double-buffer with barriers; ownership and concurrency rules must be explicit rather than silently changing semantics.

### Equivalence Tests

```ts
const demoParticles: Particle[] = [
  { entityId: 7, x: 1, y: 2, vx: 4, vy: 6, active: true },
  { entityId: 42, x: 3, y: 5, vx: 9, vy: 9, active: false },
  { entityId: 99, x: -2, y: 8, vx: -1, vy: 2, active: true }
];

const movedObject = moveAoS(demoParticles, 0.5);
const movedColumns = columnsToParticles(
  moveColumns(particlesToColumns(demoParticles), 0.5)
);
assert.deepStrictEqual(movedColumns, movedObject);
assert.deepStrictEqual(demoParticles[1], {
  entityId: 42, x: 3, y: 5, vx: 9, vy: 9, active: false
});

assert.deepStrictEqual(
  columnsToParticles(moveColumns(particlesToColumns([]), 0.5)),
  []
);
```

**Do not use `sum(x)` as the sole comparison.** Two entities could swap positions and yield the same sum of `x`. Tests should compare by **ID, full field set, and ordering when ordering is part of the contract**.

## 17. Typed Arrays Are Data Types, Not "Dropping Types"

Structures like `Float64Array`, `Int32Array`, and `Uint8Array` inherently carry **representation constraints**:

- `Int32Array` stores 32-bit signed integers; it **does not** preserve all JavaScript safe integers.
- `Float32Array` rounds from binary64 to binary32.
- `Uint8Array` has a per-element range of 0–255, suited for certain masks/buffers.
- `BigInt64Array` stores 64-bit signed integers, requiring `bigint` logic and dedicated JSON rules.
- `DataView` expresses byte offsets, endianness, and concrete binary numeric types.

They lay data out close to the hardware, **but do not express domain semantics** such as "currency unit," "entity ID," "temperature in Celsius," or "UTC timestamp." Therefore, there should be **two layers**:

```text
Domain schema / contract
  Particle, Money, OrderId, UTC timestamp
            |
            | validate + map
            v
Storage / kernel schema
  Float64Array, Uint8Array, chunk offsets
            |
            | process
            v
Domain result / projection
```

A `Float64Array` does not hold field names or units inside its raw bytes. **Names and invariants can be preserved via type wrappers, module APIs, schema metadata, and tests**, instead of forcing every caller to guess indices.

### Counterexample: ID Truncated When Stuffed into Int32Array

```ts
const largeId = 2 ** 32 + 1;
const ids = Int32Array.of(largeId);
console.log(ids[0]); // 1, NO LONGER 4294967297.
```

If system entity IDs exceed the 32-bit signed range, using `Int32Array` without mapping **loses identity**. You can use an ID lookup/mapping to dense indices, `BigInt64Array` with explicit bounds, or string keys at another layer. "Dropping all types" does not magically make raw storage bytes safe.

## 18. DOP Does Not Mean Every Function Must Allocate New Objects

A helpful principle is making **data mutation rights and side effects explicit**, not forcing every operation to clone millions of elements.

Two different APIs can both be reasonable:

```ts
type ReadonlyPosition = Readonly<{ x: number; y: number }>;

// Value transformation: does not mutate input.
function moved(p: ReadonlyPosition, dx: number): ReadonlyPosition {
  return { x: p.x + dx, y: p.y };
}

// Contracted mutation: caller provides and owns the buffer.
function moveOwnedBuffer(
  x: Float64Array,
  velocityX: Float64Array,
  dt: number
): void {
  if (x.length !== velocityX.length ||
      !Number.isFinite(dt)) {
    throw new Error("Invalid buffer input");
  }
  for (let i = 0; i < x.length; i++) {
    x[i] += velocityX[i] * dt;
  }
}
```

**The second function has side effects**, but they are advertised through its name, parameters, and contract; it can be the right choice for a hot loop when one worker owns the buffer with no concurrent readers. You still need tests for correctness, domain overflow/NaN, release timing, and snapshot publication rules.

What to avoid:

- A seemingly pure helper mutating a shared buffer elsewhere.
- An unversioned global/static cache holding prior results.
- Two workers writing to the same chunk without ownership or synchronization.
- A `subarray` treated as a snapshot while still sharing a backing buffer.

**Hidden mutation makes code hard to reason about; explicit, owned mutation still has a place in data-oriented design.**

## 19. Aliasing and Lifetimes: Any Object or Array Carries Risk

Aliasing is not exclusive to objects/classes. Typed arrays have `subarray`, which shares memory:

```ts
const backing = new Float64Array([10, 20, 30, 40]);
const alias = backing.subarray(1, 3);
const snapshot = backing.slice(1, 3);

backing[1] = 99;
console.log(alias[0]);    // 99: view sharing the backing buffer.
console.log(snapshot[0]); // 20: independent copy.
```

With JavaScript objects, two variables can also reference the same mutable value. With ECS/chunks, an old index/view can point to the wrong entity after swap-remove. **Removing classes does not remove aliasing**; sometimes it makes ownership contracts less visible.

### Choosing an Ownership Policy

| Policy | Meaning | Cost / Risk |
|---|---|---|
| Contractually immutable data | Multiple readers logically safe | May require copies or persistent structures |
| Mutable owned buffer | Single owner at any point in time | Needs leases/barriers/versions on handoff |
| Double buffering | Read snapshot A, write snapshot B, then swap | Extra footprint and synchronization |
| Shared atomic buffer | Concurrent access per protocol | Hard to test; requires a clear memory model |
| Copy on boundary | Adapter owns an independent copy | Higher CPU and allocation cost |

**A well-typed DOP model helps document these rules**, whereas raw pointers/indices without contracts make bugs harder to trace.

## 20. ECS Does Not Eliminate Entity/Component Types

In **Entity–Component–System (ECS)**:

- **Entity** is a logical identity, typically represented by an ID/handle.
- **Component** is a data set with a specific meaning (Position, Velocity, Health, etc.).
- **System** is the processing logic over matching entities/components.
- **Archetypes/chunks/sparse sets** are layout and lookup choices for fast execution.

ECS does not say every component must be an unnamed `number[]`. A design can specify:

```ts
type PositionComponent = Readonly<{ x: number; y: number }>;
type VelocityComponent = Readonly<{ vx: number; vy: number }>;

type EntityHandle = Readonly<{
  worldId: string;
  index: number;
  generation: number;
}>;
```

At API boundaries, explicit types prevent confusing `Position.x` with `Velocity.vx` or ignoring an entity's generation. In the hot loop, the runtime can store components in typed arrays and archetype chunks. **Logical types and physical layout do not have to be identical.**

### Anti-pattern: Using Dense Index as Entity Identity

```text
Before deletion:
  slot 0 -> Entity 7
  slot 1 -> Entity 42
  slot 2 -> Entity 9001

Delete slot 1 via swap-remove:
  slot 0 -> Entity 7
  slot 1 -> Entity 9001

Keeping index=1 as "Entity 42" → misreads Entity 9001.
```

Solutions include entity→dense offset mapping, generations/versions to detect stale handles, and separate persistent IDs when serializing across worlds. Storing only a bare `number` without distinguishing ID kinds makes this bug worse.

## 21. SIMD and Batching Also Require Type and Layout Contracts

SIMD can process multiple lanes at once, but vectorization depends on:

- Element type: `float32`, `float64`, `int32`, etc., and lane width.
- Contiguity/stride, alignment, gather/scatter capability.
- Masks and how inactive lanes are handled.
- Numeric semantics, overflow, floating-point rounding.
- Tails when `N` is not divisible by the vector width.
- Actual compiler/ISA/runtime support.

Switching from `number` to `Float32Array` can improve vectorization opportunities or reduce memory bandwidth, **but it alters precision**; that is a **data contract decision**, not just an "erase types" optimization.

```ts
const exactInBinary64 = 0.1;
const representedAsFloat32 = Math.fround(exactInBinary64);
console.log(exactInBinary64 === representedAsFloat32); // false.
```

A test suite must cover `N=0,1,W-1,W,W+1` (where `W` is the **actual** vector width), sparse/dense masks, boundary values, and comparisons against a scalar reference. You must inspect generated machine code or benchmarks before claiming the compiler vectorized a loop. **Naming something SoA or writing a branchless loop does not prove SIMD is happening.**

## 22. Serializing Raw Buffers Is Not Serializing a Domain Schema

A `Money` object with currency and amount is a **domain value**. The two serialization forms below do not offer the same guarantees:

```ts
const domainMoney: Money = {
  currency: "USD",
  amountMinor: 12345
};

const goodWireValue = JSON.stringify({
  schemaVersion: 1,
  currency: domainMoney.currency,
  amountMinor: domainMoney.amountMinor
});

// A raw integer 12345 in a buffer cannot record currency,
// schemaVersion, or endianness rules without a protocol.
const rawAmount = new BigInt64Array([12345n]);

console.log(goodWireValue);
console.log(rawAmount[0]); // 12345n.
```

**Both representations can be useful**: JSON DTOs serve interactive APIs, while binary buffers serve high-performance storage/processing. However, a binary protocol needs specifications for version, endianness, width, alignment, null/presence, currency mapping, and validation. Sending raw bytes without a schema moves **domain knowledge out of types into undocumented conventions**, rather than being a reliable data optimization.

### Note on `BigInt`

`JSON.stringify` does not serialize `bigint` like a standard `number` by default. If using `BigInt64Array` for 64-bit integers, the adapter must define how to convert them into decimal strings or binary wire formats, how to parse them, and their bounds. Explicit static types help **avoid accidentally rounding large IDs or monetary amounts** through `number`.

## 23. Schema Evolution Is Harder Without Field Names and Versions

When a team converts all data into unnamed arrays:

```text
V1: [id, amountMinor, timestamp]
V2: [id, currency, amountMinor, timestamp]
```

Code reading V1 may continue reading `row[1]` as money, whereas in V2 `row[1]` is currency. If both are numbers or coercible strings, the bug may **not throw an exception** and instead produce corrupted output.

A contract with explicit schema versions and field names:

```ts
type WireV1 = Readonly<{
  schemaVersion: 1;
  id: string;
  amountMinor: number;
}>;

type WireV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  currency: Currency;
  amountMinor: number;
}>;

type WireOrder = WireV1 | WireV2;

function readCurrency(value: WireOrder): Currency | null {
  if (value.schemaVersion === 2) return value.currency;
  // V1 does not have enough data to infer currency!
  return null;
}
```

This example only illustrates **distinguishing versions**. For external wire inputs, validate `schemaVersion` and field types before treating data as `WireOrder`. If V1 does not store currency, proper migration needs historical lookup tables or handling missing data; **you must not fabricate a currency** to force data into the new schema.

**A dedicated mapping layer** lets a hot kernel keep its own layout without forcing every client to know storage offsets and versions.

## 24. Clear Types Also Improve Observability and Debugging

When production reports an error:

```text
Error:
  index=5, value=-100, result=NaN
```

that information is not enough to know which field `index=5` is, where the value came from, or why it is invalid. A structured error:

```text
INVALID_ORDER_LINE
  orderId=order-17
  lineIndex=5
  field=unitPriceMinor
  reason=NEGATIVE_PRICE_NOT_ALLOWED
  schemaVersion=2
  source=orders-api
```

is far easier to act on. These names come from the **data contract**, not from a deep class hierarchy.

In systems with multiple clients/versions, logging **schema version, run ID, and field/path** also helps:

- Trace the source of bad data.
- Reconcile migrations and wire formats.
- Isolate errors per tenant/batch.
- Write targeted regression tests.
- Track contract error counts without logging sensitive full payloads.

**Security:** do not store raw payment cards, tokens, or PII just because a schema exists. Runtime types and audit trails must follow data governance policies; type-level correctness does not guarantee privacy or authorization.

## 25. Do Not Fall into the Opposite Extreme: Over-Engineering Types and Classes

Critiquing "dropping all types" **does not** mean writing a separate class for every integer, field, or addition.

An excessive example:

```text
AbstractEntity
  └── AbstractOrder
       └── ConcreteOrder
            └── OrderWithLineItems
                 └── OrderWithCurrency

Each field also gets 3 wrappers and 5 intermediate interfaces.
```

If the system only needs to pass a small DTO between two functions, that structure can cost more to read and maintain than the invariant value it buys.

### Match Abstraction Level to Risk

| Situation | Reasonable Choice |
|---|---|
| Temporary coordinate pair inside a small function | `{ x, y }` or a cleanly typed and named tuple |
| IDs flowing across multiple services | `OrderId`/`EntityId` or typed/branded parsers |
| Values with units and business rules | `Money`, `DurationMs`, factories/validators |
| Variants with distinct logic | Discriminated unions / sealed hierarchies |
| Operations tied to DB/network | Clear adapter class or interface |
| Hot loop over millions of elements | Typed arrays / SoA / chunks if measurements support it |
| Just a SQL report | Schema / SQL view can be clearer than complex object models |

**Introduce types when they buy clarity or prevent a specific class of bugs.** Keep DTOs small with single responsibilities, and avoid unnecessary inheritance. In DOP, understandable data and explicit functions are the goal—**not maximizing type count**.

## 26. Dynamic Data Does Not Mean Unstructured Data

Sometimes a system **genuinely** needs to support unknown-ahead-of-time fields: custom metadata, JSON extensions, versioned event payloads, or user-defined forms. You can use dynamic structures then, provided you enforce a validation boundary:

```ts
type MetadataValue = string | number | boolean | null;

type ValidMetadata = Readonly<Record<string, MetadataValue>>;

function parseMetadata(input: unknown): ValidMetadata {
  if (!isPlainRecord(input)) {
    throw new Error("Expected metadata object");
  }
  const entries = Object.entries(input);
  if (entries.length > 64) {
    throw new Error("Too many metadata fields");
  }
  const result: Record<string, MetadataValue> = Object.create(null);
  for (const [key, value] of entries) {
    if (!/^[a-z][a-z0-9_]{0,31}$/.test(key)) {
      throw new Error("Invalid metadata key");
    }
    if (!(value === null || typeof value === "string" ||
          typeof value === "boolean" ||
          (typeof value === "number" && Number.isFinite(value)))) {
      throw new Error("Invalid metadata value");
    }
    if (typeof value === "string" && value.length > 256) {
      throw new Error("Metadata value too long");
    }
    result[key] = value as MetadataValue;
  }
  return result;
}
```

This is still **contracted data**: it bounds field count, key format, and allowed value types. `Record<string, MetadataValue>` is more flexible than enumerating every field statically, yet it is not an unchecked `Record<string, any>`.

If extension fields carry especially critical data, you can layer **per-`kind`/`version` schemas** on top. You should not infer from a need for dynamic extensions that all core domain data should abandon types.

## 27. Performance Mistakes When Eliminating Objects

**Confusing object count with total cost:** an array of small objects may stay in cache or be well-optimized by the JIT; a multi-column SoA can also increase cache lines touched and conversion cost.

**Reducing allocation while increasing retention:** a pre-allocated pool holding large arrays can lower allocation rate while blowing up RSS/peak memory.

**Adding copies to "avoid objects":** converting objects to typed arrays per request, computing one pass, then rebuilding objects; copying cost can outweigh hot-loop gains.

**Cutting type checks by removing validation:** the two versions no longer share the same safety contract; the benchmark is unfair.

**Confusing SIMD with raw arrays:** having a `Float32Array` does not mean the compiler vectorized the loop; inspect machine code/profilers or run representative benchmarks.

**Confusing Big-O with locality:** both AoS and SoA scan in `O(N)`, but differ in access patterns and working sets. Never assume which wins without measuring.

**Ignoring sparsity:** if 0.01% of entities are active, scanning all `N` slots can be less efficient than compacting the `K` active entities, even if the arrays are contiguous.

**Ignoring concurrency:** a new layout may shrink kernel time while raising contention in mappings/allocators or requiring more barriers.

### Conversion Cost Formulas Must Be Read as Hypotheses

If data starts as AoS, is processed `k` passes, and outputs results, a simple model is:

\[
T_{\mathrm{AoS}}(k)=k\,T_{\mathrm{AoS,scan}}
\]

\[
T_{\mathrm{SoA}}(k)=T_{\mathrm{convert-in}}
+k\,T_{\mathrm{SoA,scan}}+T_{\mathrm{convert-out}}.
\]

When `T_{\mathrm{AoS,scan}} > T_{\mathrm{SoA,scan}}`, the hypothetical break-even point is:

\[
k >
\frac{T_{\mathrm{convert-in}}+T_{\mathrm{convert-out}}}
{T_{\mathrm{AoS,scan}}-T_{\mathrm{SoA,scan}}}.
\]

**Do not treat the formula as an empirical result**: workloads, GC, buffer reuse, queries/serialization, and memory bandwidth can vary with `k`. It helps frame the question to measure: is the data reused across enough passes to **amortize conversion**?

## 28. Benchmarking With Output Verification: Do Not Guess Performance

The example below compares the **full AoS path** and the **full path with SoA conversion**, accounting for output construction and verifying semantics before timing. No fake "faster" numbers are printed:

```ts
import { performance } from "node:perf_hooks";

function timeRepeated<T>(
  label: string,
  operation: () => T,
  observe: (result: T) => number,
  rounds = 100
): { label: string; msPerRun: number; checksum: number } {
  if (!Number.isSafeInteger(rounds) || rounds <= 0) {
    throw new Error("Invalid rounds");
  }
  let checksum = 0;
  for (let i = 0; i < 10; i++) {
    checksum += observe(operation());
  }
  const start = performance.now();
  for (let i = 0; i < rounds; i++) {
    checksum += observe(operation());
  }
  const elapsed = performance.now() - start;
  return { label, msPerRun: elapsed / rounds, checksum };
}

const testRows: Particle[] = Array.from(
  { length: 20_000 },
  (_, i): Particle => ({
    entityId: i,
    x: i % 17, y: i % 11,
    vx: (i % 5) - 2, vy: (i % 7) - 3,
    active: i % 4 !== 0
  })
);
const dt = 0.01;

const byObject = moveAoS(testRows, dt);
const byColumns = columnsToParticles(
  moveColumns(particlesToColumns(testRows), dt)
);
assert.deepStrictEqual(byColumns, byObject);

const baseline = timeRepeated(
  "AoS end-to-end transformation",
  () => moveAoS(testRows, dt),
  (rows) => rows.length === 0 ? 0 : rows[0].x
);
const candidate = timeRepeated(
  "SoA including conversion and export",
  () => columnsToParticles(
    moveColumns(particlesToColumns(testRows), dt)
  ),
  (rows) => rows.length === 0 ? 0 : rows[0].x
);

console.log({ baseline, candidate });
// No numbers measured on real hardware here; no winner is claimed.
```

**Microbenchmark limitations:** single process, single dataset size, simple warm-up, small checksum, and fixed A→B ordering can introduce JIT/GC/cache bias. The timer in this example also includes `observe` / checksum updates on each round; that overhead can be significant for very short kernels. Reliable measurement requires multiple runs/processes, alternating order, varying `N`/density/access patterns, profiling allocations, and measuring real application workloads. In the example, inputs are constructed from valid fixtures; if production must parse/validate untrusted input, include that work in both options before comparing end-to-end.

### Metrics That Must Be Placed Side by Side

| Metric | Question |
|---|---|
| p50/p95/p99 latency or tick time | Is the actual path consistently faster? |
| Request/record/tick throughput | Work completed per unit time |
| Allocation bytes/op and GC | Did new object/buffer creation actually drop? |
| Peak/retained memory, RSS | Are more buffers held longer? |
| Conversion time | Is SoA reused enough to break even? |
| Cache misses, branch misses **where supported** | Is there evidence explaining the change? |
| Test correctness | Were entities, fields, overflow, or precision preserved? |

**A kernel-only benchmark win is not automatically a product win.** Especially when trading an understandable object model for complex SoA/ECS code, design and maintenance costs must also be weighed.

## 29. Testing Multiple Failure Modes Instead of Only "Clean" Arrays

A test strategy for object ↔ optimized representation decisions:

| Category | Cases to Test | Invariant |
|---|---|---|
| Empty | 0 rows / 0 entities | Empty result or correct neutral value |
| Singleton | 1 active/inactive row | Handled once or zero times correctly |
| Zero | Unit price 0, coordinate 0 | Do not confuse 0 with missing |
| Boundary numbers/IDs | Safe integers, int32 max, invalid negatives | Rejected or cast per contract |
| Sparse data | Far-apart IDs, 0/1 masks | Do not allocate arrays sized to max ID unchecked |
| Ordering | Permuted input, ordered lists | Preserves order if required |
| Lossy layout | `Float32Array` from binary64 | Specified error bounds |
| Missing fields | Schema missing `currency` or `quantity` | No dangerous default guessing |
| Invalid enum | Unsupported `kind` or `currency` | Rejected by parser |
| Entity lifecycle | Deletion, compaction, slot reuse | Stale handles cannot be used |
| Ownership | Views held across buffer reuse | No out-of-contract aliasing |
| Concurrency | Multiple workers, barriers | No reading incomplete outputs |
| Very large | `N`, batch sizes, multi-line totals | No overflow or budget breach |

**Differential testing** can compare a clear object/record version against an optimized SoA/ECS kernel. Choose an oracle with a different structure or independent golden cases to avoid the same bug appearing in both implementations.

### A Simple Property Test for Equivalence

```ts
for (const n of [0, 1, 2, 3, 31, 32, 33, 257]) {
  for (const divisor of [2, 3, 5, 17]) {
    const rows: Particle[] = Array.from(
      { length: n }, (_, i): Particle => ({
        entityId: i,
        x: i - 10, y: i + 10,
        vx: (i % 7) - 3, vy: (i % 11) - 5,
        active: i % divisor !== 0
      })
    );
    const expected = moveAoS(rows, 0.25);
    const actual = columnsToParticles(
      moveColumns(particlesToColumns(rows), 0.25)
    );
    assert.deepStrictEqual(actual, expected);
  }
}
```

This tests multiple sizes, densities, and boundary elements deterministically, though it is **not yet a general property-based generator**. In real systems, add reproducible random seeds, input shrinking on failure, numeric extremes, invalid inputs, and lifecycle/concurrency tests.

## 30. When to Keep Objects/Classes and When to Switch Layout

A short decision flow:

```mermaid
flowchart TD
    A["Start from data/contracts with named fields"] --> B{"Unmet performance target?"}
    B -->|"No"| C["Keep simple, maintainable solution"]
    B -->|"Yes"| D["Profile: where is the bottleneck?"]
    D --> E{"Is data access/layout the bottleneck?"}
    E -->|"No"| F["Optimize the real issue: I/O, algorithm, queue, GC..."]
    E -->|"Yes"| G["Consider AoS/SoA, index, batch, ECS chunk"]
    G --> H["Define mapping and ownership"]
    H --> I["Verify correctness against old representation"]
    I --> J["Measure kernel + end-to-end + memory"]
    J --> K{"Meaningful gain, contract intact?"}
    K -->|"Yes"| L["Adopt new layout within needed scope"]
    K -->|"No"| C
```

Here **objects/records are a readable default**, not a permanent mandate. **SoA/ECS is an evidence-backed optimization**, not the sole badge proving a developer "understands DOP."

Practical decisions:

- **Transactional systems:** keep typed DTOs like `Money`/`Order`, explicit calculation functions, external repositories.
- **Game loops / ECS:** store hot components in chunks/SoA while preserving types and handle contracts.
- **Analytics:** use tables/columnar formats for multi-row scan queries; use object projections for APIs.
- **Streaming:** use schema/versioned messages and batched buffers inside processors without exposing raw pointers/offsets over the network.
- **Small scripts:** typed plain objects + functions are usually simple and fast enough.

There is no reason to rewrite an entire system if the bottleneck sits in a kernel using 5% of CPU. Placing optimizations at **boundaries with measured cost** reduces risk and eases maintenance.

## 31. Misconceptions to Correct

**"DOP bans objects."** No. An object/record with clear field names is a useful data representation. What needs control is hidden state, coupling, and implicit contracts.

**"DOD bans classes."** No. DOD asks about access patterns and layout where performance matters. Classes managing connections, transactions, or resource lifetimes still have a role.

**"DOP and DOD are the exact same thing."** Not quite. DOP emphasizes data models and processing; DOD typically focuses on hardware layout and access costs. Terminology varies across schools, so avoid treating a single definition as universal.

**"Types make TypeScript programs slower."** TS `type`/`interface` declarations are erased at compile time; runtime validation and layout are what carry measurable cost. In Java, objects/records have distinct runtime semantics and must be profiled separately.

**"Using `number[]` means it is data-oriented."** No. A positional array without a schema can be harder to understand and easier to misuse than named-field objects.

**"Fewer classes mean fewer heap allocations."** Not automatically. Plain objects, closures, arrays, strings, and adapters can still allocate.

**"Objects imply mutable state."** No. Objects can be treated as values using `Readonly`, immutable records, or defensive copies. Conversely, typed arrays are usually mutable.

**"TypeScript `Readonly` makes all data immutable at runtime."** No. It is a type-check constraint; nested objects, typed arrays, and aliases still need ownership and validation.

**"Removing functions/methods makes processing more data-oriented."** No. DOP still needs processing functions; what matters is explicit inputs/outputs and side effects.

**"An `any` variable is more flexible, making schema evolution easier."** Not by default. `any` hides compile-time errors and can turn schema drift into production bugs.

**"A numeric tuple is always smaller than an object, so it must be faster."** No. Runtime representation, object shapes, boxing, allocation, access patterns, and conversion determine cost.

**"Static types are enough to trust any JSON over the network."** No. TypeScript types are erased and external parsers can return invalid data.

**"Using a domain type `Money` is OOP design to avoid."** No. It protects currency/units and can be a pure data record/DTO.

**"You can add two monetary values because both are `number`."** No. Currency, minor units, and numeric bounds must be checked per contract.

**"Entity identity is just a slot integer."** No. Dense offsets can shift; handles/generations and persistent IDs serve distinct roles.

**"Struct of Arrays has no types."** False. Each column still has an element type; the schema must link field names, lengths, and index alignment.

**"Using `Float32` instead of `number` is lossless."** False for many binary64 numbers; precision loss must be accepted and tested.

**"SIMD happens automatically once you switch to typed arrays."** No. It requires compiler/hardware support, layout, absence of blocking dependencies, and evidence from generated code/benchmarks.

**"Every transformation must copy to avoid mutation."** Not mandatory. Owned in-place buffers or double buffering work well when write rights and snapshots are clear.

**"Using `subarray` gives an independent snapshot."** No. It shares the backing buffer; lifetimes and aliasing still matter.

**"Object lookup is always slower than a sparse set."** No. It depends on density, ID distribution, working set, and workload.

**"A lower cache-miss counter proves the new layout is optimal."** No. Check end-to-end throughput, latency, allocation, and memory; do not optimize a single hardware counter in isolation.

**"One faster benchmark sample justifies refactoring the whole system."** No. You need multiple runs, representative data, verified semantics, and maintenance cost estimates.

**"Using more types sacrifices flexibility."** Not necessarily. Discriminated unions, versioned schemas, and validated dynamic metadata still allow controlled evolution.

## 32. Practical Scenarios and Exercises

### Scenario A — API Accepts Only Positional Arrays

A team changes an endpoint from `{orderId,currency,amountMinor}` to `["A1",1,2500]` to "drop objects." Later, V2 clients insert a field in the middle while old clients keep reading the wrong slot.

> **Hint:** Missing schema version and field names/mappings. Keep versioned DTOs or explicitly specified binary wire schemas; raw tuples fit only when every boundary understands the exact layout and enforces validation/migration.

### Scenario B — Unit Prices Summed Across Mixed Currencies

The system uses `number` for both USD cents and VND minor units and sums them into a single total.

> **Hint:** Represent `Money={currency,amountMinor}` and forbid adding differing currencies; never convert currencies implicitly using current settings if historical records lack source rates.

### Scenario C — "Eliminate All Classes" Breaks Transactions

The team replaces `OrderRepository` with functions using global `db` and `currentTransaction` variables. Unit tests pass in isolation, but two concurrent requests corrupt each other's transactions.

> **Hint:** Pure functions for business calculation are useful, but transaction/resource lifetimes need explicit context/ownership. An adapter class or explicit context parameter is safer than global mutable state.

### Scenario D — Dropping Types Scrambles Enum Values

Statuses `["created","cancelled","shipped"]` are stored as `0,1,2`; a new version inserts `"paid"` at index 1, altering the meaning of historical records.

> **Hint:** Use named discriminants, schema versions, and explicit mappings/migrations; never treat array order as version-stable unless explicitly specified.

### Scenario E — Scanning Millions of Records Without Measuring

A developer converts objects to SoA because it is "definitely faster," yet each request sums only once and converts both ways.

> **Hint:** Measure kernel-only and end-to-end including import/export, peak memory, and `N`/density. Keep SoA on the hot path only if real gains outweigh costs.

### Scenario F — ID Truncated After Casting

An entity ID with value `2^32+1` is stored in `Int32Array` and reads back as 1.

> **Hint:** The representation type lacks sufficient ID range. Use stable mapping, a contracted 64-bit type, or another key type; test bounds and round-trips.

### Scenario G — Removing Branches Reads Inactive Data

A kernel stores `NaN` in inactive slots by contract. A branchless rewrite changes `if (active[i]) sum+=x` to `sum+=x*mask`; the sum becomes `NaN`.

> **Hint:** The rewrite is **not equivalent** on valid domain inputs. Never read or multiply float inactive slots when sentinels are allowed; use proper masking or intentionally change the contract/representation.

### Scenario H — ECS Swap-Remove and Stale Indices

A system caches dense `index=9` from the previous tick. On the current tick, the entity at index 9 was deleted and the slot reassigned to another entity.

> **Hint:** Index is not identity. Use entity handles/generations, query snapshot versions, and update mappings after structural changes; test stale references.

### Scenario I — `Readonly` Mistaken for Full Immutability

A DTO declares `values: Float64Array` inside `Readonly<{...}>`. Another reader still mutates `values[0]`.

> **Hint:** `Readonly` only locks property reassignment at the type level, not backing buffer contents. Use copies, leases, or single ownership and test aliasing.

### Scenario J — Over-Engineered Java Records

To represent a coordinate pair inside a private helper, a team writes 12 wrapper classes, an abstract factory, and 4 interfaces, hurting readability.

> **Hint:** A small record or clearly named tuple suffices. DOP does not demand maximizing types; abstractions should prevent real bugs or serve genuine reuse.

### Scenario K — Customer Schemas with Custom Fields

The product allows dynamic metadata, and the team claims "we cannot use types because keys are unknown ahead of time."

> **Hint:** Use `Record<string, MetadataValue>`, bound keys/values/sizes, and add schemas per extension kind if needed. Dynamic does not mean `any` without validation.

### Scenario L — Float32 Treated as an Exact Copy

A pipeline converts `0.1` from binary64 to `Float32Array` and tests `===` against the source, causing a mismatch.

> **Hint:** This is a precision conversion; compare using `Math.fround(original)` or justified error tolerances. Do not ignore precision loss just for speed.

### Scenario M — Same Sum, Wrong Entities

After SoA compaction, two entities have their positions swapped; the aggregate sum still matches, so the team declares the layout migration successful.

> **Hint:** Compare by persistent/entity ID and per field, verifying mappings and order when required. Sums are only secondary invariants.

### Scenario N — Buffer Pool Retains Too Much RAM

A team cuts allocations with a large pool; kernel throughput rises 10%, but peak RSS exceeds the container limit.

> **Hint:** Measure allocations, retained/peak memory, GC, and end-to-end metrics. Set pool budgets/shrink policies; an optimization that blows memory limits fails requirements.

### Scenario O — Authorization Dropped from DTOs

To "use pure data only," a team passes all fields and a raw user ID straight into a DB write function while skipping permission checks.

> **Hint:** Keep authorization policies as explicit boundaries/logic; DOP never authorizes dropping security invariants. Types and schemas do not imply a user is authorized to mutate data.

### Scenario P — Optimization Helps Simulation but Not API

An SoA layout boosts FPS in a game loop scanning chunks dozens of times per tick. The team wants to apply the exact same layout to a REST API reading one record per request.

> **Hint:** Access patterns and amortization differ. Keep SoA/chunks in the simulation and object DTOs in the API if contracts and measurements agree; map at the boundary.

## 33. Checklist for Choosing Data Types and Representations

1. **State the business goal** before choosing classes, records, tuples, or typed arrays.
2. **Distinguish DOP from DOD**: processing contracts and hardware layout are related but have different focuses.
3. **Do not ban objects/classes/types by slogan.**
4. **Do not build unnecessary class hierarchies** just to "have types."
5. **Define schemas with field names and units** for business-meaningful values.
6. **Clearly separate optional, required, and null fields.**
7. **Define runtime validation** for JSON/DB/network at boundaries.
8. **Use `unknown` instead of `any`** when handling untrusted data.
9. **Use discriminants/enums/versions** for variants with different semantics.
10. **Do not equate domain IDs with storage offsets/indices.**
11. **Preserve currency/units/ranges/precision in the contract.**
12. **Choose numeric types with adequate range**: int32, safe integer, float32/64, or bigint as appropriate.
13. **Do not strip safety checks** just to make a benchmark look faster.
14. **Allow classes at resource/side-effect boundaries** when they clarify lifecycle management.
15. **Prefer processing functions with explicit inputs/outputs** for reproducible logic.
16. **Limit global state and hidden mutation** without forcing everything to be cloned.
17. **Document ownership and lifetimes of buffers/views.**
18. **Optimize for actual access patterns**, not object count in source code.
19. **Keep hot layouts separate from public DTOs** when consumers have different needs.
20. **Verify AoS/SoA equivalence** against an independent oracle.
21. **Measure conversion/import/export**, not just the kernel.
22. **Test `N=0,1`, sparse, dense, large IDs, and tail cases.**
23. **Verify entity ID↔dense offset mappings and generations** in ECS.
24. **Define precision/tolerances** when converting between float64 and float32.
25. **Maintain clear schema versions and migrations** when changing wire/storage formats.
26. **Preserve provenance and structured errors** across layout changes and transformations.
27. **Measure throughput, latency, allocations, and peak memory** on representative workloads.
28. **Use cache/SIMD counters only when tools support them**, never guessing results.
29. **Account for maintenance cost and mapping complexity.**
30. **Do not force one layout onto every domain**; leverage distinct projections.
31. **Document design decisions and reversal conditions** to avoid cargo-cult optimization.
32. **Add regression tests** for past type/identity/ownership bugs.

## Conclusion

**Equating data-oriented programming with removing all objects and data types is a mistake about the goal.** DOP does not require turning every model into anonymous arrays; on the contrary, it benefits from **data with explicit contracts, field names, domain types, and clear processing operations**. Nor does DOD command deleting classes: it guides you to **lay out data according to access patterns and measured costs** on paths that genuinely need optimization.

A mature design can use **objects/records for domain values**, classes/adapters for transactions or resource lifetimes, unions/schemas for APIs, maps/indexes for lookups, and **SoA/ECS/chunks/typed arrays for hot paths**. Each representation has its own role and boundary; conversions are validated, tested for equivalence, and measured end-to-end. Neither "fewer types" nor "more types" proves a design is data-oriented. **A good solution is one that preserves semantics, keeps data understandable, controls state, and pays for extra complexity only when verified practical benefits justify it.**
