# Field-Path Error Reporting and Collecting Multiple Errors

> **Chapter:** Data Contracts  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Representing data validation errors as structured records, pinpointing exact invalid locations, accumulating independent errors, and returning consistent results to users, APIs, and batch pipelines.

A registration form with 20 fields can have multiple errors at once: an invalid email format, a missing city in the address, and a negative quantity on an order line. If the system only returns a generic **"Invalid data"** message, users do not know what to fix. If each submission only reports the **first error**, users must fix and resubmit repeatedly. If errors are just plain text strings, frontends struggle to attach them to the right inputs or translate them into other languages.

**Data-Oriented Programming (DOP)** emphasizes explicit data contracts, separating processing decisions from side effects, and limiting uncontrolled mutable state. For validation, that mindset leads to a key choice: **errors are data too**. Instead of throwing arbitrary exceptions for every invalid input, we can return a **structured list of errors**, each carrying a field path, an error code, and controlled contextual parameters.

This lesson focuses on two closely related skills:

1. **Pinpointing errors accurately** inside nested objects, arrays, and dynamic fields.
2. **Collecting multiple valid errors at once** without triggering cascading noise or continuing to process unsafe data.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why an error should have a **path**, a **stable code**, and **params** rather than just a prose sentence.
- Represent paths using typed segments, convert them to **JSON Pointer** for API communication, and avoid ambiguity when field names contain dots or slashes.
- Distinguish **fail-fast** from **error accumulation**, knowing when to collect multiple errors and when to halt a branch.
- Structure validation in layers: structure → data types → per-field rules → cross-field constraints → constraints depending on external resources.
- Build a TypeScript validation function taking `unknown` and returning `Result<T>` or a structured list of issues, without I/O inside pure validation.
- Build API error responses, bind errors to UI inputs, test paths, and handle edge cases like oversized arrays, sensitive data, and duplicate errors.

## 2. Input Errors Are Part of the Data Contract

Consider a hypothetical order checkout request:

```json
{
  "customerEmail": "not-valid",
  "shippingAddress": {
    "recipient": "",
    "line1": "12 Street A",
    "city": 42,
    "countryCode": "VNM"
  },
  "items": [
    { "sku": "BOOK-1", "quantity": 0 },
    { "sku": "BOOK-1", "quantity": 2 }
  ]
}
```

A generic `"Invalid request"` string does not explain why it failed. A structured issue list can express:

```json
{
  "code": "validation_failed",
  "issues": [
    { "path": "/customerEmail", "code": "invalid_format" },
    { "path": "/shippingAddress/recipient", "code": "blank" },
    { "path": "/shippingAddress/city", "code": "invalid_type" },
    { "path": "/shippingAddress/countryCode", "code": "invalid_format" },
    {
      "path": "/items/0/quantity",
      "code": "out_of_range",
      "params": { "min": 1, "max": 100 }
    },
    {
      "path": "/items/1/sku",
      "code": "duplicate",
      "params": { "firstIndex": 0 }
    }
  ]
}
```

Each location is identified independently:

- `/customerEmail` is a direct field of the root object.
- `/shippingAddress/city` is a field inside a nested object.
- `/items/0/quantity` is the `quantity` field in array element index **0**.
- `/items/1/sku` pinpoints the duplicate entry colliding with an earlier line.

This response does not assert the transaction was accepted; it simply states **the input contract was not satisfied**.

### 2.1. What should an error record contain?

| Property | Meaning | Example |
| --- | --- | --- |
| `path` | Location in the data structure associated with the error | `/items/1/sku` |
| `code` | Machine-readable, stably defined code | `duplicate` |
| `params` | Safe parameters for display and message translation | `{ "firstIndex": 0 }` |
| `message` or `messageKey` *(optional)* | Presentation hint for users | `validation.quantity.range` |
| `severity` *(optional)* | Distinguishes blocking errors from warnings | `error`, `warning` |

**Do not force client apps to parse `message` strings** such as `"Quantity must be greater than 0"` to infer rules. Messages can change by language, phrasing, or product updates; `code` and `path` require their own contract.

### 2.2. Distinguish overall error codes from per-field error codes

A response may carry a top-level code `validation_failed` indicating the request failed, while each item in `issues` has its own code such as `required`, `invalid_type`, or `duplicate`.

This helps the HTTP layer choose status codes and the UI layer bind field errors. An app might return HTTP 400 for invalid requests or separate syntax errors from data errors per API policy. HTTP codes **do not replace** the issue list, and error codes must be documented to avoid breaking clients when changing representations.

## 3. Field Paths: Do Not Store Only the Leaf Field Name

### 3.1. Why is `field = "quantity"` not enough?

An order can contain hundreds of `items` lines. When an error occurs on `quantity`, a bare field name fails to identify which line:

```text
quantity                   <- missing location
items[0].quantity          <- clearly first line
items[17].quantity         <- clearly 18th line
```

Similar cases arise with:

- `contacts[2].email`: email of the third contact.
- `addresses.billing.city`: city of the billing address.
- `settings["user.name"]`: a map key that literally contains a dot.
- A whole-request constraint, such as choosing two mutually exclusive options at once.

### 3.2. Store paths as typed segments

In source code, a simple option is keeping paths as an **array of segments**:

