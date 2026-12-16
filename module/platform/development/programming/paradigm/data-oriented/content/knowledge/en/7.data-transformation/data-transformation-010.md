# Preserving Identity, Constraints, and Determinism Across Steps

> **Chapter:** Data Transformation  
> **Module:** DATA_ORIENTED_PROGRAMMING

A program often receives data from an API, normalizes, filters, sorts, computes, groups, and then persists or emits results. Each individual step may look right in isolation; hard-to-spot bugs appear **at the transitions between steps**: order IDs change meaning, lines get merged erroneously, rules hold only before a transformation, or identical inputs yield two different outputs.

In **Data-Oriented Programming (DOP)**, data and contracts are expressed explicitly; processing is separated into transformations with clear inputs and outputs, minimizing hard-to-observe shared state. This lesson focuses on three commitments spanning an entire pipeline:

1. **Preserving identity:** knowing which records remain the same entity, which become new entities, and what provenance links outputs back to inputs.
2. **Preserving constraints (invariants):** each step's output satisfies the conditions the next step is entitled to trust.
3. **Ensuring determinism:** the same inputs, same policies, and same declared context yield the same observable outputs.

These commitments matter for business applications, ETL, event processing, and batch computation. Even when organizing data into SoA, ECS, or SIMD pipelines, identities and contracts must still hold; performance gains never substitute for correctness.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **entity identity**, **revision identity**, and **content value** as data flows through multiple transformations.
- Place **preconditions** and **postconditions** at each step boundary, separating validation from business errors and infrastructure errors.
- Build pipelines with distinct stage types: untrusted input → normalized data → computed data → output DTO.
- Identify sources of non-determinism: clocks, random ID generation, mutable external data, iteration order, unstable comparators, floating-point math, and concurrency.
- Write TypeScript examples that preserve order and line keys, compute money accurately with integers, and produce outputs in a specified order.
- Test cross-pipeline invariants, repeatability, and output stability when permuting non-semantic input order.
- Explain why pure functions and immutable inputs **do not by themselves guarantee** conflict-free database writes or exactly-once event processing.

## 2. Three Questions to Answer After Every Transformation

Suppose a system receives a purchase request:

```json
{
  "tenantId": "SHOP-A",
  "orderId": "ORD-42",
  "currency": "VND",
  "lines": [
    {
      "lineId": "LINE-2",
      "sku": " book-1 ",
      "quantity": 2,
      "unitPriceMinor": "12500"
    },
    {
      "lineId": "LINE-1",
      "sku": "PEN-2",
      "quantity": 1,
      "unitPriceMinor": "10000"
    }
  ]
}
```

The pipeline must validate and normalize the data, compute monetary totals, place results in a stable order, and build an API DTO.

After **each step**, ask:

| Commitment | Verification Question | Example |
| --- | --- | --- |
| Identity | Does the output still describe the same order and the same order lines? | Have `tenantId + orderId` and `lineId` been altered or duplicated? |
| Constraints | Is data after this step eligible for the next step? | Is quantity a positive integer? Is unit price non-negative? Is total in the right unit? |
| Determinism | If re-run with the same data and rules, is the output stable? | Is line order specified? Are exchange rates or clocks read implicitly? |

A transformation can be valid in one dimension while broken in another. For instance, sorting lines by product code does not alter monetary totals, yet if the system uses **array position as an identifier**, future updates may hit the wrong line.

## 3. Identity Is a Business Contract, Not a Memory Location

### 3.1. Distinguishing Entity, Snapshot, and Value

In the order example, stable identifiers can be composite keys:

```text
Order identity = (tenantId, orderId)

Order-line identity = (tenantId, orderId, lineId)

Order revision identity = (tenantId, orderId, version)
```

If an order moves from `version = 4` to `version = 5`, it remains the **same order entity**, just a **different snapshot**. If another user places an order with identical contents, it is a **different entity** even though SKU, quantity, and total amount match.

Avoid three common confusions:

- **In-process object references** are not durable IDs across APIs or storage.
- **Array indices** can change after filtering, sorting, or compaction; do not use them as business keys without a special lifecycle contract.
- **Content hashes** change whenever content changes and can collide; they fit content verification better than tracking an entity over time.

### 3.2. Define Uniqueness Scope

Using `orderId = "ORD-42"` alone fails in multi-store systems: two tenants can generate the same `ORD-42`. Therefore compare **both `tenantId` and `orderId`** when the identity contract guarantees order-ID uniqueness only within each tenant.

```typescript
type OrderIdentity = Readonly<{
  tenantId: string;
  orderId: string;
}>;

function sameOrder(a: OrderIdentity, b: OrderIdentity): boolean {
  return a.tenantId === b.tenantId &&
         a.orderId === b.orderId;
}
```

In the following examples, `tenantId`, `orderId`, and `lineId` are **already canonical codes**, following uniform formatting and case sensitivity per contract. Do not arbitrarily change letter case or strip spaces on IDs: doing so can merge two genuinely distinct entities.

### 3.3. Preserving Identity Does Not Mean Preserving Every Field

During pricing, we add `lineTotalMinor` to each order line. During SKU normalization, `" book-1 "` may become `"BOOK-1"` if the SKU contract permits. When sorting lines, each line's position changes.

Those transformations **preserve identity** because the `(tenantId, orderId, lineId)` key stays intact. Conversely, if a transformation mutates `lineId` or silently drops a line without an explicit rule, that commitment is violated.

## 4. Different Transformation Kinds Have Different Identity Rules

Not every transformation means "preserve every single record one-to-one."

