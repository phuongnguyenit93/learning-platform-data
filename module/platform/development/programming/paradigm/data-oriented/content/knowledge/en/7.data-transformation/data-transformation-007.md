# Value Normalization and Schema Transformation

## Objectives and Scope

In the **Data Transformation** chapter of **Data Oriented Programming**, data must be understood through **semantics, contracts, and explicit transformations**. Two records arriving from two API versions may use different field names, value types, and status codes while still describing the same kind of order. If every business function guesses how to interpret those differences, the program ends up with scattered branches that are hard to test and hard to evolve when schemas change.

The solution is to establish an **internal canonical representation** (*canonical representation*), validate data immediately upon entering the system, and convert all supported input representations into that single contract. Downstream computations only process canonical data, without needing to know which API version the original record came from.

After this lesson, you will be able to:

1. Distinguish **validation**, **value normalization**, **schema transformation**, and **data projection**.
2. Design functions that accept `unknown`, detect the schema, and return validated canonical data.
3. Specify clearly which fields are cleaned, renamed, mapped, preserved, or rejected.
4. Verify properties such as **semantic preservation**, **no input mutation**, **idempotence on repeated runs**, and **no loss of critical data**.
5. Weigh error-handling strategies, batch processing, and conversion costs when creating memory-friendly representations.

> **Example Scope:** this lesson uses order totals in Vietnamese Dong and payment statuses to illustrate the techniques. The metric "paid order value" in the example is not equivalent to accounting revenue recognition; it does not cover taxes, discounts, refunds, exchange rates, or recognition timing.

## 1. How Do Different Kinds of Transformations Differ?

Suppose a system receives order data from multiple sources. Do not lump validation, fixing bad data, normalization, and schema changes into a single uncontracted `cleanData` function.

| Activity | Core Question | Example | Safety Condition |
| --- | --- | --- | --- |
| **Validation** | Do values obey the input contract? | Reject negative amounts or empty IDs | Do not turn invalid data into plausible-looking data |
| **Value normalization** | What unified form do representations deemed equivalent by contract take? | Trim leading/trailing spaces on IDs when permitted by contract | Do not alter identity or business semantics |
| **Schema transformation** | How is an older structural version converted to the canonical structure? | `order_id` → `id`, `total_vnd` → `totalVnd` | Explicit mapping rules and version checks |
| **Enrichment** | Which source provides supplemental fields, and as of what point in time? | Add customer name from customer catalog | State source and point-in-time consistency |
| **Projection** | Which subset or shape does the consumer need? | API returns only `id`, `status`, and `totalVnd` | Do not accidentally leak non-contract fields |
| **Serialization** | How is data encoded into bytes/strings for exchange? | `JSON.stringify` on a valid response | Clear conventions for numbers, timestamps, versions, and encoding |

**Validation** answers whether data is accepted; **normalization** defines the unified shape of accepted data. Schema transformation can use value normalization as an internal step, while keeping each version's validation boundary separate.

A useful data flow is:

```mermaid
flowchart LR
    A["API / JSON / file"] --> B["Detect schema"]
    B --> C["Validate & normalize per version"]
    C --> D["CanonicalOrder"]
    D --> E["Business functions"]
    D --> F["API / report projection"]
    D --> G["Columnar layout for batching"]
    C --> H["Report errors / quarantine invalid data"]
```

Business functions do not need to repeat checks like "if version 1 use `order_id`, else if version 2 use `id`." Compatibility rules sit at the transformation boundary, where they can be tested independently.

## 2. Choose the Canonical Data Contract Before Writing Transformations

Suppose the system currently receives two formats:

**Version 1** — legacy data:

```json
{
  "schemaVersion": 1,
  "order_id": " O-101 ",
  "customer_code": " C-01 ",
  "state": "SETTLED",
  "total_vnd": " 380000 "
}
```

**Version 2** — current data:

```json
{
  "schemaVersion": 2,
  "id": "O-102",
  "customerId": "C-02",
  "status": "paid",
  "totalVnd": 200000
}
```

