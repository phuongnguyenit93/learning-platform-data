# Differential Testing Two Implementations to Catch Discrepancies

> **Chapter:** Design Migration  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Differential testing between an existing implementation and a new implementation when migrating to explicit data contracts, standalone transformation functions, SoA/ECS, batching, or SIMD; detecting semantic drift before optimizing or shifting traffic.

A system currently processes orders using object arrays and multiple state updates. The engineering team decides to move to a data-oriented implementation: validating input contracts once, packing hot columns into SoA, processing in batches, and constructing output DTOs. The new version may run faster, allocate less, and improve locality; yet if an order line is double-counted, a `NULL` defaults to `0`, or an entity receives the wrong ID after compaction, **better performance does not make the answer right**.

One way to contain risk is running **both implementations over the same input data/events**, then comparing outputs against the **business contract**, rather than raw bytes or incidental object ordering.

```mermaid
flowchart TD
    A["Versioned input data"] --> B["Validate + lock snapshot"]
    B --> C["Legacy implementation"]
    B --> D["Candidate data-oriented implementation"]
    C --> E["Output A"]
    D --> F["Output B"]
    E --> G["Normalize/validate semantics"]
    F --> G
    G --> H{"Equivalent under contract?"}
    H -->|Yes| I["Record evidence + benchmark performance"]
    H -->|No| J["Save minimal diff + reproduce + fix"]
    H -->|Undecidable| K["Inconclusive: missing data/snapshot/definition"]
```

**The goal is not proving two pieces of code look alike, but verifying whether they are interchangeable for committed behaviors.** This lesson walks from a TypeScript example that assembles into a runnable module to shadow/canary workflows on stateful systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **differential testing**, **golden tests**, **property-based tests**, **metamorphic tests**, and **A/B performance benchmarks**.
2. Define the equivalence contract before comparing: record sets, keys, units, statuses, ordering, arithmetic tolerances, errors, and side effects.
3. Run legacy and candidate on **the exact same input snapshot**, preventing the first run from mutating inputs meant for the second.
4. Design a **normalizer** that never hides missing/duplicate records, and a comparator reporting differences by field path.
5. Write an example comparing **array of objects ↔ structure of arrays** with exact integer money.
6. Test empty inputs, duplicate IDs, wrong types, unknown enums, large integers, overflows, missing/null values, and cross-row relations.
7. Use fixed corpora, seeds, random generation, and shrinking to reproduce discrepancies.
8. Apply metamorphic relations such as row permutations, batch splitting/merging, ID invariance, and pure transformation checks.
9. Handle floating-point arithmetic, SIMD, and concurrent reductions with meaningful tolerances instead of naive exact equality everywhere.
10. Compare **stateful event streams** via state snapshots and side-effect records, not return values alone.
11. Design **shadow execution** where the candidate computes only, never double-firing DB writes, transactions, emails, or charges.
12. Distinguish real mismatches from **inconclusive** runs caused by snapshot skew, nondeterminism, eventual consistency, or differing upstream inputs.
13. Define metrics: mismatch rate, error parity, latency, CPU, allocations, network I/O, memory, sampling, and observation windows.
14. Use differential results as prerequisites for canary/rollout/rollback decisions without treating "no bugs seen" as absolute proof.
15. Balance independent oracle reliability against the risk of "two programs sharing the same bug."

## 2. What Problem Does Differential Testing Solve?

Let `f` be the legacy implementation and `g` the new candidate. Both receive the same logical input `x`.

Differential testing asks:

\[
\operatorname{Equivalent}(f(x),g(x))\quad ?
\]

It does not necessarily check whether two byte buffers are identical. **Acceptable** differences include:

- Group ordering in outputs when the API states ordering is unspecified.
- JSON object key ordering.
- In-memory columnar vs. per-object layout.
- Floating-point values differing by a few ULPs when the contract defines a tolerance.
- Batch chunking when contracted outputs do not depend on batch boundaries.

**Unacceptable** differences include:

- Missing or duplicate business IDs.
- Rounded money or wrong currency.
- Changed business status semantics.
- Handling missing data with an unauthorized default.
- Applying an event twice.
- ECS slots bound to the wrong entity after swap-and-pop.
- Mutations escaping ownership boundaries, even if final totals happen to match.

### 2.1. Two Implementations Can Still Agree on the Wrong Answer

If `f` and `g` share a buggy normalizer, they may agree on every test while violating the business contract. Differential testing **is not a complete oracle by itself**.

Therefore combine:

- **Golden examples:** small hand-calculated or approved outputs.
- **Independent invariants:** rules independent of implementation.
- **Differential comparison:** two architecturally distinct code paths.
- **Metamorphic relations:** input transformations with predictable output relations.
- **Integration tests:** real storage, transactions, serialization, and system boundaries.

### 2.2. Changing Design Does Not Have to Change Contracts

A data-oriented migration may transform:

```text
Before: Array<OrderObject> → mutate/filter/map → totals
After:  Validated data → SoA columns → batch reduction → totals DTO
```

Externally, an API may still need to return **the exact same monetary amounts, customer IDs, and error semantics**, even if algorithms and memory layouts change completely. That is an ideal fit for differential testing.

## 3. Lock Contract Boundaries Before Running Both Paths

A contract table prevents teams from tweaking acceptance rules after seeing mismatches.

| Aspect | Example Contract | How to Compare |
| --- | --- | --- |
| Identity | Each `lineId` belongs to one input line | Check duplicates/omissions; never merge silently |
| Grouping | Sum by `customerId` | Compare customer key sets |
| Money | Minor units, single specified currency | Exact `bigint` equality |
| Line count | Count lines with status `PAID` | Integer equality per customer |
| Status | `PAID` counted; `PENDING`/`VOID` excluded | Identical mapping on both paths |
| Input order | Does not affect aggregate output | Metamorphic shuffle |
| Output order | No business ordering, though comparator normalizes | Sort by customer ID after checking uniqueness |
| Invalid input | Rejected under shared rules | Compare error class/policy, not message text alone |
| Side effects | Pure aggregate has zero side effects | Zero DB writes, zero emitted events |
| Concurrency | Both paths observe the exact same snapshot | Version/offset/data hash |

If legacy code has quirky behavior that became part of the public contract, decide whether to **preserve it for compatibility** or **intentionally change it under a new version**. Never bundle a business policy change into a layout optimization and dismiss every mismatch as a "false positive."

## 4. Choose the Equivalence Level

No single `deepEqual` fits every operation.

### 4.1. Byte-Level Equivalence

Two binary buffers must match byte-for-byte when the contract requires canonical encoding, signatures, checksums, or exact layouts.

If JSON object key ordering is unspecified, byte-level JSON comparisons produce false failures when key orders differ.

### 4.2. Structural Equivalence

Identical object structures, fields, and elements; key order may normalize, **never** collapsing `null` and missing fields when the contract distinguishes them.

### 4.3. Semantic Equivalence

Two representations carrying the same business meaning:

```json
{ "amountMinor": "120000", "currency": "VND" }
```

can match an internal `{amountMinor: 120000n, currency: "VND"}` after passing through a verified decoder/normalizer. Never treat `120000` minor units as equal to `1200` major units without an exact conversion rule.

### 4.4. Approximate Numeric Equivalence

Fits floating-point algorithms where summation order changes under parallel reduction or SIMD. Tie tolerances to **units, value ranges, domain requirements, and stability**—never accept large gaps arbitrarily.

### 4.5. Observational Equivalence

For stateful systems, compare what is observable across a command sequence:

- Responses and error codes.
- Domain state after each command or checkpoint.
- Events/outbox records per ID/ordering policies.
- Constraints and commit/rollback outcomes.
- Data published to consumers.

Two state machines may use different in-memory layouts while remaining equivalent across all defined observations.

## 5. Classify Discrepancies Before Investigating

| Category | Meaning | Action |
| --- | --- | --- |
| **MATCH** | Equivalent output under contract | Record, though not global proof of correctness |
| **VALUE_MISMATCH** | Same ID, wrong business value | Block rollout, save minimal diff |
| **MISSING_OR_EXTRA** | Dropped, extra, or duplicate entity/key | Investigate cardinality/mapping |
| **ERROR_MISMATCH** | One succeeds while the other rejects | Clarify input/error contract |
| **SIDE_EFFECT_MISMATCH** | Different event emission or write counts | Halt shadow writes, inspect idempotency |
| **ORDERING_MISMATCH** | Differs in meaningful order | Check stable sorting and tie-breaking |
| **NUMERIC_TOLERANCE** | Float diff within/outside bounds | Review error tolerance policy |
| **INCONCLUSIVE** | Differing snapshots/versions or missing comparison data | Re-run on matching snapshot; never count as match |
| **EXPECTED_CHANGE** | Version-approved intentional difference | Validate against new contract; never silently whitelist |

A sound shadow harness keeps `INCONCLUSIVE` separate. Counting incomparable requests as `MATCH` artificially depresses the mismatch rate.

## 6. Compact Workflow for a Differential Run

```mermaid
sequenceDiagram
    participant Runner as Differential runner
    participant L as Legacy
    participant N as Candidate
    participant C as Comparator
    Runner->>Runner: Validate input + snapshot/version
    Runner->>L: Run on immutable logical input
    Runner->>N: Run on equivalent isolated input
    L-->>Runner: Result or typed error
    N-->>Runner: Result or typed error
    Runner->>C: Normalize + compare under contract
    C-->>Runner: MATCH / DIFF / INCONCLUSIVE
    Runner->>Runner: Record minimal evidence
```

Runner requirements:

1. **Identical logical data and version** for both implementations.
2. Prevent the first run from mutating input seen by the second.
3. Prevent shadow candidates from emitting real side effects.
4. Use an independently tested comparator.
5. Never strip fields distinguishing IDs, units, statuses, or errors.
6. Record seed/version/workload fingerprints for replay.
7. Enforce timeouts, CPU/memory bounds, and overhead tracking.
8. Include valid, invalid, and rare edge cases.
9. Store mismatches under access controls without leaking PII.
10. Never promote to production merely because the harness threw no exceptions.

## 7. Running Example: Total PAID Line Amounts per Customer

Suppose a system processes **transaction lines** shaped as:

```json
{
  "lineId": "L-100",
  "customerId": "C-001",
  "units": 2,
  "unitPriceMinor": "1500",
  "status": "PAID"
}
```

