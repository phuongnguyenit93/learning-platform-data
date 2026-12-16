# Testing Conservation of Counts, Identities, and Totals

> **Chapter:** Testing  
> **Module:** DATA_ORIENTED_PROGRAMMING — a data-centric programming mindset that makes contracts explicit, minimizes unnecessary mutable state, and separates processing from data models. This lesson shows how to use conservation invariants to verify data transformations, SoA layouts, batch processing, ECS, serialization, and loop/SIMD optimizations when applied.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **count conservation**, **identity conservation**, and **total-value conservation**; explain why any single check alone is insufficient.
2. Write audit equations matching the semantics of each transformation: 1-to-1 mapping, filtering, partitioning, deduplication, grouping, splitting, and joining.
3. Distinguish **physical record counts** from **unique business entities/events**, even when inputs contain replays.
4. Preserve stable IDs across layout conversions, sorting, serialization, and ECS slot reuse.
5. Sum money, quantities, and exact quantities using suitable representations; avoid overflow, rounding errors, and mixing incompatible units.
6. Build **reference oracles**, **correctness gates**, assertions, and multi-layer reconciliations in TypeScript.
7. Design small tests with hand-verified outputs, boundary tests, randomized tests, and *metamorphic/property-based tests*.
8. Test batch partitioning, retries, idempotency, transaction boundaries, and partial-processing scenarios.
9. Verify correctness across AoS↔SoA conversions, SIMD, caches, indices, and parallel processing.
10. Catch cases where counts and totals match yet IDs were swapped, duplicated, or amounts moved between records.
11. Identify limits of reconciliations: inconsistent snapshots, late-arriving data, unit conversions, and intentional business transformations.
12. Connect invariants to telemetry, alerting thresholds, and error handling to prevent data loss in production.

## 2. "Conservation" Is a Contract, Not a Rule That Every Output Equals Input

Suppose a pipeline reads 1,000 events and writes results to storage. A naive check:

```ts
if (output.length !== input.length) {
  throw new Error("Record count changed");
}
```

may be valid for a one-to-one `map`. However, it **violates requirements** when the pipeline filters invalid records, deduplicates, groups multiple rows into summaries, or splits one transaction into multiple ledger entries.

You must specify **what the transformation promises to preserve**, over which set, and under which conditions.

### 2.1. Three Invariant Axes

| Axis | Question | Example Bug Caught |
| --- | --- | --- |
| **Count / cardinality** | Where did each input go? How many outputs are valid, rejected, duplicate, or failed? | Dropped records, duplicate processing |
| **Identity** | Which entity/event produced each output? Were IDs altered or reused wrongly? | Wrong user charged, wrong key, duplicates |
| **Value** | Are totals and values per ID, currency, and bucket right? | Lost money, doubled revenue, swapped amounts |

Only when a pipeline satisfies all three invariants do we have evidence of correctness within the contract's scope. Even all three do not check everything: ordering, permissions, timestamps, state transitions, relations, and side effects may need their own invariants.

### 2.2. Example of Two Invisible Bugs When Checking Only Count and Total

Input:

| eventId | amountVnd |
| --- | ---: |
| A | 100 |
| B | 100 |

Buggy output:

| eventId | amountVnd |
| --- | ---: |
| A | 100 |
| A | 100 |

Both arrays have 2 rows and sum to 200 VND, yet **B was dropped and A was duplicated**.

Another bug:

| eventId | Input amountVnd | Output amountVnd |
| --- | ---: | ---: |
| A | 30 | 70 |
| B | 70 | 30 |

Counts, ID sets, and totals all match, yet **values associated with each ID were swapped**. Therefore you must verify per-ID mappings, not only counts, sets, or aggregate checksums.

## 3. Conservation Contract Table by Transformation

Let `I` be the input set/multiset, `O` the output, and `N(X)` the record count in `X` under the defined counting rule.

| Transformation | Count Invariant | Identity Invariant | Value Invariant |
| --- | --- | --- | --- |
| 1-to-1 Map | `N(O)=N(I)` | Per-row ID correspondence; no drops/duplicates | Equal if map does not alter value |
| Sort | `N(O)=N(I)` | Identical multiset of records/IDs | Each ID keeps old value |
| Filter | `N(I)=N(pass)+N(reject)` | Each input classified exactly once | Input total = pass total + reject total if all values valid and same unit |
| Validate | `N(raw)=N(valid)+N(invalid)` | Invalid rows may lack extractable IDs | Sum only over rows with valid money |
| Dedup | `N(rawValid)=N(unique)+N(replay)+N(conflict)` | Unique event IDs in output; explicit conflict policy | Business total uses unique events, not delivery attempts |
| Group by key | `Σ group.count=N(accepted)` | Group key does not replace per-event ID | `Σ group.total=Σ accepted.amount` for same currency/unit |
| Split 1→k | `N(out)=Σ k(input)` | Each child row holds parent/source ID | Sum of child shares = source value per rules |
| Join | Depends on key multiplicity | Join keys valid/unique per contract | Totals can multiply on 1→n joins |
| Serialize/deserialize | Record count unchanged if 1-to-1 protocol | IDs round-trip accurately | Values round-trip per precision policy |
| AoS↔SoA | Active count unchanged | ID↔slot mapping preserved | Columns preserve values per ID and numeric contract |
| ECS spawn/destroy | `N_after=N_before+spawn−destroy` for committed commands | Generations prevent stale handles accessing new entities | Components match the right entity |
| Partition batch | `Σ N(partitions)=N(accepted)` if non-overlapping | Every source ID belongs to exact partition | Sum of all partitions equals accepted total |

**Never pick an equation from code syntax.** Choose it from the business semantics of the transformation.

### 3.1. Multiset Differs from Set

A set records each value at most once; a multiset also preserves **multiplicity**. If `input=[A,A,B]` and `output=[A,B,B]`, both ID sets are `{A,B}`, yet the multisets differ.

For sorting, compare record multisets; for deduplication, define unique/replay rules before comparing. Naively comparing two `Set` objects can hide duplicate bugs.

### 3.2. "Input Count" Must Be Defined

A request contains 1,000 JSON rows, including 10 invalid records and 50 duplicate deliveries:

- **Physical input count:** 1,000 occurrences.
- **Valid physical count:** 990.
- **Unique accepted event count:** potentially 940 if all 50 are valid replays with no conflicts.
- **Logical order count:** may differ from 940 because one order can have multiple events.

Never use one vague variable named `count` for all four quantities when their semantics differ.

## 4. Running Example: Processing VND Order Events

Suppose a system receives a message for each change:

```ts
type OrderEvent = Readonly<{
  eventId: string;
  orderId: string;
  amountVnd: number;
}>;
```

Contract for the example:

- `eventId` is the idempotency key for **one business event**, unique across genuinely distinct events.
- `orderId` identifies an order; one `orderId` may appear in multiple events, so it is not the event deduplication key.
- `amountVnd` is a non-negative VND integer within `Number.isSafeInteger`.
- A message sharing `eventId` with identical payload is a **replay**; must not be recorded twice.
- A message sharing `eventId` with a different `orderId` or `amountVnd` is an **identity conflict** and must error/quarantine.
- A message with missing/invalid fields is **invalid**.
- A batch may contain invalid data; the example allows per-row classification, yet **does not commit** results if business rules demand batch-wide atomicity.
- Total money across accepted events is computed exactly with `bigint`; never sum VND amounts that risk overflowing `number`.
- Accepted results preserve `eventId` and values from the first valid message for that event.

### 4.1. An Illustrative Batch

| Index | eventId | orderId | amountVnd | Outcome |
| ---: | --- | --- | ---: | --- |
| 0 | E-1 | O-10 | 120 | Accepted |
| 1 | E-2 | O-20 | 50 | Accepted |
| 2 | E-1 | O-10 | 120 | Replay |
| 3 | E-3 | O-30 | −5 | Invalid |
| 4 | E-2 | O-20 | 70 | Conflict |
| 5 | E-4 | O-20 | 30 | Accepted |

Equation:

\[
N_{\mathrm{raw}} = N_{\mathrm{accepted}} + N_{\mathrm{replay}}
+ N_{\mathrm{invalid}} + N_{\mathrm{conflict}}
\]

\[
6 = 3 + 1 + 1 + 1
\]

The accepted total is `120 + 50 + 30 = 200 VND`. Do not add replays a second time; do not add invalid rows; do not arbitrarily pick the newer value on conflict rows.

### 4.2. Where Is the "Source of Truth" for Counts and Totals?

During classification, raw input is the source to verify every index was handled exactly once. After classification succeeds, the accepted list is the source for the batch's business total. After storage commit, **the set of committed events** is the source for end-to-end reconciliation, accounting for retries and transaction status.

## 5. Identity Must Stay Stable Across Steps

### 5.1. Identity Differs from Position

```ts
const input = [
  { eventId: "E-1", orderId: "O-1", amountVnd: 50 },
  { eventId: "E-2", orderId: "O-2", amountVnd: 10 }
];

const sorted = [...input].sort(
  (a, b) => a.amountVnd - b.amountVnd
);
```

