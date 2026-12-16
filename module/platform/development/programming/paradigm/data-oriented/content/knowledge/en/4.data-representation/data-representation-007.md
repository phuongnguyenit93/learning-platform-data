# Missing Data, Null Values, Default Values, and Unknown States

In **Data Oriented Programming (DOP)**, data serves as the contract between processing steps. A model can look concise yet remain confusing if the same `null`, `0`, or empty string simultaneously means "not entered yet," "not applicable," and "pending result." When meanings are conflated, processing code must guess the data's intent and easily makes wrong decisions.

This lesson sits in the **Data Representation** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We will design contracts that clearly express **absence**, **null values**, **defaults**, and **unknowns**; enforce normalization rules at system boundaries; and then examine suitable representations for databases, APIs, batch processing, ECS, and memory-optimized structures.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **an absent field**, **a present field with `null`**, **a concrete value**, **a rule-generated default value**, and **an explicitly modeled unknown state**.
- Define what each state means across operations: create, partial update, full replacement, query, and reporting.
- Design state-tagged data types instead of relying on ambiguous sentinel values like `-1`, `0`, `""`, or `NaN`.
- Write validation and normalization steps so business logic does not repeatedly guess about inputs.
- Understand how missing/`null` states impact SQL queries, analytics metrics, columnar memory layouts, batch processing, and vectorization feasibility.

## 2. Four States to Distinguish and One Commonly Confused Rule

Suppose a shipping management application has a `deliveryDays` field representing the **estimated number of days to deliver**.

| Scenario | Representation at API Boundary | Meaning Chosen for This Example |
| --- | --- | --- |
| **Missing / absent** | No `deliveryDays` key | The sender did not provide this field. In PATCH: keep existing value. |
| **Explicit null** | `"deliveryDays": null` | Delivery does not apply, e.g., an order with digital products only. |
| **Has value** | `"deliveryDays": 0` or `3` | Known to be 0 days (same-day delivery) or 3 days. |
| **Unknown** | Tagged structure, e.g., `{"kind":"unknown"}` | Physical delivery applies, but the carrier has not supplied an estimate yet. |
| **Default** | Determined by **processing rules** | Use a default estimate only if the business contract allows it. |

Key point: **a default is not itself a form of "missing data."** It is a **policy** for selecting a value when a specified condition is met. If an application silently assigns `3` to every missing `deliveryDays`, readers cannot tell whether `3` came from the carrier or was inferred by the system.

And **unknown is not always the same as `null`**. `null` is merely a representation available in certain languages or formats. Its meaning depends on the contract: not applicable, deleted, no data yet, or "unknown." When those cases must be distinguished, use an explicitly tagged type.

### Missing Where?

The word "missing" can refer to multiple layers:

1. **Missing on the wire:** JSON does not include the key.
2. **Missing in the business model:** the attribute has not been collected yet, even though the system knows it exists.
3. **Missing in a data table:** a row has no stored column or holds `NULL` under the current schema.
4. **Missing in analytics data:** data was not recorded or was lost due to collection errors.

You cannot assume all four cases carry the same meaning. A service may receive an omitted key at the API, apply a default rule, and store a concrete value in the database. The resulting record is no longer "missing," though it may need to record **how the value originated**.

## 3. JSON Example: Omitted Key Differs from `null`

Consider three valid JSON payloads:

~~~json
{}
~~~

~~~json
{"deliveryDays": null}
~~~

~~~json
{"deliveryDays": 0}
~~~

These three messages have distinct structures and meanings. In JavaScript/TypeScript:

~~~typescript
const payload: Record<string, unknown> = {};

console.log("deliveryDays" in payload); // false
console.log(Object.prototype.hasOwnProperty.call(
  payload, "deliveryDays"
)); // false
console.log(payload.deliveryDays); // undefined

const withNull: Record<string, unknown> = { deliveryDays: null };
console.log(Object.prototype.hasOwnProperty.call(
  withNull, "deliveryDays"
)); // true
console.log(withNull.deliveryDays); // null

const withZero: Record<string, unknown> = { deliveryDays: 0 };
console.log(withZero.deliveryDays); // 0, a meaningful value
~~~

