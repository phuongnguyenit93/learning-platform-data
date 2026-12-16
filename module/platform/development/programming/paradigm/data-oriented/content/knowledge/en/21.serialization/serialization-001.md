# Distinguishing In-Memory Models from Exchange Formats

> **Chapter:** Serialization  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Distinguishing data structures optimized for a running process from data contracts exchanged across processes, systems, languages, and software versions.

An ordering system may use a `Map` for product lookups, `BigInt` for exact monetary calculations, derived fields to avoid recomputation, and contiguous data buffers for batch processing. That is the **in-memory model**: it serves algorithms, indexing, ownership, cache locality, and lifecycle within a single application.

When sending an order over HTTP, placing a message on a queue, or storing a durable snapshot, we need an **exchange format** (*wire/exchange format*): the receiver must not depend on pointer addresses, Java object layout, JVM pointer width, or the bucket order of a `Map`. It needs to know the exact contract version, field names, data types, units, bounds, how to interpret absent fields, and compatibility rules.

The two representations are **related but not identical**:

```text
      Untrusted API / file / message
                   |
             [parse + validate]
                   v
            Exchange contract (DTO)
                   |
          [intentional conversion]
                   v
          In-RAM data model
       Map / ID index / objects / SoA
                   |
       [pure or batch computation]
                   v
            Domain result
                   |
        [project + validate + encode]
                   v
         JSON / binary / event / storage
```

This separation is a central theme of **Data-Oriented Programming (DOP)**: representing contracts explicitly, limiting mutable state, decoupling processing from models, and optimizing memory layout/scanning only where it genuinely pays off. This lesson uses TypeScript and Java to illustrate the path from business values to byte sequences, along with risks around versioning, arithmetic, time, security, ownership, and performance.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **object layout, runtime types, pointers, indexes, or caches** are not an exchange contract between systems.
2. Distinguish **domain model, storage/working model, DTO/schema, serialization format, and serialized bytes**.
3. Identify information that can be **lost or change meaning** when converting JavaScript/TypeScript, Java, or an object graph to JSON.
4. Design versioned DTOs with IDs, money, timestamps, element arrays, and validated invariants.
5. Build a `parse → validate → map → process → project → serialize` pipeline without mixing untrusted input with in-RAM state.
6. Distinguish a snapshot of **values**, a snapshot of **identity/object graph**, and accidental aliasing duplication/loss.
7. Handle money in integer minor units using integers or decimal strings without forcing `BigInt` into a JSON number.
8. Explain how schema evolution, unknown fields, defaults, optional fields, and null affect backward/forward compatibility.
9. Identify the responsibilities of **binary framing, endianness, alignment, compression, and size limits**.
10. Evaluate JSON, schema-based binary, and columnar exchange by workload rather than by claims that “format X is always fastest.”
11. Preserve consistency when serializing concurrently with mutation, ECS migration, or batch processing.
12. Test round-trips, version compatibility, determinism, and boundary error conditions.

## 2. Two Different Questions: “How Does the Program Process It?” and “How Does the Receiver Interpret It?”

An in-memory model typically answers:

- How much work does it take to look up an order by ID?
- In which chunk are entities with the same archetype placed?
- Which fields must sit close together so a system scans quickly?
- Who is allowed to mutate a `Map` or `Float32Array`?
- Is there a cached total price, status bitmap, or secondary index?
- Can buffers be reused across multiple frames?

An exchange contract answers:

- What does the `orderId` field mean, and within what scope is it unique?
- What **currency unit** does `unitPriceMinor` use, and is it represented as a number or a string?
- What time zone, precision, and formatting rules apply to timestamps?
- How must an older version handle new fields?
- How does `null` differ from an absent field?
- Does the byte sequence have a charset, byte order, length prefix, checksum, or signature?
- Which data must an untrusted receiver reject?

A sound design must answer **both sets of questions**, rather than arbitrarily forcing one data structure to stand in for both.

### 2.1. An In-Memory Model Is Not Synonymous with One Specific Class Style

An in-memory model can be:

- An object graph / class instances.
- A `Map`, `Set`, hash table, index, and cache.
- Immutable records/values.
- Mutable arrays owned by a single phase.
- SoA (columnar arrays), sparse sets, ECS archetypes/chunks.
- Off-heap buffers with their own lifetime.

An exchange model is likewise not limited to JSON: it can be CSV, schema-based binary, row messages, columnar batches, event logs, or a custom-designed binary format.

## 3. Four Representation Layers to Name Correctly

| Layer | Example | Primary Purpose | Runtime-Dependent? |
| --- | --- | --- | --- |
| **Domain value** | Order with ID, line list, money, timestamp | Business constraints | Can be independent, though needs concrete encoding |
| **In-memory layout** | `Map<sku,Line>`, object graph, SoA, typed arrays | Lookup/computation/locality | Usually yes |
| **DTO/schema** | `OrderWireV1{schemaVersion,orderId,...}` | Published data meaning and structure | Should not depend on heap layout |
| **Encoded representation** | UTF-8 JSON, binary frame, columnar file | Bytes for transmission/storage | Must be explicitly defined |

Example of two programs sharing the same DTO while having completely different internals:

```text
Producer (Java):
  HashMap<String, Line>
  BigInteger
  Instant
        |
        | explicit DTO mapping
        v
JSON UTF-8: {"schemaVersion":1, ...}
        |
        | validate + decode
        v
Consumer (TypeScript):
  Map<string, Line>
  bigint
  epochMilliseconds
```

The consumer does not need to know whether Java uses an 8-, 12-, or 16-byte HotSpot object header, or where TypeScript allocates its `Map`.

## 4. “Serializing an Object” Does Not Mean Copying Raw Memory

An object in RAM may contain:

```text
Order object:
  id: reference → String
  items: reference → Map implementation
  cacheTotal: bigint / wrapper / derived state
  dbConnection: resource handle
  listener: function/callback
  parent: reference → another object
```

A raw slice of bytes copied from the heap **is not a safe exchange format** because it can contain:

- Addresses/pointers valid only within the current process.
- Runtime, class layout, and GC metadata.
- Padding bytes or values without public meaning.
- Resource handles that have no validity on the receiving machine.
- Cyclic references, object identity, and sharing that are difficult to describe with flat records alone.
- Internal/sensitive data that must never leave the process.

An exchange format must **specify which values are emitted** and how **semantics** are reconstructed on the receiving end. This remains true even when both applications are written in Java.

### 4.1. Zero-Copy Does Not Mean Sending an Object’s Pointer to Another Machine

“Zero-copy” typically refers to avoiding one or more buffer copies along a controlled data path. It can apply within the same host/process, memory mapping, packet handling, or binary data regions with an explicit contract.

You must not assume a Java reference, a `Float32Array` address, or a C++ pointer can be serialized and dereferenced as a pointer on another machine. Across processes, endianness, alignment, lifetime, and authorization still must be defined.

## 5. JSON Is a Data Format, Not a Full Snapshot of JavaScript

Consider:

```typescript
const object = {
  id: "ORD-A104",
  quantity: 3,
  totalMinor: 12500n,
  placedAt: new Date("2026-12-13T08:00:00.000Z"),
  index: new Map([["SKU-01", 0]]),
};
```

You cannot treat `JSON.stringify(object)` as a faithful preservation of those runtime types:

- `bigint` is not supported directly by `JSON.stringify`; by default it throws an error when encountering a BigInt value to serialize.
- `Date` has a `toJSON`/`toISOString` mechanism, so it usually turns into a **timestamp string**, no longer a `Date` instance.
- `Map` does not automatically become a list of key/value entries in the `Map` sense; a plain `Map` may stringify to `{}`.
- Functions, `undefined`, symbols, circular references, and certain numeric values have special handling.

### 5.1. Several Misleading Conversions

```typescript
JSON.stringify({ a: undefined }); // "{}"
JSON.stringify([undefined]);       // "[null]"
JSON.stringify({ n: NaN });        // '{"n":null}'
JSON.stringify({ n: Infinity });   // '{"n":null}'
JSON.stringify({ n: -0 });         // '{"n":0}'
JSON.stringify(new Map([["x", 1]])); // "{}"

JSON.stringify({ n: 1n });
// TypeError under standard BigInt handling.
```

**Consequence:** A wire schema must clearly define the set of representable values and conversion rules. Do not try to “serialize the domain object as-is” and assume the receiver can recover every internal property.

### 5.2. JSON Numbers and JavaScript Precision Limits

JSON syntax permits large decimal numbers. However, after `JSON.parse`, JavaScript uses `Number` for JSON numbers, so integers exceeding the precision range of `Number.MAX_SAFE_INTEGER` can be rounded.

```typescript
const obj = JSON.parse('{"id":9007199254740993}');
console.log(obj.id === 9007199254740992); // true
```

When an ID or monetary amount must preserve large integer values **without losing bits**, use a decimal string per contract, or a binary integer encoding fully supported at both ends. Do not wait until after `JSON.parse` to try recovering lost digits.

## 6. Choosing a Running Example: An Order with Exact IDs and Money

We need to transmit an order having:

- A stable domain-level ID.
- An order placement timestamp in UTC.
- A currency code belonging to an allowed set.
- Line items, with each SKU appearing exactly once in this illustrative model.
- A positive integer quantity.
- An integer unit price in **minor units** of the contract-defined currency.
- A total amount as **derived data**, recomputable from the line items.

In RAM, to serve fast lookups:

```typescript
type Currency = "VND" | "USD";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: bigint;
}>;

type DomainOrder = Readonly<{
  id: string;
  placedAtEpochMs: number;
  currency: Currency;
  lines: ReadonlyMap<string, OrderLine>;
  totalMinor: bigint;
}>;
```

`ReadonlyMap` gives callers a read-only API at the TypeScript level. However, it **does not make the runtime Map deeply immutable**: if an alias to the underlying Map still exists, another part of the code can mutate it. The module must retain ownership, avoid exposing arbitrary mutable references, and publish only finalized snapshots at the boundary.