After sorting, `sorted[0]` is no longer `input[0]`. Hence using array indices as identity breaks associations. Use `eventId` or a stable contracted key.

### 5.2. Distinct ID Layers

- **eventId:** identity of an event; used to deduplicate deliveries.
- **orderId:** identity of an order; multiple events can belong to the same order.
- **sourceIndex:** position of an occurrence in a batch; used only to audit this processing run.
- **storage ID/primary key:** may be an internal ID of the stored row.
- **ECS entity handle:** typically index + generation, not a stable business ID.

Never substitute one type for another merely because both are called "ID".

### 5.3. ID Normalization Is a Contract Change

Should `"E-01"`, `"e-01"`, and `" E-01 "` count as the same identity? Only business rules and ID specifications can answer.

In this example, IDs cannot have leading/trailing whitespace and are case-sensitive. The decoder **does not auto-trim** so it never merges two distinct identifiers without permission.

If a domain requires Unicode normalization or case folding, define the policy and test for collisions before rollout.

## 6. Money and Total Values: Integers, `BigInt`, and Units

A total is "conserved" only when numbers share **the same unit, domain, and rounding rules**.

### 6.1. Why `Number` Is Not Enough for Every Total

```ts
const max = Number.MAX_SAFE_INTEGER;

console.log(max + 1 === max + 2); // true
```

JavaScript `Number` does not represent every large integer accurately. Even when each individual event has a valid `amountVnd`, summing millions of events can exceed the safe integer range.

### 6.2. `BigInt` for Exact Integer Totals

```ts
function sumVnd(
  rows: readonly OrderEvent[]
): bigint {
  let total = 0n;

  for (const row of rows) {
    if (
      !Number.isSafeInteger(row.amountVnd) ||
      row.amountVnd < 0
    ) {
      throw new RangeError("Invalid amountVnd");
    }

    total += BigInt(row.amountVnd);
  }

  return total;
}
```

This function converts each **validated integer** to `bigint` before adding. If the source value was already rounded before reaching the decoder, converting to `BigInt` cannot recover lost precision.

### 6.3. `BigInt` and JSON

`JSON.stringify({ total: 100n })` throws under standard semantics unless converted appropriately. To transmit totals over JSON, encode as a decimal string:

```ts
const report = {
  totalVnd: 12345678901234567890n.toString()
};

const json = JSON.stringify(report);
// totalVnd crosses the wire as a decimal string.
```

Decoders should validate the decimal string, bound length, and parse to `BigInt`. Do not cast to `number` if exactness is required.

### 6.4. Never Mix Currencies, Units, and Signs

`100 USD + 100 VND` has no single "total money" without a currency conversion policy. Likewise, `amountVnd` and `amountCents` are on different scales. If orders include refunds/surcharges, totals may go negative and the contract must specify signs, debit/credit columns, and net/gross rules.

In multi-currency code, use `Map<Currency, bigint>` rather than one shared `bigint`, and test exchange conversions and rounding per business rules.

### 6.5. When Should Tolerance Be Used?

For monetary integers, IDs, and counts, the requirement is usually **exact equality**. Never loosen tolerances just to make a test pass.

For `Float32` simulations, SIMD, or physical measurements, you may permit:

\[
|a-b| \le \varepsilon_{\mathrm{abs}}
+ \varepsilon_{\mathrm{rel}} \max(|a|, |b|)
\]

Thresholds must derive from the domain, step count, and requirements—not chosen arbitrarily. Tolerances must never hide a dropped entity or swapped identity.

## 7. Decoding and Classifying Every Occurrence

To test counts accurately, every input element must fall into **exactly one** result group.

### 7.1. Classification Result Types

```ts
type Indexed<T> = Readonly<{
  sourceIndex: number;
  value: T;
}>;

type Issue = Readonly<{
  sourceIndex: number;
  code: "INVALID" | "REPLAY" | "CONFLICT";
  detail: string;
}>;

type Classification = Readonly<{
  inputCount: number;
  accepted: readonly Indexed<OrderEvent>[];
  invalid: readonly Issue[];
  replayed: readonly Issue[];
  conflicts: readonly Issue[];
}>;
```

`sourceIndex` is the occurrence position for auditing the batch; it is **not** a business identity. `Issue` does not necessarily have an `eventId` because invalid inputs may lack IDs.

### 7.2. Decoder from `unknown`

```ts
type ParseResult =
  | { ok: true; value: OrderEvent }
  | { ok: false; reason: string };

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function validId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length >= 1 &&
    value.length <= 64 &&
    value.trim() === value;
}

function decodeEvent(input: unknown): ParseResult {
  if (!isRecord(input)) {
    return { ok: false, reason: "NOT_OBJECT" };
  }

  for (const key of [
    "eventId", "orderId", "amountVnd"
  ] as const) {
    if (!Object.prototype.hasOwnProperty.call(input, key)) {
      return {
        ok: false,
        reason: "MISSING_" + key
      };
    }
  }

  if (!validId(input.eventId)) {
    return { ok: false, reason: "INVALID_eventId" };
  }

  if (!validId(input.orderId)) {
    return { ok: false, reason: "INVALID_orderId" };
  }

  if (
    typeof input.amountVnd !== "number" ||
    !Number.isSafeInteger(input.amountVnd) ||
    input.amountVnd < 0
  ) {
    return { ok: false, reason: "INVALID_amountVnd" };
  }

  return {
    ok: true,
    value: {
      eventId: input.eventId,
      orderId: input.orderId,
      amountVnd: input.amountVnd
    }
  };
}
```

The decoder is designed for objects from a JSON parser or ordinary record sources, not to safely execute JavaScript objects with arbitrary side-effecting getters. In production, enforce payload byte/nesting limits, check object kinds and dangerous properties, and handle parser exceptions. TypeScript type assertions do not replace runtime validation.

### 7.3. Deduplicate by Event, Not by Order

```ts
function sameEvent(
  left: OrderEvent,
  right: OrderEvent
): boolean {
  return left.eventId === right.eventId &&
    left.orderId === right.orderId &&
    left.amountVnd === right.amountVnd;
}

function classifyBatch(
  input: readonly unknown[]
): Classification {
  const accepted: Indexed<OrderEvent>[] = [];
  const invalid: Issue[] = [];
  const replayed: Issue[] = [];
  const conflicts: Issue[] = [];
  const seen = new Map<string, OrderEvent>();

  for (let index = 0; index < input.length; index++) {
    const parsed = decodeEvent(input[index]);

    if (!parsed.ok) {
      invalid.push({
        sourceIndex: index,
        code: "INVALID",
        detail: parsed.reason
      });
      continue;
    }

    const event = parsed.value;
    const previous = seen.get(event.eventId);

    if (previous === undefined) {
      seen.set(event.eventId, event);
      accepted.push({ sourceIndex: index, value: event });
      continue;
    }

    if (sameEvent(previous, event)) {
      replayed.push({
        sourceIndex: index,
        code: "REPLAY",
        detail: "Same eventId and payload"
      });
    } else {
      conflicts.push({
        sourceIndex: index,
        code: "CONFLICT",
        detail: "Same eventId with different payload"
      });
    }
  }

  return {
    inputCount: input.length,
    accepted,
    invalid,
    replayed,
    conflicts
  };
}
```

The policy here picks the **first valid occurrence** as accepted within a batch; later replays do not create new records. If a conflict occurs, the product may require quarantining or rejecting the whole batch rather than committing accepted rows by default.

### 7.4. Example Run

```ts
const inputRows: unknown[] = [
  { eventId: "E-1", orderId: "O-10", amountVnd: 120 },
  { eventId: "E-2", orderId: "O-20", amountVnd: 50 },
  { eventId: "E-1", orderId: "O-10", amountVnd: 120 },
  { eventId: "E-3", orderId: "O-30", amountVnd: -5 },
  { eventId: "E-2", orderId: "O-20", amountVnd: 70 },
  { eventId: "E-4", orderId: "O-20", amountVnd: 30 }
];

const classified = classifyBatch(inputRows);

console.log({
  input: classified.inputCount,
  accepted: classified.accepted.length,
  replayed: classified.replayed.length,
  invalid: classified.invalid.length,
  conflicts: classified.conflicts.length
});
// { input: 6, accepted: 3, replayed: 1,
//   invalid: 1, conflicts: 1 }
```

## 8. Count-Conservation Assertion at the Classification Layer

A stronger assertion than comparing lengths is checking that **every input position appears exactly once** across the groups.

```ts
function assertPartitionComplete(
  result: Classification
): void {
  const indices = [
    ...result.accepted.map((item) => item.sourceIndex),
    ...result.invalid.map((item) => item.sourceIndex),
    ...result.replayed.map((item) => item.sourceIndex),
    ...result.conflicts.map((item) => item.sourceIndex)
  ];

  if (indices.length !== result.inputCount) {
    throw new Error("Count conservation failed");
  }

  const visited = new Set<number>();

  for (const index of indices) {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= result.inputCount ||
      visited.has(index)
    ) {
      throw new Error("Missing, duplicate or invalid index");
    }
    visited.add(index);
  }

  if (visited.size !== result.inputCount) {
    throw new Error("Input index not accounted for");
  }
}
```

