# Designing Hot Paths from Actual Access Patterns

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **hot paths** from rare flows, background operations, and I/O-bound paths; identify hot paths from **measured data** rather than guesswork.
2. Describe workloads using **actual access patterns**: full reads, keyed lookups, sparse updates, dense updates, relationship traversals, numeric column scans, transactional writes, or batch processing.
3. Build an **operation × data × frequency × correctness conditions matrix** to select structures, layouts, indexes, and I/O boundaries.
4. Explain why **locality, pass count, allocations, cache misses, indirection, and bandwidth** affect hot paths, yet are not the single most important factor for every use case.
5. Design a **sensor monitoring engine** in TypeScript: contracted input data, ID index for sparse updates, numeric columns for dense scans, and outputs separated by need.
6. Preserve **invariants, ownership, versioning, and in-memory all-or-nothing error handling** while optimizing; distinguish that from database transactions and cross-service consistency.
7. Formulate falsifiable optimization hypotheses, build fair benchmarks, and evaluate **latency, throughput, peak RAM, allocations, GC, and conversion cost** before changing architecture.

---

## 1. Data-Driven Design Starts from the Work That Actually Runs

A system can have a clean object model yet still be slow at a specific task. For example, a device management platform has a `Sensor` object with ID, temperature, alert threshold, metadata, history, and update methods. Viewing a single sensor's detail screen may be very fast, whereas **scanning one million sensors per second** takes considerable time.

The cause does not necessarily lie in the business algorithm: the CPU may be traversing millions of references, unnecessary properties, temporary arrays, and heap-scattered data. Conversely, if a query only needs one sensor by ID, sequentially scanning one million values just to avoid random access is also the wrong design.

**Data-Oriented Programming (DOP)** focuses on **data, contracts, transformations, and reducing implicit mutable state**. **Data-Oriented Design (DOD)** adds a perspective on **access patterns, memory layout, locality, and performance**. The two perspectives complement each other, though they are not synonymous.

Central question of this lesson:

> **What operation does the system perform most frequently every second, which data does that operation touch, in what order, and under what correctness constraints?**

From that answer, we decide whether to use `Map`, `Set`, object arrays, typed arrays, SoA, adjacency indexes, chunks, ECS, or SIMD.

### 1.1. A "Hot Path" Can Exist at Many Layers

| Scope | Example | What Needs Measuring |
|---|---|---|
| **Request hot path** | Pricing API called continuously | p50/p95/p99, requests/s, DB/network wait |
| **CPU hot path** | Loop computing over millions of values | CPU time, instructions, cache/memory stalls |
| **Update hot path** | A worker writing thousands of changes/s | Contention, log/transaction, durability, retries |
| **Memory hot path** | Building indexes/temporary objects every batch | Allocations, peak RAM, GC, retained heap |
| **Experience hot path** | Processing motion every frame | Frame time, jitter, deadline |
| **Rare but critical path** | Error recovery or payment verification | Correctness, safety, recovery; not just frequency |

"Runs often" does not automatically mean "must be optimized first." A path that runs only once a day can still threaten targets if it takes hours or exhausts RAM. **Prioritization must combine frequency, cost, impact, and budget**.

### 1.2. A Contrasting Example

Suppose we have the same catalog data:

- **Task A:** look up one SKU among 500,000 SKUs. Consider a database index or `Map<sku, product>`.
- **Task B:** sum the quantities of all products. Consider a projection, sequential scan, database aggregation, or batching.
- **Task C:** update 20 SKUs per minute. Consider keyed updates and conditional writes; avoid rebuilding the entire read model every time if the cost is too high.
- **Task D:** export 10 million rows. Consider streaming/chunking, backpressure, and memory limits.

No single data layout is optimal for all four tasks. Good design identifies the **dominant usage path** and clarifies where **separate projections** belong.

## 2. Define Workloads by Access Patterns, Not Class Names

A `Product` or `Sensor` schema tells **which fields the data has**. It does not tell:

- Do we need to read **all or only a few** records?
- **Which fields** are read each time?
- How many reads, writes, and deletes occur per second?
- Must the output preserve order or only aggregate?
- Is a stable snapshot needed during calculation?
- Do multiple workers modify the same data region concurrently?
- Does the data live in RAM, a database, files, or another service?
- Must it wait on I/O or depend on a prior step?

### 2.1. Access Matrix of a Sensor Monitoring System

Suppose there are 200,000 sensors; each carries an ID, current temperature, threshold, enabled/disabled state, display name, and installation details.

| Operation | Data Needed | Assumed Frequency | Access Pattern | Critical Contract |
|---|---|---|---|---|
| System-wide status scan | `enabled`, `temperature`, `threshold` | 1 time/second | **Dense, sequential scan** | No half-updated data, clear comparison rule |
| Ingest 500 new readings | `sensorId`, `temperature` | Per batch | **Sparse keyed update** | IDs exist, no duplicates in batch, no partial batch commit |
| View one sensor | ID, temperature, threshold, name | Per user request | **ID lookup** | Authorized, versioned data |
| Export alert list | ID, over-threshold temperature | On demand | **Scan + selective output creation** | Limit supported, stable order if required |
| Edit alert threshold | ID, threshold | Rare | **Keyed write** | Authorization, audit, snapshot/version |
| Export 3-month history | Timestamp, readings, metadata | Infrequent | **Large query/stream** | RAM limit, pagination, timezone |

*Frequencies in the table are design-study examples only*, not measurements from a deployed system.

Key observation: **having 200,000 sensors does not mean every API needs to scan 200,000 objects**. The per-second scan path should read three numeric/status columns; the per-ID detail path should look up directly; cold metadata does not belong on the scan path.

### 2.2. Classification by Read and Write Behavior

| Pattern | Potentially Suitable Structures | Additional Factors to Account For |
|---|---|---|
| Read-mostly, full scan | Arrays/typed arrays, SoA, chunks | Cache lines, bandwidth, pass count |
| Lookup-heavy by key | Hash index, `Map`, database index | Build cost, misses, freshness, memory |
| Write-heavy by ID | Mutable index with owner, transactions | Contention, atomicity, lost updates |
| Many sequential transformations | Pure pipeline, fusion when needed | Intermediate arrays, operation order |
| Unknown-size streaming | Iterator/stream, bounded buffer | Backpressure, checkpoints, per-record errors |
| Graph traversal | Adjacency list, CSR, visited set | Pointer chasing, cycles, edge mutations |
| Conditional element reads | Filter/index/projection | Selectivity; avoid scanning unneeded data |
| Batch multiple inputs under one policy | Snapshot + batched calculation | Consistency, batch wait, peak RAM |

Never pick a structure based solely on the **Big-O of a single operation**. Account for the full chain: **read source → build layout → process repeatedly → write results → release**.

## 3. Identifying Hot Paths from Metrics: Measure Before Redesigning

A reliable process starts with an **observable target**.

### 3.1. Measure End-to-End First

Suppose an internal SLA requires API p95 under 150 ms. Example trace data:

```text
HTTP request (illustrative example, not an actual measurement)
  auth + routing             4 ms
  database queries          95 ms
  transform in memory        8 ms
  serialization              3 ms
  queue/scheduling          12 ms
  other                      5 ms
  total                    127 ms
```

If in-memory computation takes only 8 ms, optimizing it down to 4 ms cannot eliminate the bulk of the 95 ms waiting on the database. In that case, **queries, indexes, batch fetches, or transaction scope** may be a better priority than switching to SoA.