| Kind | Example | Identity Obligation |
| --- | --- | --- |
| **One-to-one (1→1)** | Normalize SKU, compute line total | Preserve source ID when representing the same entity |
| **Filter (N→M)** | Drop lines excluded from report | State exclusion criteria; surviving IDs remain unchanged |
| **Aggregate (N→1)** | Sum revenue by date and SKU | Mint an **aggregate result identity**; never borrow one source line's ID arbitrarily |
| **Split (1→N)** | Split an order into multiple shipments | Each child entity gets a new ID; preserve link back to source order |
| **Join** | Enrich orders with price catalog | Define join keys and relationship cardinality; prevent unintended duplication |
| **Schema migration** | V1 → V2 | Keep entity ID per contract; if IDs change, maintain a source-to-target mapping table |

### 4.1. Aggregation Changes the Level of Identity

Suppose three sales events are aggregated into daily revenue:

```text
Source:
  (eventId=E-1, date=2026-12-01, sku=BOOK-1, amount=100)
  (eventId=E-2, date=2026-12-01, sku=BOOK-1, amount=200)
  (eventId=E-3, date=2026-12-01, sku=PEN-2,  amount=50)

Output:
  (date=2026-12-01, sku=BOOK-1, total=300)
  (date=2026-12-01, sku=PEN-2,  total=50)
```

Do not label the 300 revenue row as event `E-1`. It is a **new aggregate record**, identifiable by `(tenantId, reportDate, sku, reportPolicyVersion)`. Source events `E-1` and `E-2` can be recorded in **lineage** or a traceability table.

If aggregating under evolving rule versions, include policy version in the result's identity or metadata per contract. Otherwise, two reports computed under different policies could be mistaken for the same result.

### 4.2. Recording *Data Lineage*

For long pipelines, be able to answer:

- Which source records produced this output record?
- Which step or policy version created it?
- Was a record dropped, or merged into which output record?
- Can the output be reproduced given the exact same inputs and policies?

Storing full transformation traces is unnecessary for every app. Yet for finance, auditing, batch imports, or multi-step reconciliation, **ID- and version-based lineage** tracks down discrepancies far more effectively than a single log line.

## 5. Data Constraints: Preconditions, Invariants, and Postconditions

### 5.1. Distinguishing Three Concepts

**Precondition:** what inputs must satisfy before a transformation is allowed to run. E.g., `quantity` must be a positive integer.

**Invariant:** what must always hold for a valid state within the design scope. E.g., every line must have a unique `lineId` within an order.

**Postcondition:** what the function guarantees about its output. E.g., an order's `totalMinor` equals the sum of `lineTotalMinor` across all lines.

```text
Boundary data (unknown)
  └─ [Precondition: object matches schema, IDs within scope]
     ↓ validate + normalize
Canonical data (Order)
  └─ [Invariant: unique lineId, quantity > 0, valid unit price]
     ↓ calculate
Priced data (PricedOrder)
  └─ [Postcondition: lineTotal = quantity × price,
                     total = sum of lines,
                     identity keys preserved]
     ↓ serialize
Output DTO
  └─ [Postcondition: amounts as exact decimal strings,
                     stable line order,
                     no bigint in JSON]
```

### 5.2. Safe Pipelines Have Explicit Gates

```mermaid
flowchart TD
    A["JSON / untrusted data"] --> B["Parse + validate contract"]
    B --> C{"Valid data?"}
    C -->|No| X["Error result with path/code"]
    C -->|Yes| D["Normalized Order, verified IDs"]
    D --> E["Pure pricing, no I/O"]
    E --> F["PricedOrder + arithmetic invariants"]
    F --> G["Convert to canonical DTO"]
    G --> H["Persist or return via API"]
```

Critically: **when a step returns an error, later steps must never assume inputs are valid**. For example, pricing logic must not run on a line with `quantity = "2"` simply because JavaScript operators coerce strings to numbers.

### 5.3. Constraints Can Shift Between Steps

A multiplication can overflow output bounds. An aggregation can push totals past transaction limits. A normalization step can cause two previously distinct codes to collide.

Therefore, do not validate only at entry and assume all constraints keep holding downstream. Every transformation must state **which invariants it preserves**, **which new invariants it establishes**, and **which conditions must be re-checked**.

## 6. Designing Dedicated Types per Stage

Instead of passing one object packed with dozens of optional fields throughout the system, define types matching data state at each stage:

```typescript
type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceMinor: bigint;
}>;

type Order = Readonly<{
  tenantId: string;
  orderId: string;
  currency: "VND";
  lines: readonly OrderLine[];
}>;

type PricedLine = Readonly<OrderLine & {
  lineTotalMinor: bigint;
}>;

type PricedOrder = Readonly<{
  tenantId: string;
  orderId: string;
  currency: "VND";
  lines: readonly PricedLine[];
  totalMinor: bigint;
}>;

type Issue = Readonly<{
  path: readonly (string | number)[];
  code:
    | "required"
    | "invalid_type"
    | "invalid_format"
    | "out_of_range"
    | "duplicate";
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;
```

These types illustrate a **compile-time read-only contract in TypeScript**. `Readonly` does not freeze objects at runtime, and TypeScript types do not validate JSON off the network. Thus the start of the pipeline **must accept `unknown` and run real validation**.

In this example, `unitPriceMinor` is an integer in the smallest currency unit per contract. Only `currency: "VND"` is supported to keep calculations in one currency and prevent mixing units.

## 7. Step 1: Validate, Normalize, Never Mutate Identities

We define concrete input policies:

- `tenantId`, `orderId`, and `lineId` must be canonical codes containing uppercase ASCII letters, digits, hyphens, or underscores, 1 to 32 characters. If invalid, **report an error** rather than silently fixing the code.
- `sku` may have leading/trailing spaces and lowercase letters; after normalization it becomes uppercase ASCII. **This policy is valid only if the business domain treats SKUs case-insensitively**.
- `quantity` is a safe integer from 1 to 1,000.
- `unitPriceMinor` arrives as a non-negative integer decimal string, up to 18 digits, with no sign or leading zeros (except `"0"` itself).
- `lines` must contain 1 to 100 items, with unique `lineId` within the order.

