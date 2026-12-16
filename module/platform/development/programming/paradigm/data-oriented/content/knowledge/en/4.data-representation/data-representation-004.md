# Sealed Types and Representing Multi-Variant Data

In **DATA_ORIENTED_PROGRAMMING**, good data design tells the reader **what forms a value can take**, what information each form holds, and how the program must handle them. When a single business concept has multiple mutually exclusive cases, a **sealed type** (a type with a closed set of variants) is a helpful way to express it. Rather than creating a structure full of optional fields and guessing which states are valid, we explicitly represent each variant and write transformations to handle them.

This lesson belongs to the **Data Representation** chapter, situating sealed types within the broader goals of data-oriented programming: clear data contracts, minimizing mutable state, and separating processing from data. The final section examines memory representation costs, locality, batch processing, ECS, and SIMD as performance demands increase.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Recognize problems with multiple **mutually exclusive variants** and explain why types containing many `null` fields easily create invalid states.
- Explain sealed types as a **sum type** and distinguish them from **product types**, `enum`, or types with optional fields.
- Write a sealed-type model in Kotlin and use `when` to handle all variants exhaustively without an `else` branch hiding omissions.
- Use *discriminated unions* in TypeScript to apply the same idea, while understanding the limits of static type checking on external data.
- Select module boundaries, testing strategies, and data representations suited to the problem and performance requirements.

## 2. The Problem: One Record with Too Many Implicit States

Suppose a system imports a product catalog from CSV. After processing, each row can only fall into **one** of three situations:

1. **Accepted:** has a valid product SKU and quantity.
2. **Rejected:** invalid data, accompanied by a reason to report to the user.
3. **Ignored:** blank row, not counted as an error.

A loosely constrained representation is:

```kotlin
data class RowResultLoose(
    val status: String,
    val sku: String?,
    val quantity: Int?,
    val errorMessage: String?
)
```

That type allows constructing nonsensical or contradictory values:

```kotlin
RowResultLoose("accepted", null, null, "Sai số lượng")
RowResultLoose("rejected", "SKU-01", 3, null)
RowResultLoose("mystery", null, null, null)
```

All cases are valid under **static typing**, yet violate the business contract. Every consumer function has to inspect `status`, guess which fields might be `null`, and decide what to do when encountering an unknown value. If one function forgets to check, bugs can surface far from where the data was created.

A better design lets the data structure itself state that *an accepted row must have `item`; a rejected row must have `reason`; an ignored row does not need to carry those fields*. This reduces the **invalid states representable in the model**, rather than merely renaming fields.

## 3. Mental Model: Product Types and Sum Types

A **product type** combines multiple values that coexist together. For example, `ImportedItem` contains `sku` **and** `quantity`:

```text
ImportedItem = Sku × Quantity
```

A **sum type** allows a value to belong to **one of several variants**:

```text
RowOutcome = Accepted(ImportedItem)
           | Rejected(RejectReason)
           | Ignored
```

If each outcome also carries a line number, we attach `lineNo` to each variant. At processing time, a `RowOutcome` will be `Accepted`, `Rejected`, **or** `Ignored`; never all three simultaneously. Here `|` denotes a choice among data shapes, not a bitwise operator.

In a **sealed hierarchy**, the set of direct subtypes is restricted within the scope defined by the language. The compiler can therefore support **exhaustiveness checking**: verifying whether every allowed data form has been handled. Kotlin provides the `sealed` keyword directly; Java supports `sealed class/interface` with `permits` lists; TypeScript uses *unions* with a *discriminant* field to achieve a similar effect during type checking, even without a `sealed` keyword for unions.

| Modeling Approach | Suitable When | Limitations to Remember |
| --- | --- | --- |
| A `data class` with multiple nullable fields | A few pieces of information can genuinely be absent independently | Easily allows rule-breaking state combinations when fields are actually interdependent |
| `enum` | Only a set of labels or a few simple shared properties are needed | Hard to express cases that require **different data structures** |
| Sealed type / tagged union | There is a finite set of business cases, each carrying its own data | Adding a variant impacts exhaustive handlers; requires data versioning across system boundaries |
| Open interface for plugins | External modules need to register independent implementations | Cannot always enumerate all variants at compile time |

