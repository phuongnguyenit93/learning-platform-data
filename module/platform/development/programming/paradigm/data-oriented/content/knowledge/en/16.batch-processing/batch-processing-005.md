# Chunked Processing to Avoid Loading the Entire Dataset

In **DATA_ORIENTED_PROGRAMMING**, how data flows through a program matters just as much as the structure of each record. When processing a file with tens of millions of transactions, a naive chain like `readFile → JSON.parse → map → filter → reduce` can force the application to hold **the entire dataset and multiple intermediate copies** in memory. When inputs exceed available RAM or heap limits, that approach is not only slow—it can fail before computation finishes.

**Chunked processing** combines *streaming* I/O with small *batch processing* to cap live data in memory at any instant. Rather than keeping `N` records simultaneously in RAM, you keep only **one byte chunk being read**, **an incomplete record fragment**, **one batch of validated records**, and **only necessary aggregation state**. The trade-off is careful handling of record boundaries, ordering, mid-stream errors, backpressure, and consistency.

This lesson belongs to the **Batch Processing** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Its goal is designing transformation flows with explicit contracts that limit uncontrolled mutable state and ownership, then considering memory layout, locality, ECS, and SIMD when per-batch computation is heavy enough to benefit.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **I/O byte chunks**, **logical records**, and **processing batches**.
- Convert an `O(N)`-memory pipeline into one bounded by **chunk/batch size** and aggregation state.
- Explain why stream byte boundaries can split an NDJSON line or a multi-byte UTF-8 character, and how to reassemble properly before decoding.
- Write a TypeScript/Node.js program processing NDJSON in chunks, bounding record lengths, validating value ranges, summarizing per batch, and **awaiting outputs** before continuing.
- Analyze **backpressure**, concurrent batch counts, error handling, retries, idempotency, and controlled output publication.
- Identify when single-pass streaming works versus when indices, partitioning, external sorting, or multi-pass aggregation are required.
- Measure latency, throughput, peak memory, and GC; connect batch optimizations to SoA, cache, ECS, and SIMD without sacrificing correctness.

## 2. The Problem with Loading Everything

Suppose an application reads a 30-million-line `sales.ndjson` file where each line is a sales transaction. A risky implementation:

```ts
import { readFile } from "node:fs/promises";

async function loadAll(path: string) {
  const text = await readFile(path, "utf8");
  const sales = text.trimEnd().split("\n").map((line) => JSON.parse(line));
  return sales.filter((sale) => sale.quantity > 0);
}
```

This code is not necessarily wrong for small files, but on large datasets data can coexist in multiple forms: **the raw string**, **array of line strings**, **parsed objects after `JSON.parse`**, **filtered array**, plus runtime overhead. As record count rises, heap pressure, GC pauses, and out-of-memory risk grow accordingly.

If one million records average 200 payload bytes, raw content alone is roughly 200 MB in decimal calculation. **Never** assume total heap equals 200 MB: strings, objects, pointer arrays, hash maps, and copies carry separate overhead. At 30 million records, loading everything becomes unviable even if the math is just adding two numbers.

Let:

- `N`: total input records.
- `C`: byte size of the read chunk.
- `B`: records held in one batch.
- `L`: maximum byte limit for one logical record.
- `S`: state retained across batches (e.g., per-customer totals).

When loading everything, data memory typically scales as **`O(N)`**. With bounded chunked processing, application data memory shrinks toward **`O(C + L + B × decoded record size + S)`**, plus runtime buffers/metadata. The key requirement is **never building a global `N`-length result array** or an aggregation `Map` whose key count grows without bound.

## 3. Three Distinct Boundaries: Byte, Record, and Batch

A common design mistake calls all three concepts below a "chunk," leading to faulty assumptions:

| Concept | Example | Contract |
| --- | --- | --- |
| **I/O chunk** | 64 KiB of bytes emitted by `createReadStream` | Sized near the reader's request; **not guaranteed** to end on a record boundary |
| **Logical record** | One JSON object per NDJSON line | Decoded only once all bytes of the record have arrived |
| **Processing batch** | Up to 1,000 validated `Sale` records | Computed, persisted, and released without retaining previous batches |