Do not sum component numbers like this into a real system's p95 if each number is an individual span's p95: **the p95 of a sum does not equal the sum of component p95s**. The table illustrates a single request. To observe end-to-end p95, measure the distribution of **complete requests**.

### 3.2. Frequency × Cost × Criticality

A stage taking 10% of request time but called 20,000 times/s can consume substantial CPU. A stage taking 70% of time but running once a day may use little total resource; however, it still matters if it has a deadline.

Use a prioritization table:

| Stage | Frequency | Cost per Run | Impact | Action |
|---|---|---|---|---|
| Sensor status scan | High | Moderate | CPU/frame deadline | Profile scan loop, layout |
| Single ID lookup | Moderate | Small if indexed | API latency | Ensure proper index and snapshot |
| Rebuild entire index after every event | Very high if misdesigned | Large | CPU + allocations | Change update strategy |
| History export | Low | Very large | Peak RAM, timeouts | Streaming, pagination |
| Authorization check | Every request | Small/moderate | Security | Never remove for speed |

**Never strip out security, data, overflow, or transaction checks just because they appear on a hot path**. Optimize how they execute while keeping the contract intact.

### 3.3. Use Representative Load Profiles

Data to record:

- Total record count \(N\), records read per task \(K\).
- Requests/s and read/write ratio.
- Lookup hit/miss distribution.
- Batch size and number of fields actually used.
- Schema/policy change frequency.
- Number of workers and contention level.
- Payload distribution, unusually large records, and output size.
- Freshness requirement vs. tolerance for eventual consistency.
- CPU, heap/RSS, GC, query count, bytes transferred, p50/p95/p99.

A 10-element test set may not reflect a 10-million-element system. Equally, do not manufacture oversized datasets merely to justify a complex technique.

## 4. Choosing the Processing Path Based on Actual Steps

A use case can be broken down into:

```mermaid
flowchart LR
    I["Input / event"] --> V["Validate contract"]
    V --> D["Read required snapshot"]
    D --> P["Pure/owned processing"]
    P --> O["Output / decision"]
    O --> S["Persist / publish if needed"]
```

Each phase has a different cost profile:

| Phase | Potential Bottleneck | Improvement Questions |
|---|---|---|
| Receive data | Decode/parse, network, queue | Payload too large? Backpressure present? |
| Validate | Parser, validation, allocation | Redundant checks? Skipped risks? |
| Load data | DB round-trips, joins, cache misses | Reading right fields, batch fetch, snapshot? |
| CPU processing | Cache, branches, allocations | Unnecessary scans? Possible SoA/fusion? |
| Produce output | Large DTOs, serialization, sorting | Paginate, limit, return only needed parts? |
| Write/side effects | Transactions, locks, version conflicts | Atomicity, retry, and idempotency? |

**Designing a hot path does not mean stuffing all code into one huge function.** Contract boundaries can remain modular, and compilers/runtimes can inline calls in many cases. If a profiler proves call overhead is significant, optimize deliberately while keeping unit tests.

### 4.1. Eliminate Unused Data Before Changing Algorithms

A database query fetching 30 fields per record when computation only needs three fields increases I/O, decoding, RAM, and cache footprint.

An improvement can be as simple as a **projection**: select the three needed fields at the source and pass them into a data type dedicated to the computation. This is usually a small, easily verified step that still honors the contract.

### 4.2. Separate "Hot Data" and "Cold Data"

Example for a sensor:

```text
Per-second hot scan path:
  temperatureC[], thresholdC[], enabled[]

Cold info used only when needed:
  idToIndex, sensorIds[], displayNameById, installationInfoById
```

One logical piece of data can have **multiple views** to serve multiple access patterns, provided the **source of truth** and synchronization/indexing strategy are defined. Do not allow two mutable copies to update independently without a protocol.

## 5. Why Do Locality and Memory Layout Matter on Scan Paths?

The CPU does not only execute arithmetic; it must move data through **L1/L2/LLC caches and DRAM**. Tiers differ in capacity, latency, and bandwidth. A loop reading sequentially can leverage **spatial locality** and hardware prefetching better than a chain of pointer chasing.

### 5.1. Cache Lines and Contiguous Data

Assuming a 64-byte cache line, a `Float64Array` column contains 8-byte elements:

\[
64/8 = 8\text{ elements per 64-byte region}.
\]

When reading sequentially, one loaded cache line can serve multiple adjacent elements. Yet this is **no guarantee of a cache hit**; it also depends on cache state, alignment, working set size, and the prefetcher. Never assert specific latency or cache-miss numbers without measuring on real hardware.

### 5.2. Dense Scans and Sparse Lookups Are Two Different Cases

- **Dense scan:** needs nearly all \(N\) elements. Contiguous numeric arrays can help because the data read pattern is regular.
- **Sparse lookup:** needs only \(K\) records where \(K \ll N\). A `Map` or database index can save far more work despite non-contiguous addresses.
- **Sparse update:** only a few records change. Copying the entire array each time can be wasteful.
- **Dense update:** most elements change every pass. Sequential traversal and mutation within an owned region can be helpful.

Do not "optimize locality" by **reading millions of unrelated elements**.

### 5.3. AoS and SoA

**Array of Structures (AoS)** stores records:

```typescript
type SensorAoS = Readonly<{
  id: string;
  temperatureC: number;
  thresholdC: number;
  enabled: boolean;
  displayName: string;
}>;

const sensorRows: ReadonlyArray<SensorAoS> = [
  { id: "S-1", temperatureC: 31, thresholdC: 35,
    enabled: true, displayName: "Zone A" },
  { id: "S-2", temperatureC: 40, thresholdC: 38,
    enabled: true, displayName: "Zone B" }
];
```

In JavaScript, `Array<object>` **does not guarantee** objects are laid out contiguously like C/C++ structs. Fields may sit inline in the object or reference other heap regions, as decided by the runtime.

**Structure of Arrays (SoA)** keeps fields as columns:

```typescript
type SensorColumns = Readonly<{
  ids: ReadonlyArray<string>;
  temperaturesC: Float64Array;
  thresholdsC: Float64Array;
  enabled: Uint8Array;
}>;

const sensorColumns: SensorColumns = {
  ids: ["S-1", "S-2"],
  temperaturesC: new Float64Array([31, 40]),
  thresholdsC: new Float64Array([35, 38]),
  enabled: new Uint8Array([1, 1])
};
```

The hot scan loop needs `temperaturesC`, `thresholdsC`, and `enabled`. It **does not have to read `displayName` or perform a `Map` lookup per sensor**. `ids` is only needed for details or when raising an alert.

**Trade-offs:** SoA requires columns to have identical length and index semantics; delete/insert/reorder operations must update every column. Pure processing steps and buffer ownership must be explicit.

## 6. From Workload to Design: Two Different Hot Paths

Main example: a temperature monitoring system has:

- \(N\) known sensors, each with a unique ID.
- Every second, receives a batch of new values for a **small subset** of sensors.
- Every second, scans system-wide status to count over-threshold sensors.
- Occasionally needs ID lookups and exports up to a few hundred alerts.

Data flow:

```mermaid
flowchart TD
    A["Input sensor definitions<br/>unknown"] --> B["Runtime validation"]
    B --> C["Dense snapshot<br/>idToIndex + numeric columns"]
    D["Reading batch<br/>unknown"] --> E["Validate entire batch"]
    E --> F["Map ID -> index<br/>stage updates"]
    F --> G["Commit batch<br/>exclusive owner"]
    C --> G
    G --> H["Hot scan<br/>sequential columns"]
    H --> I["Aggregate metrics<br/>few temporary objects"]
    G --> J["Cold path<br/>lookup ID / list alerts"]
```

