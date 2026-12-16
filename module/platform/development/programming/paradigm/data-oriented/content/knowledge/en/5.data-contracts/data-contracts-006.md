# Distinguishing Structural, Conversion, and Business Errors

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **structural errors**, **conversion errors**, and **business/domain errors** by how they arise and who handles them.
2. Design a clear data flow: **raw input → structure checks → conversion/normalization → domain rule checks → valid data for processing**.
3. Build an error contract with **stable error codes, error categories, field paths, and messages**, and choose between reporting one error or multiple errors.
4. Write TypeScript examples using `unknown`, runtime checks, controlled conversions, and explicit `Result` outputs.
5. Separate expected input errors from system errors, and know how to map errors to APIs, logging, testing, and batch processing.
6. Explain why catching errors at the right boundary helps reduce hard-to-control mutable state while remaining compatible with performance requirements.

## 1. Why Classify Errors?

In Data-Oriented Programming (DOP), data is central: the system needs to know **what shape** the data has, which types/units it can be **interpreted** into, and whether it **satisfies business rules**. If everything is lumped into a single `"Invalid data"` message, users do not know what to fix, and developers cannot tell whether the problem occurred during schema checking, parsing, or business logic.

Consider three requests sent to an order creation API:

```json
// Example A: quantityText is a number, violating the string type contract.
{
  "customerId": "C-77",
  "lines": [{ "sku": "BOOK-7", "quantityText": 2 }]
}
```

```json
// Example B: valid string type, but cannot be converted to an integer.
{
  "customerId": "C-77",
  "lines": [{ "sku": "BOOK-7", "quantityText": "2.5" }]
}
```

```json
// Example C: converts to integer 0, yet violates selling rules.
{
  "customerId": "C-77",
  "lines": [{ "sku": "BOOK-7", "quantityText": "0" }]
}
```

These three values cause three different kinds of problems:

- **A — structural:** the field has the wrong type compared to the raw data contract.
- **B — conversion:** the string exists and has the right type, but cannot be converted under the rule "non-negative integer written in decimal."
- **C — business:** `0` is a valid integer after conversion, yet order quantity must be greater than 0.

This separation is especially helpful when a system processes data from multiple sources: HTTP, CSV files, message queues, legacy databases, or inter-service events. It creates **clear trust boundaries**, allowing each processing function to do one job well.

> Error classification is **a contract chosen by the system**, not a fixed law of a programming language. The same value may be classified differently if the input schema differs. State clearly "which inputs are accepted" before deciding error category names.

## 2. Three Error Categories Through the Lens of Data Contracts

| Category | Check question | Examples | Appropriate detection point | Handling approach |
|---|---|---|---|---|
| **Structural** | Are required fields present with the right types, object/list shapes, and data variants? | `lines` must be an array but received a string; missing `customerId` | Schema/shape check at boundary | Require fixing payload structure or schema version |
| **Conversion** | Can the value be converted unambiguously from external representation to canonical type/unit? | `"12.5"` to integer; invalid calendar date; number beyond safe range | Explicit parser/converter | Return format, unit, precision, or range errors |
| **Business** | Does a value with valid type/semantics satisfy domain rules in the current context? | Quantity `0`; out of stock; closed order; quota exceeded | Domain/use-case validation function | Reject or suggest a valid action per rules |

**Another example — delivery date:**

- Sending `{ "deliveryDate": 42 }` when the contract expects a string is a structural error.
- Sending `"tomorrow"` when the converter only accepts ISO dates `YYYY-MM-DD` is a conversion error.
- Sending a valid date that is in the past or outside a carrier's delivery window can be a business error.

Rules must be documented clearly so two development teams do not report different errors for the same input.

### 2.1. Where do input syntax errors fit?

Before checking structure, a reader may fail to parse JSON due to a missing comma or brace:

```text
{ "customerId": "C-77", "lines": [
```

This is strictly a **syntax or decoding error** at the protocol layer. An API may group it with structural errors at the input boundary or define a separate `SYNTAX` category. In this lesson, we assume the adapter has already parsed JSON into a JavaScript `unknown` value; our TypeScript examples start at structural checking. Never treat JSON syntax errors as business errors.

Similarly, network timeouts, lost database connections, or out-of-memory conditions are **system/operational errors**, not part of the three expected data error categories above. They need their own handling and observability strategies.

## 3. Viewing Errors as Failures of a Staged Contract

A data processing pipeline can be illustrated as follows:

```mermaid
flowchart TD
    A["External source<br/>JSON / CSV / queue"] --> P["Decode / parse"]
    P --> S["Check structure<br/>shape, required, types"]
    S -->|Valid| C["Convert and normalize<br/>units, numbers, dates"]
    S -->|Invalid| E1["STRUCTURE errors"]
    C -->|Valid| B["Check business rules<br/>invariants, state, catalog"]
    C -->|Invalid| E2["CONVERSION errors"]
    B -->|Valid| D["Domain data<br/>qualified for processing"]
    B -->|Invalid| E3["BUSINESS errors"]
    D --> U["Use case / state transition"]
```

Each box should have a specific input and output contract:

\[
\begin{aligned}
\operatorname{checkShape}&: \text{unknown}\to\operatorname{Result}(\text{RawDTO}, \text{StructureIssues})\\
\operatorname{convert}&: \text{RawDTO}\to\operatorname{Result}(\text{DomainInput}, \text{ConversionIssues})\\
\operatorname{checkBusiness}&: \text{DomainInput}\times\text{Snapshot}\to\operatorname{Result}(\text{AcceptedData}, \text{BusinessIssues})
\end{aligned}
\]