```text
NDJSON file:
  {"sku":"A-01","quantity":2,...}\n{"sku":"B-02",...}\n...
                  ^ line 1 ends

I/O chunk 1: [first half of line 1..........]
I/O chunk 2: [rest of line 1][line 2][start of line 3]
I/O chunk 3: [rest of line 3]...

Parser: assemble bytes per line -> validate -> Sale
Batcher: gather up to B Sales   -> compute  -> flush output
```

In UTF-8, accented characters (such as Vietnamese text) span multiple bytes and can be split across two reads. Calling `chunk.toString("utf8")` on raw chunks and slicing strings without handling partial sequences can corrupt characters into replacement symbols. For standard NDJSON, you can **scan for the newline byte `0x0A` first**, assemble the complete line, and then decode UTF-8. Byte `0x0A` never occurs inside a valid multi-byte UTF-8 sequence, so scanning for it never splits a character.

Other formats need different parsers: **CSV with quoted fields containing newlines** cannot split records on `\n` alone; a single giant JSON array is not NDJSON; compressed inputs must decompress through a stream before framing records. Never assume an NDJSON line parser works for arbitrary text formats.

## 4. Processing Flow with Backpressure

```mermaid
flowchart LR
    A["File / data source"] --> B["Bounded byte reads"]
    B --> C["Line assembly & UTF-8 decode"]
    C --> D["Validate Sale contract"]
    D --> E["Batch up to B records"]
    E --> F["Sum batch revenue"]
    F --> G["Write output & await I/O"]
    G -. "Busy / slow" .-> E
```

The critical decision is **not reading ahead unboundedly when output is slow**. In asynchronous code, a simple model looks like:

```text
for await (record of source):
    batch.add(record)
    if batch full:
        result = summarize(batch)
        await sink.write(result)   // Wait for success or failure
        batch.clear()
```

While `await` waits for the write to finish, the loop pulls no further records. Slowness propagates back up to the reader; this is application-level **backpressure**. Node.js streams also offer buffering and `drain` signals, yet the core principle remains **never spawning unbounded unawaited writes**.

**Note:** `Promise.all(records.map(write))` across millions of records is not backpressure; it creates huge numbers of pending promises and writes. If parallelism is needed, cap **concurrent batches**, and specify output ordering and partial error behavior.

## 5. Example Contract: Batch Revenue Aggregation

We will build a **Node.js 20+ and TypeScript** program reading UTF-8 NDJSON where each line matches:

```json
{"sku":"A-01","quantity":2,"unitPriceMinor":12500}
```

Contract:

| Element | Specification |
| --- | --- |
| Format | One JSON object per line, LF or CRLF allowed; final line may omit LF |
| `sku` code | 1–32 ASCII characters `A–Z`, `0–9`, `-`; no silent case alteration |
| `quantity` | Safe integer in `1..1_000_000` |
| `unitPriceMinor` | Safe integer in `0..1_000_000_000`; agreed minor currency unit |
| Oversized record | Reject if any line before LF exceeds **16 KiB**, including trailing CR if present |
| Processing batch | Up to **1,000 valid records**, in arrival order |
| Output | One line per batch `{batchNumber,rowCount,revenueMinor}`; revenue as a **decimal integer string** |
| Blank lines / bad JSON | Throw error with line number; do not silently skip |
| Source immutability | Read inputs only; never mutate externally owned records |
| Empty file | Emit zero batches, produce an empty output file |

We intentionally **do not group by SKU across the whole file**. When each batch computes one total and writes immediately, cross-batch state stays constant. For a *file-wide* revenue total, a second pass can read the summaries and sum them using `bigint`. For *per-SKU* totals, examine distinct SKU cardinality and choose an appropriate algorithm, because a `Map<sku,total>` can grow unboundedly.

Calculation formula:

```text
revenueMinor(batch) =
    Σ BigInt(quantity) × BigInt(unitPriceMinor)
```

Reason for `bigint`: products and sums across many rows can exceed `Number.MAX_SAFE_INTEGER`. We validate input fields before converting to `bigint`, then serialize as strings because JSON does not serialize `bigint` natively.

## 6. TypeScript: Reading NDJSON via Bounded Byte Chunks

The example composes cleanly: line framing first, decoding and computation next, and write orchestration at the end. Line framing accepts `AsyncIterable<Uint8Array>`, working with file streams **or** synthetic test generators.