`indices.length === inputCount` together with checking every index is valid and unique proves every position from `0` to `inputCount−1` was classified exactly once.

### 8.1. Why Check Indices Too?

Suppose an implementation accidentally classifies index 4 twice and skips index 5. The sum of group lengths could still be 6. Checking the `Set` of `sourceIndex` catches the bug.

### 8.2. The Contract Forbids Overlap

The count equation holds only if `accepted`, `invalid`, `replayed`, and `conflicts` are **mutually exclusive and cover all inputs**.

If a message both violates schema and repeats an ID, this example classifies it into `invalid` first. Another system may record multiple diagnostics per row, in which case the **diagnostic count** is not a partition count and must not be summed as mutually exclusive buckets.

### 8.3. Checking Accepted `eventId` Uniqueness

```ts
function assertUniqueAcceptedIds(
  accepted: readonly Indexed<OrderEvent>[]
): void {
  const ids = new Set<string>();

  for (const entry of accepted) {
    const id = entry.value.eventId;

    if (ids.has(id)) {
      throw new Error("Duplicate accepted eventId: " + id);
    }
    ids.add(id);
  }
}
```

`orderId` can repeat because one order has multiple events. Placing a unique constraint on the wrong field is a business bug, not merely a test bug.

## 9. Testing 1-to-1 Transformations: Counts, IDs, and Per-ID Values

When a transformation only changes **layout** or builds new records without altering business data, compare every event.

### 9.1. Order-Independent Assertion Function

```ts
function assertSameEvents(
  input: readonly OrderEvent[],
  output: readonly OrderEvent[]
): void {
  if (input.length !== output.length) {
    throw new Error("Record count changed");
  }

  const byId = new Map<string, OrderEvent>();

  for (const record of input) {
    if (byId.has(record.eventId)) {
      throw new Error("Input has duplicate eventId");
    }
    byId.set(record.eventId, record);
  }

  const seenOutput = new Set<string>();

  for (const record of output) {
    if (seenOutput.has(record.eventId)) {
      throw new Error("Output duplicated eventId");
    }
    seenOutput.add(record.eventId);

    const before = byId.get(record.eventId);

    if (before === undefined) {
      throw new Error("Output contains unknown ID");
    }

    if (
      before.orderId !== record.orderId ||
      before.amountVnd !== record.amountVnd
    ) {
      throw new Error(
        "Value changed for eventId " + record.eventId
      );
    }
  }

  if (seenOutput.size !== byId.size) {
    throw new Error("Missing output event");
  }
}
```

This function checks:

- Cardinality.
- No duplicate IDs in input or output.
- No uncontracted new IDs.
- Each ID keeps the same `orderId` and `amountVnd`.
- Does not require preserving array order.

If a transformation is allowed to change a field, replace that check with the appropriate invariant; never drop identity checks altogether.

### 9.2. Checking Totals Is an Additional Layer

```ts
const acceptedEvents = classified.accepted.map(
  (entry) => entry.value
);

assertPartitionComplete(classified);
assertUniqueAcceptedIds(classified.accepted);

const totalVnd = sumVnd(acceptedEvents);

if (totalVnd !== 200n) {
  throw new Error("Total VND mismatch");
}
```

In this example there is still one conflict. The code above only **reconciles classification results in memory**, not yet deciding whether partial results may be committed. A production pipeline might block committing whenever `conflicts.length > 0` or invalid rows exist, depending on contract.

### 9.3. Count + Total Does Not Prove Identity

Two records can swap amounts without changing the total. Thus `assertSameEvents` verifies **per-ID values**; totals add an aggregate view useful for dashboards and reconciliation.

## 10. Group By: Group Count Shrinks, Yet Totals Must Reconcile

A pipeline sums VND by `orderId`. Because multiple events can belong to one order, the group count can be smaller than the event count.

### 10.1. Two Audit Equations

For validated, deduplicated accepted events:

\[
\sum_{g \in G} g.\mathrm{count}=N_{\mathrm{accepted}}
\]

\[
\sum_{g \in G}g.\mathrm{totalVnd}
=\sum_{e \in E_{\mathrm{accepted}}}e.\mathrm{amountVnd}
\]

If each event belongs to exactly one group, each `eventId` must appear exactly once in the groups' provenance set.

### 10.2. Grouping Code Recording Provenance

```ts
type OrderGroup = Readonly<{
  orderId: string;
  count: number;
  totalVnd: bigint;
  eventIds: readonly string[];
}>;

function groupByOrder(
  rows: readonly OrderEvent[]
): OrderGroup[] {
  const groups = new Map<string, {
    count: number;
    totalVnd: bigint;
    eventIds: string[];
  }>();

  for (const row of rows) {
    const current = groups.get(row.orderId);

    if (current === undefined) {
      groups.set(row.orderId, {
        count: 1,
        totalVnd: BigInt(row.amountVnd),
        eventIds: [row.eventId]
      });
    } else {
      current.count += 1;
      current.totalVnd += BigInt(row.amountVnd);
      current.eventIds.push(row.eventId);
    }
  }

  return [...groups.entries()].map(([orderId, g]) => ({
    orderId,
    count: g.count,
    totalVnd: g.totalVnd,
    eventIds: [...g.eventIds]
  }));
}
```

This function assumes valid inputs with unique event IDs. It does not perform deduplication itself: if input contains replays, grouping will double-count them. Enforce the precondition via decoders/pipelines or check at the boundary.

### 10.3. Auditing Each Group and the Whole Batch

```ts
function assertGroupsMatch(
  source: readonly OrderEvent[],
  groups: readonly OrderGroup[]
): void {
  const byId = new Map<string, OrderEvent>();

  for (const item of source) {
    if (byId.has(item.eventId)) {
      throw new Error("Source contains duplicate eventId");
    }
    byId.set(item.eventId, item);
  }

  const groupKeys = new Set<string>();
  const visited = new Set<string>();
  let totalCount = 0;
  let totalVnd = 0n;

  for (const group of groups) {
    if (groupKeys.has(group.orderId)) {
      throw new Error("Duplicate order group");
    }
    groupKeys.add(group.orderId);

    if (group.count !== group.eventIds.length) {
      throw new Error("Group count mismatch");
    }

    let expectedGroupTotal = 0n;

    for (const id of group.eventIds) {
      if (visited.has(id)) {
        throw new Error("Event belongs to multiple groups");
      }
      visited.add(id);

      const event = byId.get(id);

      if (event === undefined ||
          event.orderId !== group.orderId) {
        throw new Error("Invalid group provenance");
      }
      expectedGroupTotal += BigInt(event.amountVnd);
    }

    if (expectedGroupTotal !== group.totalVnd) {
      throw new Error("Wrong total for group");
    }

    totalCount += group.count;
    totalVnd += group.totalVnd;
  }

  if (
    totalCount !== source.length ||
    visited.size !== byId.size ||
    totalVnd !== sumVnd(source)
  ) {
    throw new Error("Group conservation failed");
  }
}
```

This is a useful oracle on small fixtures. In very large systems, retaining every `eventIds` list inside every group creates memory pressure; production can use unique constraints, durable event logs, per-group counters, and sampled audits to save resources. Checksums or hashes only help spot differences; they do not replace per-ID proof.

## 11. Filtering and Invalid Data: Sum Only Meaningful Values

### 11.1. An Invalid Input May Have No Amount to Sum

If a row has `amountVnd="unknown"`, "sum of raw input amounts" is undefined under the domain contract. Do not force:

\[
\sum raw.amount = \sum valid.amount + \sum invalid.amount
\]

when the invalid side has no valid amount.

Instead:

- Reconcile **every occurrence** via `sourceIndex` partitioning.
- Reconcile **money amounts** over validated rows.
- Keep error receipts to account for rejected data.
- If a pre-validation total is needed, take it from an upstream source with its own contract rather than coercing bad strings to 0.

### 11.2. Filtering Must Not Make Errors Vanish

```ts
const quietlyFiltered = inputRows.filter(
  (raw) => decodeEvent(raw).ok
);
```

This can suffice for trivial scripts, yet gives no reason or coordinate for dropped rows. In pipelines needing auditability, use a classification result with `invalid` and `sourceIndex`, log sanitized metadata, or store in quarantine with a retention policy.

### 11.3. Each Faulty Row Belongs to Only One Partition Bucket

A row can simultaneously violate schema and repeat an ID. In our example, the decoder runs first so it lands in `invalid`, not `replayed`. If a system records multiple diagnostics per row, the **diagnostic count** can exceed the faulty row count; do not sum diagnostic counts as a partition.

### 11.4. Atomic and Partial Batches Differ

- **Atomic:** if one row fails, the entire batch is not committed; classification only helps diagnose the cause.
- **Partial:** commit accepted rows individually, keeping receipts for invalid/conflict rows and retry outcomes. Then `accepted.length` and `committed.length` can differ.

Never treat in-memory `accepted` as proof of successful storage writes.

## 12. Splitting One Value into Multiple Rows: Total Preserved, Count Changes