Here, **Snapshot** refers to contextual information fetched from an authoritative source at a point in time, such as a price and inventory catalog. Business functions can take the snapshot as a parameter instead of querying the database directly.

Having three stages does not mandate creating three classes, three services, or three HTTP endpoints. For small features, they can be implemented as functions inside one module. What matters is **clear error causes and detection timing**.

### 3.1. Same value, error category depends on the contract

Suppose `quantity` in an API is defined as a **JSON integer**, not a string:

```json
{ "quantity": 2.5 }
```

If the schema requires an integer right at the structural layer, this is a structural/schema error. If the schema only requires `number`, rejecting `2.5` under "order quantity must be an integer" could be classified as a business error. If the system receives the string `"2.5"` and attempts to convert it to an integer, that is a conversion error.

There is no need to debate "absolute naming truth"; align on **rules, error codes, and handling** across all parties sharing the contract.

## 4. Designing Error Info as Structured Data

Returning a bare string `"Invalid product"` is usually insufficient. Errors need stable codes and locations so clients know which field failed.

A reference result format:

```json
{
  "ok": false,
  "issues": [
    {
      "category": "CONVERSION",
      "code": "INVALID_INTEGER_TEXT",
      "path": "$.lines[0].quantityText",
      "message": "Quantity must be written as non-negative integer digits."
    }
  ]
}
```

Components:

| Field | Meaning | Notes |
|---|---|---|
| `category` | Primary cause group | `STRUCTURE`, `CONVERSION`, `BUSINESS` |
| `code` | Programmatic error identifier | Stable, independent of display language |
| `path` | Location of offending data | `$.lines[0].quantityText` or JSON Pointer; use a consistent convention |
| `message` | Human-readable description | Can be localized to the user's language |
| `details` (optional) | Publicly safe bounds or expected values | Never expose sensitive information |

Do not make clients parse `message` strings because phrasing can change with localization, wording updates, or product policies. Rely on `code` and `path` to highlight fields, show guidance, or offer next actions.

### 4.1. Fail-fast vs. collecting multiple errors

Two common strategies:

- **Fail-fast:** stop on the first error; suits sequential checks, dependent errors, or situations where leaking extra info should be avoided.
- **Collect errors:** gather multiple independent errors in one pass; useful for forms with dozens of fields or large file imports so users can fix everything in one round.

Never run business checks on unconverted data merely to "collect all errors." For instance, if `quantityText` holds `"abc"`, quantity calculations must not run with `NaN`. When collecting errors across stages, branch per validated record/field and respect dependencies between steps.

### 4.2. Security when reporting errors

Messages like "another account owns this order" or "secret SKU is in another warehouse" can leak unauthorized information. The application layer must check permissions and may return generic codes such as `NOT_FOUND` or `FORBIDDEN` per security policy. Internal errors should be logged under controlled policies, never sending stack traces or raw SQL strings to clients.

## 5. TypeScript Example: Ordering via a Three-Stage Pipeline

We build a hypothetical API accepting this payload:

```json
{
  "customerId": "C-77",
  "lines": [
    { "sku": "BOOK-7", "quantityText": "2" },
    { "sku": "PEN-1", "quantityText": "3" }
  ]
}
```

**Example assumptions:**

- Input is an object with `customerId: string` and `lines` as an array of `{ sku: string, quantityText: string }` objects.
- `quantityText` uses decimal digit strings; surrounding whitespace is allowed, while `"02"`, `"2.0"`, `"+2"`, and `"2e3"` are **rejected**.
- Conversion only permits integers within JavaScript `number` safe range; `"0"` **converts validly** and is later rejected by ordering rules.
- Each order must have at least one line; SKUs are non-empty and unique; per-line quantity is 1 to 100 and must not exceed known stock.
- Prices are integer VND fetched from a **trusted catalog snapshot**, never trusting client-supplied unit prices.
- This example only describes validation and producing an **order quote**, without reserving stock, charging payments, or writing orders to a database.

The TypeScript snippets in section 5 appear in order and can be combined into one file to try out.

### 5.1. Result types and error classification

```typescript
type ErrorCategory = "STRUCTURE" | "CONVERSION" | "BUSINESS";

type ErrorCode =
  | "EXPECTED_OBJECT"
  | "MISSING_OR_WRONG_TYPE"
  | "EXPECTED_ARRAY"
  | "INVALID_INTEGER_TEXT"
  | "INTEGER_OUT_OF_RANGE"
  | "EMPTY_CUSTOMER"
  | "EMPTY_LINES"
  | "INVALID_SKU"
  | "DUPLICATE_SKU"
  | "INVALID_QUANTITY"
  | "UNKNOWN_PRODUCT"
  | "PRODUCT_UNAVAILABLE"
  | "INSUFFICIENT_STOCK"
  | "INVALID_CATALOG"
  | "TOTAL_OVERFLOW";

type Issue = Readonly<{
  category: ErrorCategory;
  code: ErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<Issue> }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure<T>(issues: ReadonlyArray<Issue>): Result<T> {
  return { ok: false, issues };
}

function issue(
  category: ErrorCategory,
  code: ErrorCode,
  path: string,
  message: string
): Issue {
  return { category, code, path, message };
}
```