### 7.1. Simple Value Readers

The TypeScript snippets from here through section 10 belong to the **same module**, sharing the declared types above.

```typescript
type FieldPath = readonly (string | number)[];

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function addIssue(
  issues: Issue[],
  path: FieldPath,
  code: Issue["code"]
): void {
  issues.push({ path: [...path], code });
}

const ID_FORMAT = /^[A-Z0-9_-]{1,32}$/;
const SKU_FORMAT = /^[A-Z0-9_-]{1,40}$/;
const MONEY_FORMAT = /^(0|[1-9][0-9]{0,17})$/;

function readIdentity(
  value: unknown,
  path: FieldPath,
  issues: Issue[]
): string | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }
  if (typeof value !== "string") {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }
  if (!ID_FORMAT.test(value)) {
    addIssue(issues, path, "invalid_format");
    return undefined;
  }
  return value; // Do not silently alter identifiers.
}

function readSku(
  value: unknown,
  path: FieldPath,
  issues: Issue[]
): string | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }
  if (typeof value !== "string") {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }
  const sku = value.trim().toUpperCase();
  if (!SKU_FORMAT.test(sku)) {
    addIssue(issues, path, "invalid_format");
    return undefined;
  }
  return sku; // SKU policy intentionally normalizes.
}

function readQuantity(
  value: unknown,
  path: FieldPath,
  issues: Issue[]
): number | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }
  if (!Number.isSafeInteger(value)) {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }
  const quantity = value as number;
  if (quantity < 1 || quantity > 1000) {
    addIssue(issues, path, "out_of_range");
    return undefined;
  }
  return quantity;
}

function readPriceMinor(
  value: unknown,
  path: FieldPath,
  issues: Issue[]
): bigint | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }
  if (typeof value !== "string") {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }
  if (!MONEY_FORMAT.test(value)) {
    addIssue(issues, path, "invalid_format");
    return undefined;
  }
  return BigInt(value);
}
```

Price reading **never passes through `Number`**, avoiding precision loss on large values. The 18-digit cap is an **illustrative rule** and must be tuned to business needs, storage, transaction caps, and database capacity.

`Number.isSafeInteger(value)` accepts only safe integers; it also returns `false` for strings, `NaN`, `Infinity`, or `null`. Applications can separate "not an integer" from "wrong type" into distinct error codes; this example groups both into `invalid_type` for brevity.

### 7.2. Composite Validator and Duplicate Key Checks

```typescript
function validateOrder(input: unknown): Result<Order> {
  const issues: Issue[] = [];

  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{ path: [], code: "invalid_type" }],
    };
  }

  const tenantId = readIdentity(
    input.tenantId, ["tenantId"], issues
  );
  const orderId = readIdentity(
    input.orderId, ["orderId"], issues
  );

  const currency = input.currency;
  if (currency === undefined) {
    addIssue(issues, ["currency"], "required");
  } else if (currency !== "VND") {
    addIssue(issues, ["currency"], "invalid_format");
  }

  const lines: OrderLine[] = [];
  const seenLineIds = new Set<string>();
  const rawLines = input.lines;

  if (rawLines === undefined) {
    addIssue(issues, ["lines"], "required");
  } else if (!Array.isArray(rawLines)) {
    addIssue(issues, ["lines"], "invalid_type");
  } else if (rawLines.length < 1 || rawLines.length > 100) {
    addIssue(issues, ["lines"], "out_of_range");
  } else {
    for (let i = 0; i < rawLines.length; i++) {
      const rawLine: unknown = rawLines[i];
      const path: FieldPath = ["lines", i];

      if (!isRecord(rawLine)) {
        addIssue(issues, path, "invalid_type");
        continue;
      }

      const lineId = readIdentity(
        rawLine.lineId, [...path, "lineId"], issues
      );
      const sku = readSku(
        rawLine.sku, [...path, "sku"], issues
      );
      const quantity = readQuantity(
        rawLine.quantity, [...path, "quantity"], issues
      );
      const unitPriceMinor = readPriceMinor(
        rawLine.unitPriceMinor, [...path, "unitPriceMinor"], issues
      );

      if (lineId !== undefined) {
        if (seenLineIds.has(lineId)) {
          addIssue(issues, [...path, "lineId"], "duplicate");
        }
        seenLineIds.add(lineId);
      }

      if (
        lineId !== undefined &&
        sku !== undefined &&
        quantity !== undefined &&
        unitPriceMinor !== undefined
      ) {
        lines.push({
          lineId, sku, quantity, unitPriceMinor,
        });
      }
    }
  }

  if (
    issues.length > 0 ||
    tenantId === undefined ||
    orderId === undefined ||
    currency !== "VND"
  ) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: {
      tenantId,
      orderId,
      currency: "VND",
      lines,
    },
  };
}
```

This step **accumulates multiple independent issues**: one line with an invalid price does not prevent checking the remaining lines. However, if `lines` is not an array, we record an issue at `["lines"]` and do not inspect child elements.

If SKU normalization maps two raw strings to the same SKU, whether that is valid depends on business rules: two lines with the same SKU **can still be two valid lines** because their `lineId`s differ. This example forbids duplicate `lineId`s only; it does not auto-merge lines sharing a SKU, because merging could drop per-line discounts, taxes, or provenance.

### 7.3. Distinguishing Normalization from Silently Fixing Bad Data

Under this example's policy, `" book-1 "` becomes `"BOOK-1"` because SKUs are defined as case-insensitive with outer whitespace stripped. Yet `"ord-42"` in `orderId` must be rejected because IDs require canonical formatting.