Note: `payload.deliveryDays` evaluating to `undefined` does not prove the key is absent, because a JavaScript object can also **contain the key with value `undefined`**. To accurately check key presence, use `Object.prototype.hasOwnProperty.call(...)` or an equivalent operation. The `in` operator also inspects properties inherited via the prototype chain.

`undefined` is not a standard JSON value. When calling `JSON.stringify` on an object, properties with `undefined` are normally omitted, while `null` properties are preserved:

~~~typescript
console.log(JSON.stringify({ a: undefined, b: null, c: 0 }));
// {"b":null,"c":0}
~~~

Do not base a network contract on the difference between "absent key" and "key with `undefined`" if the system exchanges data via JSON; the second case cannot be directly represented in JSON.

### Two Very Common JavaScript Pitfalls

~~~typescript
const deliveryDays = 0;

const wrong = deliveryDays || 3;   // 3: loses the valid 0
const safer = deliveryDays ?? 3;   // 0: replaces only null/undefined
~~~

`||` applies the fallback for all *falsy* values such as `0`, `false`, `""`, `null`, and `undefined`. `??` replaces only `null` and `undefined`, making it more appropriate when `0` or `false` is valid data.

However, **`??` still conflates `null` with `undefined`**. If `null` means "not applicable" while missing means "choose default," check key presence or state tags before picking a value.

## 4. Context Determines Meaning: CREATE, PATCH, and PUT

There is no universal rule that "null always deletes" or "missing always defaults" across every interface. The contract must state it explicitly.

| Operation | Missing Field | Explicit `null` | Concrete Value |
| --- | --- | --- | --- |
| **CREATE** | May apply a default, await input, or reject as required. | May be accepted as "not applicable" or rejected. | Validate and create. |
| **Custom PATCH** | Usually **leaves existing field unchanged**. | May mean **clear**, **set null**, or error, per contract. | Set new value. |
| **Full-replacement PUT** | Per full-resource contract: typically clarify whether omitted fields are allowed. | Interpreted according to resource schema. | Replace with new value. |
| **GET response data** | Field may be omitted due to permissions, field selection, or API version. | May mean not applicable or not yet populated. | Published value. |

In **JSON Merge Patch (RFC 7396)**, `null` means removing a member from an object. Yet that is the rule of **one specific PATCH standard**, not a universal rule for all APIs. In **JSON Patch (RFC 6902)**, operations are written as instructions like `add`, `replace`, and `remove`. A custom API can also use `null` to store `null`, provided it is clearly documented.

Therefore, when writing APIs, document contracts per **operation and field**, rather than hoping clients infer the same convention from a single symbol.

## 5. Representing States with Tagged Data Types

When a system genuinely needs to distinguish "not sent," "not applicable," "unknown," and "known," use a **discriminated union**:

~~~typescript
type FieldState<T> =
  | { kind: "missing" }
  | { kind: "notApplicable" }
  | { kind: "unknown"; reason: "pending" | "notCollected" }
  | { kind: "known"; value: T };

type DeliveryEstimate = FieldState<number>;

function renderEstimate(estimate: DeliveryEstimate): string {
  switch (estimate.kind) {
    case "missing":
      return "Chưa có thông tin ở nguồn đầu vào";
    case "notApplicable":
      return "Không cần giao hàng";
    case "unknown":
      return estimate.reason === "pending"
        ? "Đang chờ nhà vận chuyển"
        : "Chưa thu thập dự kiến giao hàng";
    case "known":
      return estimate.value === 0
        ? "Giao trong ngày"
        : `Dự kiến ${estimate.value} ngày`;
  }
}
~~~

The advantage is that every handling branch sees the exact state. If `"estimatedRange"` or `"failed"` is added later, `switch` statements can be updated deliberately. With the current union, once `estimate.kind === "known"` is checked, TypeScript knows `value` exists.

To have the compiler warn when a new case is added without updating handlers, use a `never` check:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Trạng thái chưa được xử lý");
}

function label(estimate: DeliveryEstimate): string {
  switch (estimate.kind) {
    case "missing": return "Thiếu";
    case "notApplicable": return "Không áp dụng";
    case "unknown": return "Chưa biết";
    case "known": return String(estimate.value);
    default: return assertNever(estimate);
  }
}
~~~

