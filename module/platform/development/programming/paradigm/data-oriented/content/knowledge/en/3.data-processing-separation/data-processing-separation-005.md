# Reusing the Same Data for Multiple Processing Paths

In the **Separating Data and Processing** chapter of **Data-Oriented Programming (DOP)**, a useful principle is keeping data in a form with an explicit contract and letting multiple functions or components process it for different purposes. The same set of measurements can be used to compute averages, detect alerts, plot charts, export reports, and persist records. Each task needs its own transformation, yet it is not necessary to build an independent data source for each one.

This mindset helps reduce duplicated reading and normalization logic, avoid out-of-sync data copies, and make each processing path easier to test. When data volumes grow, transformations can also be organized into multiple scan passes, batch processing, or suitable representations such as **SoA** and **ECS**. Optimization choices must balance reading, copying, allocation, and synchronization costs against the benefits of reuse.

## 1. Data Reuse Differs from Code Reuse

These two ideas are related but not identical:

- **Code reuse:** a function, library, or algorithm is called in multiple places.
- **Data reuse:** the same body of information can be read or transformed by multiple tasks without collecting and normalizing it again from scratch.

For example, a sensor system receives 10,000 samples over an interval. From the same sample set, the system can:

| Need | Processing | Output |
|---|---|---|
| Display average temperature | Filter valid samples, sum, and count | A single average value |
| Detect overheating | Compare temperatures against threshold | List of alerts |
| Plot chart | Project timestamp and temperature into points | Series of data points |
| Export report | Select fields and format | CSV or JSON |
| Persist | Map to storage schema | Records or write batch |

If every need reads the device itself, decodes payloads itself, and normalizes units itself, logic gets duplicated. When conversion rules change, different paths may produce different results despite describing the same measurement. Creating a **shared ingestion and normalization boundary** ensures tasks start from the same data meaning.

## 2. Creating a Canonical Data Shape at the Boundary

Distinguish raw external data from validated and normalized data:

```ts
type RawSensorPayload = Readonly<{
  device: string;
  time: string;
  temperature: number;
  humidity?: number;
}>;

type SensorSample = Readonly<{
  sensorId: string;
  timestampMs: number;
  temperatureC: number;
  humidityPct: number | null;
}>;
```

External payloads may use different field names, string timestamps, unclear units, or missing data. After validation and normalization, downstream steps use the SensorSample contract: sensor ID, timestamp in milliseconds, temperature in degrees Celsius, and humidity in percent or null.

A boundary function can convert raw data into a typed result:

```ts
type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; reason: string }>;

function normalizePayload(
  raw: RawSensorPayload
): ParseResult<SensorSample> {
  const timestampMs = Date.parse(raw.time);
  if (!raw.device.trim()) {
    return { ok: false, reason: "Missing sensor ID" };
  }
  if (!Number.isFinite(timestampMs) ||
      !Number.isFinite(raw.temperature)) {
    return { ok: false, reason: "Invalid timestamp or temperature" };
  }
  if (raw.humidity !== undefined &&
      (!Number.isFinite(raw.humidity) ||
       raw.humidity < 0 || raw.humidity > 100)) {
    return { ok: false, reason: "Humidity outside 0..100% range" };
  }

  return {
    ok: true,
    value: {
      sensorId: raw.device.trim(),
      timestampMs,
      temperatureC: raw.temperature,
      humidityPct: raw.humidity ?? null,
    },
  };
}
```

After this step, business functions do not need to know whether the original payload named the field device or sensorId, nor parse dates themselves. They receive the same validated contract.

**Note on canonical data:** this does not mean the entire system is restricted to a single data type. Raw data, canonical data, computation-optimized data, and presentation data can differ. What matters is keeping **meanings and conversion rules explicitly defined**, so every representation has a transparent origin and purpose.

## 3. One Data Source, Multiple Independent Processing Functions

Suppose we have samples: ReadonlyArray<SensorSample>. We can write multiple transformations, each taking the sample set and necessary policy parameters, then returning a specific result.