### 6.1. Frame Lines Before Decoding

```ts
import { createReadStream } from "node:fs";
import { open } from "node:fs/promises";
import { resolve } from "node:path";
import { TextDecoder } from "node:util";

const READ_CHUNK_BYTES = 64 * 1024;
const MAX_LINE_BYTES = 16 * 1024;
const BATCH_ROWS = 1_000;

type Line = Readonly<{ lineNumber: number; text: string }>;

async function* linesFromChunks(
  chunks: AsyncIterable<Uint8Array>
): AsyncGenerator<Line> {
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let pending = Buffer.alloc(0);
  let lineNumber = 0;

  function toText(lineBytes: Buffer): string {
    const noCR = lineBytes.length > 0 &&
                 lineBytes[lineBytes.length - 1] === 13
      ? lineBytes.subarray(0, lineBytes.length - 1)
      : lineBytes;
    return decoder.decode(noCR);
  }

  for await (const part of chunks) {
    const chunk = Buffer.isBuffer(part) ? part : Buffer.from(part);
    let start = 0;

    while (start < chunk.length) {
      const newline = chunk.indexOf(10, start); // LF = 0x0A
      const end = newline === -1 ? chunk.length : newline;
      const piece = chunk.subarray(start, end);

      if (pending.length + piece.length > MAX_LINE_BYTES) {
        throw new RangeError(
          "Line " + (lineNumber + 1) + " exceeds byte limit"
        );
      }

      if (newline === -1) {
        // Buffer.from copies small slice instead of retaining huge chunk.
        pending = pending.length === 0
          ? Buffer.from(piece)
          : Buffer.concat([pending, piece]);
        break;
      }

      // Found LF: line may span multiple chunks.
      const complete = pending.length === 0
        ? piece
        : Buffer.concat([pending, piece]);
      pending = Buffer.alloc(0);
      lineNumber++;
      yield { lineNumber, text: toText(complete) };
      start = newline + 1;
    }
  }

  // Final line without trailing LF is still a valid record.
  if (pending.length > 0) {
    lineNumber++;
    yield { lineNumber, text: toText(pending) };
  }
}
```

Correctness of this step rests on several choices:

- Splitting strictly on LF bytes. If LF falls across chunks, `pending` holds bytes until the line completes.
- Decoding with `TextDecoder(..., { fatal: true })` **after assembling full lines**, so invalid UTF-8 errors immediately instead of silently inserting replacement characters.
- Stripping at most one trailing CR byte to support CRLF. An embedded CR remains data for the parser to handle.
- Checking **byte length before concatenating buffers**, preventing untrusted inputs from growing a line buffer arbitrarily.
- Processing a final line lacking LF, while not generating a spurious blank line when a file ends cleanly with LF. **Genuine blank lines** between LFs still reach the parser and fail.

This example bounds logical records to 16 KiB. If business data requires larger objects, raise the limit **deliberately** after sizing memory capacity and testing extreme inputs; never remove the cap while claiming bounded peak memory.

## 7. Validating Records Before Batch Insertion

Having a complete line **does not** mean types and values are valid. Never cast the result of `JSON.parse` and assume JavaScript validated it.

```ts
type Sale = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

const SKU_PATTERN = /^[A-Z0-9-]{1,32}$/;

function parseSale(text: string, lineNumber: number): Sale {
  let decoded: unknown;
  try {
    decoded = JSON.parse(text) as unknown;
  } catch {
    throw new Error("Invalid JSON at line " + lineNumber);
  }

  if (decoded === null ||
      typeof decoded !== "object" ||
      Array.isArray(decoded)) {
    throw new Error("Line " + lineNumber + " must be a JSON object");
  }

  const raw = decoded as Record<string, unknown>;
  const { sku, quantity, unitPriceMinor } = raw;

  if (typeof sku !== "string" || !SKU_PATTERN.test(sku)) {
    throw new Error("Invalid SKU at line " + lineNumber);
  }
  if (typeof quantity !== "number" ||
      !Number.isSafeInteger(quantity) ||
      quantity < 1 || quantity > 1_000_000) {
    throw new Error("Invalid quantity at line " + lineNumber);
  }
  if (typeof unitPriceMinor !== "number" ||
      !Number.isSafeInteger(unitPriceMinor) ||
      unitPriceMinor < 0 || unitPriceMinor > 1_000_000_000) {
    throw new Error("Invalid unitPriceMinor at line " + lineNumber);
  }

  // New record keeps only fields needed for computation.
  return Object.freeze({ sku, quantity, unitPriceMinor });
}
```