If an amount of 100 smallest currency units is split among three recipients, the output needs three rows, not one.

### 12.1. Allocating Remainders Without Losing Money

Given non-negative integer source `A` and `k` recipients:

\[
A=\sum_{i=1}^{k} allocation_i
\]

Let `q=floor(A/k)` and `r=A mod k`. Allocate `q+1` to the first `r` recipients in published order, and `q` to the rest. The result does not depend on floating-point rounding.

### 12.2. TypeScript with `BigInt`

```ts
type Allocation = Readonly<{
  parentEventId: string;
  recipientId: string;
  amountMinor: bigint;
}>;

function allocateEvenly(
  parentEventId: string,
  amountMinor: bigint,
  recipientIds: readonly string[]
): Allocation[] {
  if (
    !validId(parentEventId) ||
    amountMinor < 0n ||
    recipientIds.length === 0 ||
    !recipientIds.every(validId) ||
    new Set(recipientIds).size !== recipientIds.length
  ) {
    throw new RangeError("Invalid allocation input");
  }

  const k = BigInt(recipientIds.length);
  const base = amountMinor / k;
  const remainder = amountMinor % k;

  return recipientIds.map((recipientId, index) => ({
    parentEventId,
    recipientId,
    amountMinor: base +
      (BigInt(index) < remainder ? 1n : 0n)
  }));
}
```

```ts
const allocations = allocateEvenly(
  "E-100",
  100n,
  ["R-A", "R-B", "R-C"]
);

const amounts = allocations.map((a) => a.amountMinor);
// [34n, 33n, 33n]

const total = allocations.reduce(
  (sum, row) => sum + row.amountMinor,
  0n
);

if (total !== 100n) {
  throw new Error("Allocation lost money");
}
```

Also verify:

- Each recipient ID is unique if required by contract.
- Each output keeps `parentEventId` for lineage back to the source.
- Output count equals validated recipient count.
- Each share is non-negative.
- Exact sum holds.
- Remainder assignment is deterministic and unchanged across retries.

### 12.3. Two-Sided Ledgers Have a Different Invariant

A transfer can create negative debits and positive credits. In double-entry bookkeeping, a common invariant is:

\[
\sum_{\mathrm{entries}} signedAmount=0
\]

Never confuse a **net signed total** of 0 with a non-zero **gross transferred amount**. A sound test states explicitly which total must be conserved.

## 13. Join: Fan-Out Can Multiply Counts and Totals

Suppose an order has value 100 VND and two tags.

**Orders**

| orderId | amountVnd |
| --- | ---: |
| O-1 | 100 |

**Tags**

| orderId | tag |
| --- | --- |
| O-1 | priority |
| O-1 | campaign |

An inner join produces two rows each having `amountVnd=100`. Post-join `SUM(amountVnd)` can become 200 even though the order is only 100.

### 13.1. Cardinality Formula

If `m(k)` is the number of right-side rows matching key `k`:

\[
N_{\mathrm{innerJoin}}=\sum_{\mathrm{leftRow}\ l} m(l.key)
\]

Thus output count need not equal left count. If a join is meant to be 1-to-1, test uniqueness of the right-side key and foreign-key constraints.

### 13.2. SQL Avoiding Amount Multiplication When Only Checking Tag Presence

```sql
SELECT COALESCE(SUM(o.amount_vnd), 0) AS total_vnd
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_tags AS t
    WHERE t.order_id = o.order_id
      AND t.tag = 'campaign'
);
```

Semijoin/`EXISTS` keeps each order once when only tag existence is needed. Never use `SUM(DISTINCT amount_vnd)` as a workaround: two distinct orders with the same amount would collapse into one.

### 13.3. Test Relationships Before Aggregating

- Test for orphan records and invalid foreign keys.
- Test domain multiplicity (1-to-1, 1-to-n, n-to-m).
- Ensure every output carries provenance linking to its source.
- If totaling by order, aggregate before joining or identify distinct order IDs properly.
- Never apply a monetary tolerance to hide row multiplication bugs.

## 14. SoA: Every Column Must Follow the Right ID and Active Count

AoS stores one object/event; SoA stores each field in separate arrays. Changing layout must never corrupt ID→value mappings.

### 14.1. Column Types

```ts
type EventColumns = Readonly<{
  eventIds: readonly string[];
  orderIds: readonly string[];
  amountsVnd: Float64Array;
  count: number;
}>;

function toColumns(
  rows: readonly OrderEvent[]
): EventColumns {
  const eventIds: string[] = [];
  const orderIds: string[] = [];
  const amountsVnd = new Float64Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];

    if (
      !Number.isSafeInteger(row.amountVnd) ||
      row.amountVnd < 0
    ) {
      throw new RangeError("Invalid amount");
    }

    eventIds.push(row.eventId);
    orderIds.push(row.orderId);
    amountsVnd[i] = row.amountVnd;
  }

  return {
    eventIds,
    orderIds,
    amountsVnd,
    count: rows.length
  };
}
```

Every integer within `Number.isSafeInteger` is represented exactly in `Float64`. Switching to `Float32Array` can round large integers; for money, verify the numeric contract.

### 14.2. Decoder Back to AoS

```ts
function fromColumns(
  data: EventColumns
): OrderEvent[] {
  if (
    !Number.isSafeInteger(data.count) ||
    data.count < 0 ||
    data.count > data.eventIds.length ||
    data.count > data.orderIds.length ||
    data.count > data.amountsVnd.length
  ) {
    throw new RangeError("Invalid active count");
  }

  const rows: OrderEvent[] = [];

  for (let i = 0; i < data.count; i++) {
    rows.push({
      eventId: data.eventIds[i],
      orderId: data.orderIds[i],
      amountVnd: data.amountsVnd[i]
    });
  }

  return rows;
}
```

### 14.3. Round-Trip Checks Mappings Too

```ts
const examples: OrderEvent[] = [
  { eventId: "E-1", orderId: "O-1", amountVnd: 120 },
  { eventId: "E-2", orderId: "O-2", amountVnd: 40 }
];

assertSameEvents(
  examples,
  fromColumns(toColumns(examples))
);
```

Sorting `amountsVnd` alone without applying the same permutation to `eventIds` and `orderIds` leaves total and count intact while attaching amounts to the wrong events. `assertSameEvents` catches the defect.

### 14.4. Capacity Differs from Active Element Count

A store with capacity 10,000 and active count 6,000 must serialize/aggregate only 6,000 rows. Scanning full capacity can read padding or deleted slots. Ensure:

- `0 <= count <= capacity` across all columns.
- Columns maintain consistent row/position mappings.
- Delete/swap-remove updates IDs and all component columns.
- Raw indices are never used as stable identities.
- No stale views are kept when buffers grow or are reused.

## 15. ECS: Entity Count Changes by Committed Spawn/Destroy Commands

In ECS, there are multiple kinds of counts:

- Total live entities.
- Entities with `Position`.
- Entities with both `Position` and `Velocity`.
- Total component instances.
- Rows in an archetype.
- Slots in a free list.
- Total entities ever spawned.

Never compare these quantities as if they were the same thing.

### 15.1. Spawn/Destroy Invariant

\[
N_{\mathrm{after}}
= N_{\mathrm{before}}
+ N_{\mathrm{spawnCommitted}}
- N_{\mathrm{destroyCommitted}}
\]

If a destroy repeats or a spawn is rejected, count only **succeeded** commands. Queued uncommitted commands must not be pre-counted in the live entity count.

### 15.2. Index + Generation Handles

```text
T1: entity A = (index=12, generation=4)
T2: destroy A, clean up components
T3: slot 12 enters free list
T4: entity B = (index=12, generation=5)

Old handle A is invalid for B.
```

Tests:

1. Spawn A and write components.
2. Destroy A, check count drops accurately.
3. Spawn B, which may reuse A's slot.
4. B's generation must differ from A's.
5. Handle A must not read B's components.
6. B must not inherit A's values/components.
7. Per-component counts match entity membership.

### 15.3. Archetype Migration Does Not Spawn a New Entity

If adding a component moves an entity from archetype A to B:

\[
N_A'=N_A-1,\quad N_B'=N_B+1
\]

Total entities stay constant. Each ID and all retained components must travel with the entity. This is a critical identity test for storage using swap-remove.

### 15.4. Deferred Commands

When ECS applies structural commands at end-of-frame:

- Test counts before and after commit separately.
- Verify command application order.
- Define handling for spawn followed by destroy in the same frame.
- Never apply commands twice on retry/replay.
- Block stale handles after slot recycling.

## 16. Serialization: Round-Trip Under the Domain Contract

An encode/decode pair must be tested not only for record counts, but also IDs, values, versions, and numeric domains.

```ts
function encodeEventsJson(
  rows: readonly OrderEvent[]
): string {
  return JSON.stringify({
    schemaVersion: 1,
    rows
  });
}

function decodeEventsJson(
  encoded: string
): OrderEvent[] {
  const parsed: unknown = JSON.parse(encoded);

  if (
    !isRecord(parsed) ||
    parsed.schemaVersion !== 1 ||
    !Array.isArray(parsed.rows)
  ) {
    throw new Error("Invalid or unsupported envelope");
  }

  return parsed.rows.map((raw, index) => {
    const result = decodeEvent(raw);

    if (!result.ok) {
      throw new Error(
        "Invalid row " + index + ": " + result.reason
      );
    }

    return result.value;
  });
}
```