`sealed` does not automatically enforce every domain rule: for instance, `quantity: Int` can still be negative. It only constrains the **shape and field relationships per variant**. Invariants within a variant still require validation or a controlled factory/constructor.

## 4. Kotlin Example: Processing Each CSV Row

We separate **data representation** from **transformation**. The `parseLine` function takes only the strings read from one CSV line, validates them, and returns a `RowOutcome` value. It does not open files, send HTTP requests, or write to a database.

### 4.1. Declaring Variants and Associated Data

The following example uses Kotlin 1.9+ for `data object`:

```kotlin
data class ImportedItem(
    val sku: String,
    val quantity: Int
)

sealed interface RejectReason {
    data object MissingSku : RejectReason
    data class BadQuantity(val rawValue: String) : RejectReason
}

sealed interface RowOutcome {
    val lineNo: Int

    data class Accepted(
        override val lineNo: Int,
        val item: ImportedItem
    ) : RowOutcome

    data class Rejected(
        override val lineNo: Int,
        val reason: RejectReason
    ) : RowOutcome

    data class Ignored(
        override val lineNo: Int
    ) : RowOutcome
}
```

Here:

- Every outcome carries `lineNo` to trace back to the source line.
- `Accepted` holds an `item` valid according to the parser's validation rules.
- `Rejected` carries `reason`, itself a sealed type, making it easy to distinguish a missing SKU from an invalid quantity without searching error-message strings.
- `Ignored` has neither `item` nor `reason`; consumers of this type do not have to handle meaningless fields.

In Kotlin, classes that **directly** inherit from a sealed class/interface must follow the language's same-package and same-module restrictions. Consequently, the set of variants cannot be arbitrarily extended from a dependent module. This is an important characteristic when using sealed types as internal contracts.

### 4.2. Transformation Function: Inputs In, Data Out

We define the rules: if both fields are blank, ignore the line; if SKU is blank, reject; quantity must be a positive integer within the `Int` range. `lineNo` must be greater than or equal to `1` and assigned by the CSV reading layer.

```kotlin
fun parseLine(
    lineNo: Int,
    skuText: String?,
    quantityText: String?
): RowOutcome {
    require(lineNo >= 1) { "lineNo phải >= 1" }

    val sku = skuText?.trim().orEmpty()
    val rawQuantity = quantityText?.trim().orEmpty()

    if (sku.isEmpty() && rawQuantity.isEmpty()) {
        return RowOutcome.Ignored(lineNo)
    }

    if (sku.isEmpty()) {
        return RowOutcome.Rejected(lineNo, RejectReason.MissingSku)
    }

    val quantity = rawQuantity.toIntOrNull()
    if (quantity == null || quantity <= 0) {
        return RowOutcome.Rejected(
            lineNo,
            RejectReason.BadQuantity(rawQuantity)
        )
    }

    return RowOutcome.Accepted(
        lineNo,
        ImportedItem(sku, quantity)
    )
}
```

To understand the output, you only need `lineNo`, `skuText`, and `quantityText`: the function reads no shared state, mutates no inputs, and performs no I/O. `require` checks a precondition that **the calling developer** is responsible for; expected CSV data errors flow through the `Rejected` variant. This distinction separates programming errors from business data errors.

One intentional limitation: because `ImportedItem` has a public constructor, other code can still construct `ImportedItem("", -1)`. In a system requiring invariants on **every** `ImportedItem` instance, control object creation (such as a restricted constructor and validated factory) rather than relying solely on `parseLine`.

### 4.3. Exhaustive Handling with `when`

```kotlin
fun describe(outcome: RowOutcome): String = when (outcome) {
    is RowOutcome.Accepted ->
        "${outcome.lineNo}: nhận ${outcome.item.sku} x ${outcome.item.quantity}"

    is RowOutcome.Rejected -> when (val reason = outcome.reason) {
        RejectReason.MissingSku ->
            "${outcome.lineNo}: lỗi thiếu SKU"
        is RejectReason.BadQuantity ->
            "${outcome.lineNo}: số lượng không hợp lệ '${reason.rawValue}'"
    }

    is RowOutcome.Ignored ->
        "${outcome.lineNo}: bỏ qua dòng trống"
}
```

