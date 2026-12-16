# Sorting, Deduplicating, and Determining Output Order

In **DATA_ORIENTED_PROGRAMMING**, a data transformation must have an explicit contract for its inputs and outputs. For a set of records, the question is not just **which field to sort by**, but also **when two records are considered duplicates**, **which record is kept**, and **whether the final order is stable across reruns**. Leaving these rules unspecified can cause the same dataset to produce different outputs depending on query order, event arrival order, or algorithm details.

This lesson belongs to the **Data Transformation** chapter. We will design sorting and deduplication steps as transformations with explicit inputs, outputs, and policies; avoid mutating the caller's state; and test determinism of the output. At the end, we connect this organization to batch processing, memory layout, locality, ECS, and SIMD to balance clarity with performance.

## 1. Learning Objectives

After this lesson, you will be able to:

- Separate three contracts: **duplicate-identification key**, **representative-selection rule**, and **output-ordering rule**.
- Distinguish **stable sort** (preserving relative order of elements considered equal by the comparator) from **input-order-independent output**.
- Explain why reordering **sort**, **distinct**, and **filter** operations can change business semantics.
- Implement a pure TypeScript pipeline that does not mutate the input array, handles conflicts explicitly, and returns a predictable order.
- Design tests and evaluate CPU and memory costs when scaling to large datasets.

## 2. Three Questions to Answer Before Writing the Algorithm

Suppose a shipping service receives multiple updates for the same shipment. The screen requirement is to display **the update with the highest revision for each shipment**, prioritizing shipments with higher revisions and using the shipment ID to break ties.

| Contract | Design Question | Example |
| --- | --- | --- |
| **Duplicate identification** | Which records belong to the same entity? | Same `shipmentId` indicates updates for the same shipment |
| **Representative selection** | Among records sharing a key, which one is kept? How are ties/conflicts handled? | Pick the largest `revision`; same ID and same revision with differing status is a data error |
| **Ordering** | In what order do results appear, and how are ties broken? | Descending `revision`, then ascending `shipmentId` |

All three contracts are necessary. Writing only `distinctBy(shipmentId)` does not answer **whether to keep the first or last version**. Writing only `sortBy(revision)` does not specify how two shipments with the same revision are ordered.

**Key normalization** is also part of the contract. Are `"A-01"` and `"a-01"` the same shipment? Should whitespace be trimmed or Unicode normalized? In the example below, shipment IDs must use **uppercase** Latin letters, digits, and hyphens, so keys are compared **exactly**; the processor does not implicitly lowercase or trim whitespace. If a system chooses to normalize, make that explicit at the data boundary before using values as keys.

## 3. Total Order, Comparators, and Stable Sort

A **comparator** is a function comparing two values, typically returning a negative number when `a` precedes `b`, a positive number when `a` follows `b`, and `0` when the two values are **equal according to the comparison criteria**. A valid comparator must behave consistently, such as `compare(a, a) = 0`, have a non-contradictory ordering relation, and avoid reading continuously changing state.

Example sorting by descending priority:

```ts
type Task = Readonly<{
  id: string;
  priority: number;
}>;

const tasks: readonly Task[] = [
  { id: "T-02", priority: 5 },
  { id: "T-01", priority: 5 },
  { id: "T-03", priority: 2 },
];

// Create a new array before calling sort because sort() mutates in place.
const result = [...tasks].sort((a, b) => {
  if (a.priority !== b.priority) {
    return a.priority > b.priority ? -1 : 1;
  }
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
});

console.log(result.map((task) => task.id));
// ["T-01", "T-02", "T-03"]
```

The comparator above includes a **tie-breaker key `id`**. If IDs are distinct and priorities are valid integers, every pair of records is distinguished by a deterministic rule. There is no reliance on which element arrived earlier in the array.

Conversely, if the comparator compares **only** `priority`, two tasks with the same priority receive `0`:

- **Stable sort:** preserves the relative order between elements the comparator considers equal. JavaScript's `Array.prototype.sort` is specified as stable since ECMAScript 2019.
- **Deterministic output:** given the same **input sequence** and a pure comparator, results are repeatable. However, a stable sort does not give equal elements a fixed order **when the input order changes**.
- **Permutation independence:** if the requirement is that the same set of records produces the exact same output list regardless of input order, you need a permutation-independent representative-selection rule and a comparator with enough criteria to distinguish distinct records.

Do not write comparators that return `true`/`false`, random numbers, or depend on the current time. Also do not let `NaN` or out-of-range values enter numeric comparisons: `NaN` breaks ordering axioms. For data from JSON, CSV, or databases, validate shape and value domains before sorting.

**String ordering:** the `<` operator in JavaScript compares UTF-16 code units, which is deterministic for identical strings. It fits this lesson because shipment IDs are ASCII-only. For **person names, Vietnamese text, or multilingual UIs**, define locale, accent/case sensitivity, and tie-breaking rules; `Intl.Collator` supports linguistic collation, though environment/locale settings must be pinned if identical results are required across different servers.

## 4. Changing Operation Order Can Change the Result

**Deduplicate first, then sort** is not equivalent to **sort first, then deduplicate** when the deduplication rule is "keep the first occurrence."

```ts
const rows = [
  { id: "A", score: 5 },
  { id: "A", score: 9 },
];

function firstById<T extends { id: string }>(values: readonly T[]): T[] {
  const seen = new Set<string>();
  return values.filter((value) => {
    if (seen.has(value.id)) return false;
    seen.add(value.id);
    return true;
  });
}

const dedupThenSort = firstById(rows).sort(
  (a, b) => b.score - a.score
);
const sortThenDedup = firstById(
  [...rows].sort((a, b) => b.score - a.score)
);

console.log(dedupThenSort[0].score); // 5
console.log(sortThenDedup[0].score); // 9
```

Both outputs are consistent with the code, yet they express **two different business policies**. If you want to keep the highest score per ID, express selection via `max(score)` or an explicit comparison rule, rather than accidentally relying on an adjacent `sort` step.

The same applies to `filter`. Filtering out old updates **before** choosing the latest representative can drop an entity that should have appeared in the output. Filtering **after** choosing the latest revision causes an entity whose latest revision fails the filter to disappear entirely. Decide whether the filter applies to **raw records** or **selected representatives**.

A readable pipeline takes the form:

```mermaid
flowchart LR
    A["Decoded data"] --> B["Identify duplicate keys"]
    B --> C["Check conflicts<br/>select representative"]
    C --> D["Sort by<br/>explicit key tuple"]
    D --> E["Ordered result"]
```

Note: `Map` in JavaScript preserves insertion order, but **insertion order must not be treated as a business ordering rule** unless the contract explicitly demands it.

## 5. TypeScript Example: Selecting Latest Revision and Deterministic Sorting

We receive updates of type `ShipmentUpdate`. Each update carries a shipment ID, a positive integer revision, and a status from a finite set. The output must satisfy:

1. Each `shipmentId` appears **exactly once** if it has at least one valid update.
2. Select the record with the highest `revision` for that shipment ID.
3. Two records with the same `shipmentId`, same `revision`, and same `status` are valid duplicates and count only once.
4. Two records with the same `shipmentId` and same `revision` but differing `status` are a **data conflict**; return an error rather than picking arbitrarily.
5. Sort the output by `revision` descending, breaking ties by `shipmentId` ascending in ASCII order.

### 5.1. Input and Result Contracts

```ts
type ShipmentStatus = "created" | "in_transit" | "delivered";

type ShipmentUpdate = Readonly<{
  shipmentId: string;
  revision: number;
  status: ShipmentStatus;
}>;

type TransformError = Readonly<{
  code: "INVALID_ID" | "INVALID_REVISION" | "CONFLICTING_REVISION";
  inputIndex: number;
  shipmentId?: string;
  revision?: number;
}>;

type TransformResult =
  | Readonly<{ ok: true; value: readonly ShipmentUpdate[] }>
  | Readonly<{ ok: false; error: TransformError }>;
```