```typescript
type PathSegment = string | number;
type FieldPath = readonly PathSegment[];

const emailPath: FieldPath = ["customerEmail"];
const quantityPath: FieldPath = ["items", 17, "quantity"];
const dynamicKeyPath: FieldPath = ["settings", "user.name"];
const rootPath: FieldPath = [];
```

Using an array representation lets us:

1. Append a new segment via `[...parent, "field"]` while traversing nested objects.
2. Distinguish numeric array indices from string property names in memory.
3. Avoid string concatenation and splitting on `.` or `[ ]`.
4. Format into JSON Pointer, UI strings, or log entries without changing the internal structure.

Path data must also obey a contract: inside an array, indices should be non-negative integers; inside an object, keys are strings. For inputs containing user-controlled keys, encode keys before displaying or placing them in URLs.

### 3.3. JSON Pointer for data interchange

**JSON Pointer** represents a location inside a JSON document using `/`‑separated tokens, with escaping rules:

- `~` becomes `~0`.
- `/` becomes `~1`.

Examples:

| Path segments | JSON Pointer |
| --- | --- |
| `[]` | `""` — points to the entire document |
| `["customerEmail"]` | `/customerEmail` |
| `["items", 1, "sku"]` | `/items/1/sku` |
| `["settings", "a/b"]` | `/settings/a~1b` |
| `["settings", "a~b"]` | `/settings/a~0b` |
| `["settings", "user.name"]` | `/settings/user.name` |

Conversion function:

```typescript
type PathSegment = string | number;
type FieldPath = readonly PathSegment[];

function toJsonPointer(path: FieldPath): string {
  return path
    .map((segment) =>
      "/" + String(segment)
        .replace(/~/g, "~0")
        .replace(/\//g, "~1")
    )
    .join("");
}

console.log(toJsonPointer([]));                  // ""
console.log(toJsonPointer(["items", 1, "sku"])); // "/items/1/sku"
console.log(toJsonPointer(["meta", "a/b"]));     // "/meta/a~1b"
```

Note: the token `"1"` in JSON Pointer does not carry a numeric type by itself. When resolving a pointer against a JSON document, **the parent node's type** determines whether the token is an array index or an object key. Keeping typed array segments internally remains beneficial.

Do not confuse `""`—pointing to the **document root**—with `"/"`—pointing to a property named empty string `""` at the root.

### 3.4. Dot notation is readable, but not a universal encoding standard

`items[1].sku` is easy to read in logs, yet `settings.user.name` could mean either:

- the `name` field of object `user` inside `settings`; or
- a key literally named `"user.name"` inside `settings`.

When precision over an API is needed, use a path standard with explicit escaping. Dot/bracket strings can be formatted for developer display, but should not serve as protocol keys unless escaping is fully defined.

## 4. Collecting Multiple Errors: Mechanics and Limits

### 4.1. Two fundamental strategies

**Fail-fast** stops immediately upon hitting the first error:

```text
Check email
  ├─ invalid -> return error, stop
  └─ valid   -> check address
                  ├─ invalid -> return error, stop
                  └─ valid   -> check order lines ...
```

**Accumulation** continues checking **independent** parts and returns a list:

```text
Check email ─────────────┐
Check address ───────────┤
Check each order line ───┼─> list of issues
Check cross-field rules ─┘
```

| Criterion | Fail-fast | Collect multiple errors |
| --- | --- | --- |
| Form user feedback | May require repeated edits and submissions | Shows all fields to fix in one round |
| Large data import batch | Can stop early to save cost | Produces per-row/per-field error report |
| Code simplicity | Usually easier to write | Requires error accumulation conventions and dependency handling |
| When first error makes later steps unsafe | Well suited | Must still halt the **dependent branch** |
| Memory usage for errors | Usually lower | Needs caps on issue count and response size |

**Error accumulation does not mean blindly running every check.** Continue only where valid prerequisites exist and checking neither causes crashes nor generates bogus errors.

### 4.2. Why must dependent checks be blocked?

Suppose `shippingAddress` is the string `"Hanoi"` instead of an object. Running `shippingAddress.city.trim()` could throw an exception. In this case, report:

```json
{
  "path": "/shippingAddress",
  "code": "invalid_type"
}
```

Do not also report `/shippingAddress/city` as missing, because **there is no valid address object whose `city` field can be inspected**. Those child errors are cascading noise from an invalid parent structure and confuse users.

Conversely, if `shippingAddress` is an object yet misses `city` and has an empty `line1`, both child errors can be reported because the two fields are independent.

### 4.3. A pragmatic rule

For each data node:

1. **Check the parent's shape first:** object, array, string, number, etc.
2. **If the parent has the wrong type, record an error at the parent and stop that branch.**
3. **If the parent has the right type, check independent children** and collect their issues.
4. **Run cross-field rules only once the values they depend on are valid.**
5. **Construct the complete business domain value only when no blocking errors remain.**

This keeps the error list both informative and free of unsafe property accesses.

## 5. Designing an Error Contract in TypeScript

A clear error type allows validators, API layers, and UIs to share one consistent contract:

```typescript
type PathSegment = string | number;
type FieldPath = readonly PathSegment[];

type IssueCode =
  | "required"
  | "invalid_type"
  | "blank"
  | "invalid_format"
  | "not_integer"
  | "out_of_range"
  | "too_few_items"
  | "too_many_items"
  | "duplicate";

type IssueParams = Readonly<Record<string, string | number>>;

type ValidationIssue = Readonly<{
  path: FieldPath;
  code: IssueCode;
  params?: IssueParams;
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly ValidationIssue[] }>;
```

`ValidationResult<T>` forces callers to distinguish both branches:

- **`ok: true`:** contains a `T` value satisfying all checks in the validator contract.
- **`ok: false`:** contains no `T` to pass into business logic; contains the list of issues to handle.

The contract should require that when `ok === false`, `issues` is **non-empty**. In the code below, we preserve that invariant via control flow; if you want the compiler to enforce it directly, use a tuple type `readonly [ValidationIssue, ...ValidationIssue[]]` and a checked error builder.

### 5.1. Why not return a "half-valid object" as the primary output?

A validator might know `email` is valid while `items` is broken. However, returning a full `CheckoutRequest` with some `undefined` fields lets downstream business functions easily forget to check them.

You can build UIs previewing partially valid data, but use a **dedicated type for incomplete data**. For commands meant to execute, it is safer to **emit a complete domain value only once all required constraints pass**.

### 5.2. Error codes are contracts, not random messages

Suppose `quantity = 0`. We can return:

```json
{
  "path": "/items/0/quantity",
  "code": "out_of_range",
  "params": { "min": 1, "max": 100 }
}
```

A Vietnamese UI can render **"Số lượng phải từ 1 đến 100"**; an English UI can render **"Quantity must be between 1 and 100"**. Clients do not need to depend on exact prose wording.

Never embed raw input data inside error codes, such as `invalid_email_user_example@example.com`, or generate new codes from exception messages. Codes must be **stable, finite, and meaningful**.

## 6. Complete Example: Validating a Checkout Request

We will write a validator for a request containing an email, shipping address, and item list. This is a self-contained example using plain TypeScript with no external libraries.

Illustrative rules:

- `customerEmail` is a non-empty string with minimal email structure.
- `shippingAddress` is an object containing `recipient`, `line1`, `city`, and a two-letter country code.
- `items` is an array of 1 to 100 lines.
- Each line has a non-empty `sku` and an integer `quantity` from 1 to 100.
- No two lines may share the same `sku` after trimming leading/trailing whitespace. The example treats SKUs as case-sensitive; real systems may have different contracts.

**Important limitations:** The email regex in this example performs only minimal format checking. It does not replace email ownership verification or production-grade email validators. Two-letter country codes should also be checked against an allowed country list in real apps, not just letter patterns.

### 6.1. Output types

```typescript
type ShippingAddress = Readonly<{
  recipient: string;
  line1: string;
  city: string;
  countryCode: string;
}>;

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type CheckoutRequest = Readonly<{
  customerEmail: string;
  shippingAddress: ShippingAddress;
  items: readonly OrderLine[];
}>;
```

These types should appear only after `unknown` data has been validated. Casting `as CheckoutRequest` on raw JSON **performs no runtime validation**.

### 6.2. Core helper functions

The TypeScript snippets from section 5 through 6.5 belong to the same module. We use an internal `issues` array to collect results, without exposing that array externally during validation.

```typescript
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
  issues: ValidationIssue[],
  path: FieldPath,
  code: IssueCode,
  params?: IssueParams
): void {
  issues.push({ path: [...path], code, ...(params ? { params } : {}) });
}

function readNonBlankText(
  value: unknown,
  path: FieldPath,
  issues: ValidationIssue[]
): string | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }

  if (typeof value !== "string") {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }

  const normalized = value.trim();
  if (normalized.length === 0) {
    addIssue(issues, path, "blank");
    return undefined;
  }

  return normalized;
}

function readQuantity(
  value: unknown,
  path: FieldPath,
  issues: ValidationIssue[]
): number | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }

  if (typeof value !== "number" || !Number.isFinite(value)) {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }

  if (!Number.isInteger(value)) {
    addIssue(issues, path, "not_integer");
    return undefined;
  }

  if (value < 1 || value > 100) {
    addIssue(issues, path, "out_of_range", { min: 1, max: 100 });
    return undefined;
  }

  return value;
}
```

Clear distinctions here:

- **`undefined`:** field absent from the object under normal property access → `required`.
- **`null`:** field present with wrong type → `invalid_type`.
- **Empty/whitespace-only string:** string type without content → `blank`.
- **Non-integer decimal:** `not_integer`.
- **Integer outside bounds:** `out_of_range`.

Treating `undefined` as a missing field fits JSON processing. If data is constructed directly in JavaScript and a property exists with value `undefined`, `Object.hasOwn` may be needed to distinguish **absent property** from **present property set to undefined**. Choose explicitly in the contract; in valid JSON, `undefined` is not a representable value.

### 6.3. Checking nested objects

