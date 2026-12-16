# Validating Contracts at System Boundaries and Avoiding Redundant Checks

In the **Data Contracts** chapter of **Data-Oriented Programming (DOP)**, a system needs to know what data is accepted, what each field means, and which conditions must always hold. Yet where to validate and how many times to validate matter just as much. If every internal function re-validates the exact same structure, the codebase becomes verbose, wastes CPU cycles, and obscures where contract responsibility lies. Conversely, skipping boundary validation allows invalid data to propagate deep into the program and cause hard-to-trace failures.

The practical principle is to **validate data as it crosses a trust boundary, convert it into an internal representation with a clear contract, and pass that validated representation through internal processing steps**. Whenever data leaves for another system, is read back from a mutable source, or could have been modified after validation, the contract must be re-evaluated at the new boundary.

This aligns with DOP's goals: separating data from processing, expressing contracts explicitly, and limiting mutable state. It also supports DOD because validation cost is placed at meaningful boundaries rather than mechanically repeated inside hot loops or at every step.

## 1. Data Contracts and Trust Boundaries

A **data contract** describes what a component accepts and commits to provide. A contract typically defines:

- **Structure:** field names, types, required vs. optional fields, nesting structure.
- **Value domain:** numeric bounds, string lengths, allowed value sets, formats.
- **Semantics:** units of measurement, timezones, meaning of missing values, rounding rules.
- **Invariants:** conditions that must always hold, e.g., quantity greater than 0 or non-empty identifier.
- **Versioning and compatibility:** how schema extensions or changes are handled.
- **Errors:** how invalid data is reported and how callers should respond.

A **trust boundary** is the point where data moves from a source the current component cannot implicitly trust into its own processing logic. Common examples:

| Boundary | Data to validate | Reason |
|---|---|---|
| HTTP/API ingress | JSON, query, headers, route params | Callers can send wrong types, missing fields, or intentionally large payloads |
| Message queue/event bus | Event payloads | Producers may run different versions, have bugs, or send duplicates |
| File/import | CSV, JSON, binary files | Contents may be edited, truncated, or malformed |
| Plugin/SDK/FFI | Values from external libraries or processes | Type and runtime boundaries are not enforced by TypeScript |
| Database read | Legacy records or data written by multiple app versions | Old schemas, corrupted rows, or values outside current assumptions may exist |
| RPC/service-to-service | Requests and responses from other services | Services may be deployed, released, and upgraded independently |

An internal function receiving data already validated by a prior step, within the same ownership boundary and unmodified, usually **does not need to repeat all structural checks**. However, if that function receives data from a new boundary, or if another actor could mutate the data, re-validation has a clear reason.

## 2. Distinguishing Parse, Validate, Normalize, and Business Processing

These operations often appear together but serve different goals:

| Step | Question | Example |
|---|---|---|
| **Parse** | Can the data be read into a structure? | Converting a JSON string into JavaScript values |
| **Validate** | Do values satisfy the contract? | `quantity` is a positive integer; `currency` is in the allowed set |
| **Normalize** | Can multiple valid representations be converted to one canonical form? | Trimming whitespace on SKU codes, normalizing units or timestamps |
| **Business rule** | Is structurally valid data permitted to perform this action? | Does the customer have enough credit limit to place the order? |
| **Authorization** | Does the caller have permission to perform this action on this resource? | Does the user have permission to read a specific order? |

For example, a JSON string can parse into an object. Yet that does not prove `quantity` is valid, and even if `quantity` is valid, it does not guarantee the customer is allowed to buy the product. **Schema validation does not replace business rules or authorization.**

A common flow:

```mermaid
flowchart TD
    A["Untrusted data"] --> B["Parse"]
    B --> C{"Valid structure?"}
    C -->|"No"| X["Return data errors"]
    C -->|"Yes"| D["Validate value domains and invariants"]
    D --> E{"Contract satisfied?"}
    E -->|"No"| X
    E -->|"Yes"| F["Normalize / construct internal type"]
    F --> G["Business rules and authorization"]
    G --> H["Internal processing logic"]
```

Not every system needs separate steps or these exact names. A schema parser can parse, validate, and normalize inside a single function. What matters is knowing **which conditions have been checked and which guarantees hold**.

## 3. Why You Should Not Repeat the Same Checks in Every Function

Suppose an order request is validated at API ingress. Afterward it flows through pricing, promotion application, tax calculation, and invoice generation. If all four functions re-check that `quantity` is a positive integer, the code suffers from:

1. **Duplicated logic:** multiple implementations of the same rule exist; when the contract changes, some get updated and others are missed.
2. **Increased cost:** repeatedly scanning lists, checking strings, parsing dates, or inspecting nested structures can be expensive on large datasets.
3. **Blurred responsibility:** readers cannot tell which function is responsible for rejecting bad data and which functions may assume valid data.
4. **Harder testing:** unit tests for each function must repeatedly set up valid structures instead of focusing on the function's computation.
5. **Misplaced risk mitigation:** re-checking a mutable object does not prevent it from being mutated immediately after the check.

Example of redundant checking:

```ts
function calculateSubtotal(rawLines: unknown): number {
  if (!Array.isArray(rawLines)) {
    throw new Error("lines must be an array");
  }
  // Re-check structure of every element...
  // Then compute subtotal.
  return 0;
}

function calculateTax(rawLines: unknown, taxRate: number): number {
  if (!Array.isArray(rawLines)) {
    throw new Error("lines must be an array");
  }
  // Repeat the exact same element checks...
  // Then compute tax.
  return 0;
}
```

Both functions accept `unknown`, meaning neither can rely on an internal contract. A better design is **a single validation point at the boundary**, returning a data type constructed only after checks pass. Downstream steps accept that type.

## 4. Validate Once and Construct a Validated Internal Type

TypeScript checks types at compile time, yet data from JSON, HTTP, files, or databases typically enters as `unknown`. Declaring a variable as `Order` does not check its runtime contents. You need a parser or schema validator to turn untrusted data into a contracted value.

The example below uses plain TypeScript to illustrate the idea; a runtime schema library can fulfill the same role.

```ts
type ValidationIssue = Readonly<{
  path: string;
  code: string;
  message: string;
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<ValidationIssue> }>;

type Currency = "VND" | "USD";
type OrderId = string & { readonly __brand: "OrderId" };

type OrderItem = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type ValidatedOrder = Readonly<{
  id: OrderId;
  currency: Currency;
  items: ReadonlyArray<OrderItem>;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function parseOrder(input: unknown): ValidationResult<ValidatedOrder> {
  const issues: ValidationIssue[] = [];
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{ path: "$", code: "OBJECT_REQUIRED",
        message: "Order must be an object" }],
    };
  }

  const rawId = input.id;
  const rawCurrency = input.currency;
  const rawItems = input.items;

  const id = typeof rawId === "string" ? rawId.trim() : "";
  if (id.length === 0 || id.length > 64) {
    issues.push({
      path: "id",
      code: "INVALID_ID",
      message: "ID must be between 1 and 64 characters",
    });
  }

  const currencyIsValid =
    rawCurrency === "VND" || rawCurrency === "USD";
  if (!currencyIsValid) {
    issues.push({
      path: "currency",
      code: "INVALID_CURRENCY",
      message: "Currency only accepts VND or USD",
    });
  }

  const items: OrderItem[] = [];
  if (!Array.isArray(rawItems) || rawItems.length === 0 ||
      rawItems.length > 100) {
    issues.push({
      path: "items",
      code: "INVALID_ITEMS",
      message: "Order must have from 1 to 100 lines",
    });
  } else {
    for (let index = 0; index < rawItems.length; index++) {
      const rawItem = rawItems[index];
      const path = "items[" + index + "]";
      if (!isRecord(rawItem)) {
        issues.push({
          path,
          code: "OBJECT_REQUIRED",
          message: "Order line must be an object",
        });
        continue;
      }

      const sku = typeof rawItem.sku === "string"
        ? rawItem.sku.trim()
        : "";
      const quantity = rawItem.quantity;
      const unitPriceMinor = rawItem.unitPriceMinor;
      let itemValid = true;

      if (sku.length === 0 || sku.length > 40) {
        issues.push({
          path: path + ".sku",
          code: "INVALID_SKU",
          message: "SKU must be between 1 and 40 characters",
        });
        itemValid = false;
      }
      if (typeof quantity !== "number" ||
          !Number.isSafeInteger(quantity) || quantity < 1 ||
          quantity > 10_000) {
        issues.push({
          path: path + ".quantity",
          code: "INVALID_QUANTITY",
          message: "Quantity must be an integer from 1 to 10,000",
        });
        itemValid = false;
      }
      if (typeof unitPriceMinor !== "number" ||
          !Number.isSafeInteger(unitPriceMinor) ||
          unitPriceMinor < 0) {
        issues.push({
          path: path + ".unitPriceMinor",
          code: "INVALID_PRICE",
          message: "Unit price must be a safe non-negative integer",
        });
        itemValid = false;
      }

      if (itemValid) {
        items.push({
          sku,
          quantity: quantity as number,
          unitPriceMinor: unitPriceMinor as number,
        });
      }
    }
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  // Only create branded value after all conditions are checked.
  return {
    ok: true,
    value: {
      id: id as OrderId,
      currency: rawCurrency as Currency,
      items,
    },
  };
}
```

