# Handling Missing Fields, Extra Fields, and Unsupported Variants

> **Chapter:** Data Contracts  
> **Module:** Data Oriented Programming (DOP) — explicitly describing data and contracts, turning untrusted data into valid models, reducing mutable state, and separating processing from data representation. When performance is needed, further evaluate memory layout, locality, ECS, batch processing, and SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **missing field**, a field with value `null`, an empty value, a mistyped value, and an **unknown/extra field**.
2. Choose policies for missing fields: required, optional, explicit default, derived from other fields, or conditionally valid.
3. Compare **reject**, **ignore**, and **controlled preserve** policies for extra fields, and explain their impact on correctness and version compatibility.
4. Identify **unsupported variants** in data using a *discriminator/tag* field, and know when to reject, quarantine, or forward without interpreting.
5. Write a TypeScript decoder accepting `unknown` and returning a discriminated success/failure result with error paths and codes.
6. Design evolvable contracts without turning new-field acceptance into business loopholes or data-loss risks.
7. Test data boundaries and evaluate validation cost in pipelines, batched data, and high-performance processing flows.

## 2. Why Do These Three Cases Easily Cause Bugs?

Suppose a shopping cart app receives these events:

```json
{
  "schemaVersion": 1,
  "kind": "item-added",
  "eventId": "E-201",
  "cartId": "C-102",
  "sku": "SP-01",
  "quantity": 2
}
```

The event means: *add two SP-01 products to cart C-102*. Over time, the application may encounter data from other versions:

- **Missing field:** `quantity` is absent; handler code does not know how many items to add.
- **Extra field:** `discountPercent` is present, which the current version has not defined.
- **New variant:** `kind="item-returned"`, while the program only supports `item-added` and `cart-closed`.

If every piece of code invents its own interpretation of these differences, the system develops conflicting behaviors: one place silently defaults quantity to 1; another sets it to 0; one skips the new event type; another treats it like the old event.

In **Data Oriented Programming**, data contracts must state clearly **which shapes may enter the processing core** and how other cases are handled. Checking branches should be concentrated at the boundary so downstream transformations have well-defined inputs.

### 2.1. Three distinct questions

| Situation | Question | Example | Primary risk |
| --- | --- | --- | --- |
| **Missing field** | Is a required field present? | Missing `quantity` | Insufficient information to execute behavior |
| **Extra field** | Is there a key unknown to the current contract? | `discountPercent` | Skipping important rules or leaking unwanted data |
| **Unsupported variant** | Which business type does the whole record belong to? | `kind="item-returned"` | Misinterpreting behavior or losing events |

A field with the right name but **wrong type** (e.g., `quantity="2"`) is a different error from a missing field. An optional field with value `null` is likewise not automatically equivalent to an absent field.

## 3. Input Model and Trust Boundary

We use two event variants supported in **schema version 1**:

- `item-added`: adds an item to a cart; requires `sku` and `quantity`, and may have an optional `note`.
- `cart-closed`: closes a cart; requires `reason` as `"paid"` or `"abandoned"`.

Both require:

- `schemaVersion`: integer equal to 1.
- `kind`: string identifying the variant.
- `eventId`: non-empty event ID.
- `cartId`: non-empty cart ID.

Illustrative contract:

| Field | Applies to | Rule |
| --- | --- | --- |
| `schemaVersion` | All events | Required, exact number `1` |
| `kind` | All events | Required; one of the two supported types |
| `eventId` | All events | String of 1 to 64 characters after trimming |
| `cartId` | All events | String of 1 to 64 characters after trimming |
| `sku` | `item-added` | String matching `^[A-Z0-9-]{1,32}$` |
| `quantity` | `item-added` | Safe integer from 1 to 1000 |
| `note` | `item-added` | May be omitted; if present, string of 1–120 characters after trimming |
| `reason` | `cart-closed` | Value `"paid"` or `"abandoned"` |

This lesson intentionally uses a **strict policy for unknown keys** and **rejects `null` as a substitute for missing fields**. This is a contract choice; other products may choose different policies if clearly documented and tested.

### 3.1. Distinguishing input contracts from normalized data

After decoding, we want an internal model where:

- Field names and types have been checked.
- Identifier strings have been trimmed per published rules.
- No arbitrary fields fall into the business core.
- No variant unknown to the system passes through.
- Each variant has exactly the fields it needs.

Thus, event-application functions do not have to re-check whether `quantity` exists on every call.

```mermaid
flowchart LR
    A["Untrusted JSON / message"] --> B["Limit + parse"]
    B --> C["Check version and kind"]
    C --> D["Check required / optional fields"]
    D --> E["Extra field policy"]
    E --> F["Decoded event"]
    F --> G["Handle by variant"]
    C --> X["Unsupported: reject / quarantine"]
    D --> Y["Contract error"]
    E --> Y
```

## 4. Missing Fields Differ from `undefined`, `null`, and Empty Values

For JavaScript objects, understand the differences clearly:

```ts
const a = {};
const b = { quantity: undefined };
const c = { quantity: null };
const d = { quantity: 0 };
const e = { quantity: "" };
```

| Input | Has own property `quantity`? | Value when read | Contract meaning |
| --- | --- | --- | --- |
| `{}` | No | `undefined` | Missing field |
| `{quantity: undefined}` | Yes | `undefined` | Field present with undefined value |
| `{quantity: null}` | Yes | `null` | Sender explicitly supplied `null` |
| `{quantity: 0}` | Yes | `0` | Number 0, may be valid or out of domain |
| `{quantity: ""}` | Yes | Empty string | String present, may fail requirements |
| `{quantity: false}` | Yes | `false` | Boolean present, usually wrong type if number expected |

`JSON.parse` only creates values from valid JSON. **JSON has no `undefined`**: objects with `undefined` properties typically originate in JavaScript code, while JSON text can contain `null`, `0`, empty strings, or omitted keys.

### 4.1. Use own-property checks when distinction matters