This is an **illustrative contract for the lesson**; a real system must follow rules published by its own API or business domain.

We define the internal canonical form in our program as:

```ts
type PaymentStatus = "pending" | "paid" | "cancelled";

type CanonicalOrder = Readonly<{
  schemaVersion: 2;
  id: string;
  customerId: string;
  status: PaymentStatus;
  totalVnd: number;
}>;
```

Required invariants:

- `schemaVersion` in the canonical object is always the **number** `2`.
- `id` and `customerId` are non-empty strings using only ASCII letters, digits, or hyphens in this example; max length 40 characters.
- Leading and trailing whitespace on IDs is trimmed because the example contract permits it; letter case of IDs is **not** changed automatically. `O-101` and `o-101` can still be two distinct identifiers.
- `status` has only three values: `pending`, `paid`, `cancelled`.
- `totalVnd` is a non-negative integer within `Number.isSafeInteger`, in **Vietnamese Dong**, not percentages, minor fractions, or floating-point decimals.
- Across a batch, `id` must be unique under the contract's exact comparison rule.

Putting `Vnd` in the field name helps prevent unit-mixing bugs. Using integers avoids fractional representation errors in the example; for larger values, choose appropriate big-integer/decimal types and consistent conversion strategies.

`Readonly` expresses the intent not to mutate records after creation in TypeScript; it checks types at compile time only and **does not freeze objects at runtime**. Real immutability still depends on ownership and existing mutable references.

## 3. Design Semantic Mapping Tables, Not Mere Field Renames

Some changes are purely syntactic; others are **business semantic translations**.

| v1 Field | Canonical v2 Field | Rule |
| --- | --- | --- |
| `order_id` | `id` | Validate string, `trim` per contract, preserve letter case |
| `customer_code` | `customerId` | Same rules as order ID |
| `state = "CREATED"` | `status = "pending"` | Only when v1 documentation confirms equivalence |
| `state = "SETTLED"` | `status = "paid"` | Translate according to settled-payment semantics |
| `state = "VOIDED"` | `status = "cancelled"` | Translate according to voided/cancelled semantics |
| `total_vnd = "380000"` | `totalVnd = 380000` | Accept only integer decimal digit strings, check safe integer range |
| `schemaVersion = 1` | `schemaVersion = 2` | Explicitly mark output as matching canonical contract |

Never assume every `created` in another system means `pending`, or every `settled` means recognized revenue. This table **is a business decision that must be confirmed before implementation**.

Conversely, if an old schema includes `REFUNDED` while the new schema only supports the three statuses above, **do not** force `REFUNDED` into `cancelled`. Either extend the canonical contract with explicit semantics, or reject the record and log a compatibility issue. A transformation that fails to preserve meaning can introduce silent inaccuracies even when the output structure is "well-typed."

## 4. Write Pure Transformations and Validate at Boundaries

Data arriving from JSON, APIs, or queues must be treated as `unknown` until validation finishes. Casting `raw as CanonicalOrder` performs no runtime content checks.

The following TypeScript snippet is a **complete example that can be placed in one file**. It routes each version through a dedicated path, accepts only defined conventions, and does not mutate input objects.