```ts
type TemperatureAlert = Readonly<{
  sensorId: string;
  timestampMs: number;
  temperatureC: number;
}>;

type ChartPoint = Readonly<{
  time: number;
  value: number;
}>;

type ExportRow = Readonly<{
  sensor: string;
  measuredAt: string;
  temperatureC: number;
  humidityPct: number | null;
}>;

function averageTemperature(
  samples: ReadonlyArray<SensorSample>,
  sensorId: string
): number | null {
  let sum = 0;
  let count = 0;
  for (const sample of samples) {
    if (sample.sensorId !== sensorId) continue;
    sum += sample.temperatureC;
    count++;
  }
  return count === 0 ? null : sum / count;
}

function findTemperatureAlerts(
  samples: ReadonlyArray<SensorSample>,
  thresholdC: number
): TemperatureAlert[] {
  const alerts: TemperatureAlert[] = [];
  for (const sample of samples) {
    if (sample.temperatureC >= thresholdC) {
      alerts.push({
        sensorId: sample.sensorId,
        timestampMs: sample.timestampMs,
        temperatureC: sample.temperatureC,
      });
    }
  }
  return alerts;
}

function toChartPoints(
  samples: ReadonlyArray<SensorSample>,
  sensorId: string
): ChartPoint[] {
  return samples
    .filter((sample) => sample.sensorId === sensorId)
    .map((sample) => ({
      time: sample.timestampMs,
      value: sample.temperatureC,
    }));
}

function toExportRows(
  samples: ReadonlyArray<SensorSample>
): ExportRow[] {
  return samples.map((sample) => ({
    sensor: sample.sensorId,
    measuredAt: new Date(sample.timestampMs).toISOString(),
    temperatureC: sample.temperatureC,
    humidityPct: sample.humidityPct,
  }));
}
```

The functions above read the same sample collection yet produce distinct outputs:

- averageTemperature only needs one sensor's data and returns a number or null.
- findTemperatureAlerts additionally needs a temperature threshold and returns alerts.
- toChartPoints produces a projection containing only time and value for one sensor.
- toExportRows converts canonical data into a structure suited for report exports.

None of these functions need to mutate samples. Parameters like sensorId and thresholdC express external policies rather than reading global variables. Consequently, each transformation can be tested independently and the same dataset reused across multiple contexts.

## 4. Combining Multiple Outputs from the Same Snapshot

A dashboard may simultaneously need averages, alerts, chart points, and export data. The orchestrator can invoke each function with the same snapshot:

```ts
type DashboardView = Readonly<{
  averageC: number | null;
  alerts: ReadonlyArray<TemperatureAlert>;
  chart: ReadonlyArray<ChartPoint>;
  exportRows: ReadonlyArray<ExportRow>;
}>;

function buildDashboard(
  samples: ReadonlyArray<SensorSample>,
  sensorId: string,
  alertThresholdC: number
): DashboardView {
  return {
    averageC: averageTemperature(samples, sensorId),
    alerts: findTemperatureAlerts(samples, alertThresholdC),
    chart: toChartPoints(samples, sensorId),
    exportRows: toExportRows(samples),
  };
}
```

The processing flow can be visualized as follows:

```mermaid
flowchart TD
    A["External data source"] --> B["Decode, validate, and normalize"]
    B --> C["SensorSample snapshot"]
    C --> D["Calculate average"]
    C --> E["Find alerts"]
    C --> F["Build chart points"]
    C --> G["Build export rows"]
    D --> H["Dashboard / API"]
    E --> H
    F --> H
    G --> I["CSV / JSON"]
```

Branches can run sequentially or concurrently if the runtime allows and the snapshot is safely shared. The key condition is that they observe **the same data version** when business logic requires consistent outputs.

In the example, each function iterates over the array separately. That choice is readable and completely appropriate for moderate datasets or when calculations run at different times. If the dashboard continuously invokes all transformations over millions of samples, repeated scanning overhead can become an issue. At that point, measure and consider a unified aggregation pass.

## 5. Multiple Scans or a Single Processing Pass?

Reusing data does not mandate executing every task inside the same loop. Two common organizations exist:

| Approach | Characteristics | When appropriate |
|---|---|---|
| **Multiple separate transformations** | Each function scans data and builds one result | Moderate data size; independent tasks; prioritizing simplicity and reuse |
| **Single-pass multi-result aggregation** | One loop updates multiple accumulators and output lists | Multiple calculations always run together on large sets; scan/allocation cost is significant |

Suppose there are n samples and four transformations each scan the entire dataset. The simple approach reads data roughly four times, doing linear work around 4n. A combined function can reduce this to one pass n, though the loop logic becomes more complex and may need to maintain multiple intermediate states.

### Example: Aggregating Multiple Outputs in One Pass