```ts
function hasOwn(
  value: object,
  key: string
): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
}

const first = {};
const second = { quantity: undefined };

console.log(hasOwn(first, "quantity"));  // false
console.log(hasOwn(second, "quantity")); // true

console.log((first as { quantity?: number }).quantity);
// undefined
console.log(second.quantity); // undefined
```

Use `"quantity" in value` if you intend to check the prototype chain as well; use `hasOwn` when the contract applies strictly to properties actually supplied on the object. For API data, the second option is usually clearer.

Never rely on `if (!value.quantity)` to detect a "missing field": that expression treats `0`, `false`, and `""` as falsy too.

### 4.2. Optional does not mean nullable

These two TypeScript types differ:

```ts
type OptionalNote = {
  note?: string;
};

type NullableNote = {
  note: string | null;
};
```

- `OptionalNote` allows omitting the `note` property.
- `NullableNote` requires `note` to appear, either as a string or `null`.
- In TypeScript configuration, `exactOptionalPropertyTypes` affects how the type checker handles explicitly assigning `undefined` to optional properties. It does **not** add `undefined` support to JSON.
- For external inputs, neither type declaration replaces runtime validation.

For `note` in this lesson, we choose: *omitting the property is valid; if present, it must be a non-empty string*. Sending `"note": null` is a type error.

## 5. Policies for Handling Missing Fields

One default value cannot fit every field. Classify by **business meaning**, not syntax alone.

| Field kind | Policy | Example |
| --- | --- | --- |
| **Required** | Missing is an error; do not create domain object | `quantity` in `item-added` |
| **Optional** | Missing means "not provided" | `note` in `item-added` |
| **Published default** | Missing is replaced by a known value at a clear step | Default max retries in a config version |
| **Derived** | Not accepted externally; computed from valid fields | `subtotalVnd = quantity × unitPriceVnd` |
| **Conditional** | Required if a variant or state satisfies a condition | `reason` required when `kind="cart-closed"` |
| **Removed in new version** | Handled by data version, not reusing old semantics | Legacy field mapped in v1 decoder |

### 5.1. Why arbitrary defaults are dangerous

Suppose an `item-added` event omits `quantity`, and a developer writes:

```ts
const quantity = raw.quantity ?? 1;
```

This turns both **missing** and **`null`** into `1`. For events from another system, that behavior can turn a broken message into a real mutation.

Exercise special caution whenever missing values affect balances, inventory, quotas, permissions, or money. Defaults should be applied **only when they are published business rules**, with tests covering both missing fields and `null`.

### 5.2. Defaults must be scoped to a version

Some old configurations lacked `retryCount` because the old default was 3. If a new version sets the default to 5, reading old configs must not automatically interpret missing as 5 if doing so alters historical behavior.

The usual solution is versioned decoders:

```text
v1 config missing retryCount
  -> v1 decoder applies default 3
  -> normalized internal config model

v2 config missing retryCount
  -> v2 decoder applies default 5
  -> same internal type, under v2 contract
```

A `default` value in **JSON Schema** is descriptive metadata; the JSON Schema standard does not require validators to inject missing properties into instances. If you want defaults populated automatically, implement it via decoders/normalizers or explicit library features and confirm with tests.

### 5.3. PUT and PATCH can carry different semantics

A **full-replacement document** typically requires all mandatory fields to build a complete state. A **partial-update document** may interpret a missing field as "keep unchanged."

Example custom PATCH contract:

```json
{
  "displayName": "An",
  "phone": null
}
```

Suppose the API specifies: missing `email` means keep email; `phone=null` means clear phone number; `displayName` string means replace name. Then you must distinguish **missing**, **`null`**, and **new value**.

```ts
type PatchField<T> =
  | Readonly<{ action: "keep" }>
  | Readonly<{ action: "clear" }>
  | Readonly<{ action: "set"; value: T }>;
```

A representation like `PatchField<T>` makes intent far clearer than passing `T | null | undefined` across multiple layers.

**Note:** JSON Merge Patch has its own rules for `null` (typically deleting object members). JSON Patch (a list of operations) uses a different representation. Follow the exact standard/protocol in use or explicitly define your custom contract—never assume all PATCH APIs treat `null` identically.

## 6. Extra Fields: Reject, Ignore, or Preserve?

An **extra field** is a property supplied in data that the current schema/decoder does not recognize.

Example:

```json
{
  "schemaVersion": 1,
  "kind": "item-added",
  "eventId": "E-201",
  "cartId": "C-102",
  "sku": "SP-01",
  "quantity": 2,
  "discountPercent": 50
}
```

The current program does not know `discountPercent`. There are three main policies:

| Policy | Behavior | Benefit | Risk / limitation |
| --- | --- | --- | --- |
| **Reject / strict** | Reject any message containing unknown keys | Catches typos, version mismatches, wrong assumptions | Harder compatibility if senders add fields unknown to older receivers |
| **Ignore / strip** | Use only known fields; drop unknown ones from model | Old readers continue working when informational fields are added | May silently drop fields that **change meaning**; read–write round-trips lose data |
| **Preserve / passthrough** | Store unknown fields in a controlled area or keep raw envelope | Useful for forwarding, storage/analytics, plugins | Must cap types, sizes, access rights, and avoid arbitrary interpretation |

No single policy fits every context. **What matters is documenting the policy in the contract** and not silently changing it across services.

### 6.1. When is strict appropriate?

A strict policy is usually helpful for:

- Commands modifying balances, permissions, prices, or inventory.
- Internal APIs with tightly governed versions and field sets.
- Sensitive configurations where misspelled keys must be caught immediately.
- Paths where a new field could alter the meaning of existing behavior.

For example, if a sender adds `approvalRequired=true` and an old receiver ignores it, executing the command without approval could be a severe bug. Thus, two systems "both parsing JSON" does not guarantee compatibility.

### 6.2. When can ignoring extra fields be reasonable?

An ignore policy can make sense when:

- New fields are strictly informational or metadata.
- The sender guarantees new fields **do not change the semantics of existing fields**.
- The old reader is merely a *consumer* needing limited fields.
- Data is not read and written back as if preserved verbatim.