```ts
type PaymentStatus = "pending" | "paid" | "cancelled";

type CanonicalOrder = Readonly<{
  schemaVersion: 2;
  id: string;
  customerId: string;
  status: PaymentStatus;
  totalVnd: number;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function requireId(value: unknown, field: string): string {
  if (typeof value !== "string") {
    throw new Error(field + ": must be a string");
  }

  const normalized = value.trim();
  if (!/^[A-Za-z0-9-]{1,40}$/.test(normalized)) {
    throw new Error(field + ": invalid identifier");
  }

  return normalized;
}

function requireV2Amount(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    throw new Error("totalVnd: must be a non-negative safe integer");
  }
  return value;
}

function parseLegacyVnd(value: unknown): number {
  if (typeof value !== "string") {
    throw new Error("total_vnd: must be a numeric string");
  }

  // v1 string allows outer whitespace but forbids decimals,
  // thousand separators, currency symbols, or exponents.
  const digits = value.trim();
  if (!/^(0|[1-9][0-9]*)$/.test(digits)) {
    throw new Error("total_vnd: invalid amount syntax");
  }

  const amount = Number(digits);
  if (!Number.isSafeInteger(amount)) {
    throw new Error("total_vnd: exceeds safe integer limit");
  }
  return amount;
}

function fromLegacyState(value: unknown): PaymentStatus {
  switch (value) {
    case "CREATED": return "pending";
    case "SETTLED": return "paid";
    case "VOIDED": return "cancelled";
    default:
      throw new Error("state: unsupported v1 status");
  }
}

function requireV2Status(value: unknown): PaymentStatus {
  if (value === "pending" ||
      value === "paid" ||
      value === "cancelled") {
    return value;
  }
  throw new Error("status: invalid v2 status");
}

function normalizeOrder(input: unknown): CanonicalOrder {
  if (!isRecord(input)) {
    throw new Error("Order must be an object");
  }

  if (input.schemaVersion === 1) {
    return {
      schemaVersion: 2,
      id: requireId(input.order_id, "order_id"),
      customerId: requireId(input.customer_code, "customer_code"),
      status: fromLegacyState(input.state),
      totalVnd: parseLegacyVnd(input.total_vnd),
    };
  }

  if (input.schemaVersion === 2) {
    return {
      schemaVersion: 2,
      id: requireId(input.id, "id"),
      customerId: requireId(input.customerId, "customerId"),
      status: requireV2Status(input.status),
      totalVnd: requireV2Amount(input.totalVnd),
    };
  }

  throw new Error("schemaVersion: unsupported version");
}
```

Notable design decisions:

1. **Explicit version check:** only numeric `schemaVersion` `1` or `2` is accepted; string `"1"`, missing version, or version `3` is rejected. Do not infer version from the presence of `order_id`, as mixed payloads could contain both names.
2. **Validate before use:** every external value stays `unknown` until it passes a dedicated check. Amounts are never loosely coerced via `Number(value)`.
3. **No input mutation:** each branch returns a new `CanonicalOrder`, keeping the old source intact for traceability when needed.
4. **Retain only published fields:** fields absent from the canonical schema do not automatically enter the output. This is a policy of **dropping out-of-contract fields**, which must be weighed if full source preservation is required for archiving.
5. **No defaulting critical fields:** missing status or amount must be rejected. Defaulting an unknown status to `pending` can mask transmission bugs.

To change the ID policy to case-insensitive, adjust the **identity contract and duplicate checks** together, rather than blindly adding `.toLowerCase()` and ignoring collisions where two distinct IDs become identical.

## 5. Running the Example Over a Set of Records

The four orders below mix old and new formats. We want to use the **exact same business function** to sum the value of `paid` orders.

```ts
const rawOrders: readonly unknown[] = [
  {
    schemaVersion: 1,
    order_id: " O-101 ",
    customer_code: " C-01 ",
    state: "SETTLED",
    total_vnd: " 380000 ",
  },
  {
    schemaVersion: 2,
    id: "O-102",
    customerId: "C-02",
    status: "paid",
    totalVnd: 200000,
  },
  {
    schemaVersion: 1,
    order_id: "O-103",
    customer_code: "C-01",
    state: "CREATED",
    total_vnd: "50000",
  },
  {
    schemaVersion: 1,
    order_id: "O-104",
    customer_code: "C-03",
    state: "VOIDED",
    total_vnd: "150000",
  },
];

function normalizeUniqueBatch(
  raw: readonly unknown[]
): readonly CanonicalOrder[] {
  const seen = new Set<string>();

  return raw.map((item) => {
    const order = normalizeOrder(item);

    // Check uniqueness at the batch level, after normalizing ID.
    if (seen.has(order.id)) {
      throw new Error("Duplicate order ID: " + order.id);
    }
    seen.add(order.id);
    return order;
  });
}

function paidTotalVnd(data: readonly CanonicalOrder[]): number {
  let total = 0;
  for (const order of data) {
    if (order.status !== "paid") continue;
    total += order.totalVnd;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Total exceeds safe integer limit");
    }
  }
  return total;
}

const canonicalOrders = normalizeUniqueBatch(rawOrders);
console.log(canonicalOrders.map(({ id, status, totalVnd }) => ({
  id, status, totalVnd,
})));
console.log(paidTotalVnd(canonicalOrders)); // 580000
```