```ts
type DeviceSummary = Readonly<{
  count: number;
  sumC: number;
  maxC: number | null;
  averageC: number | null;
}>;

type BatchAnalysis = Readonly<{
  summaries: ReadonlyMap<string, DeviceSummary>;
  alerts: ReadonlyArray<TemperatureAlert>;
  chartPoints: ReadonlyArray<ChartPoint>;
}>;

function analyzeBatch(
  samples: ReadonlyArray<SensorSample>,
  thresholdC: number
): BatchAnalysis {
  const accumulators = new Map<string, {
    count: number;
    sumC: number;
    maxC: number | null;
  }>();
  const alerts: TemperatureAlert[] = [];
  const chartPoints: ChartPoint[] = [];

  for (const sample of samples) {
    let current = accumulators.get(sample.sensorId);
    if (current === undefined) {
      current = { count: 0, sumC: 0, maxC: null };
      accumulators.set(sample.sensorId, current);
    }

    current.count++;
    current.sumC += sample.temperatureC;
    current.maxC = current.maxC === null
      ? sample.temperatureC
      : Math.max(current.maxC, sample.temperatureC);

    if (sample.temperatureC >= thresholdC) {
      alerts.push({
        sensorId: sample.sensorId,
        timestampMs: sample.timestampMs,
        temperatureC: sample.temperatureC,
      });
    }
    chartPoints.push({
      time: sample.timestampMs,
      value: sample.temperatureC,
    });
  }

  const summaries = new Map<string, DeviceSummary>();
  for (const [sensorId, value] of accumulators) {
    summaries.set(sensorId, {
      count: value.count,
      sumC: value.sumC,
      maxC: value.maxC,
      averageC: value.count === 0 ? null : value.sumC / value.count,
    });
  }

  return { summaries, alerts, chartPoints };
}
```

The analyzeBatch function computes count, sum, max, and average per sensor while producing alerts and chart points. Input data is read-only. Accumulators are local state for a single call, never shared across runs.

**Trade-offs:** this function creates an alert list, a chart-point list, and result maps; it still allocates memory for outputs. If only summary statistics are needed without keeping every point, omit chartPoints. If tasks are not always requested together, invoking separate functions can save work. A single pass is not automatically faster if it performs unnecessary extra work.

## 6. Reusing Data Does Not Mean Copying for Every Consumer

A dataset can be read directly by multiple functions via the same reference if the ownership contract permits. Copying the entire dataset before each function processes it can increase:

- memory consumption;
- copying and allocation time;
- garbage collector pressure;
- latency on large datasets;
- risk of copies drifting out of version sync.

Conversely, sharing a mutable structure across multiple consumers carries risk too: one consumer sorting, removing, or modifying elements can alter another consumer's results.

Therefore, distinguish:

1. **Sharing for reading:** multiple tasks receive the same snapshot and promise not to mutate data.
2. **Creating a projection:** a task builds an output structure containing only the fields it needs.
3. **Creating an independent copy:** needed when a consumer must mutate its own data or when ownership boundaries require isolation.
4. **Sharing for writing:** requires explicit synchronization, ownership, versioning, and update-ordering rules.

### Example of Accidental Mutation Risk

```ts
type Reading = Readonly<{ id: string; value: number }>;

function unsafeConsumer(rows: Reading[]): Reading[] {
  // sort() mutates the input array directly.
  return rows.sort((a, b) => a.value - b.value);
}

function safeConsumer(
  rows: ReadonlyArray<Reading>
): Reading[] {
  // Copy the list before sorting.
  return [...rows].sort((a, b) => a.value - b.value);
}
```

The safeConsumer function leaves the order of the original array untouched. The copy here is only a **shallow array copy**; Reading objects remain shared by reference. Since the function only reads id and value, that matches the contract. If a consumer must mutate nested objects, design a deep copy or a separate output type.

ReadonlyArray and Readonly are TypeScript-level constraints, not runtime immutability locks. If data arrives from other JavaScript code, plugins, or untrusted streams, validate and manage ownership at the boundary.

## 7. Using Projections Instead of Forcing Every Consumer onto One Large Structure

Consumers have different needs. Instead of passing a huge object containing every field to every API, build a **projection** tailored to the task:

| Consumer | Needed data | Possible projection |
|---|---|---|
| Temperature chart | timestampMs, temperatureC | ChartPoint[] |
| Alerts | sensorId, timestampMs, temperatureC | TemperatureAlert[] |
| Summary table | sensorId, averageC, maxC, count | DeviceSummary by sensor |
| Full data export | All canonical fields | ExportRow[] |

Projections offer three benefits:

- Expose only fields the consumer needs, reducing coupling to internal models.
- Create stable output contracts for UIs or other services.
- Choose formats and data types suited to the task, such as ISO strings for reports or millisecond numbers for charts.

