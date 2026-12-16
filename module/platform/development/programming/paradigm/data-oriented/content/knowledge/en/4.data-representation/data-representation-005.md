# Map, List, and JSON Tree: Flexibility Levels and Type Control Costs

> **Chapter:** Data Representation  
> **Module:** Data Oriented Programming (DOP) — expressing clear contracts, reducing mutable state, and separating processing from data models while weighing memory layout and performance costs.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the characteristics of **Map**, **List**, and **JSON tree**, distinguishing data structure concepts from programming language syntax and libraries.
2. Choose the right structure for key-based lookup, ordered element sequence processing, and hierarchical data exchange.
3. Distinguish **shape flexibility** from **type safety**; identify errors arising when dynamic values are used as contracted values.
4. Build a **parse → validate → normalize → transform → serialize** pipeline with clear trust boundaries.
5. Write TypeScript examples using `unknown`, runtime type guards, and typed domain models to avoid invalid field access.
6. Analyze the costs of type checking, memory, allocations, sequential access, and representation conversion; relate when to consider batch processing, SoA, ECS, or SIMD.
7. Choose the appropriate level of flexibility across APIs, configuration, event data, and high-performance processing cores.

## 2. Context: It's All "Data," Yet Shapes Can Differ Greatly

In an order management system, three needs arise simultaneously:

- Finding a shopping cart by ID: **key-based lookup**.
- Keeping line items in the order the user added them: **ordered list**.
- Receiving or sending an order with address, line items, and delivery options: **nested data tree**.

All three involve data, yet you should not store them all in a single structure for that reason alone. For instance:

```text
Key-based lookup:
  cartById["C-102"]  → a single cart

List:
  cart.items[0], cart.items[1], ... → individual line items

JSON tree:
  cart
  ├── cartId
  ├── shipping
  │   ├── city
  │   └── address
  └── items
      ├── [0] → sku, quantity, unitPriceVnd
      └── [1] → sku, quantity, unitPriceVnd
```

The three forms answer three different questions: **how to retrieve an element**, **how to iterate over elements**, and **how to organize a structured document**.

### 2.1. Terminology Used in This Lesson

| Term | General Meaning | Example in JavaScript/TypeScript |
| --- | --- | --- |
| **Map / dictionary** | Collection of key–value pairs | `Map<K, V>`; in some problems objects are also used as lookup tables |
| **List / sequence** | Sequence of elements, usually ordered and iterable | `Array<T>`, `ReadonlyArray<T>` |
| **JSON tree** | Tree consisting of objects, arrays, and JSON values | Value produced by `JSON.parse()` after decoding valid text |
| **Schema** | Contract describing structure, types, and constraints | JSON Schema; runtime decoders; validation rules |
| **Domain model** | Model of business concepts and rules | `Cart`, `CartLine`, `ShippingAddress` |
| **Data transformation** | Rules turning inputs into outputs | Filtering line items, calculating totals, grouping by SKU |
| **Data layout** | How data is physically organized | Array of objects, contiguous numeric array, SoA columns |

**Terminology note:** "Map" can also refer to the `Array.map()` transformation in functional programming. In this lesson, **capitalized Map is the key–value structure**; `map` over a list is a separate operation.

## 3. Map: Flexible by Key, Yet Requires Defining Key and Value Domains

**Map** models a collection of mappings from **keys** to **values**. Semantically, a key identifies the lookup slot of its corresponding value.

Example: for each cart ID, the system stores a cart summary:

```ts
type CartSummary = Readonly<{
  cartId: string;
  totalVnd: number;
}>;

const cartsById = new Map<string, CartSummary>();

cartsById.set("C-102", {
  cartId: "C-102",
  totalVnd: 32000
});

const result = cartsById.get("C-102");
// CartSummary | undefined
```

The `get` method can return `undefined` when a key is not found. Therefore, **even when a Map has explicit type declarations, lookups must still handle missing data**.

### 3.1. What Does a Key Mean?

In many problems, a key can be:

- An immutable identifier: `cartId`, `deviceId`.
- A configuration field name: `timeoutMs`, `locale`.
- A key pair or tuple: `(deviceId, timestamp)`, if encoded into a suitable key type.
- An in-memory object identity: tree node, DOM element, or domain object.

You must decide **within what scope keys are unique**, whether case sensitivity applies, whether whitespace/Unicode normalization is required, and whether a key can change over its lifecycle.

For example, are `"A01"` and `"a01"` treated as one SKU or two distinct SKUs? The Map structure does not impose that business rule by itself.

### 3.2. Distinguishing JavaScript `Map` from JSON Objects

Both approaches below look like "lookup tables," yet differ in mechanism:

```ts
const objectLookup: Record<string, number> = {
  A01: 12000,
  B02: 8000
};

const mapLookup = new Map<string, number>([
  ["A01", 12000],
  ["B02", 8000]
]);
```

| Aspect | Object / `Record<string, T>` | `Map<K, V>` |
| --- | --- | --- |
| Keys | Property names are strings or symbols at runtime; JSON objects only have string keys | Accepts many key types, including objects |
| Standard operations | Property access, `Object.keys`, `Object.entries` | `set`, `get`, `has`, `delete`, `entries` |
| Iteration order | Follows JavaScript object key ordering rules; should not treat objects as business lists | Iterates in insertion order |
| Missing lookup | Can return `undefined` or inherited prototype values on plain objects | `get` returns `undefined` if key is absent |
| Element count | Count keys manually when needed | Has `size` |
| JSON serialization | Properties serialize via `JSON.stringify` per JSON rules | `JSON.stringify(new Map(...))` omits Map entries by default |
| Practical complexity | Depends on engine, field count, update pattern | Depends on engine and key pattern; generally suits dynamic lookup tables |