There is no contradiction: **each data element has its own contract**. Normalizing a descriptive attribute does not grant permission to alter identifying keys arbitrarily.

A helpful criterion for normalization is **idempotence**: re-normalizing a normalized value leaves it unchanged, e.g., `normalizeSku(normalizeSku(x)) === normalizeSku(x)` for valid inputs. However, idempotence alone does not prove a normalization rule fits every system; stripping Vietnamese diacritics or altering ID spelling can erase critical distinctions.

## 8. Step 2: Calculation Preserving IDs and Arithmetic Invariants

Once `validateOrder` succeeds, the pricing function can trust that:

- `tenantId`, `orderId`, and all `lineId`s match the chosen canonical format.
- Every `lineId` is unique within the order.
- Every `quantity` is a positive integer in range.
- `unitPriceMinor` is a non-negative `bigint`.
- All lines share the single currency `VND`.

Write the calculation function **without mutating inputs** and without performing I/O:

```typescript
function priceOrder(order: Order): PricedOrder {
  const pricedLines: PricedLine[] = order.lines.map(
    (line): PricedLine => ({
      ...line,
      lineTotalMinor:
        line.unitPriceMinor * BigInt(line.quantity),
    })
  );

  // Sort the newly allocated array by canonical ID.
  pricedLines.sort((a, b) => {
    if (a.lineId < b.lineId) return -1;
    if (a.lineId > b.lineId) return 1;
    return 0;
  });

  const totalMinor = pricedLines.reduce(
    (sum, line) => sum + line.lineTotalMinor,
    0n
  );

  return {
    tenantId: order.tenantId,
    orderId: order.orderId,
    currency: order.currency,
    lines: pricedLines,
    totalMinor,
  };
}
```

Because `sort` operates strictly on the **newly created `pricedLines` array**, the input `order.lines` array is never reordered. The function preserves `tenantId`, `orderId`, `lineId`, and each line's pricing fields.

A key postcondition:

\[
\mathrm{lineTotalMinor}_i
= \mathrm{unitPriceMinor}_i \times \mathrm{quantity}_i
\]

and

\[
\mathrm{totalMinor}
= \sum_{i=1}^{n}\mathrm{lineTotalMinor}_i
\]

`bigint` multiplication and addition preserve exact integer arithmetic within runtime memory limits; nonetheless, **business systems still need bounds on totals** imposed by databases, APIs, accounting rules, and currencies. Never interpret "`bigint` does not overflow like `number`" as "any total amount is valid."

### 8.1. Determinism of Ordering

In this example, every `lineId` is unique, so ascending comparison over canonical ID strings produces a total order over lines—independent of the order lines were submitted.

We **do not use `localeCompare`** for technical keys because natural-language collation can vary with locale/environment settings. String ordering with `<`/`>` in JavaScript gives deterministic UTF-16 code-unit order for the restricted ASCII IDs here. If business rules require preserving user-entered display order, **do not re-sort** as above: determinism must obey the contract's meaning of order.

## 9. Step 3: Rule-Based Serialization Without Losing Precision

Standard `JSON.stringify` cannot serialize `bigint` values directly. Therefore define an **output DTO** with suitable types:

```typescript
type PricedOrderDto = Readonly<{
  tenantId: string;
  orderId: string;
  currency: "VND";
  lines: readonly Readonly<{
    lineId: string;
    sku: string;
    quantity: number;
    unitPriceMinor: string;
    lineTotalMinor: string;
  }>[];
  totalMinor: string;
}>;

function toPricedOrderDto(
  order: PricedOrder
): PricedOrderDto {
  return {
    tenantId: order.tenantId,
    orderId: order.orderId,
    currency: order.currency,
    lines: order.lines.map((line) => ({
      lineId: line.lineId,
      sku: line.sku,
      quantity: line.quantity,
      unitPriceMinor: line.unitPriceMinor.toString(10),
      lineTotalMinor: line.lineTotalMinor.toString(10),
    })),
    totalMinor: order.totalMinor.toString(10),
  };
}
```

`bigint` becomes a **decimal string**, preserving precision and preventing a JSON client from converting large numbers into imprecise floats.

This code is stable in property insertion order and in the line ordering established by `priceOrder`. However, if **formal canonical JSON** is needed for digital signatures, content hashing, or byte-level comparison across languages, adopt a canonicalization standard with complete rules for key names, Unicode encoding, numeric formatting, property sorting, and serialization. Writing a DTO with fixed property order is merely a **local stability convention for this example**, not an inter-system canonicalization standard.

## 10. Running the Full Pipeline and Verifying Results

```typescript
const raw: unknown = {
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  currency: "VND",
  lines: [
    {
      lineId: "LINE-2",
      sku: " book-1 ",
      quantity: 2,
      unitPriceMinor: "12500",
    },
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      quantity: 1,
      unitPriceMinor: "10000",
    },
  ],
};

const validated = validateOrder(raw);

if (!validated.ok) {
  console.log(validated.issues);
} else {
  const priced = priceOrder(validated.value);
  const dto = toPricedOrderDto(priced);

  console.log(dto.totalMinor);             // "35000"
  console.log(dto.lines[0].lineId);        // "LINE-1"
  console.log(dto.lines[1].lineId);        // "LINE-2"
  console.log(dto.lines[1].sku);           // "BOOK-1"
  console.log(dto.lines[1].lineTotalMinor); // "25000"
}
```

**Observed results:**

- The order preserves `tenantId = "SHOP-A"` and `orderId = "ORD-42"`.
- Both lines preserve their `lineId`, even though list order was sorted.
- SKU on `LINE-2` normalized from `" book-1 "` to `"BOOK-1"` under the chosen policy.
- `LINE-2` totals `2 × 12,500 = 25,000`; `LINE-1` is `10,000`; order total is `35,000`.
- The DTO outputs all monetary values as decimal strings, preserving arithmetic exactness.

