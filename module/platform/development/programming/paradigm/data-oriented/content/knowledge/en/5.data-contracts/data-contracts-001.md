# Data Schemas and the Difference Between Shape and Valid Values

In **Data Oriented Programming (DOP)**, programs typically pass explicit data values between processing functions. To keep functions independent, easy to test, and low in mutable state, we must first agree on **data contracts**: what shape the data has, what values each field may take, and what conditions make the data meaningful in the business domain. That is the focus of the **Data Contracts** chapter.

A common mistake is seeing an object with all the expected fields and types and concluding that it is valid. In fact, `{ "quantity": -3 }` still has a numeric `quantity` field; an order may contain only positive numbers yet have a discount larger than the item subtotal. Correct shape is only one part of validity.

> **Key idea:** A *data schema* describes structure and can describe many value constraints. *Shape* is the part concerning fields, types, and how data is nested. A *valid value* is a value that satisfies **all rules applied in a specific context**, including rules that may lie outside the schema.

## 1. Shape, Schema, and Data Contracts

Three related concepts that are not completely identical:

| Concept | Question answered | Example |
|---|---|---|
| **Data shape** | What fields exist? What are the data types and nesting structure? | `quantity` is a number; `lines` is an array of records. |
| **Data schema** | Which structures and constraints are expressed systematically? | `quantity` must be an integer of at least `1`; `lines` has at least one element. |
| **Data contract** | What do the data producer and consumer commit to regarding meaning, validity, versioning, and error handling? | Unit price is in Vietnamese dong; no duplicate product codes within an order; modifications to paid orders are rejected. |

A **schema** can be written using JSON Schema, a type definition language, SQL constraints, a data interchange protocol, or structured documentation. We should not say "a schema only checks shape": many schema languages support `minimum`, `enum`, string lengths, or combinational rules. However, not every business constraint can be expressed or enforced effectively by a static schema.

For example, the format `2026-12-01T09:00:00Z` may satisfy ISO 8601 timestamp rules, but **from the format alone you cannot know** whether this timestamp is permitted for an ongoing transaction. Validity can depend on current state, the database, access permissions, or system time.

For DOP, describing these levels clearly helps processing functions receive meaningful inputs and avoids forcing every function to guess "how far the data has already been checked".

## 2. Running Example: Order Data

Suppose a system receives an order in JSON:

```json
{
  "orderId": "ORD-2026-042",
  "currency": "VND",
  "lines": [
    { "sku": "BOOK-01", "quantity": 2, "unitPriceDong": 150000 },
    { "sku": "PEN-02", "quantity": 3, "unitPriceDong": 20000 }
  ],
  "discountDong": 10000
}
```

The contract in this example specifies one line per `sku`, quantity as a **positive integer**, and unit price and discount as **non-negative integers** in Vietnamese dong. The pre-discount subtotal is `2 × 150,000 + 3 × 20,000 = 360,000` dong; the payable amount is `350,000` dong. Before allowing order confirmation, the system also needs to know whether the product codes exist and are sellable.

Let us distinguish the following cases:

| Input data | Basic shape | Validity under the contract |
|---|---|---|
| `"quantity": 2` | Correct number type | Valid if all other conditions are also satisfied. |
| `"quantity": "2"` | **Wrong** type (string instead of number) | Invalid, even though a human can read it as the number 2. |
| `"quantity": 0` | Correct number type | Invalid because quantity must be greater than 0. |
| `"quantity": 1.5` | Correct number type | Invalid because quantity must be an integer. |
| `"discountDong": 400000` | Correct number type | Invalid when the pre-discount subtotal is only 360,000 dong. |
| Two lines with duplicate `sku` | Correct array structure | Invalid under the "one line per SKU" rule. |
| Well-formatted `sku` not in catalog | Correct structure and possibly valid field rules | Business-invalid when checked against the catalog. |

Here, "basic shape" considers only field names and types. A complete schema can **automatically catch** `quantity: 0` via `minimum: 1`, but cannot automatically resolve all cross-field rules or rules requiring external data lookups.

## 3. Layers of Data Validation

Checks can be divided into multiple layers so we know where errors arise and who is responsible:

| Layer | Example questions | Common checking mechanisms |
|---|---|---|
| **Syntax/decoding** | Is the input string valid JSON? | JSON parser. |
| **Structure (shape)** | Does `lines` exist? Is `lines` an array? | Schema / runtime type check. |
| **Per-field values** | Is `quantity` a positive integer? Is `currency` equal to `VND`? | `minimum`, `enum`, field validator functions. |
| **Cross-field / collection constraints** | Is `discountDong <= subtotal`? Are all `sku` values unique? | Whole-record or whole-collection validation functions. |
| **Referential / contextual constraints** | Does the SKU exist, is it currently for sale, and does it belong to the right storefront? | Catalog lookup, data relationships, business policies. |
| **State and time** | Can a paid order still be modified? | Current state check and state transition rules. |
| **Consistency on write** | Do two concurrent requests create a duplicate `orderId`? | Unique keys, transactions, concurrency control. |

This is a **classification of responsibilities**, not a requirement that every layer must use a separate library. For instance, JSON Schema can handle both structure and many value constraints; SQL `CHECK` handles part of data checking on write; and transactions protect consistency when multiple requests run concurrently.

A value may be valid at an earlier layer yet invalid at a later layer. Therefore, "JSON parsed" or "matched the TypeScript type" must not be treated as a certificate of full validity.

## 4. Describing a Schema with JSON Schema

Here is an illustrative JSON Schema (draft 2020-12) for the **order creation input** in the example (omitting some complex constraints for readability):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "currency", "lines", "discountDong"],
  "additionalProperties": false,
  "properties": {
    "orderId": { "type": "string", "minLength": 1 },
    "currency": { "const": "VND" },
    "discountDong": { "type": "integer", "minimum": 0 },
    "lines": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity", "unitPriceDong"],
        "additionalProperties": false,
        "properties": {
          "sku": { "type": "string", "minLength": 1 },
          "quantity": { "type": "integer", "minimum": 1 },
          "unitPriceDong": { "type": "integer", "minimum": 0 }
        }
      }
    }
  }
}
```

In this example:

- `required` specifies mandatory fields; a field present in `properties` is **not mandatory by default** if omitted from `required`.
- `type` and `items` check structure; `minimum`, `minLength`, `minItems`, and `const` also constrain values.
- `additionalProperties: false` chooses a **closed** policy for unknown fields. This is an API contract design choice; for protocols needing flexible evolution, you can choose another policy and document compatibility rules clearly.
- `minLength: 1` does not reject whitespace-only strings; business requirements may call for trimming whitespace or checking separately.
- This schema **does not yet** check that `discountDong` does not exceed the order total, that lines have unique `sku` values, that SKUs are currently sellable, or that the order has not already been paid. `uniqueItems` (if added) compares **entire elements**, not uniqueness by a single `sku` field.

JSON Schema is a **declarative document** and requires an appropriate validator to execute. When using JavaScript, `number` has safe integer limits; `type: "integer"` in a schema does not replace numeric range checks in the application. For large monetary amounts or high-precision requirements, design an appropriate integer/decimal representation directly in the contract rather than assuming every JSON number is safe once converted to `number`.

## 5. Static Types Do Not Replace Runtime Validation

In TypeScript, we can describe the shape of an accepted order:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceDong: number;
}>;

type OrderDraft = Readonly<{
  orderId: string;
  currency: "VND";
  lines: readonly OrderLine[];
  discountDong: number;
}>;
```

However, the `number` type still allows `0`, `-5`, `2.75`, `NaN`, or unsafe integers; `string` still allows `""`. `readonly` helps control assignments during type checking but **does not lock objects at runtime**, and in particular does not validate data from the network or database.

When receiving JSON from outside, treat the data as `unknown` until it has been checked. A small, self-contained validator illustrates this boundary:

```ts
type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; errors: readonly string[] }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function isNonBlank(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function isMoney(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value >= 0;
}

function isQuantity(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value > 0;
}

function hasOnlyKeys(
  value: Record<string, unknown>,
  allowed: readonly string[]
): boolean {
  return Object.keys(value).every(key => allowed.includes(key));
}

function parseOrderDraft(raw: unknown): ParseResult<OrderDraft> {
  if (!isRecord(raw) || !hasOnlyKeys(raw,
    ["orderId", "currency", "lines", "discountDong"])) {
    return { ok: false, errors: ["Invalid order object"] };
  }

  const { orderId, currency, lines, discountDong } = raw;
  if (!isNonBlank(orderId) || currency !== "VND" ||
      !Array.isArray(lines) || !isMoney(discountDong)) {
    return { ok: false, errors: ["Invalid required field/type/value"] };
  }
  if (lines.length === 0) {
    return { ok: false, errors: ["Order must have at least one line"] };
  }

  const seenSku = new Set<string>();
  const parsedLines: OrderLine[] = [];
  let subtotalDong = 0;

  for (let i = 0; i < lines.length; i++) {
    const row: unknown = lines[i];
    if (!isRecord(row) ||
        !hasOnlyKeys(row, ["sku", "quantity", "unitPriceDong"]) ||
        !isNonBlank(row.sku) || !isQuantity(row.quantity) ||
        !isMoney(row.unitPriceDong)) {
      return { ok: false, errors: [`Line ${i + 1} is invalid`] };
    }
    if (seenSku.has(row.sku)) {
      return { ok: false, errors: [`Duplicate SKU: ${row.sku}`] };
    }

    const lineTotal = row.quantity * row.unitPriceDong;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(subtotalDong + lineTotal)) {
      return { ok: false, errors: ["Total exceeds safe integer limit"] };
    }

    seenSku.add(row.sku);
    parsedLines.push({
      sku: row.sku,
      quantity: row.quantity,
      unitPriceDong: row.unitPriceDong
    });
    subtotalDong += lineTotal;
  }

  if (discountDong > subtotalDong) {
    return { ok: false, errors: ["Discount exceeds subtotal"] };
  }

  return {
    ok: true,
    value: { orderId, currency, lines: parsedLines, discountDong }
  };
}
```

In the example above, the validator handles **shape**, **per-field values**, **uniqueness within an array**, **safe integer limits**, and **the relationship between discount and subtotal**. The policy of rejecting unknown fields aligns with the illustrative JSON Schema. The function returns a `ParseResult` instead of silently casting (`as OrderDraft`) or automatically converting the string `"2"` into the number `2`; if the product wants to allow conversion, that must be an explicitly documented normalization step.

This illustrative validator **cannot yet confirm whether a SKU is allowed for purchase**, does not protect `orderId` uniqueness across the entire database, and does not determine whether the user has permission to create an order. These are not flaws of separating schema from logic; they are responsibilities requiring a different context. In a real application, use a reliable validator, test error branches, and design error messages specific enough for users or loggers.

### After validation, computation functions become simple

```ts
function totalAfterDiscountDong(order: OrderDraft): number {
  const subtotal = order.lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceDong,
    0
  );
  return subtotal - order.discountDong;
}

const payload: unknown = {
  orderId: "ORD-2026-042",
  currency: "VND",
  lines: [
    { sku: "BOOK-01", quantity: 2, unitPriceDong: 150000 },
    { sku: "PEN-02", quantity: 3, unitPriceDong: 20000 }
  ],
  discountDong: 10000
};

const result = parseOrderDraft(payload);
if (result.ok) {
  console.log(totalAfterDiscountDong(result.value)); // 350000
} else {
  console.error(result.errors);
}
```

`totalAfterDiscountDong` is a pure transformation: it does not read the clock, connect to SQL, or mutate its input. This function **assumes the input already satisfies the contract**; a manually constructed or type-cast variable typed as `OrderDraft` can still hold invalid values. Therefore, data flow must be controlled so it passes through the validation step rather than treating type annotations as proof of actual checking.

## 6. Context- and State-Dependent Validity

An order may pass all checks above and still not be permitted to execute. For example:

- **Referential constraint:** `BOOK-01` does not yet exist in the product catalog.
- **Commercial constraint:** `PEN-02` has been discontinued, or the buyer is not permitted to purchase that item.
- **State constraint:** the order is in the `paid` state, so `quantity` or `discountDong` cannot be changed.
- **Concurrency constraint:** two requests simultaneously create `ORD-2026-042`; both may pass in-memory checks before writing, so unique keys and transactions are needed to guarantee a consistent final result.
- **Temporal constraint:** a promotion applies only during a specific time window or for a specific customer segment.

For these checks, we must identify the **additional data** and the **evaluation point in time**. A function that computes a result from passed-in contextual data can still be pure:

```ts
type ProductPolicy = Readonly<{
  sku: string;
  isSellable: boolean;
}>;

function allProductsSellable(
  order: OrderDraft,
  products: readonly ProductPolicy[]
): boolean {
  const sellable = new Set(
    products.filter(p => p.isSellable).map(p => p.sku)
  );
  return order.lines.every(line => sellable.has(line.sku));
}
```

The function above treats `products` as a **data snapshot at the time of checking**; it does not solve the case where the catalog changes immediately afterward. If a decision must hold at write time, you must re-check or use transactions, data constraints, and appropriate concurrency mechanisms. Clearly distinguishing *value* checks from *system state* guarantees is an essential part of a contract.

## 7. Designing Validation Boundaries in DOP

A consistent organization is to receive untrusted data, validate/normalize it, and only then pass it to business functions. Side effects such as SQL queries and order writes are orchestrated at the boundary:

```mermaid
flowchart TD
    R[HTTP / JSON / message] --> P[Syntax decoding]
    P --> S[Check shape and local values]
    S -->|Valid| D[Validated OrderDraft]
    S -->|Invalid| E[Return structured errors]
    D --> C[Check context-dependent business rules]
    C -->|Invalid| E
    C -->|Allowed| F[Computation / data transformation functions]
    F --> W[Write using DB transactions and constraints]
    W --> O[Response / event after successful write]
    W -->|Conflict or error| E
```

This flow is just one pattern. A reporting application that only reads data might not write anything; a system computing totals in SQL might push aggregation down into the database. The goal of DOP is **clear data boundaries**: processing functions receive known contract-compliant data and return explicit results, while the places where inputs are validated and side effects are executed are well defined.

For user interfaces, early validation can provide fast feedback. However, **client-side validation does not replace server-side validation** because data sent over the network can be tampered with or come from a different client. Reusing the same schema description in multiple places reduces drift, but access control and consistency must still be enforced by the authoritative side.

### Where can rules be placed?

| Rule category | Appropriate location | Notes |
|---|---|---|
| Field names, types, required fields | API schema + runtime validation | Can be used to generate documentation and contract tests. |
| Positive integer quantity, non-negative money | Schema and/or domain validator functions | Avoid differing interpretations across services. |
| Discount does not exceed subtotal | Whole-order validation function | Requires simultaneous access to lines and discount amount. |
| SKU is currently sellable | Business service reading an authoritative catalog | May change over time; data freshness must be considered. |
| Unique order key | Unique index/constraint in the DB | Pre-write checks cannot prevent concurrent race conditions. |
| No editing of paid orders | State transition rules + conditional write/transaction | Must be evaluated against state protected from concurrent updates. |

## 8. Schemas, `null`, Missing Fields, and Contract Versioning

A few small details cause many integration bugs:

**A missing field differs from `null`.** In JSON, a field may be omitted or present with value `null`. For example, omitting `discountDong` might mean "the sender uses a version that does not yet support discounts," whereas `"discountDong": null` might mean "unknown value." Neither case is automatically equivalent to `0`. If you want to default to `0`, the contract must explicitly document the defaulting step.

**A new field can be either backward-compatible or breaking.** For instance, adding `couponCode` as an optional field can be compatible with old clients *if the receiver allows extension fields*. With `additionalProperties: false` in our example, an old client will reject the new field; in that case you must coordinate versioning or change the unknown-field policy. Conversely, adding a mandatory `taxDong` field to all order creation requests is usually a breaking change for older senders.

**Changing meaning is more serious than changing names.** If `unitPriceDong` changes from "pre-tax price" to "post-tax price" without changing the contract or version, every reader may miscalculate even though the JSON shape remains valid. Keep units, rounding rules, tax/discount formulas, and application timing explicit.