With the `Result<T>` union type, callers inspect `ok` to know which branch is safe to access. Expected errors are represented as data without relying on exception message strings from third-party libraries.

Separating `ErrorCode` from `message` also allows wording changes or localization while keeping the API stable.

### 5.2. Stage 1 — checking structure

We keep quantities as **strings** in the raw input model. That makes it explicit where conversion happens.

```typescript
type RawLine = Readonly<{
  sku: string;
  quantityText: string;
}>;

type RawOrder = Readonly<{
  customerId: string;
  lines: ReadonlyArray<RawLine>;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function checkStructure(raw: unknown): Result<RawOrder> {
  if (!isRecord(raw)) {
    return failure([
      issue("STRUCTURE", "EXPECTED_OBJECT", "$",
        "Input must be an object.")
    ]);
  }

  const customerId = raw.customerId;
  const linesRaw = raw.lines;

  if (typeof customerId !== "string") {
    return failure([
      issue("STRUCTURE", "MISSING_OR_WRONG_TYPE",
        "$.customerId", "customerId must be a string.")
    ]);
  }

  if (!Array.isArray(linesRaw)) {
    return failure([
      issue("STRUCTURE", "EXPECTED_ARRAY",
        "$.lines", "lines must be an array.")
    ]);
  }

  const lines: RawLine[] = [];
  const issues: Issue[] = [];

  for (let i = 0; i < linesRaw.length; i++) {
    const line: unknown = linesRaw[i];
    const path = "$.lines[" + i + "]";

    if (!isRecord(line)) {
      issues.push(issue("STRUCTURE", "EXPECTED_OBJECT",
        path, "Each line must be an object."));
      continue;
    }

    if (typeof line.sku !== "string") {
      issues.push(issue("STRUCTURE", "MISSING_OR_WRONG_TYPE",
        path + ".sku", "sku must be a string."));
    }

    if (typeof line.quantityText !== "string") {
      issues.push(issue("STRUCTURE", "MISSING_OR_WRONG_TYPE",
        path + ".quantityText", "quantityText must be a string."));
    }

    if (typeof line.sku === "string" &&
        typeof line.quantityText === "string") {
      lines.push({
        sku: line.sku,
        quantityText: line.quantityText
      });
    }
  }

  if (issues.length > 0) return failure(issues);
  return success({ customerId, lines });
}
```

`checkStructure` **does not yet** check `"0"`, `"2.5"`, or inventory levels. It only guarantees that the fields required by the converter exist with matching types.

Points to note:

1. **Use `unknown` at boundaries.** Writing `const raw = JSON.parse(text) as RawOrder` casts without runtime validation.
2. **Check for `null` and arrays.** In JavaScript, `typeof null === "object"` and arrays are also objects; checking `typeof` alone is not enough.
3. **Distinguish missing fields from mistyped values.** The example combines them into `MISSING_OR_WRONG_TYPE` for brevity. Real APIs may separate `REQUIRED_FIELD` and `WRONG_TYPE`.
4. **Do not pull arbitrary external properties into the domain.** The function selects only needed fields; unknown-field handling (ignore vs. reject) must align with contract versions.
5. **Do not mistake `Readonly` for runtime validation.** `Readonly` restricts assignments in TypeScript; it neither validates JSON nor freezes objects at runtime.

### 5.3. Stage 2 — controlled conversion and normalization

After structure is valid, we convert quantities from strings to safe integers and trim whitespace on identifiers per the example convention:

```typescript
type OrderLineInput = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderInput = Readonly<{
  customerId: string;
  lines: ReadonlyArray<OrderLineInput>;
}>;

function convertOrder(raw: RawOrder): Result<OrderInput> {
  const lines: OrderLineInput[] = [];
  const issues: Issue[] = [];

  for (let i = 0; i < raw.lines.length; i++) {
    const rawLine = raw.lines[i];
    const text = rawLine.quantityText.trim();
    const path = "$.lines[" + i + "].quantityText";

    // Only accept canonical decimal non-negative integers.
    // "0" converts cleanly; the > 0 rule belongs to the business layer.
    if (!/^(0|[1-9][0-9]*)$/.test(text)) {
      issues.push(issue("CONVERSION", "INVALID_INTEGER_TEXT",
        path, "Quantity must be a non-negative integer string."));
      continue;
    }

    const quantity = Number(text);
    if (!Number.isSafeInteger(quantity)) {
      issues.push(issue("CONVERSION", "INTEGER_OUT_OF_RANGE",
        path, "Quantity exceeds safe integer range."));
      continue;
    }

    lines.push({
      sku: rawLine.sku.trim(),
      quantity
    });
  }

  if (issues.length > 0) return failure(issues);

  return success({
    customerId: raw.customerId.trim(),
    lines
  });
}
```

**Why avoid automatic coercion?**

```typescript
Number("");          // 0
Number("   ");       // 0
parseInt("12abc", 10); // 12
Number("2e3");       // 2000
Number("9007199254740993"); // may be rounded, inaccurate
```

These expressions can produce results the sender **never intended** or the contract forbids. Validating format before converting prevents turning bad data into a seemingly valid value.

**Not every normalization is harmless.** Uppercasing `sku`, stripping diacritics, changing timezones, or changing currency units can alter meaning and cause ID collisions. Normalize only when explicitly specified in the contract; otherwise, keep data unchanged and reject non-conforming values. This example deliberately trims whitespace per the stated rules.