We assume an adapter has **decoded from `unknown`**, verified `status` belongs to the three allowed values, and produced `ShipmentUpdate[]`. Here, the transformation still validates shipment IDs and revisions to enforce domain preconditions:

- `shipmentId`: 1 to 32 characters, consisting only of `A–Z`, `0–9`, and `-`.
- `revision`: safe integer greater than or equal to `1`.
- Each `(shipmentId, revision)` pair has **only one valid status**.

Do not read databases, system clocks, or global variables to pick a representative. If business rules require extra info such as an update timestamp, it must appear in the contract and tie-breaking rules.

### 5.2. Implementation Separating Representative Selection from Sorting

```ts
function compareShipmentId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function compareUpdates(a: ShipmentUpdate, b: ShipmentUpdate): number {
  if (a.revision !== b.revision) {
    return a.revision > b.revision ? -1 : 1; // higher comes first
  }
  return compareShipmentId(a.shipmentId, b.shipmentId);
}

function latestShipmentUpdates(
  input: readonly ShipmentUpdate[]
): TransformResult {
  // Map by shipment ID, then by revision.
  // Retain revision history to detect conflicts even on older revisions.
  const byShipment = new Map<string, Map<number, ShipmentUpdate>>();
  const idPattern = /^[A-Z0-9-]{1,32}$/;

  for (const [inputIndex, raw] of input.entries()) {
    if (
      typeof raw.shipmentId !== "string" ||
      !idPattern.test(raw.shipmentId)
    ) {
      return { ok: false, error: { code: "INVALID_ID", inputIndex } };
    }

    if (!Number.isSafeInteger(raw.revision) || raw.revision < 1) {
      return {
        ok: false,
        error: {
          code: "INVALID_REVISION",
          inputIndex,
          shipmentId: raw.shipmentId,
        },
      };
    }

    // Data after adapter contains only validated primitives.
    // Copy into a fresh object to avoid keeping an alias to the input object.
    const update: ShipmentUpdate = Object.freeze({
      shipmentId: raw.shipmentId,
      revision: raw.revision,
      status: raw.status,
    });

    let versions = byShipment.get(update.shipmentId);
    if (versions === undefined) {
      versions = new Map<number, ShipmentUpdate>();
      byShipment.set(update.shipmentId, versions);
    }

    const previous = versions.get(update.revision);
    if (previous !== undefined && previous.status !== update.status) {
      return {
        ok: false,
        error: {
          code: "CONFLICTING_REVISION",
          inputIndex,
          shipmentId: update.shipmentId,
          revision: update.revision,
        },
      };
    }

    // If same shipmentId + revision + status, keep only one copy.
    if (previous === undefined) versions.set(update.revision, update);
  }

  const selected: ShipmentUpdate[] = [];
  for (const versions of byShipment.values()) {
    let latest: ShipmentUpdate | undefined;
    for (const update of versions.values()) {
      if (latest === undefined || update.revision > latest.revision) {
        latest = update;
      }
    }
    if (latest !== undefined) selected.push(latest);
  }

  // sort() mutates only the selected array created by this function, not input.
  selected.sort(compareUpdates);
  return { ok: true, value: Object.freeze(selected) };
}
```

Because `ShipmentUpdate` contains only primitive values (`string`, `number`), copying each object, calling `Object.freeze`, and freezing the output array produces a snapshot that cannot be mutated through normal JavaScript interfaces. For records with nested `metadata: { ... }`, review ownership and copying depth; TypeScript `Readonly` or shallow `Object.freeze` does not automatically protect the entire object graph.