`JSON.parse` may yield extra fields beyond the three needed; this example **ignores** them rather than carrying them forward. If strict schemas are needed, reject unknown fields at the boundary. `Sale` retains no reference to `decoded` and stores only strings and primitive numbers, avoiding unexpected nested mutations.

At large scale, reporting **line numbers** aids tracing data errors, while full line contents should not be logged blindly: inputs may hold PII, secrets, or huge payloads. Logs should carry error codes, locations, and diagnostic reasons.

## 8. Summarizing a Batch and Writing Bounded Outputs

```ts
type BatchSummary = Readonly<{
  batchNumber: number;
  rowCount: number;
  revenueMinor: string;
}>;

function summarize(
  rows: readonly Sale[],
  batchNumber: number
): BatchSummary {
  let revenue = 0n;
  for (const sale of rows) {
    revenue += BigInt(sale.quantity) *
               BigInt(sale.unitPriceMinor);
  }
  return Object.freeze({
    batchNumber,
    rowCount: rows.length,
    revenueMinor: revenue.toString(),
  });
}

async function processFile(
  inputPath: string,
  outputPath: string
): Promise<number> {
  if (resolve(inputPath) === resolve(outputPath)) {
    throw new Error("Input and output must be distinct files");
  }

  // "wx": create NEW file only, never overwrite existing output.
  // Illustrative batch write, not a full transactional commit flow.
  const output = await open(outputPath, "wx");
  const input = createReadStream(inputPath, {
    highWaterMark: READ_CHUNK_BYTES,
  });

  let batch: Sale[] = [];
  let batchNumber = 0;

  async function flush(): Promise<void> {
    if (batch.length === 0) return;
    batchNumber++;
    const summary = summarize(batch, batchNumber);
    const line = JSON.stringify(summary) + "\n";
    await output.writeFile(line, "utf8"); // Await I/O, no unbounded queue
    batch = [];                           // Drop reference to prior batch
  }

  try {
    for await (const item of linesFromChunks(input)) {
      batch.push(parseSale(item.text, item.lineNumber));
      if (batch.length === BATCH_ROWS) {
        await flush();
      }
    }
    await flush(); // Final batch may have fewer than 1,000 records.
    return batchNumber;
  } finally {
    input.destroy();
    await output.close();
  }
}

// CLI integration example:
// await processFile("sales.ndjson", "summaries.new.ndjson");
```

Batches are written **strictly in input order** because execution is sequential and awaits each write. Output uses one NDJSON line per batch. For 2,500 valid lines, the program emits **3 summaries** with `rowCount` values **1,000, 1,000, 500**; for an empty file, zero summaries.

**Regarding memory:** the program retains one ~64 KiB read chunk, one incomplete line up to 16 KiB, at most 1,000 `Sale` objects, one short output line, and runtime/stream overhead. This is an application-level structural bound, **not an exact guarantee on RSS or GC**. Node may reserve heap arenas and OS buffers outside variables visible in code.

**Regarding writes:** `FileHandle.writeFile` is awaited sequentially per summary line so pending write promises never accumulate. For very large outputs needing peak throughput, use a `Writable` stream and await `drain` when `write()` returns `false`. Backpressure correctness still hinges on one rule: **never let the producer outpace consumer capacity**.

**Regarding state after errors:** if input fails at line 2,001, the first two summaries **may already be written**. The example provides no whole-file transaction or rollback. Never treat an unfinished output file as published results. In production, write to a temporary file, verify all inputs and outputs, then publish via an appropriately constrained rename/commit step; if power-loss durability is needed, also consider platform disk-sync guarantees.

## 9. Testing Split Chunk Boundaries

Because `linesFromChunks` accepts `AsyncIterable`, we can directly test lines and CRLF sequences split mid-boundary:

```ts
async function* brokenChunks(): AsyncGenerator<Uint8Array> {
  yield Buffer.from('{"sku":"A-');
  yield Buffer.from('01","quantity":2,"unitPriceMinor":12500}\r');
  yield Buffer.from('\n{"sku":"B-02","quantity":1,');
  yield Buffer.from('"unitPriceMinor":3000}');
  // Second line intentionally omits trailing LF.
}

async function testLineBoundaries(): Promise<void> {
  const found: Sale[] = [];
  for await (const line of linesFromChunks(brokenChunks())) {
    found.push(parseSale(line.text, line.lineNumber));
  }
  if (found.length !== 2 ||
      found[0].sku !== "A-01" ||
      found[1].sku !== "B-02") {
    throw new Error("Chunk/CRLF/EOF reassembly failed");
  }
  const result = summarize(found, 1);
  // 2 × 12500 + 1 × 3000 = 28000
  if (result.rowCount !== 2 || result.revenueMinor !== "28000") {
    throw new Error("Batch total mismatch");
  }
}
```

To test UTF-8, build a JSON line containing Vietnamese characters in an extra description field, split the encoded bytes at arbitrary offsets, and feed them through the generator. Our parser permits extra fields while validating SKU, quantity, and price. **Never** simulate byte streams by slicing a JavaScript string by character index; slice the encoded `Uint8Array` itself.

To test the 16 KiB cap, emit an NDJSON line exceeding the threshold and verify `linesFromChunks` throws **before** concatenating an uncontrolled buffer. Each valid line must be read once regardless of how many chunks split it.

## 10. When Is Memory Bounded, and When Is It Not?

Replacing `readFile` with `createReadStream` **is not enough** to prevent heap exhaustion. Memory still scales with `N` if downstream stages collect every result:

```ts
// Even though the source streams, results still grow with total records.
const allSales: Sale[] = [];
for await (const line of linesFromChunks(source)) {
  allSales.push(parseSale(line.text, line.lineNumber));
}
```

Other pitfalls:

- **Single gigantic record:** parser accumulates a line missing LF or a huge JSON object; enforce per-record byte limits **before allocation**.
- **Too many distinct keys:** a `Map<sku,total>` across millions of distinct SKUs grows with SKU count, not batch size.
- **Producer outrunning consumer:** slow outputs pile up thousands of batches/promises.
- **Unbounded parallel batches:** each batch obeys limits individually, yet total RAM equals concurrent batches × batch size.
- **Unbounded decompression:** small compressed files can expand into massive byte volumes; apply limits to **decompressed data** and total accepted volume.
- **Database queries materializing all rows upfront:** DB APIs may buffer entire result sets even when application code uses a `for` loop; pick true cursors/streams and verify driver behavior.

Memory-bounding contracts should explicitly specify: `maxReadChunk`, `maxRecordBytes`, `maxBatchRows`, `maxInFlightBatches`, `maxAggregateKeys`, or disk-spill policies when exceeded. **No single batch-size parameter** protects every data structure in a pipeline.

## 11. Picking Batch Size and Backpressure

Too small a batch increases I/O calls, checks, allocations, and orchestration overhead. Too large a batch raises peak memory, time to first result, and rework cost on failures.

| Batch size | Potential benefits | Cost / risks |
| --- | --- | --- |
| Very small | Fast feedback, low memory, early error detection | Many writes and high orchestration overhead |
| Medium | Balances CPU, write count, and memory | Must measure on representative record sizes |
| Very large | Can lower per-batch overhead, suits some vectorization | Higher heap, higher latency, costlier rollback/retry |

An estimation model:

```text
memoryPeak ≈ readerBuffers + maxRecordBytes
           + maxInFlightBatches × batchBytes
           + aggregateState + writerBuffers + runtimeOverhead
```

This is an **estimate**, not an exact measurement equation. `batchBytes` must reflect **decoded heap object size**, not raw NDJSON bytes. For example, 1,000 records averaging 300 heap bytes consume ~300 KB of batch payload before overhead; actual measurements can vary noticeably.

### When Increasing Concurrency

For independent batches, up to `K` batches may process concurrently. If output must match source order, attach **sequence numbers** and publish in order, buffering early completions in a bounded buffer. Waiting on the slowest batch can swell reorder buffers and latency. Both `K` **and** reorder buffer capacity are part of the contract.

In revenue summation, each batch computes independently; if applying stateful per-customer discounts across batches, coordinate state by key or partition data so each customer executes in order.