```typescript
function readShippingAddress(
  value: unknown,
  path: FieldPath,
  issues: ValidationIssue[]
): ShippingAddress | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }

  if (!isRecord(value)) {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }

  const recipient = readNonBlankText(
    value.recipient, [...path, "recipient"], issues
  );
  const line1 = readNonBlankText(
    value.line1, [...path, "line1"], issues
  );
  const city = readNonBlankText(
    value.city, [...path, "city"], issues
  );

  const countryRaw = readNonBlankText(
    value.countryCode, [...path, "countryCode"], issues
  );
  const countryCode = countryRaw?.toUpperCase();

  if (
    countryCode !== undefined &&
    !/^[A-Z]{2}$/.test(countryCode)
  ) {
    addIssue(
      issues, [...path, "countryCode"], "invalid_format"
    );
  }

  if (
    recipient === undefined ||
    line1 === undefined ||
    city === undefined ||
    countryCode === undefined ||
    !/^[A-Z]{2}$/.test(countryCode)
  ) {
    return undefined;
  }

  return { recipient, line1, city, countryCode };
}
```

The first condition confirms the parent object. If the parent is invalid, the function emits **one error at the parent path** without reading child fields. If the parent has the right type, child fields are checked independently, so an address can report both `recipient` and `city` errors together.

The example normalizes `countryCode` to uppercase. This is an **explicitly published normalization rule**, not something every API should perform implicitly.

### 6.4. Checking arrays and duplicate rules

```typescript
function readItems(
  value: unknown,
  path: FieldPath,
  issues: ValidationIssue[]
): readonly OrderLine[] | undefined {
  if (value === undefined) {
    addIssue(issues, path, "required");
    return undefined;
  }

  if (!Array.isArray(value)) {
    addIssue(issues, path, "invalid_type");
    return undefined;
  }

  if (value.length === 0) {
    addIssue(issues, path, "too_few_items");
    return undefined;
  }

  if (value.length > 100) {
    addIssue(issues, path, "too_many_items", { max: 100 });
    return undefined;
  }

  const parsed: OrderLine[] = [];
  const firstSkuIndex = new Map<string, number>();
  let valid = true;

  for (let i = 0; i < value.length; i++) {
    const itemPath = [...path, i];
    const rawItem: unknown = value[i];

    if (!isRecord(rawItem)) {
      addIssue(issues, itemPath, "invalid_type");
      valid = false;
      continue;
    }

    const sku = readNonBlankText(
      rawItem.sku, [...itemPath, "sku"], issues
    );
    const quantity = readQuantity(
      rawItem.quantity, [...itemPath, "quantity"], issues
    );

    if (sku !== undefined) {
      const firstIndex = firstSkuIndex.get(sku);

      if (firstIndex !== undefined) {
        addIssue(
          issues, [...itemPath, "sku"], "duplicate",
          { firstIndex }
        );
        valid = false;
      } else {
        firstSkuIndex.set(sku, i);
      }
    }

    if (sku === undefined || quantity === undefined) {
      valid = false;
    } else {
      parsed.push({ sku, quantity });
    }
  }

  return valid ? parsed : undefined;
}
```

Array errors attach directly to index `i`, starting from **0**. If the third element is missing `quantity`, the path is `["items", 2, "quantity"]` or `/items/2/quantity`. Zero-based API indices may differ from 1-based UI row numbers; the UI should map accordingly.

Here, duplicate SKU checks can run whenever `sku` is valid, even if `quantity` on that line is invalid. Because the two rules are independent, both errors can be reported.

The maximum limit of 100 lines is checked **before looping** so an abnormal request cannot force the validator to traverse an unbounded list. In real ingestion systems, also cap body size and key count before or during parsing.

### 6.5. Top-level validator

```typescript
function validateCheckout(
  input: unknown
): ValidationResult<CheckoutRequest> {
  const issues: ValidationIssue[] = [];

  if (!isRecord(input)) {
    addIssue(issues, [], "invalid_type");
    return { ok: false, issues };
  }

  const customerEmail = readNonBlankText(
    input.customerEmail, ["customerEmail"], issues
  );

  if (
    customerEmail !== undefined &&
    !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(customerEmail)
  ) {
    addIssue(issues, ["customerEmail"], "invalid_format");
  }

  const shippingAddress = readShippingAddress(
    input.shippingAddress, ["shippingAddress"], issues
  );

  const items = readItems(
    input.items, ["items"], issues
  );

  if (
    issues.length > 0 ||
    customerEmail === undefined ||
    shippingAddress === undefined ||
    items === undefined
  ) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { customerEmail, shippingAddress, items },
  };
}
```

This validator is **independent of databases and networks**:

- It takes `unknown` and returns a structured result.
- It does not throw exceptions to represent normal input errors.
- It constructs `CheckoutRequest` only when all required conditions pass.
- Issue ordering is deterministic based on check order.
- Given the same input (unmutated during execution), it produces identical results.

Using a mutable `issues` array **locally within a single call** does not conflict with DOP's goal of reducing shared mutable state. What matters is that the state never leaks or gets shared across requests.

### 6.6. Output with multiple errors

```typescript
const input: unknown = {
  customerEmail: "not-valid",
  shippingAddress: {
    recipient: " ",
    line1: "12 Street A",
    city: 42,
    countryCode: "VNM",
  },
  items: [
    { sku: "BOOK-1", quantity: 0 },
    { sku: "BOOK-1", quantity: 2 },
    { sku: "", quantity: "3" },
  ],
};

const result = validateCheckout(input);

if (!result.ok) {
  console.log(result.issues.map((issue) => ({
    path: toJsonPointer(issue.path),
    code: issue.code,
    params: issue.params,
  })));
}
```