Exercise contract:

- `lineId` is a **unique identifier within the input set**.
- `customerId` is the grouping key.
- `units` is a positive integer within published bounds.
- `unitPriceMinor` is a canonical non-negative integer decimal string without signs or leading zeros (except `"0"`).
- All lines share **one currency and minor unit** within scope. Multi-currency systems require a currency field and per-contract grouping/conversion; this example **must not** mix currencies.
- Only `status="PAID"` lines are summed.
- `PENDING` and `VOID` create no group if a customer has zero `PAID` lines.
- Each customer result reports `totalMinor` and `paidLineCount`.
- Source line order carries **no** business meaning for this pure aggregation.
- Totals use exact integers, never `Number` for large money amounts.
- Invalid inputs reject **before reaching either path**, never silently repaired.

### 7.1. Hand-Calculated Fixture

```text
L-100 C-001 2 × 1500 PAID    => 3000
L-101 C-001 1 × 2000 PAID    => 2000
L-102 C-002 3 ×  700 PAID    => 2100
L-103 C-001 5 ×  999 PENDING => skipped
L-104 C-003 9 ×  100 VOID    => skipped

Expected:
C-001 totalMinor=5000, paidLineCount=2
C-002 totalMinor=2100, paidLineCount=1
C-003 absent
```

This **golden fixture** catches cases where both implementations fail identically due to a shared wrong validator or mapping.

## 8. TypeScript Types: Raw Inputs and Domain Values Are Two Distinct Boundaries

The TypeScript snippets from sections 8 through 14 assemble into **one runnable test module**.

```typescript
type LineStatus = "PAID" | "PENDING" | "VOID";

type RawLine = Readonly<{
  lineId: string;
  customerId: string;
  units: number;
  unitPriceMinor: string;
  status: LineStatus;
}>;

type Line = Readonly<{
  lineId: string;
  customerId: string;
  units: number;
  unitPriceMinor: bigint;
  status: LineStatus;
}>;

type Summary = Readonly<{
  customerId: string;
  totalMinor: bigint;
  paidLineCount: number;
}>;
```

`RawLine` illustrates the wire/storage contract; raw JSON parser outputs remain `unknown`. `Line` is a **validated internal domain value** using `bigint` for exact monetary math.

### 8.1. Why Not Compare Raw JSON Immediately?

- Raw inputs may have wrong types or missing fields.
- `JSON.stringify` does not serialize `bigint` directly.
- JSON key ordering is not a business invariant.
- Raw data may have unnormalized units or versions.
- Two paths taking different raw forms may actually run **different contracts**, not identical inputs.

Both implementations should receive **one validated domain input** or two independent identical copies; testing compatibility between two decoders belongs in a **separate test**.

## 9. Runtime Validator Accepting `unknown` and Rejecting Ambiguous Data

```typescript
function reject(path: string, reason: string): never {
  throw new Error(path + ": " + reason);
}

function asRecord(
  value: unknown,
  path: string
): Record<string, unknown> {
  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value)
  ) {
    reject(path, "must be an object");
  }
  return value as Record<string, unknown>;
}

function checkKeys(
  row: Record<string, unknown>,
  expected: readonly string[],
  path: string
): void {
  const allowed = new Set(expected);

  for (const key of Object.keys(row)) {
    if (!allowed.has(key)) {
      reject(path + "." + key, "unexpected field");
    }
  }

  for (const key of expected) {
    if (!Object.prototype.hasOwnProperty.call(row, key)) {
      reject(path + "." + key, "missing field");
    }
  }
}

const ID_RE = /^(L|C)-[A-Z0-9_-]{1,40}$/;
const MONEY_RE = /^(0|[1-9][0-9]*)$/;

function idAt(
  value: unknown,
  prefix: "L-" | "C-",
  path: string
): string {
  if (
    typeof value !== "string" ||
    !ID_RE.test(value) ||
    !value.startsWith(prefix)
  ) {
    reject(path, "ID violates contract");
  }
  return value;
}

function nonnegativeMinor(
  value: unknown,
  path: string
): bigint {
  if (
    typeof value !== "string" ||
    value.length > 18 ||
    !MONEY_RE.test(value)
  ) {
    reject(path, "requires canonical integer decimal string");
  }
  return BigInt(value);
}

function validateLines(input: unknown): readonly Line[] {
  if (!Array.isArray(input) || input.length > 200_000) {
    reject("$", "requires array of at most 200000 lines");
  }

  const result: Line[] = [];
  const seen = new Set<string>();

  for (let i = 0; i < input.length; i++) {
    const path = "$[" + i + "]";
    const raw = asRecord(input[i], path);

    checkKeys(
      raw,
      ["lineId", "customerId", "units",
       "unitPriceMinor", "status"],
      path
    );

    const lineId = idAt(raw.lineId, "L-", path + ".lineId");
    const customerId = idAt(
      raw.customerId,
      "C-",
      path + ".customerId"
    );

    if (seen.has(lineId)) {
      reject(path + ".lineId", "duplicate lineId");
    }
    seen.add(lineId);

    const units = raw.units;
    if (
      typeof units !== "number" ||
      !Number.isSafeInteger(units) ||
      units < 1 ||
      units > 1_000_000
    ) {
      reject(path + ".units", "units out of valid range");
    }

    const status = raw.status;
    if (
      status !== "PAID" &&
      status !== "PENDING" &&
      status !== "VOID"
    ) {
      reject(path + ".status", "unsupported status");
    }

    result.push(Object.freeze({
      lineId,
      customerId,
      units,
      unitPriceMinor: nonnegativeMinor(
        raw.unitPriceMinor,
        path + ".unitPriceMinor"
      ),
      status,
    }));
  }

  return Object.freeze(result);
}
```

### 9.1. What Do These Bounds Achieve?

- Prevents unbounded row counts in a single check.
- Blocks `NaN`, floats, negatives, and unsafe integers in `units`.
- Prevents money from being rounded by `Number` or ambiguously formatted.
- Prevents unknown statuses from falling silently into an "ignore" branch.
- Prevents duplicate IDs from being hidden by `Map` or grouping.

The 200,000-line limit is an **example bound**, not a production target. Large streams need streaming/batched validation and domain-scoped uniqueness instead of one array.

### 9.2. Warning When Inputs Are Arbitrary Objects

`asRecord` assumes plain JSON-like decoded data. Objects with getters or proxies can trigger side effects on property access. In production, boundary decoders must bound payload bytes/depth and object types/encodings; `Object.freeze` here freezes only top-level row properties, not full system isolation.

### 9.3. Shared Validation Can Hide Shared Bugs

Here both legacy and candidate receive `validateLines(input)`: comparing the two reductions **does not test the validator itself**. Add independent tests for schemas, malformed inputs, status contracts, and golden cases.

## 10. Legacy Implementation: Aggregating Over an Object Array

We retain the familiar pattern of iterating records and updating a per-customer `Map`.

```typescript
function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function legacyAggregate(
  lines: readonly Line[]
): readonly Summary[] {
  const byCustomer = new Map<
    string,
    { totalMinor: bigint; paidLineCount: number }
  >();

  for (const line of lines) {
    if (line.status !== "PAID") continue;

    const current = byCustomer.get(line.customerId)
      ?? { totalMinor: 0n, paidLineCount: 0 };

    current.totalMinor +=
      BigInt(line.units) * line.unitPriceMinor;
    current.paidLineCount++;

    byCustomer.set(line.customerId, current);
  }

  return Array.from(
    byCustomer,
    ([customerId, value]): Summary => ({
      customerId,
      totalMinor: value.totalMinor,
      paidLineCount: value.paidLineCount,
    })
  ).sort((a, b) => compareId(a.customerId, b.customerId));
}
```

This is a **reference implementation** for comparison in the example, not copied from a real legacy codebase. During real migrations, keep the legacy path independent long enough for shadow/canarying—never "refactor both to look identical" and lose the ability to spot differences.

### 10.1. Pure Transformation at the Boundary

The function makes no DB/network calls and never mutates `Line`. It mutates only a function-local `Map` it exclusively owns; DOP **does not forbid controlled mutation**. It forbids ambiguity over who owns state and when it mutates.

## 11. New Implementation: Pack SoA, Sort Indices, Reduce by Group

The candidate switches to index-aligned columns and avoids object-graph traversal inside the processing loop post-packing.

### 11.1. SoA Contract

```typescript
type LineColumns = Readonly<{
  lineIds: readonly string[];
  customerIds: readonly string[];
  units: Uint32Array;
  pricesMinor: readonly bigint[];
  paidMask: Uint8Array;
}>;

function packColumns(lines: readonly Line[]): LineColumns {
  const n = lines.length;
  const lineIds: string[] = new Array(n);
  const customerIds: string[] = new Array(n);
  const units = new Uint32Array(n);
  const pricesMinor: bigint[] = new Array(n);
  const paidMask = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const line = lines[i];

    lineIds[i] = line.lineId;
    customerIds[i] = line.customerId;
    units[i] = line.units;
    pricesMinor[i] = line.unitPriceMinor;
    paidMask[i] = line.status === "PAID" ? 1 : 0;
  }

  return {
    lineIds,
    customerIds,
    units,
    pricesMinor,
    paidMask,
  };
}
```

**Invariant:** at every index `i`, `lineIds[i]`, `customerIds[i]`, `units[i]`, `pricesMinor[i]`, and `paidMask[i]` belong to the exact same `Line`.

Typed array columns remain mutable at runtime despite `Readonly` property types; during reduction, no worker may mutate them. When running concurrently, enforce explicit owners, snapshots, and barriers. Never use `Object.freeze` as a runtime immutability guarantee for typed arrays.

### 11.2. Candidate Aggregate