**Numeric and monetary limits:** `Number.isSafeInteger` checks exact integer range in JavaScript `number`. For large numeric IDs, high-precision money, or values exceeding safe range, consider `bigint` or an appropriate decimal library with explicit serialization and API contracts. Never coerce monetary data directly into `Float32Array` just to save memory.

### 5.4. Stage 3 — business validation with meaningful data

After conversion, `quantity` is a safe integer, though it could still be `0`. Next, the use case applies ordering domain rules and product info from a trusted source.

```typescript
type CatalogProduct = Readonly<{
  sku: string;
  active: boolean;
  stock: number;
  unitPriceVnd: number;
}>;

type OrderQuote = Readonly<{
  customerId: string;
  currency: "VND";
  totalVnd: number;
  lineCount: number;
}>;

function checkBusiness(
  input: OrderInput,
  catalog: ReadonlyMap<string, CatalogProduct>
): Result<OrderQuote> {
  const issues: Issue[] = [];

  if (input.customerId === "") {
    issues.push(issue("BUSINESS", "EMPTY_CUSTOMER",
      "$.customerId", "Customer ID must not be empty."));
  }
  if (input.lines.length === 0) {
    issues.push(issue("BUSINESS", "EMPTY_LINES",
      "$.lines", "Order requires at least one line."));
  }

  const seen = new Set<string>();
  let totalVnd = 0;

  for (let i = 0; i < input.lines.length; i++) {
    const line = input.lines[i];
    const path = "$.lines[" + i + "]";

    if (line.sku === "") {
      issues.push(issue("BUSINESS", "INVALID_SKU",
        path + ".sku", "SKU must not be empty."));
      continue;
    }
    if (seen.has(line.sku)) {
      issues.push(issue("BUSINESS", "DUPLICATE_SKU",
        path + ".sku", "SKU must not repeat in an order."));
      continue;
    }
    seen.add(line.sku);

    if (line.quantity < 1 || line.quantity > 100) {
      issues.push(issue("BUSINESS", "INVALID_QUANTITY",
        path + ".quantityText", "Line quantity must be from 1 to 100."));
      continue;
    }

    const product = catalog.get(line.sku);
    if (!product) {
      issues.push(issue("BUSINESS", "UNKNOWN_PRODUCT",
        path + ".sku", "Cannot order this SKU."));
      continue;
    }

    if (!product.active) {
      issues.push(issue("BUSINESS", "PRODUCT_UNAVAILABLE",
        path + ".sku", "Product is not currently sellable."));
      continue;
    }

    // Catalog is validated when loaded/restored.
    if (!Number.isSafeInteger(product.stock) ||
        product.stock < 0 ||
        !Number.isSafeInteger(product.unitPriceVnd) ||
        product.unitPriceVnd < 0 ||
        product.sku !== line.sku) {
      issues.push(issue("BUSINESS", "INVALID_CATALOG",
        path + ".sku", "Invalid product data."));
      continue;
    }

    if (line.quantity > product.stock) {
      issues.push(issue("BUSINESS", "INSUFFICIENT_STOCK",
        path + ".quantityText", "Quantity exceeds available stock."));
      continue;
    }

    const lineTotal = line.quantity * product.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(totalVnd + lineTotal)) {
      issues.push(issue("BUSINESS", "TOTAL_OVERFLOW",
        path, "Total amount exceeds calculation limits."));
      continue;
    }

    totalVnd += lineTotal;
  }

  if (issues.length > 0) return failure(issues);

  return success({
    customerId: input.customerId,
    currency: "VND",
    totalVnd,
    lineCount: input.lines.length
  });
}
```

At this stage, **structure and conversion have already been guaranteed** by the preceding two functions. Domain rules can focus on conditions that truly matter: valid customer, sellable item, sufficient stock, quantity limits, and pricing logic.

In this example, `INVALID_CATALOG` is placed in `BUSINESS` to return a unified `Result`, yet in real systems errors from **corrupted internal catalog data** are data-source/system errors requiring operational alerts rather than user-fixable errors. Therefore, APIs should further classify by **error origin** before deciding the response.

**Important on concurrency:** stock in `catalog` is only a snapshot. After this function returns a valid quote, another order could buy out the stock. Actual order placement must check and reserve/deduct inventory with an appropriate consistency mechanism (transactions, conditional updates, reservations), never treating a snapshot check as a stock guarantee.

### 5.5. Composing the three stages into a clear orchestration function

```typescript
function inspectOrder(
  raw: unknown,
  catalog: ReadonlyMap<string, CatalogProduct>
): Result<OrderQuote> {
  const structured = checkStructure(raw);
  if (!structured.ok) return structured;

  const converted = convertOrder(structured.value);
  if (!converted.ok) return converted;

  return checkBusiness(converted.value, catalog);
}

const rawGood: unknown = {
  customerId: "C-77",
  lines: [
    { sku: "BOOK-7", quantityText: "2" },
    { sku: "PEN-1", quantityText: "3" }
  ]
};

const catalog = new Map<string, CatalogProduct>([
  ["BOOK-7", {
    sku: "BOOK-7", active: true,
    stock: 10, unitPriceVnd: 50_000
  }],
  ["PEN-1", {
    sku: "PEN-1", active: true,
    stock: 100, unitPriceVnd: 5_000
  }]
]);

const result = inspectOrder(rawGood, catalog);
// {
//   ok: true,
//   value: {
//     customerId: "C-77", currency: "VND",
//     totalVnd: 115000, lineCount: 2
//   }
// }
```

