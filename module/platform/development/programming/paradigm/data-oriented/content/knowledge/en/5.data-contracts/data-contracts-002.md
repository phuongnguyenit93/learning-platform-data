# Separating Structure Definitions from Input Data Validation

In **DATA_ORIENTED_PROGRAMMING**, data is treated as a contract that can be read, checked, and passed through independent transformations. Two tasks that are often conflated are **defining what structure data should have** and **checking whether an actual value conforms to that contract**. They are closely related, yet neither replaces the other.

This lesson belongs to the **Data Contracts** chapter. We will model data types, validate inputs at system boundaries, return structured errors, and keep business processing decoupled from I/O. This separation reduces mutable state, clarifies inputs and outputs, and lays the groundwork for considering memory locality, batch processing, ECS, or SIMD when real performance requirements arise.

## 1. Distinguishing Three Responsibilities

Suppose an API receives an order placement request. The client sends JSON; the system must determine whether the request has the right structure, satisfies order conditions, and can ultimately be used to purchase the products. Those three questions belong to different responsibilities.

| Responsibility | Question | Example | Timing |
| --- | --- | --- | --- |
| **Structure definition (contract/type/schema)** | What fields, types, and meanings make up a valid request? | `customerId: string`, `items: OrderLine[]` | When designing interfaces between components |
| **Input decoding and validation (decode/validate)** | Does the received `unknown` value match the expected structure and input constraints? | JSON has `items` as an array; `quantity` is an integer within the specified range | At HTTP, CSV, message queue, file, and database boundaries |
| **Business rule checking** | Is the decoded data allowed to be used in the current context? | Is the SKU still for sale? Does the customer have permission to order? Is inventory sufficient? | After fetching required business data, before side-effecting operations |

After these three steps, a **transformation** can take the validated data along with necessary parameters to compute a new result. Finally, the orchestration layer is responsible for persisting the result or returning a response. A data type should not connect to the database itself, nor should a computation function read an HTTP request directly.

```mermaid
flowchart LR
    A["JSON / CSV / message<br/>unknown"] --> B["Decode + validate<br/>data boundary"]
    C["Contract definition<br/>OrderCommand"] -. specifies .-> B
    B -->|Structure error| E["ValidationIssue[]"]
    B -->|Valid| F["OrderCommand"]
    F --> G["Check rules against<br/>business snapshot"]
    G -->|Violation| H["BusinessIssue[]"]
    G -->|Allowed| I["Data transformation"]
    I --> J["Orchestrate persistence / response"]
```

**Key point:** the type name `OrderCommand` tells you what the system *expects*; only a **decoding/validation process** can evaluate whether a specific payload meets those expectations. The contract must also explicitly state constraints that cannot be expressed by type names alone.

## 2. Why Type Declarations Are Not Enough for Runtime Checking

In TypeScript, we can declare:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderCommand = Readonly<{
  customerId: string;
  items: readonly OrderLine[];
}>;
```

This declaration helps the compiler catch many mistakes **in type-checked code**. However, it does not assert that a JSON string from the network actually contains those fields:

```ts
// Payload received from outside:
const rawJson = '{"customerId":12,"items":[{"sku":"A-01","quantity":"2"}]}';
const payload: unknown = JSON.parse(rawJson);