`ValidatedOrder` is an internal type produced by the parser after checking. The parser **constructs a new object** from normalized fields rather than returning the raw untrusted object directly. This prevents callers from retaining another reference and mutating the original data after validation.

Several important details:

- Input parameter is `unknown`, because runtime data has no proven type yet.
- The parser validates both structure and value domains, line count limits, and string lengths.
- Errors include `path` and `code` so callers can display or record them structurally.
- `OrderId` uses a branded type to distinguish a parser-verified ID from an arbitrary string in internal code.
- `Readonly` helps TypeScript restrict writes through the declared reference, but does not freeze objects at runtime.

**Technical note:** branded types are strictly a compile-time technique; they do not protect data against unchecked JavaScript, type assertions, or unsafe operations. Only trusted parsers/constructors should produce branded values. In real projects, you can use a runtime schema library to reduce manual parser code, while still understanding the limits and output of that schema.

## 5. Using the Validated Type in Internal Functions

Once `parseOrder` succeeds, internal steps can accept `ValidatedOrder` instead of `unknown`:

```ts
type OrderSummary = Readonly<{
  orderId: OrderId;
  lineCount: number;
  totalMinor: number;
}>;

function calculateOrderSummary(order: ValidatedOrder): OrderSummary {
  let totalMinor = 0;
  for (const item of order.items) {
    totalMinor += item.quantity * item.unitPriceMinor;
  }

  return {
    orderId: order.id,
    lineCount: order.items.length,
    totalMinor,
  };
}

function handleIncomingOrder(input: unknown) {
  const parsed = parseOrder(input);
  if (!parsed.ok) {
    return { accepted: false as const, issues: parsed.issues };
  }

  const summary = calculateOrderSummary(parsed.value);
  return { accepted: true as const, summary };
}
```

`calculateOrderSummary` does not need to re-verify whether `items` is an array or `quantity` is a positive integer. Its contract is to accept `ValidatedOrder`. Validation responsibility was fulfilled at the transition from untrusted data to internal data.

In production code, the parser may also need to check that totals do not overflow limits, maximum quantities per policy, and cross-field relationships. In that case, the parser or a domain validation step yields a corresponding result type. **Do not apply a "validated" label if essential conditions remain unchecked.**

## 6. Checking Once Does Not Mean Trusting Data Forever

The rule of avoiding redundant checks holds only as long as these assumptions remain true:

1. The value was validated against the exact contract version needed.
2. After validation, the data was not mutated in a way that breaks invariants.
3. Internal functions accept the proper types and have no arbitrary type-casting bypasses.
4. Data has not crossed a new boundary that voids prior guarantees.
5. Required business context remains valid.

If any of these conditions stops holding, re-validate or use an appropriate protection mechanism.

For example, mutable objects can be modified after the parser returns. Even if `ValidatedOrder` uses `Readonly`, external JavaScript or another mutable reference can still alter the object at runtime. Ways to reduce risk:

- Have the parser construct new structures keeping only accepted fields.
- Never hand internal mutable references to untrusted consumers.
- Use immutable structures or explicit ownership conventions.
- Freeze objects at runtime if needed; note that `Object.freeze` is shallow unless applied recursively.
- For shared typed arrays or buffers, specify write ownership, lifetimes, and synchronization mechanisms.

**Boundary validation** is also not a license to skip database constraints. Database constraints such as `NOT NULL`, `CHECK`, foreign keys, and unique indexes protect integrity across multiple writers, migrations, or application bugs. They are an independent defense layer at the storage boundary, not pointless duplication inside every internal function.

## 7. When Is Re-Validation Necessary?

There is no rule saying "validate only once across the entire system." An application can cross multiple trust boundaries:

| Situation | Need to re-validate? | Reasoning |
|---|---|---|
| Multiple internal functions receive the same validated, unmutated object | Usually no | Use internal types and preserve immutability |
| Data is sent via message queue and received by another consumer | Yes | Payload was serialized; the consumer is a new boundary |
| Written to database and read back much later | Usually yes | Data may have been written by another version or the schema evolved |
| Receiving data from plugins or external scripts | Yes | TypeScript does not enforce types at runtime |
| Data is updated via shared buffers | Needs protocol-defined checks/sync | Ensure consistency and ownership |
| Mapping from internal model to API response | Check output contract if boundary requires | Avoid leaking internal fields or emitting invalid schemas |
| Re-checking the exact same condition in every small helper with no state change | Usually redundant | Move responsibility to parser or constructor |

A subtle point: **structural validation** and **action authorization checks** have different lifetimes. A `ValidatedOrder` may still match the schema 10 minutes later, yet the user may have lost ordering permissions or product prices may have changed. Time-sensitive business conditions must be evaluated at action execution time rather than relying on an earlier parse.

## 8. Avoiding Redundant Checks While Protecting Resources

Validation costs CPU, yet certain limits also protect the system. Do not drop these limits just because types are validated:

- **Request size:** cap byte count before parsing JSON.
- **Nesting depth:** limit depth or recursive structures to prevent stack/memory exhaustion.
- **Element count:** cap array size, imported rows, or components per batch.
- **String length:** prevent huge strings from bloating memory or logs.
- **Expression cost:** avoid ReDoS-prone regexes or parsers with unbounded complexity.
- **Rate limits and quotas:** limit frequency per caller or resource.

These checks do not need to be repeated in every internal function. Place them at the request ingestion layer or resource allocation boundary before the system does expensive work.

Also, do not dump raw sensitive payloads into error logs. Validation errors should report only the path and error category needed, avoiding leaks of tokens, passwords, or personal data.

## 9. Schema Versioning and Compatibility

A consumer may receive data from a producer running a different version. Therefore, a contract is not just a list of fields—it also defines compatibility rules.

| Schema change | Risk | Handling approach |
|---|---|---|
| Adding an optional field | Older consumers may not recognize the new field | Define whether to ignore, preserve, or reject unknown fields |
| Adding a required field | Old payloads lack that field | Versioning, meaningful defaults, or migration |
| Renaming a field | Producer and consumer versions drift | Support transitional mapping during migration |
| Changing units or semantics | Types still match while meaning is wrong | Use explicit versions/units; convert at the boundary |
| Narrowing a value domain | Existing stored data may become invalid | Migrate data and handle validation errors cleanly |

Not every API should reject all unknown fields. An open contract may let consumers ignore extra fields for forward compatibility; a strict contract may reject them to catch configuration mistakes. Choose deliberately based on protocol and risk, not habit.

For messages/events, include a version field or a way to identify the schema. Consumers can translate legacy payloads into the current internal type using an adapter. Once converted, internal business steps operate on one unified representation.

## 10. Validation Cost and Where to Place Checks

Validation is not always expensive. Checking a few numeric fields is cheap; deep structure parsing, complex regexes, signature verification, database lookups, or scanning millions of elements carry different costs. Distinguish:

| Check category | Example | Appropriate placement |
|---|---|---|
| Structure and runtime types | Object, array, string, number | Data ingestion boundary |
| Value domains | Positive integer, max length | Parser/schema at the boundary |
| Domain invariants | Safe totals, cross-field relationships | Constructor or domain validator function |
| Time-sensitive rules | Sufficient quota, active pricing | Immediately before the business action |
| Authorization | Caller has access rights on resource | Authorization layer at each protected action |
| Storage integrity | Unique, foreign key, transactions | Database |
| Performance/resource limits | Batch size, request size, rate limits | Ingress and resource allocation points |

Avoid placing a generic validator at every layer just for peace of mind. Instead, document **who owns each class of condition**. An internal function can accept `ValidatedOrder` and focus on calculations; a repository can handle mapping and database constraints; another service must validate incoming payloads at its message boundary.

## 11. Testing Contracts Without Repeating Tests in Every Function

Tests can be organized by responsibility layers:

1. **Parser/schema tests:** test valid payloads, wrong types, missing fields, limits, boundary values, and error payloads.
2. **Domain logic tests:** pass validated types directly into business functions, focusing on results and rules without re-testing the parser.
3. **Integration tests:** test HTTP, queue, and database boundaries and real data mapping.
4. **Compatibility tests:** verify producers/consumers across versions handle schemas per contract.
5. **Security/resource tests:** oversized requests, deep nesting, excess elements, or intentional malformed inputs.

Example testing parser and internal function:

```ts
const validInput = {
  id: "order-42",
  currency: "VND",
  items: [
    { sku: "BOOK-A", quantity: 2, unitPriceMinor: 50_000 },
  ],
};

const parsed = parseOrder(validInput);
if (!parsed.ok) {
  throw new Error("Valid fixture was rejected by parser");
}

const summary = calculateOrderSummary(parsed.value);
if (summary.totalMinor !== 100_000) {
  throw new Error("Incorrect total amount");
}

const invalid = parseOrder({
  id: "",
  currency: "EUR",
  items: [{ sku: "X", quantity: 0, unitPriceMinor: -1 }],
});
if (invalid.ok || invalid.issues.length < 3) {
  throw new Error("Parser must report invalid fields");
}
```

In this example, the parser is responsible for proving input data validity; `calculateOrderSummary` is responsible for computing over the validated type. You do not need to duplicate parser tests inside every internal function, though you should still test internal functions against their own business cases.

## 12. Applying This Workflow in a System

1. **List trust boundaries:** HTTP, queues, files, databases, plugins, RPCs, and outbound feeds to other systems.
2. **Write contracts per boundary:** structure, types, value domains, units, invariants, versions, and unknown-field rules.
3. **Parse from untrusted types:** use `unknown` or raw bytes/strings at inputs; never cast directly to internal models.
4. **Validate and normalize:** check conditions, construct a validated internal value, and record structured errors.
5. **Pass validated types:** internal functions accept contracted data, avoiding repeated parsing and structural checks.
6. **Manage mutation and ownership:** keep data stable or publish explicit writable regions; prevent mutable references from escaping control.
7. **Re-validate at new boundaries:** when serializing, enqueuing, reading from mutable sources, or crossing to another system.
8. **Measure cost and test:** profile validation at ingress, test parsers, logic, integration, and compatibility; optimize only with measurements.

## 13. Common Misconceptions

**"TypeScript types are declared, so JSON doesn't need validation."** False. TypeScript types do not run at runtime and do not inspect external payloads.

**"Validate once for the entire data lifecycle."** False. Data can cross multiple trust boundaries, be persisted and read back, or be mutated after validation. Each new boundary requires re-evaluating the contract.

**"Every internal function must re-check every field."** Unnecessary if it receives a validated type, data is unmutated, and contract responsibility is upheld. Repeated checks do not replace ownership management.

**"Schema validation is enough to permit an action."** No. Authorization, quotas, account status, current prices, and business conditions can change over time.

**"The database has constraints, so the API doesn't need checks."** No. The API must reject early and return helpful errors; the database must protect integrity against concurrent writers and application bugs. The two layers serve different purposes.

**"Validated data cannot be modified."** No. Branded types, `Readonly`, or type assertions do not lock memory at runtime. Snapshots and ownership must be designed explicitly.

## 14. Self-Check Exercises

### Scenario A — Order ingestion API

An API parses JSON into an `Order`. Four functions—pricing, tax calculation, invoice generation, and history logging—each re-iterate to check that `items` is an array and `quantity` is a positive integer. How can this be reorganized?

> **Hint:** Create a parser at ingress taking `unknown`, validating structure and value domains, and returning `ValidatedOrder`. Internal functions accept that type and focus on business logic. Re-validate when serializing/sending to another service or reading from mutable sources.

### Scenario B — Queue data from multiple producer versions

A consumer receives events emitted by older or newer producers. Should validation be skipped because events come from an internal service?

> **Hint:** No. A queue is a boundary between processes and deployment versions. Identify the schema/version, validate the payload, convert legacy versions into the current internal type, and then process. Avoid repeating parsers in every internal function after the adapter.

### Scenario C — Loop processing millions of samples

A function re-validates lengths, types, and value domains of every field on each consumer scan. Should all checks simply be deleted?

> **Hint:** Do not delete mechanically. Validate data when constructing the batch/snapshot, enforcing size bounds and ownership. Internal consumers use the validated type. If buffers can be mutated or updated between scans, synchronize or validate at the update boundary. Profile costs to see which checks are actually hot.

## Conclusion

**Validating contracts at system boundaries and avoiding redundant checks** means clearly identifying where data is untrusted, parsing/validating/normalizing right there, and producing an internal type expressing the guarantees achieved. Internal functions accepting that type can focus on transformations without repeating identical structural checks. Whenever data crosses a new boundary, is mutated, changes versions, or depends on time-sensitive business rules, re-evaluate the relevant guarantees. This approach combines DOP's **clear contracts, minimal mutable state, and separation of data from processing** with disciplined control of validation cost and data in high-performance paths.