The corresponding output contains these issues (ordering follows check order in code):

| Path | Error code | Cause |
| --- | --- | --- |
| `/customerEmail` | `invalid_format` | Email string fails minimal format check |
| `/shippingAddress/recipient` | `blank` | Whitespace only |
| `/shippingAddress/city` | `invalid_type` | Numeric value instead of string |
| `/shippingAddress/countryCode` | `invalid_format` | Three letters instead of two |
| `/items/0/quantity` | `out_of_range` | Quantity equals 0 |
| `/items/1/sku` | `duplicate` | Duplicate SKU at index 0 |
| `/items/2/sku` | `blank` | SKU is empty string |
| `/items/2/quantity` | `invalid_type` | String `"3"` instead of number `3` |

The function does not silently coerce `"3"` into `3`. If an API wants to allow coercion, define it clearly in normalization and keep it consistent across all clients. Avoid auto-converting every string to a number, especially when data contains leading-zero codes or monetary values.

## 7. Cross-Field Rules: Check Only When Prerequisites Are Valid

Many constraints span multiple fields, such as:

- If `deliveryMethod = "pickup"`, no shipping address is required.
- If `invoiceRequested = true`, tax code must have a valid format.
- End date must be after start date.
- Total line-item quantity must not exceed the limit.
- Two mutually exclusive options cannot both be selected.

### 7.1. Avoiding cascading errors from bad source values

Suppose the input has:

```json
{
  "startDate": "not-a-date",
  "endDate": "2026-11-30"
}
```

The validator should report a format error at `/startDate`. If `startDate` cannot be parsed into a valid date, it has **no basis** to evaluate "`endDate` must be after `startDate`." Also reporting `date_order_invalid` here would be misleading.

Practical pattern:

```typescript
type ParsedDate = Readonly<{
  year: number;
  month: number;
  day: number;
}>;

function checkDateOrder(
  start: ParsedDate | undefined,
  end: ParsedDate | undefined,
  issues: ValidationIssue[]
): void {
  if (start === undefined || end === undefined) {
    return; // Missing valid prerequisites: skip dependent rule
  }

  const startKey = start.year * 10000 + start.month * 100 + start.day;
  const endKey = end.year * 10000 + end.month * 100 + end.day;

  if (endKey < startKey) {
    // "invalid_date_order" should be added to IssueCode
    // when using this example in a real validator.
    issues.push({
      path: ["endDate"],
      code: "invalid_format",
    });
  }
}
```

This comparison applies to **calendar dates** already parsed/validated (including days in month and leap years), not instants with timezones. In production code, define a distinct `invalid_date_order` code rather than reusing `invalid_format` for a different rule.

What matters is not the `YYYYMMDD` arithmetic, but **step dependencies**: dates must be parsed before checking their ordering.

### 7.2. Where should cross-field errors be attached?

Not every constraint belongs to a single field. You can choose:

1. **The field the user can edit to resolve the error**, e.g. `["endDate"]` when end date is too early.
2. **A shared parent path**, e.g. `["dateRange"]` if treating both endpoints as a pair.
3. **The root path** `[]` if the entire combination is disallowed.

Pick a consistent rule and document it for the UI. If an error involves multiple fields simultaneously, you can design `relatedPaths` or `paths`, while keeping clear which property is the primary location and how clients render it.

### 7.3. Accumulate across independent groups, halt on dependent branches

```mermaid
flowchart TD
    A["Receive input: unknown"] --> B{"Valid object shape?"}
    B -->|No| X["Issue at root; halt entire branch"]
    B -->|Yes| C["Check independent fields"]
    C --> D["Check array elements"]
    C --> E["Check nested objects"]
    D --> F["Collect issues"]
    E --> F
    F --> G{"Dependent values valid?"}
    G -->|Yes| H["Check cross-field constraints"]
    G -->|No| I["Skip rules needing those values"]
    H --> J["Return Result: value or issues"]
    I --> J
```

This model combines explicit error data with safe validation logic, avoiding both extremes: always stopping on the first error or trying to run everything regardless of broken structure.

## 8. Pure Validation vs. Checks Depending on External Resources

Not every condition can be checked from the payload alone. For example:

- Has another user already registered this email?
- Is this promo code still valid in the current system?
- Does `sku` exist in the product catalog?
- Is inventory sufficient at the moment of ordering?

These questions depend on **databases, external services, or time-varying state**. Do not hide queries inside the pure `validateCheckout(input)` function from section 6.

Organize into stages:

```mermaid
flowchart LR
    A["JSON from client"] --> B["Parse + validate data contract"]
    B --> C{"Valid?"}
    C -->|No| D["Return issues by path"]
    C -->|Yes| E["Fetch business facts / I-O"]
    E --> F["Evaluate business rules"]
    F --> G{"Accepted?"}
    G -->|No| H["Return business error with clear code"]
    G -->|Yes| I["Write with transaction and handle side effects"]
```

This separation clarifies error types:

| Error category | Example | Handling |
|---|---|---|
| **Input contract violation** | `/items/1/quantity` is not an integer | Return validation errors; no database queries needed |
| **Rule violation against current facts** | Promo code has expired | Return business rejection per policy |
| **Concurrent state conflict** | Two requests claim the last remaining unit | Transaction, version check, or atomic operation |
| **Infrastructure error** | Database connection lost | Monitor, retry/circuit break appropriately; do not blame an input field |

**Never treat a pre-write `stock >= quantity` check as a guarantee against overselling.** State can change between the check and the update; the final decision must be enforced with an appropriate data consistency mechanism.

Some business errors can still be attached to a field, such as `/promoCode`, provided their representation remains distinct from input syntax/shape errors if clients handle them differently.

## 9. From Issue List to API Response

Frontends generally need a stable JSON structure:

```json
{
  "type": "validation_error",
  "requestId": "req-example-123",
  "issues": [
    {
      "path": "/customerEmail",
      "code": "invalid_format"
    },
    {
      "path": "/items/0/quantity",
      "code": "out_of_range",
      "params": { "min": 1, "max": 100 }
    }
  ],
  "truncated": false
}
```

These fields illustrate one API contract, not a single mandatory standard.

### 9.1. Decisions to document in API specs

- **Path format:** JSON Pointer or another notation? Are array indices 0-based or 1-based?
- **Error taxonomy:** which `code` values exist and what are their stable meanings?
- **Root errors:** represented as `path: ""` or a separate error object?
- **Ordering:** emitted in schema order, array index order, or unspecified order?
- **Maximum count:** does the server truncate errors, and how does the client know?
- **Compatibility:** may new fields be added to an issue? How should clients handle unknown codes?
- **Detail level:** which parameters are safe to expose and which stay server-side?

A common policy lets clients **ignore unknown extension fields** and use fallback messages for new codes, without silently ignoring blocking validation failures.

### 9.2. Choosing HTTP status codes

For HTTP APIs, distinguish these cases:

- Unparseable JSON or wrong protocol format: typically handled at the syntax boundary.
- Parseable payload failing field contracts: return validation error response.
- Valid request conflicting with resource state: return business/conflict error separately.
- Temporarily unavailable external service: return appropriate infrastructure error with retry guidance.

Both HTTP 400 and 422 appear across API designs for invalid input payloads; the exact choice must stay consistent with the product's contract. Avoid turning every exception into 422 merely because the request contained data fields.

## 10. Binding Errors to Input UIs

Issue lists usually need two presentations:

1. **Inline at the field:** message beneath an input box or beside an invalid array row.
2. **Summary:** a list of issues, helpful on long forms or for users relying on assistive technologies.

Example:

```text
Customer details
Email: [not-valid           ]
       Email format is invalid.

Shipping address
Recipient: [             ]
           Please enter recipient name.

Product list
Line 1: BOOK-1  Quantity [0]
                Quantity must be between 1 and 100.
Line 2: BOOK-1  Quantity [2]
        Duplicate product code from line 1.
```

The UI can use `path` to find the corresponding control. However, when array lists change, watch out:

- If a user deletes the first row, indices of subsequent rows shift. **Errors from a prior submission must not stay blindly bound to shifted indices.**
- The UI should clear or recompute affected errors on edit, or maintain internal row IDs for remapping when reordering.
- Messages must be clear and accessible via keyboards and assistive tech; **do not rely solely on color** to indicate errors.
- Root-path or cross-field errors may need group-level display instead of a single input box.

### 10.1. Where to translate messages?

One separation of responsibilities:

```text
Server:  { path: "/items/0/quantity",
           code: "out_of_range",
           params: { min: 1, max: 100 } }

UI vi:   "Số lượng phải từ 1 đến 100."
UI en:   "Quantity must be between 1 and 100."
```

The server can return a localized `message` to keep clients simple, or return `messageKey`/`code` for clients to translate. Both can work well. Either way, **clients must not be forced to parse prose text to determine error type**.

`params` should be defined per `code`. For instance, `out_of_range` uses `min` and `max`; `duplicate` may carry `firstIndex`. Never inject unsanitized HTML from parameters into UIs as executable markup.

## 11. Capping Error Volume and Preventing Overload

An import batch with hundreds of thousands of rows could generate millions of errors. Attempting to return all of them in a single HTTP response consumes CPU, memory, and bandwidth while overwhelming UIs.

Apply limits at multiple layers:

1. **Input size:** cap request body, nesting depth, string length, and array element count.
2. **Issue count:** e.g., at most 100 or 200 issues for interactive requests.
3. **Response size:** cap total JSON bytes, path lengths, and parameter sizes.
4. **Validation time:** bound expensive checks and avoid regexes susceptible to catastrophic backtracking.
5. **Sensitive data:** avoid copying raw emails, tokens, passwords, or account numbers into error responses and logs.

Example of a bounded collector:

```typescript
type IssueCollector = Readonly<{
  add: (issue: ValidationIssue) => void;
  result: () => Readonly<{
    issues: readonly ValidationIssue[];
    truncated: boolean;
  }>;
}>;

function createIssueCollector(maxIssues: number): IssueCollector {
  if (!Number.isInteger(maxIssues) || maxIssues < 1) {
    throw new Error("maxIssues must be a positive integer");
  }

  const issues: ValidationIssue[] = [];
  let truncated = false;

  return {
    add(issue) {
      if (issues.length < maxIssues) {
        issues.push(issue);
      } else {
        truncated = true;
      }
    },
    result() {
      return {
        issues: [...issues],
        truncated,
      };
    },
  };
}
```