Why use a **two-level Map**? If you only tracked the latest revision per shipment, an older record sharing a revision with another older record with conflicting status would go unnoticed. The `shipmentId → revision → update` structure detects **every conflict on the same key and revision**, even if it is not the newest revision. If the contract permits ignoring contradictions in older history, a leaner structure can be chosen, though that is a **change in validation policy**, not just a technical optimization.

### 5.3. Observing the Results

```ts
const updates: readonly ShipmentUpdate[] = [
  { shipmentId: "S-02", revision: 1, status: "created" },
  { shipmentId: "S-01", revision: 3, status: "delivered" },
  { shipmentId: "S-02", revision: 2, status: "in_transit" },
  { shipmentId: "S-01", revision: 1, status: "created" },
  { shipmentId: "S-02", revision: 2, status: "in_transit" },
];

const result = latestShipmentUpdates(updates);
if (result.ok) {
  console.log(result.value);
  // [
  //   { shipmentId: "S-01", revision: 3, status: "delivered" },
  //   { shipmentId: "S-02", revision: 2, status: "in_transit" }
  // ]
}

const conflicting: readonly ShipmentUpdate[] = [
  { shipmentId: "S-02", revision: 2, status: "in_transit" },
  { shipmentId: "S-02", revision: 2, status: "delivered" },
];
console.log(latestShipmentUpdates(conflicting));
// { ok: false, error: {
//   code: "CONFLICTING_REVISION",
//   inputIndex: 1, shipmentId: "S-02", revision: 2
// } }
```

When permuting the **order of input rows**, the success case still selects the same latest revisions and outputs the exact same **value order**, because conflicts are rejected and the comparator's final tie-breaker `shipmentId` is unique after deduplication. Only `inputIndex` in error objects reflects the failing row's position in that **specific input order**, so it may vary across permutations. This distinguishes **deterministic business output** from **error-reporting location**.

The example does not validate state-transition rules like `created → in_transit → delivered`. If business logic forbids backward transitions, add a separate validation pass over the status history. Selecting the highest revision only addresses the **representative-selection** policy.

## 6. Different Deduplication Policies

There is no single `distinct` algorithm suited for every business requirement. Name the policy explicitly instead of saying "deduplicate" generically:

| Policy | Selection Rule | Typical Use Case | Caveat |
| --- | --- | --- | --- |
| Keep first | First occurrence in source order | Log data with reliable ordering | Result depends on input order |
| Keep last | Last occurrence in source order | Ordered overwrite stream | Requires source order to be well-defined |
| Keep highest version | `max(revision)` per group | CDC, state sync, snapshots | Needs tie-handling and conflict rules for equal revisions |
| Keep latest timestamp | `max(timestamp)` | Updates with reliable timestamps | Must specify clock reliability, time zone, and tie-breakers |
| Merge multiple records into one | `sum`, `max`, set union... | Metric aggregation or inventory | Must specify whether intentional repeats are summed |
| Drop only **identical** duplicates | Compare all meaningful fields | Input data cleaning | Differing fields with the same ID are still kept |

Permutation independence must be evaluated per policy. For instance, `sum` is mathematically commutative, yet **floating-point addition** can differ slightly due to addition order and rounding. If bit-for-bit reproducible arithmetic is required, fix the sequence or pick an appropriate numeric representation/summation algorithm. For monetary data, prefer smallest-unit integers with overflow checks.

Some tools provide `distinct` by **value equality** rather than business key. In JavaScript, `new Set([{ id: "A" }, { id: "A" }])` still contains two objects because they are different references. Deduplicating by `id` requires an explicit key, such as `Set<string>` or `Map<string, ...>`.

## 7. Determining Output Order Across System Boundaries

A pipeline may be invoked from an API, background job, database, or another machine. Do not infer ordering from a source if the source **does not guarantee** it.