**Static type contracts do not replace runtime validation.** A JSON payload received over the network can still hold `{"kind":"known","value":"ba"}` or `{"kind":"known","value":-5}`, even though TypeScript expects a non-negative number of days. Boundary code must validate input before constructing the union.

### You Do Not Always Need Four Branches

If requirements only allow "present or absent," `T | null` or `Option<T>` may suffice. A four-branch union is useful only when **users or business logic genuinely behave differently** in each case. Adding states without distinct behavior complicates both storage and processing code.

## 6. Normalizing Data at Boundaries

Data-oriented design encourages separating three layers:

~~~mermaid
flowchart LR
    A[JSON / Database / File: untrusted data]
    B[Decoder: check types and classify state]
    C[Model: contracted FieldState]
    D[Business processing functions]
    E[Result / Events / Persisted data]
    A --> B --> C --> D --> E
~~~

For an API creating or updating a delivery estimate, a decoder can distinguish **absent key**, **`null`**, and **non-negative integer**:

~~~typescript
type DecodeResult<T> =
  | { ok: true; value: T }
  | { ok: false; error: string };

function decodeDeliveryDays(input: unknown): DecodeResult<DeliveryEstimate> {
  if (typeof input !== "object" || input === null ||
      Array.isArray(input)) {
    return { ok: false, error: "Payload phải là object" };
  }

  const obj = input as Record<string, unknown>;
  const hasField = Object.prototype.hasOwnProperty.call(
    obj, "deliveryDays"
  );

  if (!hasField) {
    return { ok: true, value: { kind: "missing" } };
  }

  const raw = obj["deliveryDays"];
  if (raw === null) {
    // Under this example's contract, null means not applicable.
    return { ok: true, value: { kind: "notApplicable" } };
  }
  if (typeof raw === "number" &&
      Number.isSafeInteger(raw) && raw >= 0) {
    return { ok: true, value: { kind: "known", value: raw } };
  }

  return { ok: false, error: "deliveryDays phải là số nguyên >= 0 hoặc null" };
}
~~~

Sample inputs:

~~~typescript
decodeDeliveryDays({});                    // { ok: true, value: { kind: "missing" } }
decodeDeliveryDays({ deliveryDays: null }); // { ok: true, value: { kind: "notApplicable" } }
decodeDeliveryDays({ deliveryDays: 0 });    // { ok: true, value: { kind: "known", value: 0 } }
decodeDeliveryDays({ deliveryDays: "" });   // { ok: false, error: ... }
~~~

In this example, `unknown` is not inferred from a mistyped string or number. **Invalid input is an error**, not "unknown." Only after the service confirms physical delivery applies while the carrier has not yet provided an estimate does **business processing** construct:

~~~typescript
const awaitingCarrier: DeliveryEstimate = {
  kind: "unknown",
  reason: "pending"
};
~~~

If the API allows clients to send an `unknown` state directly, define a dedicated schema for that union and validate every branch. The decoder above illustrates a small three-case input contract.

## 7. Defaults Are a Business Decision

Suppose a system reminds customers to review an order after `reminderDays` days. The default is `3`, while `0` means **wait zero days**, and `null` means **disable reminders**.

Both `||` and `??` must be avoided to preserve all three meanings:

~~~typescript
type ReminderPolicy =
  | { kind: "disabled" }
  | { kind: "enabled"; days: number; origin: "user" | "default" };

function decodeReminderPolicy(
  input: Record<string, unknown>
): DecodeResult<ReminderPolicy> {
  const present = Object.prototype.hasOwnProperty.call(
    input, "reminderDays"
  );

  if (!present) {
    return {
      ok: true,
      value: { kind: "enabled", days: 3, origin: "default" }
    };
  }

  const days = input["reminderDays"];
  if (days === null) {
    return { ok: true, value: { kind: "disabled" } };
  }
  if (typeof days === "number" &&
      Number.isSafeInteger(days) && days >= 0 && days <= 30) {
    return {
      ok: true,
      value: { kind: "enabled", days, origin: "user" }
    };
  }
  return { ok: false, error: "reminderDays không hợp lệ" };
}
~~~

In this **CREATE** contract:

- Missing `reminderDays`: apply default `3`, record `origin: "default"`.
- `reminderDays: 0`: preserve `0`, record `origin: "user"`.
- `reminderDays: null`: reminders disabled.
- Wrong type or out-of-range value: reject.

If `3` was entered by the user, its **provenance differs** from a system-generated `3`. Storing `origin` helps explain decisions, support auditing, or change policies later.

Also decide clearly **when defaults apply**:

- **At creation time:** the system persists the default as official state; later default configuration changes do not retroactively alter older records.
- **At read time:** the system stores raw data as missing and derives the value during queries; if default policy changes, read results may change too.
- **At task execution time:** a processing step uses a temporary default without writing it back to the source. This suits display preferences better than financial decisions or auditable business actions.

No single option is always right. For important data, record the rule version or default origin if results must be reproducible later.

## 8. PATCH: Modeling Update Intent

In data representation, **current stored state** and **commands intending to change state** are two different kinds of data.

A stored record might hold `null`, whereas a PATCH request carries three distinct intents: **keep**, **set new value**, **clear value**.

~~~typescript
type Change<T> =
  | { op: "keep" }
  | { op: "set"; value: T }
  | { op: "clear" };

type Profile = Readonly<{
  displayName: string | null;
}>;

function applyDisplayNameChange(
  current: Profile,
  change: Change<string>
): Profile {
  switch (change.op) {
    case "keep":
      return current;
    case "set":
      return { ...current, displayName: change.value };
    case "clear":
      return { ...current, displayName: null };
  }
}
~~~

For example, if the contract specifies that an absent key means keep, `null` means clear, and a non-empty string means set, the HTTP decoding layer can translate input into `Change<string>`. An update function like this only inspects the validated intent and does not care whether `null` came from JSON Merge Patch, a form, or another message format.

Do not confuse **`clear`** with **`unknown`**: clearing data is an **action**; not knowing a value is an **epistemic state**. For fields holding personal data, clearing may also require deleting from storage and replicas, not merely setting `null` in a DTO.

## 9. Databases: `NULL` and Three-Valued Logic

In SQL, ordinary comparisons against `NULL` evaluate to logical **UNKNOWN** rather than `TRUE` or `FALSE`. Thus:

~~~sql
SELECT * FROM orders WHERE delivery_days = NULL;
-- Does not work for finding NULL rows.

SELECT * FROM orders WHERE delivery_days IS NULL;
-- Finds rows with NULL values.

SELECT * FROM orders WHERE delivery_days = 0;
-- Finds rows known to be 0 days.
~~~

In a `WHERE` clause, only rows evaluating to `TRUE` are kept; both `FALSE` and `UNKNOWN` are filtered out. Under `delivery_days <> 3`, `NULL` rows do not automatically count as "not equal to 3."

Aggregation example:

~~~sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(delivery_days) AS known_non_null_rows,
  SUM(CASE WHEN delivery_days IS NULL THEN 1 ELSE 0 END) AS null_rows
FROM orders;
~~~

`COUNT(*)` counts total rows, whereas `COUNT(delivery_days)` counts only **non-NULL** values. `AVG(delivery_days)` also ignores `NULL` when computing averages. Silently replacing `NULL` with `0` skews averages whenever `NULL` means "unknown" or "not applicable."

**SQL `NULL` cannot automatically distinguish "not collected," "pending," and "not applicable."** If all three are stored as `NULL`, information is lost. When needed, store:

~~~sql
CREATE TABLE delivery_estimates (
  order_id BIGINT PRIMARY KEY,
  estimate_state VARCHAR(20) NOT NULL,
  delivery_days INTEGER NULL,
  CHECK (estimate_state IN (
    'unknown', 'not_applicable', 'known'
  )),
  CHECK (
    (estimate_state = 'known' AND
      delivery_days IS NOT NULL AND delivery_days >= 0)
    OR
    (estimate_state <> 'known' AND delivery_days IS NULL)
  )
);
~~~

Here, the wire-level **missing** state is resolved at the API boundary and need not be stored as a state on the persisted record. If business logic needs to store "not yet entered," add a clearly defined state. The schema uses `CHECK` constraints to prevent contradictory pairs like `estimate_state='known'` with `delivery_days=NULL`.

## 10. Analytics Data: Missing Does Not Equal Zero