For instance, an `item-added` event adds `correlationId` purely for tracing. A service summing quantities can ignore that field **if the contract permits** and it is not required to persist it for reconciliation.

### 6.3. When should unknown fields be preserved?

If a system acts as a **message relay** or event store for future replay, dropping unknown fields can cause data loss. You can store a size-bounded raw envelope or place extensions in a dedicated section:

```json
{
  "schemaVersion": 1,
  "kind": "item-added",
  "eventId": "E-201",
  "cartId": "C-102",
  "sku": "SP-01",
  "quantity": 2,
  "extensions": {
    "partnerA.campaign": "SUMMER"
  }
}
```

An extension area should have:

- Namespaces or key rules to avoid colliding with core fields.
- Value type domains, e.g., JSON primitives only or a dedicated schema.
- Caps on key count, key length, total byte size, and nesting depth.
- Rules on who may read/write and whether sensitive data is permitted.
- Forwarding rules when encountering keys unknown to the system.

**Preserving** is not the same as **executing**. Never feed unknown fields into business decisions until a contract and decoder explicitly support them.

### 6.4. Watch out for security and data copying

Keys like `__proto__`, `constructor`, or `prototype` can pose risks if untrusted data is merged into privileged objects via unsafe operations. `JSON.parse` does not by itself cause prototype pollution; risk usually appears during subsequent assignments, copies, or object merges.

Avoid:

- Deep-merging unknown fields into system configurations.
- Copying unknown fields into responses without filtering rules.
- Dumping uncontrolled raw payloads into logs or telemetry.
- Turning arbitrary key names into SQL column names or query expressions without controlled mapping.

Clarify **trust boundaries**, apply limits before parsing, and keep untrusted metadata in isolated structures.

## 7. Unsupported Variants Are More Dangerous Than Ordinary Extra Fields

Many data models use **tagged/discriminated unions**:

```ts
type CartEvent =
  | {
      kind: "item-added";
      sku: string;
      quantity: number;
    }
  | {
      kind: "cart-closed";
      reason: "paid" | "abandoned";
    };
```

The `kind` field dictates the **shape and behavior** of the rest of the record. It is not merely an auxiliary property.

When encountering:

```json
{
  "schemaVersion": 1,
  "kind": "item-returned",
  "eventId": "E-202",
  "cartId": "C-102",
  "sku": "SP-01",
  "quantity": 1
}
```

the older system **does not know** whether to subtract quantity, issue a refund, increment inventory, or merely log a request. Treating `item-returned` like `item-added` could corrupt balances or state.

### 7.1. Distinguishing three states

| State | Meaning | Handling approach |
| --- | --- | --- |
| **Known variant, valid** | All fields satisfy the variant's contract | Create domain object and process |
| **Known variant, invalid payload** | `kind` is recognized, but required fields are missing/invalid | Return validation errors |
| **Unsupported variant** | `kind` value is not in the handled list | Return `UNSUPPORTED_VARIANT`; depending on architecture, reject, quarantine, or forward opaquely |

Also distinguish **unsupported `schemaVersion`** from **unsupported `kind`**. A reader knowing `item-added` but unfamiliar with its v3 contract must not pretend v3 means the same as v1.

### 7.2. Policies for unsupported variants

**State-mutating commands:** usually reject and report unsupported, performing no side effects.

**Event streams for archival:** can retain the message opaquely alongside source metadata, version, timestamp, and error code; wait for handler deployment or route to a *quarantine / dead-letter queue* per policy.

**Intermediary relays:** may forward the whole envelope after basic bounds checks if the contract permits and content inspection is unnecessary; never cast it into a known variant.

**Display dashboards:** may show "Unsupported event type" with safe metadata; never render untrusted contents as actionable commands.

Every choice must specify **retries**, **retention**, **deduplication**, **event IDs**, and **error observability**. Never handle a new event type with a silent "default ignore branch" and mark business processing as complete.

## 8. TypeScript Decoder: Handling All Three Cases

We build a self-contained decoder. For untrusted API data, the input parameter is `unknown`. Only after successful validation do we construct `CartEvent`.

### 8.1. Domain and error types

```ts
type ItemAdded = Readonly<{
  schemaVersion: 1;
  kind: "item-added";
  eventId: string;
  cartId: string;
  sku: string;
  quantity: number;
  note?: string;
}>;

type CartClosed = Readonly<{
  schemaVersion: 1;
  kind: "cart-closed";
  eventId: string;
  cartId: string;
  reason: "paid" | "abandoned";
}>;

type CartEvent = ItemAdded | CartClosed;

type IssueCode =
  | "MISSING"
  | "TYPE"
  | "RANGE"
  | "FORMAT"
  | "UNKNOWN_FIELD"
  | "UNSUPPORTED_VARIANT"
  | "UNSUPPORTED_VERSION";

type Issue = Readonly<{
  path: string;
  code: IssueCode;
  message: string;
}>;

type DecodeResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<Issue> }>;
```

Variants are tagged explicitly with `kind`. `note?: string` means the property may be absent in the decoded model. `null` is not accepted under the current contract.

### 8.2. Checking helper functions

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