`describe` is a **transformation from a value to a string**. Because both `when` blocks are used as expressions and **have no `else` branch**, the Kotlin compiler verifies they cover all existing variants. If we later add `RowOutcome.Duplicate`, any handler missing a branch for the new type will fail to compile, forcing us to decide the semantics for the new case.

```kotlin
val outcomes = listOf(
    parseLine(1, "SKU-01", "3"),
    parseLine(2, "  ", "2"),
    parseLine(3, "", "")
)

outcomes.map(::describe).forEach(::println)
```

Expected output:

```text
1: nhận SKU-01 x 3
2: lỗi thiếu SKU
3: bỏ qua dòng trống
```

`println` sits on the **consumer side**; `parseLine` and `describe` themselves do not depend on the console. The exact same data can be rendered to a UI, saved into a report, or returned from an API without modifying the core transformations.

### 4.4. Separating Multi-Row Processing from I/O

A pipeline might look like this:

```mermaid
flowchart LR
    A["Read CSV<br/>I/O"] --> B["Split columns<br/>check CSV syntax"]
    B --> C["parseLine<br/>transform"]
    C --> D{"RowOutcome"}
    D -->|Accepted| E["Aggregate valid items"]
    D -->|Rejected| F["Aggregate errors"]
    D -->|Ignored| G["Count ignored rows"]
    E --> H["Orchestrate output writes<br/>I/O"]
    F --> H
    G --> H
```

Column splitting here assumes a **standards-compliant CSV reader** capable of handling quotes and commas inside fields; `parseLine` only receives already-parsed fields and does not replace a CSV parsing library. By keeping each boundary clear, file-format errors can be tested separately from business-data errors.

## 5. TypeScript: Discriminated Unions Follow the Same Mindset

TypeScript lacks a `sealed` construct identical to Kotlin's. Instead, we declare a **union of object types** sharing a common tag field such as `kind`:

```ts
type Item = Readonly<{ sku: string; quantity: number }>;

type RejectReason =
  | Readonly<{ kind: "missing_sku" }>
  | Readonly<{ kind: "bad_quantity"; rawValue: string }>;

type RowOutcome =
  | Readonly<{
      kind: "accepted";
      lineNo: number;
      item: Item;
    }>
  | Readonly<{
      kind: "rejected";
      lineNo: number;
      reason: RejectReason;
    }>
  | Readonly<{
      kind: "ignored";
      lineNo: number;
    }>;

function assertNever(value: never): never {
  throw new Error(`Unrecognized variant: ${JSON.stringify(value)}`);
}

function classify(outcome: RowOutcome): string {
  switch (outcome.kind) {
    case "accepted":
      return `Nhận ${outcome.item.sku}`;
    case "rejected":
      return `Từ chối dòng ${outcome.lineNo}`;
    case "ignored":
      return `Bỏ qua dòng ${outcome.lineNo}`;
    default:
      return assertNever(outcome);
  }
}
```

Thanks to the `kind` field, TypeScript narrows the type in every branch. After the three valid cases, `outcome` has type `never`; if a new variant is added and `classify` is not updated, calling `assertNever(outcome)` becomes invalid and triggers an error during type checking.

Do not confuse this with a guarantee that network data will always be valid. TypeScript checks types only at development time; **JSON received at runtime** can still contain `kind: "unknown"`, omit `item`, or have `quantity: "abc"`. Untrusted input must pass through a validation/decoding function from `unknown` to `RowOutcome`. Casting with `as RowOutcome` is not validation. Likewise, `Readonly` only restricts property assignment via static types and does not freeze objects at runtime.

## 6. Choosing Variant Boundaries Properly

Seeing a `status` field does not automatically mean you should create a sealed type. The core question is: **does this case change the required data shape or the processing rules?**

### 6.1. When Cases Are Mutually Exclusive

For example, a payment response consists of `Authorized(authorizationId)`, `Declined(reason)`, and `Pending(expectedAt)`. A single record containing `authorizationId?`, `reason?`, and `expectedAt?` easily permits states that are simultaneously authorized and declined. Using a sealed type ensures each variant carries only the fields meaningful to it.

### 6.2. When Properties Are Independent