**Why choose this combination?**

- IDs and dense indices handle **sparse updates** via `Map`.
- Numeric/byte columns handle **dense scans** via tight loops.
- Cold metadata does not bloat the scan path's footprint.
- Batch validation ensures no invalid batch is half-applied within the single owner.
- Scan output is compact statistics, while alert object lists are created **only when actually needed**.

No I/O, authorization, or database systems are built inside the example. Those belong at the application/repository boundary.

## 7. Complete TypeScript Example: Contracts for the Sensor Engine

The TypeScript blocks in sections 7–10 are designed to be placed **in order within a single file**. Short snippets in other sections are illustrative only.

### 7.1. Data Types by Stage

```typescript
type SensorDefinition = Readonly<{
  id: string;
  temperatureC: number;
  thresholdC: number;
  enabled: boolean;
}>;

type SensorReading = Readonly<{
  id: string;
  temperatureC: number;
}>;

type SensorStatus = Readonly<{
  id: string;
  temperatureC: number;
  thresholdC: number;
  enabled: boolean;
  isAlert: boolean;
  version: number;
}>;

type SensorMetrics = Readonly<{
  version: number;
  sensorCount: number;
  enabledCount: number;
  alertCount: number;
  sumTemperatureC: number;
  maxExcessC: number;
}>;

type SensorAlert = Readonly<{
  id: string;
  temperatureC: number;
  thresholdC: number;
  excessC: number;
}>;

type EngineErrorCode =
  | "INVALID_SHAPE"
  | "INVALID_ID"
  | "INVALID_TEMPERATURE"
  | "INVALID_THRESHOLD"
  | "INVALID_LIMIT"
  | "DUPLICATE_SENSOR"
  | "DUPLICATE_READING"
  | "UNKNOWN_SENSOR"
  | "TOO_MANY_ITEMS"
  | "VERSION_OVERFLOW";

type EngineError = Readonly<{
  code: EngineErrorCode;
  path: string;
  message: string;
}>;

type EngineResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: EngineError }>;

function success<T>(value: T): EngineResult<T> {
  return { ok: true, value };
}

function failure<T = never>(
  code: EngineErrorCode,
  path: string,
  message: string
): EngineResult<T> {
  return { ok: false, error: { code, path, message } };
}
```

This definition separates **contract errors** from success values so callers do not accidentally use an invalid value. In a real system, network failures, transaction conflicts, and bugs need appropriate operational handling channels rather than automatically being lumped into user errors.

### 7.2. Normalization and Validation at the Boundary

```typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validSensorId(value: unknown): value is string {
  return typeof value === "string" &&
    value.trim() === value &&
    value.length >= 1 &&
    value.length <= 100;
}

function validTemperatureC(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isFinite(value) &&
    value >= -100 &&
    value <= 300;
}

function validThresholdC(value: unknown): value is number {
  return validTemperatureC(value);
}

function parseSensorDefinitions(
  raw: unknown
): EngineResult<ReadonlyArray<SensorDefinition>> {
  if (!Array.isArray(raw)) {
    return failure(
      "INVALID_SHAPE", "$",
      "Sensor list must be an array."
    );
  }
  if (raw.length > 1_000_000) {
    return failure(
      "TOO_MANY_ITEMS", "$",
      "Exceeded one million sensor limit."
    );
  }

  const seen = new Set<string>();
  const definitions: SensorDefinition[] = [];

  for (let i = 0; i < raw.length; i++) {
    const item: unknown = raw[i];
    const path = "$[" + i + "]";

    if (!isRecord(item) || typeof item.enabled !== "boolean") {
      return failure(
        "INVALID_SHAPE", path,
        "Sensor must have boolean enabled."
      );
    }
    if (!validSensorId(item.id)) {
      return failure(
        "INVALID_ID", path + ".id",
        "Invalid or unnormalized ID."
      );
    }
    if (!validTemperatureC(item.temperatureC)) {
      return failure(
        "INVALID_TEMPERATURE", path + ".temperatureC",
        "Temperature out of allowed range."
      );
    }
    if (!validThresholdC(item.thresholdC)) {
      return failure(
        "INVALID_THRESHOLD", path + ".thresholdC",
        "Invalid threshold."
      );
    }
    if (seen.has(item.id)) {
      return failure(
        "DUPLICATE_SENSOR", path + ".id",
        "Sensor ID must be unique."
      );
    }
    seen.add(item.id);

    definitions.push({
      id: item.id,
      temperatureC: item.temperatureC,
      thresholdC: item.thresholdC,
      enabled: item.enabled
    });
  }

  return success(definitions);
}
```

The −100 to 300 °C temperature range and one-million-sensor limit **are illustrative contracts only**. A real system must set limits based on sensor type, physical data, request volume, and available resources.

An adapter receiving JSON needs to bound **bytes, record count, nesting depth, and parse time**, rather than waiting until an oversized payload is already allocated before applying limits.

### 7.3. Parsing the Update Batch Independently

```typescript
function parseSensorReadings(
  raw: unknown
): EngineResult<ReadonlyArray<SensorReading>> {
  if (!Array.isArray(raw)) {
    return failure(
      "INVALID_SHAPE", "$",
      "Readings batch must be an array."
    );
  }
  if (raw.length > 100_000) {
    return failure(
      "TOO_MANY_ITEMS", "$",
      "Update batch exceeds limit."
    );
  }

  const readings: SensorReading[] = [];
  const seen = new Set<string>();

  for (let i = 0; i < raw.length; i++) {
    const entry: unknown = raw[i];
    const path = "$[" + i + "]";

    if (!isRecord(entry)) {
      return failure(
        "INVALID_SHAPE", path,
        "Each reading must be an object."
      );
    }
    if (!validSensorId(entry.id)) {
      return failure(
        "INVALID_ID", path + ".id",
        "Invalid sensor ID."
      );
    }
    if (!validTemperatureC(entry.temperatureC)) {
      return failure(
        "INVALID_TEMPERATURE", path + ".temperatureC",
        "Invalid reading."
      );
    }
    if (seen.has(entry.id)) {
      return failure(
        "DUPLICATE_READING", path + ".id",
        "A sensor may have only one reading per batch."
      );
    }
    seen.add(entry.id);

    readings.push({
      id: entry.id,
      temperatureC: entry.temperatureC
    });
  }

  return success(readings);
}
```

Why error when an ID repeats? Because the example specifies **each sensor may only be updated once in a batch**. Another system might accept multiple readings and apply *last write wins* by timestamp, but it must specify the clock, ordering, and late-arrival handling. Never silently pick one outcome just because `Map.set` overwrites.

## 8. The Engine: ID Index for Sparse Updates, Numeric Columns for Dense Scans

### 8.1. Data Ownership Region

We use an object that internally owns the arrays and does not expose typed arrays directly through the read API. With TypeScript/JavaScript supporting class private fields, `#` increases runtime protection.