### 6.1. Why Use a `Map` in RAM?

`Map<sku,Line>` helps:

- Look up by SKU.
- Guarantee that one SKU key has a single authoritative record.
- Update/check by ID with a suitable structure.
- Easily build secondary indexes or total caches.

However, **Map iteration order and hash bucket layout are not part of the wire contract** for this order. The receiver does not have to use a Map; it may use an array, database rows, or an ECS-like table.

### 6.2. Why Use `bigint` for Money?

A monetary total can exceed the integer precision of `Number`. `bigint` preserves exact integer arithmetic within allocated memory limits. However:

- `bigint` is not safely supported as a JSON number across all consumers.
- Currency units must be explicit: **minor units** do not automatically mean “cents” for every currency.
- Domain bounds and rounding rules remain a separate contract.
- Never use floating-point arithmetic to compute money and then confidently convert to bigint after digits have already been lost.

## 7. Exchange DTO Version 1

We choose **a dedicated wire model**:

```typescript
type OrderLineWireV1 = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: string;
}>;

type OrderWireV1 = Readonly<{
  schemaVersion: 1;
  orderId: string;
  placedAt: string;
  currency: "VND" | "USD";
  items: readonly OrderLineWireV1[];
}>;
```

Example JSON message:

```json
{
  "schemaVersion": 1,
  "orderId": "ORD-A10456",
  "placedAt": "2026-12-13T08:00:00.000Z",
  "currency": "VND",
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": 2,
      "unitPriceMinor": "120000"
    },
    {
      "sku": "PEN-02",
      "quantity": 3,
      "unitPriceMinor": "7500"
    }
  ]
}
```

The `unitPriceMinor` field is a string, such as `"120000"`, so the receiver can parse it into an appropriately wide integer without precision loss from JSON numbers.

### 7.1. Field Set and Meaning Are Decided at the Boundary

| Wire field | Meaning/unit | In RAM | Why separate? |
| --- | --- | --- | --- |
| `schemaVersion` | Schema version = 1 | Not needed on every domain object | Routing/migration |
| `orderId` | Business key | `id: string` | Avoids exposing memory address/row |
| `placedAt` | Normalized UTC timestamp string | `placedAtEpochMs: number` | Normalizes representation |
| `currency` | Currency code in domain set | Enum/union | Contract validation |
| `items[]` | List of lines | `Map<sku,Line>` | Exchange array independent of index structure |
| `quantity` | Positive integer | Safe `number` | Catches fractional values |
| `unitPriceMinor` | Positive integer decimal string | `bigint` | Avoids precision loss |

**Total amount** is omitted from wire model V1 to reduce the risk of two sources of truth. The receiver can compute `sum(quantity * unitPriceMinor)` after validation. If an API requires a server-committed total, add the field with explicit matching rules and versioning/compatibility, rather than treating an in-RAM cache as naturally authoritative data.

### 7.2. Do Not Implicitly Assume One Universal Scale for All Currencies

The VND and USD example only shows currency codes; this small table **does not define unit conversion**. Real financial systems must define currency metadata, minor-unit exponents, rounding, maximum amounts, and versions of the corresponding rules. A contract may choose to store integers in domain-specified base units and ensure different units are never mixed.

## 8. A Parser Is Not a Validator

An HTTP input can be valid JSON syntax:

```json
{
  "schemaVersion": 1,
  "orderId": "ORD-A10456",
  "placedAt": "2026-12-13T08:00:00.000Z",
  "currency": "VND",
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": -3,
      "unitPriceMinor": "free"
    }
  ]
}
```

`JSON.parse` can produce a JavaScript object, yet `quantity=-3` and `unitPriceMinor="free"` **violate the business contract**.

Separate at least three steps:

1. **Syntax decode:** do the input bytes/string form valid JSON syntax?
2. **Structural and domain validation:** are required fields present, types correct, bounds respected, SKUs unique, and timestamps valid?
3. **Map to domain:** convert decimal strings to `bigint`, ISO timestamps to epoch, arrays to Map, and compute totals.

Do not use `as OrderWireV1` as a runtime check:

```typescript
const unsafe = JSON.parse(text) as OrderWireV1;
// "as" only asserts to the compiler; it does not validate input.
```

### 8.1. Errors Should Indicate the Field Path

Instead of `"Invalid order"`, report:

```text
items[0].quantity: must be a safe positive integer
items[0].unitPriceMinor: must be a positive integer decimal string
```

A service may aggregate multiple errors or fail-fast depending on the contract, but it must **limit exposed information** and error count so untrusted data cannot bloat the response payload.

## 9. Implementing a Contract-Enforcing Validator in TypeScript

The code snippets from Section 9 through Section 12 form **one unified example**. They reuse the previously defined `Currency`, `OrderLine`, `DomainOrder`, and `OrderWireV1` types.

### 9.1. Primitive Validation Functions

```typescript
function fail(path: string, reason: string): never {
  throw new Error(path + ": " + reason);
}

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function onlyKeys(
  obj: Record<string, unknown>,
  allowed: readonly string[],
  path: string
): void {
  const known = new Set(allowed);

  for (const key of Object.keys(obj)) {
    if (!known.has(key)) {
      fail(path + "." + key, "unsupported field");
    }
  }
}

function requireString(
  value: unknown,
  path: string
): string {
  if (typeof value !== "string") {
    fail(path, "must be a string");
  }
  return value;
}

function requireQuantity(
  value: unknown,
  path: string
): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 1 ||
    value > 1_000_000
  ) {
    fail(path, "must be an integer in [1,1000000]");
  }
  return value;
}

const ORDER_ID = /^ORD-[A-Z0-9]{6,24}$/;
const SKU = /^[A-Z0-9][A-Z0-9_-]{1,31}$/;
const POSITIVE_DECIMAL = /^[1-9][0-9]*$/;

function requirePositiveMinor(
  value: unknown,
  path: string
): bigint {
  const text = requireString(value, path);

  if (
    text.length > 30 ||
    !POSITIVE_DECIMAL.test(text)
  ) {
    fail(
      path,
      "must be a positive integer string without leading zeros"
    );
  }

  const amount = BigInt(text);
  const MAX_UNIT_PRICE = 1_000_000_000_000_000_000n;

  if (amount > MAX_UNIT_PRICE) {
    fail(path, "unit price exceeds contract limit");
  }

  return amount;
}

function requireEpochMs(
  value: unknown,
  path: string
): number {
  const text = requireString(value, path);

  // Example accepts exact ISO UTC with 3 millisecond digits.
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(text)) {
    fail(path, "must follow YYYY-MM-DDTHH:mm:ss.sssZ");
  }

  const ms = Date.parse(text);
  if (
    !Number.isFinite(ms) ||
    new Date(ms).toISOString() !== text
  ) {
    fail(path, "invalid or non-canonical date/time");
  }
  return ms;
}
```

This is an **illustrative** rule set for the lesson's schema. In production, ID domains, payload sizes, currencies, timestamps, and unknown-field tolerance must come from business specifications.

### 9.2. Limits the Validator Must Be Responsible For

- A date-time regex is not enough to catch dates like “February 30”; parsing + canonical comparison catches invalid representations returned by the runtime.
- `Date.parse`/`toISOString` in the example uses a **canonical UTC three-millisecond-digit** contract, which does not mean supporting all ISO 8601 variants or leap seconds.
- Decimal string length limits must be checked **before `BigInt(...)`** to reduce computation risk on huge inputs.
- `Number.isSafeInteger` is appropriate when `quantity` is transmitted as a JSON number; money stays a string.
- `Object.keys` and `Set` here check fields; the application still needs a request size limit **before `JSON.parse`** to reject oversized payloads.
- These helpers do not authenticate or authorize access to the order ID. That belongs to a separate responsibility boundary.

## 10. Decoding DTOs into an In-RAM Model

### 10.1. Validation, Normalization, and Indexing

```typescript
function decodeOrderWire(value: unknown): DomainOrder {
  if (!isRecord(value)) {
    fail("$", "must be an object");
  }

  onlyKeys(
    value,
    ["schemaVersion", "orderId", "placedAt", "currency", "items"],
    "$"
  );

  if (value.schemaVersion !== 1) {
    fail("$.schemaVersion", "only schemaVersion=1 is supported");
  }

  const id = requireString(value.orderId, "$.orderId");
  if (!ORDER_ID.test(id)) {
    fail("$.orderId", "invalid order ID format");
  }

  const placedAtEpochMs = requireEpochMs(
    value.placedAt,
    "$.placedAt"
  );

  if (
    value.currency !== "VND" &&
    value.currency !== "USD"
  ) {
    fail("$.currency", "unsupported currency code");
  }

  if (
    !Array.isArray(value.items) ||
    value.items.length < 1 ||
    value.items.length > 10_000
  ) {
    fail("$.items", "must be an array of 1..10000 lines");
  }

  const lines = new Map<string, OrderLine>();
  const MAX_TOTAL = 1_000_000_000_000_000_000_000n;
  let totalMinor = 0n;

  for (let i = 0; i < value.items.length; i++) {
    const path = "$.items[" + i + "]";
    const item: unknown = value.items[i];

    if (!isRecord(item)) {
      fail(path, "must be an object");
    }

    onlyKeys(
      item,
      ["sku", "quantity", "unitPriceMinor"],
      path
    );

    const sku = requireString(item.sku, path + ".sku");
    if (!SKU.test(sku)) {
      fail(path + ".sku", "invalid SKU");
    }

    if (lines.has(sku)) {
      fail(path + ".sku", "duplicate SKU");
    }

    const quantity = requireQuantity(
      item.quantity,
      path + ".quantity"
    );

    const unitPriceMinor = requirePositiveMinor(
      item.unitPriceMinor,
      path + ".unitPriceMinor"
    );

    totalMinor += BigInt(quantity) * unitPriceMinor;
    if (totalMinor > MAX_TOTAL) {
      fail(path, "order total exceeds limit");
    }

    lines.set(
      sku,
      Object.freeze({ sku, quantity, unitPriceMinor })
    );
  }

  return Object.freeze({
    id,
    placedAtEpochMs,
    currency: value.currency,
    lines,
    totalMinor,
  });
}
```