```typescript
function columnarAggregate(
  c: LineColumns
): readonly Summary[] {
  const n = c.lineIds.length;

  if (
    c.customerIds.length !== n ||
    c.units.length !== n ||
    c.pricesMinor.length !== n ||
    c.paidMask.length !== n
  ) {
    throw new Error("Column length mismatch");
  }

  // Sort only indices, keeping row alignment intact in columns.
  const selected: number[] = [];

  for (let i = 0; i < n; i++) {
    if (c.paidMask[i] === 1) selected.push(i);
    else if (c.paidMask[i] !== 0) {
      throw new Error("Invalid paidMask");
    }
  }

  selected.sort((a, b) =>
    compareId(c.customerIds[a], c.customerIds[b]) ||
    compareId(c.lineIds[a], c.lineIds[b])
  );

  const result: Summary[] = [];
  let activeCustomer: string | null = null;
  let runningTotal = 0n;
  let runningCount = 0;

  function flush(): void {
    if (activeCustomer === null) return;
    result.push({
      customerId: activeCustomer,
      totalMinor: runningTotal,
      paidLineCount: runningCount,
    });
  }

  for (const i of selected) {
    const customerId = c.customerIds[i];

    if (activeCustomer !== customerId) {
      flush();
      activeCustomer = customerId;
      runningTotal = 0n;
      runningCount = 0;
    }

    runningTotal +=
      BigInt(c.units[i]) * c.pricesMinor[i];
    runningCount++;
  }

  flush();
  return result;
}
```

Using two distinct algorithmic strategies is intentional:

- Legacy scans in input order using a `Map` for groups.
- Candidate packs columns, filters via mask, sorts paid indices by customer, and reduces sequentially.

This maximizes exposure of bugs in **representation conversion, masking, sorting, and group boundaries** that a single shared code path might miss.

### 11.3. Assumptions the Candidate Relies On

- `packColumns` receives only validated data.
- `units` fits safely inside `Uint32Array` (1 to 1,000,000).
- Money stays in `bigint[]`, never cast to float.
- IDs stay aligned during packing.
- Zero concurrent mutation during reduction.
- Aggregation is independent of input order.
- Comparators enforce deterministic customer-ID ordering.
- Source snapshots do not mutate between runs.

On huge datasets, sorting indices costs \(O(P\log P)\) for \(P\) paid lines, potentially exceeding hash reduction. **A candidate is not automatically performance-optimal** merely because it uses SoA. Differential tests prove correctness first; benchmarks decide whether the layout/algorithm pays off.

## 12. Normalizing Comparators Without Hiding Bugs

A dangerous comparator:

```typescript
// Anti-pattern: drops data if two rows share customerId
// or the candidate returns duplicate group keys.
const merged = new Map(result.map(x => [x.customerId, x]));
```

If the candidate emits two `C-001` groups, `Map` keeps only the last one, hiding duplicate-group bugs. Normalizers must **verify uniqueness before sorting**.

### 12.1. Canonicalize Each Output

```typescript
function canonicalSummaries(
  output: readonly Summary[],
  side: string
): readonly Summary[] {
  const seen = new Set<string>();

  for (const [i, s] of output.entries()) {
    if (
      typeof s.customerId !== "string" ||
      !s.customerId.startsWith("C-") ||
      !ID_RE.test(s.customerId)
    ) {
      throw new Error(
        side + "[" + i + "].customerId is invalid"
      );
    }

    if (seen.has(s.customerId)) {
      throw new Error(
        side + ": duplicate customerId " + s.customerId
      );
    }
    seen.add(s.customerId);

    if (
      typeof s.totalMinor !== "bigint" ||
      s.totalMinor < 0n ||
      !Number.isSafeInteger(s.paidLineCount) ||
      s.paidLineCount < 1
    ) {
      throw new Error(
        side + "[" + i + "]: invalid summary"
      );
    }
  }

  return [...output].sort((a, b) =>
    compareId(a.customerId, b.customerId)
  );
}
```

Canonicalization sorts solely because **group order is outside the contract**; it must never drop groups, merge duplicates, round money, or skip invalid fields.

### 12.2. Report Mismatches by Field Path

```typescript
type Mismatch = Readonly<{
  path: string;
  legacy: string;
  candidate: string;
}>;

function diffSummaries(
  a: readonly Summary[],
  b: readonly Summary[],
  maxDiffs = 20
): readonly Mismatch[] {
  const left = canonicalSummaries(a, "legacy");
  const right = canonicalSummaries(b, "candidate");
  const issues: Mismatch[] = [];

  const append = (
    path: string,
    legacy: string,
    candidate: string
  ) => {
    if (issues.length < maxDiffs) {
      issues.push({ path, legacy, candidate });
    }
  };

  if (left.length !== right.length) {
    append(
      "$.length",
      String(left.length),
      String(right.length)
    );
  }

  const max = Math.max(left.length, right.length);

  for (let i = 0; i < max && issues.length < maxDiffs; i++) {
    const x = left[i];
    const y = right[i];

    if (x === undefined || y === undefined) {
      append(
        "$[" + i + "]",
        x?.customerId ?? "<missing>",
        y?.customerId ?? "<missing>"
      );
      continue;
    }

    if (x.customerId !== y.customerId) {
      append(
        "$[" + i + "].customerId",
        x.customerId,
        y.customerId
      );
    }
    if (x.totalMinor !== y.totalMinor) {
      append(
        "$[" + i + "].totalMinor",
        x.totalMinor.toString(),
        y.totalMinor.toString()
      );
    }
    if (x.paidLineCount !== y.paidLineCount) {
      append(
        "$[" + i + "].paidLineCount",
        String(x.paidLineCount),
        String(y.paidLineCount)
      );
    }
  }

  return issues;
}
```

**Limitation of positional comparison:** if outputs A and B have **different customer key sets**, sorting and zipping by index cascades mismatches across subsequent rows instead of reporting the exact missing key. Classify cardinality/key-set mismatches first or use an ID-keyed comparator after uniqueness checks for cleaner diagnostics. Section 30 upgrades the comparator along these lines.

### 12.3. Why Use Decimal Strings in Diff Reports?

`BigInt` cannot serialize directly as a standard JSON number. Calling `bigint.toString()` preserves exact integer values in logs/DTOs. Never convert to `Number` just to print diffs, as mismatch logs become **false evidence** past \(2^{53}-1\).

### 12.4. Log Bounds and Security

`maxDiffs` prevents storing millions of mismatch rows. On real data, never log raw payloads, PII, or secrets; log protected IDs, field paths, sanitized/hashed values, and correlation IDs per policy. When many mismatches occur, track **total count** via a separate counter rather than mistaking the first 20 samples for the total.

## 13. Differential Runner Over Identical Validated Data

```typescript
type ComparisonResult = Readonly<{
  match: boolean;
  mismatches: readonly Mismatch[];
  legacy: readonly Summary[];
  candidate: readonly Summary[];
}>;

function runDifferential(
  rawInput: unknown
): ComparisonResult {
  // Same logical snapshot; validation runs once at boundary.
  const validated = validateLines(rawInput);

  const legacy = legacyAggregate(validated);
  const candidate = columnarAggregate(
    packColumns(validated)
  );

  const mismatches = diffSummaries(
    legacy,
    candidate
  );

  return {
    match: mismatches.length === 0,
    mismatches,
    legacy,
    candidate,
  };
}
```

Sample invocation:

```typescript
const fixture: readonly RawLine[] = [
  {
    lineId: "L-100", customerId: "C-001",
    units: 2, unitPriceMinor: "1500", status: "PAID",
  },
  {
    lineId: "L-101", customerId: "C-001",
    units: 1, unitPriceMinor: "2000", status: "PAID",
  },
  {
    lineId: "L-102", customerId: "C-002",
    units: 3, unitPriceMinor: "700", status: "PAID",
  },
  {
    lineId: "L-103", customerId: "C-001",
    units: 5, unitPriceMinor: "999", status: "PENDING",
  },
  {
    lineId: "L-104", customerId: "C-003",
    units: 9, unitPriceMinor: "100", status: "VOID",
  },
];

const compare = runDifferential(fixture);

if (!compare.match) {
  throw new Error(
    "Differential mismatch: " +
    compare.mismatches.map(x => x.path).join(",")
  );
}
```

### 13.1. The Demo Runner Is Not Yet a Production Shadow Runner

It **does not**:

- Capture consistent snapshots across databases and remote services.
- Run stateful transactional algorithms.
- Bound candidate execution timeouts independently.
- Classify error parity when one side throws.
- Track shadow task memory, CPU, or backpressure.
- Guard against mutations through complex external aliases outside normalized record arrays.
- Emit secured metrics, reports, or traces per privacy policy.

Add those layers when promoting from an **in-process differential unit test** to a **production dual-run canary on stateful systems**.

## 14. Golden Tests: Never Let Both Sides Be Wrong Together

```typescript
import { strict as assert } from "node:assert";

const checked = runDifferential(fixture);

assert.equal(checked.match, true);

assert.deepEqual(
  checked.legacy,
  [
    {
      customerId: "C-001",
      totalMinor: 5000n,
      paidLineCount: 2,
    },
    {
      customerId: "C-002",
      totalMinor: 2100n,
      paidLineCount: 1,
    },
  ]
);

assert.deepEqual(
  checked.candidate,
  checked.legacy
);

const pendingOnly: readonly RawLine[] = [
  {
    lineId: "L-500",
    customerId: "C-777",
    units: 1,
    unitPriceMinor: "500",
    status: "PENDING",
  },
];

assert.deepEqual(
  runDifferential(pendingOnly).candidate,
  []
);

assert.deepEqual(
  runDifferential([]).candidate,
  []
);
```

Also test invalid inputs:

```typescript
assert.throws(() => runDifferential([
  fixture[0],
  fixture[0],
]), /duplicate lineId/);

assert.throws(() => runDifferential([
  { ...fixture[0], units: 1.5 },
]), /units/);

assert.throws(() => runDifferential([
  { ...fixture[0], unitPriceMinor: "001500" },
]), /unitPriceMinor/);

assert.throws(() => runDifferential([
  { ...fixture[0], status: "REFUNDED" },
]), /status/);
```

These rejections happen in the **shared input validator**. That is valid contract enforcement, yet never log them as "candidate mismatches"—neither implementation actually ran.

## 15. Intentional Bug: Forgetting to Multiply by `units`

A classic SoA refactor bug:

```typescript
// BUG: reads price while forgetting to multiply by quantity.
// Shown here for illustration; do not use in real candidate.
runningTotal += c.pricesMinor[i];
```

On fixture `L-100` (`units=2`), the candidate undercounts `C-001` by 1,500 minor units.

Field-level diffing catches it immediately:

```text
path: "$[0].totalMinor"
legacy:   "5000"
candidate:"3500"
```