When evolving a schema, proceed in a controlled manner:

1. Document the current version and the data producers/consumers.
2. Classify the change: adding an optional field, adding an enum value, removing a field, changing a type, changing meaning, or changing business rules.
3. Define a compatibility strategy: accept both old and new forms during a transition period, map data, or provide a separate API version.
4. Ensure readers, writers, validators, and stored data are migrated in the proper order.
5. Test edge cases and re-verify business invariants after migration.

**Note on enums:** adding a new value can cause a receiver that handles all previous cases exhaustively to miss a branch, even though in JSON it is still a valid string. Compatibility must be evaluated by **consumer semantics**, not just schema syntax.

## 9. Connection to Batch Processing, Locality, ECS, and SIMD

In DOP, the logical data contract should be distinguished from the **physical representation used for processing**. For example, an `OrderLine[]` list is convenient for an API, but when processing millions of lines to aggregate quantities or revenue, the needed values can be laid out as contiguous numeric columns.

```text
Record-based representation (AoS):
[{ sku: "A", quantity: 2, unitPriceDong: 100 },
 { sku: "B", quantity: 3, unitPriceDong: 200 }]

Columnar representation (SoA):
quantities:     [2,   3]
unitPricesDong: [100, 200]
```

Both can express the same logical relationship between values if **elements at the same index** represent the same line. With SoA, index misalignment between two columns is a serious data-contract bug that individual array type checks cannot detect.

**Batch** processing and contiguous data layouts can exploit memory locality; uniform numeric data can create opportunities for **SIMD**, depending on language, CPU, and compiler. **ECS (Entity Component System)** also separates component data from processing systems and requires clear contracts so systems interpret component attributes accurately. Yet no technique automatically guarantees valid data or high performance: rules must be checked at the appropriate boundaries, and time, memory, and conversion overhead must be measured on realistic workloads.

A sound approach is to **validate before converting data to an optimized processing path**, preserve invariants during representation transforms, and avoid repeating expensive checks inside hot loops once a trusted boundary exists. If the data source or state can change, affected conditions must be re-checked.

## 10. Common Misconceptions

- **"Correct type means valid."** False. `quantity: -1` is still a number; a field can have the right type yet violate its value domain.
- **"JSON Schema only describes structure."** Inaccurate. A schema can hold many value constraints; only context-dependent rules or unrepresentable rules require another checking layer.
- **"TypeScript has already checked the data returned from the API."** False. Static types disappear at runtime, and type assertions do not validate inputs.
- **"A single check in the UI is enough."** Insufficient. The server must independently validate data and permissions; the database must protect consistency constraints on write.
- **"If each line is valid, the entire order is valid."** False. Two lines might share a duplicate SKU, or the discount might exceed the subtotal; cross-field and collection-wide checks are required.
- **"Checking before writing prevents conflicts."** False. State can change between read and write; transactions and concurrency control are needed when rules require it.
- **"A valid value is always valid at every point in time."** False. Prices, access rights, and order status can change, so validation outcomes are tied to context and time.

## 11. Self-Check Exercises

1. Classify the errors in `{ "quantity": "3" }`, `{ "quantity": -3 }`, and an order whose `discountDong` exceeds its subtotal: shape error, single-field value error, or cross-field error?
2. Why is declaring `type Quantity = number` insufficient to guarantee that quantity is a positive integer? At which boundaries can this condition be checked?
3. For the rule that each `sku` appears only once, why does JSON Schema `uniqueItems` not automatically guarantee uniqueness by `sku`?
4. If a SKU is valid at check time but discontinued right before write, what consistency mechanisms should the system consider?
5. When adding a `couponCode` field, how does `additionalProperties: false` affect old clients? In what order would you roll out the change?
6. If converting orders from AoS to SoA to sum totals faster, which invariant must be preserved and which metrics should be measured to prove a benefit?

**Takeaway:** Shape tells you *what data looks like*; value constraints and business rules tell you *whether data is acceptable in a specific context*. A good DOP contract specifies both clearly, validates at appropriate boundaries, and lets functions process validated data without coupling business logic to storage structures or transport media.