function hasOwn(
  obj: Record<string, unknown>,
  key: string
): boolean {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

function readRequiredText(
  obj: Record<string, unknown>,
  key: string,
  maxLength: number,
  issues: Issue[]
): string | undefined {
  const path = "$." + key;

  if (!hasOwn(obj, key)) {
    issues.push({
      path, code: "MISSING",
      message: "Missing required field"
    });
    return undefined;
  }

  const value = obj[key];
  if (typeof value !== "string") {
    issues.push({
      path, code: "TYPE",
      message: "String required"
    });
    return undefined;
  }

  const text = value.trim();
  if (text.length === 0 || text.length > maxLength) {
    issues.push({
      path, code: "RANGE",
      message: "String length out of allowed range"
    });
    return undefined;
  }

  return text;
}

function checkExtraKeys(
  obj: Record<string, unknown>,
  allowed: readonly string[],
  issues: Issue[]
): void {
  const allowedSet = new Set(allowed);

  for (const key of Object.keys(obj)) {
    if (!allowedSet.has(key)) {
      issues.push({
        path: "$." + key,
        code: "UNKNOWN_FIELD",
        message: "Field is not defined in the contract"
      });
    }
  }
}
```

The decoder applies `trim()` to identifiers because that is an **explicitly permitted normalization rule in this lesson**. For the `kind` discriminator, we require an exact value without auto-casing or fixing variant names.

### 8.3. Event decoding function

```ts
function decodeCartEvent(
  input: unknown
): DecodeResult<CartEvent> {
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "TYPE",
        message: "Event must be an object"
      }]
    };
  }

  const issues: Issue[] = [];

  // Step 1: check version before interpreting payload.
  if (!hasOwn(input, "schemaVersion")) {
    issues.push({
      path: "$.schemaVersion",
      code: "MISSING",
      message: "Missing contract version"
    });
  } else if (input.schemaVersion !== 1) {
    issues.push({
      path: "$.schemaVersion",
      code: "UNSUPPORTED_VERSION",
      message: "Only schemaVersion = 1 is supported"
    });
  }

  // Step 2: identify event kind.
  const rawKind: unknown = input.kind;

  if (!hasOwn(input, "kind")) {
    issues.push({
      path: "$.kind",
      code: "MISSING",
      message: "Missing event kind"
    });
  } else if (typeof rawKind !== "string") {
    issues.push({
      path: "$.kind",
      code: "TYPE",
      message: "kind must be a string"
    });
  } else if (
    rawKind !== "item-added" &&
    rawKind !== "cart-closed"
  ) {
    issues.push({
      path: "$.kind",
      code: "UNSUPPORTED_VARIANT",
      message: "Event variant is not supported"
    });
  }

  // Do not guess the schema of an unknown variant or version.
  if (issues.length > 0) {
    return { ok: false, issues };
  }

  const eventId =
    readRequiredText(input, "eventId", 64, issues);
  const cartId =
    readRequiredText(input, "cartId", 64, issues);

  const commonKeys = [
    "schemaVersion", "kind", "eventId", "cartId"
  ] as const;

  if (rawKind === "item-added") {
    const sku =
      readRequiredText(input, "sku", 32, issues);
    if (sku !== undefined &&
        !/^[A-Z0-9-]{1,32}$/.test(sku)) {
      issues.push({
        path: "$.sku",
        code: "FORMAT",
        message: "SKU has invalid format"
      });
    }

    let quantity: number | undefined;
    if (!hasOwn(input, "quantity")) {
      issues.push({
        path: "$.quantity",
        code: "MISSING",
        message: "Missing quantity"
      });
    } else if (
      typeof input.quantity !== "number" ||
      !Number.isSafeInteger(input.quantity) ||
      input.quantity < 1 ||
      input.quantity > 1000
    ) {
      issues.push({
        path: "$.quantity",
        code: "RANGE",
        message: "Quantity must be an integer from 1 to 1000"
      });
    } else {
      quantity = input.quantity;
    }

    let note: string | undefined;
    if (hasOwn(input, "note")) {
      const rawNote = input.note;
      if (typeof rawNote !== "string") {
        issues.push({
          path: "$.note",
          code: "TYPE",
          message: "note must be a string if present"
        });
      } else {
        const trimmed = rawNote.trim();
        if (trimmed.length < 1 || trimmed.length > 120) {
          issues.push({
            path: "$.note",
            code: "RANGE",
            message: "note must be 1 to 120 characters long"
          });
        } else {
          note = trimmed;
        }
      }
    }

    checkExtraKeys(
      input,
      [...commonKeys, "sku", "quantity", "note"],
      issues
    );

    if (
      issues.length > 0 ||
      eventId === undefined ||
      cartId === undefined ||
      sku === undefined ||
      quantity === undefined
    ) {
      return { ok: false, issues };
    }

    return {
      ok: true,
      value: {
        schemaVersion: 1,
        kind: "item-added",
        eventId,
        cartId,
        sku,
        quantity,
        ...(note !== undefined ? { note } : {})
      }
    };
  }

  // Only the cart-closed variant remains here.
  let reason: "paid" | "abandoned" | undefined;

  if (!hasOwn(input, "reason")) {
    issues.push({
      path: "$.reason",
      code: "MISSING",
      message: "Missing cart close reason"
    });
  } else if (
    input.reason !== "paid" &&
    input.reason !== "abandoned"
  ) {
    issues.push({
      path: "$.reason",
      code: "FORMAT",
      message: "Unsupported reason"
    });
  } else {
    reason = input.reason;
  }

  checkExtraKeys(
    input,
    [...commonKeys, "reason"],
    issues
  );

  if (
    issues.length > 0 ||
    eventId === undefined ||
    cartId === undefined ||
    reason === undefined
  ) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: {
      schemaVersion: 1,
      kind: "cart-closed",
      eventId,
      cartId,
      reason
    }
  };
}
```

The decoder above is designed for **already-parsed plain JSON values**. It does not include pre-parse byte limits, authorization checks, or protection against arbitrary JavaScript objects with getters/Proxies. In production, the message ingestion boundary must enforce byte, depth, and parser rules before calling the decoder.

**Note:** `RANGE` on `quantity` is shared between mistyped values and out-of-range numbers to keep the example compact. If a system needs finer feedback, separate a `TYPE` branch for strings, `null`, or booleans, and `RANGE` for out-of-bounds integers. Either way, all invalid inputs are **rejected**.

### 8.4. Using the decoder with real data

```ts
const raw: unknown = JSON.parse(
  '{"schemaVersion":1,"kind":"item-added",' +
  '"eventId":"E-201","cartId":"C-102",' +
  '"sku":"SP-01","quantity":2}'
);

const result = decodeCartEvent(raw);