Do not claim every Map operation takes exact `O(1)` time on every runtime, or that Map is always faster than an object. Measure with actual key types, element counts, and read/write patterns.

An example of the difference during JSON conversion:

```ts
const prices = new Map<string, number>([["A01", 12000]]);

JSON.stringify(prices); // "{}" by default behavior

const asObject = Object.fromEntries(prices);
JSON.stringify(asObject); // '{"A01":12000}'
```

To store a Map in JSON, you must **choose a representation convention**, such as a string-keyed object or an array of `[key, value]` pairs. For non-string keys, define proper key-encoding and restoration policies; do not assume lossless automatic JSON round-tripping.

### 3.3. Maps Do Not Automatically Guarantee Valid Data

Declaring `new Map<string, number>()` helps TypeScript catch many errors in type-checked code. Yet data from APIs, files, or untyped JavaScript can still be invalid.

```ts
const raw: unknown = JSON.parse('{"timeoutMs":"3000"}');

if (
  typeof raw === "object" &&
  raw !== null &&
  !Array.isArray(raw)
) {
  // Not enough to assume every property is a number.
}
```

Even when key names are right, `"3000"` is a string whereas `3000` is a number; do not treat them as equivalent without an explicit conversion rule.

**Principle:** A Map model needs contracts for **keys**, **values**, **missing values**, **duplicate or overwritten keys**, and **update lifecycle**.

## 4. List: Representing Element Sequences and Ordered Operations

**List** is a structure for elements in a sequence. Unlike Map, a List is typically accessed by **position** and traversed in **order**.

Example of line items in a cart:

```ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

const lines: ReadonlyArray<CartLine> = [
  { sku: "A01", quantity: 2, unitPriceVnd: 12000 },
  { sku: "B02", quantity: 1, unitPriceVnd: 8000 }
];
```

Here `lines[0]` means "the first line," not "the line with key 0." If frequent lookup by SKU is needed, you may need to search the list or build an auxiliary index.

### 4.1. Questions to Answer When Choosing a List

- **Is order meaningful?** For example, item display order or event occurrence order.
- **Can elements repeat?** Are two lines with the same SKU valid?
- **Can the list be empty?** If so, getting "the first element" must handle the empty case.
- **Are insertions/deletions frequent at the front or middle?** That shifts element indices in an array.
- **Is the list mutated in place or replaced with a new value?** This affects ownership and testing.
- **Do we need full scans or random lookups?** Each access pattern creates different requirements for structures and indexes.

In TypeScript, `ReadonlyArray<CartLine>` describes an interface disallowing array mutation through that reference during type checking. It **does not create a copy** and **does not freeze data at runtime**.

### 4.2. Homogeneous Lists vs. Variant Lists

JavaScript arrays can hold heterogeneous element types:

```ts
const mixed: unknown[] = [
  10,
  "ten",
  null,
  { enabled: true }
];
```

This is flexible, yet processing code must inspect each element's type before use. For business domains with clear cases, a tagged union is usually easier to manage:

```ts
type Event =
  | Readonly<{
      kind: "created";
      cartId: string;
    }>
  | Readonly<{
      kind: "line-added";
      cartId: string;
      sku: string;
      quantity: number;
    }>
  | Readonly<{
      kind: "checked-out";
      cartId: string;
      totalVnd: number;
    }>;

const events: readonly Event[] = [];
```

During processing, the `kind` branch tells the system which fields are required. Using arbitrary objects without a discriminant forces handlers to guess meaning from property presence, which is hard to maintain as events expand.

### 4.3. List Operations Can Remain Pure

```ts
const activePrices = [12000, 8000, 15000];

const discounted = activePrices.map((price) =>
  Math.round(price * 0.9)
);

// discounted is a new array.
// activePrices is not mutated by map().
```

The `map` transformation produces a new output array; it differs from the **Map data structure** in Section 3. Still, a callback passed to `map` can introduce side effects if written that way. Calling `map` **does not automatically make a function pure**.

Example of updating without mutating the original list:

```ts
function replaceQuantity(
  items: readonly CartLine[],
  index: number,
  nextQuantity: number
): CartLine[] {
  if (!Number.isInteger(index) ||
      index < 0 || index >= items.length) {
    throw new RangeError("index không hợp lệ");
  }
  if (!Number.isSafeInteger(nextQuantity) ||
      nextQuantity < 1) {
    throw new RangeError("quantity không hợp lệ");
  }
  return items.map((item, i) =>
    i === index ? { ...item, quantity: nextQuantity } : item
  );
}
```

This design makes input–output comparison straightforward, at the cost of allocating a new array. When processing massive numbers of elements per frame, a buffer with clear ownership and in-place updates may fit better. **DOP's goal is transparent data representation and side effects**, not banning all memory mutation.

## 5. JSON Tree: Hierarchical, Relatively Language-Neutral Document Representation

JSON (*JavaScript Object Notation*) is a **data interchange format**. Parsing a JSON text yields a value structure viewable as a tree composed of:

- **Object:** collection of properties with string keys and arbitrary JSON values.
- **Array:** sequence of JSON values.
- **Leaf values:** strings, numbers, booleans, or `null`.

Example:

```json
{
  "cartId": "C-102",
  "shipping": {
    "city": "Da Nang",
    "address": "12 Nguyen Van Linh"
  },
  "items": [
    {
      "sku": "A01",
      "quantity": 2,
      "unitPriceVnd": 12000
    },
    {
      "sku": "B02",
      "quantity": 1,
      "unitPriceVnd": 8000
    }
  ]
}
```