In a monitoring system, a sensor that has not reported a temperature at 10:00 differs from one reporting **0°C**. Likewise, a campaign without revenue reports yet does not automatically equal **0** revenue.

Choosing how to handle missing data depends on the goal:

| Handling Strategy | When to Consider | Risks to Understand |
| --- | --- | --- |
| Keep missing state and count separately | Measuring data quality, transparent reporting | Calculations must explicitly exclude or interpret them separately. |
| Drop missing rows in a calculation | Only summarizing observed data | Can introduce bias if missingness is non-random. |
| Impute contract-defined defaults | When a default genuinely has business meaning | Easily turns "unknown" into "confidently wrong" if applied broadly. |
| Interpolate or estimate | When statistical models and goals allow | Estimated values must carry provenance/confidence markers. |

Example: a report covers 100 orders, with only 80 having recorded delivery times. The `2.5`-day average across those 80 orders is the **average of orders with observed data**, not automatically the average of all 100 orders. A good report also shows data completeness `80/100 = 80%`.

Filling missing values with `0` may leave sums unchanged in certain cases, yet counts, averages, ratios, distributions, and machine learning models can shift dramatically. Keep an `isImputed`, `source`, or state label field whenever values are synthesized.

## 11. In-Memory Representation: Pairing State with Data Columns

DOP cares not only about understandable contracts, but also about **memory layout, locality, ECS, batch processing, and SIMD**. When processing millions of numeric values, wrapping each tagged value in its own object can introduce pointer indirection and memory overhead. Instead, you can store **a value column** alongside **a state column**:

~~~text
index:         0    1    2    3    4
state:         2    3    1    2    0
value:         0    ?    ?    5    ?

State codes:
0 = missing
1 = notApplicable
2 = known
3 = unknown

Values at positions where state != 2 must not be read as valid data.
~~~

Example using two `TypedArray` buffers:

~~~typescript
const MISSING = 0;
const NOT_APPLICABLE = 1;
const KNOWN = 2;
const UNKNOWN = 3;

type NumberColumn = {
  values: Float64Array;
  state: Uint8Array;
};

function sumKnown(column: NumberColumn): {
  sum: number;
  count: number;
} {
  if (column.values.length !== column.state.length) {
    throw new Error("Độ dài cột không khớp");
  }

  let sum = 0;
  let count = 0;
  for (let i = 0; i < column.values.length; i++) {
    if (column.state[i] === KNOWN) {
      sum += column.values[i];
      count++;
    }
  }
  return { sum, count };
}

const deliveryDays: NumberColumn = {
  values: new Float64Array([0, 0, 0, 5, 0]),
  state: new Uint8Array([
    KNOWN, UNKNOWN, NOT_APPLICABLE, KNOWN, MISSING
  ])
};

console.log(sumKnown(deliveryDays)); // { sum: 5, count: 2 }
~~~

The `0` entries inside `values` for non-`KNOWN` rows are merely padding with no business meaning. **The `state` column governs validity**, so never read `values[i]` directly while ignoring state.

This columnar separation brings several trade-offs:

- **Clear semantics and testability:** state codes follow conventions, and computations process only valid rows.
- **Locality:** numbers sit contiguously in `Float64Array`, supporting batch scans; states also sit contiguously.
- **Overhead:** every row carries extra state metadata and branch checks. If only valid vs. invalid needs tracking, a **validity bitmap** uses less memory than a byte per row.
- **SIMD:** skipping invalid rows may require masks or pre-filtered batches; using a `TypedArray` alone does not automatically generate vectorization/SIMD. Measure on real tasks and platforms.
- **Precision:** `Float64Array` still allows `NaN`, `Infinity`, and floating-point rounding errors; those must be checked per the contract. Do not use `NaN` to represent "missing" if calculation errors can also produce `NaN` and must be distinguished.

### Connection to ECS

In an **Entity Component System**, an entity **without a `Velocity` component** differs from an entity **having `Velocity` with zero components**:

~~~text
Entity A: no Velocity             -> does not participate in velocity update system
Entity B: Velocity = (0, 0)       -> has known velocity of zero
Entity C: Velocity awaiting network -> separate pending state
~~~