A projection does not have to be a full materialized copy. It can be a read view, an iterator, a generator, or a field-selecting query. However, if a view depends on underlying mutable data, explicitly state its lifetime and consistency guarantees.

## 8. Combining Canonical Data with SoA, Batching, and ECS

A record shape that is easy to exchange is not necessarily the best layout for high-performance loops. You can keep SensorSample at the boundary, then convert once into columnar buffers shared by multiple numerical operations:

```ts
type SensorColumns = Readonly<{
  timestampMs: Float64Array;
  temperatureC: Float32Array;
  humidityPct: Float32Array;
}>;

function averageColumn(values: Float32Array): number | null {
  if (values.length === 0) return null;
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }
  return sum / values.length;
}

function maxColumn(values: Float32Array): number | null {
  if (values.length === 0) return null;
  let maximum = values[0];
  for (let i = 1; i < values.length; i++) {
    maximum = Math.max(maximum, values[i]);
  }
  return maximum;
}

const columns: SensorColumns = {
  timestampMs: Float64Array.from([1_000, 2_000, 3_000]),
  temperatureC: Float32Array.from([20, 22, 24]),
  humidityPct: Float32Array.from([55, 56, 58]),
};

const averageC = averageColumn(columns.temperatureC); // 22
const maximumC = maxColumn(columns.temperatureC);     // 24
```

In a **Structure of Arrays (SoA)** layout, values of the same field live in a contiguous array. Multiple operations such as average, max, and threshold filtering can read the same buffer without creating objects per sample at each step. This is one way to reuse **the same numeric data region** across multiple processing operations.

However, you must ensure columns align by index, share the same element count, and match sample order. Float32Array has limited precision; timestamps are kept in Float64Array to avoid precision loss on large timestamp values. The snippet does not yet handle missing/invalid samples, so it is only valid when buffers are built from valid samples.

In **ECS**, an entity might have Position, Velocity, Health, and RenderAppearance. Different systems read different subsets of components. The same component can be reused across multiple systems, but you must clarify which systems only read and which write. If systems run in parallel, scheduling rules or snapshots are required to prevent one system from reading state being updated by another.