| Original Record | Format | Canonical Status | Canonical Value (VND) | Included in Total? |
| --- | --- | --- | ---: | --- |
| O-101 | v1, `SETTLED` | `paid` | 380,000 | Yes |
| O-102 | v2, `paid` | `paid` | 200,000 | Yes |
| O-103 | v1, `CREATED` | `pending` | 50,000 | No |
| O-104 | v1, `VOIDED` | `cancelled` | 150,000 | No |
| **Total** | | | **580,000** | 2 orders |

After conversion, `paidTotalVnd` does not need to know whether data came from v1 or v2. If an API v3 is added, we just write the **v3 → canonical** branch and verify invariants; aggregation logic never embeds legacy field names.

`normalizeUniqueBatch` illustrates an **all-or-nothing batch failure policy on any invalid record or duplicate ID**. If the application needs to ingest valid records and quarantine invalid ones, build a separate ingestion flow returning an accepted list and an error list. Never silently `filter` out invalid records and present the resulting sum as a complete source total.

## 6. Desirable Properties of a Normalization Function

### 6.1. Semantic Preservation

If two records share the same business meaning under the contract, after normalization they should have identical relevant canonical values. For instance:

```ts
const oldVersion = {
  schemaVersion: 1,
  order_id: " O-201 ",
  customer_code: "C-05",
  state: "SETTLED",
  total_vnd: "120000",
};

const newVersion = {
  schemaVersion: 2,
  id: "O-201",
  customerId: "C-05",
  status: "paid",
  totalVnd: 120000,
};

console.log(
  JSON.stringify(normalizeOrder(oldVersion)) ===
  JSON.stringify(normalizeOrder(newVersion))
); // true: both produce the same canonical representation in this example
```

This property holds only when the contract defines those two records as equivalent. Do not compare projected fields that discarded differences and conclude the entire underlying sources are equal; for example, shipping address or payment time could differ while not appearing in this lesson's simplified canonical schema.

### 6.2. Consistency Under Repeated Normalization (*Idempotence*)

Once output is already in canonical form, normalizing it a second time must preserve the **exact same data values**:

```ts
const once = normalizeOrder(oldVersion);
const twice = normalizeOrder(once);

console.log(JSON.stringify(once) === JSON.stringify(twice)); // true
console.log(once === twice); // false: each call returns a new object
```

This is `N(N(x)) = N(x)` at the **value** level, without requiring the same object identity in memory. It prevents content from drifting simply because a record passes through a normalization pipeline twice.

Not every step in a system has this property. Functions like "assign event sequence number," "attach current processing timestamp," or "send notification" have side effects and require separate rules; do not attach them to a normalization function expected to be pure.

### 6.3. No Mutation of Input Data

```ts
const source = {
  schemaVersion: 1,
  order_id: " O-301 ",
  customer_code: " C-08 ",
  state: "CREATED",
  total_vnd: "100000",
};

const normalized = normalizeOrder(source);

console.log(source.order_id); // " O-301 " – unchanged
console.log(normalized.id);   // "O-301"
```

Leaving inputs untouched makes comparison, error logging, and transformation testing straightforward, while avoiding side effects on other components holding references to the source object.

### 6.4. Verify Transformations Do Not Introduce New Collisions

Normalization can map two different raw values to the same normalized value: `"O-101"` and `" O-101 "` both yield `"O-101"`. That matches the whitespace-trimming rule, yet if both were two separate records in a batch, **an ID collision occurs after normalization**.

Therefore check uniqueness **after** normalization, at the batch level or via database constraints. `normalizeOrder` sees only one record and cannot detect cross-record collisions by itself.