**Lesson learned:** a golden suite where every line has `units=1` **cannot catch this bug**. Test corpora must exercise distinct branches: `units > 1`, `amount = 0`, multiple lines per group, non-`PAID` statuses, and large integers.

### 15.1. Bugs Masked by Global Totals

If two lines from two customers **swap their `customerId` mapping**, the global total across all customers stays unchanged. Global sums are insufficient; compare per-ID and per-group.

### 15.2. Bugs Masked by `Map`

If a candidate emits two `C-001` groups, stuffing outputs into a `Map` overwrites one group. Comparators must check duplicates **before** canonicalization.

## 16. Testing Data Variations: Empty, Invalid, and Boundary Cases

A solid corpus covers at minimum:

| Case | Why It Matters |
| --- | --- |
| Empty array | Must not emit fake zero groups |
| One `PAID` row | Basic sum/count |
| One `PENDING`/`VOID` row | Must not create a group with zero `PAID` rows |
| Multiple `PAID` rows for one customer | Accumulation and group merging |
| Two customers with equal totals | Never conflate IDs |
| Reordered rows | Input-order independence |
| Multiple groups | Group boundaries and sorting |
| `unitPriceMinor="0"` | Valid zero price still counts a `PAID` row |
| `units > 1` | Catches missing multiplication |
| `units = 1_000_000` | Typed-array upper bounds |
| 18-digit amounts | Verifies exact `bigint`, no `Number` overflow |
| Duplicate `lineId` | Rejected prior to reduction |
| Unknown status | Never silently treated as `VOID` |
| Missing vs. explicit `null` | Explicit error policy |
| Float/`NaN`/`Infinity` in `units` | Rejected |
| Leading zeros / negative amounts | Rejected per contract |
| Large valid datasets | Resource and batch boundaries |
| `N` not divisible by chunk size | Tails and off-by-one errors |
| Repeated customer keys | Exercises distinct hash/sort paths |
| Unicode or malformed IDs | Rejected per example contract |

Not every dataset must contain everything at once. Combine **small diagnostic fixtures**, **seeded data generators**, and **representative performance workloads**.

## 17. Metamorphic Tests: Comparing Relations Without Precomputing Every Output

*Metamorphic testing* checks that transforming an input changes the output according to a known rule.

For our aggregation:

### 17.1. Permuting Rows Must Not Change Totals

When rows carry independent business IDs and sums use exact integers, every permutation of the same valid rows must yield the exact same summary.

```typescript
const reversedFixture = [...fixture].reverse();

const normal = runDifferential(fixture);
const reversed = runDifferential(reversedFixture);

assert.deepEqual(
  normal.candidate,
  reversed.candidate
);
assert.deepEqual(
  normal.legacy,
  reversed.legacy
);
```

**Never apply this property to order-dependent event streams** or floating-point reductions where the contract requires bitwise-identical input-order summation.

### 17.2. Adding `PENDING` Lines Must Not Change Totals

```typescript
const withPending: readonly RawLine[] = [
  ...fixture,
  {
    lineId: "L-999",
    customerId: "C-001",
    units: 100,
    unitPriceMinor: "999999",
    status: "PENDING",
  },
];

assert.deepEqual(
  runDifferential(withPending).candidate,
  runDifferential(fixture).candidate
);
```

This holds only because the contract states **only `PAID` is summed**. Systems counting *all lines* or fraud signals need a different property.

### 17.3. Splitting Batches and Merging Partials

In this example, when each batch holds disjoint `lineId`s and a reducer merges partials per customer via **`bigint` addition** and count addition, the merged output equals full-dataset aggregation.

Conditions:

- Never sort/limit prior to merging in a way that drops rows.
- Never overflow `number` or narrow typed arrays.
- Never drop groups or duplicate IDs on join.
- Preserve global `lineId` uniqueness across batches.
- All partials share currency and semantics.

This is a key property when migrating single-threaded legacy code to batched or parallel SoA.

## 18. Never Confuse Differential Testing with Performance Benchmarking

Separate two phases:

### Phase A — Prove Semantics

```text
Same input + validation
   → legacy output
   → candidate output
   → canonical compare + independent assertions
   → mismatch count = 0 on selected corpus
```

### Phase B — Measure Real Cost

```text
Same representative workload
   → measure legacy end-to-end cost
   → measure candidate end-to-end cost
   → compare p50/p95/p99, allocations, GC, CPU, memory
   → verify correctness hashes/mismatch rates
```

Never optimize by:
- Skipping validation on candidate while keeping it on legacy.
- Running legacy against a DB and candidate against warm RAM.
- Comparing random lookups against sequential scans.
- Omitting SoA pack/project cost from end-to-end numbers.
- Rounding money to `number` for SIMD without business approval.
- Skipping invalid rows to reduce work.

**A candidate earns replacement only when it preserves the contract, meets operational targets, and introduces no new boundary risks.**

## 19. When Both Implementations Take Mutable State: Input Isolation Is Mandatory

Our aggregate example used `readonly Line[]` with frozen rows, so neither reduction mutated `Line`. In real codebases, legacy code may:

- Sort arrays **in place**.
- Mutate counters or statuses inside records.
- Attach cached metadata onto objects.
- Dequeue processed items from queues.
- Reuse buffers and overwrite bytes.
- Hold references to external mutable state.

Running legacy before candidate on **the same object graph** lets the candidate observe mutated data. Resulting `MATCH` or `MISMATCH` outcomes then prove nothing about identical inputs.

### 19.1. A Flawed Setup

```typescript
const mutableRows = [
  { id: "A", value: 3 },
  { id: "B", value: 1 },
];

// A legacy implementation mutating its input:
function legacySortInPlace(
  rows: { id: string; value: number }[]
) {
  rows.sort((a, b) => a.value - b.value);
  return rows.map(x => x.id);
}

const a = legacySortInPlace(mutableRows);
const b = mutableRows.map(x => x.id);

// b sees the already-sorted array, not the original input.
```

### 19.2. Isolation Strategies

1. **Make both functions pure transformations:** best whenever feasible.
2. **Read the same immutable snapshot** with guaranteed lifetime/ownership.
3. **Clone intentionally** per schema, including nested objects, arrays, maps, and buffers.
4. **Boot two state machines independently from the same serialized snapshot.**
5. For async sources, **lock versions, offsets, and external facts**.

`structuredClone` handles many JS types, yet cannot clone arbitrary objects, resources, functions, transfer semantics, or hidden external state. For typed arrays and shared buffers, account for cloning, transfer, `SharedArrayBuffer`, and aliasing. A cleaner pattern is **decoding raw DTOs into two separate states** at a controlled boundary.

### 19.3. Copying Increases Overhead

In production shadow mode, cloning a 200 MB payload per request may be prohibitive. Alternatives:

- Share an ownership-managed immutable/read-only handle.
- Shadow-test a **sampled subset** or small batches.
- Partition inputs and verify per-partition checksums/invariants.
- Copy only fields required by the contract.
- Reuse immutable record/columnar snapshots already built in the pipeline.

Regardless, snapshot optimizations **must never let the two paths read different states**.

## 20. Error Outcomes Are Also Part of the Contract

The simple `runDifferential` in section 13 did not catch exceptions separately; if either throws, the runner aborts before comparing outcomes.

Production runners usually model a union:

```typescript
type Outcome<T> =
  | Readonly<{ kind: "success"; value: T }>
  | Readonly<{
      kind: "error";
      code: string;
      retryable: boolean;
    }>;

type ComparedOutcome =
  | Readonly<{ kind: "match" }>
  | Readonly<{
      kind: "mismatch";
      category: string;
      evidence: readonly string[];
    }>
  | Readonly<{
      kind: "inconclusive";
      reason: string;
    }>;
```

### 20.1. Keep Errors and Mismatches Distinct

| Legacy | Candidate | Interpretation |
| --- | --- | --- |
| Success A | Success B, equivalent | Match |
| Success A | Success B, different value | Value mismatch |
| Success | Validation error | Error mismatch or expected contract change |
| Validation error X | Validation error X | Potential error-policy match |
| Retryable timeout | Success | Unclear snapshot parity; classify accordingly |
| Deadline exceeded | Deadline exceeded | Does not prove equivalence |
| Missing source snapshot | Output present | Inconclusive |
| Candidate crash | Legacy success | Block rollout, diagnose crash |
| Both fail | Different error codes/retryability | Potential error mismatch |

Do not compare full error message strings, which vary with stack traces, IDs, or addresses. Compare **error codes/categories** and **retryable flags** per contract.

### 20.2. A Wrapper for Pure Computations

```typescript
function capture<T>(
  fn: () => T
): Outcome<T> {
  try {
    return { kind: "success", value: fn() };
  } catch (error) {
    if (error instanceof Error) {
      return {
        kind: "error",
        code: error.name,
        retryable: false,
      };
    }
    return {
      kind: "error",
      code: "UNKNOWN_THROWN_VALUE",
      retryable: false,
    };
  }
}
```

This wrapper is illustrative: `Error.name` is coarse for production contracts. Real systems use stable `code` fields and never lump programming bugs together with input validation errors.

### 20.3. Timeouts Must Also Respect Cancellation

`Promise.race([task, timeout])` stops awaiting without canceling background compute or I/O. In shadow mode, orphaned timed-out tasks inflate queues, CPU, memory, and pin input snapshots.

Enforce `AbortSignal`s, in-flight caps, cleanup, and ownership. A candidate timing out beyond budget is operational evidence against it—**never count timeouts as matches**.

## 21. Stateful Differential Testing: Comparing State-Transition Traces

For pure aggregates, comparing final outputs largely suffices. For state machines, verify **command order and intermediate states over time**.

Example internal wallet:

```text
initial balance = 1000
CREDIT 200
DEBIT 500
DEBIT 800
```

If negative balances are forbidden, the proper trace is:

```text
after CREDIT 200: 1200 (success)
after DEBIT 500:   700 (success)
after DEBIT 800:   700 (rejected: insufficient funds)
```

A candidate that sums all commands first and checks balance at the end might briefly go negative or reject the wrong command, even though `+200 - 500 - 800` is arithmetically deterministic.

### 21.1. Checkpoints to Compare

- Response/error **after every command**.
- State hashes/snapshots after commits or checkpoints.
- Domain events with accurate sequences, IDs, and causation.
- Non-negative balance invariant at every step.
- Idempotency on duplicate command keys.
- Zero side effects from shadow candidates.
- Error behavior on invalid commands.