```ts
const original: OrderEvent[] = [
  { eventId: "E-1", orderId: "O-1", amountVnd: 10 },
  { eventId: "E-2", orderId: "O-1", amountVnd: 20 }
];

assertSameEvents(
  original,
  decodeEventsJson(encodeEventsJson(original))
);
```

### 16.1. Failure Cases to Include

- Unknown schema version.
- Missing/null/invalid ID.
- Amount not a safe integer.
- Duplicate event ID.
- Unicode normalization altering IDs.
- Binary protocol short reads or wrong length prefixes.
- Decoder ignoring trailing records/bytes against contract.
- Sorting/reordering when the protocol requires preserving order.
- Numeric narrowing `Float64→Float32` corrupting money.

### 16.2. `BigInt` Needs Its Own Wire Representation

If amounts become `bigint` in the domain, `JSON.stringify` does not serialize `BigInt` by default. Define decimal strings and a decoder enforcing length, range, and format limits rather than losing precision by casting to `number`.

### 16.3. Schema Evolution Can Change Value Meaning

Renaming `amountVnd` to a field with a new scale/currency must never blindly compare raw numbers. Normalize to the same **business unit** before reconciling; if conversion rounds, define explicit rounding and residual rules.

## 17. Batches and Partitions: Verify No Drops or Duplicates When Splitting

A large batch can be split into chunks for sequential or parallel processing. Valid splitting must cover all input **positions** without repeating any position.

### 17.1. Size-Based Partitioning Function

```ts
function partitionBySize<T>(
  input: readonly T[],
  size: number
): T[][] {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError("Invalid batch size");
  }

  const batches: T[][] = [];

  for (let i = 0; i < input.length; i += size) {
    batches.push(input.slice(i, i + size));
  }

  return batches;
}
```

If inputs already have unique `eventId`, we can check:

```ts
function assertPartitionedEvents(
  input: readonly OrderEvent[],
  batches: readonly (readonly OrderEvent[])[]
): void {
  const flattened = batches.flat();
  assertSameEvents(input, flattened);

  const total = batches.reduce(
    (sum, batch) => sum + sumVnd(batch),
    0n
  );

  if (total !== sumVnd(input)) {
    throw new Error("Partition amount mismatch");
  }
}
```

For raw inputs with duplicate deliveries, do not use `assertSameEvents` because it requires unique `eventId`. Compare occurrence IDs/source indices or occurrence multisets prior to deduplication.

### 17.2. Batch Size Must Not Alter Business Totals

Run the same logical events with sizes 1, 3, 8, 16, 1,000 and merge results:

- Accepted ID sets/multisets must match.
- Every ID has the same value.
- Exact totals match.
- All trailing (*tail*) elements are processed.
- On error, receipts reflect the right rows and statuses.

If deduplicating independently per batch, two batches containing the same `eventId` could both accept it. **Local dedup does not replace global idempotency.**

### 17.3. Input Count Does Not Equal Commit Count

A system may receive 1,000 deliveries yet commit only 940 unique events, alongside 50 replays and 10 invalid rows. Audit equations must account for all defined categories rather than simply asserting `received.length===stored.length`.

## 18. Retries, Transactions, and Duplicate-Free Persistence

Lifecycle of an event:

```text
RECEIVED → VALIDATED → CLASSIFIED
        → PERSIST_ATTEMPTED → COMMITTED → ACKED
```

Never count `validated` as `committed`. A worker can commit successfully and crash before ACK; broker redelivery is normal under at-least-once delivery.

### 18.1. Global Idempotency Key

An illustrative PostgreSQL table:

```sql
CREATE TABLE processed_order_events (
    event_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    amount_vnd BIGINT NOT NULL
        CHECK (amount_vnd >= 0)
);
```

```sql
INSERT INTO processed_order_events (
    event_id, order_id, amount_vnd
)
VALUES ($1, $2, $3)
ON CONFLICT (event_id) DO NOTHING
RETURNING event_id;
```

- Returns a row: new insert succeeded within the transaction; commit before ACK.
- Returns empty: read existing row and compare payload; identical means replay, different means conflict.
- A unique constraint is needed to block races between two workers.
- Other side effects (event publishing, external APIs) require their own idempotency/outbox mechanisms.

### 18.2. Check-Then-Insert Has a Race

```text
Worker A: SELECT E-1 not found
Worker B: SELECT E-1 not found
Worker A: INSERT E-1
Worker B: INSERT E-1
```

An in-process `Set` or separate `SELECT` then `INSERT` does not guarantee uniqueness under concurrency. Database constraints and transaction semantics must serve as the final guard, or an equivalent distributed mechanism must be used.

### 18.3. At-Least-Once Delivery Differs from Exactly-Once Effect

Separate metrics:

- `receivedAttempts`: number of message deliveries.
- `validAttempts`: number of valid parses.
- `uniqueCommittedEvents`: number of unique committed business events.
- `replayAttempts`: deliveries with matching payload.
- `identityConflicts`: same ID, different payload.
- `rejectedAttempts`: schema/contract errors.
- `retryPending`: no final outcome yet.

Never require received attempts to equal committed unique events when retries or invalid messages exist.

### 18.4. Atomic Batches vs. Partial Batches

**Atomic:** a single error may roll back the entire transaction. **Partial:** each row receives a receipt (`COMMITTED`, `REPLAY`, `INVALID`, `CONFLICT`, or `FAILED_RETRYABLE`). Reconcile against settled receipts, not an in-memory `accepted` array.

## 19. Snapshots, Offsets, and Time Windows

Two systems can disagree on counts/totals simply because they are reading **two different data points in time**.

### 19.1. Consistent Checkpoints

If the source has received up to offset 1,100 while the sink has committed up to 1,097, comparing "current" totals cannot prove three events were lost.

Record:

- Batch ID, transaction ID, or offset range.
- Event-time window and timezone.
- Watermark/commit frontier.
- Data revision or snapshot.
- Applied corrections/refunds/deletes.

### 19.2. Event Time Differs from Processing Time

An event occurring at 11:59 that arrives at 12:03 can contribute to the 11:00 bucket. Aggregation contracts must specify:

- Window bounds.
- Late arrival allowance.
- When a bucket is considered final.
- Whether reopen/retract/compensate is allowed.
- Whether pre-cutoff and post-cutoff totals can legitimately differ.

### 19.3. Refunds and Corrections

If the domain supports refund records, totals can decrease. Then:

\[
T_{\mathrm{after}} =
T_{\mathrm{before}}+
\sum_{\mathrm{committed\ signed\ movements}}
\]

Do not assume aggregates are monotonically non-decreasing. Compare conservation outcomes against **published domain transitions**.

### 19.4. Read Counts and Totals from the Same Snapshot

If one query measures count and later measures total while writes continue, the two numbers may not represent a single consistent state. Use snapshot isolation, revisions, or barriers so reconciliations are meaningful.

## 20. TypeScript Unit Tests with Node.js

The following examples use `node:test` and `node:assert/strict`, assuming the types/functions above are declared or imported in the same test module. Configure TypeScript execution as appropriate for your environment.

### 20.1. Classification Accounts for All Six Occurrences

```ts
import test from "node:test";
import assert from "node:assert/strict";

test("classification accounts for every source index", () => {
  const result = classifyBatch([
    { eventId: "E-1", orderId: "O-1", amountVnd: 120 },
    { eventId: "E-2", orderId: "O-2", amountVnd: 50 },
    { eventId: "E-1", orderId: "O-1", amountVnd: 120 },
    { eventId: "E-3", orderId: "O-3", amountVnd: -5 },
    { eventId: "E-2", orderId: "O-2", amountVnd: 70 },
    { eventId: "E-4", orderId: "O-2", amountVnd: 30 }
  ]);

  assert.equal(result.inputCount, 6);
  assert.equal(result.accepted.length, 3);
  assert.equal(result.invalid.length, 1);
  assert.equal(result.replayed.length, 1);
  assert.equal(result.conflicts.length, 1);

  assert.doesNotThrow(() => assertPartitionComplete(result));
  assert.doesNotThrow(
    () => assertUniqueAcceptedIds(result.accepted)
  );

  const values = result.accepted.map((x) => x.value);
  assert.equal(sumVnd(values), 200n);
});
```

### 20.2. One Order Having Multiple Events

```ts
test("orderId is not a deduplication key", () => {
  const result = classifyBatch([
    { eventId: "E-1", orderId: "O-1", amountVnd: 10 },
    { eventId: "E-2", orderId: "O-1", amountVnd: 20 }
  ]);

  assert.equal(result.accepted.length, 2);
  assert.equal(result.replayed.length, 0);
  assert.equal(
    sumVnd(result.accepted.map((x) => x.value)),
    30n
  );
});
```

### 20.3. Matching Count and Total While an ID Is Duplicated