The output is a **domain model suited for computation**:

- `lines` is a `Map` for SKU lookup.
- `totalMinor` is a derived value usable in subsequent phases.
- `placedAtEpochMs` is a validated integer UTC millisecond timestamp.
- Each line is a shallow-frozen data object.

**Important limitation:** `Object.freeze(order)` does not freeze the contents of `Map`. If an external component obtains the backing Map and calls `set`, `totalMinor` can become stale. In production, hide the Map inside a module, expose a read-only API that grants no mutable aliases, clone at the boundary, or recompute totals/enforce exclusive ownership. Domain consistency cannot rely solely on a type annotation.

### 10.2. Handling Untrusted JSON Strings

```typescript
function parseOrderJson(
  text: string
): DomainOrder {
  // Illustrative character limit; byte limits must be checked before UTF-8 decode.
  if (text.length > 2_000_000) {
    fail("$", "payload exceeds limit");
  }

  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    fail("$", "invalid JSON syntax");
  }

  return decodeOrderWire(value);
}
```

`JSON.parse` may accept objects with duplicate key names and keep only one value depending on parser behavior. If a protocol signs/hashes payloads or needs to reject **duplicate JSON property names**, a parser/validation layer supporting that policy is required; the parsed object generally does not reveal which keys appeared multiple times.

**Never treat successful parsing as authorization.** The caller must still be permitted to read/write the corresponding order, and all metadata must be verified against tenant/account boundaries.

## 11. Encoding Domain to DTO Without Serializing the Map Directly

The reverse path is an **intentional projection**. We determine which fields are emitted, normalize line ordering, convert `bigint` to a decimal string, convert time to ISO UTC, and validate domain state before publishing.

```typescript
function projectOrderWire(order: DomainOrder): OrderWireV1 {
  const items: OrderLineWireV1[] = [];

  // Map order must not be used as an exchange contract.
  const sorted = [...order.lines.entries()].sort(
    ([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)
  );

  for (const [key, line] of sorted) {
    if (key !== line.sku) {
      fail("$.items", "SKU index and line data mismatch");
    }

    items.push({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceMinor: line.unitPriceMinor.toString(10),
    });
  }

  const dto: OrderWireV1 = {
    schemaVersion: 1,
    orderId: order.id,
    placedAt: new Date(order.placedAtEpochMs).toISOString(),
    currency: order.currency,
    items,
  };

  // Re-validate when receiving DomainOrder from callers/potentially mutable sources.
  const checked = decodeOrderWire(dto);
  if (checked.totalMinor !== order.totalMinor) {
    fail("$", "totalMinor cache does not match line data");
  }

  return dto;
}

function encodeOrderJson(order: DomainOrder): string {
  return JSON.stringify(projectOrderWire(order));
}
```

This produces a **JSON format consistent with schema V1 and SKU-ordered lines**, though it is **not yet a cross-language standard canonical JSON for digital signatures**. If digital signatures or content hashing are used, an official canonicalization specification is required covering number/string representation, Unicode normalization, key ordering, duplicate keys, whitespace, and encoding.

### 11.1. Why Sort Line Items?

In this example, `items` is a set of lines keyed by SKU, so **order carries no business meaning**. Sorting ensures two Maps containing the same data inserted in different orders yield the same `items` order.

If the domain requires **preserving line order as displayed on an invoice**, do not sort arbitrarily. In that case the wire schema must carry `position`/`lineId` or store an ordered array and clarify whether duplicate SKUs are allowed.

### 11.2. Output Should Be a Controlled Projection

Do not include in the DTO:

- Internal caches, index tables, or memory paths.
- Tokens, connection handles, internal service addresses.
- Unverified total values.
- Debug fields or secrets outside the public contract.

An API should use an **allowlist of published fields**, rather than copying an entire object and deleting a few secrets.

## 12. Round-Trip and Invariant Testing

For a valid domain value, we want:

\[
\operatorname{decode}(
  \operatorname{encode}(D)
)
\approx D,
\]

where \(\approx\) denotes **value and business-contract equivalence**, not necessarily identical object identity, reference equality, internal Map order, or byte representation.

### 12.1. Testing an Order

```typescript
import { strict as assert } from "node:assert";

const input = JSON.stringify({
  schemaVersion: 1,
  orderId: "ORD-A10456",
  placedAt: "2026-12-13T08:00:00.000Z",
  currency: "VND",
  items: [
    { sku: "PEN-02", quantity: 3, unitPriceMinor: "7500" },
    { sku: "BOOK-01", quantity: 2, unitPriceMinor: "120000" },
  ],
});

const domain = parseOrderJson(input);

assert.equal(domain.id, "ORD-A10456");
assert.equal(domain.totalMinor, 262500n);
assert.equal(domain.lines.get("BOOK-01")?.quantity, 2);

const wireJson = encodeOrderJson(domain);
const wireObject = JSON.parse(wireJson) as unknown;
const reconstructed = decodeOrderWire(wireObject);

assert.equal(reconstructed.id, domain.id);
assert.equal(
  reconstructed.placedAtEpochMs,
  domain.placedAtEpochMs
);
assert.equal(reconstructed.totalMinor, 262500n);
assert.equal(reconstructed.lines.size, 2);

const dto = projectOrderWire(domain);
assert.deepEqual(
  dto.items.map(item => item.sku),
  ["BOOK-01", "PEN-02"]
);
```

The total is \(2\times120000 + 3\times7500=262500\) minor units per contract.

### 12.2. Testing Invalid Inputs

```typescript
const base = {
  schemaVersion: 1,
  orderId: "ORD-A10456",
  placedAt: "2026-12-13T08:00:00.000Z",
  currency: "VND",
  items: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinor: "100" },
  ],
};

assert.throws(() => decodeOrderWire({
  ...base,
  items: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinor: "100" },
    { sku: "BOOK-01", quantity: 2, unitPriceMinor: "200" },
  ],
}), /duplicate SKU/);

assert.throws(() => decodeOrderWire({
  ...base,
  items: [
    { sku: "BOOK-01", quantity: 1.5, unitPriceMinor: "100" },
  ],
}), /quantity/);

assert.throws(() => decodeOrderWire({
  ...base,
  items: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinor: "01" },
  ],
}), /unitPriceMinor/);

assert.throws(() => decodeOrderWire({
  ...base,
  placedAt: "2026-02-30T08:00:00.000Z",
}), /placedAt/);

assert.throws(() => decodeOrderWire({
  ...base,
  schemaVersion: 2,
}), /schemaVersion/);
```

These tests use the same helpers from Sections 9–11. They verify numeric syntax, timestamp formatting, schema version, and uniqueness, rather than merely asserting that `JSON.parse` does not throw.

### 12.3. Equivalence Does Not Mean Preserving Identity

`domain.lines !== reconstructed.lines` by in-RAM object identity is normal: the decoder built a new Map. If you need to preserve links to a live object, use **IDs and a domain resolution mechanism**—do not expect deserialization to make references point back to a previous instance.

## 13. Identity, Sharing, and Reference Cycles

In memory:

```text
Customer C
  ├── orderA.customer ──→ C
  └── orderB.customer ──→ C

Order A.parent ──→ Order B
Order B.parent ──→ Order A
```

This is an object graph with **sharing** and potentially **cycles**. A plain JSON tree does not directly represent reference identity. `JSON.stringify` on a cyclic object graph usually throws an error; manually iterating to inline data can loop infinitely or duplicate shared objects.

### 13.1. Using Entity Tables and ID References

Instead of copying the full Customer into every Order:

```json
{
  "schemaVersion": 1,
  "customers": [
    { "customerId": "CUS-42", "displayName": "Lan" }
  ],
  "orders": [
    { "orderId": "ORD-A10456", "customerId": "CUS-42" },
    { "orderId": "ORD-B10457", "customerId": "CUS-42" }
  ]
}
```

The receiver:

1. Validates ID uniqueness.
2. Builds entity tables by ID.
3. Validates foreign keys/reference targets.
4. Reconstructs the graph if actually needed; or keeps IDs directly to avoid duplicating objects.
5. Defines policy when a reference points to a nonexistent entity.

**IDs have lifetime and scope**: durable business IDs differ from ECS `chunk,row` coordinates or process-local pointers. DOP often separates identity from storage location to allow free compaction, swap-and-pop, and layout changes.

### 13.2. Do Not Accidentally Duplicate Identity During Snapshots

If two fields point to the same mutable object in RAM, serializing both as two independent JSON objects and decoding creates two copies, so updates through one are no longer visible through the other. That is acceptable when the contract only requires values, but **wrong when the contract requires identity sharing**. When needed, encode graph identity via IDs instead of relying on reference aliasing.

## 14. Optional, Null, and Missing Are Different States

Consider three JSON objects:

```json
{}
```

```json
{"nickname": null}
```

```json
{"nickname": ""}
```

The three cases can carry three distinct meanings:

- **Missing:** the sender did not provide a value, or an older version did not yet have the field.
- **Explicit null:** the sender actively expressed “no value” or “clear/delete” depending on the API.
- **Empty string:** the sender provided an empty string.

### 14.1. Patch Differs from Snapshot

In a **snapshot**, missing may mean “field not in schema/use default,” whereas `null` is a meaningful value.

In a **partial update/PATCH**, it is usually necessary to clarify:

```text
Field absent → keep current value
Field null   → request clearing value (if allowed)
Field ""     → set empty value (if valid)
```

This is a contract **defined by the API**, not an imposed JSON rule. You cannot automatically treat `null` as delete across every endpoint.

### 14.2. TypeScript Optional Does Not Validate Runtime Input

```typescript
type ProfilePatch = {
  nickname?: string | null;
};
```