## 7. What Is "Over-Normalization" That Loses Data?

Correct normalization does not mean transforming as aggressively as possible.

| Hasty Action | Risk | Alternative |
| --- | --- | --- |
| `.toLowerCase()` on every ID | Merges distinct identifiers if IDs are case-sensitive | Follow the exact identity contract |
| `Number("380.000")` or stripping all punctuation | Confuses decimal and grouping separators across locales | Choose explicit numeric formats, reject unsupported forms |
| `parseInt("150.5")` for money | Drops fractional parts without a rounding rule | Reject or apply an approved rounding rule |
| Defaulting unknown statuses to `paid` | Miscounts unpaid orders | Require explicit business mapping |
| Converting amounts without recording units | Confuses Dong, cents, or foreign currencies | Include units in field names and conversion rules |
| Treating naive timestamps without time zone as UTC | Shifts observed point in time | Distinguish local date, local datetime, and instant |
| Extracting date from ISO timestamp by slicing off time | Wrong business date in target time zone | Convert to the specified time zone first, then take the date |
| Merging versions while dropping critical fields | Cannot recover info for downstream processing | Extend canonical schema or retain provenance safely |
| Silently replacing `null` with `0` | Conflates "no data" with value zero | Specify optional/null fields and missing-value semantics |

Be especially careful with user-entered text. **Unicode normalization** such as NFC can help canonicalize strings considered equivalent under a specific contract, but it does not decide whether Vietnamese diacritics should be stripped, internal spaces collapsed, text lowercased, or user aliases merged. Those rules belong to business and search domains and cannot be applied indiscriminately to every field.

Similarly, collapsing whitespace in display names can strip user-intended formatting. Normalize only fields with published rules, and test those exact rules.

## 8. Schema Evolution as the System Grows

When introducing a new schema, distinguish **three transformation scopes**:

1. **Read-time transformation:** translates v1/v2 formats into `CanonicalOrder` in memory. This is the example above. Source data on disk or in API payloads need not change immediately.
2. **Write-time transformation:** writes new data in the new schema while optionally continuing to serve the legacy version to existing clients.
3. **Storage migration / backfill:** updates historical records in databases or archives. This is a dedicated operation involving transactions, record-count verification, recovery plans, and compatibility checks.

A typical phased rollout looks like:

```text
Phase A: read v1 + v2, write v1
Phase B: read v1 + v2, write v2
Phase C: backfill legacy stored data to v2 (if needed)
Phase D: verify whether any clients still depend on v1
Phase E: retire v1 read support on a published schedule
```

This sequence is illustrative; real scenarios may require different steps and deployment tactics. The core point is that **read support, write format, and storage migration are distinct decisions**.

A schema labeled "v3" is not automatically backward-compatible. Adding optional fields is usually easier to handle than changing a field's meaning, changing monetary units, altering status criteria, or removing fields old clients still depend on. Compatibility checks must examine **semantics and behavior**, not just field names and types.

### Tracking Data Provenance

When auditing or investigating errors, metadata such as `sourceSchemaVersion`, originating source ID, ingestion timestamp, and record ID can be stored in a **separate envelope** wrapping canonical data. If any of that metadata affects business logic, promote it into the formal data contract rather than hiding it in arbitrary fields that logic implicitly depends on.

Logical illustration:

```text
{
  source: { schemaVersion: 1, receivedAt: "...", sourceId: "..." },
  value:  { schemaVersion: 2, id: "O-101", status: "paid", ... }
}
```

This is an illustrative diagram, not a mandatory JSON format. When logging errors, record only necessary metadata and avoid printing entire personal-data payloads or secrets into logs.

## 9. Batch Error Handling Without Hiding Dirty Data

A large data pipeline may ingest millions of records. Two common policies exist:

- **All-or-nothing:** a single invalid record rejects the entire batch. Fits cases where output must be complete and transactionally consistent.
- **Quarantine / partial import:** collect valid records, retain a list of rejected rows with reasons, then fix or re-ingest failed rows later. Fits multi-source ingestion, provided reports explicitly state the scope of accepted data.