### 10.1. Summary of Contracts After Each Step

| Step | Input | Valid Output | What May Be Trusted |
| --- | --- | --- | --- |
| `validateOrder` | `unknown` | `Result<Order>` | Valid key formats, unique lines, valid prices/quantities |
| `priceOrder` | Valid `Order` | `PricedOrder` | IDs preserved, exact line/order totals, lines in canonical order |
| `toPricedOrderDto` | `PricedOrder` | `PricedOrderDto` | Decimal money strings with no precision loss, keys and order preserved |
| HTTP Adapter | `PricedOrderDto` | JSON bytes | Depends on encoding policy, status code, and transport protocol |

In production code, structure modules and types so external code cannot forge a "validated" `Order` via type casts and bypass the validator. TypeScript provides no absolute runtime enforcement, so public entry points must still control data provenance.

## 11. Determinism: What Does "Same Input" Mean?

A function is **deterministic** when, under defined conditions, identical inputs produce identical observable outputs.

This requires defining "input" precisely. Consider:

```typescript
function priceWithCurrentRate(amount: number): number {
  const rate = globalRateTable.USD_TO_VND;
  return amount * rate;
}
```

The function receives the same `amount`, yet the external rate table can change. Output depends on state **not represented in parameters**.

A more reproducible design:

```typescript
type ConversionPolicy = Readonly<{
  numerator: bigint;
  denominator: bigint;
  policyId: string;
}>;

function convertMinorUnits(
  amountMinor: bigint,
  policy: ConversionPolicy
): bigint {
  if (
    policy.numerator < 0n ||
    policy.denominator <= 0n
  ) {
    throw new Error("Invalid conversion policy");
  }

  // Illustrates floor integer division for non-negative values.
  return amountMinor * policy.numerator /
         policy.denominator;
}
```

This function illustrates making **decisive facts** explicit parameters. Real FX workflows must also specify `amountMinor` units, rate lock timestamp, minor-unit digits per currency, and **exact rounding rules**; do not use naive integer truncation for finance unless the contract specifies it.

### 11.1. Sources of Non-Determinism

| Source | Example | How to Bring Under Contract |
| --- | --- | --- |
| System clock | `Date.now()` to check expiration | Pass `now` or the chosen event timestamp explicitly |
| ID / random generation | `Math.random()`, new UUIDs | Supply IDs from boundary or managed stateful generators |
| Reference lookups | Exchange rates, price tables, config | Pass snapshot or pinned `policyVersion`/facts |
| Input ordering | Array from an unordered source | Sort by stable key **only if order carries no business meaning** |
| Container iteration | `Map`/`Set` with differing insertion orders | Define output keys and operate on sorted collections |
| Floating-point math | Differing summation orders | Use exact integers where suited; specify summation/rounding rules |
| Concurrency | Multiple workers emitting on completion | Tag with input index/ID and restore output order when needed |
| Software version | Tax calculation policy changes | Store algorithm, schema, and reference-data versions |

### 11.2. Determinism Does Not Mean Business Correctness

A function that always returns `0` is deterministic yet completely wrong. A transformation that is "stable" while dropping `orderId` is also wrong. **Determinism is a property checked alongside constraints and identity**, not a replacement for them.

## 12. Ordering, Deduplication, and Set-Mutating Operations

### 12.1. Filtering and Sorting Must Preserve Keys, Never Use Index as ID

Suppose a line list initially has:

```text
index 0 → LINE-2
index 1 → LINE-1
```

After sorting ascending:

```text
index 0 → LINE-1
index 1 → LINE-2
```

If an event stores only `index = 0` to identify the line to edit, it updates the wrong line after sorting. Thus **index is a position in a current representation**, while `lineId` is the stable identifier within the order.

The same applies to ECS or SoA: component array indices can shift after compaction or archetype moves; handles and IDs require dedicated lifecycle rules.

### 12.2. Deduplication Must Pick the Right Equivalence Relation

Suppose three events arrive:

```text
(E-1, order=O-1, paid=100)
(E-1, order=O-1, paid=100) ← likely a redelivered event
(E-2, order=O-1, paid=100) ← likely a genuinely distinct event
```

Never treat every event with the same monetary amount as a duplicate. The deduplication key is typically a **scoped event identifier**, such as `(tenantId, eventId)`, alongside checks for **same ID with conflicting payloads**.

An in-memory step can catch duplicate IDs, yet **does not guarantee idempotency across concurrent workers**. Storage needs uniqueness constraints or conditional writes/transactions; external side effects such as fund transfers also require idempotency keys at the executing system.

### 12.3. Ordering Cannot Be Ignored by Default

For orders with promotional lines applied in entry sequence or causally ordered transaction logs, reordering changes semantics. Determinism then requires **preserving source order and verifying source order reliability**, or encoding explicit business sequence numbers in the contract.

Normalize order by sorting only when business semantics confirm order has no meaning, as in summing independent lines in integer arithmetic.

## 13. Determinism in Batch and Parallel Processing

### 13.1. Floating-Point Addition Depends on Order

Binary floats cannot represent all decimal fractions exactly. Floating-point addition incurs rounding error and **is not associative like real arithmetic**:

```javascript
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0
```

When multiple workers aggregate data, splitting batches and merging in different orders can produce tiny floating-point discrepancies. For money here, `bigint` avoids this issue for exact integer addition/multiplication; for simulations or physical measurements, consider compensated summation, fixed reduction trees, or contract-defined error tolerances.

Avoid demanding **bit-for-bit identical** results across all CPUs/runtimes unless the algorithm and math library provide that guarantee. Specify the exact determinism level required: same order on the same runtime, arithmetic equality within tolerance, or identical serialized bytes.