This type expresses intent at compile time; JSON received over the network still must be validated using `Object.hasOwn(...)` or an appropriate presence check when distinguishing missing from an existing property with value `undefined`.

Avoid checks like `if (input.nickname)` when distinguishing `""`, `null`, and missing, because truthiness collapses all three.

## 15. Schema Evolution: Compatibility Is a Property of a Producer/Consumer Pair

Suppose V1 has:

```json
{"schemaVersion":1,"orderId":"ORD-A10456","items":[]}
```

Later, producer V2 adds the `salesChannel` field. You cannot simply declare “adding a field is always backward compatible.” It depends on the V1 consumer:

- A V1 consumer that **ignores unknown fields** may continue parsing some V2 messages if old fields keep their meaning.
- A V1 consumer that **rejects unknown fields** will error on V2.
- If the new field alters the semantics of money/units or old fields, ignoring the field can be **business-incorrect** even if parsing succeeds.

### 15.1. A Version Compatibility Matrix

| Producer | Consumer | Compatibility | Condition |
| --- | --- | --- | --- |
| V1 | V1 | Possible | V1 contract satisfied |
| V2 adds optional field | V1 tolerant | Possible | V1 does not need to understand new field to preserve meaning |
| V2 adds optional field | V1 strict | May fail | V1 rejects unknown fields |
| V1 | V2 | Possible | V2 has valid default for new field |
| V2 changes old field type/unit | V1 | Dangerous | Needs explicit version or migration |
| V2 removes required field | V1 | Usually incompatible | V1 needs that field to validate |

### 15.2. Strict or Tolerant?

The `decodeOrderWire` example is intentionally **strict** for schema V1: it rejects unknown keys. The advantage is catching unexpected data, preventing silent drops of important fields, and supporting a fixed contract. The trade-off is that a producer bumping versions cannot arbitrarily add fields and expect V1 to read them.

A system using a schema registry or binary format with unknown-field preservation rules may choose another policy. **No single policy fits every API**; it must be decided upfront in the contract and tested across actually supported version pairs.

## 16. Distinguishing Schema Changes from Implementation Changes

Examples:

- The consumer switches `Map<sku,Line>` to an array sorted by SKU for fast scanning.
- The producer moves from Java class instances to SoA for batch processing.
- An ECS engine moves entities across archetypes/chunks.
- The JVM JIT changes object headers/field layout.
- The database changes indexes or caching strategy.

Such changes may **require no wire schema change** if published values and semantics remain unchanged.

Conversely, changing:

- `unitPriceMinor` from integer minor units to currency strings like `"120.00"`;
- `placedAt` from UTC to local time without an offset;
- `quantity` from item count to case/pack count;
- `orderId` from a business ID to an internal dense row index;

changes data meaning and requires schema evolution and proper migration **even if the Java class or DTO type keeps the same name**.

### 16.1. Do Not Use JVM Configuration as a Published Data Version

Compressed oops, HotSpot object alignment, or AoS/SoA are runtime/implementation details. A JSON receiver does not need to know and must not depend on them.

If using a binary format tightly coupled to in-memory layout, that format itself must define its own schema/version, endianness/alignment, and compatibility rules; simply writing “use the same JDK” is not enough.

## 17. Practical Versioning: Envelopes, Compatibility, and Migration

An envelope may look like:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "EVT-A001",
  "occurredAt": "2026-12-13T08:00:01.000Z",
  "payload": {
    "orderId": "ORD-A10456",
    "currency": "VND",
    "items": [
      {"sku": "BOOK-01", "quantity": 2, "unitPriceMinor": "120000"}
    ]
  }
}
```

This is an **event** with its own occurrence timestamp, not necessarily a current-state snapshot. Two identical order payloads in two events with different IDs do not automatically mean the same event.

A versioned pipeline might look like:

```mermaid
flowchart TD
    A["Bytes received from network/log"] --> B["Framing + syntax decode"]
    B --> C["Size limits and envelope checks"]
    C --> D{"eventType + schemaVersion?"}
    D -->|V1| E["Validate V1 schema"]
    D -->|V2| F["Validate V2 schema"]
    D -->|Unsupported| X["Reject/quarantine, do not guess"]
    E --> G["Upcast/migrate to current domain contract"]
    F --> G
    G --> H["Apply invariants, authorization, idempotency"]
    H --> I["Domain operation / event projection"]
```

### 17.1. Upcasting Must Not Fabricate Historical Data

If schema V2 adds a field **required for business computation**, historical V1 data does not automatically contain that value. You need:

- A default **accepted by the domain and proven safe**.
- Lookup from an authoritative historical source with reproducible rules.
- Marking as `unknown`/unprocessable, or a migration workflow.
- A separate operation version if data meaning changed.

Do not default to `0`, `false`, or `""` just to stop the V2 parser from throwing errors.

### 17.2. Event Ordering and Idempotency

When replaying events, **order** can matter:

```text
OrderPlaced
OrderPaid
OrderCancelled
```

Sorting all events by type for batch processing can invert state semantics. An event ID/idempotency key helps detect duplicate processing per contract, but does not solve all **ordering** or cross-aggregate transaction issues.

DOP separates clearly: **wire messages are data**, while **replay/permission/ordering logic** consists of domain transformations and policies.

## 18. Exchange Formats Have Two Layers: Schema and Byte Encoding

Even when two systems agree on `orderId`, `placedAt`, and `unitPriceMinor`, they still must agree on **how to encode them into bytes**.

For example, a JSON document may be UTF-8 encoded; a binary protocol writes integers in a specified byte order; a message over TCP may also require a length prefix or framing.

Distinguish:

1. **Logical schema:** field names/IDs, logical types, units, defaults, nullability, uniqueness, cross-field relationships.
2. **Encoding:** UTF-8 JSON, tagged binary fields, fixed-layout records, columnar pages, etc.
3. **Framing:** how the receiver knows where one message ends.
4. **Transport/storage:** HTTP, queue, socket stream, file, database.
5. **Protocol semantics:** retries, message ordering, idempotency, authorization, and commit timing.

### 18.1. JSON Does Not Eliminate Byte-Level Questions

Even when data is JSON, you must clarify:

- Is the encoding UTF-8 or another charset?
- Are there size and nesting depth limits?
- What Unicode normalization form is permitted for strings if the system compares keys by bytes?
- Are duplicate property names in a JSON object accepted or rejected?
- Are numbers parsed as decimal, int64, or IEEE-754 double?
- Do timestamp strings require an offset/UTC?
- Are unknown fields permitted?
- Is the message compressed, signed, or wrapped in an envelope?

**Valid JSON syntax does not mean valid schema, domain, or operational safety.**

### 18.2. Text Strings Differ from Byte Sequences

```text
Logical value:  "đơn hàng"
        |
    Unicode string
        |
   UTF-8 encoding
        v
   A byte sequence whose length
   need not equal character count
```

A character can be represented by multiple UTF-8 bytes, and in many languages `string.length` also does not equal the number of Unicode code points.

If a protocol limits payloads to **1 MB UTF-8**, you cannot just check `text.length <= 1_000_000` in JavaScript and assume the byte limit is enforced. You must check the byte size of the payload at the receiving boundary.

## 19. Application-Defined Binary Formats: Layout Must Be a Contract

In-RAM data:

```java
record Position(int entityId, float x, float y) {}
```

does not imply **the record on the wire is exactly 12 bytes**. A Java record is still a regular Java object in terms of class/identity model on common JDKs, with its own runtime layout when materialized.

If an application wants to send each `id, x, y` row as 12 bytes, it must **define a binary format**:

```text
Frame header — exactly 12 bytes in this illustrative format:
Offset   Length   Meaning
0        4        Magic ASCII "DOP1"
4        2        Version = 1 (uint16 little-endian)
6        2        Flags = 0 (uint16 little-endian)
8        4        Count (uint32 little-endian)

Rows — exactly 12 bytes per element:
Offset   Length   Meaning
0        4        Entity ID (int32 little-endian)
4        4        X (IEEE-754 float32 little-endian)
8        4        Y (IEEE-754 float32 little-endian)