Because all functions share `Result<T>`, success and failure paths are clear: if the current stage fails, the next stage **does not run on data that failed the contract**.

This also makes testing cleanly separable:

- Shape checking needs no catalog.
- Conversion can be tested with fixed `RawOrder` values.
- Domain rules can be tested with `OrderInput` and in-memory catalog snapshots.
- Orchestration can be tested by returned error categories without a real database.

## 6. Situations That Look Similar on the Surface Yet Differ in Nature

| Input or situation | Structure | Conversion | Business | Outcome under example contract |
|---|---|---|---|---|
| `lines: "BOOK-7"` | Wrong type (not an array) | Not run | Not run | `STRUCTURE / EXPECTED_ARRAY` |
| Missing `quantityText` | Missing required field | Not run | Not run | `STRUCTURE / MISSING_OR_WRONG_TYPE` |
| `quantityText: 2` | Wrong type (expects string) | Not run | Not run | `STRUCTURE / MISSING_OR_WRONG_TYPE` |
| `quantityText: "2.5"` | Valid type | String is not integer text | Not run | `CONVERSION / INVALID_INTEGER_TEXT` |
| `quantityText: "9007199254740993"` | Valid type | Exceeds safe integer | Not run | `CONVERSION / INTEGER_OUT_OF_RANGE` |
| `quantityText: "0"` | Valid type | Converts to 0 | Quantity must be ≥ 1 | `BUSINESS / INVALID_QUANTITY` |
| `quantityText: "101"` | Valid type | Converts to 101 | Exceeds 100/line limit | `BUSINESS / INVALID_QUANTITY` |
| `quantityText: "4"`, stock is 3 | Valid type | Converts to 4 | Insufficient stock | `BUSINESS / INSUFFICIENT_STOCK` |
| `sku: "NOT-EXIST"` | Valid type | Trims to string | SKU does not exist | `BUSINESS / UNKNOWN_PRODUCT` |
| `customerId: "   "` | Valid type | Trims to empty string | Missing meaningful customer ID | `BUSINESS / EMPTY_CUSTOMER` |

This table can serve as a **test decision table**. The key is checking **error category, error code, and path**, not merely asserting `ok: false`.

## 7. When to Convert, When to Reject?

Data sources can come from multiple systems with different representations. Conversion helps systems use a consistent internal model, yet overly permissive automatic conversions can mask bugs.

### 7.1. Conversion rules must be explicit

| External data | Safe to convert when | Risk if converted arbitrarily |
|---|---|---|
| `"1200"` to integer | Contract accepts integer strings | `"12abc"` silently truncated to 12 |
| `"2026-12-13"` to date | Clear date standard, timezone, and interpretation | Date shifted due to timezone |
| `"1.25"` to money | Units, precision, and rounding known | Off-by-cent or precision drift |
| `"active"` to enum | Published mapping table exists | Drops new state values or misinterprets meaning |
| `null` to default value | Explicit, valid defaulting rule exists | Blurs "not provided" with "none" |
| Whitespace-padded string to canonical code | Contract permits trimming | Two distinct IDs accidentally collapse into one |

For example, `"1,234"` can mean one thousand two hundred thirty-four or one point two three four depending on locale. If a system must accept numbers across regions, formats must be explicitly transmitted and checked. Do not guess locale from content.

### 7.2. Missing, null, empty, and zero are distinct values

Four cases can carry different semantics:

```json
{}
```

```json
{ "discountCode": null }
```

```json
{ "discountCode": "" }
```

```json
{ "discountCode": "0" }
```

In a partial update API, **omitting a field** may mean "keep unchanged," whereas `null` means "clear value." If a converter collapses both into an empty string, the system loses user intent.

For money, `0` is often valid and significant; never use truthy checks like `if (!amount)` that equate `0` with `undefined`.

### 7.3. Conversion can be a lossy operation

Converting floats to integers via rounding, normalizing Unicode, converting timezones, or stripping unknown fields can all alter data. If you do so, document **rules and consequences** in the contract:

- Is the system **parsing** an equivalent representation or **transforming meaning**?
- Which values are accepted and which are rejected?
- Should raw input be stored for auditing?
- Should schema version or conversion policy be recorded for reproducibility?

**Never use rounding to "fix" invalid input** when the domain requires exact integers. For example, quantity `2.5` must be rejected, not quietly turned into `3`.

## 8. Separating Structural Rules from Business Invariants

A schema can define `minimum: 1` for quantity. So is `quantity = 0` a schema error or a business error?

Answer: **it depends on the agreed architectural boundary**.

There are two sound approaches:

1. **Place all simple invariants in the API schema.** Then `quantity < 1` is reported as a validation/schema error at the boundary. This works well if the API wants early rejection and shares schemas with frontends.
2. **Keep schemas focused on representation and the domain focused on rules.** Then integer `0` parses cleanly and is rejected by the domain. This cleanly separates conversion from business decisions.

In this lesson, we chose the second approach to highlight the three error categories. Real systems may check the same invariant at both the boundary and the domain for different reasons: the boundary gives fast feedback, while the domain protects state across all entry points (HTTP, queues, CLIs, jobs).

**Never rely solely on the frontend or JSON Schema to protect core invariants**, because data can also arrive via background jobs, integrations, or internal code.

### 8.1. Business rules can depend on current state

A request that passes both schema and conversion checks can still fail:

- Order is already paid and cannot be modified.
- Account lacks permission to request a refund.
- Customer exceeded purchase limits.
- Promotional price has expired.
- Ordered quantity exceeds inventory.
- Voucher code has already been redeemed.

These rules require additional **domain context** or data fetched from repositories. Fetch context in the orchestration layer and pass it into decision functions where possible. When data is read at different times, account for concurrency and transactions.

### 8.2. A business error does not always mean "user entered bad input"

A request may be valid when submitted yet rejected due to resource contention, such as another buyer purchasing the last item. That is not a conversion error. The API can return a helpful message like "Insufficient stock remaining," prompting the user to refresh the quote or adjust quantity.

At the same time, this error may disappear after system state changes; retry logic, UI display, and compensation depend on business rules. Do not blindly retry commands that could cause duplicate writes.

## 9. I/O Boundaries and Error Origins

A real system has more than three functions: it includes HTTP adapters, repositories, catalog services, queues, and monitoring tools.

```mermaid
flowchart LR
    H["HTTP / Queue / File"] --> S["Decode + shape"]
    S --> C["Convert"]
    C --> A["Use case"]
    R["Repository / external API"] --> A
    A --> D["Domain decision"]
    D --> W["Write / publish"]
    S -.-> E["Error mapper"]
    C -.-> E
    A -.-> E
    D -.-> E
    W -.-> E
```

**Data errors and infrastructure errors must be separated:**

| Situation | Nature | Typical handling |
|---|---|---|
| Malformed `quantityText` | Conversion | Return format error; do not auto-retry |
| Product discontinued | Business | Return rejection; let user pick another item |
| Database timeout | Infrastructure | Log error; retry only if deadlines and idempotency allow |
| Cannot parse JSON | Syntax/decoding | Report malformed syntax; do not invoke domain |
| Internal data violates invariant | Data integrity / system | Alert operations; limit leaked details |
| Stale-version write conflict | Concurrency/business conflict | Reload state; decide whether to retry or report conflict |
| Unauthorized to view resource | Authorization | Check before disclosing data, per access policy |

Never use `catch (error) { return INVALID_INPUT; }` for all exceptions. That turns server failures into client errors, hides operational incidents, and triggers bad retries.

### 9.1. Attaching errors to stages for observability

Useful metrics:

- `STRUCTURE` error counts by endpoint and client version.
- `CONVERSION` error counts by field name or external data type.
- `BUSINESS` error rates by business error code (without logging sensitive values).
- Infrastructure error rates, timeouts, retries, and circuit breakers.
- Processing latency per stage and volume rejected before reaching the domain.

If a deployment causes a spike in `INVALID_INTEGER_TEXT` from one client, the cause may be a data format change. If `INSUFFICIENT_STOCK` rises during peak hours, that reflects business demand. If database timeouts climb, investigate infrastructure—fixing schemas will not help.

For tracing, use a **correlation ID / trace ID** rather than storing full payloads containing customer data. Ensure logs redact or mask sensitive information.

## 10. Mapping Errors to HTTP and UIs

At the API layer, internal error codes can map to suitable responses.

| Error group | Common HTTP status considered | Example |
|---|---|---|
| Invalid JSON syntax | `400 Bad Request` | Missing brace in JSON |
| Invalid request structure | `400` or `422 Unprocessable Content` per API convention | Wrong field type, missing required array |
| Impossible conversion | `400` or `422` | Malformed numeric string |
| Unsatisfied business rule | `422`, `409 Conflict`, or another contextual status | Quantity 0, conflicting order state |
| Unauthorized | `403 Forbidden` or `404` to limit disclosure | Does not own the order |
| Resource not found | `404 Not Found` | Order does not exist |
| Overloaded external dependency | `503 Service Unavailable` or suitable code | Service temporarily unavailable |
| Unexpected server error | `500 Internal Server Error` | Programming bug / unhandled exception |

**There is no mandatory 1-to-1 mapping** between the three error categories and HTTP status codes. Many APIs use `422` for both validation and business errors; others use `400` for any invalid payload. What matters is consistency, clear API documentation, and letting clients rely on specific **error codes**.

Example UI binding fields via `path`:

```json
{
  "error": {
    "code": "INVALID_QUANTITY",
    "category": "BUSINESS",
    "issues": [
      {
        "path": "$.lines[0].quantityText",
        "message": "Line quantity must be from 1 to 100."
      }
    ],
    "traceId": "example-trace-id"
  }
}
```

`traceId` is illustrative only. In a real app, pull the trace ID from your tracing system and ensure no auth tokens or internal details leak.

### 10.1. Stability of the error contract

A client may use `INVALID_QUANTITY` to show different guidance than `INSUFFICIENT_STOCK`. Therefore:

- Avoid changing the meaning of published error codes.
- If changing schemas or enums, manage versioning and compatibility.
- Never force clients to parse `message` strings.
- Specify whether `path` uses JSONPath-like syntax or JSON Pointer, and whether it references **raw input** or the post-normalization model.
- Distinguish errors fixable by changing the request from errors requiring refreshing state from the server.

A consistent error contract is part of the **data contract**, not merely decoration over exceptions.

## 11. Testing: Distinguishing Root Causes, Not Just Detecting Failure

Test along each function's boundary rather than only calling `inspectOrder` and asserting `ok === false`.

### 11.1. Three-stage test matrix