```typescript
class SensorEngine {
  readonly #ids: ReadonlyArray<string>;
  readonly #indexById: Map<string, number>;
  readonly #temperaturesC: Float64Array;
  readonly #thresholdsC: Float64Array;
  readonly #enabled: Uint8Array;
  #version = 0;

  private constructor(rows: ReadonlyArray<SensorDefinition>) {
    this.#ids = rows.map(row => row.id);
    this.#indexById = new Map<string, number>();
    this.#temperaturesC = new Float64Array(rows.length);
    this.#thresholdsC = new Float64Array(rows.length);
    this.#enabled = new Uint8Array(rows.length);

    for (let i = 0; i < rows.length; i++) {
      const row = rows[i];
      this.#indexById.set(row.id, i);
      this.#temperaturesC[i] = row.temperatureC;
      this.#thresholdsC[i] = row.thresholdC;
      this.#enabled[i] = row.enabled ? 1 : 0;
    }
  }

  static create(raw: unknown): EngineResult<SensorEngine> {
    const parsed = parseSensorDefinitions(raw);
    if (!parsed.ok) {
      return { ok: false, error: parsed.error };
    }
    return success(new SensorEngine(parsed.value));
  }

  get version(): number {
    return this.#version;
  }

  get size(): number {
    return this.#ids.length;
  }

  getById(id: string): EngineResult<SensorStatus> {
    if (!validSensorId(id)) {
      return failure(
        "INVALID_ID", "id",
        "Invalid ID."
      );
    }

    const index = this.#indexById.get(id);
    if (index === undefined) {
      return failure(
        "UNKNOWN_SENSOR", "id",
        "Sensor not found."
      );
    }

    const temperatureC = this.#temperaturesC[index];
    const thresholdC = this.#thresholdsC[index];
    const enabled = this.#enabled[index] === 1;

    return success({
      id,
      temperatureC,
      thresholdC,
      enabled,
      isAlert: enabled && temperatureC > thresholdC,
      version: this.#version
    });
  }

  applyReadings(raw: unknown): EngineResult<number> {
    const parsed = parseSensorReadings(raw);
    if (!parsed.ok) {
      return { ok: false, error: parsed.error };
    }

    if (parsed.value.length === 0) {
      return success(this.#version);
    }
    if (this.#version >= Number.MAX_SAFE_INTEGER) {
      return failure(
        "VERSION_OVERFLOW", "version",
        "Cannot increment version."
      );
    }

    // Phase 1: verify ALL IDs before writing.
    const changes: Array<{
      index: number;
      temperatureC: number;
    }> = [];

    for (let i = 0; i < parsed.value.length; i++) {
      const reading = parsed.value[i];
      const index = this.#indexById.get(reading.id);

      if (index === undefined) {
        return failure(
          "UNKNOWN_SENSOR", "$[" + i + "].id",
          "Update batch contains a non-existent sensor."
        );
      }

      changes.push({
        index,
        temperatureC: reading.temperatureC
      });
    }

    // Phase 2: commit under a single synchronous owner.
    for (const change of changes) {
      this.#temperaturesC[change.index] = change.temperatureC;
    }

    this.#version++;
    return success(this.#version);
  }

  scanMetrics(): SensorMetrics {
    let enabledCount = 0;
    let alertCount = 0;
    let sumTemperatureC = 0;
    let maxExcessC = 0;

    // Hot path: no Map lookups and no ID reads per iteration.
    for (let i = 0; i < this.#temperaturesC.length; i++) {
      if (this.#enabled[i] === 0) continue;

      enabledCount++;
      const temperatureC = this.#temperaturesC[i];
      const thresholdC = this.#thresholdsC[i];
      sumTemperatureC += temperatureC;

      if (temperatureC > thresholdC) {
        alertCount++;
        maxExcessC = Math.max(
          maxExcessC,
          temperatureC - thresholdC
        );
      }
    }

    return {
      version: this.#version,
      sensorCount: this.#ids.length,
      enabledCount,
      alertCount,
      sumTemperatureC,
      maxExcessC
    };
  }

  listAlerts(maxItems: number): EngineResult<ReadonlyArray<SensorAlert>> {
    if (!Number.isSafeInteger(maxItems) || maxItems < 0) {
      return failure(
        "INVALID_LIMIT", "maxItems",
        "Limit must be a non-negative integer."
      );
    }

    const alerts: SensorAlert[] = [];

    for (
      let i = 0;
      i < this.#temperaturesC.length && alerts.length < maxItems;
      i++
    ) {
      if (this.#enabled[i] === 0) continue;

      const temperatureC = this.#temperaturesC[i];
      const thresholdC = this.#thresholdsC[i];

      if (temperatureC > thresholdC) {
        alerts.push({
          id: this.#ids[i],
          temperatureC,
          thresholdC,
          excessC: temperatureC - thresholdC
        });
      }
    }

    return success(alerts);
  }
}
```

**A class with mutable fields does not contradict data-oriented design** when its responsibility is to **own and protect a data region**, while read/write paths and contracts remain explicit. DOP does not mandate either using classes or banning classes.

Here `Map` stores `ID → index` for sparse lookups. `Float64Array` and `Uint8Array` store scanned fields, reducing intermediate objects. Using `#private` prevents callers from directly reading a buffer and accidentally mutating it.

### 8.2. Why Split the Commit into Two Phases?

In `applyReadings`:

1. Parse and validate all types, readings, and duplicate IDs.
2. Look up all IDs and prepare the `{index, temperatureC}` list.
3. Only when error-free, mutate the temperature array.
4. Increment version **once** for a successful non-empty batch.

If a batch contains a non-existent ID at the last element, **no element is written**. This is a form of **all-or-nothing at the synchronous single-owner operation level**; it is not a database transaction guarantee.

Code assumptions:

- A single owner calls the methods synchronously; buffers are not shared via `SharedArrayBuffer` with another writer.
- No callbacks occur inside the commit loop that could observe half-applied state.
- Arrays are pre-allocated and validated before committing.
- Version does not exceed safe integer bounds.
- Data policy allows accepting these readings when authorized.

If multithreaded or multi-process concurrency is required, you must design command queues, locks/atomics, version/CAS, or transactions at the appropriate **write boundary**.

### 8.3. Why Not Build the Alert List Inside `scanMetrics`?

The per-second scan path only needs **counts** and a few aggregates. Creating an `{id, temperature, threshold}` object for every over-threshold sensor on every pass can increase allocations and put pressure on GC. `scanMetrics` computes only compact metrics.

`listAlerts` is a separate path, called only when a list is needed. This is an example of **designing for usage frequency and actual output**, not removing features.

### 8.4. Why Still Scan All Sensors?

The assumed business goal is to evaluate **all** enabled sensors every second. Therefore scanning `enabled`, `temperature`, and `threshold` makes sense.

If in reality only a few temperatures change and you only need to maintain the **current alert count**, you can update an **incremental alert count** per batch instead of a full scan. That requires protecting pre/post-update invariants, handling threshold changes, enable/disable toggles, lost events, and metric rebuilds. **Do not choose a full scan merely because it is cache-friendly** when the problem allows an \(O(K)\) algorithm instead of \(O(N)\).

## 9. Running the Engine and Verifying Outputs

### 9.1. Illustrative Data

```typescript
const initialSensors: unknown = [
  {
    id: "S-1",
    temperatureC: 25,
    thresholdC: 35,
    enabled: true
  },
  {
    id: "S-2",
    temperatureC: 39,
    thresholdC: 38,
    enabled: true
  },
  {
    id: "S-3",
    temperatureC: 41,
    thresholdC: 40,
    enabled: false
  }
];

const created = SensorEngine.create(initialSensors);

if (created.ok) {
  const engine = created.value;

  const before = engine.scanMetrics();
  console.log(before.alertCount); // 1: only S-2 is enabled and above threshold

  const update = engine.applyReadings([
    { id: "S-1", temperatureC: 37 },
    { id: "S-2", temperatureC: 36 }
  ]);

  if (update.ok) {
    const after = engine.scanMetrics();

    console.log(after.version);    // 1
    console.log(after.enabledCount); // 2
    console.log(after.alertCount);  // 1: S-1
    console.log(after.maxExcessC);  // 2

    const selected = engine.getById("S-1");
    console.log(selected);

    const alerts = engine.listAlerts(10);
    console.log(alerts);
  }
}
```