Total frame bytes = 12 + 12 * Count
```

This is an example for a **position snapshot without complex relationships**. A real format also needs domain versioning, units, quantization, ID lifetimes, optional fields, bounds, and integrity/authentication per threat model.

### 19.1. Frequently Overlooked Details to Specify Explicitly

- **Endianness:** little-endian or big-endian?
- **Signedness:** int32 or uint32, are negative numbers meaningful?
- **Float:** float32, float64, or fixed-point; are NaN/Infinity permitted?
- **Row size/stride:** how many bytes, is there padding?
- **Count/length:** where is it read from, what is the upper bound?
- **Schema version:** how do added fields change sizes?
- **Unknown flags:** reject, ignore, or preserve?
- **Integrity:** how are corrupted frame bytes detected?
- **Trust boundary:** does the frame come from an untrusted client or an in-process subsystem?

**Never send `sizeof(JavaObject)` or `sizeof(CppStruct)` as a protocol** without an independent, cross-platform-verified layout contract.

## 20. Java Example: Binary Encoding/Decoding with Boundary Checks

The following code can be placed in a file `PositionFrameCodec.java`, using Java's `record` feature.

It defines **a dedicated wire format**. It does not read the memory layout of Java objects directly. `ByteBuffer` is explicitly configured as `LITTLE_ENDIAN`.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.List;

public final class PositionFrameCodec {
    private PositionFrameCodec() {}

    public record PositionRow(int entityId, float x, float y) {}

    private static final int MAGIC = 0x31504F44; // bytes: D O P 1
    private static final int HEADER_BYTES = 12;
    private static final int ROW_BYTES = 12;
    private static final int MAX_ROWS = 100_000;

    public static byte[] encode(List<PositionRow> rows) {
        if (rows == null || rows.size() > MAX_ROWS) {
            throw new IllegalArgumentException("Invalid row count");
        }

        int bytes = Math.addExact(
            HEADER_BYTES,
            Math.multiplyExact(rows.size(), ROW_BYTES)
        );

        ByteBuffer buffer = ByteBuffer
            .allocate(bytes)
            .order(ByteOrder.LITTLE_ENDIAN);

        buffer.putInt(MAGIC);
        buffer.putShort((short) 1);  // Version.
        buffer.putShort((short) 0);  // Flags.
        buffer.putInt(rows.size());

        for (PositionRow row : rows) {
            if (row == null ||
                !Float.isFinite(row.x()) ||
                !Float.isFinite(row.y())) {
                throw new IllegalArgumentException(
                    "PositionRow contains invalid data"
                );
            }

            buffer.putInt(row.entityId());
            buffer.putFloat(row.x());
            buffer.putFloat(row.y());
        }

        return buffer.array();
    }

    public static List<PositionRow> decode(byte[] bytes) {
        if (bytes == null || bytes.length < HEADER_BYTES ||
            bytes.length > HEADER_BYTES + MAX_ROWS * ROW_BYTES) {
            throw new IllegalArgumentException("Invalid frame length");
        }

        ByteBuffer buffer = ByteBuffer
            .wrap(bytes)
            .order(ByteOrder.LITTLE_ENDIAN);

        if (buffer.getInt() != MAGIC) {
            throw new IllegalArgumentException("Invalid magic");
        }

        int version = Short.toUnsignedInt(buffer.getShort());
        int flags = Short.toUnsignedInt(buffer.getShort());
        long count = Integer.toUnsignedLong(buffer.getInt());

        if (version != 1 || flags != 0 ||
            count > MAX_ROWS ||
            HEADER_BYTES + count * ROW_BYTES != bytes.length) {
            throw new IllegalArgumentException(
                "Invalid version/flags/count/frame size"
            );
        }

        List<PositionRow> rows = new ArrayList<>((int) count);

        for (int i = 0; i < (int) count; i++) {
            int id = buffer.getInt();
            float x = buffer.getFloat();
            float y = buffer.getFloat();

            if (!Float.isFinite(x) || !Float.isFinite(y)) {
                throw new IllegalArgumentException(
                    "Non-finite float at row " + i
                );
            }

            rows.add(new PositionRow(id, x, y));
        }

        return rows;
    }

    public static void main(String[] args) {
        List<PositionRow> source = List.of(
            new PositionRow(42, 1.25f, -0.5f),
            new PositionRow(99, 3.0f, 4.75f)
        );

        byte[] wire = encode(source);
        List<PositionRow> restored = decode(wire);

        if (!source.equals(restored)) {
            throw new AssertionError("Round-trip mismatch");
        }

        System.out.println("PASS " + wire.length + " bytes");
        // Header 12 + two rows * 12 = 36 bytes.
    }
}
```

### 20.1. Why Use `long` When Computing Expected Size?

The Count field is 32-bit **unsigned**. Java `int` is a signed 32-bit integer, so the decoder uses `Integer.toUnsignedLong` to avoid interpreting high count values as negative numbers and bypassing validation.

Multiplying `count * ROW_BYTES` as `long` prevents `int` overflow when computing expected size. Meanwhile, `MAX_ROWS` bounds allocation before creating the `ArrayList`.

### 20.2. Validating Schema Before Allocation

The decoder checks:

1. Does the frame have at least the header?
2. Is total size under the allowed threshold?
3. Do magic and version match?
4. Do flags contain only known bits?
5. Does count exceed the threshold?
6. Is length exactly `12+12*count`?
7. Are float values valid for the domain?

This is the **wire validation** layer. A business system must still determine whether IDs may be negative/duplicated, which coordinate bounds apply, which frame a snapshot belongs to, and whether the source is authorized to send that entity ID.

### 20.3. Without CRC It Can Still Parse, but It Is Not Yet an Integrity-Checked Protocol

The example has no checksum. Altered bytes can still carry valid magic/version/count and yield a different float. In environments needing error detection or tamper resistance, add appropriate integrity/authentication mechanisms and versioned framing.

**CRC only helps detect accidental corruption**, not prove authenticity or tamper resistance. HMAC or digital signatures belong to a dedicated security model and require canonicalization and key management.

## 21. Byte Order, Padding, and Alignment Must Be Agreed Explicitly

Two machines may have different byte orders; a C/C++ compiler may insert padding between fields; a JVM may change object header sizes.

Suppose a sender wants to encode the 32-bit integer `0x01020304`:

```text
Big-endian bytes:    01 02 03 04
Little-endian bytes: 04 03 02 01
```

Reading the same four bytes with the wrong byte order produces a different value.

### 21.1. In-RAM Alignment Must Not Leak Unintentionally onto the Wire

C struct:

```cpp
struct Header {
    char kind;
    int count;
};
```

A compiler may insert padding between `kind` and `count` according to ABI/alignment rules. Directly serializing raw struct bytes can include contract-undefined padding, endianness, and platform-dependent ABI layout.

A wire protocol should specify independent byte offsets:

```text
offset 0: kind (uint8)
offset 1: count (uint32 little-endian)
total = 5 bytes
```

Or choose a schema-based format with corresponding encoding rules. Do not equate **memory alignment** with **wire record size**.

### 21.2. Floats Require Attention to Bit Patterns and Units

If the contract is `float32 IEEE-754`, both ends need matching rules on:

- Precision/rounding.
- Validity of NaN/Infinity.
- Negative zero and bit-level vs. value-level comparison.
- Byte order in encoding.
- Coordinate units, axes, origin, and coordinate system.

A binary format can preserve float bit patterns in ways JSON does not consistently do, but **an exact bit pattern does not guarantee valid domain meaning**.

## 22. Choosing Row-Oriented or Columnar Exchange?

In RAM, `Position[]` can be represented as an array of objects or SoA. On the wire, analogous choices exist.

### 22.1. Row-Oriented Messages

```text
Row 0: [id0][x0][y0]
Row 1: [id1][x1][y1]
Row 2: [id2][x2][y2]
```

Suitable when:

- Each request/message concerns individual entities/records.
- The receiver needs most fields of each record.
- Simple record-by-record appending/streaming is needed.
- Data must preserve record ordering by key/time.

### 22.2. Columnar Batches

```text
IDs: [id0][id1][id2]...
X:   [x0] [x1] [x2] ...
Y:   [y0] [y1] [y2] ...
```

Can be suitable when:

- The receiver processes large batches across a few columns.
- Filtering, aggregation, or vectorization is needed.
- Compression ratios benefit from similar values within the same column.
- The overhead of building batch metadata/schema is amortized over data volume.

Columnar ecosystems such as **Apache Arrow** demonstrate having a well-specified schema-backed memory/buffer model, yet **not every Arrow memory buffer should be treated as a self-contained network framing protocol**. When transmitting across processes or storing files, the proper IPC/file format and corresponding compatibility, lifetime, endianness, validity bitmap, and metadata contracts are required.

### 22.3. Row/Column Layout Does Not Replace Schema Definition

An SoA batch must specify:

- Do all columns have the same row count?
- Does row `i` across two columns belong to the same entity?
- How are optional/nullable fields marked?
- Can IDs repeat?
- Are arrays sorted by ID or by appearance order?
- Is there versioning or dictionary encoding?

A multi-column buffer that is very fast **without these invariants** is unsafe to exchange.

## 23. Schema-Based Binary Formats: What Is Defined Outside the Payload?

Schema-driven format systems such as Protocol Buffers, Avro, or similar solutions provide encoding mechanisms and evolution under specific rules. However, they **do not understand business semantics on their own**: “amount is in VND minor units” or “SKU is unique” still must be specified and validated.

### 23.1. A Conceptual Comparison

| Option | Potential Strengths | Caveats |
| --- | --- | --- |
| **JSON DTO** | Easy to debug, ubiquitous, API-friendly | Large numbers, canonicalization, parse/byte overhead, validation |
| **Tagged binary schema** | Compact, field IDs, versioning rules | Field numbering, type changes, unknown fields, build/schema lifecycle |
| **Custom row binary** | Can be very compact, predictable | Endianness, framing, versioning, limits, custom tooling |
| **Columnar batch** | Column scan/compression, vectorized analytics | Batch overhead, sparse updates, ownership, alignment/nulls |
| **CSV** | Easy exchange for simple tables | Weak typing, delimiter/quote/newline, null/empty ambiguity |
| **Runtime-native serialization** | Convenient in a closed environment | Poor portability, runtime coupling, security and compatibility risks |

### 23.2. Changing Field IDs Is Not Like Renaming a JSON Field

In tagged binary formats that use field numbers, **field ID numbers** can be critical for compatibility, not merely source-code names. Reusing a field ID for a different meaning can cause consumers to misread historical data.

Follow the formal rules of the **format and schema version in use**, such as reserved/deprecated fields, type compatibility, and unknown-field handling. Do not assume all schema-based formats share the same rules.

### 23.3. CSV Also Needs an Explicit Contract

A CSV file might look like:

```csv
orderId,sku,quantity,unitPriceMinor
ORD-A10456,BOOK-01,2,120000
ORD-A10456,PEN-02,3,7500
```

But you must specify:

- Encoding and delimiter.
- Whether a header row is required.
- Whether values may contain commas, quotes, or newlines.
- How `null` is distinguished from an empty string.
- That `quantity` is an integer, not arbitrary text.
- That IDs like `00123` must retain leading zeros.
- If exported for spreadsheets, untrusted values may be interpreted as **formulas** when opened in a spreadsheet application.

**CSV does not inherently carry a type schema**; a flat file does not mean skipping the validation boundary.

## 24. Zero-Copy and Ownership: Benefits Exist Only Within Controlled Boundaries

A system using SoA/typed arrays may want to avoid allocating DTO objects per element when sending large batches. It can use schema-defined buffers and eliminate some copies. However, distinguish:

- **Not copying payload** into intermediate objects.
- **Not re-encoding** the representation.
- **Not cloning** across threads.
- **Not copying** across socket/kernel boundaries.