// The following cast only convinces TypeScript; it does NOT check the data:
const unsafeOrder = payload as OrderCommand;
```

`unsafeOrder` still carries `customerId` as a number and `quantity` as a string at runtime. Calling string methods or multiplying quantity without checking can throw errors or trigger implicit coercion, making defects hard to trace. Likewise, TypeScript's `readonly` restricts assignments during type checking; it does not freeze JavaScript objects.

Even when `quantity` really is a `number`, the value could still be `0`, negative, fractional, `NaN`, `Infinity`, or beyond the safe integer range. Therefore, a contract should distinguish:

- **Shape:** field names, types, required properties, and structural relationships.
- **Value domain:** for example, `quantity` must be an integer from `1` to `1000`; `sku` is a non-empty string after trimming whitespace and at most 32 characters long.
- **Semantics:** `sku` is a product code, `customerId` is a customer identifier; `items` contains from 1 to 100 lines.
- **Processing policy:** preserve line order, trim leading/trailing whitespace on codes, do not silently coerce `"2"` into `2`, return errors with paths pointing to the invalid field.

Most statically typed languages have a similar gap between definitions and external data. A `data class` in Kotlin, a `record` in Java, or a `struct` in Rust does not make untrusted JSON valid merely by being declared. Decoding, invariant checking, and error handling still need to be designed.

## 3. Design the Contract First, Define Validation Rules After

We use an order consisting of `customerId` and a list of `{sku, quantity}` lines. The post-decode domain contract has the following commitments:

| Field | Structure | Acceptance and normalization rules |
| --- | --- | --- |
| `customerId` | Required `string` | Trim leading/trailing whitespace, 1–64 characters remaining |
| `items` | Required array of order lines | 1–100 lines, preserving input order |
| `items[i].sku` | Required `string` | Trim leading/trailing whitespace, 1–32 characters remaining |
| `items[i].quantity` | Required `number` | Safe integer from 1–1000; no coercion from string |

The limits above are **illustrative application rules**, not fixed constants of data-oriented programming. In a real application, they must come from business requirements and be published alongside the contract.

Agree on a policy for this example: **ignore extra fields** in JSON objects to allow certain compatible extensions; reject if required fields are missing or have invalid values. Automatic field renaming or type coercion is not supported. If an environment requires strict schema control, the decoder can add a step rejecting unknown fields. Both policies have trade-offs; choose deliberately.

A decoding result must represent both success and expected failures. We define `Result` so callers do not have to guess the meaning of `null` or rely on exception messages:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderCommand = Readonly<{
  customerId: string;
  items: readonly OrderLine[];
}>;

type ValidationCode =
  | "INVALID_TYPE"
  | "REQUIRED"
  | "OUT_OF_RANGE";

type ValidationIssue = Readonly<{
  path: string;
  code: ValidationCode;
  message: string;
}>;

type DecodeResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly ValidationIssue[] }>;
```

`OrderCommand` describes **the data shape used internally**; `ValidationIssue` describes **errors at the boundary**. Separating them lets you change error messages or HTTP parsing without changing order transformations. `path` can be `$.items[2].quantity` so the UI highlights the exact field to fix; `code` is more stable than `message` strings when integrating across systems.

## 4. Implementing a Decoder from `unknown` to the Contract

The decoder takes `unknown`, checks types before accessing fields, normalizes strings, constructs **new data**, and collects structured errors. The code below uses plain TypeScript with no HTTP or database library dependencies. The types in section 3 are part of this example.

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function decodeOrderCommand(raw: unknown): DecodeResult<OrderCommand> {
  if (!isRecord(raw)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "INVALID_TYPE",
        message: "Request must be an object",
      }],
    };
  }

  const issues: ValidationIssue[] = [];
  const addIssue = (
    path: string,
    code: ValidationCode,
    message: string
  ): void => {
    issues.push({ path, code, message });
  };

  let customerId: string | undefined;
  if (typeof raw.customerId !== "string") {
    addIssue("$.customerId", "REQUIRED", "Customer ID must be a string");
  } else {
    const normalized = raw.customerId.trim();
    if (normalized.length < 1 || normalized.length > 64) {
      addIssue(
        "$.customerId",
        "OUT_OF_RANGE",
        "Customer ID must be 1–64 characters long"
      );
    } else {
      customerId = normalized;
    }
  }

  const items: OrderLine[] = [];
  if (!Array.isArray(raw.items)) {
    addIssue("$.items", "INVALID_TYPE", "items must be an array");
  } else if (raw.items.length < 1 || raw.items.length > 100) {
    addIssue("$.items", "OUT_OF_RANGE", "1 to 100 order lines are required");
  } else {
    for (const [index, rawItem] of raw.items.entries()) {
      const path = `$.items[${index}]`;
      if (!isRecord(rawItem)) {
        addIssue(path, "INVALID_TYPE", "Order line must be an object");
        continue;
      }

      let sku: string | undefined;
      if (typeof rawItem.sku !== "string") {
        addIssue(`${path}.sku`, "REQUIRED", "SKU must be a string");
      } else {
        const normalized = rawItem.sku.trim();
        if (normalized.length < 1 || normalized.length > 32) {
          addIssue(
            `${path}.sku`,
            "OUT_OF_RANGE",
            "SKU must be 1–32 characters long"
          );
        } else {
          sku = normalized;
        }
      }

      const quantity = rawItem.quantity;
      if (
        typeof quantity !== "number" ||
        !Number.isSafeInteger(quantity) ||
        quantity < 1 ||
        quantity > 1000
      ) {
        addIssue(
          `${path}.quantity`,
          "OUT_OF_RANGE",
          "Quantity must be an integer from 1 to 1000"
        );
      } else if (sku !== undefined) {
        items.push({ sku, quantity });
      }
    }
  }

  if (issues.length > 0 || customerId === undefined) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { customerId, items },
  };
}
```

This design has several important characteristics:

1. **Distrust external data:** `isRecord` filters out `null` and arrays before reading fields; all field values start as `unknown`.
2. **No implicit coercion:** `quantity: "2"` is rejected; if a product needs to accept numeric strings, conversion rules must be defined explicitly, such as how to handle `"02"`, `"2.0"`, and whitespace.
3. **Bounded size:** arrays over 100 elements are rejected before iterating line by line, avoiding unnecessary work on requests exceeding contract limits. Overall body size limits should still be enforced at the protocol boundary.
4. **Structured errors:** multiple errors across lines can be returned in one request; because input size is bounded, the number of errors is also bounded by the chosen structure.
5. **No payload mutation:** a successful result is built from read and normalized fields. `readonly` here is a static type guarantee; if absolute runtime immutability is required, ownership protection or object freezing must be added.

### Testing with concrete values

```ts
const good = decodeOrderCommand({
  customerId: "  C-104 ",
  items: [
    { sku: " A-01 ", quantity: 2 },
    { sku: "B-09", quantity: 1 },
  ],
});