```ts
test("matching count and sum may hide identity loss", () => {
  const before: OrderEvent[] = [
    { eventId: "A", orderId: "O-1", amountVnd: 100 },
    { eventId: "B", orderId: "O-2", amountVnd: 100 }
  ];

  const broken: OrderEvent[] = [
    { eventId: "A", orderId: "O-1", amountVnd: 100 },
    { eventId: "A", orderId: "O-1", amountVnd: 100 }
  ];

  assert.equal(broken.length, before.length);
  assert.equal(sumVnd(broken), sumVnd(before));
  assert.throws(() => assertSameEvents(before, broken));
});
```

### 20.4. Swapping Values Across IDs

```ts
test("amount must stay associated with eventId", () => {
  const before: OrderEvent[] = [
    { eventId: "A", orderId: "O-1", amountVnd: 30 },
    { eventId: "B", orderId: "O-2", amountVnd: 70 }
  ];
  const broken: OrderEvent[] = [
    { eventId: "A", orderId: "O-1", amountVnd: 70 },
    { eventId: "B", orderId: "O-2", amountVnd: 30 }
  ];

  assert.equal(sumVnd(broken), sumVnd(before));
  assert.throws(() => assertSameEvents(before, broken));
});
```

### 20.5. Empty Array and Large Totals

```ts
test("empty batch and bigint exact total", () => {
  const empty = classifyBatch([]);
  assertPartitionComplete(empty);
  assert.equal(empty.inputCount, 0);
  assert.equal(sumVnd([]), 0n);

  const maximum = Number.MAX_SAFE_INTEGER;
  const rows: OrderEvent[] = [
    { eventId: "E-1", orderId: "O-1", amountVnd: maximum },
    { eventId: "E-2", orderId: "O-2", amountVnd: maximum }
  ];

  assert.equal(sumVnd(rows), 2n * BigInt(maximum));
});
```

### 20.6. Grouping and Splitting

```ts
test("group and split preserve domain totals", () => {
  const events: OrderEvent[] = [
    { eventId: "E-1", orderId: "O-1", amountVnd: 30 },
    { eventId: "E-2", orderId: "O-1", amountVnd: 70 },
    { eventId: "E-3", orderId: "O-2", amountVnd: 40 }
  ];

  const groups = groupByOrder(events);
  assertGroupsMatch(events, groups);
  assert.equal(groups.length, 2);

  const parts = allocateEvenly(
    "E-4", 100n, ["R-A", "R-B", "R-C"]
  );

  assert.deepEqual(
    parts.map((x) => x.amountMinor),
    [34n, 33n, 33n]
  );
});
```

## 21. Property-Based and Metamorphic Testing

Unit tests with only a few records do not cover all states. A stronger approach generates many valid/invalid inputs and verifies properties.

### 21.1. Useful Properties

1. **Permutation:** sorting/mapping does not alter the ID set or per-ID values.
2. **Partition:** splitting/merging batches does not alter the source multiset.
3. **Grouping:** sum of group counts/amounts equals accepted input count/sum.
4. **Round-trip:** `decode(encode(rows))` preserves identity/values per contract.
5. **Replay:** adding an occurrence with identical `eventId` and payload does not change the unique business total.
6. **Conflict:** identical ID with different payload must report conflict.
7. **Split:** sum of shares per parent equals source amount.
8. **ECS lifetime:** stale handles cannot access new entities.
9. **Tail:** sizes not divisible by batch/SIMD width never drop rows.
10. **Currency:** all subtotals reconcile within the same currency/scale.

### 21.2. Test Permutation Only When Semantics Permit

`classifyBatch` selects the first valid occurrence of an `eventId`. If **conflicts** exist, reversing two payloads can change which one is accepted first. Thus assert unchanged accepted output only when inputs are **conflict-free**, or when conflict resolution is deterministic and order-independent.

Never force a false property just to raise coverage.

### 21.3. Seeded Permutation Generator

```ts
function seededRandom(seed: number): () => number {
  let state = seed >>> 0;

  return () => {
    state = (
      Math.imul(1664525, state) + 1013904223
    ) >>> 0;

    return state / 4294967296;
  };
}

function shuffled<T>(
  source: readonly T[],
  random: () => number
): T[] {
  const result = [...source];

  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));

    const temp = result[i];
    result[i] = result[j];
    result[j] = temp;
  }

  return result;
}
```

This RNG is for reproducing test fixtures, **not for security**.

### 21.4. Permutation-Invariance Test

```ts
test("permutation preserves IDs and amounts", () => {
  const rows: OrderEvent[] = Array.from(
    { length: 100 },
    (_, i) => ({
      eventId: "E-" + i,
      orderId: "O-" + (i % 10),
      amountVnd: i * 100
    })
  );

  for (let seed = 0; seed < 40; seed++) {
    const changed = shuffled(
      rows, seededRandom(seed)
    );

    assertSameEvents(rows, changed);
    assert.equal(sumVnd(rows), sumVnd(changed));
  }
});
```

On failure, save the seed, code version, and failing input to reproduce.

### 21.5. Testing Multiple Chunk Sizes and Tails

```ts
test("chunk size does not change unique accepted rows", () => {
  const rows: OrderEvent[] = Array.from(
    { length: 103 },
    (_, i) => ({
      eventId: "E-" + i,
      orderId: "O-" + (i % 7),
      amountVnd: i + 1
    })
  );

  for (const size of [1, 2, 3, 4, 8, 16, 32, 200]) {
    assertPartitionedEvents(
      rows,
      partitionBySize(rows, size)
    );
  }
});
```

103 is intentionally not divisible by most chunk sizes; tests must cover tails. Yet this does not test I/O retries or concurrency, so it does not replace integration tests.

## 22. Negative Testing and Mutation Testing

A good test suite must fail when we deliberately inject targeted bugs.

| Deliberate Bug | Count | Total | Identity / Per-ID | Caught By |
| --- | --- | --- | --- | --- |
| Drop 1 event | Usually wrong | Usually wrong | Wrong | Partition/ID |
| Duplicate 1 event, drop another with same amount | Right | Right | Wrong | Multiset/ID |
| Swap amounts between two IDs | Right | Right | Wrong | Per-ID value |
| Change `orderId` while keeping `eventId` | Right | Right | Wrong | Per-ID mapping |
| Place one event into two groups | Wrong group count | May be wrong | Wrong | Provenance |
| Join fan-out into multiple rows | Increases | Increases | Multiplies rows | Cardinality |
| Drop two tail elements | Decreases | Usually decreases | Wrong | Length edge tests |
| ECS reuses slot without bumping generation | May pass | May pass | Stale handle | Lifetime test |
| Retry commits same event twice | Increases stored rows | Increases | Duplicate | Unique constraint |
| Split 100 into 33+33+33 | Three rows right | Missing 1 | Parent sum wrong | Split invariant |
| Mix VND and minor-unit scales | May pass | Wrong meaning | Wrong unit | Domain contract |
| Read two snapshots at different offsets | May diverge | May diverge | Inconclusive | Watermark |

### 22.1. Never Use a Total Checksum as the Sole Proof

A simple checksum can stay unchanged when two amounts swap. Strong hashes help catch modifications yet still require understanding canonical representation, collision risk, and trust boundaries. On small fixtures, check every ID/value; in large production datasets, combine aggregates, provenance, unique constraints, and sampled audits.

### 22.2. Testing Violated Preconditions

`assertSameEvents` assumes unique event IDs in input. Write tests with duplicate inputs to ensure it rejects them. To compare raw multisets, write a dedicated assertion rather than letting a Map silently drop duplicates.

## 23. `Float32`/SIMD Rounding Errors and Arithmetic Invariants

Scalar loops, unrolling, and SIMD can alter floating-point addition order. For simulation coordinates or physical quantities, published tolerances may apply.

```ts
function assertClose(
  expected: number,
  actual: number,
  absTolerance: number,
  relTolerance: number
): void {
  if (
    !Number.isFinite(expected) ||
    !Number.isFinite(actual) ||
    !Number.isFinite(absTolerance) ||
    !Number.isFinite(relTolerance) ||
    absTolerance < 0 ||
    relTolerance < 0
  ) {
    throw new Error("Invalid numeric comparison");
  }

  const diff = Math.abs(expected - actual);
  const allowed = absTolerance +
    relTolerance * Math.max(
      Math.abs(expected),
      Math.abs(actual)
    );

  if (diff > allowed) {
    throw new Error("Numeric error exceeds tolerance");
  }
}
```

SIMD verification requires:

- **Exact** counts and ID mappings.
- Each per-ID coordinate/velocity within tolerance.
- Matching units, coordinate systems, and frame/snapshot.
- All tail elements processed with no out-of-bounds reads.
- `NaN`/`Infinity` checks and signed-zero policy when required.
- If bit-for-bit deterministic replay is required, altering addition order may be disallowed.

**Never use tolerances on IDs, counts, or VND integers** to hide a dropped event or a one-unit discrepancy.

## 24. Test Design Table by Layer and Load Level

