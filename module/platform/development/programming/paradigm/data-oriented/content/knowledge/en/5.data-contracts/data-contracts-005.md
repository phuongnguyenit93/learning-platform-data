# Turning Untrusted Data into Validated Data

> **Chapter:** Data Contracts  
> **Module:** DATA_ORIENTED_PROGRAMMING — building data with explicit contracts, separating processing from models, and reducing mutable state; enabling informed consideration of memory layout, locality, ECS, batch processing, and SIMD based on real needs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify **trust boundaries** and explain why a parseable JSON string is not automatically valid business data.
2. Distinguish **parse**, **validate**, **normalize**, **business rule checking**, and **authorization**, and identify which step promotes a value from `unknown` to a contracted model.
3. Design a **decoder** that accepts untrusted data and returns **either a valid value or structured errors**, avoiding unverified type assertions.
4. Write transformations that only accept validated values, controlling invariants, integers, and units of measurement.
5. Handle missing fields, `null`, wrong types, out-of-range values, extra fields, oversized arrays, unsafe numbers, and differing contract versions.
6. Evaluate how to apply data validation in batch processing and when converting to performance-oriented memory layouts.
7. Establish a testing strategy covering valid cases, invalid cases, boundary cases, and high-volume workloads.

## 2. Core Mindset: Trust Must Be Grounded

In a program, information can come from:

- HTTP requests, WebSockets, message queues, or events emitted by other systems.
- JSON, YAML, or CSV files, environment configuration, or user input.
- A database containing rows persisted by older application versions.
- Caches, third-party tools, plugins, or invoked libraries.
- An internal module lacking a shared contract or callable from unchecked JavaScript.

All of these sources can contain structures, types, or values that violate a function's assumptions. **An internal source does not automatically mean data is valid**: earlier bugs, schema changes, historical data, or delayed synchronization can still break invariants.

Suppose a service receives:

```json
{
  "orderId": "DH-204",
  "lines": [
    {
      "sku": "SP-01",
      "quantity": "2",
      "unitPriceVnd": 15000
    }
  ]
}
```

This JSON syntax is valid. However, if the contract requires `quantity` to be a positive integer, `"2"` is a **string**, not an integer. `JSON.parse` only creates JavaScript values; it does not verify the meaning of `quantity`.

An assertion like "the data in `order` has type `Order`" is only trustworthy when backed by **validation evidence** or produced through a source governed by an active contract.

### 2.1. Valid at which level?

Four levels must be distinguished:

| Level | Question | Illustration |
| --- | --- | --- |
| **Syntactically valid** | Can the data be decoded according to the format? | String is valid JSON |
| **Structurally and type valid** | Are required fields present, properly typed, and properly nested? | `lines` is an array; `quantity` is a number |
| **Domain and semantically valid** | Do fields satisfy published invariants? | Positive integer quantity, matching SKU pattern, total within limits |
| **Contextually valid right now** | Does the caller have permission, does the SKU still exist, does state permit it? | User has permission to edit the order; product is sellable |

An object that passes structural checks **is not necessarily** permitted to place an order. Conditions such as inventory or permissions depend on external data and evaluation time. Therefore, give the validated result a clear name such as `DecodedOrder` rather than an overly broad label like "completely safe data."

## 3. Trust Boundaries and Conversion Flow

A pipeline can be described as follows:

```mermaid
flowchart LR
    A["Untrusted external data"] --> B["Size limits + parse"]
    B --> C["Validate schema / types / domains"]
    C --> D["Normalize per rules"]
    D --> E["Validated domain data"]
    E --> F["Check context and permissions"]
    F --> G["Business transformation"]
    G --> H["I/O or result"]
    C --> X["Structured errors"]
    F --> X
```

In a small implementation, steps may be combined inside one decode function, but **logical responsibilities must stay distinct**:

1. **Pre-parse limits:** reject oversized payloads or inputs exceeding limits. Enforce byte limits at the HTTP server/gateway or stream reader when possible.
2. **Parse:** convert bytes/strings into structured values. Failures here are format errors, not business errors.
3. **Validate:** check fields, types, domains, element counts, and cross-field relationships.
4. **Normalize:** perform only contract-approved conversions, such as trimming surrounding whitespace on codes; avoid silently "fixing" bad data.
5. **Construct domain model:** return a value with explicit invariants; this is the boundary from untrusted data to **valid data for the next stage**.
6. **Check context and permissions:** verify facts not derivable from the payload alone, such as order state, user permissions, or registered products.
7. **Transform and I/O:** operate on the valid model; keep side-effecting locations explicit.

Key point: **data validation is a transformation that can fail** (*partial function*). Its output should explicitly represent both success and failure.

## 4. Running Example: Order Contract

Suppose a system receives an order with an order ID and a list of order lines. This lesson uses an illustrative contract:

| Field | Post-validation type | Constraints | Meaning |
| --- | --- | --- | --- |
| `orderId` | String | After trimming whitespace, length 1–64 chars | Order identifier in the example API |
| `lines` | List of order lines | From 1 to 1,000 elements | Ordered products |
| `sku` | String | After trimming whitespace, matches `^[A-Z0-9-]{1,32}$` | Product code with uppercase letters, digits, hyphens |
| `quantity` | Safe integer | From 1 to 1,000 | Product quantity |
| `unitPriceVnd` | Safe integer | From 0 to 1,000,000,000 | Unit price in VND |
| Total amount | Safe integer | Sum of products must not exceed precision range | Pre-tax, pre-fee, pre-discount total |