if (result.ok) {
  console.log(result.value.kind); // item-added
} else {
  console.log(result.issues);
}
```

With `quantity` missing, the result includes `MISSING` at `$.quantity`. With extra `discountPercent`, the result includes `UNKNOWN_FIELD`. With `kind="item-returned"`, the result includes `UNSUPPORTED_VARIANT` and no `CartEvent` is created.

A single place decides policy, so domain functions can rely on a well-defined set of variants.

## 9. Handling Validated Variants Exhaustively

After decoding, `switch` on `kind` rather than "probing which fields happen to exist."

```ts
type CartChange =
  | Readonly<{
      action: "increase";
      cartId: string;
      sku: string;
      quantity: number;
    }>
  | Readonly<{
      action: "close";
      cartId: string;
      reason: "paid" | "abandoned";
    }>;

function assertNever(value: never): never {
  throw new Error("Unhandled variant");
}

function toCartChange(event: CartEvent): CartChange {
  switch (event.kind) {
    case "item-added":
      return {
        action: "increase",
        cartId: event.cartId,
        sku: event.sku,
        quantity: event.quantity
      };
    case "cart-closed":
      return {
        action: "close",
        cartId: event.cartId,
        reason: event.reason
      };
    default:
      return assertNever(event);
  }
}
```

In TypeScript, if `CartEvent` later gains a new variant and `toCartChange` lacks a case for it, `assertNever` helps the type checker catch the missing branch at compile time.

However, **compile-time exhaustiveness applies only to the union known to the code**. It does not stop an HTTP client from sending a `kind` outside that union. Hence a runtime decoder is still required before calling the function.

### 9.1. Why not use `default: return currentState`?

"When seeing an unknown event, keep state unchanged" may suit **non-critical displays** if explicitly documented. Yet for payment flows, inventory, or state logs, silently ignoring new events can corrupt derived data while reporting success.

If a product intentionally ignores a variant, make that a **named, versioned, observable contract policy**, not an accidental `default` branch.

## 10. JSON Schema: How Are Rules Expressed?

JSON Schema can describe required fields, optional fields, and extra-field policies. Example schema for version 1 `item-added`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "kind", "eventId",
    "cartId", "sku", "quantity"
  ],
  "properties": {
    "schemaVersion": { "const": 1 },
    "kind": { "const": "item-added" },
    "eventId": { "type": "string", "minLength": 1, "maxLength": 64 },
    "cartId": { "type": "string", "minLength": 1, "maxLength": 64 },
    "sku": {
      "type": "string",
      "pattern": "^[A-Z0-9-]{1,32}$"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 1000
    },
    "note": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    }
  }
}
```

Key points:

- `required` lists **mandatory** fields.
- `note` appears in `properties` without `required`, making it **optional**.
- `additionalProperties: false` rejects fields outside `properties` on this object.
- `const` binds `schemaVersion` and `kind` to the exact variant.
- If data has `note: null`, it is rejected because `note` requires a string.
- If `note: ""`, it is rejected by `minLength`.
- JSON Schema checks lengths against raw strings; this schema **does not auto-trim**. Unlike the illustrative decoder in section 8, this JSON Schema rejects `" SP-01 "` because `pattern` fails, whereas the decoder trims first and then checks. Both policies must be **aligned** before combining them.

To express both variants, create a schema using `oneOf` with two branches (each with a distinct `const` for `kind`). `oneOf` means **exactly one** branch must match; it does not automatically execute variant business logic.

### 10.1. `additionalProperties` and schema extension

If changed to:

```json
{
  "type": "object",
  "properties": {
    "eventId": { "type": "string" }
  },
  "additionalProperties": true
}
```

this simple schema permits undeclared fields, yet **does not** verify they carry valid meaning. You can give `additionalProperties` a subschema to restrict extra-field value types, or define an `extensions` region with its own schema.

In complex schemas using `allOf` or `oneOf`, understand the scoping of `additionalProperties` and `unevaluatedProperties` (in supporting drafts) so you do not accidentally reject or permit properties in the wrong branch. Always test against the actual validator and JSON Schema draft used by the application.

### 10.2. Schemas do not migrate or inject defaults

Some validators offer optional features to strip extra fields, coerce types, or populate defaults. Those are usually **library/configuration behaviors**, not inferences guaranteed by plain JSON Schema documents. If enabled, test explicitly to ensure validation never alters data outside published rules.

## 11. Contract Evolution: New Fields Differ from New Variants

Compatibility between new and old versions depends on **reader behavior** and **field meaning**.

Suppose v2 of `item-added` adds `correlationId` solely for tracing. A v1 reader **can** still compute quantities properly if it ignores this field. Yet if the v1 reader uses strict rejection, it will reject v2 messages even though the new field does not change behavior.

Conversely, adding `kind="item-returned"` introduces a **new business behavior**. A v1 reader cannot automatically handle it properly, even if its structure shares `sku` and `quantity` with the old variant.

### 11.1. Version change matrix

| Sender change | Strict old reader | Extra-ignoring old reader | Assessment |
| --- | --- | --- | --- |
| Add optional metadata field | May reject | May proceed if old meaning holds | Compatibility must be verified |
| Add required field missing from old readers | May reject as unknown field | May ignore critical info | Risks breaking contract |
| Remove a field the reader requires | Rejects as missing | Still rejects as missing | Breaking change |
| Change `quantity` from number to string | Rejects | Rejects if types are checked properly | Needs decoder/migration |
| Change field meaning without renaming | May accept and misinterpret | May accept and misinterpret | Very dangerous; bump version |
| Add new `kind` variant | Unsupported | Cannot handle new behavior automatically | Requires handler upgrade or quarantine |
| Change numeric bounds or units | Depends on conditions and range | Depends on conditions and range | Must verify semantics and overflow |

**There is no rule saying "adding a field is always backward-compatible."** It depends on strict/lenient schemas, semantics, read–write round-trips, and how receivers interpret new fields.

### 11.2. Versioned decoders

A clear strategy:

```text
v1 payload ─> v1 decoder ─┐
                          ├──> Shared domain type ─> processing
v2 payload ─> v2 decoder ─┘
v3 payload ─> unsupported ─> error / quarantine / await upgrade
```