**Never shuffle command streams for locality** when operations are non-commutative.

### 21.2. A Minimal Reference State Machine

```typescript
type WalletCommand = Readonly<{
  commandId: string;
  kind: "CREDIT" | "DEBIT";
  amountMinor: bigint;
}>;

type WalletStep = Readonly<{
  commandId: string;
  accepted: boolean;
  balanceMinor: bigint;
}>;

function referenceWallet(
  initialMinor: bigint,
  commands: readonly WalletCommand[]
): readonly WalletStep[] {
  if (initialMinor < 0n) {
    throw new Error("initialMinor must not be negative");
  }

  const seen = new Set<string>();
  let balance = initialMinor;
  const trace: WalletStep[] = [];

  for (const c of commands) {
    if (
      c.commandId.length === 0 ||
      typeof c.amountMinor !== "bigint" ||
      c.amountMinor <= 0n
    ) {
      throw new Error("Invalid wallet command");
    }

    if (seen.has(c.commandId)) {
      throw new Error("Duplicate command ID in example");
    }
    seen.add(c.commandId);

    const next = c.kind === "CREDIT"
      ? balance + c.amountMinor
      : c.kind === "DEBIT"
        ? balance - c.amountMinor
        : null;

    if (next === null) {
      throw new Error("Unknown command kind");
    }

    const accepted = next >= 0n;
    if (accepted) balance = next;

    trace.push({
      commandId: c.commandId,
      accepted,
      balanceMinor: balance,
    });
  }

  return trace;
}
```

Test:

```typescript
assert.deepEqual(
  referenceWallet(1000n, [
    { commandId: "CMD-1", kind: "CREDIT", amountMinor: 200n },
    { commandId: "CMD-2", kind: "DEBIT", amountMinor: 500n },
    { commandId: "CMD-3", kind: "DEBIT", amountMinor: 800n },
  ]),
  [
    { commandId: "CMD-1", accepted: true, balanceMinor: 1200n },
    { commandId: "CMD-2", accepted: true, balanceMinor: 700n },
    { commandId: "CMD-3", accepted: false, balanceMinor: 700n },
  ]
);
```

This example uses `bigint` and assumes a single currency/unit. It does **not** implement real money, overdrafts, concurrency, DB transactions, or command-replay idempotency. If real systems allow replaying duplicate commands, the contract must specify caching results by `commandId` or equivalent semantics rather than copying this demo rule verbatim.

### 21.3. Compare Full Traces, Not Just Final Balances

Two implementations can both finish at `balance=700` while one erroneously emitted `WithdrawalAccepted` and rolled it back silently—external consumers already saw the event. Final state alone **is insufficient**. Compare per-step accepted/rejected flags, event lists, versions, and published outputs.

## 22. Shadow Execution: Run Candidate Without Doubling Side Effects

*Shadow mode* normally means production uses legacy outputs while the candidate runs on the same logical request and emits only **diagnostic outcomes**.

```mermaid
flowchart LR
    R["Validated request + snapshot"] --> L["Legacy path"]
    R --> S["Candidate shadow: compute only"]
    L --> P["Authorized database commit / user response"]
    L --> C["Safe result comparison"]
    S --> C
    C --> M["Metrics + redacted mismatch event"]
```

**Never allow shadow candidates to:**

- Send emails, SMS, or webhooks a second time.
- Charge or refund payments a second time.
- Write real DB rows outside an isolated comparison store.
- Publish events to the production event bus.
- Update business-impacting counters/analytics as if they were real requests.
- Mint external resources or IDs visible to other systems.

### 22.1. Separate Computation from Effects at the Interface

```typescript
type PlannedEffect = Readonly<{
  kind: "UPDATE_LEDGER" | "EMIT_EVENT";
  targetId: string;
  amountMinor: string;
}>;

type ComputedDecision = Readonly<{
  approved: boolean;
  nextStateVersion: number;
  effects: readonly PlannedEffect[];
}>;

interface EffectExecutor {
  commit(
    expectedRevision: number,
    decision: ComputedDecision
  ): Promise<void>;
}
```

Both implementations produce `ComputedDecision` values for the comparator. **Only one** authorized path invokes `EffectExecutor.commit`.

For external-state systems, stub/mock the effect executor, use a sandbox, or **plan effects without executing**. Verify that even candidate loggers/metrics do not emit sensitive side effects.

### 22.2. Event IDs and Timestamps May Be Nondeterministic

If each path generates random event IDs and `Date.now()`, outputs differ despite identical business decisions. Handle this by:

- Passing a fixed `logicalNow` and deterministic ID seed to both.
- Comparing event types, keys, payloads, and causation per contract while tagging non-semantic fields.
- Ignoring random event IDs only if genuinely **outside** contract/idempotency rules.
- Never stripping timestamps or sequences when meaningful for audits.

Never "normalize" by erasing differing fields until tests turn green.

## 23. Database Isolation: Same Snapshot or Inconclusive

If legacy queries at \(t_1\) and candidate queries at \(t_2\), the database may mutate in between.

```text
T1 legacy:    reads order status=PAID, revision=18
T2 writer:    updates status=VOID, revision=19
T3 candidate: reads order status=VOID, revision=19
```

Differing outputs are **accurate for their respective snapshots**, not proof of a candidate bug.

### 23.1. Isolation Strategies

- Load **one validated dataset** and pass it to both engines in the same request.
- Share one consistent DB snapshot/transaction where supported.
- Persist versioned, hashed replay inputs under security policies.
- Compare projections at identical **source revisions/offsets**.
- For event logs, replay both from identical initial states and ordered event streams.
- For external services, pin versions/snapshots of exchange rates, policies, and model weights.

### 23.2. Multiple Queries Do Not Automatically Share One Snapshot

A single SQL join and two separate SQL queries behave differently across transaction isolation levels. Specifically, in PostgreSQL `READ COMMITTED`, each statement observes a fresh snapshot, whereas `REPEATABLE READ` holds one snapshot. Verify isolation rules for your actual DBMS rather than assuming.

### 23.3. Long-Pinned Snapshots Carry Cost

If a slow shadow candidate pins a database snapshot/transaction for minutes, it strains MVCC version retention, connection pools, and vacuuming. Never introduce leaks or latency just to compare; set tight execution and memory budgets.

## 24. Eventual Consistency and Late-Arriving Results

In systems with asynchronously updated read models or search indexes:

```text
Source event offset: 1000
Read model A applied through: 1000
Read model B applied through: 990
```

An immediate A/B check reports differences due to **differing watermarks**, not an implementation bug.

### 24.1. Compare at Matching Versions

Metadata to record may include:

```text
sourceSchemaVersion
sourceRevision / eventOffset
aggregateId
eventSequenceRange
policyVersion
snapshotAsOfUtc
candidateBuildVersion
comparatorVersion
```

Not every system has a single global offset. Multi-partition logs need vector watermarks or per-partition checkpoints; never invent a single scalar offset if it cannot express consistency.

### 24.2. Late Events and Reordering

When systems permit late events, define a policy:

- Compare once both sides reach matching watermarks.
- Allow a defined *settling* window.
- Record `INCONCLUSIVE` when comparable versions are unavailable.
- Compare stabilized projections while still checking event handling and ordering rules per contract.
- Compare per-aggregate sequences whenever ordering matters.

**Never invent a "time tolerance" to excuse mismatches** when an app is dropping events or double-counting amounts.

## 25. Advanced Metamorphic Tests: Batch Splitting, Worker Counts, and Ordering

For exact per-key integer aggregations, define a merge operation:

\[
\operatorname{merge}((s_1,c_1),(s_2,c_2))
=(s_1+s_2,c_1+c_2).
\]

Because arbitrary-precision `bigint` addition is associative and commutative (no fixed-width integer wraparound), we can test:

1. One batch with all rows.
2. Two batches with disjoint lines.
3. `N` batches of sizes `1, 3, 7, 64, 1024`.
4. Batch sizes hitting vector tails `N = kW ± 1` if the candidate vectorizes.
5. Reversed batch orders and merged partials.
6. Increasing worker counts over identical snapshots and disjoint partitions.

**Note:** `paidLineCount` is a JS `number`; if counts could approach `Number.MAX_SAFE_INTEGER`, use `bigint` or enforce bounds. In our demo of at most 200,000 rows, `number` is safe.

### 25.1. When Is This Property Invalid?

- Floating-point reductions with differing orderings (not bitwise identical).
- Stateful event streams with order-dependent transitions.
- Top-K queries without keeping enough per-partition candidates before merging.
- Deduplication across partitions lacking a global ID set.
- Computing medians by summing partial medians.
- Transformations using unpinned randomness, wall-clock time, or external lookups.

**Metamorphic relations must derive from business/algorithm contracts**, not convenience for passing tests.

### 25.2. SoA/ECS Needs Explicit Mapping Tests

An operation stream might run:

```text
spawn E1
spawn E2
spawn E3
despawn E2
update Position(E3)
add Velocity(E1)
serialize world
```

An ECS may swap `E3` into `E2`'s freed row. Comparators must key by **entityId / generation / component type**, never by dense row index.

Comparing only total `Position.x` misses swapped positions between `E1` and `E3`. Compare per-entity component values.

## 26. ECS Differential Testing: From Object Entities to Archetype Chunks

A common migration:

```text
Legacy:
  Map<EntityId, {
    position?: Position,
    velocity?: Velocity,
    health?: Health
  }>

Candidate:
  archetype registry
  → chunks
  → dense columns Position/Velocity/Health
  + entityId -> chunk/row/generation index
```

### 26.1. Observable Contract

Every live entity ID must have:

- Accurate generation and live/dead status.
- Accurate component signature.
- Accurate values for every component.
- Accurate parent/target IDs where relations exist.
- Accurate query results such as "all entities with Position+Velocity."
- Zero stale entities after despawn.
- Zero half-mutated world states before structural-change barriers.

### 26.2. Compare Snapshots by Stable ID

```typescript
type EntitySnapshot = Readonly<{
  id: number;
  generation: number;
  position: Readonly<{ x: number; y: number }> | null;
  velocity: Readonly<{ x: number; y: number }> | null;
}>;

function orderEntitySnapshots(
  entities: readonly EntitySnapshot[]
): readonly EntitySnapshot[] {
  const ids = new Set<string>();

  for (const e of entities) {
    const key = e.id + ":" + e.generation;
    if (ids.has(key)) {
      throw new Error("Duplicate entity snapshot: " + key);
    }
    ids.add(key);
  }

  return [...entities].sort(
    (a, b) => a.id - b.id || a.generation - b.generation
  );
}
```