## 12. Operations That Stream Easily vs. Those That Do Not

Not every problem finishes in one pass with constant memory:

| Task | Chunkable? | State required |
| --- | --- | --- |
| Count valid records | Yes, single pass | One counter |
| Whole-file sum, min/max | Yes, single pass | A few accumulator variables; safe numeric types |
| Filter and emit matching rows | Yes, single pass | One row/batch + output buffer |
| Totals per `sku` | Yes if SKU count is bounded/moderate | `Map` by key; can grow large |
| File-wide ID deduplication | Conditionally | Must remember seen IDs or use external sort/partition |
| Top-K | Yes in many cases | Heap/buffer of size `K`, tie-breaking rules |
| Full sort by timestamp | No general sort in constant memory | External merge sort: sort runs then merge |
| Exact median on general data | Not necessarily single-pass in tiny memory | Multi-pass algorithms, external storage, or specialized structures |
| Join two huge sets | Multiple strategies | Hash smaller side, partition, or external sort-merge |

**External sort** is the classic example of chunked processing:

1. Read as much data as fits in memory, sorting it into an ordered *run*.
2. Write each run to a temporary file.
3. Use *k-way merge* to combine runs without reloading every record at once.

Output is fully sorted at the cost of extra I/O passes and temp files. Comparators, tie-breaking secondary keys, and post-failure temp cleanup must all be specified.

Aggregating across millions of SKUs can also **hash-partition by SKU**, flush partitions, and process each memory-sized partition independently—provided key skew, partition sizes, and oversized-partition fallbacks are checked. **Streaming does not eliminate storage needs**; it gives control over **where** and **when** data is retained.

## 13. Transaction Boundaries, Retries, and Idempotency

For huge files, failing 90% through is an expected scenario. Two often-confused concepts:

- **Exactly-once effect** requires coordinating source, computation, and sink so retries never produce duplicate effects.
- **Idempotency** means re-executing the same work unit does not alter final outcomes beyond intent. Writing `set total = computedValue` keyed by batch can be idempotent; `increment total += computedValue` can double-count if repeated.

A batch might carry an identifier:

```text
jobId, sourceVersion, partitionId, batchSequence, schemaVersion
```

Yet **row-order-based `batchSequence`** stays stable only when source and order are fixed. If a file mutates or query cursor ordering shifts between runs, batch IDs cannot safely be reused as representing identical data. Versioned sources or deterministic idempotency keys are required.

### Three Publication Strategies

1. **Whole-file:** write `output.tmp`, publish final file only after full processing and verification succeed; clean temp files on failure. Actual atomicity/durability depend on filesystem rename/`fsync` behavior.
2. **Per-batch:** write results keyed by batch, mark committed upon sink confirmation; on retry, check keys or upsert per contract.
3. **Offset/sequence checkpoint:** persist source position alongside aggregate state and output status. Byte offsets only remain valid if the source never mutates and the parser recovers exact record boundaries.

To prevent data loss, **never confirm batch completion before its outputs commit** to the destination under the chosen mechanism. With message brokers, acks, transactions, and retries must obey exact broker semantics. A `for await` loop alone never yields an exactly-once effect.

### Policies for Corrupt Records

| Policy | When to consider | Risk |
| --- | --- | --- |
| **Fail-fast** | Integrity required, zero missing rows tolerated | May require reprocessing lots of data after fixing source |
| **Quarantine / dead-letter** | Isolate errors to keep running and fix later | Must track error counts, protect sensitive payloads |
| **Controlled skip** | Approximate analytics accepted by business | Incomplete results; must report drop rate |

The TypeScript example above uses **fail-fast**. Switching to skipping requires updating the output contract, logging error metrics, and setting rejection thresholds when error rates spike. Never silently drop invalid rows and claim an exact whole-file revenue total.

## 14. Reading from Databases or APIs in Chunks

For files, chunks correspond to stream bytes. For databases or HTTP, boundaries differ:

**Database cursors:** many drivers offer APIs fetching row groups without pulling the entire result set into RAM. Verify the driver genuinely streams, check how long cursors/transactions stay open, timeouts, isolation levels, and resource cleanup. If records mutate during the scan, choose snapshots or continuation rules carefully.