JSON easily represents nested data and is widely supported across systems. Yet that flexibility makes **interpreting semantics and validating data** an explicit responsibility of the receiver.

### 5.1. JSON Is Neither a Database Nor a Domain Type

A JSON tree describes the **shape** of a document; it does not by itself state:

- Whether `quantity` must be greater than `0` or can be `0`.
- Whether `unitPriceVnd` includes taxes or fees.
- Whether `cartId` is unique in the system.
- Whether `items` is allowed to be empty.
- Whether an SKU refers to an existing product.
- Who updated the data and how long history must be retained.

Those conditions belong to **contracts and business rules**. They can be enforced with JSON Schema, runtime decoders, and dedicated domain logic.

### 5.2. A JSON Tree Does Not Hold Every JavaScript Value

JSON text **cannot directly represent** `undefined`, functions, `BigInt`, `Symbol`, `Map`, `Set`, circular references, or custom date types. When serializing JavaScript objects, some fields may be omitted or transformed per `JSON.stringify` rules; for example:

```ts
JSON.stringify({ a: undefined, b: null });
// '{"b":null}'

JSON.stringify([undefined, null]);
// '[null,null]'
```

Important cases:

- **A missing property** differs from a property set to `null`.
- In JavaScript, JSON numbers parse into the `number` type (IEEE 754 double-precision float). Large integers can lose precision.
- `NaN` and `Infinity` are not valid values in JSON text.
- An in-memory JavaScript object may hold shared or circular references; **plain JSON text** has no mechanism for representing circular references.
- A JSON document is a nested tree, whereas many-to-many domain entity links may need representation via IDs and reference rules.

For currency, agree on the smallest unit, numeric bounds, and rounding policy; if exceeding safe integer bounds, consider integer strings, exact decimals, or specialized numeric formats with explicit conversion contracts.

### 5.3. Paths in a Tree Are Not Type Contracts

Access:

```ts
const parsed: unknown = JSON.parse(jsonText);
// Cannot safely access parsed.items[0].unitPriceVnd
// before validating the shape.
```

A path like `$.items[0].unitPriceVnd` describes **location**, not proof that the field exists, is numeric, or means "unit price in VND."

The same path may be absent in another record; an array may be empty; the first element may be `null`; the price may be a string. Therefore, access paths and type checks must be kept distinct.

## 6. Comparison Table of the Three Representations

| Criterion | Map | List | JSON tree |
| --- | --- | --- | --- |
| Core idea | Key → value | Sequence of elements | Nested document |
| Primary operations | Lookup/update by key | Ordered iteration, filtering, mapping, aggregation | Transfer across API/file, branch traversal |
| Flexibility | Dynamic keys and mutable values | Variable element count; elements can vary | Shape can nest deeply and contain variants |
| Type risks | Missing keys, heterogeneous value types | Wrong element types, empty arrays, misplaced elements | Missing/wrong-typed fields, deep nesting, schema versions |
| Constraints to publish | Key/value types & domains, overwrite rules | Ordering, uniqueness, element domain, size limits | Schema, invariants, versioning, size/depth limits |
| Performance factors to check | Index and allocation overhead, key type | Traversal and positional access; insert/delete | Parse/serialize, object count, depth, access count |
| Commonly used for | Caches, indexes, key-based configuration | Events, line items, element collections | API payloads, configs, documents, messages |
| Is it a complete domain type? | No | No | No |

These structures do not compete in a "which is best" contest. A JSON document can contain a List, while the application places it into a Map indexed by ID and converts numeric fields into another layout for computation.

## 7. The Cost of Flexibility: Where Should Types Be Controlled?

Flexibility helps when data shapes are not fixed or must extend via configuration, plugins, or user input. In return, the program must explicitly resolve questions that an explicit typed model helps catch early.

### 7.1. Six Common Cost Categories

1. **Runtime checks:** untrusted data must be validated for fields, types, ranges, and cross-field relationships.
2. **Error handling:** report which field failed, which payload was rejected, and whether recovery is possible.
3. **Conditional branching:** diverse shapes and optional fields lead to more test cases.
4. **Representation conversion:** parsing JSON, normalizing, converting objects into optimized structures or back.
5. **Contract maintenance:** adding fields, renaming, or changing units requires version compatibility rules.
6. **Performance and memory:** dynamic access, repeated type checks, and object allocations can cost more than a model matched to the access pattern; degree depends on runtime and workload.

Do not equate "flexible" with "undisciplined." You can intentionally use Map/List/JSON tree **at system boundaries** and convert early into a typed domain model at the business core.

### 7.2. Static Types, Dynamic Types, and Runtime Checks

TypeScript example:

```ts
type CartLine = {
  sku: string;
  quantity: number;
  unitPriceVnd: number;
};

const source: unknown = JSON.parse(
  '{"sku":"A01","quantity":"2","unitPriceVnd":12000}'
);

// Wrong: casting without validating the data.
// const line = source as CartLine;
```

`CartLine` is checked by TypeScript at compile time for code within TypeScript's type-checked scope. It **does not force incoming JSON to conform to that type**.

A cast like `as CartLine` merely tells the type checker that the developer asserts it. It does not turn the string `"2"` into the integer `2` or validate value bounds.

### 7.3. Checking at Trust Boundaries

```mermaid
flowchart LR
    A["JSON / dynamic Map / external input"] --> B["Parse syntax"]
    B --> C["Validate structure and domains"]
    C --> D["Normalize if contract permits"]
    D --> E["Typed domain values"]
    E --> F["Business transformations"]
    F --> G["Result"]
    G --> H["Serialize / I/O"]
```