Note: `S-3` has temperature above threshold, yet `enabled=false` so it **is not counted**. The comparison rule uses `>`, so a temperature **equal to the threshold** does not trigger an alert. This is a contract decision, not an optimization detail that can be changed arbitrarily.

### 9.2. An Error at the End of a Batch Does Not Cause a Partial Update

```typescript
const example = SensorEngine.create(initialSensors);

if (example.ok) {
  const engine = example.value;
  const versionBefore = engine.version;
  const statusBefore = engine.getById("S-1");

  const result = engine.applyReadings([
    { id: "S-1", temperatureC: 55 },
    { id: "NOT-EXISTS", temperatureC: 30 }
  ]);

  console.log(result.ok); // false
  console.log(engine.version === versionBefore); // true

  const statusAfter = engine.getById("S-1");

  if (statusBefore.ok && statusAfter.ok) {
    console.log(
      statusBefore.value.temperatureC ===
      statusAfter.value.temperatureC
    ); // true
  }
}
```

This is an important test because **batch correctness** matters more than having a very fast loop that writes halfway before failing.

### 9.3. Defining Time and Versioning

Each batch is applied in caller invocation order. The engine's version **does not automatically verify** real-device chronological order: events may arrive late, duplicate, or with skewed clocks.

A real system needs additional contracts, such as:

- `observedAt`: when the measurement was taken.
- `receivedAt`: when it was received.
- `sourceSequence`: sequence per device or partition.
- `batchId`: idempotency key.
- Policy for dropping or keeping late-arriving records.
- Authoritative data source for recovery after a process restart.

These belong in the adapter/use-case layer and/or extend the model when required; **they do not magically appear just because SoA was used**.

## 10. Separating I/O Side Effects from the Computation Path

To build a production version, an orchestration layer can receive commands, check authorization, load policy/snapshots, invoke the engine, and then persist or publish results:

```mermaid
sequenceDiagram
    participant A as Input adapter
    participant U as Application use case
    participant R as Storage / event stream
    participant E as SensorEngine
    A->>U: Batch + actor + context
    U->>U: Auth, payload limit, idempotency
    U->>R: Read version/snapshot as needed
    R-->>U: Validated data
    U->>E: applyReadings(batch)
    E-->>U: Result<newVersion>
    U->>R: Persist/publish in appropriate transaction
    R-->>U: Acknowledge or conflict
    U-->>A: Result
```

This is a **conceptual diagram**, not yet a design guaranteeing durable data. If `applyReadings` has already modified RAM and `Persist` fails, **RAM and the database can diverge**. The system must choose a consistent ordering/architecture:

- **Store-first with pure state transitions:** compute next state, commit to storage, then publish the new snapshot.
- **Event log as source of truth:** durably append events idempotently first, then workers apply events by replayable offset.
- **State engine owns authoritative state:** process commands sequentially with snapshots/journals and an explicit recovery procedure.
- **Outbox/transaction** if database writes and event emission must be coupled.

Never treat "committing inside a synchronous `for` loop" as a distributed transaction.

### 10.1. Read Results Can Be Stale

If multiple requests read different snapshots, `version` helps identify which data is being used. An API can return `version`/`asOf` so clients understand freshness, or require re-checking before writing a new command.

With multiple workers/processes, local `Map`s and typed arrays **do not synchronize automatically**. Solve that at the data-ownership boundary, not merely by changing memory layout.

## 11. Cost Accounting: Index + Scan + Batch vs. Object Graph

Let:

- \(N\): number of sensors.
- \(K\): number of readings updated in a batch.
- \(Q\): number of metric scan passes.
- \(R\): number of single-ID lookups.
- \(A\): number of alerts actually exported.

With the example design:

| Work | Expected Complexity | Notes |
|---|---|---|
| Parse and build columns/index | \(O(N)\) | Allocates buffers and Map; validates data |
| Batch update | \(O(K)\) | Expected near-\(O(1)\) ID lookup per reading; does not copy whole columns |
| Single-pass metrics scan | \(O(N)\) | Reads contiguous numeric/byte columns, no ID lookups |
| Single-sensor lookup | Expected near-\(O(1)\) | Via ID → index Map; still has hash/memory cost |
| List up to \(L\) alerts | At most \(O(N)\) | Can stop early once enough items are found |
| Hot column payload memory | About \(17N\) bytes | 8B temperature + 8B threshold + 1B enabled, excluding metadata |

**\(17N\) bytes is only the typed array payload**. For \(N=200{,}000\), the three-column payload is about \(3.4\) decimal MB. That excludes `ids`, ID strings, `Map`, array headers, builders, event batches, outputs, old snapshots, and runtime/GC overhead.

### 11.1. Hash Lookups Are Not Free

`Map.get` may need to hash/compare keys, access buckets/entries, and fetch the index. It fits **sparse record lookups**, but there is no reason to call `Map.get` on every step of a scan whose indices are already `0..N-1`.

By separating the two paths, we keep the benefit of **random lookup** without forcing every element in a **full scan** through a hash lookup.

### 11.2. Build the Index Once or on Every Request?

If a service builds a `Map` of 200,000 sensors **for every request**, build cost can far exceed the read work needed. For a stable snapshot, reuse the index over a reasonable lifecycle with an explicit update/rebuild policy.

Do not keep an index in RAM indefinitely while forgetting freshness, permission changes, and the authoritative data source.

### 11.3. When Does an Object Model Make More Sense?

- There are only a few dozen sensors and processing is rare.
- Most requests need all attributes of **one** sensor.
- The schema changes constantly and maintaining separate columns makes the code overly complex.
- The profiler shows the bottleneck is DB/network, not object loops.
- Sensor additions/deletions happen very frequently and require rewriting every dense column, causing high overhead.

Keep the simpler model if SoA's benefits are unmeasured or not worth the maintenance cost.

## 12. Requirement Changes Can Change the Optimal Structure

A design may be right today yet become suboptimal once the workload shifts.

### 12.1. When Only a Few Sensors Change Every Second

If the system truly only needs the **current alert count** without scanning temperatures every second, it can maintain each sensor's alert flag and a counter variable:

```text
apply reading for sensor i:
  before = oldTemp[i] > threshold[i] and enabled[i]
  after  = newTemp > threshold[i] and enabled[i]
  if before != after:
      alertCount += after ? 1 : -1
  temp[i] = newTemp
```

This is an incremental update with cost proportional to \(K\) rather than \(N\). However, it introduces **stateful invariants**, requiring protection around threshold edits, enable/disable toggles, duplicate updates, replays, and snapshot consistency.

Do not switch to incremental updates if the pipeline also needs other metrics (mean, max excess, histogram) without corresponding valid update mechanisms.

### 12.2. When Most Sensors Change Every Tick

If \(K\approx N\) per pass, an event list already carrying **dense indices** in valid order can reduce Map lookup overhead. Alternatively, readers/writers can step sequentially across columns, updating by chunks.

Never let clients supply raw indices if indices are not stable across versions; ID/slot generation mapping is needed to prevent writing to the wrong sensor.

### 12.3. When Queries Are Rare but Export Reports Are Huge