**OFFSET/LIMIT pagination:** simple to write, but large offsets get slow, and mid-scan mutations can skip or duplicate rows.

**Keyset pagination:** with a stable sort key, fetch the next page using "greater than last seen key." Add tie-breaker columns if the sort key is non-unique. Keyset alone still does not provide a consistent snapshot over mutating data.

**HTTP streaming:** process response bodies by bytes or individual messages; cap record size, timeouts, retries, and consumer pace. If an upstream API returns one giant JSON array, a streaming JSON parser is needed—calling `response.json()` defeats bounded memory.

For compressed inputs, chunked transformation should happen **after controlled decompression**. Bounding decompressed bytes, per-record bytes, and batches protects against small compressed payloads expanding into massive streams.

## 15. Connections to Locality, SoA, ECS, and SIMD

Bounding memory does more than prevent OOMs. When a batch fits certain cache tiers or exhibits predictable access patterns, batching can also improve **locality**.

### AoS and SoA Within a Batch

A `Sale[]` batch of objects is convenient for business validation and error reporting, yet if a hot calculation reads only `quantity` and `unitPriceMinor`, validated data can be projected into columns:

```ts
function toColumns(batch: readonly Sale[]) {
  const quantities = new Float64Array(batch.length);
  const prices = new Float64Array(batch.length);
  for (let i = 0; i < batch.length; i++) {
    quantities[i] = batch[i].quantity;
    prices[i] = batch[i].unitPriceMinor;
  }
  return { quantities, prices };
}
```

Contiguous numeric columns suit indexed loops and vectorization. **However**, `Float64Array` plus `number` multiplication/summation does not preserve exact precision for huge totals like `bigint`. Where currency and numeric domains require exactness, keep `bigint` arithmetic or prove values remain in safe integer bounds. Converting to SoA only pays off when multi-pass processing gains outweigh column-building overhead.

### ECS

In an **Entity Component System**, systems iterate entities inside an archetype/chunk or dense component set. Work splits into **chunks** so each pass claims read/write ownership over a local region, boosting locality and worker distribution.

Chunking must preserve entity–component mappings and structural rules: adding/removing components can move an entity across archetypes. Never retain raw indices across structural updates unless the framework guarantees stability. Parallelism also requires explicit read/write sets to prevent conflicting writes.

### SIMD

Multiply/accumulate operations across uniform numeric arrays in a batch may leverage hardware vector instructions. Batching places data into vectorizable regions, yet **does not guarantee the JIT emits SIMD**. Actual vectorization depends on language, compiler, CPU, numeric types, error checks, and summation order.

SIMD or reordered floating-point additions can also introduce rounding variations. For financial reporting, accuracy and calculation rules outweigh forcing non-equivalent optimizations.

## 16. How to Benchmark a Chunked Pipeline

Do not benchmark `summarize` on an in-memory array alone, since the primary goal is **avoiding full dataset loads**. Benchmarks must cover file reading, line framing, decoding, validation, aggregation, and output writing.

| Metric | Question answered |
| --- | --- |
| **Throughput** (lines/s, MB/s) | How much useful work does the pipeline finish? |
| **Peak RSS / heap used** | Does peak memory stay flat as files scale from 1M to 100M lines? |
| **Bytes allocated / GC pauses** | Are there excessive per-line objects or buffer copies? |
| **Time to first summary** | Do oversized batches hurt initial latency? |
| **Write latency / consumer wait** | Does slow output force producer backpressure? |
| **CPU time by phase** | Is JSON parsing, validation, summation, or writing dominant? |
| **Error rate** | Are there oversized lines, bad JSON, or range errors? |
| **Output accuracy** | Do total rows and revenue across summaries match truth? |

A useful measurement matrix:

| Variant | Read chunk | Batch rows | Max in-flight | Dataset | Notes |
| --- | ---: | ---: | ---: | --- | --- |
| A | 16 KiB | 100 | 1 | Small / medium / large | Baseline |
| B | 64 KiB | 1,000 | 1 | Same data | This lesson's example |
| C | 256 KiB | 5,000 | 1 | Same data | Measures throughput / memory trade-off |
| D | 64 KiB | 1,000 | 4 | Same data | Needs reorder and concurrency control |