Each step has a distinct responsibility:

| Step | Input | Output |
| --- | --- | --- |
| Parse | String or bytes | Untrusted data structure; may raise syntax error |
| Validate | `unknown` or dynamic data | Contract-compliant value or list of errors |
| Normalize | Values permitted to be transformed | Unified units, casing, types, and formatting |
| Transform | Validated domain model | Business outcome per defined rules |
| Serialize | Domain result | JSON or externally required format |
| I/O | Represented data | Persist, send, or display; may produce side effects |

You do not necessarily have to allocate a copy at every step. The goal is **clearly separating responsibilities and assumptions**. In hot paths, steps can be merged safely after measurement; beforehand, ensure contract verification is not lost.

## 8. End-to-End Example: From Dynamic JSON Tree to a Trusted Cart Model

We parse a JSON payload and convert it into an explicitly typed domain model. The following model is self-contained; assume orders always have at least one line item, prices/units are integer VND, and `quantity` is a positive integer.

### 8.1. Input Shape

```json
{
  "cartId": "C-102",
  "items": [
    {
      "sku": "A01",
      "quantity": 2,
      "unitPriceVnd": 12000
    },
    {
      "sku": "B02",
      "quantity": 1,
      "unitPriceVnd": 8000
    }
  ]
}
```

Expected total is:

\[
2 \times 12.000 + 1 \times 8.000 = 32.000\ \text{VND}
\]

This calculation is **before discounts, taxes, and shipping**. If business logic requires additional charges, expand the model and contract explicitly.

### 8.2. Domain Types and Error Structure

```ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Cart = Readonly<{
  cartId: string;
  items: ReadonlyArray<CartLine>;
}>;

type Issue = Readonly<{
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<Issue> }>;
```

Key characteristics:

- `CartLine` and `Cart` describe the **validated output** of the decoding step.
- `Result<T>` transparently expresses both outcomes: success or failure.
- `path` identifies the error location in the data tree.
- `readonly` fields prevent reassignment in type-checked TypeScript code; they do not deeply freeze data at runtime.

### 8.3. Runtime Validator

```ts
function isRecord(value: unknown):
  value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}

function parseCart(value: unknown): Result<Cart> {
  const issues: Issue[] = [];

  if (!isRecord(value)) {
    return {
      ok: false,
      issues: [{ path: "$", message: "Cần object" }]
    };
  }

  const cartId =
    typeof value.cartId === "string"
      ? value.cartId.trim()
      : "";

  if (cartId.length === 0) {
    issues.push({
      path: "$.cartId",
      message: "Cần chuỗi không rỗng"
    });
  }

  const rawItems = value.items;
  const items: CartLine[] = [];

  if (!Array.isArray(rawItems) || rawItems.length === 0) {
    issues.push({
      path: "$.items",
      message: "Cần mảng có ít nhất một phần tử"
    });
  } else {
    rawItems.forEach((rawItem: unknown, index: number) => {
      const path = "$.items[" + index + "]";

      if (!isRecord(rawItem)) {
        issues.push({
          path,
          message: "Cần object"
        });
        return;
      }

      const sku =
        typeof rawItem.sku === "string"
          ? rawItem.sku.trim()
          : "";

      const quantity =
        typeof rawItem.quantity === "number"
          ? rawItem.quantity
          : NaN;

      const unitPriceVnd =
        typeof rawItem.unitPriceVnd === "number"
          ? rawItem.unitPriceVnd
          : NaN;

      const skuValid = sku.length > 0;
      const quantityValid =
        Number.isSafeInteger(quantity) && quantity >= 1;
      const priceValid =
        Number.isSafeInteger(unitPriceVnd) && unitPriceVnd >= 0;

      if (!skuValid) {
        issues.push({
          path: path + ".sku",
          message: "Cần chuỗi không rỗng"
        });
      }
      if (!quantityValid) {
        issues.push({
          path: path + ".quantity",
          message: "Cần số nguyên an toàn từ 1 trở lên"
        });
      }
      if (!priceValid) {
        issues.push({
          path: path + ".unitPriceVnd",
          message: "Cần số nguyên an toàn không âm"
        });
      }

      if (skuValid && quantityValid && priceValid) {
        items.push({ sku, quantity, unitPriceVnd });
      }
    });
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { cartId, items }
  };
}
```

This is a **manual validation** example, not a production-complete schema validator. Specifically, it only inspects used fields; **unknown fields are ignored**. If an API enforces a strict contract, add policies to reject unknown fields, enforce string length limits, cap item counts, check characters, and validate ID/SKU rules. Checking whether an SKU actually exists also typically requires lookups or external reference data.

In environments with a well-maintained schema/decoder library, you can use those tools to avoid rewriting boilerplate rules. Either way, valid output must carry published invariants and clear error handling.

### 8.4. Separating Transformations from Untrusted Data

```ts
function totalCartVnd(cart: Cart): number {
  let total = 0;

  for (const item of cart.items) {
    const lineAmount =
      item.quantity * item.unitPriceVnd;
    const nextTotal = total + lineAmount;

    if (
      !Number.isSafeInteger(lineAmount) ||
      !Number.isSafeInteger(nextTotal)
    ) {
      throw new RangeError(
        "Tổng tiền vượt miền số nguyên an toàn"
      );
    }

    total = nextTotal;
  }

  return total;
}

const inputJson = JSON.stringify({
  cartId: "C-102",
  items: [
    { sku: "A01", quantity: 2, unitPriceVnd: 12000 },
    { sku: "B02", quantity: 1, unitPriceVnd: 8000 }
  ]
});

const parsed: unknown = JSON.parse(inputJson);
const decoded = parseCart(parsed);

if (decoded.ok) {
  console.log(totalCartVnd(decoded.value)); // 32000
} else {
  console.log(decoded.issues);
}
```