### 13.2. Parallel Results Returning in Completion Order

```typescript
async function fetchInParallel(ids: readonly string[]) {
  return Promise.all(ids.map(async (id) => {
    const value = await fetchOne(id);
    return { id, value };
  }));
}
```

`Promise.all` returns results matching the **input Promise positions**, not completion order. However, pushing into a shared array from completion callbacks produces scheduling-dependent order.

When stable output order is needed, **attach IDs or input indices** and sort/assemble results by the chosen rule. Reassembling order **does not fix** concurrent shared-state mutations or external APIs returning changing data at different moments.

### 13.3. Merging Batches by Key Rather Than Position

In analytics pipelines, each batch may carry records in different orders. When aggregating by SKU, group by explicit keys and sort by key before exporting:

```typescript
type Sale = Readonly<{
  sku: string;
  amountMinor: bigint;
}>;

function totalsBySku(
  sales: readonly Sale[]
): readonly Readonly<{
  sku: string;
  totalMinor: bigint;
}>[] {
  const totals = new Map<string, bigint>();

  for (const sale of sales) {
    totals.set(
      sale.sku,
      (totals.get(sale.sku) ?? 0n) + sale.amountMinor
    );
  }

  return Array.from(totals, ([sku, totalMinor]) => ({
    sku, totalMinor,
  })).sort((a, b) =>
    a.sku < b.sku ? -1 : a.sku > b.sku ? 1 : 0
  );
}
```

This function assumes `sales` is already validated: canonical SKUs, identical currency, and no duplicate events inflating sums. If deduplication is needed, add an **event-identity** step and duplicate policy prior to merging. Sorting the final output only stabilizes export order; it **does not fix** double-counted source data.

## 14. Testing Identity and Cross-Stage Constraints

Testing individual functions is necessary, yet severe bugs arise when **composing individually correct functions**. Verify relationships between inputs and outputs across the pipeline.

### 14.1. Testing Identity Preservation and Totals

```typescript
import { strict as assert } from "node:assert";

const rawInput: unknown = {
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  currency: "VND",
  lines: [
    {
      lineId: "LINE-2",
      sku: " book-1 ",
      quantity: 2,
      unitPriceMinor: "12500",
    },
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      quantity: 1,
      unitPriceMinor: "10000",
    },
  ],
};

const validated = validateOrder(rawInput);
assert.equal(validated.ok, true);

if (validated.ok) {
  const source = validated.value;
  const priced = priceOrder(source);

  assert.equal(priced.tenantId, source.tenantId);
  assert.equal(priced.orderId, source.orderId);

  const sourceIds = source.lines
    .map((line) => line.lineId).sort();
  const pricedIds = priced.lines
    .map((line) => line.lineId).sort();

  assert.deepEqual(sourceIds, pricedIds);
  assert.equal(priced.totalMinor, 35000n);

  for (const line of priced.lines) {
    assert.equal(
      line.lineTotalMinor,
      line.unitPriceMinor * BigInt(line.quantity)
    );
  }

  assert.equal(
    priced.lines.reduce(
      (sum, line) => sum + line.lineTotalMinor, 0n
    ),
    priced.totalMinor
  );
}
```

This test verifies both **line-identifier set preservation** and **arithmetic invariants**, rather than checking only the final total.

### 14.2. Testing Different Input Orderings

```typescript
const reversedRaw = {
  ...rawInput,
  lines: [
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      quantity: 1,
      unitPriceMinor: "10000",
    },
    {
      lineId: "LINE-2",
      sku: "book-1",
      quantity: 2,
      unitPriceMinor: "12500",
    },
  ],
};

const first = validateOrder(rawInput);
const second = validateOrder(reversedRaw);

assert.equal(first.ok, true);
assert.equal(second.ok, true);

if (first.ok && second.ok) {
  const dto1 = toPricedOrderDto(priceOrder(first.value));
  const dto2 = toPricedOrderDto(priceOrder(second.value));

  assert.deepEqual(dto1, dto2);
}
```

The two inputs share the **same set of lines and pricing meaning**, differing in initial order and SKU casing. They produce identical DTOs thanks to pre-defined SKU normalization and sorting by `lineId`. This test applies specifically to contracts where **line order does not affect order pricing**.

### 14.3. Testing That Invalid Data Never Reaches Next Stages

```typescript
const invalid = validateOrder({
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  currency: "VND",
  lines: [
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      quantity: -1,
      unitPriceMinor: "10000",
    },
    {
      lineId: "LINE-1",
      sku: "BOOK-1",
      quantity: 1,
      unitPriceMinor: "12500",
    },
  ],
});

assert.equal(invalid.ok, false);
if (!invalid.ok) {
  assert.ok(invalid.issues.some(
    (issue) => issue.code === "out_of_range"
  ));
  assert.ok(invalid.issues.some(
    (issue) => issue.code === "duplicate"
  ));
}
```

When `ok: false`, no valid `Order` exists to pass into `priceOrder`. In TypeScript, discriminated unions make valid flows explicit; still organize module APIs so external callers cannot cast around validation.

### 14.4. Testing Properties, Not Only Fixed Examples

Properties worth testing across many generated datasets (*property-based testing*):

- For every valid `Order`, line count before and after `priceOrder` is equal.
- For every unique valid `lineId`, output contains exactly one line with that `lineId`.
- Order total equals the sum of line totals; no hidden subtraction, rounding, or unit conversion occurs.
- When permuting lines without altering contents and order **carries no business meaning**, the DTO remains identical.
- Applying SKU normalization twice yields the exact same result.
- Same input + same policy produces the same output; timestamps and rates are passed explicitly.
- Validation failures leave no partial mutations on shared state.

When using randomized generators, seeds help **reproduce failing cases**. Test-suite seeds must not be confused with requiring production algorithms to use fixed PRNG seeds.