When exporting alerts with metadata for millions of records only a few times a day, consider **streaming, pagination, projections, and output limits**. Avoid constructing an array of millions of DTOs just to serialize once.

### 12.4. When Multiple Snapshots Must Be Retained

In-place mutation inside the engine is insufficient if readers hold old snapshots for long periods. Options include:

- Producing a new output copy at version boundaries.
- Copy-on-write per chunk.
- Double buffering with lifecycle management.
- Append-only event log with a rebuildable read model.

Those options increase **memory, copy work, or version management**. Measure total cost; "immutability" does not require copying million-element columns for every single reading.

## 13. Design Techniques Derived from Access Patterns

| Technique | When Worth Trying | Risks / Conditions |
|---|---|---|
| **Projection** | Processing path uses only a few fields | Needs data contract and care not to drop business context |
| **ID → index Map** | Sparse updates/lookups by ID | Build cost, duplicate keys, index freshness |
| **Sequential scan** | Almost all elements needed | Wasteful when only a few records are needed |
| **SoA / typed array** | Scanning large numeric fields | Equal lengths, precision, mapping, ownership |
| **Fusion** | Multiple `filter/map/reduce` passes creating temp arrays | Do not reorder dependent operations; test equivalence |
| **Chunking / tiling** | Large datasets needing reuse | Choosing chunk size, overflow, queue wait |
| **Batch I/O** | Many DB/network lookups | Timeouts, query limits, ordering, partial errors |
| **Memo/index cache** | Results reused many times | Invalidation and stale data |
| **Incremental computation** | Only few elements change | Complex stateful invariants, needs replay/rebuild |
| **SIMD** | Independent, vectorizable numeric ops | Not automatic; requires runtime support, precision checks |
| **ECS/archetype** | Many entities/systems scanning component groups | Structural cost, component migration, lifecycle |
| **Parallel partition** | Large, independent work chunks | Data races, false sharing, NUMA, merge order |

A technique that helps a **CPU hot loop** does not automatically solve a **database-bound request**. Eliminating N+1 queries, adding database indexes, or avoiding oversized JSON payloads may help far more.

## 14. Hot Paths and Business Rules: Optimization Must Not Alter Meaning

Hot paths can be sensitive to subtle conditions:

### 14.1. Ordering and "First Match" Rules

If a rule engine picks the **first matching rule**, reordering rules for locality can change the output. You must either change the contract or use a priority-preserving index when optimizing.

### 14.2. Floating-Point Precision Error

Summing one million `Float64` values can differ in the last digits if addition order changes. Floating-point addition is not strictly associative. For sensor metrics, a defined tolerance may be acceptable; for currency, use minor-unit integers or decimals per policy.

### 14.3. Fail-Fast and Error Ordering

If a pipeline previously returned the **first error in input order**, sorting a batch for contiguous access can change which error code comes first. If the contract requires the first error in input order, retain original indices or collect errors and select by original order.

### 14.4. Access Control

Never use a system-wide index to serve users when access permissions apply per tenant/record. You may need tenant partitioning or authorization checks at the adapter/use-case layer before returning data.

### 14.5. Time-of-Check / Time-of-Use

Checking `stock >= quantity` on an in-RAM snapshot and then writing an order to the database does not guarantee inventory is still sufficient at commit time. Transactions, conditional updates, version/CAS, or proper reservation mechanisms are needed. SoA does not replace consistency.

## 15. Evidence-Based Optimization: Hypothesis First, Change Second

A design change should follow a structured flow:

1. **Observation:** the CPU scan of 200,000 sensors takes most of each tick's time.
2. **Hypothesis:** the object graph increases cache misses/allocations when only three fields are needed.
3. **Experiment:** keep the contract/outputs identical and compare AoS against SoA on the same data and frequency.
4. **Success criteria:** lower CPU/frame time or p95 within RAM limits without producing wrong data.
5. **Measure results:** CPU time, allocations, peak RSS, cache metrics if available, build time, and total latency.
6. **Decision:** keep the change only if actual gains justify maintenance complexity.

If you cannot state a condition under which **the experiment could falsify the hypothesis**, claiming "let's use SIMD because it's fast" is unconvincing.

### 15.1. Amdahl's Law: Limits of Optimizing One Part

A simple mental model is Amdahl's law. If a part accounts for fraction \(f\) of time before optimization and is sped up by factor \(s\), ideal overall speedup is:

\[
S=\frac{1}{(1-f)+f/s}
\]

For example, suppose a scan loop takes **30%** of end-to-end time and is sped up **2×**:

\[
S=\frac{1}{0.7+0.3/2}
=\frac{1}{0.85}\approx 1.176.
\]

The entire path gets ideally only about **17.6% faster**, not 2× faster. The formula assumes other parts remain unchanged; in practice, memory contention, batching, and scheduling can shift the result further.

### 15.2. Do Not Optimize Only a Single Average

For APIs, p50 may drop while p99 climbs due to GC or oversized batches. For simulations, throughput rises while frame jitter worsens. For multi-tenant services, an optimization may cause **noisy neighbors**.

A decision should weigh the **entire system's budget**: CPU, memory, latency, throughput, consistency, operations, and modifiability.

## 16. Benchmarks Must Include Layout Conversion Cost

Measuring scan loop speed alone is useful, yet incomplete. If you must convert from objects to SoA **on every request**, conversion cost must be included in the total.

### 16.1. Comparing Two Scans with Identical Results

This benchmark harness is **independent** of the engine class above and uses pre-validated data:

```typescript
type SimpleSensor = Readonly<{
  temperatureC: number;
  thresholdC: number;
  enabled: boolean;
}>;

type SimpleColumns = Readonly<{
  temperatureC: Float64Array;
  thresholdC: Float64Array;
  enabled: Uint8Array;
}>;

function countAlertsAoS(
  sensors: ReadonlyArray<SimpleSensor>
): number {
  let count = 0;
  for (const sensor of sensors) {
    if (sensor.enabled &&
        sensor.temperatureC > sensor.thresholdC) {
      count++;
    }
  }
  return count;
}

function countAlertsSoA(
  sensors: SimpleColumns
): number {
  const n = sensors.temperatureC.length;
  if (
    sensors.thresholdC.length !== n ||
    sensors.enabled.length !== n
  ) {
    throw new Error("Columns do not have the same element count");
  }

  let count = 0;
  for (let i = 0; i < n; i++) {
    if (sensors.enabled[i] === 1 &&
        sensors.temperatureC[i] > sensors.thresholdC[i]) {
      count++;
    }
  }
  return count;
}

function convertToColumns(
  rows: ReadonlyArray<SimpleSensor>
): SimpleColumns {
  const n = rows.length;
  const temperatureC = new Float64Array(n);
  const thresholdC = new Float64Array(n);
  const enabled = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    temperatureC[i] = rows[i].temperatureC;
    thresholdC[i] = rows[i].thresholdC;
    enabled[i] = rows[i].enabled ? 1 : 0;
  }

  return { temperatureC, thresholdC, enabled };
}
```

Both functions compute the same **alert count** on validated data; neither silently filters sensors nor alters the `>` rule. `convertToColumns` assumes validated inputs, so it must be called past the application's validation boundary.

### 16.2. Measuring the Actual Usage Path