Decoders may normalize differently when contractually justified:

- v1 defaults missing `quantity` to 1 per legacy rules.
- v2 requires `quantity` and rejects when missing.
- v3 adds a new variant requiring a new handler.

Domain functions accept only values satisfying the **current internal contract**. This avoids scattering "if v1 data then..." branches across every processing function.

### 11.3. Avoiding data loss on read–write round-trips

A v1-only reader may **ignore** v2's `correlationId` when computing totals, yet if it subsequently re-serializes from the v1 model, that field is lost. If a system must preserve messages or act as a proxy, use explicit preservation mechanisms:

- Store the size- and access-controlled raw message.
- Or keep an envelope with explicit metadata and extension regions.
- Or reject re-writing unsupported versions.

**Ignoring to read** and **preserving to rewrite** are two separate requirements.

## 12. Quarantining Unsupported Data in Event Systems

With message queues or event streams, returning an error directly to the sender is not always possible. When encountering a new variant, the application may need to move the message into quarantine and continue processing other messages.

Example quarantine record with minimal metadata:

```json
{
  "source": "cart-events",
  "receivedAt": "2026-12-13T02:00:00Z",
  "eventId": "E-202",
  "schemaVersion": 1,
  "kind": "item-returned",
  "errorCode": "UNSUPPORTED_VARIANT",
  "retryable": false
}
```

This is an **illustrative example**; you may attach a reference to the raw payload stored in an access-restricted area. Never log full messages containing user data to public logs by default.

### 12.1. Classifying errors to decide retries

| Error | Cause | Retry the same message immediately? |
| --- | --- | --- |
| Missing required field | Payload fails current schema | Usually no, unless a fix/migration exists |
| Wrong field type | Payload violates contract | Usually no |
| Strict extra field | Sender/receiver disagree on contract | Will not self-heal; change version or policy |
| New variant | Program lacks handler | Do not retry infinitely; wait for upgrade or handle deliberately |
| External service timeout | Transient operational error | May retry with caps and backoff |
| Invalid access permission | Forbidden command | Never retry just to bypass auth checks |

Do not send every failure into a retry loop. A message **unreadable by the current version** can loop endlessly and block the queue.

### 12.2. Stream position and event ordering

Consider an event log:

1. `item-added(E-101)`.
2. `item-returned(E-102)` — unsupported.
3. `cart-closed(E-103)`.

If the processor skips E-102 and still applies E-103, derived state can diverge from real business state. Therefore, specify:

- May subsequent events proceed after encountering an unrecognized event?
- Must the system preserve ordering per `cartId`?
- Can one cart's stream pause while other carts continue?
- How are events replayed after upgrading without duplicating side effects?
- Are snapshots/derived states marked "incomplete" when an event is skipped?

Correctness of an event-driven system depends on **both ordering and the set of handled variants**, not merely whether each payload parses.

## 13. Choices in Data Oriented Programming

Data Oriented Programming aims for explicit data, clear contracts, and transformations decoupled from storage. Handling missing fields, extra fields, and new variants should support those goals.

### 13.1. Keep the processing core small and well-defined

Instead of making every calculation read `Map<string, unknown>` or dynamic JSON trees, place a decoder returning a bounded internal union:

```text
JSON / Dynamic Map / Event Envelope
               |
               v
    Schema/version-based decoder
               |
      +--------+---------+
      |                  |
      v                  v
  CartEvent          DecodeIssue
      |
      v
  Business functions by kind
```

The input to transformations is a validated object. It can be tested with explicit values and output comparisons. No need to pass `unknown` lists throughout the application.

### 13.2. When structures are updated in memory

A decoded event can still be mutated by JavaScript if ownership is unmanaged. TypeScript's `Readonly<T>` restricts assignments during type checking, but **does not** freeze memory at runtime.

If buffers or ECS components are updated in place, ensure updates preserve invariants:

- Valid types and value domains.
- The `kind` discriminator is never arbitrarily mutated after checking.
- Array sizes and indices stay synchronized.
- Business state updates only through defined paths.

An invariant true right after decoding does not stay true if values are mutated outside the contract.

### 13.3. Relationship to ECS

In Entity–Component–System, a config file or network stream might describe a component:

```json
{
  "componentType": "Position",
  "x": 10,
  "y": 20
}
```

If the program only knows `Position` and `Velocity` yet encounters `componentType="Inventory"`, that is an **unsupported component variant**, akin to a new event `kind`. Do not coerce it into another component just because some field names match.

Decode/validate at the boundary before inserting components into stores and running systems. For plugin-extensible components, use a typed schema registry with permission and version limits.

### 13.4. Memory, batch processing, and SIMD

Once data has uniform types, large transformations can move to contiguous arrays or SoA layouts to optimize locality. For instance, a batch of valid `item-added` events can supply `quantity` and `skuId` arrays for grouping/summation.

- **Validation:** prevents mistyped or overflowing values from entering typed arrays, since assigning into narrow integer types can alter values.
- **Batch processing:** reduces orchestration overhead, yet requires deciding whether one bad item fails the batch or gets isolated.
- **SIMD:** may suit uniform arithmetic across many elements; typed arrays or SoA do not guarantee automatic SIMD execution.
- **Conversion cost:** when data is processed only once, parsing/validating/re-laying out can outweigh gains from a faster loop.

A **correct and understandable** system is the foundation for verifiable optimization. Never use performance as an excuse to turn uncomprehended data into executable state.

## 14. Batch Processing: Does One Bad Record Ruin the Whole Batch?

Suppose you receive 100 events:

- 95 valid events.
- 2 events missing `quantity`.
- 1 event with extra `discountPercent`.
- 2 events with an unsupported `kind`.

The processing policy must be published:

| Policy | Outcome | When appropriate |
| --- | --- | --- |
| **All-or-nothing** (*atomic*) | Reject all 100 events if any error occurs | Batch has batch-wide constraints; transaction must be atomic |
| **Partial acceptance** | Process 95 events; report and quarantine 5 | Items are independent, with IDs and retry mechanisms |
| **Pause by partition/key** | Pause affected streams; continue processing other keys | Per-entity ordering must be preserved in an event stream |
| **Opaque storage** | Store unrecognized events without applying side effects | Event archive intended for future replay |

Simply counting 95 successes is not enough: if a `cart-closed` event depends on an earlier failed event for the same `cartId`, continuing can corrupt state. Account for **business dependencies** and batch consistency.

### 14.1. Batch decoding result pattern

```ts
type BatchResult =
  | Readonly<{
      index: number;
      ok: true;
      value: CartEvent;
    }>
  | Readonly<{
      index: number;
      ok: false;
      issues: ReadonlyArray<Issue>;
    }>;

function decodeBatch(
  values: readonly unknown[]
): BatchResult[] {
  return values.map((value, index) => {
    const result = decodeCartEvent(value);
    return result.ok
      ? { index, ok: true, value: result.value }
      : { index, ok: false, issues: result.issues };
  });
}
```

This is a **decoding step**, not a system write command. Callers must apply business policies before triggering side effects.

With large volumes, cap element counts and message sizes, enforce backpressure, and store structured errors. If batches are streamed, you need not retain every `BatchResult` in RAM; process sequentially while still preserving atomicity if the contract demands it.

## 15. Contract Testing to Prevent Regressions

A good test suite must verify **accept/reject decisions**, **error codes**, and **meaning preservation**.

### 15.1. Test case matrix

| Case | Modified input | Outcome per lesson contract |
| --- | --- | --- |
| Valid `item-added` | All keys present, quantity=2 | `ok=true` |
| Valid `cart-closed` | reason="paid" | `ok=true` |
| Missing version | Absent `schemaVersion` | `MISSING` |
| Unsupported version | `schemaVersion=2` | `UNSUPPORTED_VERSION` |
| Missing kind | Absent `kind` | `MISSING` |
| Unsupported kind | `kind="item-returned"` | `UNSUPPORTED_VARIANT` |
| Missing quantity | Absent `quantity` in `item-added` | `MISSING` |
| Mistyped quantity | `quantity="2"` | Rejected |
| Out-of-range quantity | `quantity=0` or 1001 | Rejected |
| Missing note | Absent `note` | Valid |
| Null note | `note=null` | `TYPE` |
| Empty note | `note=""` | `RANGE` |
| Whitespace note | `note=" evening delivery "` | Trimmed, valid |
| Extra field | `discountPercent=50` | `UNKNOWN_FIELD` |
| Wrong variant field | `reason` inside `item-added` | `UNKNOWN_FIELD` |
| Unsupported reason | `reason="refunded"` | Rejected |
| Non-object root | `null` or array | `TYPE` |
| Duplicate keys in JSON text | Two properties with same name | Must check at parser layer if contract forbids |
| Too many items | Batch exceeds limit | Rejected at ingestion/batch-limit layer |
| Out-of-order in stream | New kind between two old events | Do not silently continue when state dependencies exist |

### 15.2. Example tests runnable alongside the decoder

```ts
const valid = {
  schemaVersion: 1,
  kind: "item-added",
  eventId: "E-201",
  cartId: "C-102",
  sku: "SP-01",
  quantity: 2
};

function expectIssue(
  input: unknown,
  code: IssueCode,
  path: string
): void {
  const result = decodeCartEvent(input);
  if (result.ok ||
      !result.issues.some(
        issue => issue.code === code && issue.path === path
      )) {
    throw new Error("Expected issue not received");
  }
}

const accepted = decodeCartEvent(valid);
if (!accepted.ok ||
    accepted.value.kind !== "item-added" ||
    accepted.value.quantity !== 2) {
  throw new Error("Valid event was rejected");
}

expectIssue(
  { ...valid, quantity: undefined },
  "RANGE",
  "$.quantity"
);
// The quantity key is still present, so it is not MISSING.

const { quantity: unusedQuantity, ...withoutQuantity } = valid;
expectIssue(withoutQuantity, "MISSING", "$.quantity");

expectIssue(
  { ...valid, discountPercent: 50 },
  "UNKNOWN_FIELD",
  "$.discountPercent"
);

expectIssue(
  { ...valid, kind: "item-returned" },
  "UNSUPPORTED_VARIANT",
  "$.kind"
);
```

In the `quantity: undefined` test, the property **is present** with an invalid value. In our illustrative decoder, the error is `RANGE` because the quantity branch combines type and range checks; this shows why error codes should be documented consistently. If splitting `TYPE` and `RANGE`, update tests accordingly.

### 15.3. Version compatibility testing

When releasing v2, add tests covering:

- v1 messages emitted by v1 writers; v1/v2 readers must handle per contract.
- v2 messages with new metadata; v1 readers follow expected strict/ignore policy.
- v2 messages with new variants; v1 readers reject or quarantine per policy.
- v1 messages read and rewritten; fields requiring preservation are not lost.
- Messages with mistyped `schemaVersion`, unsupported version, or unknown tag.
- Optional fields omitted, set to `null`, empty string, or valid values.
- Duplicate failed messages in queues: retries never cause repeated side effects.

Compatibility tests must use **actual realistic messages**, not merely compare schema names or structures.

## 16. Common Mistakes