- **SQL:** a query without an outer `ORDER BY` does not guarantee row order. To select one representative per group, you can use a window function such as `ROW_NUMBER() OVER (PARTITION BY shipment_id ORDER BY revision DESC, ...)`; tie-breakers must be fully specified. An `ORDER BY` inside a window function for selecting rows does not guarantee the outer list order: the final query also needs `ORDER BY`.
- **Pagination:** if sorting by `priority` while many records share the same priority, page positions can shift between queries. Add a unique tie-breaker key, and define how inserts/updates between pages are handled; a tie-breaker alone does not solve concurrent mutations.
- **Asynchronous streams:** message arrival order differs from business event order. If using "last seen wins," confirm the source guarantees ordering or pass sequence/version/timestamp metadata to resolve it.
- **Distributed systems:** two workers may receive records in different orders. A value-based representative rule with clear tie-breaking helps results converge; conflict handling and state synchronization still require dedicated mechanisms.

For display text, specify locale and collation rules for accents and letter case. For technical IDs, byte order or code-unit order is often more appropriate. Avoid using an environment-dependent comparator for data that must match across all server regions without compatibility tests.

## 8. Designing Contract-Based Tests

Tests should derive from **output invariants** and duplicate handling, not just check that the function called `sort`.

| Case | Expected Result |
| --- | --- |
| Empty array | `ok: true`, empty list |
| One record per `shipmentId` | Keep all, sorted by revision desc then ID asc |
| One ID has revisions `1`, `3`, `2` | Keep only revision `3` |
| Same ID + revision appears multiple times with same status | Keep only one copy |
| Same ID + revision has conflicting statuses | `CONFLICTING_REVISION` |
| Conflict on an older revision while a newer revision exists | Still detects the conflict |
| Empty ID, lowercase letters, or spaces | `INVALID_ID` |
| Revision `0`, negative, fractional, `NaN`, or unsafe integer | `INVALID_REVISION` |
| Two different IDs with same revision | Smaller ASCII ID comes first |
| Permutations of valid non-conflicting input rows | Identical output list by value |
| Caller retains references and mutates records after transform | Output snapshot remains unchanged |

Example property-style checks in TypeScript, reusing `updates` and `latestShipmentUpdates` from section 5:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const a = latestShipmentUpdates(updates);
const b = latestShipmentUpdates([...updates].reverse());
assert(a.ok && b.ok, "Data must be valid");