| Layer | Purpose | Data Type |
| --- | --- | --- |
| Unit reference | Basic equations and logic | 0–20 rows with hand-verified outputs |
| Decoder contract | Missing/null/invalid/range/version | `unknown` and malformed JSON |
| Property/metamorphic | Invariants across configurations | Seeded random, permutations |
| Integration DB | Idempotency, uniqueness, transactions | Repeated IDs / concurrent workers |
| End-to-end | Input→commit→response/replay | Queue retries, crashes, partitions |
| SoA/ECS tests | Identity after swap/remove/reuse | Spawn/destroy, capacity/tails |
| Performance regression | Correctness under large workloads | Batch sizes, working sets, SIMD |
| Operational reconciliation | Catching real-world drift | Aligned offsets/windows/revisions |

### 24.1. Boundary Case Set

- 0, 1, 2 elements; counts just below/above chunk widths.
- Short/long IDs, case sensitivity, Unicode.
- Duplicate `eventId` with identical or differing payloads.
- Multiple `eventId`s sharing one `orderId`.
- Amount 0, negative, non-integer, `NaN`, `Infinity`, `MAX_SAFE_INTEGER`.
- Sum exceeding safe integer range even though each individual amount is valid.
- Multiple groups with different counts; 1-to-n joins and orphans.
- Retries, timeouts, crash after commit before ACK.
- Late-arriving events or corrections/refunds.
- SoA capacity larger than `activeCount`; ECS slot reuse.
- Empty input and maximum-quota oversized inputs.

### 24.2. Oracle Must Be Independent of Optimized Implementation

If both reference and optimized paths call the same buggy helper, both can return the same wrong answer. Include small fixtures with hand-computed results, or independent invariants like `COUNT(DISTINCT id)` / per-ID reconciliation.

### 24.3. Measure Performance After Correctness Gates

An optimization that drops two tail elements often runs faster. Never benchmark a variant before it passes the correctness gate. Once correct, measure p50/p95, GC, allocations, peak memory, and end-to-end latency; never strip validation just for prettier numbers.

## 25. Reconciliation and Observability in Production

A metric `processed=1,000` does not mean 1,000 business events were committed. Data passing through stages needs metrics with clear names and units.

| Metric | Meaning | Do Not Confuse With |
| --- | --- | --- |
| `inputOccurrences` | Message/row delivery attempts | Unique events |
| `invalidOccurrences` | Schema-invalid occurrences | Identity conflicts |
| `replayOccurrences` | Confirmed duplicate deliveries | New business effects |
| `identityConflicts` | Same ID, different payload | Valid replays |
| `acceptedCandidates` | In-memory rows staged to write | Committed rows |
| `committedUniqueEvents` | Valid unique persisted events | Total deliveries |
| `retryPending` | Unsettled messages | Lost events |
| `reconciliationMismatches` | Divergences at same checkpoint | Normal lag differences |

Never use unbounded-cardinality fields like `eventId`/`userId` as metric labels. For debugging, record sanitized metadata and correlation IDs in audit/logs per policy.

### 25.1. Aggregate Query on Storage

PostgreSQL example:

```sql
SELECT
    COUNT(*) AS unique_events,
    COALESCE(SUM(amount_vnd), 0) AS total_vnd
FROM processed_order_events;
```

Conditions: `event_id` is the primary key, amounts share the same VND unit, and numbers are read from a consistent snapshot. `SUM(bigint)` in PostgreSQL returns `numeric`; when reading into JS, do not cast to `number` if precision loss is possible.

### 25.2. Per-ID Reconciliation at the Same Checkpoint

Suppose an `expected_unique_events` table exists from the canonicalized source, each ID unique and finalized at the **same checkpoint** as written data:

```sql
-- Illustrates full comparison at a consistent point.
SELECT
    COALESCE(e.event_id, p.event_id) AS event_id,
    e.order_id AS expected_order,
    p.order_id AS actual_order,
    e.amount_vnd AS expected_amount,
    p.amount_vnd AS actual_amount
FROM expected_unique_events AS e
FULL OUTER JOIN processed_order_events AS p
    USING (event_id)
WHERE e.event_id IS NULL
   OR p.event_id IS NULL
   OR e.order_id IS DISTINCT FROM p.order_id
   OR e.amount_vnd IS DISTINCT FROM p.amount_vnd;
```

This query finds missing/extra IDs or wrong values even when overall counts and totals match. For huge datasets, run per partition/window, by checkpoint, or combine source logs with sampled audits to avoid I/O-heavy full-dataset scans.

### 25.3. Alerting Conditions

Conclude "data loss" only when:

1. Both sides share the same snapshot/offset/window.
2. Processing deadlines have passed.
3. Retries/DLQs have been reconciled.
4. Currencies, units, and schema semantics match.
5. Legitimate corrections/deletes have been accounted for.
6. Per-ID or aggregate mismatches remain.

A mismatch may be legitimate lag, yet a mismatch exceeding policy thresholds must be investigated. Never insert a "plug/balancing row" just to force totals to match while ignoring wrong IDs.

## 26. End-to-End Case Study: Six Deliveries Through Commit

Returning to the input from section 4:

```text
6 input occurrences
  ├─ 3 accepted candidates: E-1, E-2, E-4
  ├─ 1 replay: E-1
  ├─ 1 invalid amount: index 3
  └─ 1 conflict: E-2 with differing amount
```

### 26.1. At Classification

\[
6 = 3+1+1+1
\]

`sourceIndex` 0–5 must each be classified exactly once. Total accepted candidates is 200 VND, though there is no proof yet that storage committed them.

### 26.2. Two Valid Commit Policies with Different Outcomes

- **Atomic policy:** the conflict blocks the entire batch from committing. Committed count = 0 for that transaction, despite 3 in-memory accepted events.
- **Partial policy:** if allowed by contract, the three accepted events are persisted; invalid/conflict rows receive receipts and quarantine. After successful commit, unique committed count = 3, total VND = 200.

Never infer from `accepted.length` that the database wrote 3 rows. Check receipts and transaction status.

### 26.3. Retries

If a worker crashes after commit and before ACK, messages may be redelivered. Unique keys/transactions prevent applying the effect twice. `receivedAttempts` increases while `committedUniqueEvents` and total money stay unchanged.

### 26.4. Aggregation by Order

| orderId | eventCount | totalVnd |
| --- | ---: | ---: |
| O-10 | 1 | 120 |
| O-20 | 2 | 80 |

Group count is 2, event count is 3:

\[
1+2=3,\qquad120+80=200
\]

Events E-2 and E-4 share order O-20 yet are not duplicate events.

### 26.5. Conversion and Serialization

When converting the three accepted events to SoA and encoding/decoding:

- Active count must be 3.
- ID set/multiset is `{E-1,E-2,E-4}`.
- `orderId` per ID is unchanged.
- Amount per ID is unchanged.
- Sum remains 200 VND.

If the amount column alone were sorted, the sum stays 200 yet `assertSameEvents` catches the misaligned mapping.

### 26.6. Final Reconciliation

Once source and sink reach the same checkpoint, verify:

- Committed event IDs match receipts.
- E-3 is absent from the committed set because it was invalid.
- E-1 replay produced no second effect.
- E-2 payload conflict did not overwrite the previously accepted E-2.
- Every event retains the right `amount` and `orderId`.
- Per-order subtotals match storage totals.

**This is multi-layer verification, not a single sum comparison.**

## 27. Common Anti-Patterns

| Anti-Pattern | Flawed Thinking | Fix |
| --- | --- | --- |
| Always asserting `output.length===input.length` | Filter/group/split/join alter cardinality | Derive equations from semantics |
| Comparing only total money | Can drop/duplicate IDs of equal amount | Check count + per-ID values |
| Comparing only `Set` of IDs | Ignores multiplicity | Multiset or unique preconditions |
| Deduplicating by `orderId` | One order has multiple events | Use `eventId` |
| Using array index as ID | Sort/swap-remove alters indices | Stable IDs / handles + generations |
| Summing raw invalid amounts | Invalid amounts lack valid meaning | Validate before summing |
| Summing large values with `number` | Loses integer precision | Use `BigInt`/decimal |
| Allowing tolerances on money | Hides a one-unit discrepancy | Exact equality |
| Sorting one SoA column alone | Misaligns IDs and values | Apply identical permutation |
| Deduplicating via per-worker `Set` | Fails across retries/workers | Durable unique constraints |
| Treating accepted as committed | Transactions can roll back | Verify commit receipts |
| Comparing across different offsets | Reports false lag mismatches | Compare at same checkpoint |
| Joining then calling `SUM(DISTINCT amount)` | Merges two valid distinct amounts | Check join cardinality |
| Testing only happy paths | Misses empty, retry, overflow | Edge/negative/property tests |
| Skipping tails for faster SIMD | Drops entities for better benchmarks | Correctness gates |
| ECS slot reuse without generation bump | Stale handles access wrong entities | Lifecycle invariants |
| Adding balancing plug rows to force sums | Masks root causes | Per-ID repair/auditing |

## 28. Practice Exercises

### Exercise 1 — Count Equation

A batch has 200 occurrences: 170 unique accepted, 12 replays, 8 invalid, and 10 conflicts. Write the conservation equation. If the accepted total is 50,000 VND, are replays added?