| Test case | Input or state | Expected result |
|---|---|---|
| Shape missing `lines` | `{ customerId: "C-77" }` | `STRUCTURE / EXPECTED_ARRAY` |
| Shape wrong `sku` | `sku: 23` | `STRUCTURE / MISSING_OR_WRONG_TYPE` |
| Conversion bad string | `quantityText: "1.5"` | `CONVERSION / INVALID_INTEGER_TEXT` |
| Conversion safe-range overflow | `quantityText: "9007199254740993"` | `CONVERSION / INTEGER_OUT_OF_RANGE` |
| Business quantity 0 | `quantityText: "0"` | `BUSINESS / INVALID_QUANTITY` |
| Business exceeds stock | Quantity 5, stock 3 | `BUSINESS / INSUFFICIENT_STOCK` |
| Business duplicate SKU | Two lines with same SKU | `BUSINESS / DUPLICATE_SKU` |
| Success | BOOK 2 × 50,000, PEN 3 × 5,000 | `totalVnd = 115000` |

### 11.2. Example testing error code and category

```typescript
const wrongType: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: 2 }]
};

const structureResult = inspectOrder(wrongType, catalog);

if (structureResult.ok ||
    structureResult.issues[0]?.category !== "STRUCTURE") {
  throw new Error("Must report structural error");
}

const badNumber: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: "2.5" }]
};

const conversionResult = inspectOrder(badNumber, catalog);

if (conversionResult.ok ||
    conversionResult.issues[0]?.code !== "INVALID_INTEGER_TEXT") {
  throw new Error("Must report conversion error");
}

const zeroQuantity: unknown = {
  customerId: "C-77",
  lines: [{ sku: "BOOK-7", quantityText: "0" }]
};

const businessResult = inspectOrder(zeroQuantity, catalog);

if (businessResult.ok ||
    businessResult.issues[0]?.code !== "INVALID_QUANTITY") {
  throw new Error("Must report business error");
}
```

With pure functions, fixed inputs can cover edge cases without a real database. For rules depending on stock, order status, permissions, or time, pass explicit snapshots in unit tests and supplement with integration tests for real reads/writes.

**Invariants testable via property-based testing:**

- If `checkStructure` succeeds, every line has string `sku` and `quantityText`.
- If `convertOrder` succeeds, every quantity is a safe non-negative integer.
- If `checkBusiness` succeeds, every line has quantity in `[1, 100]`, unique SKUs, active products, and sufficient stock per snapshot.
- Validators do not mutate input payloads or catalogs.

These properties help expose edge-case bugs across varied inputs, especially long numeric strings, large arrays, or missing/`null` fields.

## 12. Batch Imports and High-Volume Streams

In pipelines handling CSV files or millions of events, one bad record need not fail the whole batch. Decide the **unit of error handling**.

### 12.1. Options when errors occur

| Policy | How it works | Suitable when |
|---|---|---|
| **Reject whole batch** | Persist only if every record is valid | Imports require full atomicity |
| **Accept valid rows** | Persist valid rows, emit per-row error report | Large imports where users want to fix only failed rows |
| **Quarantine / dead-letter** | Route unprocessable events with metadata to isolation | Streaming sources requiring investigation and replay |
| **Fail-fast stream** | Halt the entire stream on critical errors | Highly interdependent data where continuing is unsafe |

When ingesting one million records, avoid keeping **every full error payload** in RAM. Cap returned issues per batch, stream validation outputs, or write summaries to a dedicated store. Distinguish data errors that retries cannot fix from transient dependency failures that can be retried.

### 12.2. Error handling and memory budgets

In a batch processing pass:

- Structure: type and schema checks can run per record.
- Conversion: apply unit rules, parsing, and controlled normalization.
- Business: may require catalog lookups; consider batched queries to avoid N+1 round trips.
- Reporting: retain only needed row numbers, error codes, and paths; bound in-memory state.

Here **Data-Oriented Design** principles complement Data-Oriented Programming: if a profiler shows scanning or memory is the bottleneck, use projections, batching, columnar (SoA) layouts, or locality-friendly loops. SIMD helps only with suitable arithmetic, contiguous data, and platform support; it does not validate bad inputs. ECS usually fits simulations/games with many components rather than being a default choice for API validation.

### 12.3. Never trade correctness for throughput

Dangerous optimizations:

- Skipping boundary checks because "the producer already validated it."
- Using `parseInt` to avoid rejecting malformed strings.
- Using low-precision floating-point numbers for money.
- Sharing a mutable error object across workers and overwriting `path`.
- Retrying every failed record endlessly, growing queues unboundedly.
- Accumulating overly large batches that push peak memory past limits.

You can optimize **validation execution**—for example, pre-compiling schemas, reducing intermediate allocations, vectorizing numeric checks, or reading only needed columns. Yet the data contract and accepted value set must remain unchanged unless version policies are intentionally updated.

## 13. Common Design Mistakes

### Mistake 1: Casting instead of validating

`raw as OrderInput` only changes how the compiler views the value, not the runtime data. Use parsers at the `unknown` boundary.

### Mistake 2: Letting converters decide business policy

A converter that silently turns `"0"` into `1` or clamps quantities to stock has intervened in business logic. Let converters transform representations and let the domain approve or reject.

### Mistake 3: Catching everything with `try/catch` and returning `INVALID_INPUT`

Server errors get masked, monitoring is skewed, and clients cannot tell when to retry. Separate expected errors in `Result` from infrastructure/unexpected errors and log per policy.

### Mistake 4: Checking only once on the frontend