if (good.ok) {
  console.log(good.value);
  // {
  //   customerId: "C-104",
  //   items: [
  //     { sku: "A-01", quantity: 2 },
  //     { sku: "B-09", quantity: 1 }
  //   ]
  // }
}

const bad = decodeOrderCommand({
  customerId: 104,
  items: [{ sku: "A-01", quantity: "2" }],
});

if (!bad.ok) {
  console.log(bad.issues.map((issue) => issue.path));
  // ["$.customerId", "$.items[0].quantity"]
}
```

In the `good.ok` branch, TypeScript knows `good.value` has type `OrderCommand`. In the error branch, the caller only receives `issues` to construct messages; it never receives a half-valid order. This **all-or-nothing success or explicit error** property makes the boundary between untrusted data and internal data easy to maintain.

## 5. Do Not Mix Input Validation with Business Rules

A SKU with a valid string may still **not exist** in the current catalog. This is a **context-dependent semantic check**, distinct from whether `sku` is a valid string.

Suppose the orchestration layer has fetched a product catalog snapshot. We pass sellable SKUs into a separate check:

```ts
type BusinessIssue = Readonly<{
  code: "UNKNOWN_SKU";
  sku: string;
}>;

function checkAllowedSkus(
  order: OrderCommand,
  activeSkus: ReadonlySet<string>
): readonly BusinessIssue[] {
  return order.items
    .filter((item) => !activeSkus.has(item.sku))
    .map((item) => ({ code: "UNKNOWN_SKU" as const, sku: item.sku }));
}

const decoded = decodeOrderCommand({
  customerId: "C-104",
  items: [{ sku: "A-01", quantity: 2 }],
});