The `totalCartVnd` function:

- Accepts only data already satisfying the expected input contract.
- Reads no global variables and makes no external API calls.
- Does not mutate the cart.
- Checks safe-integer limits during arithmetic.
- Returns a result determined solely by its inputs and published rules.

This is an example of an **easily testable data transformation**. I/O, parsing errors, contract validation, and calculation are separated into distinct responsibilities.

### 8.5. Why Not Use Dynamic Maps Everywhere in the Program?

Suppose each line item is replaced with `Map<string, unknown>` holding everything:

```ts
const line = new Map<string, unknown>([
  ["sku", "A01"],
  ["quantity", 2],
  ["unitPriceVnd", 12000]
]);

const quantity = line.get("quantity");
// unknown
```

Every place wanting to multiply `quantity` by unit price must check types or risk bad casts. If that happens in dozens of places, contracts scatter and become brittle. By converting dynamic data into `CartLine` right at the boundary, type control is centralized once per input; the business core becomes simpler.

**That does not mean Map is bad.** Map remains completely sensible for lookups by `cartId`, storing extensible metadata, or counting by key; the problem is **letting uncontracted data flow throughout the entire system**.

## 9. Combining Map, List, and JSON Tree in One Design

A practical architecture might look like:

```mermaid
flowchart LR
    A["JSON payload"] --> B["Parse + validate"]
    B --> C["Cart: domain model"]
    C --> D["List of CartLine"]
    D --> E["Pure total calculation"]
    C --> F["Map cartId → Cart"]
    E --> G["Output JSON"]
    F --> H["Lookup by cartId"]
```

Each structure has a responsibility:

1. **JSON tree** is convenient at API, file, or message boundaries.
2. **List** holds ordered line items sharing the same structure.
3. **Map** indexes by key for fast lookup operations.
4. **Domain types** state the valid structure after validation.
5. **Transformations** compute new data without rediscovering types on every pass.

With millions of records and heavy scanning over numeric fields, a **computational representation** can be added after validation. Document conversion cost, creation timing, ownership, and synchronization with the domain model.

### 9.1. When Should a Region of Data Remain Flexible?

Not all information requires locking down the entire schema. For instance, an application lets plugins attach custom attributes to an order:

```ts
type PrimitiveJson = null | boolean | number | string;

type ExtensionData = Readonly<
  Record<string, PrimitiveJson>
>;

type CartWithExtensions = Readonly<{
  cartId: string;
  items: ReadonlyArray<CartLine>;
  extensions: ExtensionData;
}>;
```

Here `cartId` and `items` have a strict domain contract, while `extensions` is a bounded open zone: values may only be primitive JSON types. The system still needs key namespacing (e.g., `pluginName.settingName`), size quotas, and rules governing which plugin may write which keys. Open data does not mean permitting arbitrary content or unbounded size.

### 9.2. Maps for Dynamic Configuration Still Need Per-Key Schemas

A configuration object might contain:

```json
{
  "timeoutMs": 3000,
  "enableCache": true,
  "locale": "vi-VN"
}
```

The same object holds numbers, booleans, and strings. If stored in `Map<string, unknown>`, the decoder still needs to know:

- `timeoutMs` is an integer within allowed bounds.
- `enableCache` is a boolean.
- `locale` belongs to the supported language codes.

Thus, key flexibility **does not eliminate the need for a schema**; it moves schema enforcement to per-key rules or versioned configuration formats.

## 10. Recursive JSON Trees and Traversal Costs

When content has an arbitrary dynamic shape (such as a JSON viewer), it can be modeled with a recursive type:

```ts
type JsonValue =
  | null
  | boolean
  | number
  | string
  | JsonValue[]
  | { [key: string]: JsonValue };
```

This type describes the general data shape at the TypeScript level, yet **does not verify** that a value actually came from JSON or contains finite numbers. Manually constructed JavaScript objects can still contain circular references. Therefore, distinguish **values created by `JSON.parse`** from **JSON-like structures assembled arbitrarily in RAM**.

### 10.1. Tree Traversal Example

```ts
function countLeaves(value: JsonValue): number {
  if (
    value === null ||
    typeof value !== "object"
  ) {
    return 1;
  }

  if (Array.isArray(value)) {
    return value.reduce(
      (count, child) => count + countLeaves(child),
      0
    );
  }

  return Object.values(value).reduce(
    (count, child) => count + countLeaves(child),
    0
  );
}

const sample: JsonValue = {
  cartId: "C-102",
  items: [
    { sku: "A01", quantity: 2 },
    { sku: "B02", quantity: 1 }
  ]
};

console.log(countLeaves(sample)); // 5
```

This sample has five leaf values: `"C-102"`, `"A01"`, `2`, `"B02"`, and `1`.

Time complexity for traversing the entire tree is generally proportional to the number of visited nodes and edges, roughly `O(n)` for a tree without shared references. However, a recursive implementation consumes call stack proportional to depth: deeply nested trees can trigger stack overflow. When reading untrusted data, enforce **depth limits**, **node/byte limits**, and an appropriate traversal strategy.

If traversing in-memory data that may contain circular references, add cycle detection or forbid cycles upfront. Valid JSON text cannot represent cycles by itself, so that is a runtime object-layer concern.

### 10.2. Read a Field Repeatedly or Normalize Once?

Suppose a calculation needs `quantity` and `unitPriceVnd` across hundreds of thousands of elements. Two paths exist:

- **Dynamic reading:** on every iteration, look up fields in JSON objects and check types.
- **Normalize once:** validate once, convert to domain types or numeric arrays, then run a specialized loop.

Neither wins universally. If computing once over 10 elements, conversion overhead may not pay off. If scanning a large dataset 1,000 times, repeated checks or object lookups can matter. Measure on realistic workloads.

## 11. Flexibility and Performance: From Dynamic Objects to Data Layout

Map, List, and JSON tree are primarily **logical organization models**. Actual performance also depends on how the runtime stores data, access paths, and mutation frequency.

### 11.1. Cost Sources to Measure

| Cost Source | When Does It Matter? | Question to Ask |
| --- | --- | --- |
| Parse/serialize | Receiving/sending many large JSON payloads | Are we converting formats too many times? |
| Object and array allocations | Data with many nodes, strings, and properties | Can we batch or reuse buffers? |
| Dynamic key lookups | Repeatedly looking up properties or Map entries | Can frequently used fields be normalized? |
| Type checking | Every transformation re-validating data | Is the contract already checked at the boundary? |
| Memory access | Loops over millions of elements | Which fields are typically read together? |
| Layout conversion | Turning JSON/objects into typed arrays | Over how many passes is conversion cost amortized? |
| Writes/updates | Long-lived data, continuously mutating structures | Do secondary indexes/columns need syncing? |
| Concurrency | Multiple workers updating simultaneously | Do ownership and locks create contention? |

### 11.2. Array of Objects vs. Arrays of Fields

Consider a particle simulation updating positions:

```ts
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

const particles: Particle[] = [
  { x: 0, y: 0, vx: 1, vy: 2 },
  { x: 4, y: 5, vx: -1, vy: 1 }
];
```

Logically, this is a list of records. In JavaScript, do not assume objects sit contiguously like an array of C structs. For workloads primarily touching only `x` and `vx`, consider numeric arrays:

```ts
type ParticleColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function advanceX(
  state: ParticleColumns,
  deltaSeconds: number
): void {
  if (state.x.length !== state.vx.length) {
    throw new Error("Cột x và vx phải cùng độ dài");
  }

  for (let i = 0; i < state.x.length; i++) {
    state.x[i] += state.vx[i] * deltaSeconds;
  }
}
```

`Float32Array` represents 32-bit floats; it can round values relative to JavaScript `number`. In floating-point simulations, rounding error may be acceptable if specified. For VND currency or large integer IDs, **do not switch to `Float32Array` casually** due to precision loss risks.

The layout above is commonly called **Structure of Arrays (SoA)**. It helps the CPU read active fields sequentially, improving locality and enabling favorable conditions for some vectorization techniques. Yet **SoA does not automatically guarantee better speed**, because accessing a full particle, scattered updates, data conversion, and managing multiple arrays can increase overhead.

### 11.3. The Data Oriented Programming Approach

A useful separation:

- At **communication boundaries**, use JSON trees when data is hierarchical and needs multi-system compatibility.
- In the **business model**, use explicit types and invariants, defining where state mutation is allowed.
- In **hot processing paths**, consider data layouts aligned with measured access patterns, such as SoA or batch processing.
- At **conversion boundaries**, document costs, copy timing, and buffer ownership.

Do not force SoA, ECS, or SIMD merely because a system is "data-oriented." Any technique chosen should stem from data shape, volume, lifecycle, and measured performance targets.

## 12. How Do ECS, Batching, and SIMD Relate to Dynamic Representations?

### 12.1. ECS: Systems Need Stable Component Types

In Entity–Component–System:

- **Entity** is an identifier.
- **Component** holds data such as `Position`, `Velocity`, `Health`.
- **System** executes behavior over entities having matching components.

An ECS may store components in homogeneous datasets for fast scanning. If every component were simply a `Map<string, unknown>`, each system might have to check types and perform dynamic key lookups inside hot loops. That can undermine the benefits of homogeneous data structures.

However, configuration metadata or rarely accessed extensions can remain flexible. **You do not need every component to be dynamic or every component to be rigid**; place strict contracts on critical paths and bounded open areas for genuine extensibility needs.

### 12.2. Batch Processing

A large list of records sharing a schema fits batch processing well:

```text
JSON events
   │ parse + validate
   ▼
Valid List<Event>
   │ group by kind and into batches
   ▼
Specialized transformations
   │
   ▼
Results + per-item errors
```

Batching can reduce function-call overhead, I/O coordination, or format conversions. Yet increasing batch size can make early items wait longer and raise memory usage. Therefore, measure both **throughput** and **end-to-end latency**.

### 12.3. SIMD and Homogeneous Data

SIMD (*Single Instruction, Multiple Data*) lets a single instruction operate on multiple data elements. Contiguous numeric structures and operations with minimal cross-element dependencies generally provide better conditions for SIMD than a mixed-type JSON tree.

Even so, a typed array **does not prove** the compiler or engine emitted SIMD instructions. Inspect execution code and use an appropriate profiler. Also preserve numeric correctness, including floating-point rounding differences and tail elements when count is not divisible by vector width.

## 13. Type and Security Risks to Consider

Dynamic structures give systems flexibility, yet untrusted input can cause failures extending far beyond a type mismatch message.

### 13.1. Paths, Missing Fields, and `null`

The three payloads below **do not mean the same thing**:

```json
{}
```

```json
{"shipping": null}
```

```json
{"shipping": {"city": ""}}
```

- Missing `shipping`: the field was not provided or does not apply.
- `shipping=null`: the sender explicitly wrote a null value.
- `shipping.city=""`: the address structure is present, but the city name is an empty string.