**Batching** lets multiple consumers process a batch of data rather than invoking per element. Contiguous data and uniform operations can create favorable conditions for vectorization/**SIMD**, yet do not automatically guarantee the compiler or runtime emits SIMD instructions. Benchmark on the target platform.

## 9. Batch Data and Continuously Arriving Data

Not every system has all data upfront before processing. Distinguish:

| Model | Reuse strategy | Key concerns |
|---|---|---|
| **Batch** | One snapshot passes through multiple transformations | Batch size, scan count, snapshot retention time |
| **Streaming** | Each event passes through multiple steps; aggregate state is maintained | Ordering, duplicate events, late arrivals, checkpoints, and replayability |
| **Micro-batch** | Collect events over a short window then process together | Batching latency and buffer capacity |

For example, computing per-sensor average temperature on an event stream can maintain sum and count rather than keeping the entire history. If a late event arrives or gets corrected, the system must know how to adjust the result. A stateful accumulator cannot infer deleted data on its own without compensating records or recomputation mechanisms.

### Streaming Accumulator with Explicit Inputs

```ts
type AverageState = Readonly<{
  sum: number;
  count: number;
}>;

function addSample(
  state: AverageState,
  value: number
): AverageState {
  if (!Number.isFinite(value)) {
    throw new Error("Invalid sample value");
  }
  return {
    sum: state.sum + value,
    count: state.count + 1,
  };
}

function currentAverage(state: AverageState): number | null {
  return state.count === 0 ? null : state.sum / state.count;
}

let state: AverageState = { sum: 0, count: 0 };
for (const value of [20, 22, 24]) {
  state = addSample(state, value);
}
console.log(currentAverage(state)); // 22
```

Each call to addSample takes the old state and a new value, then returns the next state. State is not mutated in place in this example; the caller explicitly manages updates via state = .... Under very high load, you can choose a locally mutable accumulator to reduce allocations, provided ownership is bounded and that side effect is declared.

## 10. Consistency When Multiple Consumers Share Data

If multiple processing paths run on the same data source, they can accidentally observe different versions. For example, the average calculation reads data before a new sample arrives, whereas the chart reads after the new sample is added. Dashboard outputs then no longer reflect one consistent snapshot.

Common strategies:

- **Versioned immutable snapshots:** create a logical dataset at a defined point; all consumers of a request read that same snapshot.
- **Versions or watermarks:** attach a version number, cutoff timestamp, or watermark to show how far data has been included.
- **Read models/materialized views:** store derived results for repeated queries; define the source of truth and update rules.
- **Order coordination:** when one step writes data, subsequent read steps run only after the update completes or is published.
- **Idempotency and replay:** in event pipelines, define how duplicate events are handled or how recovery from checkpoints works.

A snapshot does not necessarily mean copying every byte. It can be a logical version of data managed by transactions, immutable collections, or copy-on-write mechanisms. The choice depends on the storage engine and consistency requirements.

## 11. Common Mistakes When Reusing Data

**Each consumer re-normalizes data on its own.** This spreads the same rule across multiple places and easily creates discrepancies. Normalize at the appropriate boundary, then share the validated contract.

**Sharing mutable structures without defining write permissions.** One consumer sorting an array can corrupt another consumer's output. Use read-only snapshots, intentional copies, or explicit ownership.

**Making full copies for every task.** Copying can consume memory and time. Prefer small projections or views where suitable; copy only when write isolation or version stability is required.

**Cramming all processing into one giant pipeline.** A single loop may reduce scan passes, yet becomes hard to maintain, hard to toggle individual consumers, and forces computing unneeded outputs. Split functions by purpose; fuse hot paths only when measurements show a benefit.

**Storing multiple derived copies without sync rules.** Summary tables, caches, and precomputed reports can go stale. Define the source of truth, versioning, invalidation policy, and recomputation capability.

**Using one oversized canonical structure for every interface.** API payloads, simulations, and report exports have different requirements. Keep the domain model clear and build projections at consumer boundaries.

**Assuming the same reference means the same snapshot.** If the source can still change, two consumers running at different times may observe different contents. Lock down versions whenever business logic demands consistency.

## 12. Practical Application Workflow

1. **Identify the source of truth:** does data come from an API, database, file, event stream, or in-memory buffer? Who owns it and who may write to it?
2. **Define the canonical contract:** fields, types, units, validation rules, missing values, and schema version.
3. **List consumers:** dashboards, alerts, reports, storage, simulations, or ECS systems. Note which fields each consumer needs and at what frequency.
4. **Separate transformations:** each function takes required data and policies and returns named-field results; keep I/O and side effects in the orchestration layer.
5. **Specify ownership and snapshots:** are consumers read-only or allowed to write? Can they run concurrently? Do they require the same data version?
6. **Choose execution strategy:** multiple passes for clarity, single-pass aggregation for hot paths, projections, SoA, batching, or streaming depending on the workload.
7. **Measure and verify:** compare latency, throughput, allocations, memory, copy overhead, and correctness of every result. Include conversion costs to alternative data layouts.

## 13. Self-Check Exercises

### Scenario A — One Dataset for Dashboard and Reports

A sales app receives the day's list of transactions. The dashboard needs total revenue and order count; the report needs individual transaction rows; alerts need to find high-value orders. How should data be reused?

> **Hint:** Normalize transactions once into an explicit contract. Write separate transformations for aggregation, row export, and threshold detection. If all three always run over millions of transactions, measure scan overhead and consider one combined aggregation pass while keeping the report projection separate.

### Scenario B — Consumer Accidentally Mutates Data

A chart-building function sorts a shared array directly. Afterward, the average calculation produces a different result because sample order changed. How should this be fixed?

> **Hint:** Change the input contract to read-only, copy before sorting, or accept an already-ordered iterator. If sorting is the pipeline's responsibility, perform it once at the boundary and publish the snapshot's ordering.

### Scenario C — Processing Millions of Entities

Simulation, rendering, and statistical analytics all read position components. Should three copies of the data be made for the three systems?

> **Hint:** Not by default. First determine whether systems are read-only or write, when they run, and their snapshot requirements. You can share read-only buffers within one phase, use SoA/chunks for scans, and emit small derived outputs. If a system updates positions, establish a version-publishing rule before other systems read.

## Conclusion

**Reusing the same data for multiple processing paths** starts by creating an explicit data contract and supplying it to multiple single-purpose transformations. DOP helps separate data from logic, clarify inputs/outputs, and limit shared mutation; DOD adds guidance on choosing scan passes, projections, SoA, batching, ECS, or SIMD based on access patterns and hardware limits. Not every consumer needs the same structure or its own copy. Identify the source of truth, ownership, snapshot version, and conversion cost; then test outputs and benchmark representative workloads to choose between **multiple clear transformations** and **an efficient unified processing path**.