Assigning `Velocity=(0,0)` to every entity lacking data can unintentionally alter which entities a system processes. Represent component presence explicitly, then organize **systems to iterate only over matching entities**, or use masked state columns when access optimization is needed.

## 12. Choose Models According to Real Requirements

You do not need to turn every optional field into a four-branch union. Identify **which information must be preserved** and **which actions depend on that information**.

| Requirement | Usually Sufficient Model | Why |
| --- | --- | --- |
| User middle name that may not exist | `string | null` or `Option<string>` | If "none" and "unknown" need not be distinguished. |
| PATCH display name | `keep / set / clear` | Expresses update intent without mixing it with stored state. |
| Delivery estimate awaiting carrier | `known / unknown / notApplicable` | UI and processing require different behaviors. |
| Numeric data across millions of records | Value column + state/bitmap column | Reduces allocations and supports batch processing. |
| Setting with default needing audit trail | Value + origin/rule version | Distinguishes user settings from defaulted outcomes. |
| Telemetry events that may drop packets | Value + collection state + timestamp | Avoids confusing missed samples with `0` readings. |

Useful questions before choosing a representation:

1. Does a **non-existent** field mean the same as an existing field marked **not applicable**?
2. Must **not collected**, **pending**, and **collection failed** be distinguished?
3. Are `0`, `false`, empty string, or empty collection valid values?
4. From **which policy** and **at what time** does a default derive, and must provenance be recorded?
5. Is the data here **stored state**, **unvalidated input**, or **an update command**?
6. During statistics or batch optimization, which rows are allowed into the calculation?
7. What happens if a new state is added in a later version? Can older handlers detect and reject it safely?

## 13. Case Exercises

**Exercise 1 — Credit Limits.** An API returns `creditLimit: 0` for account A, `creditLimit: null` for account B, and omits the key entirely for account C. Can all three be treated as accounts without a credit limit?

**Hint:** You cannot infer that from JSON shape alone. `0` may be an actual zero limit; `null` may mean undetermined or not applicable; an omitted key may mean the API withheld the field. Consult the per-field contract and query context.

**Exercise 2 — Updating Reminders.** Current state enables reminders after 5 days. The system receives `{}`, `{"reminderDays":null}`, and `{"reminderDays":0}` via a PATCH API with convention "missing = keep, null = disable." What are the expected results?

**Answer:** `{}` keeps 5 days; `null` disables reminders; `0` enables reminders with a 0-day delay. The 3-day default rule for **CREATE** must not be reapplied to a PATCH request omitting the field.

**Exercise 3 — Sensor Statistics.** Five temperature readings have states `KNOWN, UNKNOWN, KNOWN, MISSING, KNOWN` and known values `0, 5, 10`. What is the mean temperature of observed samples, and what is the completeness ratio?

**Answer:** `(0 + 5 + 10) / 3 = 5°C`; completeness ratio `3/5 = 60%`. Do not treat the two missing/unknown samples as `0°C`.

**Exercise 4 — ECS.** A movement system iterates over entities having `Velocity`. Why should `Velocity=(0,0)` not be initialized for every entity?

**Hint:** Because "absent component" and "zero-valued component" are often used to define **which subset of entities gets processed**, alongside numeric meaning. Bulk initialization can change behavior and add per-frame work.

## 14. Takeaways

- **Missing**, **null**, **unknown**, and **present with value** must be distinguished whenever they lead to different behavior. **Defaults** are value-selection rules, not proof that raw data was observed.
- **Zero is data**, not automatically "missing." Never use `||` for defaults when `0`, `false`, or `""` can be valid.
- **Inputs, business state, and update commands have distinct contracts.** Validate untrusted data at boundaries, convert to tagged types, and process under explicit rules.
- **SQL `NULL` follows three-valued logic; analytics must account for missing rows explicitly.** Silently filling missing data with zero or defaults can corrupt results.
- **DOP pairs accurate representation with suitable layout:** readable unions in business layers; state columns, bitmaps, and contiguous buffers in batch, ECS, or SIMD layers once performance need is demonstrated.

**Closing Question:** When a data field "has no value," can you state precisely whether it was **not sent**, **not applicable**, **unknown**, **rejected as invalid**, or **replaced with a default by an intentional rule**? If not, your data model is discarding information downstream steps may rely on.