The schema should specify which fields may be omitted, null, or empty; avoid careless `if (!value)` checks when `0` and `false` are valid values.

### 13.2. Unexpected Keys and Object Prototypes

Plain JavaScript objects have a prototype chain. When handling user-supplied keys—especially names like `__proto__`, `constructor`, or `prototype`—avoid unchecked merging or property assignment that could affect other objects.

`JSON.parse` by itself does not equate to prototype pollution. Risk typically emerges when a program **assigns, deep-merges, or interprets keys** from external data unsafely.

Appropriate safeguards:

- Use schemas to whitelist valid keys at critical boundaries.
- For dynamic key lookup tables, consider `Map` or prototype-less objects where suitable.
- Avoid deep-merging untrusted data into internal config objects without filtering.
- Use own-property checks such as `Object.hasOwn` where supported or `Object.prototype.hasOwnProperty.call`.
- Enforce limits on key counts, key lengths, and nesting depth.

### 13.3. Resource Limits When Processing JSON Trees

A document can be syntactically valid yet too large to process safely. For example:

- A List with tens of millions of elements.
- A JSON tree nested tens of thousands of levels deep.
- Millions of distinct keys, each a long string.
- Many individually valid records whose summed amount or quantity overflows representation bounds.

Enforce limits on **input bytes**, **node counts**, **depth**, **element counts**, **string lengths**, and processing time based on the application environment. If a parser reads the whole payload into RAM before checking, enforce size limits during ingestion, not only post-parse.

### 13.4. Do Not Validate Data Identically Everywhere

Multi-layer checks can be necessary, yet each layer should have clear responsibilities:

- **Input boundary:** check syntax, schema, size, and access permissions.
- **Business logic:** check rules that cannot be inferred from types alone, such as inventory levels or state-transition preconditions.
- **Storage boundary:** ensure integrity, unique keys, and transactions as needed.
- **Compute core:** clearly assume data is already valid; check only algorithm-related conditions such as arithmetic overflow.

If a totaling function repeats every JSON check on each call, it usually signals that data boundaries are poorly organized.

## 14. Schema Versioning as Data Evolves

For hierarchical data exchanged across services, structural evolution is normal. For example, version 1 uses:

```json
{
  "schemaVersion": 1,
  "cartId": "C-102",
  "items": [
    { "sku": "A01", "quantity": 2, "unitPriceVnd": 12000 }
  ]
}
```

A newer version adds a currency code:

```json
{
  "schemaVersion": 2,
  "cartId": "C-102",
  "currency": "VND",
  "items": [
    { "sku": "A01", "quantity": 2, "unitPriceMinor": 12000 }
  ]
}
```

Do not simply rename `unitPriceVnd` to `unitPriceMinor` without specifying:

- What is the `minor` unit for each currency?
- Is v1 data still accepted?
- If v1 omits `currency`, should it default to VND?
- Will v2 consumers handle non-VND currency values properly?
- If optional fields are added, how do older readers handle them?

One management strategy is decoding each input version and **migrating into a unified internal model**, so business transformations do not branch on every historical version.

```text
JSON v1 ─┐
         ├─ decoder + migration → CartDomain → processing functions
JSON v2 ─┘
```

This preserves flexibility at the communication layer without leaking schema history complexity throughout the application core.

## 15. Representation Decision Rules

When starting a feature, answer in order:

1. **What concept is being modeled?** A key-lookup collection, a sequence of elements, or a hierarchical document?
2. **Is the contract stable?** Which fields are mandatory, and which are genuinely extensible?
3. **Who supplies the data?** Data from networks, files, plugins, or users needs different validation than data produced by internal functions.
4. **What is the primary access pattern?** Key lookup, sequential scan, deep tree traversal, or batch computation?
5. **How many elements exist and how long do they live?** Parsing once and reusing differs from parsing once per request.
6. **Who can update it?** Are immutable snapshots, state synchronization, or append-only mechanics needed?
7. **What are the evaluation criteria?** Correctness first; then throughput, latency, memory, clarity, and maintenance cost.

### 15.1. Quick Selection Table

| Need | Suitable Starting Representation | What to Check |
| --- | --- | --- |
| Fast lookup by ID | `Map<ID, DomainType>` or appropriate index | Missing keys, uniqueness, update permissions |
| Preserving item entry order | `ReadonlyArray<CartLine>` | Duplicates, empty state, reordering |
| Exchanging orders over API | JSON tree with schema | Types, domains, versions, size |
| Storing plugin extension options | Type-bounded object/Map region | Write permissions, key namespaces, quotas |
| Processing millions of numbers | Typed arrays or columnar layout if measured worthwhile | Precision, conversion cost, memory |
| Many entities with components accessed by systems | Consider ECS | Query patterns, adding/removing components, overhead |
| Configuration with known key set | Explicit data type/schema | Default values, version compatibility |
| Arbitrary tree data needing a viewer | JSON tree with depth limits | Size, circular references in runtime objects |

## 16. Common Mistakes and Fixes