if (a.ok && b.ok) {
  assert(
    JSON.stringify(a.value) === JSON.stringify(b.value),
    "Permuting input does not change business output"
  );
  assert(
    new Set(a.value.map((x) => x.shipmentId)).size === a.value.length,
    "Each ID appears only once"
  );

  for (let i = 1; i < a.value.length; i++) {
    assert(
      compareUpdates(a.value[i - 1], a.value[i]) <= 0,
      "List must be sorted according to comparator"
    );
  }
}
```

Beyond example-based tests, test **value idempotency**: applying `latestShipmentUpdates` again to the reduced list yields the same values. For merge rules, test associativity/commutativity **only when** business semantics and numeric types genuinely guarantee them. Integration tests should verify ordering when reading from databases, paginating, and consuming external events.

## 9. Costs and Strategies for Large Datasets

With `n` input records, `u` distinct shipment IDs, and at most `v` distinct ID/revision pairs:

- The two-level `Map` pipeline in the example typically scans inputs in **O(n)** expected time under standard hashing and retains **O(v)** record/key entries. Practical worst-case behavior depends on implementation and key distribution.
- Selecting the latest record per group takes **O(v)** steps. Sorting `u` results takes **O(u log u)** comparisons in the comparison-sort model. Overall roughly **O(n + u log u)** when `v ≤ n`.
- If you only want the **latest revision** without detecting conflicts across older revisions, a single `Map<shipmentId, latest>` uses roughly **O(u)** memory. That changes the validation requirement, not an identical optimization.

Options when `n` is very large:

| Approach | Useful When | Limitation |
| --- | --- | --- |
| Hash map to pick representatives, then sort selected groups | Many duplicates; only one representative per key needed | Requires memory proportional to retained groups/revisions |
| Sort all records by key and priority rule, then scan to deduplicate | Data can be sorted in batches or via external sort | May sort many records that get discarded; still needs full tie/conflict handling |
| Streaming with per-key state | Events arrive continuously and results update incrementally | Memory scales with key count; late data and conflict policies are critical |
| External sort or database operations | Dataset exceeds RAM | I/O, indexes, partitions, and merge strategy heavily affect runtime |

The difference between **array of structures (AoS)** and **structure of arrays (SoA)** can also affect performance: an algorithm reading only `revision` and ID columns may benefit from contiguous or columnar layout, though string comparison and hashing behave quite differently from pure numeric loops. **SIMD** fits uniform numeric operations across many elements; it does not automatically accelerate string grouping and conflict detection. In **ECS**, systems can iterate component data by archetype/group, yet latest-update selection and output ordering rules must still be defined independently of memory layout.

When running batches, avoid copying entire collections at every stage unnecessarily: use mutable arrays and Maps **locally owned exclusively by one processing pass**, then publish an immutable result upon completion. Measure throughput, sort time, group count, allocated bytes, GC pressure, cache misses, and p95/p99 latency on representative data before optimizing. Never silently degrade "highest revision wins" into "last seen wins" just for speed when source ordering is uncertain.

## 10. Common Mistakes

1. **Saying "deduplicate" without naming the key:** comparing whole objects differs from comparing `shipmentId`; define identity explicitly.
2. **Letting record selection depend on arbitrary order:** keeping first/last is valid only when source order is part of the contract.
3. **Believing stable sort makes output input-order-independent:** stability only preserves relative order of records the comparator deems equal.
4. **Sorting by mutating the caller's array:** `input.sort(...)` modifies the input; copy locally or use `toSorted` where supported.
5. **Inconsistent comparator return values:** comparing `NaN`, mixing numbers/strings, or reading changing counters makes order unpredictable; validate data before sorting.
6. **Failing to define a tie/conflict policy:** two records with the same key and same revision but different payloads must be resolved or rejected explicitly.
7. **Implicitly relying on `Map` or database order:** storage order, event arrival order, and business order are three distinct concepts.
8. **Paginating by a non-unique field:** add a tie-breaker key to prevent ambiguous pages, and define behavior when data changes between page requests.
9. **Reordering deduplication and filtering without semantic analysis:** changing transformation order can alter which representative survives.
10. **Optimizing while sacrificing correctness:** fast hash deduplication is useless if key normalization is wrong, conflicts are missed, or output order is unstable.

## 11. Practice Exercises

A learning platform receives quiz results as records `{ studentId, quizId, attemptNo, score, submittedAtMs }`. The system must produce a leaderboard containing **one result per student/quiz pair**, sorted by descending score.

1. Propose a **deduplication key** and decide whether to pick the **latest attempt**, **highest score**, or another rule. How should two records with the same `attemptNo` but different `score` values be handled?
2. Write the contract for `rankResults(input)` including types, invariants (score range, attempt numbers, timestamps), representative selection rule, and complete sort keys. Decide how ties in score among students are broken.
3. Implement a pure transformation that does not mutate `input`; reverse the input row order and compare outputs.
4. Explain why `sort by score → keep first studentId` can differ from `keep latest attempt → sort by score`. Give a concrete counterexample.
5. When processing 10 million rows per day, compare hash map + group sort against external sort or database queries. List the metrics to measure before changing data layouts or optimizing with batching/SIMD.

**Self-Check:** the leaderboard must have one valid representative per chosen key, a deterministic order on score ties, no mutation of source data, and an error policy for conflicting data. A fast sort never compensates for an unclear output contract.

**Key Takeaway:** to design reliable sorting and deduplication steps, define **which records represent the same entity, which representative is kept, and which criteria determine final order**. Separating these three decisions into explicit contracts and transformations yields testable, reproducible pipelines that can be optimized based on actual workload needs.