This is an illustrative canonicalizer. Production snapshots must validate ID ranges, component fields, `NaN`/`Infinity` policies, references, and **forbid two generations of the same slot coexisting if prohibited**. Avoid string keys like `id:generation` for database joins if encodings can collide; for validated non-negative integers, construct an explicit tuple key.

### 26.3. Tests Must Exercise Structural Churn

- Empty world.
- One entity per signature.
- Many archetypes, small and large chunks.
- Full chunks and one-short-of-full chunks.
- Despawning from middle, end, and start of chunks.
- Swap-and-pop followed by updating the relocated entity.
- Reusing an entity index with an incremented generation.
- Adding/removing components concurrently across barriered systems.
- Snapshotting while readers remain active.
- Multi-frame simulations, not single frames.

Static worlds where all entities share one archetype miss structural migration bugs.

## 27. SIMD and Floating Point: Comparing Without False Alarms

In floating-point math, SIMD or parallel reductions alter summation order:

\[
(a+b)+c \ne a+(b+c)
\]

for finite floats due to rounding. Therefore:

- For **money** and exact integers: demand exact equality per integer/decimal contract.
- For **physics positions** and numeric approximations: apply explicitly defined tolerances.
- For **bit-exact serialization** or reproducibility: if the contract demands identical bits, never hide diffs behind tolerances.
- For **`NaN`/`Infinity`**: define explicit rules rather than letting them pass normal numeric comparators.

### 27.1. Float Comparator Avoiding Common Traps

```typescript
function closeFloat(
  a: number,
  b: number,
  absTol: number,
  relTol: number
): boolean {
  if (
    !Number.isFinite(absTol) ||
    !Number.isFinite(relTol) ||
    absTol < 0 ||
    relTol < 0
  ) {
    throw new RangeError("Invalid tolerance");
  }

  if (Object.is(a, b)) return true;

  if (!Number.isFinite(a) || !Number.isFinite(b)) {
    return false;
  }

  const diff = Math.abs(a - b);
  const scale = Math.max(Math.abs(a), Math.abs(b));

  return diff <= Math.max(absTol, relTol * scale);
}
```

**Limitation:** for huge magnitudes, `a - b` may overflow to `Infinity`; the comparator conservatively returns `false` unless exactly equal. If `relTol * scale` overflows to `Infinity` from huge tolerances, bound tolerance and data ranges in production. Never compare arbitrary out-of-range numbers under loose tolerances just to force matches.

### 27.2. Choose Tolerances Based on Units

Suppose `Position` is in meters:

```typescript
// Use only when the domain approves this threshold.
const positionEqual = closeFloat(
  legacyPositionX,
  candidatePositionX,
  1e-6, // 1 micrometer in meters
  1e-8
);
```

Astronomical coordinates, screen pixels, and real-time simulations require different tolerances. **Error bounds are part of the model contract**, not dials to turn benchmarks green.

### 27.3. Avoid "Relative Tolerance Only" Near Zero

Near zero, relative differences blow up or divide by zero. That is why the formula combines **absTol OR relTol**. Test:

- Both equal to `0`.
- `-0` vs. `+0` per policy.
- Very small values near zero.
- Opposite-signed values.
- Very large magnitudes.
- `NaN` and `Infinity`.
- Errors just inside and just outside tolerance.

### 27.4. Drift Accumulation Across Many Frames

Tiny per-frame float differences can compound over 10,000 frames into large divergence. Compare:

- Per-frame error.
- State error after `N` frames.
- Conservation bounds (energy/mass) and physical invariants.
- Sensitivity to perturbations.
- Branch divergence when values cross thresholds.

A per-step `< 1e-6` check does not prove long-horizon simulation equivalence.

## 28. Seeded Test Data Generation for Reproducing Mismatches

Handwritten cases explain well yet miss combinations. A deterministic generator exercises varied customers, lines, statuses, and quantities.

### 28.1. Simple PRNG for the Demo

```typescript
class SeededRandom {
  private state: number;

  constructor(seed: number) {
    if (
      !Number.isSafeInteger(seed) ||
      seed < 0 ||
      seed > 0xffff_ffff
    ) {
      throw new RangeError("Invalid seed");
    }

    this.state = (seed >>> 0) || 0x9e37_79b9;
  }

  next(): number {
    let x = this.state;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.state = x >>> 0;
    return this.state / 0x1_0000_0000;
  }

  int(limitExclusive: number): number {
    if (
      !Number.isSafeInteger(limitExclusive) ||
      limitExclusive <= 0
    ) {
      throw new RangeError("Invalid limitExclusive");
    }

    return Math.floor(this.next() * limitExclusive);
  }
}
```

This PRNG is **not for security**; scaling continuous samples to integers introduces slight modulo bias in some ranges. Its purpose is deterministic seed replay, not cryptographic tokens.

### 28.2. Valid Transaction Line Generator

```typescript
function generatedLines(
  seed: number,
  lineCount: number,
  customerCount: number
): readonly RawLine[] {
  if (
    !Number.isSafeInteger(lineCount) ||
    lineCount < 0 ||
    lineCount > 200_000 ||
    !Number.isSafeInteger(customerCount) ||
    customerCount < 1 ||
    customerCount > 10_000
  ) {
    throw new RangeError("Invalid generator parameters");
  }

  const rng = new SeededRandom(seed);
  const rows: RawLine[] = [];

  for (let i = 0; i < lineCount; i++) {
    const customer = rng.int(customerCount);
    const mode = rng.int(10);

    rows.push({
      lineId: "L-" + String(i).padStart(6, "0"),
      customerId: "C-" + String(customer).padStart(5, "0"),
      units: 1 + rng.int(100),
      unitPriceMinor: String(rng.int(1_000_000)),
      status: mode < 7
        ? "PAID"
        : mode < 9
          ? "PENDING"
          : "VOID",
    });
  }

  return rows;
}
```

Differential comparison across multiple seeds:

```typescript
for (const seed of [1, 2, 3, 42, 2026, 9999]) {
  const rows = generatedLines(seed, 5000, 250);
  const comparison = runDifferential(rows);

  assert.equal(
    comparison.match,
    true,
    "Mismatch at seed=" + seed
  );
}
```

**Generator limits:** IDs are roughly uniform, statuses are uncorrelated with popularity, there is no long-tail money distribution, and it models neither real event ordering nor concurrent mutations. For production forecasting, generate from a **workload profile** capturing skew, correlations, payload sizes, hot keys, and time; here, the generator hunts **correctness bugs** across diverse valid combinations.

### 28.3. Seeded Generation Does Not Replace Independent Oracles

Even 100,000 random inputs may never hit a customer with 0 paid lines, an 18-digit amount, duplicate IDs, or tricky sort boundaries. Keep **hand-crafted edge cases**, property tests, and seeded runs together; never expect pure randomness to hit every rare edge.

## 29. Shrinking Counterexamples to Find Root Causes

When a 50,000-row test fails, debugging a 100 MB log is painful.

*Shrinking* finds a **smaller input that still reproduces the mismatch**, e.g.:

```text
Initial:
  50,000 rows, mismatch on C-123

After dropping unrelated rows:
  4 rows for C-123

Minimal:
  L-44, C-123, units=2, price=1500, PAID
```

With one line having `units=2`, the bug where the candidate forgot to multiply by quantity jumps out immediately.

### 29.1. Shrinking Workflow

1. Save **seed, generator version, profile**, and an authorized input copy.
2. Define a deterministic **mismatch predicate** free of timing/side-effect dependencies.
3. Drop half the rows; if the mismatch persists, keep shrinking the remaining half.
4. Shrink numeric magnitudes, string lengths, and status combinations.
5. Preserve schema validity, uniqueness, references, and data dependencies.
6. Verify the minimal case against the golden oracle.
7. Add the minimized case to the regression corpus.

### 29.2. Never Shrink in Ways That Break Event Order

In a stateful trace, deleting an account-creation command invalidates subsequent commands and triggers unrelated mismatches. Shrinkers must respect **event dependencies and preconditions** or operate on an operation-sequence model designed for shrinking.

### 29.3. Never Store Sensitive Inputs Broadly

If mismatches appear on production traffic, **data minimization** still applies. Store sanitized field paths, synthetic/replayed inputs, hashes, or snapshots inside ACL-protected, retention-bounded storage—never paste raw customer records into public issue trackers.

## 30. Keyed Output Comparison Instead of Incidental Positions

Section 12's comparator sorted and compared by array index. When key sets differ, positional mismatches cascade noisily.

An improved comparator:

1. Validates both outputs independently.
2. Builds a `key → summary` map **only after verifying key uniqueness**.
3. Takes the union of keys.
4. For each key: checks missing/extra first, then compares fields.
5. Never merges duplicates and never defaults missing keys to zero.
6. Reports total mismatch count plus bounded samples.

### 30.1. Keyed Comparator Example

```typescript
function keyedDiff(
  legacy: readonly Summary[],
  candidate: readonly Summary[]
): readonly Mismatch[] {
  const a = canonicalSummaries(legacy, "legacy");
  const b = canonicalSummaries(candidate, "candidate");

  const am = new Map(a.map(x => [x.customerId, x]));
  const bm = new Map(b.map(x => [x.customerId, x]));

  // Uniqueness was already checked by canonicalSummaries.
  const keys = new Set([
    ...am.keys(),
    ...bm.keys(),
  ]);

  const issues: Mismatch[] = [];

  for (const key of [...keys].sort(compareId)) {
    const x = am.get(key);
    const y = bm.get(key);

    if (x === undefined || y === undefined) {
      issues.push({
        path: "$[" + key + "]",
        legacy: x ? "present" : "missing",
        candidate: y ? "present" : "missing",
      });
      continue;
    }

    if (x.totalMinor !== y.totalMinor) {
      issues.push({
        path: "$[" + key + "].totalMinor",
        legacy: x.totalMinor.toString(),
        candidate: y.totalMinor.toString(),
      });
    }

    if (x.paidLineCount !== y.paidLineCount) {
      issues.push({
        path: "$[" + key + "].paidLineCount",
        legacy: String(x.paidLineCount),
        candidate: String(y.paidLineCount),
      });
    }
  }

  return issues;
}
```