| Mistake | Consequence | Recommendation |
| --- | --- | --- |
| Using `if (!value.field)` to find missing fields | `0`/`false`/`""` treated as missing | Check property presence and domain separately |
| Using `?? default` on every field | Both `null` and missing get silently replaced | Default per contract; distinguish nullable |
| Keeping field name while silently changing units | Old readers misinterpret without noticing | Version and test migrations |
| Always ignoring unknown fields | Can silently drop new business rules | Classify metadata vs. semantic fields |
| Always rejecting unknown fields | Increases breakage when harmless metadata is added | Pick policy by context and version |
| Keeping unbounded open fields | Wastes RAM, leaks data, widens attack surface | Bounded extension area with schema/quotas |
| Handling unknown `kind` as a default `kind` | Corrupts business state | Reject / quarantine / forward opaquely |
| Trusting JSON payloads via TypeScript unions | Compile-time does not check runtime | Decode from `unknown` |
| Returning partial models despite errors | Downstream logic runs on broken invariants | Return explicit `Result`; never emit bad values |
| Skipping unknown events while committing offsets | Can lose events and corrupt replays | Offset policies, DLQ, per-partition pausing |
| Benchmarking handlers while ignoring validation cost | Misjudges end-to-end performance | Measure parse, validation, conversion, and processing |
| Moving numbers into typed arrays before validating | Values get truncated or change meaning | Validate domains before changing layout |

## 17. Practice Exercises

### Exercise 1 — Identifying field states

Under the contract requiring `quantity` as a positive integer, classify these inputs:

```json
{}
```

```json
{"quantity": null}
```

```json
{"quantity": 0}
```

```json
{"quantity": "1"}
```

```json
{"quantity": 1}
```

Distinguish missing errors, type errors, domain errors, and valid data.

### Exercise 2 — Designing a PATCH policy

A profile update API includes `displayName`, `phone`, and `marketingOptIn`. Define the meaning of: omitting `phone`, sending `phone=null`, sending `marketingOptIn=false`, and sending `displayName=""`. Which fields may be cleared and which must be rejected?

### Exercise 3 — New field compatibility

v2 adds `correlationId` to `item-added`. How will a strict v1 reader respond? When can an extra-ignoring v1 reader proceed? If the reader must read and rewrite messages, what additional requirement applies?

### Exercise 4 — New variant in an event stream

A v1 system supports only `item-added` and `cart-closed`; v2 adds `item-returned`. The new message arrives between two old messages on the same `cartId`. Describe the risk if v1 skips the new message and suggest a policy to preserve consistency.

### Exercise 5 — Writing additional tests

Extend `decodeCartEvent` tests to check: `note=null`, `note=""`, `note=" evening delivery "`, `schemaVersion=2`, `reason="refunded"`, and `reason` appearing inside `item-added`. State expected results.

### Exercise 6 — Bounded optimization

A service receives 500,000 events per minute, of which 2% are unsupported variants. Propose metrics to monitor and how to organize batch processing so contracts hold while memory stays bounded. Should failed records enter typed arrays or shared sums?

### Exercise 7 — Comparing extra-field policies

Propose separate policies for three systems: a money transfer API, an event archive for replay, and a JSON viewer. Each policy must specify when to reject, ignore, or preserve, along with accompanying conditions.

<details>
<summary>Answer hints</summary>

**Exercise 1.** `{}` is missing; `null` and `"1"` are wrong types; `0` has the right number type yet is out of domain; `1` is valid.

**Exercise 2.** In a custom PATCH contract, you can define missing `phone` = keep unchanged, `phone=null` = clear number, `marketingOptIn=false` = explicitly opt out, and `displayName=""` = reject because name requires content. Document separately if the API uses JSON Merge Patch or JSON Patch.

**Exercise 3.** A strict v1 reader rejects `correlationId` as an unknown field. An ignore-extra reader can process if metadata does not alter meaning and the contract permits. If read–write is needed, preserve the new field or reject operations that cannot preserve it.

**Exercise 4.** Derived state becomes wrong if return events are skipped. Consider pausing per `cartId`, routing messages to quarantine, upgrading handlers, replaying deterministically by ID/order, and ensuring side effects are not duplicated.

**Exercise 5.** `note=null` → `TYPE`; `note=""` → `RANGE`; `note=" evening delivery "` → valid, normalized to `"evening delivery"`; `schemaVersion=2` → `UNSUPPORTED_VERSION`; `reason="refunded"` on `cart-closed` → `FORMAT`; `reason` inside `item-added` → `UNKNOWN_FIELD`.

**Exercise 6.** Measure throughput, p95/p99, error rates by code and version, queue depth, peak memory, quarantine lag, retry rates, and per-partition consumer progress. Separate error records from the compute core; cap batches, quotas, backpressure, and store payloads safely. Never place unrecognized messages into business numeric arrays.

**Exercise 7.** Money transfer APIs are usually strict with explicit versions; event archives can store size-bounded opaque envelopes, log unsupported variants, and replay only once decoders exist; JSON viewers can retain dynamic structures while bounding size, depth, escaping on render, and never executing unknown fields.

</details>

## 18. Takeaways and Conclusion

- **Missing field:** a property that is not supplied; differs from `null`, `undefined`, and empty strings.
- **Required / optional:** mandatory or optional fields; must follow the contract and data variant.
- **Default:** a replacement value under published rules, potentially version-dependent.
- **Nullable:** a field allowed to take `null`; not synonymous with optional.
- **Unknown/extra field:** a property not yet defined by the current schema.
- **Strict / strip / preserve:** three policies to reject, ignore, or retain extra fields.
- **Discriminator/tag:** a field identifying a variant within a union type.
- **Unsupported variant:** a tag value lacking a corresponding handler/contract.
- **Unsupported version:** a schema version not yet supported by the reader.
- **Decoder:** the step taking untrusted data and returning valid values or explicit errors.
- **Forward compatibility:** ability of older readers to accept certain changes from newer senders when contracts allow.
- **Backward compatibility:** ability of newer readers to keep processing data created by older versions.
- **Quarantine / dead-letter:** area holding or routing unprocessable messages per defined policy.
- **Exhaustive handling:** verifying every known variant has a handling branch.
- **Ownership:** responsibility for mutating and preserving data invariants.
- **Data layout:** organizing data in memory for access patterns and performance.

In data-oriented design, **missing fields**, **extra fields**, and **unsupported variants** are distinct states with distinct meanings. Contracts must specify how each state is resolved before data enters transformations. When trust boundaries, versioning policies, and handling responsibilities are explicit, the business core becomes easier to test—and optimizations around memory layout, ECS, batching, or SIMD can be evaluated without sacrificing data correctness.