## 15. Never Mutate Inputs: Isolate Mutation per Step

`priceOrder` creates a new array, yet input objects could still be mutated elsewhere unless ownership is protected. Example:

```typescript
const order = {
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  currency: "VND" as const,
  lines: [{
    lineId: "LINE-1",
    sku: "PEN-2",
    quantity: 1,
    unitPriceMinor: 10000n,
  }],
};

const alias = order;
alias.lines[0].quantity = 99;
```

`Readonly` is a static type annotation, not an automatic runtime freeze. To preserve determinism, enforce one of these mechanisms:

1. **Copy at boundaries** and operate solely on internal copies owned by the processing step.
2. **Immutable snapshots** properly protected with no remaining writable aliases.
3. **Transfer ownership** when handing off a buffer so the sender stops mutating it.
4. **Contain local mutation** inside a private workspace to which external steps hold no references.

In batch processing over millions of items, updating in place within an **exclusively owned workspace** saves allocations compared to copying the entire dataset after every calculation. DOP does not forbid local mutable variables; the goal is **explicit inputs/outputs and bounded side-effect scopes**.

## 16. When Pipelines Include I/O: Determinism Is Not Enough to Prevent Lost Updates

Suppose two requests read order `version = 7` and run the same pure function to compute two different target snapshots. Both functions are deterministic, yet unconditional concurrent writes cause one result to **overwrite** the other.

An **optimistic concurrency control** design:

```text
A reads version=7
B reads version=7

A computes nextA (expected version=8)
B computes nextB (expected version=8)

A writes WHERE version=7 → succeeds, becomes version=8
B writes WHERE version=7 → conflict, overwrite prevented
```

B must re-read the new state and re-evaluate rules per policy, or return a conflict result. **Never retry writing a result computed from a stale snapshot as though it were still valid.**

Similarly, when a pipeline emits messages or calls external services:

- A successful computation does not mean the database has **COMMIT**ted.
- A queued event can be delivered **multiple times**.
- A worker can crash after causing an external effect but before recording "completed."
- Cross-system steps require **idempotency**, proper transactions, and often a **transactional outbox**.

Preserving identity, constraints, and determinism makes decisions understandable and reproducible; execution atomicity and consistency remain the responsibility of **transactions, storage, and inter-service communication contracts**.

## 17. Pipeline Versioning and Historical Reproducibility

Transformations evolve over time: new tax rules, new SKU normalization, new quantity caps, or new rounding rules.

If the system must reproduce last month's report, saving raw inputs alone may be insufficient. You may also need:

```typescript
type TransformContext = Readonly<{
  schemaVersion: number;
  policyVersion: string;
  effectiveAt: string;
  referenceDataVersion: string;
}>;
```

Persist **validated input data**, **algorithm/policy version**, **reference data**, **time semantics**, and relevant provenance.

For example, switching SKU normalization from case-sensitive to case-insensitive changes how duplicate lines are detected. Such a rule change is not just editing `toUpperCase()`; review existing data, caches, storage keys, historical events, and downstream equality checks.

### 17.1. Data Lineage Explains Outputs

Simple processing metadata might include:

```json
{
  "pipeline": "order-pricing",
  "pipelineVersion": "2",
  "sourceOrderKey": ["SHOP-A", "ORD-42"],
  "policyVersion": "pricing-2026-12",
  "processedAt": "2026-12-01T09:30:00Z"
}
```

`processedAt` is **orchestration-layer metadata**, not something generated inside a pricing function meant to be reproducible from identical inputs. To guarantee exact reproducibility, record every fact that actually influences decisions—not just a version label while reference tables mutate silently underneath.

## 18. Controlling Schema and Data-Unit Evolution

### 18.1. Renaming a Field Does Not Guarantee Semantic Preservation

Suppose legacy data uses:

```json
{ "amount": 125.5, "currency": "USD" }
```

New data uses:

```json
{ "amountMinor": "12550", "currency": "USD" }
```

Converting via `amount × 100` is valid only when the legacy contract explicitly defines `amount` as dollars with two significant decimal places and a defined rounding rule. If `amount` is an imprecise computed float or already cents under a misleading name, multiplying produces corrupted numbers.

### 18.2. Versioned Conversion Models

```typescript
type MoneyV1 = Readonly<{
  schemaVersion: 1;
  amountDecimal: string;
  currency: "USD";
}>;

type MoneyV2 = Readonly<{
  schemaVersion: 2;
  amountMinor: string;
  currency: "USD";
}>;
```

With exact decimal strings and a **maximum of two decimal places** rule, write a string-based or decimal parser/converter rather than passing through floats and rounding implicitly. When data fails preconditions, return an error or route to reconciliation instead of guessing values.

Preserving entity identity does not automatically preserve all values across schema evolution; write tests covering **unit semantics, value domains, compatibility, and newly introduced fields**.

## 19. Common Mistakes

**"The pipeline threw no exceptions, so the data is right."** False. A transformation can complete while silently altering IDs, dropping lines, or mixing units. Check postconditions.

**"Keeping array indices intact preserves identity."** False. Filtering, sorting, grouping, and compaction shift indices. Use explicitly scoped IDs.

**"Same total amount means same order."** False. Total amount is a value; order identity is a distinct relation.

**"Validate JSON at entry once; all later steps are automatically safe."** False. Multiplication can overflow business limits, normalization can create key collisions, joins can multiply rows, and aggregations can erase lineage.

**"Sorting always makes outputs stable."** Only when order carries no business meaning and the comparator is consistent. Reordering transactions can change semantics.

**"Using `Map` or `Set` guarantees identical iteration order."** Insertion order depends on input arrival order; two equal sets can be built in different insertion orders. Define explicit output sort order when required.