**Note:** this illustrative version builds the entire `issues` array, suitable for small unit tests. A production shadow runner should cap samples, aggregate counts by category, and stream diff batches—never logging millions of keys or raw fields.

### 30.2. Keep Keys in Their Proper Domain

If record IDs can contain arbitrary characters, interpolating IDs into `$[key]` makes logs ambiguous. Good logging emits structured `entityKey` and `field` properties while hashing/redacting sensitive values per policy.

### 30.3. Never Drop Zero Groups Arbitrarily

If the contract requires every customer to emit `totalMinor=0` even with zero `PAID` lines, the comparator must not drop zero groups. In our example, groups appear only when `PAID` lines exist—including zero-priced `PAID` lines—so `totalMinor=0, paidLineCount >= 1` **differs** from an absent customer.

## 31. Differential Testing at Serialization Boundaries

Even when both reducers compute exact `bigint`s, the DTO/wire layer can diverge.

```typescript
type SummaryDto = Readonly<{
  customerId: string;
  totalMinor: string;
  paidLineCount: number;
}>;

function toDto(s: Summary): SummaryDto {
  return {
    customerId: s.customerId,
    totalMinor: s.totalMinor.toString(),
    paidLineCount: s.paidLineCount,
  };
}
```

Another candidate casting `Number(s.totalMinor)` into a JSON number **loses precision** past \(2^{53}-1\), even though its upstream reducer computed accurately.

### 31.1. Compare at Every Boundary

```text
Raw input
  → decode/validate
  → domain compute
  → domain output
  → DTO projection
  → JSON/binary encoding
  → network response
```

Compare at:

- **Domain output:** catches algorithm/grouping bugs.
- **DTO output:** catches missing fields/units/versions.
- **Encoded bytes:** catches canonicalization/endianness bugs where contracted.
- **Consumer observable behavior:** catches post-decode misinterpretation.

This pinpoints exactly which layer altered data when a mismatch occurs.

### 31.2. SQL and Java/TypeScript Must Share Numeric Semantics

If legacy aggregates run in SQL `NUMERIC`, while candidates run in TypeScript `bigint` or Java `BigDecimal`/`BigInteger`, verify:

- String vs. numeric inputs, scale, and rounding.
- `SUM` over `NULL` or empty groups.
- Fixed-width `INTEGER`/`BIGINT` overflows.
- Currency and exchange-rate versions.
- Timestamp resolution, timezones, and filter bounds.
- Collation, Unicode, and ID comparisons.
- Group cardinality under 1:N `JOIN`s.

A **SQL JOIN fanout mismatch** can masquerade as a candidate bug; use an **independent golden oracle** to identify which side is wrong.

## 32. Phased Rollout: Offline → Shadow → Canary → Cutover

Safe migration stacks multiple layers of evidence.

### 32.1. Phase 1 — Offline Corpus

- Hand-calculated fixtures and invalid inputs.
- Property and metamorphic tests.
- Seeded random data across multiple distributions.
- Contract-level output comparisons.
- Test-environment memory and latency comparisons.
- Resolve all unexplained mismatches before advancing.

### 32.2. Phase 2 — Read-Only Shadow

- Legacy still controls responses and commits.
- Candidate receives **the exact same validated input/snapshot** on sampled requests.
- Candidate emits **zero** business side effects.
- Compare outcomes, schema versions, invariants, and errors.
- Collect categorized counters respecting privacy and cardinality limits.
- Enforce CPU/heap/timeout caps so shadow never degrades the primary path excessively.

### 32.3. Phase 3 — Canary

Route a small share of requests, tenants, or chunks to the candidate once:

- Contracts and monitoring are in place.
- Safe fallback exists.
- Data-format and write compatibility are verified.
- Schema evolution/rollout plans exist.
- Clear rollback/roll-forward decisions are defined.
- Canary traffic has representative profiles rather than only easy requests.

### 32.4. Phase 4 — Ramp Up and Cutover

- Gradually ramp candidate traffic under observation gates.
- Watch mismatch rate, error rate, p95/p99, DB/CPU/GC, and correctness KPIs.
- Maintain shadow sampling or rollback windows where valuable.
- Remove legacy paths only after proving consumer/data compatibility and monitoring stability.

### 32.5. Shadow Does Not Prove Side-Effect Parity

In shadow mode, the candidate never actually commits, so it **has not proven** it handles retries, transaction conflicts, outbox publishing, or network failures accurately in production. Use dedicated integration tests and controlled canaries for those effects.

## 33. Canaries Must Watch Selection Bias

Testing the candidate only on simple requests yields low mismatch rates that mean nothing for complex traffic.

Stratify across:

| Axis | Examples |
| --- | --- |
| Volume | Small/medium/large batches, long-tail payloads |
| Tenant/customer skew | Hot vs. cold keys, large tenants |
| Schema version | Historical vs. new records |
| Time | Peak/off-peak, timezone boundaries |
| Domain state | `PAID`/`PENDING`/`VOID`/`REFUNDED` if supported |
| Access pattern | Sequential/batch/random, active masks |
| ECS state | Dense/sparse archetypes, structural churn |
| Concurrency | Contended vs. disjoint updates |
| Error path | Validation rejects, timeouts, retries, cancellation |
| Environment | CPU architecture, runtime version, DB setup |

You need not copy raw production PII for representation: use **approved aggregate distributions** and synthetic fixtures. When sampling shadow traffic, verify sampling does not exclude failing, slow, or special customer cohorts.

### 33.1. Pitfall: Sampling Only Successful Requests

If legacy times out before producing a result and the runner shadows only successful requests, shadow never sees failure paths. "Zero mismatches" then applies only to **the selected subset**, skipping the riskiest paths.

### 33.2. Shadow Overhead Is Also a Metric

Even without controlling responses, shadow consumes CPU, RAM, and DB queries and can raise legacy latency. Track:

- Shadow start, completion, and timeout rates.
- In-flight shadow tasks and queue depth.
- Added CPU, heap, and external buffers.
- Added DB and network reads.
- Legacy p95/p99 before vs. after enabling shadow.
- Sample coverage per workload group.

Never enable 100% shadow traffic if production lacks headroom.

## 34. Metrics and Stop / Phase-Transition Criteria

Metrics tagged with `candidateBuildVersion`, `comparatorVersion`, `schemaVersion`, and profile category can include:

| Metric | Meaning |
| --- | --- |
| `compare_attempts` | Pairs scheduled for comparison |
| `compare_completed` | Both outcomes captured on matching snapshots |
| `matches` | Pairs satisfying the contract |
| `value_mismatches` | Per-ID/per-field value differences |
| `missing_or_extra` | Cardinality/key mismatches |
| `error_mismatches` | Divergent success/error semantics |
| `inconclusive` | Incomparable pairs, tracked separately |
| `candidate_timeouts` | Candidate exceeded budget |
| `shadow_queue_depth` | Backlog risk |
| `sample_coverage` | Share of each workload category covered |
| `latency_p50/p95/p99` | Per-path and end-to-end latency |
| `allocations/GC/memory` | Cost of the new representation |
| `side_effect_count` | Verifies only one path commits the right count |
| `invariant_violations` | Broken business invariants |
| `candidate_error_rate` | Operational stability |

### 34.1. Transparent Report Template

```text
Candidate: soa-v4
Comparator: semantic-summary-v2
Source snapshot: checked per request
Attempts:       100000
Completed:       98000
Matches:         97995
ValueMismatch:       3
MissingOrExtra:       2
Inconclusive:       2000
CandidateTimeout:   800 (included in inconclusive per policy)
Decision: BLOCKED — 5 mismatches require investigation
```

These numbers **illustrate report structure only**, not real test results. If the 800 timeouts are already inside the 2,000 inconclusive count, never double-add them to compute denominators.

### 34.2. Computing Mismatch Rate with the Right Denominator

One definition:

\[
r_{\mathrm{mismatch}}
=
\frac{\text{mismatched comparisons}}
{\text{completed comparable pairs}}.
\]

Report alongside:

- `attempted` and `completed`.
- Inconclusive and timeout rates.
- Sample coverage by workload group.
- Time window and build versions.
- Severity per mismatch category.

If 80% of attempts are inconclusive, a mismatch rate over the remaining 20% **cannot certify** the candidate safe for all traffic.

### 34.3. "No Mismatches Seen" Does Not Prove Zero Risk

For \(n\) **independent** trials with zero failures, a common statistical approximation for the 95% upper failure-probability bound is roughly \(3/n\) (*rule of three*) under appropriate assumptions. Yet production requests are rarely **independent**, and hot keys, tenants, or rare-path bugs create severe sampling bias.

Never use this rule to promise absolute certainty; focus on **coverage, worst-case/invariant tests, and approved business criteria**.

## 35. Systematic Diff Analysis: Never Edit the Comparator to Hide Bugs

When a mismatch appears:

1. Verify **both sides used identical snapshots, versions, and policies**.
2. Verify inputs passed identical validation contracts.
3. Classify the category and mismatching field/key.
4. Shrink to the smallest reproducing input.
5. Use an independent oracle or hand calculation to determine which side is wrong.
6. Inspect representation packing, ID mapping, numeric semantics, ordering, and aliasing.
7. Fix the root cause in the implementation.
8. Add a golden/regression case.
9. Re-run the corpus and representative workloads.
10. Modify the comparator only if **the comparison contract itself** was genuinely wrong or incomplete.

### 35.1. Common Investigation Leads

| Symptom | First Hypothesis to Check |
| --- | --- |
| Amount off by an exact multiple of `units` | Forgot to multiply by quantity or double-counted |
| Global total matches, per-customer differs | Wrong key mapping or JOIN fanout |
| Fails only when `N` is not divisible by `W` | SIMD tail/mask bounds |
| Fails only after despawn | ECS swap/row mapping |
| Fails only on huge inputs | Integer overflow or resource limits |
| Fails only near day boundaries | Timezone, precision, or filter boundary |
| Fails only with `null` | Divergent null semantics or defaults |
| Fails only under concurrency | Shared mutable state, races, stale snapshots |
| Fails only across varied batch sizes | Partial aggregation or merge bug |
| Fails only on retries | Side-effect idempotency or duplicate events |
| Fails to reproduce with same seed | External clock/randomness, test leak, race |
| Both paths fail the golden oracle | Shared assumption, validator, or domain bug |