These are distinct goals, not a single monolithic “zero-copy” property.

### 24.1. When Can Buffers Be Shared?

Within the same process or across workers using shared memory, a consumer can read a buffer if:

- It understands the exact schema/stride/endianness.
- The buffer remains alive and has not been freed/detached.
- No writer mutates the data outside synchronization mechanisms.
- A version/snapshot barrier guarantees all columns belong to the same point in time.
- No consumer is permitted to mutate regions still owned by the producer.
- Data does not expose internal information beyond authorized scope.

### 24.2. A View Is Not a Copy

```typescript
const buffer = new ArrayBuffer(16);
const full = new Uint8Array(buffer);
const view = full.subarray(4, 8);

view[0] = 99;
console.log(full[4]); // 99
```

`subarray` creates a **view sharing the backing buffer**. Code using `Readonly<Uint8Array>` in TypeScript also cannot prevent mutation through another view.

When an independent snapshot is required, copy or transfer ownership per protocol. One copy at the boundary can be **well worth it to uphold the contract**.

### 24.3. Binary Data Over the Network Still Requires Framing and Security

Even with an SoA chunk whose layout matches between two services, the sender still must transmit bytes to the receiver; frames need versioning, length, bounds, authentication, and invalid-payload handling. You cannot take an array’s address in process A and assume process B can dereference it.

## 25. Serializing While Data Is Changing: Snapshots Must Be Consistent

This issue stands out in ECS or concurrent systems.

Suppose worker 0 updates `Position`, worker 1 adds/removes `Velocity`, and an API thread serializes state:

```text
Frame N:
  Position.x updated
  Velocity signature still at frame N-1
  entity location just swapped
        |
        v
API serializes right now?
```

Without a snapshot contract, the API can produce a payload mixing two points in time, or assign the wrong column values to another entity after swap-and-pop.

### 25.1. A Phase-Safe Model

```mermaid
flowchart TD
    A["State committed at version N"] --> B["Systems process regions with clear ownership"]
    B --> C["Collect structural commands / writes"]
    C --> D["Barrier: all iterators/workers complete"]
    D --> E["Commit changes, update ID mapping"]
    E --> F["Check invariants: columns/IDs/version match"]
    F --> G["Build immutable snapshot/projection"]
    G --> H["Encode and publish wire message"]
```

Alternatives include double buffering or MVCC snapshots with proper reader/version lifecycles. **Not every system must stop the entire program to serialize**, but you must know which state/version a snapshot represents.

### 25.2. A Batch DTO Is Not Automatically Atomic

Suppose an API builds a response of 10,000 entities. If it reads different chunks at different times, it might capture 5,000 entities before a structural change and 5,000 after. The response can violate batch-wide invariants even though **every individual record is valid**.

You can:

- Serialize only from a **fixed snapshot**.
- Use consistent MVCC/versioned reads.
- Build projections after a structural barrier.
- Return a snapshot version and verify no mid-flight change occurred, with bounded retry.

### 25.3. Do Not Expose Internal Rows as Public Identity

An entity may move from `chunk=3,row=17` to `chunk=5,row=2` after adding a component. Wire DTOs require business IDs or stable handles with explicit scope/lifetime, not rows/chunks as stable identifiers.

## 26. Streaming and Framing: One Message Is Not One `read()` Call

Over a byte stream such as TCP, `read()` boundaries **are not** message boundaries. One message may arrive in multiple fragments; multiple messages may coalesce into a single read.

### 26.1. Length-Prefixed Frames

A simple format:

```text
[uint32 length][length bytes payload]
[uint32 length][length bytes payload]
...
```

The decoder must:

1. Accumulate 4 length bytes.
2. Parse length using the specified endianness.
3. Verify `0 <= length <= MAX_FRAME_BYTES` before allocating.
4. Accumulate the payload bytes.
5. Decode the payload according to version/schema.
6. Upon finishing a frame, retain remaining bytes for the next frame.

Do not assume data arrives complete in one read or that every payload is small and benign.

### 26.2. Backpressure and Buffer Limits

If a producer sends faster than a consumer processes, buffers grow. Safe streaming requires:

- Limiting queued frame/byte counts.
- Pausing or slowing reads when downstream cannot keep up.
- Timeouts and orderly cancellation.
- Not buffering entire large files when chunked processing suffices.
- Per-chunk validation alongside message/batch-level invariants.

**Streaming does not mean stateless:** the parser must track offsets, remaining length, version, checksums, or partially built objects. DOP encourages keeping that state **local, clearly owned, and bounded**.

### 26.3. Compression and Decompression Bombs

A 1 MB compressed frame can decompress to a vastly larger size. Limiting only compressed bytes **is insufficient** if downstream allocates RAM based on a sender-declared uncompressed length.

Limit decompressed bytes, nesting, record count, and processing time; consider streaming decompression with explicit budgets.

## 27. Boundary Data Always Requires a Threat Model

An exchange format is a **trust boundary**, even when using a schema-backed binary format. A parser must withstand malformed or malicious inputs.

### 27.1. Commonly Needed Limits

| Risk | Mitigation |
| --- | --- |
| Oversized payload | Byte limits before parsing, bounded buffers |
| Huge array/count | Check count/length and overflow-free multiplication before allocation |
| Deep object nesting | Depth limits or budget-aware parser |
| Extremely long decimal string | Length limit before `BigInt`/decimal conversion |
| Unknown version | Reject/quarantine or defined migration |
| Duplicate IDs/SKUs | Domain uniqueness validation |
| Duplicate JSON fields | Parser supporting duplicate-key policy if needed |
| Invalid NaN/Infinity/null | Value domain validation |
| Rounded money | Parse from exact integer string/binary integer |
| Out-of-schema data injection | Allowlist, explicit unknown-field policy |
| Cross-tenant access | Authorization after parse/validate |
| Malicious compressed content | Budgets on both compressed and decompressed sizes |
| In-transit tampering | Integrity/authentication per threat model |

### 27.2. Java Native Object Deserialization Is Not Safe by Default

Java provides object serialization via `Serializable`/`ObjectInputStream`, yet **untrusted object streams should not be deserialized arbitrarily**. An external object graph can trigger object instantiation/callback paths and strongly couples to the classpath and runtime.

For public APIs, generally prefer **concrete schema DTOs, type allowlists, and dedicated validation** instead of accepting arbitrary sender-chosen object graphs. If a system must use Java object serialization, apply filtering policies, limits, testing, and protections following the runtime's security guidelines.

### 27.3. Schema Validation Is Not Authorization

An event with a syntactically valid `orderId="ORD-A10456"` does not mean that user/request is permitted to modify that order. Authorization must rely on verified identity and policies of the receiving system, not merely trusting a sender-populated `userId` or `tenantId` field.

### 27.4. Protocol Data Can Be Sensitive

Heap dumps, wire logs, dead-letter queues, and traces may contain PII or tokens. Apply redaction, retention, and encryption per product policy. Do not log raw payloads containing sensitive data solely to debug parsers.

## 28. Determinism and Canonical Serialization

Two JSON documents can have **the same object meaning** yet different bytes:

```json
{"a":1,"b":2}
```

```json
{"b":2,"a":1}
```

If the contract does not mandate key ordering, both can represent the same field pairs. However, hashes of their byte sequences will differ.

### 28.1. When Is Canonicalization Needed?

- Digital signatures or HMACs over a normalized representation.
- Content-addressed storage.
- Content-based cache keys.
- Snapshot diffs or reproducible builds.
- Comparing golden tests across two languages.

A canonicalization specification applied identically at both ends is required, not just “visually sorting properties.”

### 28.2. Pitfalls in Canonicalization

- Key ordering and Unicode normalization.
- Equivalent escape sequences for the same string.
- Number formatting: `1`, `1.0`, exponents.
- `-0`, NaN, Infinity if allowed by the format.
- Large decimals and precision-losing integers.
- Duplicate field names.
- Timestamps representing the same instant with different offsets.
- Array element order (often **meaningful**).
- Inability to reconstruct Map insertion order when incoming data never preserved it.

`projectOrderWire` sorts SKU lines and emits fields in a fixed order, keeping output **consistent within the example**. It **does not define a cross-platform canonical JSON standard for digital signatures**.

### 28.3. Hashes and Integrity Differ from Business Identity

A content hash can identify a normalized representation, but it does not replace an order’s **business ID**. Two snapshots of the same order at different times have different hashes; two distinct orders with identical fields cannot be assumed to be the same entity.

## 29. Cross-Language Interoperability: Same Concept, Different Types

The same logical field can be implemented differently:

| Concept | Java | TypeScript | Wire Note |
| --- | --- | --- | --- |
| 64-bit integer | `long` | `bigint` or restricted number | JSON number cannot preserve all int64 accurately |
| Decimal money | `BigDecimal` / `BigInteger` | `bigint` / decimal library | Contract on scale/rounding |
| Timestamp | `Instant` | `Date` / epoch millis | UTC, precision, precision loss |
| Optional | `Optional<T>` or null | optional/undefined/null | Missing/null/default differ |
| Map | `Map<K,V>` | `Map<K,V>` | Wire map key rules/ordering |
| Byte array | `byte[]` | `Uint8Array` | Encoding, signedness, lifetime |
| Set | `Set<T>` | `Set<T>` | Wire uniqueness, ordering |
| Float | `float`/`double` | `number` | May need explicit float32/float64 |

### 29.1. JavaScript `Date` Has Only Millisecond Precision

A Java system may represent timestamps with nanosecond precision in `Instant`, whereas JavaScript `Date` is tied to millisecond precision. If the schema requires exact microseconds/nanoseconds, **do not silently truncate to milliseconds** when passing through JavaScript.

Another contract may use seconds + nanoseconds or an ISO string with defined precision, and the decoder must use a type/library capable of preserving that precision.

### 29.2. Booleans and Enums Also Need Contracts