**"Pure functions automatically solve retries and write conflicts."** False. Two pure computations against a stale snapshot still race at persistence time. Enforce versions, transactions, and idempotency at business boundaries.

**"`bigint` makes every monetary calculation automatically right."** False. You can still use the wrong unit, exchange rate, tax policy, or rounding rule.

**"Small floating-point differences are random bugs."** False. Parallel summation orders validly produce different rounding outcomes. Design acceptance tolerances, fixed merge orders, or exact representations.

**"Same `policyVersion` guarantees reproducibility."** Only if that version uniquely pins the entire algorithm and all reference data affecting the outcome.

## 20. Pipeline Design Checklist

When reviewing a transformation step, check:

| Topic | Question |
| --- | --- |
| **Data source** | Where does data originate and how trustworthy is it? Is it validated at the boundary? |
| **Identity** | What is the ID scope? Does this step preserve, mint, or merge entities? Is lineage kept? |
| **Preconditions** | What types, numeric bounds, ordering, or states does the function require? |
| **Postconditions** | What invariants does the output guarantee? Are they automatically tested? |
| **Mutation** | Who owns each buffer? Does the step mutate inputs or leak writable aliases? |
| **Determinism** | Are clocks, external lookups, randomness, config, and ordering captured in inputs/context? |
| **Precision** | Are units, numeric types, and rounding rules explicitly defined? |
| **Errors** | When a step fails, is partial/invalid intermediate data prevented from entering later steps? |
| **Bounds** | Are memory, record counts, error counts, and execution time bounded? |
| **Concurrency** | Are transactions, version checks, or idempotency enforced at persistence and effect boundaries? |
| **Reproducibility** | Are metadata, schemas, policies, and reference data sufficient to explain historical results? |

Apply this checklist proportionally to risk. A simple `map` over a few UI values needs lightweight contracts; a multi-service payment pipeline demands full identity, versioning, and transaction controls.

## 21. Practice Exercises

### Exercise 1: Detecting Identity Loss After Sorting

Input list:

```text
[ (lineId=L-7, sku=BOOK, qty=2),
  (lineId=L-3, sku=PEN,  qty=1) ]
```

After sorting by `sku`, the system uses `index = 0` to update "the user's first line."

**Requirement:** explain what goes wrong and redesign the update command using a stable identifier.

**Hint:** `index` refers to a position in a mutated representation. Use `(tenantId, orderId, lineId)` or a contracted lifecycle handle instead.

### Exercise 2: Defining Preconditions/Postconditions for a Calculator

A function receives lines containing `quantity` and `unitPriceMinor` and returns `totalMinor`.

**Requirement:** write at least three preconditions and two postconditions covering currency units, arithmetic, and identity.

**Hint:** all lines share the same currency, quantities are positive integers, prices are non-negative integers; afterward, line IDs are preserved and order total equals the sum of line products.

### Exercise 3: Event Deduplication

A queue contains events:

```text
(T1, EV-1, 50000 VND)
(T1, EV-1, 50000 VND)
(T1, EV-2, 50000 VND)
(T2, EV-1, 50000 VND)
```

**Requirement:** propose a scoped deduplication key and state how many **distinctly identified** events remain after deduplication. How should two records sharing a key but differing in payload be handled?

**Hint:** with `(tenantId, eventId)`, three distinct events remain. Matching keys with differing payloads indicate a data conflict and should not be silently treated as valid duplicates.

### Exercise 4: Two Pipelines with Reordered Inputs

A report grouping monetary amounts by SKU receives two lists containing identical records in different orders.

**Requirement:** state when exact identical outputs are expected, and when ordering or arithmetic can cause differences.

**Hint:** with exact integers, valid non-duplicate events, and deterministic grouping, per-SKU sums are order-independent. With floats or stateful event semantics, further care is needed.

### Exercise 5: Reproducing Historical Outputs

Two reruns of the same old order yield two different tax totals even though order data did not change.

**Requirement:** list at least three missing facts or policies and how to store them for reproducibility.

**Hint:** tax rule version, effective timestamp, tax jurisdiction, rounding rule, reference tables, and currency can all affect the outcome.

### Exercise 6: N→1 Transformation With Traceability

Three transaction rows are aggregated into one daily total per product code.

**Requirement:** define the aggregate record's ID and how it links back to source transaction IDs.

**Hint:** use a scoped group key combining date, SKU, and policy version. Store lineage or a source-lookup table; never assign one arbitrary source transaction's ID as the aggregate record's ID.

### Exercise 7: Handling Write Conflicts

Two workers both read `version = 12`, both compute new records using a deterministic function, and both attempt to write `version = 13`.

**Requirement:** specify the condition needed in the write query and the required behavior after a worker hits a conflict.

**Hint:** conditional write `WHERE version = 12`, checking affected row count inside a transaction. The losing worker must re-read and recompute or return a conflict, never overwrite using the stale snapshot.

## 22. Key Takeaways

To keep a data transformation pipeline trustworthy, carry three questions throughout:

- **Identity:** which entities does the output still represent? Are dropped, merged, or split records accounted for by keys and lineage?
- **Constraints:** under what preconditions does each step accept data, and what postconditions must it prove before handing off?
- **Determinism:** which facts affect the output? Are they all passed explicitly or pinned via clear contracts, versions, and orderings?

A pipeline can combine pure functions, boundary immutability, and exclusively owned mutable workspaces for speed. At scale, SoA, batching, ECS, and SIMD help exploit memory locality and CPU resources. Nevertheless, **performance never repairs lost identities, broken constraints, or non-reproducible outputs**.

The core value of **DATA_ORIENTED_PROGRAMMING** is turning implicit assumptions into **observable, testable, and explainable data contracts and transformations**. When every step honors its commitments, the entire pipeline becomes easier to maintain, optimize, and trust.