These are **illustrative bounds** for this lesson, not universal standards for every sales system. If a project handles larger orders, multiple currencies, or post-discount prices, adjust the contract accordingly.

Valid sample order:

```json
{
  "orderId": "DH-204",
  "lines": [
    { "sku": "SP-01", "quantity": 2, "unitPriceVnd": 15000 },
    { "sku": "SP-02", "quantity": 1, "unitPriceVnd": 20000 }
  ]
}
```

Subtotal before adjustments:

\[
T = 2 \times 15.000 + 1 \times 20.000 = 50.000 \text{ VND}
\]

This data **does not yet prove** that `SP-01` exists in the catalog, that stock is available, or that the sender has permission to create orders. Those conditions must be checked separately at the business/authorization layer.

## 5. Do Not Use Type Casting Instead of Validation

In TypeScript, we can declare:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  orderId: string;
  lines: ReadonlyArray<OrderLine>;
}>;
```

TypeScript types help catch many bugs **before runtime**, but they do not stop an HTTP client from sending arbitrary payloads. The following snippet is a design flaw:

```ts
const raw = JSON.parse(requestBody);
const order = raw as Order; // Asserts type only; does not check data.
```

If `quantity` is a string, TypeScript does not convert it to a number. `as Order` performs no runtime check; subsequent arithmetic can produce unexpected results.

A safer interface is:

```ts
function validateOrder(input: unknown): Result<Order> {
  // Perform runtime checks and construct an Order value,
  // or return structured errors.
}
```

With `unknown`, calling code is forced to **narrow types** before reading properties. This prevents unverified assumptions from propagating into other functions.

### 5.1. How do `any` and `unknown` differ?

```ts
function unsafe(value: any) {
  // TypeScript usually allows this; can fail at runtime.
  return value.lines[0].quantity;
}

function safer(value: unknown) {
  // Type error if checks are skipped:
  // return value.lines[0].quantity;
  return typeof value === "object" && value !== null;
}
```

`unknown` does not make data valid by itself. It prevents authors from **treating a value as a known structure before checking it**.

### 5.2. `readonly` does not freeze objects at runtime

`Readonly<T>` and `ReadonlyArray<T>` prevent many assignments in type-checked TypeScript code, but they do not create copies or call `Object.freeze`. If you must guarantee immutability as data moves across modules or workers, design ownership, copying, freezing where appropriate, or use structures with true immutability guarantees.

## 6. Designing Validation Output: Success or Explicit Errors

Rather than returning `null` for all failures or throwing vague exceptions, a decoder can return a **discriminated union**:

```ts
type Issue = Readonly<{
  path: string;
  code: "TYPE" | "REQUIRED" | "RANGE" | "FORMAT";
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<Issue> }>;
```

Example error:

```json
{
  "ok": false,
  "issues": [
    {
      "path": "$.lines[0].quantity",
      "code": "TYPE",
      "message": "Integer required"
    },
    {
      "path": "$.lines[1].sku",
      "code": "FORMAT",
      "message": "SKU has invalid format"
    }
  ]
}
```

Advantages:

- Callers must check the `ok` branch before accessing `value`.
- Stable error codes keep UIs, logs, and error analytics consistent.
- Paths pinpoint the invalid part of the data, helpful for forms and APIs.
- No need to echo raw payloads into error messages, reducing the risk of leaking sensitive information in logs.

You can choose **fail fast** (stop on the first error) or **collect errors** (gather multiple errors) depending on needs. Collecting errors helps users fix everything at once, but requires capping how many errors can be returned on large or malicious inputs.

## 7. Complete TypeScript Decoder

The snippet below assumes the input is a value obtained from JSON or a source needing validation. The decoder checks structure, numeric ranges, and a clearly specified normalization: `trim()` surrounding whitespace on `orderId` and `sku`.

### 7.1. Object check helper

```ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}
```

This condition excludes `null` and arrays. It fits the example of processing values from JSON; if receiving arbitrary JavaScript objects with getters, Proxies, Dates, or special prototypes, establish explicit policies for that input source. `isRecord` **does not yet validate** any internal fields.

### 7.2. Validating the full order

Place the following in the same file as `Order`, `OrderLine`, `Issue`, `Result`, and `isRecord` above:

```ts
function validateOrder(input: unknown): Result<Order> {
  const issues: Issue[] = [];

  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "TYPE",
        message: "Order must be an object"
      }]
    };
  }

  const rawId: unknown = input.orderId;
  const orderId =
    typeof rawId === "string" ? rawId.trim() : "";

  if (typeof rawId !== "string") {
    issues.push({
      path: "$.orderId",
      code: "TYPE",
      message: "String required"
    });
  } else if (orderId.length < 1 || orderId.length > 64) {
    issues.push({
      path: "$.orderId",
      code: "RANGE",
      message: "Order ID length must be from 1 to 64"
    });
  }

  const rawLines: unknown = input.lines;
  const lines: OrderLine[] = [];

  if (!Array.isArray(rawLines)) {
    issues.push({
      path: "$.lines",
      code: "TYPE",
      message: "Order lines list required"
    });
  } else if (rawLines.length < 1 || rawLines.length > 1000) {
    issues.push({
      path: "$.lines",
      code: "RANGE",
      message: "Number of order lines must be from 1 to 1000"
    });
  } else {
    for (let i = 0; i < rawLines.length; i++) {
      const row: unknown = rawLines[i];
      const prefix = "$.lines[" + i + "]";

      if (!isRecord(row)) {
        issues.push({
          path: prefix,
          code: "TYPE",
          message: "Order line must be an object"
        });
        continue;
      }

      const rawSku: unknown = row.sku;
      const sku =
        typeof rawSku === "string" ? rawSku.trim() : "";

      const rawQuantity: unknown = row.quantity;
      const quantity =
        typeof rawQuantity === "number" ? rawQuantity : NaN;

      const rawPrice: unknown = row.unitPriceVnd;
      const unitPriceVnd =
        typeof rawPrice === "number" ? rawPrice : NaN;

      const skuValid =
        typeof rawSku === "string" &&
        /^[A-Z0-9-]{1,32}$/.test(sku);
      const quantityValid =
        Number.isSafeInteger(quantity) &&
        quantity >= 1 && quantity <= 1000;
      const priceValid =
        Number.isSafeInteger(unitPriceVnd) &&
        unitPriceVnd >= 0 &&
        unitPriceVnd <= 1_000_000_000;

      if (!skuValid) {
        issues.push({
          path: prefix + ".sku",
          code: typeof rawSku === "string" ? "FORMAT" : "TYPE",
          message: "SKU must have 1–32 chars A–Z, 0–9, or -"
        });
      }
      if (!quantityValid) {
        issues.push({
          path: prefix + ".quantity",
          code: typeof rawQuantity === "number" ? "RANGE" : "TYPE",
          message: "Quantity must be an integer from 1 to 1000"
        });
      }
      if (!priceValid) {
        issues.push({
          path: prefix + ".unitPriceVnd",
          code: typeof rawPrice === "number" ? "RANGE" : "TYPE",
          message: "Unit price must be an integer from 0 to 1 billion VND"
        });
      }

      if (skuValid && quantityValid && priceValid) {
        lines.push({ sku, quantity, unitPriceVnd });
      }
    }
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { orderId, lines }
  };
}
```

### 7.3. Why does this code control the boundary effectively?

1. **Input is `unknown`.** Never reads fields via type assertions before verifying an object.
2. **Checks every field.** A string `"2"` is never silently treated as the number `2`.
3. **Checks safe integers.** `NaN`, `Infinity`, floating-point numbers, and integers beyond safe precision are all rejected.
4. **Bounds element counts.** Prevents a million-line array from running through the example's validation loop.
5. **Deliberate normalization.** `trim()` is applied to the two code fields; lowercase is not silently converted to uppercase.
6. **No partial success output.** If any issue exists, the result contains no `Order`; valid objects are built strictly from checked values.
7. **Typed output model.** Downstream computations do not need to keep inspecting each field's type.

This decoder uses a policy of **ignoring unrecognized fields** on objects. If the contract requires rejecting unknown fields, add key-set checks for both the order and each line, or use a schema library configured in strict mode. The choice must stay consistent across services.

This is an illustrative structural and domain decoder; it does not yet include database order ID uniqueness checks, inventory checks, user permissions, or price-source verification. Those constraints belong to contextual validation.

### 7.4. Using with real JSON

```ts
function parseJsonOrder(text: string): Result<Order> {
  let value: unknown;

  try {
    value = JSON.parse(text);
  } catch {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "FORMAT",
        message: "Content is not valid JSON"
      }]
    };
  }

  return validateOrder(value);
}