### Exercise 2 — Matching Count/Total Yet Wrong IDs

Input `A:100,B:100`; output `A:100,A:100`. Which checks pass? Which checks catch the bug?

### Exercise 3 — Swapped Values

Input `A:30,B:70`; output `A:70,B:30`. Why are ID sets and totals insufficient?

### Exercise 4 — Invalid Input

A raw row has `amountVnd="oops"`. Why can't we require raw total money to equal valid + invalid totals? What receipts should be kept?

### Exercise 5 — `orderId` and `eventId`

An order has 7 independent events. One event is redelivered twice **in addition to the initial delivery**. What are the physical deliveries, unique events, and unique orders? Which key deduplicates?

### Exercise 6 — Splitting 100 Among Three Recipients

Produce three non-negative integers summing to 100 while preserving `parentEventId`. Why is 33+33+33 wrong?

### Exercise 7 — Grouping by Order

5 events belong to 2 orders with group totals 1,500 and 2,500 VND. State the invariants on counts, IDs, and totals. Is knowing only the total 4,000 enough?

### Exercise 8 — Join Multiplying Values

A 100 VND order has 3 tags. How many rows does an inner join produce, and what does a naive `SUM(amount)` yield? Write a way to avoid multiplying totals when only filtering orders that have a tag.

### Exercise 9 — Sorting One SoA Column

ID column `[A,B]`, amount column `[30,70]`; the system sorts only amounts to `[70,30]`. Which test catches the bug despite identical counts and totals?

### Exercise 10 — Commit Before ACK

A worker commits E-7 then crashes before ACK, and the broker retries. How do you prevent increasing business totals a second time when two workers may process the same ID?

### Exercise 11 — Offset Lag

Source is at offset 1,100; sink committed through 1,097. Can you conclude three events were lost? What checkpoints and statuses are needed?

### Exercise 12 — ECS Generation

Entity A uses slot 12/generation 4, is destroyed, and B reuses slot 12. Describe tests for active count, stale handles, generation, and component cleanup.

### Exercise 13 — Batch Tails

With 103 events and chunk sizes 1, 4, 8, 16, 32, 128, design tests proving no tail elements are dropped. Is local dedup enough if duplicates span two batches?

### Exercise 14 — `BigInt` and JSON

Two events each have `amountVnd = Number.MAX_SAFE_INTEGER`. Compute the exact sum and explain why large totals should not be stored as JSON numbers.

### Exercise 15 — SIMD

A SIMD kernel computes coordinates within tolerance yet drops the last entity. Why is float tolerance testing insufficient? What assertions must be added?

### Exercise 16 — Atomic vs. Partial

A 10-event batch has one identity conflict and 9 valid events. Compare committed counts/receipts under atomic and partial policies. Why isn't `N(raw)=N(committed)` a universal invariant?

<details>
<summary>Answer Hints</summary>

**Ex 1.** `200=170+12+8+10`. Replays create no new business effect; unique accepted total remains 50,000 VND.

**Ex 2.** Count=2 and total=200 both pass. ID multiset/uniqueness fails because B is missing and A is duplicated. Compare frequency maps or use `assertSameEvents`.

**Ex 3.** ID set and total stay unchanged, yet amounts per ID are wrong. Compare `Map<eventId, {orderId,amount}>`.

**Ex 4.** Invalid values have no arithmetic meaning in the domain. Keep `sourceIndex`, error codes, receipts, and appropriate audit sources.

**Ex 5.** 9 deliveries, 7 unique events, 1 unique order. Deduplicate by `eventId`, not `orderId`.

**Ex 6.** `34+33+33=100`. Three 33s lose 1; distribute remainders deterministically.

**Ex 7.** Two groups, total `group.count=5`; each event ID belongs to one group and `1,500+2,500=4,000`. Global totals alone do not prove identity/provenance.

**Ex 8.** Three rows, naive SUM yields 300. Use `EXISTS`/semijoin or aggregate per order before joining.

**Ex 9.** Per-ID amount comparison catches A receiving 70 instead of 30; apply the same permutation to all columns or sort index pairs.

**Ex 10.** Use a unique constraint on `eventId` / durable idempotency and transactions, verify replay payloads, and ACK after commit. In-memory check-then-insert is insufficient.

**Ex 11.** Not necessarily lost; the sink may be lagging. Compare at the same checkpoint/offset, checking retry state, deadlines, and windows.

**Ex 12.** B gets a new generation, A's handle becomes invalid, A's components are cleaned up, counts decrement then increment on committed commands, and B inherits no state from A.

**Ex 13.** Check counts, per-ID mappings, and sums after partitioning/merging at every chunk size. Local dedup misses cross-batch duplicates; use a global idempotency store.

**Ex 14.** Exact total is 18,014,398,509,481,982, represented as `2n*BigInt(Number.MAX_SAFE_INTEGER)`; JSON uses decimal strings validated by schema and decoder.

**Ex 15.** Check active counts, ID sets/mappings, tail coverage, finite values, and per-ID coordinates; tolerances never replace exact count/identity checks.

**Ex 16.** Atomic may commit 0 rows; partial may commit 9 if policy allows. Separate receipts and classification/commit equations.

</details>

## 29. Checklist Before Concluding Data Is Conserved

### Contract

- [ ] Knows whether the transform is map, filter, dedup, group, split, join, or move.
- [ ] Distinguishes physical occurrences, logical events, and committed rows.
- [ ] Has a count equation with mutually exclusive buckets.
- [ ] Has stable IDs, uniqueness, and explicit normalization policy.
- [ ] Specifies units, currency, scale, signs, and rounding rules.
- [ ] Defines atomic/partial, retry, and idempotency policies.
- [ ] Compares snapshots/offsets over matching scopes.

### Tests

- [ ] Has small fixtures with hand-computed outputs.
- [ ] Tests empty, singleton, duplicate, conflict, invalid, and overflow cases.
- [ ] Tests counts + ID multiset/uniqueness + per-ID values.
- [ ] Tests group provenance, split remainders, and join multiplicity.
- [ ] Tests batch partitions/tails and serialization round-trips.
- [ ] Tests SoA permutations and ECS handle generations.
- [ ] Tests mutation/negative cases forcing assertions to fail.
- [ ] Has property/metamorphic tests with reproducible seeds.
- [ ] Uses tolerances only for appropriate floats, never for money/IDs.

### Integration and Operations

- [ ] Has global idempotency across batches/workers.
- [ ] Never treats in-memory `accepted` as committed.
- [ ] Tests crash after commit/before ACK and concurrent retries.
- [ ] Maintains receipts, DLQs, and reconciliation checkpoints.
- [ ] Metrics separate attempts, committed, replays, invalid, and conflicts.
- [ ] Performs per-ID reconciliation on consistent snapshots when needed.
- [ ] Has alerts for mismatches past deadlines and repair runbooks.
- [ ] Benchmarks optimizations only after passing correctness gates.

## 30. Glossary and Conclusion

- **Conservation invariant:** condition preserved between inputs, outputs, and result buckets.
- **Cardinality:** number of elements or relationship multiplicity as defined.
- **Physical occurrence:** one delivery/appearance of a row or message.
- **Logical event:** a business event with a distinct ID.
- **Stable identity:** identity independent of array slot/position.
- **Multiset:** collection tracking occurrence counts of elements.
- **Idempotency key:** key identifying replays of the same business effect.
- **Identity conflict:** same ID carrying differing business payloads.
- **Provenance/lineage:** ability to trace outputs back to source inputs.
- **Oracle:** reference data or implementation used for verification.
- **Correctness gate:** accuracy criteria required before comparing performance.
- **Reconciliation:** comparing state across layers or systems.
- **Per-ID equality:** comparing values bound to the same identity.
- **Aggregation:** combining multiple rows into group statistics.
- **Fan-out join:** join where one record expands into multiple rows.
- **Remainder:** leftover portion distributed deterministically to preserve sums.
- **Atomic/partial batch:** committing all-or-nothing versus per-item outcomes.
- **At-least-once delivery:** messages may be delivered multiple times.
- **Exactly-once business effect:** each event takes business effect only once.
- **Watermark/checkpoint:** progress marker for consistent two-sided comparison.
- **Metamorphic testing:** checking relationships across controlled input transformations.
- **Property-based testing:** generating diverse inputs to test general invariants.
- **SoA:** Structure of Arrays, columnar data layout.
- **ECS:** Entity–Component–System, entity/component model with explicit lifetimes.
- **SIMD:** vector processing over multiple lanes with defined arithmetic semantics.
- **Tolerance:** error margin for floating-point values, never replacing exact count/identity checks.

**Conclusion:** Conserving data is not merely checking `input.length` and one money total. You must define cardinality per transformation, verify stable identities and **values bound to the right IDs**, allocate split remainders accurately, and bound tolerances per numeric contract. As data moves through batches, queues, databases, SoA, ECS, or SIMD, add invariants for partitioning, commits, retries, provenance, and snapshots. An optimization is kept only when correctness gates prove it drops, duplicates, or misassigns nothing—and benchmarks demonstrate real gains on the target workload.