A quarantine example written without mutating inputs:

```ts
type RejectedRecord = Readonly<{
  index: number;
  reason: string;
}>;

type ImportResult = Readonly<{
  accepted: readonly CanonicalOrder[];
  rejected: readonly RejectedRecord[];
}>;

function importOrders(raw: readonly unknown[]): ImportResult {
  const accepted: CanonicalOrder[] = [];
  const rejected: RejectedRecord[] = [];
  const seen = new Set<string>();

  raw.forEach((item, index) => {
    try {
      const order = normalizeOrder(item);
      if (seen.has(order.id)) {
        throw new Error("Duplicate order ID in batch");
      }
      seen.add(order.id);
      accepted.push(order);
    } catch (error) {
      rejected.push({
        index,
        reason: error instanceof Error ? error.message : "Unknown error",
      });
    }
  });

  return { accepted, rejected };
}
```

If `rejected.length > 0`, a sum over `accepted` is only the **total of accepted records**, not the complete total of the source. Before publishing a report, decide whether partial results are permitted or all errors must be resolved first.

`seen` in the example checks duplicates within **one batch** only. When multiple batches or processes ingest concurrently, enforce ID uniqueness at the authoritative storage layer or via appropriate coordination. Batch retries also need idempotency keys at ingestion to avoid writing the same record multiple times.

## 10. Normalization and Performance: Correct First, Optimize Later

When the same data is reused repeatedly, normalizing at the **ingestion boundary** eliminates scattered defensive code:

```text
Untrusted data
  → validate & transform schema once
  → contracted canonical data
  → pure functions and specialized queries
```

However, reading one record and scanning millions of records are two different access contracts. Canonical object data is convenient for business logic and testing. If a report scans a few fields repeatedly, we can **intentionally project** into columnar arrays:

```ts
type RevenueColumns = Readonly<{
  totalVnd: Float64Array;
  isPaid: Uint8Array;
}>;

function toRevenueColumns(
  data: readonly CanonicalOrder[]
): RevenueColumns {
  const totalVnd = new Float64Array(data.length);
  const isPaid = new Uint8Array(data.length);

  for (let i = 0; i < data.length; i++) {
    const order = data[i]!;
    totalVnd[i] = order.totalVnd;
    isPaid[i] = order.status === "paid" ? 1 : 0;
  }

  return { totalVnd, isPaid };
}

function sumPaidColumns(columns: RevenueColumns): number {
  if (columns.totalVnd.length !== columns.isPaid.length) {
    throw new Error("Columns are misaligned");
  }

  let result = 0;
  for (let i = 0; i < columns.totalVnd.length; i++) {
    if (columns.isPaid[i] !== 1) continue;
    result += columns.totalVnd[i]!;
    if (!Number.isSafeInteger(result)) {
      throw new Error("Total exceeds safe integer limit");
    }
  }

  return result;
}

const columns = toRevenueColumns(canonicalOrders);
console.log(sumPaidColumns(columns)); // 580000
```

This is a **Structure of Arrays (SoA)** layout built for scanning. Every index `i` across both columns belongs to the **same order**; sorting or filtering one column independently would corrupt calculations. `Float64Array` represents integers accurately within JavaScript's safe integer range, but does not enforce validity by itself. Only project **already validated** data.

Converting `CanonicalOrder[]` into two columns takes **O(n)** extra time and memory; for a single pass, projection overhead can outweigh gains. Across repeated scans, contiguous numeric arrays improve cache locality and suit batch processing. **SIMD** can operate on multiple numeric elements simultaneously where supported, though using `TypedArray` does not guarantee the JavaScript VM will auto-vectorize. Measure on target data, runtime, and hardware.

`TypedArray` buffers are **mutable**: `Readonly<RevenueColumns>` does not prevent element writes, and views created with `subarray()` can share backing memory. Define ownership, write permissions, and when data is published to readers. External immutability contracts do not forbid local variables or exclusively owned internal buffers.

In ECS, similar thinking applies when systems read stably typed components; in batch processing, many records are normalized under the same rules before running columnar scans. **Memory layout decisions never replace semantic contracts.**