```typescript
type Timing = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function timeMany(
  repetitions: number,
  run: () => number
): Timing {
  if (!Number.isSafeInteger(repetitions) ||
      repetitions <= 0) {
    throw new Error("Invalid repetitions");
  }

  const start = performance.now();
  let checksum = 0;

  for (let i = 0; i < repetitions; i++) {
    checksum += run();
  }

  return {
    elapsedMs: performance.now() - start,
    checksum
  };
}

// Illustrative data, not a benchmark result.
const sampleRows: ReadonlyArray<SimpleSensor> =
  Array.from({ length: 100_000 }, (_, i) => ({
    temperatureC: 20 + (i % 30),
    thresholdC: 40,
    enabled: i % 4 !== 0
  }));

const buildStart = performance.now();
const sampleColumns = convertToColumns(sampleRows);
const buildMs = performance.now() - buildStart;

const aos = timeMany(
  20, () => countAlertsAoS(sampleRows)
);
const soa = timeMany(
  20, () => countAlertsSoA(sampleColumns)
);

console.log({ buildMs, aos, soa });
console.log(aos.checksum === soa.checksum); // true
```

Do not publish any **fake performance numbers** from this code. Results vary by JS engine, JIT, CPU, dataset size, GC, machine thermals, and execution setup.

**Costs to report separately:**

- `buildMs`: converting objects to SoA.
- `aos.elapsedMs`: iterating queries over objects.
- `soa.elapsedMs`: iterating queries over prebuilt columns.
- RAM required to **hold both models** during conversion.
- If data is scanned **once**, total SoA = build + scan; if scanned many times, build cost is amortized.
- If the source is already columnar (columnar files, devices, buffers), conversion cost can be very different.

### 16.3. Designing Trustworthy Benchmarks

- Warm up the JIT across comparable variants.
- Run multiple iterations and report medians/distributions, never a single sample.
- Alternate A/B execution order to reduce warm-cache bias.
- Test \(N\) small, medium, and larger than cache working sets.
- Keep data, alert rates, numeric ranges, and call counts identical.
- Verify checksums/outputs on every run.
- Monitor peak memory, allocation rate, and GC.
- When tooling allows, inspect cache/memory stalls, memory bandwidth, and branch mispredictions.
- Measure the full end-to-end path including decode, indexing, serialization, and I/O when relevant.
- Never extrapolate laptop results to production servers without verification.

## 17. When to Use Streaming, Batching, Parallelism, and SIMD?

### 17.1. Streaming

If the system receives continuous data and does not need to keep everything in RAM, streaming can bound memory footprint:

```typescript
async function* takeValidReadings(
  source: AsyncIterable<unknown>
): AsyncGenerator<EngineResult<ReadonlyArray<SensorReading>>> {
  for await (const batch of source) {
    yield parseSensorReadings(batch);
  }
}
```

This is an async adapter yielding per-batch results; it **does not automatically solve** storage failures, cross-partition ordering, checkpointing, or exactly-once delivery. Queue limits/backpressure are needed so upstream does not overwhelm processing capacity.

### 17.2. Batching

Batching reduces overhead when multiple elements share a snapshot or need single-round-trip I/O. However, large batches also increase **queue wait, retry duration, and peak RAM**. Flushing can be driven by count thresholds and deadlines.

### 17.3. Parallelism

Scanning a large array can be split into non-overlapping index ranges. Each worker builds a local summary, then reduces. You must verify:

- Are buffers shared safely?
- Do workers write to the same cache line (false sharing)?
- Does summation require fixed ordering for floating-point values?
- Does work split/merge cost exceed the savings?
- On multi-NUMA systems, does data placement matter?

### 17.4. SIMD

**SIMD** processes multiple numeric elements with vector instructions when algorithm, layout, and compiler/runtime allow. Typed arrays and scan loops can create the opportunity, yet **there is no guarantee** a JS engine will vectorize a loop simply because `Float64Array` is used.

If processing is **bandwidth-bound**, increasing arithmetic capability does not necessarily increase throughput. Measure with appropriate tools.

### 17.5. ECS

In **Entity–Component–System (ECS)**, systems scan groups of entities possessing required components. A system updating `Position` from `Velocity` can benefit from chunk/archetype layouts. Yet not every order-lookup API or small sensor monitor needs ECS. It carries overhead for entity handle management, component lifecycles, and query storage.

## 18. Common Implementation Risks

| Mistake | Harm | Improvement |
|---|---|---|
| "Hot path" chosen by intuition | Optimizing the wrong place | Profiling/tracing with representative workloads |
| Converting all objects to SoA | Added complexity, conversion overhead | Convert only large scan paths with real bottlenecks |
| Scanning everything to look up one ID | Reading unrelated data | Use a Map/database index |
| Rebuilding index on every reading | \(O(N)\) for sparse updates | Reuse index and control versioning |
| Skipping validation for speed | Corrupt data, security bugs | Validate at boundary, benchmark with contract intact |
| Calling `Map.get` per element when dense index exists | Extra hashing/indirection | Iterate directly over hot columns |
| Creating DTOs for every sensor every tick | Higher allocations/GC | Aggregate compact metrics; create DTOs on demand |
| Mutating buffers while readers exist | Old snapshots change silently | Ownership, double buffering, copy-on-write/chunks |
| Treating in-RAM commit as DB transaction | Lost updates, divergence on restart | Proper transactions/idempotency/event logs |
| Reordering events for locality | Breaks "first match", state, outputs | Prove independence, preserve order when needed |
| Using float32 for money | Precision errors | Use numeric types/currency units matching contract |
| Forgetting batch/queue bounds | OOM, tail latency | Bounded buffers, backpressure, timeouts |
| Benchmarking only the SoA loop | Omits build/conversion cost | Report build + scan + memory + end-to-end |
| Claiming SIMD from data types alone | Unsupported conclusions | Inspect runtime, profiler, and benchmarks |
| Sharing one index across tenants without auth checks | Data leaks | Clear authorization and tenant partitioning/scoping |
| Keeping obscure optimized code for tiny gains | Higher maintenance cost | Set improvement thresholds, keep designs simple |

## 19. Process for Designing a New Hot Path

1. **Describe the business goal:** which items must be processed, what constitutes a valid result, which errors must be reported?
2. **Enumerate usage paths:** requests, batches, jobs, frames; actual frequencies and sizes.
3. **Draw the operation × data field matrix:** which fields are hot/cold, read or written, keyed or scanned?
4. **Set budgets:** p95/p99, CPU, peak RAM, throughput, deadlines, and data freshness.
5. **Classify bottlenecks from evidence:** DB/network, parsing, CPU, memory stalls, GC, or locks?
6. **Pick algorithms before layouts:** can full scans be avoided with indexes, incremental updates, or projections?
7. **Choose suitable layouts:** AoS for small records, Maps for keyed lookups, SoA/typed arrays/chunks for large numeric scans.
8. **Establish ownership and versioning:** who can write buffers, which snapshot do readers observe?
9. **Separate I/O from computation:** avoid network calls inside million-element scan loops whenever batching is possible.
10. **Write contract tests:** correctness, boundaries, errors, reordering, aliasing, overflow, and concurrent updates.
11. **Benchmark the entire path:** include build, indexing, processing, serialization, and memory overhead.
12. **Make execution observable:** log error codes, metrics, and request/batch traces while limiting sensitive data.
13. **Monitor after changes:** workload growth or shifting read/write ratios can make old decisions obsolete.

## 20. Practice Exercises

### Exercise 1 — Build an Access Matrix

An ordering platform has 500,000 products; each request looks up 1–20 SKUs; a nightly job sums total inventory across all products.

**Requirement:** build two rows of an access matrix: data needed, frequency, read pattern, index/layout, freshness, and performance measurement. Explain why a single traversal strategy should not be used for both.