const payload = JSON.stringify({
  orderId: "DH-204",
  lines: [
    { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
    { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
  ]
});

const result = parseJsonOrder(payload);

if (result.ok) {
  console.log(result.value.orderId); // DH-204
  console.log(result.value.lines.length); // 2
} else {
  console.log(result.issues);
}
```

In a production application, **input byte limits must be enforced before or while reading the payload**, rather than waiting until after `JSON.parse`. Besides line count limits, also control total payload length, field count, node count, and document depth.

## 8. From Validated Objects to Business Transformations

Once we have an `Order` after validation, computing the subtotal can focus on a single task:

```ts
function calculateSubtotalVnd(order: Order): number {
  let total = 0;

  for (const line of order.lines) {
    const amount = line.quantity * line.unitPriceVnd;
    const next = total + amount;

    if (!Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(next)) {
      throw new RangeError(
        "Subtotal exceeds safe integer range"
      );
    }

    total = next;
  }

  return total;
}

const decoded = parseJsonOrder(payload);

if (!decoded.ok) {
  console.log(decoded.issues);
} else {
  console.log(calculateSubtotalVnd(decoded.value)); // 50000
}
```

Within the bounds of the example problem, even the maximum possible total is smaller than the safe integer range:

\[
1000\ \text{lines} \times 1000\ \text{items/line}
\times 1.000.000.000\ \text{VND/item}
= 1.000.000.000.000.000\ \text{VND}
\]

`1,000,000,000,000,000` is smaller than `Number.MAX_SAFE_INTEGER` (9,007,199,254,740,991), so the integers in this example can be represented accurately using JavaScript `number`. The function still checks for overflow to state intent clearly and remain safe if input bounds change later.

**Design problem solved:** the pricing loop does not need to handle `null`, numeric strings, mistyped lists, or malformed SKUs. Those cases were already verified at the boundary. This separation makes transformations easy to test and reduces repetitive validation branches.

### 8.1. Why don't we re-check everything from scratch?

If `calculateSubtotalVnd` is an internal function receiving only `Order` values created by the decoder within controlled scope, we can rely on established invariants. If the function can instead be called from untyped JavaScript, plugins, or receive mutable objects, the trust level changes; then we must decide what defenses to add at that new boundary.

**Trust is a property of a contract and data path, not merely of a type name.**

### 8.2. Validation does not equal immutability

An already-validated object can still be mutated at runtime if a writable reference exists. For data shared across tasks, specify:

- Who owns the value after validation?
- Is a copy made when passing across modules?
- Are read-only structures, snapshots, or runtime freezing used?
- Are any in-place updates allowed for performance optimization?
- If data is mutated, does the "already validated" status still apply to the new value?

For instance, if a module writes `line.quantity = -1` after validation, the earlier invariant is broken. `Readonly` types in TypeScript help restrict mistakes in type-checked code, but do not replace runtime ownership rules.

## 9. Cases Commonly Misunderstood

### 9.1. Missing fields, `null`, and empty values

The following three inputs carry different meanings:

```json
{}
```

```json
{"orderId": null}
```

```json
{"orderId": ""}
```

- **Missing field:** the `orderId` property is absent.
- **Null:** the sender explicitly supplies `null`.
- **Empty string:** right string type, but fails length constraints.

The decoder can return distinct error codes to aid diagnostics; in the example above, all three fail to produce a valid order. When designing an API, explicitly decide which fields are **optional**, which are **nullable**, and whether default values are permitted.

An expression like `value || defaultValue` easily blurs the distinction among `0`, `false`, empty strings, and missing values. Only use `??` or logical defaults when contract rules confirm it.

### 9.2. Converting strings to numbers

`Number("2")` returns `2`, whereas `Number("")` and `Number(" ")` return `0`. Other strings may be interpreted using numeric syntax unsuitable for business logic.

If legacy-version inputs provide `quantity` as a string, write a **legacy-version decoder** with strict conversion rules (for instance, accepting only decimal digits without extra whitespace, within defined numeric bounds), and map to the unified `Order`. Do not scatter `Number(value)` into every computation and treat that as validation.

### 9.3. Floating-point numbers, large integers, and monetary amounts

In JavaScript:

- `number` can be fractional, `NaN`, or infinite.
- An integer exceeding `Number.MAX_SAFE_INTEGER` can lose precision.
- Using `Float32Array` to hold VND amounts can lose exact values.
- Converting decimal strings to binary floats with improper rounding can introduce discrepancies in financial calculations.

For large price ranges or multiple currencies, design a suitable numeric representation: integers in the smallest currency unit, large integers with an explicit JSON serialization contract, or exact decimal libraries with published rounding rules. Never use type casts to "fix" out-of-range cases.

### 9.4. Unknown fields, duplicate keys, and dangerous keys

Inputs may contain new fields, misspelled fields, or keys that cause problems when merged into objects:

```json
{
  "orderId": "DH-204",
  "lines": [],
  "unexpected": true
}
```

The contract can choose to **reject unknown fields**, **ignore unknown fields**, or **retain them in a bounded extension bag**. Each choice affects API evolvability and typo risks.

JSON text can also contain **duplicate keys** in the same object. Many parsers, including JavaScript's `JSON.parse`, keep the last value; if an application needs to detect duplicate keys to protect a contract, it must check at the parser/reader layer before that information is lost.

Keys such as `__proto__`, `constructor`, and `prototype` must be handled carefully when assigning or merging objects. `JSON.parse` does not automatically cause prototype pollution, but uncontrolled merging of external data can introduce vulnerabilities. Restrict key sets, check own-property ownership, and avoid deep-merging external payloads into privileged configurations.

### 9.5. Individually valid items that fail at the collection level

Every order line may be valid while the order as a whole violates the contract:

- Two lines share the same SKU when policy forbids duplicate SKUs.
- Total quantity exceeds order limits.
- Too many lines are included.
- Order ID collides with an existing order.
- A product is not sold in the user's selected region.

Cross-field, cross-line, and cross-entity invariants must be checked at the appropriate level. Never check only individual fields and conclude the entire document is business-valid.

## 10. Validation, Normalization, and Authorization Cannot Replace Each Other

An API example handling an order edit request:

```text
request body                 → parse + validate
orderId, quantity, SKU valid → check edit permission
order state allows editing   → check inventory / price
all conditions met           → write transaction / emit event
```

**Schema validation** checks structure and data domains. **Business validation** checks domain rules. **Authorization** checks whether the calling principal has permission on the target object and action.

A structurally valid order may still be rejected because the user lacks permission to edit that order. That is an authorization error and should not be presented as a `quantity` error.

### 10.1. Checks that can become stale over time

Suppose at 10:00, the system confirms inventory has 2 units; by 10:01, inventory is decremented by another transaction. The prior check result **does not guarantee** the later transaction remains valid.

For invariants involving shared state, you may need transactions, locking, optimistic concurrency, or re-checking close to write time. Do not slap a "validated" label on data and assume it remains true forever across mutable sources.

### 10.2. Distinguishing decoded objects from authorized commands

Two logical types can be separated:

```ts
type CreateOrderInput = Readonly<{
  orderId: string;
  lines: ReadonlyArray<OrderLine>;
}>;

type AuthorizedCommand = Readonly<{
  input: CreateOrderInput;
  actorId: string;
  authorizationCheckedAt: number;
}>;
```

This is only an **illustrative representation** of stages. Do not rely on an object named `AuthorizedCommand` to replace real authorization checks or re-checks when state changes. To prevent spoofing of "checked" state in a real program, control where that type can be constructed, its lifetime, and access to write operations.

## 11. Using Schemas: A Tool to Clarify Contracts

For JSON data, a schema such as JSON Schema can describe structure and basic bounds. Below is an **illustrative draft 2020-12 schema**, matching the example contract in section 4 except that trimming happens during normalization:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "lines"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "lines": {
      "type": "array",
      "minItems": 1,
      "maxItems": 1000,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity", "unitPriceVnd"],
        "properties": {
          "sku": {
            "type": "string",
            "pattern": "^[A-Z0-9-]{1,32}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 1000
          },
          "unitPriceVnd": {
            "type": "integer",
            "minimum": 0,
            "maximum": 1000000000
          }
        }
      }
    }
  }
}
```

**Important note:** The schema above applies to **pre-normalization data**, so it will reject a SKU with surrounding whitespace, whereas the `validateOrder` decoder in section 7 accepts it after `trim()`. In addition, the schema rejects unknown fields while the sample decoder ignores them. This illustrates that **two implementations of "the same contract idea" are not necessarily equivalent**.

To unify them, choose one of two policies and state it explicitly:

1. **Strict validate before normalize:** reject inputs containing extra whitespace or unknown fields; give decoder and schema identical rules.
2. **Normalize before validate:** allow approved transformations, such as trimming, then validate canonical data; still publish unknown-field handling and avoid silently fixing invalid values.

Never run two validators with conflicting policies and treat all "validated" data as identical. Contract tests must verify that **the same input yields the same accept or reject decision**.

### 11.1. What can a schema solve, and what can it not?

Schemas are useful for verifying required fields, types, domains, string patterns, and nested structure. However, many rules need separate handling:

- Whether an order ID is unique across the system.
- Sender permissions.
- Whether a SKU exists in the product catalog.
- Whether totals require promotional, tax, or exchange-rate rules.
- Business constraints that must be checked transactionally or against real-time data.

A schema is part of a contract; **it is not the entirety of business logic**.

## 12. Evolving Versions Without Breaking the Processing Core

An API may have multiple versions. For example, v1:

```json
{
  "schemaVersion": 1,
  "orderId": "DH-204",
  "lines": [
    { "sku": "SP-01", "quantity": "2", "unitPriceVnd": 15000 }
  ]
}
```

And v2:

```json
{
  "schemaVersion": 2,
  "orderId": "DH-204",
  "lines": [
    { "sku": "SP-01", "quantity": 2, "unitPriceVnd": 15000 }
  ]
}
```

Do not make every pricing function ask whether `quantity` is a string or a number. A cleaner pipeline:

```mermaid
flowchart LR
    A["Payload v1"] --> B["Decoder v1"]
    C["Payload v2"] --> D["Decoder v2"]
    B --> E["Unified Order model"]
    D --> E
    E --> F["Shared business processing"]
```

For v1, a decoder can accept **decimal integer strings under strict rules**; for v2, it requires actual integers. Both construct `Order` only after checking domains, integers, and units.

Watch out for:

- Declaring a version field does not guarantee the payload matches that version.
- Do not let decoders guess indefinitely from field presence unless specified by the contract.
- When adding optional fields, check whether older receivers reject unknown fields.
- When changing units or field meanings, establish a migration strategy and traceability.
- When changing monetary representations, preserve arithmetic precision and unit semantics.

Long-lived stored data such as events or historical records also need rules for reading old versions. "Already saved in the database" does not automatically upgrade an old contract into a new one.

## 13. Converting Dynamic Data to Computation-Friendly Representations

One benefit of early validation is that processing code can choose an appropriate data layout without repeating type checks.

Suppose we need to compute revenue across many orders. Once we have a validated list of order lines, the program can convert numeric fields into columnar form:

```text
JSON input
    |
    v
Check contract, normalize
    |
    v
Valid List<OrderLine>
    |
    +--> Business interface / API
    |
    +--> Convert to quantity and price arrays
                |
                v
          Batch calculation scan
```

### 13.1. Post-validation SoA example

```ts
type LineColumns = Readonly<{
  quantity: Uint16Array;
  priceVnd: Uint32Array;
}>;

function toLineColumns(order: Order): LineColumns {
  const count = order.lines.length;
  const quantity = new Uint16Array(count);
  const priceVnd = new Uint32Array(count);

  for (let i = 0; i < count; i++) {
    const line = order.lines[i];

    // Validated domains: 1..1000 and 0..1e9.
    // Both domains fit within the bounds of
    // Uint16 and Uint32 respectively.
    quantity[i] = line.quantity;
    priceVnd[i] = line.unitPriceVnd;
  }

  return { quantity, priceVnd };
}

function sumColumns(columns: LineColumns): number {
  const { quantity, priceVnd } = columns;
  if (quantity.length !== priceVnd.length) {
    throw new Error("Both columns must have the same element count");
  }

  let total = 0;
  for (let i = 0; i < quantity.length; i++) {
    total += quantity[i] * priceVnd[i];
    if (!Number.isSafeInteger(total)) {
      throw new RangeError("Total exceeds safe integer limit");
    }
  }
  return total;
}
```

**Why validate before creating typed arrays?** Typed arrays perform language-defined numeric conversions on assignment, which can truncate fractions or wrap/alter out-of-range values if unchecked. For example, assigning a negative or oversized number into an unsigned integer type yields a value different from the original. Only after validating domains does the physical layout remain faithful to business data.

This is **Structure of Arrays (SoA)** for two numeric fields. It can improve locality when scanning uniform data, but you must account for array allocation, memory, and conversion costs. Never claim SoA is always faster than an array of records.

### 13.2. Do not turn runtime types into hidden business constraints

A dangerous decision is picking `Uint8Array` for quantity purely to save RAM without checking the contract. If `quantity=300`, assigning into an unsigned 8-bit integer will not preserve the value 300.

Proper design requires one of two paths:

1. Choose a type wide enough to hold the entire valid value domain.
2. Change and publish the domain contract, ensuring all producers and consumers agree.

**Data layout must serve the contract**, not silently alter it.

## 14. Contract Validation in Batch and Stream Processing

A service may receive a batch of thousands of events from a message queue. Each event is untrusted upon arrival. Two common policies exist:

| Policy | Behavior | Suitable when |
| --- | --- | --- |
| **Atomic batch** | If one item fails, reject the entire batch | Whole-batch integrity is required; items depend on each other |
| **Partial acceptance** | Accept valid items, record errors for invalid ones | Items are independent; high stream throughput is needed |

No single policy fits every application. A batch of financial transactions with batch-wide constraints differs from independent sensor readings.

### 14.1. Batch processing result pattern

```ts
type BatchItemResult =
  | { index: number; ok: true; value: Order }
  | { index: number; ok: false; issues: ReadonlyArray<Issue> };

function validateOrderBatch(values: readonly unknown[]): BatchItemResult[] {
  return values.map((value, index) => {
    const result = validateOrder(value);
    return result.ok
      ? { index, ok: true, value: result.value }
      : { index, ok: false, issues: result.issues };
  });
}
```

Results tagged with `index` tell callers which elements failed. However, do not automatically persist all valid items to the database if the transaction requires whole-batch atomicity. When side effects occur, specify idempotency, ordering, retry behavior, and partial-failure handling.

### 14.2. Considerations for continuous data streams

- **Batch size limits:** prevent payloads from exhausting memory.
- **Backpressure:** throttle or slow intake when arrival rate exceeds processing rate.
- **Duplicates:** design event keys or deduplication to avoid double writes.
- **Ordering:** distinguish arrival order, event generation order, and object versions.
- **Late-arriving events:** define recomputation windows or rejection policies.
- **Error messages:** write to a *quarantine* area or dead-letter queue with proper access control and retention.
- **Observability:** track schema error rates, common error codes, source versions, validation latency, and rejected record counts.

When aggregating or grouping, feed only validated items into the processing core. A batch optimization can reduce orchestration overhead, but must not alter the contract's accept/reject decisions.

## 15. Validation, ECS, and SIMD: Connection to Performance

Data Oriented Programming is also concerned with reducing mutable state, organizing data flow, and evaluating performance based on memory layout.

### 15.1. ECS

In Entity–Component–System, components usually have stable data types such as `Position {x,y}` or `Velocity {vx,vy}`. If components are created from JSON, game save files, or network data, validate contracts **before inserting them into component stores**.

For example, `x` and `y` must be finite numbers within simulation bounds. Allowing `NaN` into a position system can propagate invalid values across many entities in later calculations. This is much harder to debug than rejecting bad values at the boundary.

Some systems update components in place for performance. Invariants must be maintained across those updates; the fact that "a component once passed validation" does not guarantee it remains valid after every transformation.

### 15.2. SIMD and locality

After validation, uniform numeric data can be placed in contiguous arrays to improve linear access and enable certain vectorization techniques.

However:

- SIMD (*Single Instruction, Multiple Data*) depends on the algorithm, compiler/runtime, and hardware.
- Using a typed array **does not prove** code executes via SIMD.
- `Float32Array` has different precision errors than double-precision floats; precision requirements must be verified.
- Validation, conversion, and allocation costs can outweigh loop costs if data is processed only once.

Therefore, benchmark both the **compute kernel** and the **entire pipeline** from ingestion to output.

### 15.3. Do not let optimizations break contracts

In high-performance systems, validation and transformation can be fused into a single pass to reduce allocations, provided these properties hold:

- No unvalidated value drives dangerous actions.
- Errors still clearly identify their source and handling.
- Partial results are not published when policy demands atomicity.
- Numeric conversions preserve domains and units.
- Corrupted records do not corrupt the state of valid records.

An effective design must be **both correct and fast** against measured targets.

## 16. Validation Cost and How to Measure Properly

Validation has a cost, yet removing it can cause bugs to surface where they are hardest to diagnose. The goal is to **measure and place that cost appropriately**.

### 16.1. Metrics to measure

| Metric | Meaning | Question |
| --- | --- | --- |
| Parse latency | Format decoding time | Is the payload too large or deeply nested? |
| Validation latency | Schema and domain check time | Are we checking the same data repeatedly? |
| Error rate | Rejection rate by reason | Which producer is sending invalid data? |
| Throughput | Records processed per second | Is the validation layer a bottleneck? |
| Peak memory | Peak memory usage | Are too many data copies being allocated? |
| End-to-end latency | From receipt to output | How much do batching, I/O, and auth checks take? |
| Conversion cost | Cost to convert AoS/SoA layout | Is it amortized across multiple scans? |
| Tail latency (p95/p99) | Latency in slow percentiles | Are GC, outlier payloads, or hot locks occurring? |

When benchmarking, hold sample data, value distributions, error rates, code version, environment, and iteration counts constant. A dataset containing only spotless inputs will not reflect the cost of constructing error messages, size checks, or complex schema branches.

### 16.2. Two measurement scopes to separate

1. **Decoder-only:** from `unknown` to `Result<Order>`, measuring validation/normalization cost.
2. **End-to-end:** from payload receipt to computation and completion, including parsing, validation, authorization, layout conversion, and I/O if applicable.

If a summation algorithm is very fast while parsing/validation takes most of the time, SIMD optimization in the summation loop may yield only a small improvement for the whole request. If a dataset is validated once and scanned hundreds of times, validation cost amortizes differently.

## 17. Testing Trust Boundaries

Decoder tests should focus on the **contract**, not merely check that code runs without throwing an exception.

### 17.1. Minimum test matrix

| Test group | Input | Expected outcome |
| --- | --- | --- |
| Basic valid | Two lines, valid quantities and prices | `ok=true`, total 50,000 VND |
| Non-object root | `null`, number, array | Reject root structure |
| Missing fields | Missing `orderId` or `lines` | Reject |
| Wrong type | `quantity: "2"` | Reject |
| Out of domain | `quantity: -1`, `unitPriceVnd: -5` | Reject |
| Fractional number | `quantity: 1.5` | Reject |
| Non-finite | `NaN`/`Infinity` in direct JS input | Reject |
| Empty array | `lines: []` | Reject |
| Too many lines | 1,001 lines | Reject before iterating items |
| Bad SKU pattern | `sku: "sp 01"` | Reject |
| Allowed normalization | `sku: " SP-01 "` | Accept and trim per decoder policy |
| Upper bound | `quantity=1000`, `unitPriceVnd=1_000_000_000` | Accept if allowed by contract |
| Malformed JSON | Missing brace or comma | Return parse error |
| Unknown field | `extra: true` | Depends on strict vs. ignore policy; test the chosen behavior |
| Authorization behavior | Valid data but caller lacks permission | Reject at authorization layer |

`NaN` and `Infinity` cannot appear literally as numbers in **valid JSON text**, but they can appear if `validateOrder` receives direct JavaScript values. Distinguish both entry paths when designing tests.

### 17.2. Simple TypeScript test example

Assuming the functions defined in section 7:

```ts
const validOrder = {
  orderId: "DH-204",
  lines: [
    { sku: "SP-01", quantity: 2, unitPriceVnd: 15000 },
    { sku: "SP-02", quantity: 1, unitPriceVnd: 20000 }
  ]
};

const accepted = validateOrder(validOrder);
if (!accepted.ok) {
  throw new Error("Valid order was rejected");
}
if (calculateSubtotalVnd(accepted.value) !== 50000) {
  throw new Error("Wrong subtotal");
}

const invalidOrder = {
  orderId: "DH-205",
  lines: [
    { sku: "SP-01", quantity: "2", unitPriceVnd: 15000 }
  ]
};

const rejected = validateOrder(invalidOrder);
if (rejected.ok) {
  throw new Error("Wrongly typed input was accepted");
}
if (!rejected.issues.some(
  (issue) => issue.path === "$.lines[0].quantity"
)) {
  throw new Error("Missing error location info");
}
```

### 17.3. Property-based testing

In addition to fixed examples, you can generate valid data according to the contract and verify invariants such as:

- Every `Order` returned by the decoder with `ok=true` has 1 to 1,000 lines.
- Every line has quantity and unit price within allowed domains.
- Subtotal is non-negative.
- Converting `Order` to a columnar representation does not alter the subtotal.
- For the same valid input, pure transformations yield the same output.
- Inputs with wrong types or out-of-range values never yield `ok=true`.

With randomly generated data, fix the seed and save minimal failing cases; explicitly construct dangerous boundary cases to ensure they are always tested.

## 18. Review Checklist for Production Rollout

Before allowing a new data source to invoke business functionality, review in order:

1. **Source and trust scope:** where does input come from, and could it be mistyped or mutated while in use?
2. **Contract:** what are the field names, types, domains, units, max counts, version, and null/optional rules?
3. **Resource limits:** how many bytes, what depth, item count, timeout, and error count are allowed?
4. **Parse and normalize:** which conversions are allowed? Do any lose information or alter meaning?
5. **Validate:** which single boundary is responsible for producing data with clear invariants?
6. **Contextual checks:** what permissions, state, inventory, or reference lookups remain?
7. **Post-validation ownership:** who may modify values? What invalidates a validation result?
8. **Errors and observability:** do errors have clear codes, paths, and handling without logging sensitive data?
9. **Batching and performance:** does a hot calculation need another layout? Is conversion overhead justified?
10. **Testing and evolution:** are there contract tests, boundary cases, legacy data tests, and a versioning strategy?

A concise summary template for design docs:

```text
Boundary name: POST /orders
Source: Untrusted HTTP client
Format: JSON; byte limit at HTTP layer
Schema: Order v2
Normalize: trim orderId and sku (published)
Validate: types, domains, line count, safe integer bounds
Output: Result<Order>
Context: check order creation permission; check SKU/inventory
Side effects: persist only when all conditions hold
Errors: code + path; do not log full payload
Lifecycle: decoded value scoped to a single request
Metrics: parse ms, validate ms, error rate, p95
Tests: valid, wrong types, boundary numbers, legacy data
```

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "`JSON.parse` succeeded so it is valid." | Fields may be missing, wrong type, or out of domain | Validate after parsing |
| "`as Order` turns data into `Order`." | Errors are delayed until computation | Accept `unknown` and decode at runtime |
| "Data comes from the database so it is trusted." | Legacy schemas or inconsistent data enter the core | Validate at appropriate boundaries and maintain migrations |
| "Having a TypeScript type means runtime immutability." | Objects can still be mutated | Manage ownership and copies as needed |
| "Just use `Number()` for numeric strings." | Unintended coercions, e.g., empty string becomes 0 | Specify input syntax and numeric domains explicitly |
| "Checking individual fields is enough." | Cross-field, inter-record, or contextual errors slip through | Check invariants at the appropriate level |
| "Schema confirms access permissions." | Users may operate on others' data | Separate authorization |
| "Checked inventory will never change." | Race condition on write | Transactions, synchronization, or re-checking |
| "Put raw data into typed arrays and fix it later." | Values get truncated, sign-flipped, or lose precision | Validate domains before changing layout |
| "Always collect all errors." | Large payloads waste CPU/RAM building errors | Cap payload size and error counts |
| "Using SoA means using SIMD." | Unsubstantiated performance claims | Measure workloads and verify execution behavior |
| "One decoder forever for all versions." | Old data is misinterpreted or inconsistently rejected | Versioned decoders/migrations |

## 20. Practice Exercises

### Exercise 1 — Distinguishing validity layers

A JSON payload has properly typed `orderId` and `lines`, but the SKU does not exist and the caller lacks permission to create orders. Identify which layer can accept the data, which layers must reject it, and why.

### Exercise 2 — Predicting decoder behavior

Given the contract and `validateOrder` in section 7, determine the outcome for:

- `quantity: "2"`.
- `quantity: 1.5`.
- `sku: " SP-01 "`.
- `sku: "sp-01"`.
- `unitPriceVnd: 0`.
- `lines: []`.
- `lines` with 1,001 valid elements.
- An extra `couponCode` field outside the illustrative contract.

For accepted cases, explain whether normalization occurs.

### Exercise 3 — Designing error results

An API receives 500 sensor records and 12 have an invalid temperature type. Sketch a result structure when the system accepts partial batches while preserving indices of bad records. In what situations would you reject the entire batch?

### Exercise 4 — Monetary values and numeric limits

A system raises the maximum unit price to `10^14` VND and allows 10,000 lines per order. Why can you no longer assume "the total amount is always a JavaScript safe integer"? Propose a representation and additional test cases.

### Exercise 5 — Validating before SoA

You convert `quantity` values into a `Uint8Array` to run a fast loop. The contract allows a maximum quantity of 1,000. Give an example where data is lost and two ways to fix it.

### Exercise 6 — API evolution

API v1 accepts `quantity` as a string of decimal digits; API v2 accepts an integer. Design a decoding flow so both versions share the same total-calculation function while still rejecting empty strings, negative numbers, and out-of-range values.

### Exercise 7 — Test design

Write a list of at least 10 test cases for a decoder receiving a user list where each user has `userId`, `email`, and `active`. State the invariants you choose and distinguish syntax, type, domain, duplicate, and contextual errors.

<details>
<summary>Answer hints</summary>

- **Exercise 1:** Syntax and structure may be valid; SKU existence checks and authorization must reject. A well-typed object does not prove the caller has permission or that items are valid in current state.
- **Exercise 2:** String `"2"`, float `1.5`, lowercase SKU, empty array, and 1,001-element array are rejected. SKU `" SP-01 "` is trimmed then accepted; price 0 is valid. `couponCode` is ignored under the example decoder's current policy (not stored in `Order`); with the strict schema in section 11, it would be rejected.
- **Exercise 3:** Return a list of succeeded items alongside an error list with `index`, `code`, and `path`. Reject the entire batch when one invalid item can violate a batch-wide invariant or when the transaction requires atomicity.
- **Exercise 4:** Potential totals reach `10^14 × quantity × 10,000`, exceeding `Number.MAX_SAFE_INTEGER` in many cases. Choose big integers or exact decimals, define serialization and overflow/unit checks; add upper-bound and rounding tests.
- **Exercise 5:** `quantity=300` exceeds `Uint8Array`'s max of 255 and wraps to 44 on assignment. Use `Uint16Array` to cover the domain, or update the contract max to 255 if business rules truly permit it and align all parties.
- **Exercise 6:** Dispatch decoder by version: v1 accepts only strings matching a checked decimal-integer pattern, v2 accepts only safe integer numbers; both map to a common `Order` model. The summation function only accepts this model.
- **Exercise 7:** Include malformed JSON, missing array, empty array if forbidden, wrong element type, missing `userId`, email failing published format, non-boolean `active`, duplicate `userId`, exceeding max items, overly long strings, properly formatted email with unverified domain, and unauthorized caller. Clearly note which checks are data checks and which require external systems.

</details>

## 21. Glossary and Conclusion

- **Untrusted data:** values without sufficient grounds to be used under a function's contract.
- **Trust boundary:** the point transferring responsibility between a data source and code operating under defined assumptions.
- **Parsing:** converting string/byte-encoded data into structured values.
- **Validation:** checking structure, types, domains, and invariants.
- **Normalization:** converting data to a uniform representation according to published rules.
- **Decoder:** a validating reader that accepts unknown data and returns a valid model or explicit errors.
- **Result / discriminated union:** a result type explicitly representing success or failure branches.
- **Invariant:** a condition that must hold at a defined stage of the data lifecycle.
- **Schema:** a specification of fields, types, value domains, and shape constraints.
- **Semantic validation:** business rules such as totals, relationships, or reference codes.
- **Authorization:** deciding which actor may perform which action on which data.
- **Ownership:** responsibility for mutating, sharing, and releasing data.
- **Data layout:** how values are organized in memory for access patterns.
- **Batch processing:** validating or computing multiple elements together in a single processing pass.
- **SIMD — Single Instruction, Multiple Data:** an execution mechanism applying an operation across multiple data elements.

When building data-oriented software, **do not start by assuming external data is already right**. Receive it through an explicit contract, validate and normalize it under published policies, construct a domain model with invariants, and only then pass data into transformations or performance-optimized layouts. Doing so keeps correctness controlled at boundaries, keeps processing simpler and more independent, and grounds decisions like batching, SoA layouts, ECS, or SIMD in actual workloads and measured evidence.