Data can arrive from other APIs, jobs, or message queues. The domain must continue guarding critical invariants wherever state changes.

### Mistake 5: Returning business errors before checking permissions

A message like "only 3 units left in private warehouse" can leak information. Access rights should be checked at the use-case boundary; error responses must respect the caller's visibility scope.

### Mistake 6: Conflating missing fields, null, empty strings, and zero

These values can carry distinct meanings under the contract. Especially in partial updates, conflating missing and `null` can accidentally delete data.

### Mistake 7: Using error category names to bypass domain semantics

"Quantity 0" may be a schema or business error by design, yet it must never be accepted just because parsing succeeded. Enforce consistent invariants across every update path.

### Mistake 8: Checking stock and assuming order placement succeeded

Snapshot checks do not guarantee state stays true until write time. Use transactions, conditional updates, or reservation mechanisms to keep consistency.

## 14. Workflow for a New API

1. **Describe raw input:** which data types, required fields, arrays, and variants are accepted?
2. **Define internal representation:** integers vs. decimals, currency units, timestamps/timezones, enums, and identifiers.
3. **Set conversion boundaries:** what to parse/normalize, what to reject, and whether any info is lost?
4. **Write domain invariants:** quantity bounds, valid states, permissions, stock, and policy rules.
5. **Define the error contract:** categories, stable codes, paths, messages, and public vs. internal errors.
6. **Decouple logic from I/O:** adapters decode, use cases load context, domain functions process meaningful data.
7. **Choose error strategies:** fail-fast vs. collect; reject batch vs. quarantine individual records.
8. **Write categorized tests:** wrong shape, failed parse, domain violations, broken dependencies, and valid data.
9. **Measure performance on real data:** monitor error rates, per-stage latency, allocations, throughput, and queues.
10. **Manage contract versions:** when changing schemas, converters, or invariants, check old clients and stored data.

## 15. Practice Exercises

### Exercise 1 — Classify errors across three boundaries

An API receives:

```json
{
  "userId": "U-15",
  "deliveryDateText": "2026-02-30",
  "quantityText": "3"
}
```

Contract: `deliveryDateText` is a valid ISO date string; `quantityText` is a non-negative integer string; delivery dates cannot be in the past.

**Task:** Identify at which stage `"2026-02-30"` is rejected; at which stage a valid past date is rejected; and which category `quantityText` as a number instead of a string belongs to.

**Hint:** If the converter checks calendar date validity, Feb 30 fails conversion (`CONVERSION`). A real date earlier than allowed is `BUSINESS`. Wrong type on `quantityText` is `STRUCTURE`.

### Exercise 2 — Preserving intent when receiving `null`

A profile PATCH API specifies: absent `nickname` means unchanged, `nickname: null` means delete nickname, and a non-empty string sets the nickname.

**Task:** Design the input type and a classifier distinguishing all three cases without conflating missing, `null`, and empty string.

**Hint:** Check property existence (e.g., `Object.hasOwn` or `Object.prototype.hasOwnProperty.call` depending on environment) before reading the value; define three explicit update command variants.

### Exercise 3 — Designing error responses

Suppose an order has two lines: line 0 has `quantityText: "3.5"`, and line 1 has `quantityText: "999999999999999999999999"`.

**Task:** Write a unified structured error response with `category`, `code`, `path`, and `message` for both lines. Should `checkBusiness` be called during this request?

**Hint:** Both fall under `CONVERSION`, with distinct codes `INVALID_INTEGER_TEXT` and `INTEGER_OUT_OF_RANGE`. Do not call business logic with incompletely converted data.

### Exercise 4 — Checking inventory invariants

A request has `quantityText: "4"`, the catalog reports stock = 3, and the product is active. The user later retries the request.

**Task:** What error category is this, what should the client guide the user to do, and why does retrying the exact same request not always yield a new outcome?

**Hint:** `INSUFFICIENT_STOCK` is a snapshot-based business error. The client should refresh data or adjust quantity; retrying fails unless stock changes. Under concurrent changes, order placement must use a write-time consistency mechanism.

### Exercise 5 — Distinguishing data-source errors from user errors

The internal catalog returns a negative unit price while the client sent valid fields. Explain why you should not return "customer entered invalid unit price," and where alerts should be placed.

**Hint:** Catalog data is a trusted source expected to uphold its contract yet was corrupted. Validate at the restoration/integration boundary, block operations that could misbehave, and alert operations; client responses should not expose internal details.

## 16. Takeaways

- **Structural errors:** input does not match the shape, fields, or types required by the contract.
- **Conversion errors:** external representation cannot be turned into an internal value under exact, unambiguous rules.
- **Business errors:** meaningful data violates current domain invariants or context.
- **System errors:** timeouts, lost connections, corrupted internal data, or bugs requiring separate handling; never lump blindly into user errors.
- **Each boundary has clear inputs and outputs:** use `unknown`, parsers, converters, business functions, and `Result` appropriately.
- **Keep error codes stable:** clients rely on `code`/`path`; messages can be translated and adjusted.
- **Optimize after measuring:** batching, projections, locality, SoA, or SIMD can cut costs but must never unintentionally alter the valid input set.

In data-oriented programming, accurately separating structural, conversion, and business errors is how you **preserve data meaning across the processing pipeline**. It tells you exactly where data was rejected, why, who can fix it, and what the next function may assume. When contracts are respected, programs become easier to test, less dependent on hidden state, and safely positioned for performance optimization.