If an order has an independent **sales channel** (`online`/`in_store`) and **priority level** (`normal`/`urgent`), there is no need to create four variants: `OnlineNormal`, `OnlineUrgent`, `InStoreNormal`, `InStoreUrgent`. Two separate fields describe this better than a Cartesian product of choices. Creating variants for every combination causes **case explosion** and forces every change to touch multiple branches.

### 6.3. When an Open Set of Implementations Is Needed

If an application lets external plugins register new handlers, an open interface is usually a better fit than a closed model. Sealed types shine when the system **needs to know all cases up front** for exhaustive handling; closing the variant set can become an obstacle when the real requirement is extensibility without recompiling.

### 6.4. Distinguishing State Models from State Machines

A sealed type expresses that at a given point a payment can be `Pending`, `Authorized`, or `Declined`; it **does not by itself enforce** which state transitions are permitted. If business rules forbid `Declined → Authorized` or require version checks on updates, you need a **state-transition function** with an explicit contract and a storage mechanism ensuring consistency. Transition outcomes can themselves be modeled as another sum type, such as `TransitionAccepted(newState)` or `TransitionRejected(reason)`.

## 7. System Boundaries, Versioning, and Data Compatibility

A sealed model usually has a closed set of cases **within the current codebase**. Yet data crossing APIs, message queues, or stored for years can arrive from **another version**. Two responsibilities must be separated:

1. **Decode external data:** check schema, discriminant field, types/domains, and version; turn untrusted input into valid domain types or return clear errors.
2. **Process domain data:** after decoding, use sealed types/unions and exhaustiveness checks inside transformations.

An example JSON contract sent over the network might look like:

```json
{
  "schemaVersion": 1,
  "kind": "rejected",
  "lineNo": 2,
  "reason": {
    "kind": "missing_sku"
  }
}
```

When the sender introduces `kind: "duplicate"` in a newer version, older receivers need a **compatibility policy**: reject the payload with a defined error code, route it to a review queue, or map it to an `Unknown` variant if the business logic genuinely permits it. Never add a silent `else` catch-all across all variants and assume the result remains valid.

If an `Unknown(rawKind, rawPayload)` variant exists, that is an **explicit design decision** published in the contract; processing code must handle it deliberately and never treat it as `Accepted`. For persistent data (stored in DBs or event logs), renaming variant tags or changing payload shapes generally requires a versioning and data-migration strategy.

## 8. Contracts and Testing

A sealed type helps organize tests into a **variant matrix**. For the CSV example:

| Input or Scenario | Expected Variant / Result |
| --- | --- |
| SKU `"A"`, quantity `"2"` | `Accepted(lineNo, ImportedItem("A", 2))` |
| Both SKU and quantity empty or whitespace-only | `Ignored` |
| Empty SKU, quantity `"2"` | `Rejected(MissingSku)` |
| SKU `"A"`, quantity `"0"`, `"-1"`, `"2.5"`, or `"abc"` | `Rejected(BadQuantity)` |
| SKU `"A"`, quantity exceeding `Int` limits | `Rejected(BadQuantity)` because `toIntOrNull()` returns `null` |
| Line number `0` or negative | Precondition failure `IllegalArgumentException` from `require` |
| Adding a `Duplicate` variant | `when` expressions not yet handling it must be updated to compile |

Beyond example-based tests, verify these properties:

- Calling `parseLine` with identical inputs returns equal values, does not mutate inputs, and performs no I/O.
- Every `Accepted` outcome produced by `parseLine` has a non-empty `sku` and `quantity > 0`.
- Each outcome belongs to exactly **one** variant and preserves the source line in `lineNo`.
- Given a value of each variant, reporting/display transformations produce output matching the contract.

Compile-time exhaustiveness checking complements testing, but **does not replace** business-logic tests. The compiler confirms a branch exists for `Rejected`; it does not prove the error message or rejection rule inside that branch is correct.

## 9. Connection to Memory Layout, Locality, ECS, and SIMD

The primary advantage of sealed types is **clear contracts and ease of reasoning**. They do not automatically make programs faster. On the JVM, each `data class` instance is typically an object with allocation overhead; a list of multi-variant objects can incur memory, pointer-indirection, and allocation costs. How `when` compiles, branch prediction, and locality also affect runtime performance. Specific characteristics must be measured on the target runtime and real workload.