*Hint:* The API does sparse keyed lookups; the job does a full scan/projection. Database queries/indexes may fit better than loading the entire catalog into RAM.

### Exercise 2 — Pick the Bottleneck

Tracing a request shows 110 ms waiting on the database, 6 ms computing in RAM, and 4 ms serializing.

**Requirement:** would you prioritize inspecting SQL and query indexes, or converting objects to SoA? Compute the ideal improvement if RAM computation becomes twice as fast while everything else remains unchanged.

*Hint:* total 120 ms; reducing 6 → 3 ms leaves 117 ms, only about a 2.5% time improvement; measure before deciding to re-architect.

### Exercise 3 — Compute SoA Payload

There are 200,000 sensors. Each sensor has two float64 columns and one uint8 column.

**Requirement:** compute the payload of the three columns and list at least four components not yet counted toward peak memory.

*Hint:* \(200{,}000 \times (8+8+1) = 3{,}400{,}000\) bytes = **3.4 decimal MB**; plus ID strings, Map, metadata, builders, batch buffers, outputs, GC.

### Exercise 4 — All-or-Nothing Batch

A batch has three readings; the third ID does not exist. Legacy code updates the first two readings before raising an error.

**Requirement:** redesign in two phases and state the conditions needed to guarantee no partial update inside the engine. Why is this not equivalent to a database transaction?

*Hint:* parse/validate/resolve all IDs first, then commit in one pass under exclusive ownership; storage requires its own transactions/versioning.

### Exercise 5 — Finding Bugs from Reordering

A command stream contains `set(5)`, `add(2)`, and `multiply(3)`. A developer sorts commands by type to be cache-friendly.

**Requirement:** compute the result in original order and in a reordered sequence. How does the meaning of the result change?

*Hint:* `((5+2)*3)=21`; reordering to `multiply(3)` then `set(5)` then `add(2)` yields 7 given a suitable initial state. Stateful transitions are ordered and cannot be arbitrarily reordered.

### Exercise 6 — Evolving the Model When Workload Shifts

Initially 200,000 sensors needed a full scan every second. Later only a few hundred readings change and the sole requirement is the count of sensors currently alerting.

**Requirement:** propose an incremental algorithm and identify invariants to maintain across threshold changes, sensor enable/disable toggles, duplicate events, or lost events.

*Hint:* update pre/post alert state transitions per sensor while keeping a snapshot/rebuild mechanism to detect drift.

### Exercise 7 — Identifying Hot/Cold Fields

An entity has `position`, `velocity`, `displayName`, `metadata`, `auditTrail`. The physics system only updates position from velocity every frame.

**Requirement:** propose a hot/cold layout, analyze why it can improve locality, and state when AoS remains more sensible.

*Hint:* use columns/chunks for position and velocity; keep metadata separate looked up by ID. If processing only a few entities and all fields are needed, AoS is simpler.

### Exercise 8 — Testing Snapshots and Concurrency

Two readers need to see version 8 while a writer prepares version 9; the writer reuses buffers currently referenced by readers.

**Requirement:** point out the hazard and propose suitable ownership/copy-on-write/double-buffering. Why does `Readonly<T>` not prevent runtime aliasing?

*Hint:* allocate new buffers or restrict write permissions by lifecycle, publishing only upon completion; TypeScript types do not freeze memory.

### Exercise 9 — Fair Benchmarking

Team A measures an AoS scan on objects; Team B measures an SoA scan on columns while omitting the 30 ms per-request conversion from objects.

**Requirement:** propose how to report results for the "convert then scan once" and "convert once then scan 100 times" use cases.

*Hint:* measure build separately, scan separately, and total results under realistic frequencies; track heap/RSS, GC, and output correctness.

### Exercise 10 — Amdahl

A stage takes 40% of CPU time before optimization. You speed up that stage 4×.

**Requirement:** calculate ideal overall speedup and explain the underlying assumptions.

*Hint:* \(1/(0.6+0.4/4)=1/0.7\approx 1.429\). Other parts are assumed unchanged.

### Exercise 11 — Predicting Graph Bottlenecks

A system traverses millions of nodes via `node.next`; each node is a separate object scattered on the heap.

**Requirement:** analyze why this path can become latency-bound. State when adjacency arrays or CSR are worth trying and when a mutable graph is easier to use.

*Hint:* pointer chasing creates dependent loads; CSR reduces per-node containers and scans edges contiguously, though it incurs build/rebuild costs on mutations.

### Exercise 12 — Prioritizing Improvements

An API executes 200 SQL queries for 100 orders, then runs `filter/map/reduce` over 100 rows. Meanwhile CPU usage is only 20%.

**Requirement:** provide a sensible investigation order and propose a confirming measurement.

*Hint:* look for N+1 queries, query batching/projections, and measure round-trips and DB latency first; do not start with SIMD for 100 rows.

## 21. Checklist Before Shipping a Hot Path Optimization

- [ ] Workload, frequency, sizes, and access patterns are recorded with metrics or testable assumptions.
- [ ] CPU hot paths are distinguished from database/network waits, GC, or lock contention.
- [ ] Targets for p95/p99, throughput, memory, and correctness are defined.
- [ ] All conversions preserve field contracts, types, units, and access permissions.
- [ ] Full datasets are not read when only a small indexed subset is needed.
- [ ] New indexes are not rebuilt on every use if build cost is unjustified.
- [ ] Projections and dropping cold data have been evaluated before major layout changes.
- [ ] Ownership, snapshot, and versioning strategies exist when using mutation/typed arrays.
- [ ] I/O writes have appropriate transactions, idempotency, or consistency guarantees.
- [ ] Reordering, batching, and parallelism do not alter meaningful order, errors, or arithmetic.
- [ ] Outputs of old and new versions are tested on edge cases.
- [ ] Benchmarks cover build, conversion, allocations, queries, output, and peak memory.
- [ ] A rollback path exists if optimization increases latency, memory, or data errors.
- [ ] Measured performance gains justify maintenance complexity.

## 22. Takeaways

- **Hot path design starts from actual access patterns**, not from renaming classes or picking a supposedly fast technology.
- **Keyed reads and sequential scans are two distinct needs**. Use indexes for sparse queries; use scan-friendly layouts for processing many elements.
- **Projections and hot/cold data splits** often reduce bytes processed before complex techniques are needed.
- **SoA, typed arrays, batching, ECS, and SIMD** can aid locality and throughput, yet effectiveness depends on workload, runtime, and hardware.
- **Algorithms can matter more than layout**: a correct incremental update can eliminate an \(O(N)\) pass, though it brings stateful invariants to protect.
- **Correctness is a non-negotiable constraint**: input data, ordering, snapshots, permissions, precision, idempotency, and transactions all require contracts.
- **Local mutation within a single owner** can fit DOP if outside callers observe clear data interfaces and consistent state.
- **Measure the full end-to-end path**: CPU optimizations help little if requests mainly wait on I/O; benchmarks omitting conversion and peak RAM are insufficient.
- **Keep architecture simple when benefits are unclear**. Every added index, numeric column, buffer, and version carries development and operational cost.

When designing a processing flow, start by asking: **"Under real usage conditions, which data is touched most often, at what frequency, and under what invariants?"** From there, build hot paths that read only the required data, choose structures by operation, separate I/O and implicit state, and **measure to prove** improvements without breaking business semantics. That is the meeting point between understandable design in Data-Oriented Programming and practical performance focus in Data-Oriented Design.