This example **caps stored error data**, without halting validation loops automatically. To save CPU, the validator must check whether the collector is full and follow a policy to stop scanning remaining data. When stopping early, `truncated` must accurately show that **unreported errors may still exist**; never imply that fields absent from `issues` are all valid.

For batch/offline validation, stream reports to files or paginated storage instead of holding everything in memory. Each issue keeps a stable path, supplemented with batch ID, row number, or record ID to trace failures back to the source.

## 12. Error Data Can Leak Information

An error like `user_not_found` during password recovery lets attackers enumerate whether an account exists. An error embedding the full payload can accidentally push personal data into logs, monitoring tools, or unauthorized responses.

Therefore, distinguish contexts:

| Context | Safe to display | Avoid |
| --- | --- | --- |
| Customer form submitting their own data | Field name, length bounds, format error codes | Other users' account details, internal data |
| Authenticated business API | Published error codes and paths | Stack traces, table/SQL names, secret keys |
| Internal technical logs | Request/correlation ID, error codes, controlled paths | Passwords, tokens, full payment details |
| Data batch with personal info | Record ID, row index, violation code | Copying full data rows into messages |

A well-structured error model helps **hide sensitive values while keeping enough detail to fix errors**. For example, `path: "/password", code: "too_short"` is helpful; putting the password itself in `params` is not.

If user-supplied dynamic keys contain sensitive data, even **`path`** may contain content needing protection. Use indices, policy-compliant masked keys, or report the path of the parent object.

## 13. Testing Must Verify More Than Issue Count

Testing a validator must verify **both logic and location**. Asserting `issues.length === 3` is insufficient, because three errors could be attached to the wrong fields.

### 13.1. Testing valid data

```typescript
import { strict as assert } from "node:assert";

const validInput: unknown = {
  customerEmail: "buyer@example.com",
  shippingAddress: {
    recipient: "Lan",
    line1: "12 Street A",
    city: "Hanoi",
    countryCode: "vn",
  },
  items: [
    { sku: "BOOK-1", quantity: 2 },
  ],
};

const accepted = validateCheckout(validInput);

assert.equal(accepted.ok, true);

if (accepted.ok) {
  assert.equal(accepted.value.shippingAddress.countryCode, "VN");
  assert.equal(accepted.value.items[0].quantity, 2);
}
```

This test verifies a chosen normalization rule: `"vn"` becomes `"VN"`.

### 13.2. Testing multiple errors and exact paths

```typescript
const badInput: unknown = {
  customerEmail: "bad",
  shippingAddress: {
    recipient: "",
    line1: "12 Street A",
    city: 42,
    countryCode: "VNM",
  },
  items: [
    { sku: "BOOK-1", quantity: 0 },
    { sku: "BOOK-1", quantity: 2 },
  ],
};

const rejected = validateCheckout(badInput);
assert.equal(rejected.ok, false);

if (!rejected.ok) {
  const keys = rejected.issues.map(
    (issue) => toJsonPointer(issue.path) + ":" + issue.code
  );

  assert.deepEqual(keys, [
    "/customerEmail:invalid_format",
    "/shippingAddress/recipient:blank",
    "/shippingAddress/city:invalid_type",
    "/shippingAddress/countryCode:invalid_format",
    "/items/0/quantity:out_of_range",
    "/items/1/sku:duplicate",
  ]);
}
```

This test catches multiple regressions: dropping a second error, miscomputing array indices, reporting wrong codes, or unexpected ordering changes. If an API intentionally does not guarantee order, tests should compare **multisets** of `path + code` pairs instead of relying on array order.

### 13.3. Testing invalid parent structure

```typescript
const invalidAddress = validateCheckout({
  customerEmail: "buyer@example.com",
  shippingAddress: "not-an-object",
  items: [{ sku: "BOOK-1", quantity: 1 }],
});

assert.equal(invalidAddress.ok, false);

if (!invalidAddress.ok) {
  const paths = invalidAddress.issues.map(
    (issue) => toJsonPointer(issue.path)
  );

  assert.deepEqual(paths, ["/shippingAddress"]);
}
```

Expect only **one error at the parent object**. If the validator also emits `/shippingAddress/city` or throws an exception, it violates the rule of halting dependent branches.

### 13.4. Testing path encoding

```typescript
assert.equal(toJsonPointer([]), "");
assert.equal(toJsonPointer(["a/b"]), "/a~1b");
assert.equal(toJsonPointer(["a~b"]), "/a~0b");
assert.equal(toJsonPointer(["items", 0, "sku"]), "/items/0/sku");
```

Beyond concrete examples, you can apply *property-based testing* to path encoding/decoding rules. Verify every token escapes properly, including empty strings, `/~` characters, and Unicode.

## 14. Common Misconceptions

**"Readable error messages alone are enough."** Messages help humans, yet applications needing to locate, translate, and handle errors require stable paths and codes.

**"More reported errors is always better."** False when most errors cascade from a mistyped parent object or when enumerating all errors consumes excessive resources. Collect **independent, meaningful** errors.