| Misconception | Consequence | Fix |
| --- | --- | --- |
| "Valid JSON means valid business data." | Missing fields, wrong units, or out-of-range values | Parse syntax, then validate contract |
| "TypeScript types suffice to protect APIs." | Runtime data can still be invalid | Use `unknown` at boundaries and decoders |
| "Map allows arbitrary keys so no schema is needed." | Uncontrolled unknown keys and wrong values | Specify key domains, value types, and update rules |
| "If a List has elements, index 0 is safe to access." | Fails on empty arrays | Check length or return optional result |
| "Nested JSON perfectly mirrors business relationships." | Duplicated data, hard-to-manage many-to-many links | Model reference keys and relationships explicitly |
| "All data should stay in dynamic Maps." | Type checks scattered everywhere, typos caught late | Convert to domain models after validation |
| "`Readonly` guarantees full runtime immutability." | Data still mutates via other references | Design ownership, copies/freezing when needed |
| "SoA, ECS, or SIMD is always faster." | Added complexity without guaranteed speedup | Use representative workloads and benchmarks |
| "Map is faster than object in all cases." | Unverified decisions | Measure actual operations and sizes |
| "Every JavaScript value serializes losslessly to JSON." | Drops `undefined`, Map entries, or numeric precision | Define explicit conversion rules |
| "A `null` field and a missing field are identical." | Wrong defaults or update rules applied | Publish semantics for null vs. optional |
| "One schema lasts forever." | Senders and receivers diverge over time | Version schemas and test migrations |

## 17. Practice Exercises

### Exercise 1 — Choosing Structures

A service has three needs:

- Look up login counts by `userId`.
- Store the ordered sequence of the 100 most recent activities.
- Receive over an API a user profile document containing an address and a list of interests.

Choose Map, List, or JSON tree for each need and explain why all three can be combined.

### Exercise 2 — Spotting Contract Errors

Given input:

```json
{
  "cartId": "C-103",
  "items": [
    { "sku": "A01", "quantity": "2", "unitPriceVnd": 12000 },
    { "sku": "", "quantity": 1, "unitPriceVnd": -3 }
  ]
}
```

Applying the validator from Section 8, which fields fail? Should `quantity` holding string `"2"` be implicitly coerced to a number?

### Exercise 3 — Purity and Ownership

Write a function that increments `quantity` of the second line item in a list without mutating the input list. State the condition when the list has fewer than two lines. If the list has two million lines and updates continuously, which extra costs would you measure before choosing an array-copying solution?

### Exercise 4 — JSON and Map

What strings does the following code output?

```ts
const index = new Map<string, number>([
  ["A01", 12000]
]);

console.log(JSON.stringify(index));
console.log(JSON.stringify(Object.fromEntries(index)));
```

Why? If Map keys are objects, what problem arises when converting to a JSON object?

### Exercise 5 — Design Evaluation

A system has a JSON tree of 1 million price-and-quantity records; each record is summed once and discarded. A proposal suggests creating three typed arrays for fast scanning. List at least five measurements or criteria to evaluate before choosing the conversion approach.

### Exercise 6 — Versioning

API v1 uses `unitPriceVnd`; API v2 uses `currency` and `unitPriceMinor`. Propose how to accept both versions without modifying every pricing calculation function. Point out which conditions must be clarified before allowing currency conversion.

<details>
<summary>Answer Hints</summary>

- **Exercise 1:** Map for per-`userId` login counts; List for the ordered 100 activities; JSON tree for the profile document over API. Validate data at boundaries, then use appropriate domain types.
- **Exercise 2:** `items[0].quantity` is a string, `items[1].sku` is empty, and `items[1].unitPriceVnd` is negative. The validator rejects all three errors; no implicit coercion.
- **Exercise 3:** Use `items.map((item, index) => index === 1 ? { ...item, quantity: item.quantity + 1 } : item)` after verifying a second line exists and the new quantity is valid. Measure allocations, copy time, GC, ownership, and update frequency.
- **Exercise 4:** `"{}"` and `'{"A01":12000}'` (the corresponding JSON strings). `Map` entries are not serialized directly by default. With object keys, converting to a string-keyed object can lose identity or cause key collisions; use an array of pairs with encoded identifiers if needed.
- **Exercise 5:** Measure parse/validate cost, conversion cost, core scan time, end-to-end time, peak memory, allocations/GC, numeric precision, type error risk, and maintenance complexity. A single scan may not amortize conversion cost.
- **Exercise 6:** Build separate decoders/migrations for v1 and v2 into a single internal model with explicit units, then share calculation functions. Define minor units, exchange rates if converting, rounding policies, supported currencies, and numeric bounds.

</details>

## 18. Summary and Key Terms

- **Map:** key–value mapping structure; flexible with keys yet still requires a contract.
- **List:** sequence of elements, suited when ordering and iteration are meaningful.
- **JSON tree:** object–array–value structure representing documents; does not inherently enforce business rules.
- **Static type:** type checked prior to execution within language/tooling scope.
- **Runtime validation:** checking structure and value domains while the program executes.
- **Schema:** contract for types, fields, value domains, relationships, and data versions.
- **Unknown:** TypeScript type representing an unknown value, forcing checks before use.
- **Tagged union:** set of variants sharing a type-discriminating field.
- **Normalization:** converting values into a unified representation per published rules.
- **Immutability:** not mutating created values; distinct from function purity and does not preclude mutable buffers.
- **Data layout:** how data resides in memory; affects locality and access costs.
- **AoS / SoA:** record-oriented vs. field-array layouts, beneficial depending on access patterns.
- **ECS:** separation of entity identifiers, component data, and processing systems.
- **Batch processing / SIMD:** processing in batches / one instruction over multiple elements, requiring specific data conditions and real benchmarks.
- **Boundary:** the perimeter where data crosses from untrusted sources into usable domain models.
- **Ownership:** responsibility for controlling mutation, sharing, and data lifecycles.

**Conclusion:** Map, List, and JSON tree provide flexible ways to organize data, yet that flexibility requires defining contracts, controlling types, and handling missing or invalid cases. In Data Oriented Programming, the balanced approach is validating at boundaries, converting data into clearly meaningful models, separating processing from storage structures where feasible, and optimizing memory layout only when workloads and real measurements show it is warranted.