There is no pre-ordained winner in the table: measure against your real disks, CPUs, runtimes, schemas, and record distributions. In Node.js, JIT warmup, GC, OS page caches, and storage speed affect results sharply. Short runs often measure hot caches rather than steady-state I/O.

When processing multiple files concurrently, **each job** having bounded batches still scales total RAM with concurrent jobs. Bounds must include orchestrator-level `maxConcurrentJobs`.

## 17. Common Mistakes

1. **Calling `readFile` and slicing into batches afterward:** data was already loaded in full; splitting later never fixes the initial memory peak.
2. **Confusing byte chunks with JSON lines:** chunks hold partial or multiple lines; parser state must span chunk boundaries.
3. **Decoding UTF-8 per chunk and concatenating blindly:** multi-byte characters get split; assemble record boundaries or use proper streaming decoders.
4. **Allowing unbounded record lengths:** one malformed line missing LF exhausts heap despite a small stream `highWaterMark`.
5. **Spawning unbounded `Promise.all`:** accumulates batches/promises and destroys backpressure.
6. **Accumulating all outputs in an array:** streaming producer paired with a consumer materializing everything.
7. **Unbounded keyed aggregation:** a `Map` across millions of keys still overflows RAM; use external aggregation or partitioning.
8. **Assuming per-batch write success = whole-job atomicity:** failures leave partial results; explicit publication/checkpoint policies are needed.
9. **Retrying with non-idempotent increments:** re-running a batch can double-count revenue.
10. **Using offset pagination on live data without a snapshot:** risks skipping or duplicating rows.
11. **Increasing batch size expecting unconditional speedup:** oversized batches raise latency, peak RAM, and retry costs.
12. **Assuming SoA/SIMD guarantees both speed and accuracy:** conversion overhead, vectorization limits, and numeric semantics apply.
13. **Benchmarking only computation while omitting parsing/writing:** measures the wrong thing and ignores why streaming exists.
14. **Forgetting resource cleanup on errors:** leaking file handles/cursors or leaving partial output files visible as final results.

## 18. Applied Exercises

An online learning platform exports **80 million activity events** daily as NDJSON:

```json
{"studentId":"S-101","courseId":"C-DOP","eventType":"completed","lessonId":"L-07","timestampMs":1760000000000}
```

The system must count completion events per course and feed dashboard data. There are hundreds of thousands of learners, tens of thousands of courses, and events may arrive slightly out of timestamp order.

1. Define a **contract** covering line format, max length, IDs, timestamps, valid events, and bad-line handling. Distinguish "completion event count" from "unique lessons completed," since the latter requires deduplication.
2. Design the `source → parser → validator → batch → aggregator → sink` pipeline with explicit memory caps per stage. Identify where copying data is permitted.
3. If only total completion event count is needed, propose a constant-memory streaming `reduce`. For per-`courseId` counts, size the `Map` state and determine when partitioning is needed.
4. Propose generating **partial aggregates** per partition or batch and merging by key without loading 80 million events into RAM.
5. If inputs contain duplicate event IDs requiring exact whole-day deduplication, compare holding `Set<eventId>` against external sorting or hash partitioning. Propose event identity and dedup rules.
6. Present a backpressure policy when the sink writes slower than the source reads. If running 8 batches concurrently, define pending batch bounds and how to preserve deterministic ordering if the dashboard requires it.
7. Describe checkpointing and idempotent upserts keyed by `(sourceVersion, partitionId, batchSequence)`. Specify post-commit batch confirmation conditions.
8. Benchmark various batch sizes. Measure throughput, peak memory, GC, error rate, time to first result, and count accuracy.
9. Identify when projecting timestamps and event types into contiguous numeric arrays pays off for batch calculation versus when conversion cost outweighs ID-hash lookups.

**Self-check:** a genuinely chunked pipeline bounds read bytes, record size, batch row count, in-flight batch count, and aggregation state. Calling `createReadStream` only solves **the source side**; bounds are also needed in the parser, transformations, and sink.

**Key takeaway:** chunked processing handles huge datasets by holding only enough data at a time. To realize its benefits, separate I/O chunks from logical records and compute batches; bound buffers, implement backpressure, control aggregation state, and define error/commit policies. Only after contracts are right and memory is bounded should you tune batch size, locality, SoA, ECS, or SIMD using full-pipeline measurements.