## 11. Testing Transformations Against Contracts

Do not test only "an object was returned." Verify values, invariants, error handling, and cross-version equivalences.

| Scenario | Expected Result |
| --- | --- |
| Sample v1 `SETTLED` record | Order `O-101`, `status = paid`, `totalVnd = 380000` |
| Sample v2 record | Preserves semantics, returns `schemaVersion = 2` |
| Sum of four orders in section 5 | Two `paid` orders, total `580000` VND |
| v1 missing `total_vnd` or `state` | Rejected, no default assigned |
| `total_vnd = "12.5"`, `"1,200"`, or `"-5"` | Rejected per published format |
| Value exceeding `Number.MAX_SAFE_INTEGER` | Rejected |
| `schemaVersion = "1"` or `3` | Rejected |
| Unmapped v1 status `REFUNDED` | Rejected; not coerced into another status |
| Two IDs collide after `trim` | Caught at batch level |
| Calling `normalizeOrder` twice | Same **values**, no requirement for same object identity |
| Comparing AoS vs. SoA on same dataset | Both return `580000` VND |
| Error row in quarantine mode | Appears in `rejected`; report does not claim complete data |

Add a self-contained check for two key properties:

```ts
function sameJsonValue(a: unknown, b: unknown): boolean {
  // Illustrative only for canonical objects with fixed field order.
  // Not a general deep-equality check for arbitrary objects.
  return JSON.stringify(a) === JSON.stringify(b);
}

const first = normalizeOrder(rawOrders[0]);
const second = normalizeOrder(first);

if (!sameJsonValue(first, second)) {
  throw new Error("Repeated normalization changed values");
}

if (paidTotalVnd(canonicalOrders) !==
    sumPaidColumns(toRevenueColumns(canonicalOrders))) {
  throw new Error("Two representations produced different report totals");
}
```

Property-based or generated-data tests can synthesize valid v1/v2 records, normalize through both paths, and compare outputs. If schema conversion can drop information, include business tests confirming omitted fields are genuinely safe to omit, or update the canonical schema to retain them.

## 12. Practice Exercises

**Exercise 1 – Adding a New Version.** API v3 renames `totalVnd` to `amountMinorUnits` while still using VND. Verify what the new unit actually is before writing the conversion branch. If one minor unit equals one Dong, renaming suffices; if a conversion factor exists, put the exact rule in the contract and check numeric bounds.

**Exercise 2 – Do Not Mask Unknown Statuses.** An incoming v1 order has `state = "REFUNDED"`. Explain why coercing it to `cancelled` can be wrong, and describe two valid design options: extending `PaymentStatus` with explicit semantics, or rejecting and quarantining the record.

**Exercise 3 – Post-Normalization Duplicate Checks.** Add two records with `order_id = "O-901"` and `order_id = " O-901 "`. Predict what `normalizeUniqueBatch` will do, and explain why checking uniqueness before `trim` is insufficient.

**Exercise 4 – Summing on Partial Ingestion.** Out of 100 records, 2 are rejected due to invalid monetary values. Design a result object containing accepted count, rejected count, rejection reasons, and the sum of the accepted group. Name the sum metric so readers do not mistake it for the total across all 100 records.

**Exercise 5 – Idempotence and Comparing Two Representations.** Generate 1,000 valid orders across both schemas, run normalization once and twice, and assert values are unchanged. Compare `paidTotalVnd` and `sumPaidColumns`, measuring columnar conversion time and scan time separately. Never assume one is faster without measuring.

## Key Takeaways

**Value normalization and schema transformation are contracted transformations, not "massaging data to fit a type."** Start from the semantics and invariants of the canonical form; validate inputs per version, map statuses and units explicitly, reject cases where meaning cannot be preserved, and return outputs without mutating source data. When performance requires it, convert canonical data into columns or process in batches while keeping arithmetic and field alignment intact. A trustworthy pipeline catches invalid data, allows valid data to be verified, and ensures schema upgrades never silently alter business meaning.