if (decoded.ok) {
  const issues = checkAllowedSkus(
    decoded.value,
    new Set(["B-09"])
  );
  console.log(issues); // [{ code: "UNKNOWN_SKU", sku: "A-01" }]
}
```

`checkAllowedSkus` is a **pure check** over the passed-in data and SKU set. It does not query the database itself; inputs are fetched and managed externally. As a result, the same dataset and snapshot produce the same result, making testing straightforward.

In a real application, a SKU can change status between check time and order write time. Pure checks **do not guarantee transactional consistency**. The orchestration and persistence layers must decide on appropriate locking, version checks, or transactions.

Do not cram all conditions into `decodeOrderCommand` so that the decoder simultaneously parses JSON, loads catalogs, authenticates users, and computes prices. Doing so couples the function to infrastructure, hinders reuse in batch processing, and makes isolated input testing harder.

## 6. Placing Each Responsibility at a Module Boundary

A small, readable organization looks like this:

| Module | Contains | Not responsible for |
| --- | --- | --- |
| `order-contract.ts` | Types `OrderCommand`, `OrderLine`, `ValidationIssue`, `DecodeResult`; invariant documentation | Reading HTTP, querying databases |
| `order-decoder.ts` | `decodeOrderCommand(raw: unknown)`, external data checks and normalization functions | Looking up SKUs in a catalog or persisting orders |
| `order-rules.ts` | `checkAllowedSkus` and rules needing supplied domain data | Fetching snapshots or calling external services |
| `order-service.ts` | Orchestrating checks, fetching snapshots, transforming, and saving with transaction policies | Mixing all decoding logic into controllers |
| `http-adapter.ts` | Receiving bodies, mapping errors to HTTP status codes and responses | Computing totals from raw JSON lines |

These are **responsibility boundaries**, not a mandate for one file per function or five separate classes in every application. In a small program, functions can live in one file while still keeping clear signatures and dependency relationships.

Example orchestration flow in *pseudocode* (`catalogRepository`, `orderRepository`, `priceOrder` ports provided by the application):

```ts
async function submitOrder(rawBody: unknown, deps: Dependencies) {
  const decoded = decodeOrderCommand(rawBody);
  if (!decoded.ok) {
    return { status: 400, body: { issues: decoded.issues } };
  }

  const catalog = await deps.catalogRepository.loadSnapshot();
  const businessIssues = checkAllowedSkus(
    decoded.value,
    catalog.activeSkus
  );
  if (businessIssues.length > 0) {
    return { status: 422, body: { issues: businessIssues } };
  }

  const priced = priceOrder(decoded.value, catalog);
  await deps.orderRepository.save(priced);
  return { status: 201, body: priced };
}
```

The pseudocode omits authentication, authorization, I/O error handling, idempotency, and storage transactions to highlight step placement. In a production application, each concern needs its own contract. Distinguish **client data errors** from **infrastructure errors** (timeouts, catalog load failures) instead of returning the same message.

## 7. How Can Structure Definitions and Validation Be Linked?

Writing types and decoders by hand clarifies responsibilities, but with dozens of contracts, **two separate sources of truth** risk drifting out of sync: renaming `quantity` to `units` in the type while forgetting the decoder, or updating input limits while overlooking API docs.

There are several ways to organize this:

| Approach | Advantages | Considerations |
| --- | --- | --- |
| Write types and decode functions manually | Fine-grained control over each condition, no extra dependencies | Must keep types, runtime checks, and docs synchronized |
| Declare runtime schema and infer static types | Single place specifies many input rules; parser can be reused | Must understand which fields are normalized, step ordering, and post-transform output types |
| Define standalone contracts via JSON Schema/OpenAPI and generate boundary code | Useful when multiple languages/services share one contract | Does not automatically express all business rules or ensure every runtime validates |
| Use domain types with controlled factories/constructors | Useful when every internal instance must satisfy invariants | Requires designing ownership and construction paths; external data still needs decoding |

If using tools like Zod, Valibot, or another schema validation library, the principle remains unchanged: **input values are untrusted before parsing**, and post-parse values are only valid with respect to the conditions the schema actually checked. Schemas may provide `default`, `coerce`, or `transform`; publish those policies because they alter data and can mask client-side type errors.

For contracts exposed over the network, manage **versioning and compatibility**. For instance, changing `quantity` from a number to a string in a new version is not merely an internal change. Boundary decoders must know which versions to accept, how to map them to a shared domain model, or how to return an unsupported-version error.

## 8. Testing by Boundary

Separating definitions from input validation yields two clear test groups:

1. **Decoder tests:** given concrete `unknown` values, verify `ok` or `issues`, error paths, and normalized data.
2. **Business logic tests:** supply only `OrderCommand` and test-constructed snapshots; verify SKU rules, pricing, and output invariants without mocking JSON parsers or HTTP.

Minimum test cases for `decodeOrderCommand`:

| Input | Expected result |
| --- | --- |
| Object with all valid fields | `ok: true`; whitespace trimmed; line order preserved |
| `null`, string, array instead of root object | `INVALID_TYPE` at `$` |
| Missing `customerId` or passing a number | `REQUIRED` at `$.customerId` |
| `customerId: "  "` or over 64 characters | `OUT_OF_RANGE` at `$.customerId` |
| `items: []` or over 100 lines | `OUT_OF_RANGE` at `$.items` |
| `items` is not an array | `INVALID_TYPE` at `$.items` |
| A line is `null` or `"abc"` | `INVALID_TYPE` at that line's path |
| SKU empty after `trim` or longer than 32 characters | `OUT_OF_RANGE` at `$.items[i].sku` |
| Quantity `"2"`, `0`, `-1`, `2.5`, `NaN`, `Infinity` | `OUT_OF_RANGE` at `$.items[i].quantity` |
| Well-formed SKU absent from catalog snapshot | Decoder succeeds; `checkAllowedSkus` returns `UNKNOWN_SKU` |
| Extra fields present in JSON | Current decoder ignores extra fields per published policy |

Do not test only failure cases: verify the property that **success implies postconditions** — every `items[i].quantity` lies in the stated range, `sku` and `customerId` are normalized, and no line items are dropped when `ok: true`. Also verify that the original input data is not mutated during decoding.

If the application has controlled factories for domain types, test that **every object creation path** maintains invariants, not only the HTTP path. Add integration tests for schema versions, adapter errors, and storage transactions when changing those parts.

## 9. Performance: Clear Separation to Optimize in the Right Place

Validation has a cost: traversing fields, creating normalized data, allocating error lists. However, skipping validation just to gain speed shifts risk into deeper processing steps, where bugs are harder to trace and can corrupt stored data.

In a system processing millions of records, a sound approach is to **validate at the boundary according to the contract**, then let hot processing paths operate on verified data. When optimizing, consider:

- **Batch processing:** decode a bounded batch, partition into valid/error records, and feed valid records to the next stage while preserving error paths and source positions.
- **Memory layout and locality:** for a step that only scans `quantity`, validated data can be converted into contiguous numeric arrays (*structure of arrays*) instead of traversing full `{sku, quantity}` objects (*array of structures*). Conversion has a cost and must be measured.
- **SIMD:** if numeric operations on uniform data are the bottleneck, columnar representation can enable vectorization; reading JSON and constructing per-record errors do not automatically benefit in the same way.
- **ECS:** the boundary-validation principle also applies to *component* data loaded from files or the network. Systems scanning uniform data can use optimal layouts while contracts and decoding remain distinct responsibilities.

Measure throughput, latency, memory allocations, and error rates under representative load before changing the design. Internal optimizations must not silently alter the contract: for example, switching to `Int32Array` changes numeric bounds and overflow rules compared to JavaScript `number`; result equivalence must be verified.

## 10. Common Design Mistakes

- **Confusing type casting with checking:** `payload as OrderCommand` validates zero bytes at runtime; external inputs must be decoded from `unknown`.
- **Checking only primitive types:** `typeof quantity === "number"` does not filter out `NaN`, `Infinity`, fractions, or out-of-domain values.
- **Cramming everything into one place:** a decoder that queries the catalog and writes to the DB becomes hard to reuse; business checks needing snapshots belong in a separate step.
- **Silently fixing client errors:** converting `"2"` to `2` without a contract can hide schema changes or caller bugs.
- **Returning a single error string:** `"Invalid input"` makes it hard to attach messages to the right fields and hard to test; return consistent error codes and paths.
- **Ignoring extra-field and versioning policies:** when senders add or change fields, receiver behavior becomes unpredictable if acceptance or rejection is undocumented.
- **Assuming `readonly` guarantees runtime immutability:** JavaScript objects can still be mutated outside the type interface; when needed, enforce ownership strategies, copying, or freezing.
- **Optimizing by dropping constraints:** performance must be measured and optimized locally after invariants are guaranteed.

## 11. Practice Exercise

A service receives temperature measurements from devices:

```json
{
  "deviceId": " sensor-17 ",
  "samples": [
    { "timestampMs": 1732000000000, "celsius": 22.5 },
    { "timestampMs": 1732000001000, "celsius": 22.8 }
  ]
}
```

Design a separate **internal contract** and **external data decoder**:

1. Declare the `TemperatureBatch` and `Sample` structures, stating time units, temperature units, and required properties.
2. Write `decodeTemperatureBatch(value: unknown)` returning a `Result` with error codes and `path`. Choose rules for blank IDs, non-finite measurements, non-integer timestamps, and sample counts exceeding limits. State whether data is normalized.
3. Design `checkDevicePermission(batch, deviceSnapshot)` separately to check whether the device is still permitted to submit data; explain why this step does not belong inside the decoder.
4. List at least six tests covering valid data, invalid shape, out-of-range values, permission errors, and schema version changes.
5. Suppose each batch contains hundreds of thousands of samples; propose measurements to take before converting decoded data into columnar arrays to compute averages using batch/SIMD.

**Self-check:** structure definitions state *what data is expected to look like*; decoders prove *which conditions this input satisfies*; business checks decide *whether valid values may be used in the current context*. Transformations should only accept data at a trust level matching their contracts.

**Takeaway:** separating structure definitions from input validation clarifies trust boundaries. When contracts, decoders, business rules, and orchestration each have distinct responsibilities, you can test each piece independently and optimize data processing pipelines without sacrificing correctness.