### 35.2. When Is a Difference "Expected"?

Only when backed by:

- Business-owner sign-off on the semantic change.
- Explicit contract/API/schema versioning.
- Consumer compatibility or migration plans.
- Updated golden examples for the new behavior.
- Transparent comparator profiles separating old vs. new.
- Rollout/cutover verification evidence.

**Never build an allowlist ignoring critical fields** merely to shrink mismatch counts.

## 36. Differential Testing Implementation Checklist

| Stage | Verification Questions |
| --- | --- |
| **Contract** | Which outputs require exact equality vs. tolerances? |
| **Identity** | Are keys unique? Does the comparator catch missing/extra/duplicate keys? |
| **Units** | Currency, minor units, timestamp precision, enums, nullability? |
| **Same input** | Do snapshots, versions, offsets, and policies match? |
| **State isolation** | Can legacy or candidate mutate shared data? |
| **Effects** | Are shadow candidates blocked from writes, emails, charges, and events? |
| **Reference** | Is the golden oracle independent of both implementations? |
| **Validation** | Are unknown/missing/invalid inputs handled per policy? |
| **Normalization** | Does normalization drop fields, groups, IDs, or errors? |
| **Error parity** | Are success, reject, retryable, and crash outcomes categorized? |
| **Float/SIMD** | Domain tolerances, `NaN`/`Infinity`, and vector tails tested? |
| **ECS/SoA** | Row mappings, generations, component signatures, ownership checked? |
| **Batching** | Do splitting, merging, and reordering preserve semantics? |
| **Concurrency** | Are mutations, snapshots, barriers, retries, and cancellations safe? |
| **Corpus** | Edge cases, seeds, skew, tails, invalids, and goldens included? |
| **Reproducibility** | Are run IDs, builds, seeds, and generator/comparator versions logged? |
| **Metrics** | Match/mismatch/inconclusive, severity, and coverage tracked? |
| **Performance** | Pack/project, CPU, GC, DB I/O, and p95/p99 measured fairly? |
| **Shadow** | Timeouts, in-flight queues, resource budgets, and privacy enforced? |
| **Rollout** | Exit criteria, canary, fallback, and rollback/roll-forward ready? |

A complete workflow preserves **root-cause evidence**, not merely a `testPassed=true` flag.

## 37. Practice Exercises

### Exercise 1: Define an Equivalence Contract

A service migrates from an object array to SoA to compute revenue per customer.

**Task:** list fields requiring exact comparison, fields where representation order may differ, and why currency units must match.

**Hint:** Customer ID, `totalMinor`, `lineCount`; group order may be ignored only if unpromised by the API.

### Exercise 2: Golden Oracle

Using section 7's fixture (two `PAID` lines for `C-001`, one `PAID` line for `C-002`, plus `PENDING`/`VOID` lines):

**Task:** calculate outputs by hand, run `legacyAggregate` and `columnarAggregate`, and explain why a third oracle is needed.

**Hint:** `C-001` = 5000 / 2 lines, `C-002` = 2100 / 1 line; both implementations can share a bug.

### Exercise 3: Catch Forgotten Quantity

A candidate computes `runningTotal += pricesMinor[i]`.

**Task:** craft a minimal input catching the bug; predict the diff path and expected values.

**Hint:** One line with `units=2, price=1500` suffices.

### Exercise 4: Do Not Mask Duplicate IDs

A candidate emits two summaries with the same `customerId`.

**Task:** why is `new Map(output.map(...))` dangerous? Add uniqueness assertions prior to sorting/keyed comparison.

**Hint:** `Map` keeps only the last entry, silently dropping an output row.

### Exercise 5: Missing vs. Zero

A customer has only `PENDING` lines; the candidate emits an extra group `totalMinor=0, paidLineCount=0`.

**Task:** is this equivalent to legacy? Which contract rule decides?

**Hint:** The example creates no group for customers without `PAID` lines; that is an extra group.

### Exercise 6: Large Numbers

A line has an 18-digit price and `units=2`.

**Task:** compare `bigint` against casting to `Number`; why must the comparator also avoid `Number` when logging diffs?

**Hint:** `Number` loses precision past \(2^{53}-1\); use decimal strings in DTOs/logs.

### Exercise 7: Shuffle Property

Permute rows of the fixture while keeping all IDs and values.

**Task:** verify both legacy and candidate return identical summaries. When is permutation invalid?

**Hint:** Order-dependent stateful event streams.

### Exercise 8: Batch Splitting

Split 1,000 rows into 1, 2, 7, and 64 batches, aggregate partials, and merge.

**Task:** write the per-customer merge, compare against full aggregation, and handle cross-batch uniqueness.

**Hint:** Sum totals and counts with exact integers; never merge invalid duplicate raw lines.

### Exercise 9: Error Parity

Legacy returns a validation error while the candidate succeeds by defaulting `null` to zero.

**Task:** classify the mismatch and explain why you must never "normalize" both outcomes to `total=0`.

**Hint:** Error policy is part of the business contract.

### Exercise 10: Mutable Inputs

Legacy sorts in place, then the candidate runs on the same array.

**Task:** propose test isolation and explain why snapshots are required before running either side.

**Hint:** Independent clones/decodes, or immutable input ownership.

### Exercise 11: ECS ID Mapping

A world has `E1, E2, E3`; the candidate despawns `E2` and swaps `E3` into `E2`'s old row.

**Task:** what key must the comparator use, and which fields must be checked post-compaction?

**Hint:** Entity ID + generation, component signatures, and per-entity component values—never dense row indices.

### Exercise 12: SIMD Tail

`W=8`, `N=7, 8, 9, 15, 16, 17`.

**Task:** build a golden scalar reference and check that the vectorized candidate neither drops tail items nor reads past buffer bounds.

**Hint:** Test `N` values straddling multiples of `W`.

### Exercise 13: Float Tolerance

A simulation updates `Position` using `float32` in the candidate and `float64` in legacy.

**Task:** pick physically meaningful abs/rel tolerances and test `NaN`, `Infinity`, near-zero, large magnitudes, and `N` frames.

**Hint:** Never use unbounded tolerances; track accumulated error.

### Exercise 14: Wallet Trace

Run `CREDIT 200`, `DEBIT 500`, `DEBIT 800` starting from balance `1000`.

**Task:** compare every state and `accepted` flag, not just final balance. If the candidate briefly accepted the final debit and rolled back, is it equivalent?

**Hint:** Per-command responses or emitted events may have differed.

### Exercise 15: Shadow Side Effects

An endpoint sends emails and writes to a ledger.

**Task:** design `computeDecision` on both engines with a single `EffectExecutor`; why is sequential dual-write not automatically atomic?

**Hint:** Shadow only computes and compares, never commits.

### Exercise 16: Snapshot Skew

Legacy reads record revision 18; candidate reads revision 19.

**Task:** classify the comparison result and design consistent snapshot/replay handling.

**Hint:** Classify `INCONCLUSIVE` before blaming the candidate.

### Exercise 17: Eventually Consistent Read Models

A applied event offset 1000; B applied offset 990.

**Task:** when may they be compared? With partitioned event logs, what metadata is needed?

**Hint:** Matching source offsets or vector watermarks, plus settling policies.

### Exercise 18: Shrinking

Seed 42 generates 50,000 lines and mismatches on `C-007`.

**Task:** design a shrinker preserving valid schemas, unique IDs, and customer/group dependencies to produce a minimal regression fixture.

**Hint:** Drop unrelated customers first, then reduce lines and numeric magnitudes.

### Exercise 19: Mismatch Rate

10,000 attempted compares, 8,000 completed, 4 mismatches, 2,000 inconclusive.

**Task:** compute mismatch rate over comparable pairs and explain why the incompletion rate must also be reported.

**Hint:** \(4/8000 = 0.05\%\); \(2000/10000 = 20\%\) inconclusive. Insufficient to certify all traffic unconditionally.

### Exercise 20: Canary and Rollback

Candidate passes all offline tests yet p99 latency jumps 35% under peak load and some shadow tasks time out.

**Task:** should you cut over immediately? Propose exit criteria and investigations before ramping traffic.

**Hint:** Correctness is necessary, not sufficient; latency, CPU, memory, queues, timeouts, and fallbacks must all meet SLOs.

## 38. Key Takeaways

**Differential testing two implementations** verifies whether changing algorithms and representations **preserves the data contract and observable behaviors**.

Principles to uphold:

- **Define equivalence before coding:** identity, units, nulls, ordering, error policies, states, and side effects.
- **Compare identical inputs and snapshots:** never let legacy mutate state so the candidate sees a different world.
- **Keep an independent oracle:** differential agreement alone does not prove either side right; pair with golden cases and invariants.
- **Comparators must never mask bugs:** check duplicates/missing/extra before sorting/mapping; never default missing to zero or round money.
- **Separate computation from effects:** shadow candidates compute and compare only—never resend emails, recharge cards, or commit twice.
- **DOP establishes clean boundaries:** validated DTO → domain values → SoA/ECS/batch → output projection, giving clear verification points at every step.
- **Preserve stable identity:** ECS chunk rows move on compaction; entity IDs and generations must never drift.
- **Pick meaningful tolerances:** exact money/integers demand exact equality; float/SIMD tolerances apply only within published domains.
- **Test across layers:** hand fixtures, seeded corpora, property/metamorphic tests, stateful traces, integration, and production shadow/canary.
- **Distinguish `MATCH`, `MISMATCH`, and `INCONCLUSIVE`:** skewed snapshots or missing data never count as successful verification.
- **Benchmark performance after correctness:** SoA/batching/SIMD can accelerate a kernel while adding conversion, I/O, or contention; measure on representative workloads.
- **Conditional rollouts:** maintain coverage, mismatch, error, and latency metrics plus clear fallback/rollback plans before retiring legacy code.

In **DATA_ORIENTED_PROGRAMMING**, the end goal is not forcing objects into arrays at all costs, but **separating the data contract from implementation details and proving changes preserve data meaning**. When two code paths run on identical data, compare under sound rules, and reproduce every mismatch, you gain a solid foundation to balance readability, cache-efficient memory layouts, batching, and SIMD without sacrificing correctness.