Do not rely on `0/1/2` as an enum without published labels or semantics. When adding a new enum value, older consumers must know whether to reject, treat as unknown, or fall back appropriately. Never default to “UNKNOWN = false” if that reverses business decisions.

### 29.3. Unicode and IDs

One side may compare strings by code points, another by locale-aware collation, while the database uses a different collation. For IDs requiring cross-system invariance, typically define a character set/normalization and explicit comparison rules. The SKU schema in this lesson restricts to uppercase ASCII to simplify those differences.

## 30. Snapshot, Command, and Event: Three Distinct Message Kinds

Even when all use JSON, their message semantics differ significantly.

### 30.1. Snapshot

```json
{
  "kind": "OrderSnapshot",
  "schemaVersion": 1,
  "orderId": "ORD-A10456",
  "status": "PAID",
  "revision": 17
}
```

It describes **the state at revision 17**, without necessarily containing the full history that led to it.

### 30.2. Command

```json
{
  "kind": "PayOrder",
  "schemaVersion": 1,
  "commandId": "CMD-X100",
  "orderId": "ORD-A10456"
}
```

It is a **request to perform an action**, requiring authorization, preconditions, and result handling. A schema-valid command may still be rejected due to business state.

### 30.3. Event

```json
{
  "kind": "OrderPaid",
  "schemaVersion": 1,
  "eventId": "EVT-Z100",
  "orderId": "ORD-A10456",
  "revision": 17,
  "occurredAt": "2026-12-13T08:30:00.000Z"
}
```

It represents **an event that has occurred** under the producer's contract, often participating in replay/projection. Idempotency and proper ordering are needed to avoid duplicating or reordering events for the same aggregate.

### 30.4. Do Not Use One Domain Object for All Three

An internal `Order` may hold caches/indexes/locks/transient state. Snapshot DTOs, command DTOs, and event DTOs have different fields, trust levels, versioning, and lifetimes. Having distinct, well-named DTOs is not “redundant boilerplate” when it protects system contracts.

## 31. Representation Cost: Encode/Decode Is Part of the Pipeline

Choosing a format cannot rely solely on payload byte count or the time to serialize one small object.

A total cost model:

\[
T_{\mathrm{end\text{-}to\text{-}end}} =
T_{\mathrm{validate\ input}}+
T_{\mathrm{decode}}+
T_{\mathrm{map\ to\ memory}}+
T_{\mathrm{process}}+
T_{\mathrm{project}}+
T_{\mathrm{encode}}+
T_{\mathrm{transfer}}.
\]

Persistence, retries, and scheduling may also add to this depending on the data path.

### 31.1. Sharing One Representation Is Not Automatically Faster

Keeping one object graph for both API and algorithms may eliminate a mapping step, yet:

- It may carry cold fields inside hot kernels.
- Runtime references and GC pressure increase.
- It couples internal state to public schemas.
- Versioning/authorization becomes harder.
- Half-mutated state is easier to expose accidentally.

Conversely, converting to SoA on every request just to run a tiny kernel can incur more copy overhead than cache benefit.

### 31.2. Break-Even Formula for an Optimized Representation

Let:

- \(C\): cost to convert from DTO/domain to SoA.
- \(F\): number of scan passes over the same SoA.
- \(T_o\): time per pass over the object graph.
- \(T_s\): time per pass over SoA.
- \(P\): cost to project results back to a wire model.

We weigh:

\[
C+F\,T_s+P < F\,T_o
\]

or:

\[
C+P < F(T_o-T_s).
\]

If \(F=1\) and \(C+P\) is large, keeping the object model may be better. If \(F\) is large and processing touches only a few columns, SoA has significant potential.

**This formula is a preliminary model**, excluding cache warming, GC, memory pressure, and concurrency; measure in practice.

## 32. What to Benchmark, and at Which Layer?

A valid serialization benchmark must answer **a clear question**.

| Benchmark | Input/Output | What Time Should Be Included? |
| --- | --- | --- |
| JSON encode | Validated DTO → UTF-8 bytes | Projection, stringify, UTF-8 if production does so |
| JSON decode | UTF-8 bytes → DomainOrder | Charset decode, parse, validate, BigInt, Map |
| Binary encode | Rows → byte[] | Validation, allocation, write |
| Binary decode | byte[] → rows/SoA | Frame validation, allocation, mapping |
| Graph ↔ SoA | Domain object graph ↔ columns | ID/index, copy, GC |
| Full HTTP/API | Request bytes → response bytes | Parse, auth, domain op, serialize, and transport |
| Event replay | Log events → state/projection | Version migration, ordering, duplicate events |
| Columnar scan | Batch buffers → result | Kernel + filter, not confused with load cost |

### 32.1. Controlling Confounding Variables

- Use test data matching in values/complexity, not merely record count.
- Record encoded bytes, object counts, heap allocations, and memory peak.
- Keep warm-up/JIT, GC, thread count, and hardware identical.
- Run multiple iterations/forks; measure median/spread instead of a single run.
- Prevent the compiler from optimizing away computed results.
- Keep size limits, validation, and error semantics equivalent.
- Test varying ratios of optional data and short/long strings.
- Measure compression separately if the real system compresses payloads.
- Run golden tests proving identical decoded data semantics.

### 32.2. Choosing Representation by Workload

| Workload | Direction to Consider |
| --- | --- |
| Public API with cross-platform clients, debugging important | Transparent JSON DTO/schema |
| High-throughput messaging, relatively stable schema | Schema-based binary with compatibility policy |
| Large columnar analytics, scan-heavy | Columnar buffers/batches |
| Ultra-compact internal binary protocol | Custom binary only if specification/tooling cost is acceptable |
| Graph data with heavy identity sharing | ID/reference tables or graph-aware format |
| Long-term archived data | Versioning/migration/historical readability |
| Hot ECS/physics phase | Internal SoA/chunks, wire projection at barrier |

There is no universal conclusion that “binary is always faster than JSON” or “columnar always saves the most bandwidth” across all datasets, CPUs, and access patterns.

## 33. Testing Compatibility, Round-Trips, and Golden Vectors

Same-language round-trips are necessary, but insufficient.

### 33.1. Types of Correctness Tests

A test suite should include:

1. Small valid inputs and large inputs at limits.
2. IDs with leading zeros and Unicode characters if allowed by contract.
3. Numeric values near `Number` safe bounds and large decimal integers.
4. UTC timestamps, leap days, precision, disallowed offsets.
5. Missing fields, null, empty strings, and unknown fields.
6. Duplicate SKUs, nonexistent IDs, and broken foreign keys.
7. Malformed JSON, duplicate keys if parser supports detection.
8. Invalid binary magic/version/flags/count.
9. Binary frames missing one byte or with trailing bytes.
10. NaN/Infinity and float round-trips per contract.
11. Data with reference sharing/cycles if the protocol supports graphs.
12. Snapshot checks during concurrent workers/structural changes.
13. Supported producer/consumer version pairs.
14. Retries with the same event ID and ordered replay.
15. Buffers after decode errors never published as committed state.

### 33.2. Cross-Language Golden Vectors

Create a set of **vetted canonical wire payloads** (golden vectors) and run them through producers/consumers in each language:

```text
Java encode  ──────→ golden bytes ─────→ TS decode
TS encode    ──────→ golden bytes ─────→ Java decode
Old reader   ←───── persisted V1 bytes
New reader   ←───── persisted V1/V2 bytes
```

Verify:

- Byte-level equality if **canonical encoding** exists.
- Semantic equality if the format permits multiple representations with the same meaning.
- Numeric/time precision.
- Domain invariants after mapping.
- Schema compatibility and error policies.

### 33.3. Property-Based Testing

Randomly generate valid domain orders, run `encode→decode`, and compare **values**:

- ID, currency, timestamp.
- SKU set and each line's values.
- Derived monetary total.
- Payload size within limits.
- Not exposing object identity as a required condition if the contract only requires value equality.

Additionally fuzz malformed payloads to confirm the parser does not crash, does not allocate unboundedly, does not publish partial state, and always raises controlled contract errors.

## 34. Common Misconceptions

**“A Java/TypeScript object itself is the data transmission format.”** No. Heap layout, references, Map internals, and runtime metadata are not a cross-process schema.

**“`JSON.stringify` can round-trip any JavaScript type.”** No. BigInt, Map, Date, undefined, NaN, Infinity, functions, cycles, and object identity all have different semantics.

**“JSON numbers can hold any 64-bit integer in JavaScript.”** No. `Number` only represents safe integers accurately within its supported range.

**“Successful JSON parsing means valid data.”** No. Parsing only checks syntax; schema, domain, authorization, and constraints remain.

**“TypeScript `as OrderWireV1` is runtime validation.”** No. Type assertions perform no runtime validation.

**“A DTO containing all caches/internal state reduces copies and is better.”** Not necessarily; it can leak information and couple public schemas to internal implementation.

**“Array of objects and SoA only differ in variable names.”** No. They have different access patterns, memory footprints, ownership, mutation operations, and mapping costs.

**“Sending raw struct bytes is portable.”** No. Padding, pointer width, endianness, alignment, ABI, and runtime object headers can differ.

**“Binary frames need no bounds because count is in the header.”** False. Untrusted counts must be bounded before allocation and before any overflow-prone multiplication.

**“CRC proves the sender is authenticated.”** No. CRC detects many accidental errors; it does not protect against intentional tampering.

**“Zero-copy means no boundary validation.”** No. Shared byte regions still require schema, lifetime, ownership, and trust controls.

**“Two messages with the same schemaVersion certainly mean the same thing.”** Not if semantics/units were altered outside the contract.

**“Adding an optional field is always backward compatible.”** Not if consumers are strict, the new field changes meaning, or defaults are unsafe.

**“Unknown fields must always be ignored.”** Depends on the protocol. Some systems must reject them to avoid missing critical business conditions.

**“`null` and missing mean the same thing.”** Not necessarily; snapshots, PATCHes, and events often have distinct contracts.