Suppose there are millions of CSV rows, yet the hottest task is simply summing `quantity` across `Accepted` rows. Two layouts are worth considering:

| Layout | Characteristics | When Worth Considering |
| --- | --- | --- |
| List of `RowOutcome` containing variants | Easy to interpret, traces every line, fits auditing/error logging | Branch-heavy business pipelines, moderate volume, or high audit requirements |
| Separating `Accepted` rows into homogeneous columns or arrays | Sequentially scans selected fields, reduces touching irrelevant data; favorable for batch/SIMD | Hot processing paths with large element counts, after benchmarks show a benefit |

For example, *array of structures* (AoS) stores `[{sku, quantity}, ...]`, whereas *structure of arrays* (SoA) stores `skus[]` and `quantities[]` separately. SoA can cut memory traffic when scanning quantities alone, yet adds conversion overhead, index synchronization, and can make row-level tracing harder. When using `Int32Array` or fixed-width buffers, clarify numeric range bounds; an overflowing conversion can alter business results.

In **ECS** (Entity Component System), components are often stored in homogeneous data groups so systems can scan rapidly; sealed types remain useful for multi-variant **commands, messages, or processing outcomes**, though not necessarily the optimal structure for every hot-loop component. **SIMD** exploits applying identical operations across multiple elements, making it particularly suited to branch-separated batches with favorable memory layout; it does not automatically accelerate a polymorphic list of objects packed with error variants and strings.

The practical decision sequence is: establish contracts and verify correctness → measure throughput, latency, allocations, GC, or cache misses on representative workloads → convert hot paths to batch/columnar layouts only when gains outweigh added complexity. You can keep the **domain API** as sealed types while optimizing the **internal** representation for a specialized step.

## 10. Mistakes to Avoid

- **Keeping meaningless optional fields inside a variant:** e.g., `Accepted(item?, reason?)`. If a field is required specifically for that variant, make it a non-nullable field on that variant.
- **Using `else` everywhere:** broad default branches can mask needed updates when new cases are added. Prefer exhaustive `when` expressions or `assertNever` where every variant must be actively handled.
- **Assuming static types validate external data:** APIs, JSON, databases, or untrusted casts can contain malformed shapes. Decode and validate at boundaries.
- **Confusing sealed types with all business invariants:** `Accepted(quantity = -3)` can still be created if constructors are unguarded. Validate individual fields and cross-field constraints.
- **Turning every independent flag into a subclass:** creates too many combinations and increases maintenance cost. Use variants only when meanings are mutually exclusive and behavior differs.
- **Mixing current state with state-transition rules:** data types express possible states; transition functions and storage layers must enforce state-change rules.
- **Optimizing representation before measuring:** a clear sealed hierarchy can be great for business logic even if not ideal for massive data loops. Measure and optimize locally.

## 11. Applied Exercise

A refund-processing system receives review outcomes from an operations team. Outcomes can be:

- `Approved`: has `refundId` and `amountMinor` (amount in the currency's smallest unit).
- `Rejected`: has a reason code from a finite list.
- `PendingReview`: has a scheduled timestamp for follow-up review.

**Tasks:** (1) write a sealed type or discriminated union for the three variants; (2) write a pure function converting an outcome to a display message while ensuring exhaustive handling; (3) list invariants for `amountMinor` and the scheduled timestamp; (4) explain how to decode JSON from an external service and handle a new unsupported `kind`; (5) propose measurements needed before replacing the current structure with columnar batches.

**Self-Check Hints:** `Approved` should not contain `reason` or `reviewAt`, and `Rejected` should not require `amountMinor`. An unfamiliar `kind` must never silently fall back to `Approved`. Adding `Cancelled` should cause the compiler to flag display/conversion functions needing updates. Monetary calculations must specify numeric bounds, units, rounding policy, and overflow checks.

**Key Takeaway:** Sealed types make the set of valid cases visible directly in the data model. Combined with transformations that have clear inputs and outputs, testing and rule changes become easier to track. Only after confirming correctness do we decide whether that representation should be converted internally into a form optimized for memory, batch processing, or SIMD.