**"Any field absent from the error list is guaranteed valid."** False when validation halts a branch due to a broken parent, truncates errors, or defers context-dependent checks.

**"You can fix errors by coercing everything to the expected type."** Implicit coercion can mask input bugs, strip leading zeros from codes, turn empty strings into 0, or misinterpret units. Normalization requires an explicit contract.

**"One regex is enough to validate emails, dates, and country codes."** Regexes only check partial syntax. Semantic validity, value domains, or lookup against authoritative lists are still needed.

**"JSON Pointer is a computer file path."** No. It locates a value **inside a JSON document** with its own escaping rules. Never use it directly as a filesystem path.

**"Having a TypeScript interface means JSON is already valid."** No. Static types do not check network inputs at runtime.

**"Every database error is an input field error."** No. Connection failures, timeouts, and concurrent write conflicts must be handled according to their infrastructure or business nature.

**"If there are many errors, just return the entire payload for debugging."** No. Returning or logging sensitive data creates security and privacy risks.

## 15. Practice Exercises

### Exercise 1: Identifying paths

Given:

```json
{
  "profile": {
    "contacts": [
      { "type": "email", "value": "a@example.com" },
      { "type": "phone", "value": "" }
    ]
  }
}
```

**Task:** Write the segment-array path and JSON Pointer to `value` of the second element.

**Hint:** `["profile", "contacts", 1, "value"]` and `/profile/contacts/1/value`. Array indices start at 0.

### Exercise 2: Choosing where to halt a branch

A request sends `shippingAddress: 123`, `customerEmail: "bad"`, and `items: []`.

**Task:** Determine which errors should be returned together and explain why `shippingAddress.city` is not checked.

**Hint:** Report `/shippingAddress:invalid_type`, `/customerEmail:invalid_format`, and `/items:too_few_items`. There is no valid address object to inspect child fields.

### Exercise 3: Writing a delivery-date validator

A request has `startDate` and `endDate` in calendar format `YYYY-MM-DD`. End date must be on or after start date.

**Task:** Build a three-layer check: syntax/format, valid real calendar date, and ordering comparison. When `startDate` has an invalid format, emit no date-order error.

**Hint:** The parser returns a validated date value or an issue; the ordering rule runs only when both dates are valid.

### Exercise 4: Protecting an API from huge lists

A client sends 500,000 order lines, each containing five errors.

**Task:** Design input and output limit policies. Specify how to inform the client that the issue list is incomplete.

**Hint:** Cap body size, maximum line count, issues in the response, and set `truncated: true` when truncating. For batch imports, consider streaming and paginated result storage.

### Exercise 5: Designing cross-field errors

An invoice form has `invoiceRequested` and `taxCode`. When `invoiceRequested = true`, `taxCode` is required. When `invoiceRequested = false`, `taxCode` may be ignored depending on policy.

**Task:** Distinguish missing `taxCode` from wrong-type `invoiceRequested`; propose a path for helpful error display.

**Hint:** First verify `invoiceRequested` is a boolean. Only when it is validly `true` should the required rule for `taxCode` run. If input is needed, attach the error to `/taxCode`.

### Exercise 6: Separating validation from business logic

An ordering API must check `quantity > 0`, `sku` existence in the database, and sufficient stock.

**Task:** Split steps into pure validation, I/O, and business checks requiring transactions.

**Hint:** Type/quantity belong to input validation. Looking up SKU is I/O. Checking and deducting stock must use concurrency control, never relying solely on an earlier "in stock" read.

## 16. Error Contract Design Checklist

When building a new validator or API error response format, review these questions:

- **Location:** Does every issue have a defined path? Can it express root, nested objects, arrays, and dynamic keys?
- **Stability:** Are error codes defined, with version extension rules and handling for unknown codes?
- **Usefulness:** Can clients route errors to the exact field or input group?
- **Correctness:** Does the validator halt branches with invalid parents and run cross-field checks only with valid inputs?
- **Completeness:** Does it accumulate independent errors instead of returning a single arbitrary one?
- **Limits:** Are depth, length, item count, and issue count bounded, with a truncation indicator?
- **Safety:** Are sensitive data, stack traces, and internal details kept out of path/params/message?
- **Testing:** Do tests verify exact `path + code` pairs, not just issue counts and prose strings?
- **Separation of concerns:** Can pure data rules run without I/O? Do database-dependent constraints have proper consistency mechanisms?

This is a design review checklist, not a mandatory template for every product. A small API can adopt a simpler contract as long as behavior on invalid data is clearly defined.

## 17. Takeaways

**Validation errors are structured data.** Paths tell **where** data failed; error codes tell **which rule** failed; parameters supply details without tying applications to fixed prose sentences.

**Conditional error accumulation.** Multiple independent errors can be reported in one pass, yet whenever a parent type is wrong or prerequisites lack valid values, dependent rules must pause. Success results should carry only **contract-compliant data**, while failure results carry the list of issues to address.

By keeping validators separate from I/O and defining errors clearly, a system can reuse the exact same rules across HTTP APIs, forms, batch imports, and automated tests. This organization aligns with **DATA_ORIENTED_PROGRAMMING**: explicit contracts, easily reasoned processing, and data represented so components coordinate safely.