**“Snapshots and events can share one object because their fields match.”** Not by default. A snapshot is state at a version, an event describes a change that occurred, and a command requests an action.

**“Sort every array on serialize to get canonical JSON.”** Wrong if array order carries business meaning.

**“If SoA runs fast, returning SoA straight out of the API is always better.”** No. Receivers need contracts, versioning, ID mappings, and may require row-centric DTOs.

**“Serialization can read ECS at any arbitrary moment.”** Not if data is mid-move/changing columns without a consistent snapshot.

**“Measuring stringify speed alone suffices to pick a format.”** No. You must account for parsing, validation, mapping, copies, GC, transfer, replay, lifecycle, and realistic data.

## 35. Serialization Boundary Design Checklist

| Area | Questions to Verify |
| --- | --- |
| **Semantics** | Is the message a snapshot, command, or event? |
| **Identity** | Within what scope is the ID meaningful/durable, and are rows/chunks misused? |
| **Schema** | Are fields/types/units/nullable/optional/required clearly specified? |
| **Version** | Which producer–consumer pairs are compatible; how are unknown fields handled? |
| **Number** | Is there int64/decimal precision loss, overflow, or float NaN/-0? |
| **Time** | Are UTC/offset, precision, time zone, and leap days specified? |
| **Graph** | Must sharing/cycles be preserved via IDs? |
| **Encoding** | Charset, endianness, signedness, padding, alignment, compression? |
| **Framing** | Are length prefixes/counts/record sizes correct with sufficient overflow checks? |
| **Security** | Byte/depth/count limits, auth, integrity, PII/logging? |
| **Validation** | Is parsing separated from domain validation and authorization? |
| **Mapping** | Does Domain ↔ DTO check fields and invariants? |
| **Ownership** | Are there mutable aliases/buffers, lifetimes, and snapshot barriers? |
| **Ordering** | Are array order, event order, and canonicalization clear? |
| **Failure** | Could partial decodes/encodes/batches be published? |
| **Performance** | Have projection, parse/encode, GC, bandwidth, and full pipeline been measured? |
| **Testing** | Are there round-trip, cross-language golden, compatibility, and fuzz tests? |

Not every small API needs a custom binary codec. **A clear, versioned JSON DTO with a solid validator** is often far more reliable than a “fast” raw memory copy with no defined contract.

## 36. Practice Exercises

### Exercise 1: Distinguishing Two Representations

A Java service uses `HashMap<Long,Order>` and sends a JSON object containing `orderId`, `status`, and `items`.

**Task:** Identify which parts belong to the in-memory model and which belong to the wire contract. Why should hash buckets or object addresses never appear in the response?

**Hint:** Hash buckets and pointers serve the runtime and have no durable meaning to the receiver. Use business IDs and field semantics.

### Exercise 2: JSON Value Loss

Given an object containing `Date`, `Map`, `BigInt`, and `undefined`.

**Task:** Predict `JSON.stringify` behavior for each type and design a DTO that preserves meaning.

**Hint:** `Date` usually becomes an ISO string, `Map` does not become entries, `BigInt` throws by default, and `undefined` is omitted in objects or becomes `null` in arrays.

### Exercise 3: Large Integers

An ID is `9007199254740993` and `JSON.parse` on a JavaScript consumer receives it as a JSON number.

**Task:** Explain the risk and propose a safe way to transmit the ID.

**Hint:** Use an opaque string or an integer encoding whose parser preserves full width; do not treat IDs as arithmetic numbers.

### Exercise 4: Money and Units

An order has two lines: 2 × 120000 and 3 × 7500 minor units.

**Task:** Compute the total; explain why floats must not be used for large values, and what else the contract must specify about currency.

**Hint:** Total is 262500; unit/scale/rounding and maximums are needed, without mixing currencies.

### Exercise 5: Domain Differs from Wire

The domain uses `Map<sku,Line>`, while the wire uses `items[]`.

**Task:** Write bidirectional mapping rules and specify how duplicate SKUs are handled.

**Hint:** Decode must validate uniqueness; encode must define line ordering rather than relying on Map hash layout as a contract.

### Exercise 6: Error Model

A request contains `quantity=-5` and `unitPriceMinor="free"`, yet the JSON syntax is valid.

**Task:** Distinguish syntax, schema, and domain errors; propose field-path error messages.

**Hint:** `$.items[0].quantity` and `$.items[0].unitPriceMinor`; do not echo entire sensitive payloads.

### Exercise 7: Missing vs. Null

A profile PATCH has three payloads: `{}`, `{"nickname":null}`, and `{"nickname":""}`.

**Task:** Define a contract for each case and explain why `if (nickname)` is insufficient.

**Hint:** They can mean keep unchanged, clear, and set to empty string respectively; property presence checks are needed.

### Exercise 8: Cyclic Reference Chains

Order A points to B, B points to A; both point to the same Customer C.

**Task:** Sketch an ID-table schema that avoids infinite inline object-graph expansion while preserving identity sharing.

**Hint:** Entity tables + foreign keys, validating ID uniqueness and referential integrity.

### Exercise 9: Reading a Binary Frame

A frame has a 12-byte header and \(N\) rows of 12 bytes each.

**Task:** For \(N=500\), compute total length and list the decoder checks required before allocation.

**Hint:** \(12+500\times12=6012\) bytes; check magic/version/count/length and upper bounds.

### Exercise 10: Endianness

The sender writes uint32 `0x01020304` in little-endian, but the consumer reads big-endian.

**Task:** Write the byte sequence and the misread result; state how to prevent this.

**Hint:** Bytes `04 03 02 01`; read as big-endian, the value becomes `0x04030201`.

### Exercise 11: JVM Configuration and Wire Schema

The producer JVM switches from compressed oops to uncompressed oops after an upgrade, while the JSON DTO remains unchanged.

**Task:** Does the wire consumer need to change? Why?

**Hint:** No, if the producer emits only the logical schema; it would need to change only if a byte protocol were wrongly coupled to memory layout.

### Exercise 12: Schema Evolution

V2 adds `salesChannel`, while the V1 consumer uses the strict decoder from this lesson.

**Task:** Predict the outcome and propose two valid versioning policies.

**Hint:** Strict V1 rejects; either deploy a V2 reader, or change the contract to allow unknown fields under tested compatibility rules.

### Exercise 13: Canonicalization

Two JSON documents contain the same `a=1,b=2` pairs in different key orders.

**Task:** When can they be treated as having the same meaning, and when do differing bytes cause failure? Design requirements for digital signatures.

**Hint:** A concrete canonicalization standard for the entire format is needed, not just sorting top-level keys.

### Exercise 14: Buffer Sharing

Two `Uint8Array` views point into the same buffer; one worker mutates view A while a consumer serializes view B.

**Task:** When can the payload mix state, and what ownership/snapshot barrier prevents it?

**Hint:** A view is not a copy; use snapshots, double buffering, or ownership transfer.

### Exercise 15: Streaming Length Prefix

A TCP stream delivers 2 length bytes, then the remaining 2 bytes, then half the payload.

**Task:** Design a short state machine to decode one frame accurately without under-reading or consuming into the next frame.

**Hint:** WAIT_LENGTH → WAIT_PAYLOAD → VALIDATE → EMIT → WAIT_LENGTH, with max bytes and backpressure.

### Exercise 16: Compressed Payload Limits

A 100 KB compressed message can decompress to 1 GB.

**Task:** Why is `max compressed bytes` insufficient? What limits are needed before/during decompression?

**Hint:** Limit decompressed output, count, nesting, CPU/time budget, and buffer capacity.

### Exercise 17: Comparing Row and Columnar

A system needs the mean of `x` across one million entities, while an API client needs to read individual full entities.

**Task:** Propose suitable in-memory models and wire formats for both needs, noting projection costs.

**Hint:** SoA for the kernel, row DTOs for the API or columnar batches for analytics; measure scan counts before deciding to copy.

### Exercise 18: Break-Even Calculation

DTO→SoA conversion cost = 15 ms, reverse projection = 5 ms, one object scan = 6 ms, one SoA scan = 4 ms.

**Task:** Calculate the minimum integer number of passes for SoA to be faster under the cost model.

**Hint:** \(20+4F<6F\Rightarrow F>10\); at least 11 passes are needed.

## 37. Key Takeaways

**In-memory models and exchange formats solve two different problems.** One optimizes processing inside a single process; the other defines how independent systems share a common understanding of data. Do not turn object graphs, Map internals, pointers, SoA rows, or JVM headers into wire contracts, nor force every hot kernel to run directly on a DTO just because the DTO serializes easily.

Core principles:

- **Separate four layers:** domain values, in-memory layout, DTO/schema, and encoded bytes.
- **Controlled representation conversions:** parse/validate at the boundary; map to invariant-enforcing domain values; project allowed fields before encoding.
- **Preserve units and precision:** IDs are not pointers; large money values use exact integers/decimals; timestamps carry explicit time zones/precision.
- **Preserve identity as needed:** value snapshots differ from graph sharing; when references matter, use IDs and validate referential keys.
- **Versions are contracts:** optional/nullable/default semantics, unknown fields, and schema evolution must be tested across supported producer–consumer pairs.
- **Bytes have their own rules:** UTF-8, endianness, framing, signedness, counts/lengths, and security budgets cannot be inferred from in-RAM types.
- **Never ignore ownership:** serialization must observe a consistent snapshot; shared views, ECS migrations, and concurrent workers require barriers or version protocols.
- **Measure end-to-end performance:** copying to validate or serialize is sometimes a worthwhile cost to preserve correctness, safety, and upgradability.

That is the spirit of **DATA_ORIENTED_PROGRAMMING**: data models and contracts must be clear enough that code can freely change memory layout—object graphs, SoA, ECS, chunks, batches, or SIMD—**without inadvertently changing how receivers interpret the data**. Correctness at exchange boundaries establishes the foundation to optimize internals using real measurements, instead of fast serialization tricks that lose information and resist maintenance.
