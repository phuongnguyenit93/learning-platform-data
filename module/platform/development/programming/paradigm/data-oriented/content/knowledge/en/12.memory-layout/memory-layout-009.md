# Representing Variable-Length Data in a Columnar Layout

## 1. The Problem: A Column Does Not Always Hold Fixed-Size Elements

In **Data Oriented Programming (DOP)**, we clarify data shapes and contracts, separate processing rules from storage, and control mutable state. From a **Data-Oriented Design (DOD)** angle, we also choose physical layouts so access patterns exploit memory locality, CPU caches, batch processing, and, where fitting, SIMD.

A column of 32-bit integers is straightforward: each value occupies 4 bytes, so the address of element `i` is `base + 4*i`. However, the following values do not have fixed sizes:

- UTF-8 strings: `"An"`, `""`, `"Học"` have different byte counts.
- Long text or binary payloads: length varies by record.
- Nested arrays: student A has 2 scores, student B has 0 scores, student C has 20 scores.
- A list of tags, list of IDs, or event sequence attached to each row.

Storing each row as a separate object holding pointers to separate strings/arrays is easy to write, yet requires managing many allocations, memory regions can scatter, and scanning one column may chase many references. A **columnar layout** separates each field into its own data region, letting readers fetch only needed columns without loading every field of an object.

This lesson's challenge is: **how do we store variable-length values in contiguous buffers while quickly locating row boundaries, distinguishing null from empty, and controlling updates?**

After this lesson, you will be able to:

1. Explain the `offsets + data + validity` model for strings/bytes.
2. Read a row using two offsets, distinguishing row index from byte index.
3. Represent variable-length lists using offsets into a child array.
4. Understand dictionary encoding, chunks, buffer sharing, and data lifecycles.
5. Analyze access, insert/delete, memory, and batch-processing costs.
6. Write encoders/decoders and invariant checks in TypeScript, then measure on real workloads.

## 2. From Row-Oriented Data to Column-Oriented Data

Suppose we have a learners table:

| learnerId | name | tags |
|---|---|---|
| 101 | An | `["js", "data"]` |
| 102 | Bình | `[]` |
| 103 | null | `["simd"]` |

**Row-oriented / AoS layout** bundles all attributes of one learner:

~~~typescript
type Learner = Readonly<{
  learnerId: number;
  name: string | null;
  tags: readonly string[];
}>;

const learners: readonly Learner[] = [
  { learnerId: 101, name: "An", tags: ["js", "data"] },
  { learnerId: 102, name: "Bình", tags: [] },
  { learnerId: 103, name: null, tags: ["simd"] },
];
~~~

Logically this is clear and may fit a single-learner detail screen perfectly. Yet in many runtimes, objects, strings, and arrays can reside in separate memory regions. Do not assume JavaScript `Learner[]` is a contiguous binary sequence of structs like C/C++.

**Column-oriented / SoA layout** splits fields:

~~~text
learnerId: [101, 102, 103]           -> fixed-width numeric column

name:      ["An", "Bình", null]        -> variable-length string column

tags:      [["js","data"], [], ["simd"]]
                                       -> variable-length list column
~~~

By splitting columns, a statistic needing only `learnerId` does not have to touch names or tags. Yet to represent `name` and `tags` genuinely in contiguous buffers, we need **metadata marking the boundaries of each value**.

**Key distinction:** logical data types (`string | null`, `string[]`) do not have to mirror in-RAM layout. Applications can accept/return understandable objects while using columnar buffers inside bulk-processing layers.

## 3. Three Fundamental Buffers: Offsets, Values, and Validity

A common way to store a variable-length string column uses:

1. **Offsets buffer:** integer array marking the start position of each value inside the byte region.
2. **Values/data buffer:** a byte sequence concatenating string contents in row order.
3. **Validity bitmap (optional):** marks which rows hold a value and which are `null`.

Consider four values:

~~~text
row 0: "An"    -> 2 UTF-8 bytes
row 1: ""      -> 0 UTF-8 bytes
row 2: null    -> no value
row 3: "Học"   -> 5 UTF-8 bytes
~~~

The offsets array has `N+1` elements for `N` rows:

~~~text
row index:       0      1      2      3
logical value:  "An"   ""     null   "Học"

offsets:       [0,     2,     2,     2,     7]
                |------|             |-------|
                  "An"                  "Học"

data bytes:     [41, 6E, 48, E1, BB, 8D, 63] (hexadecimal)
                 A   n   H    o-with-dot    c

validity bits: [1,     1,     0,     1]
                valid valid  null  valid
~~~

Here character `ọ` encodes in UTF-8 as three bytes `E1 BB 8D`. Therefore `"Học"` takes 5 bytes, even though string length in a programming language's character units may differ. **Offsets count bytes, not characters, code points, or graphemes.**

Row `i`'s value lies in the **half-open** slice:

\[
\text{bytes}_i
=
\text{data}\big[\text{offsets}[i]:
\text{offsets}[i+1]\big)
\]

Byte length:

\[
\text{lengthBytes}_i
=
\text{offsets}[i+1]-\text{offsets}[i]
\]

Looking up a row's slice and length takes two offset reads, usually `O(1)`, **yet decoding the string still takes time proportional to its byte count**. For `null`, check the bitmap first and skip decoding data.

### Why Is a Bitmap Also Needed?

Row 1 has empty string `""`, and row 2 is `null`. Both have `offsets[i] = offsets[i+1]`. Looking only at offsets cannot distinguish "present but empty" from "absent (null)." A validity bit resolves this.

Convention in this example: **bit 1 = present, bit 0 = null**. Four rows `[1,1,0,1]` pack into byte `00001011` when the least-significant bit corresponds to row 0. Exact bit ordering must be agreed in contracts and when interchanging with external libraries.

## 4. Invariants to Protect for Variable-Length Columns

An offset/data format is safe only with tight contracts:

| Invariant | Meaning |
|---|---|
| `offsets.length = N + 1` | Start and end positions exist for every row |
| `offsets[0] = 0` | Starts at the beginning of the data buffer in this lesson's canonical form |
| `offsets[i] <= offsets[i+1]` | Each slice has non-negative length |
| `offsets[N] = data.length` | End byte of the data region is defined |
| Every offset in `[0, data.length]` | No out-of-bounds buffer reads |
| `validity.length = ceil(N/8)` | Enough bits exist to flag every row |
| Null has two equal offsets in canonical form | Reserves no byte span for null rows |
| Present slices decode as valid UTF-8 | No splitting multi-byte characters or producing malformed strings |

These are **canonical conventions for this learning example**. Some real-world formats/implementations permit a non-zero initial offset in a sliced view, or arbitrary offsets on null slots. When reading a specific format, follow its contract rather than imposing every invariant from this example.

### 32-Bit or 64-Bit Offsets?

With `Uint32Array`, each offset takes 4 bytes and the maximum value is `2^32 - 1` bytes (about 4.29 GB). Many popular formats use **signed int32** offsets, where the positive limit is smaller, up to `2^31 - 1`; 64-bit offset variants serve larger buffers.

Choose offset types by **actual format and library compatibility**, not just by type name. With large row counts or huge payloads, usually split into chunks so no single contiguous buffer exceeds runtime limits.

## 5. TypeScript Example: Encoding a UTF-8 Column

We implement a self-contained example using standard `TextEncoder`, `TextDecoder`, and typed arrays. It expects data that has passed basic type validation; validators for untrusted input belong in an earlier step.

~~~typescript
type Utf8Column = Readonly<{
  length: number;
  offsets: Uint32Array; // N + 1 elements
  values: Uint8Array;   // Contiguous UTF-8 bytes
  validity: Uint8Array; // 1 bit/row: 1 = present
}>;

function buildUtf8Column(
  rows: readonly (string | null)[]
): Utf8Column {
  if (!Number.isSafeInteger(rows.length) ||
      rows.length >= 0xFFFFFFFF) {
    throw new RangeError("Too many rows for Uint32 example");
  }

  const encoder = new TextEncoder();
  const offsets = new Uint32Array(rows.length + 1);
  const validity = new Uint8Array(Math.ceil(rows.length / 8));
  const chunks: Uint8Array[] = [];
  let byteCount = 0;

  for (let i = 0; i < rows.length; i++) {
    const value = rows[i];
    if (value !== null) {
      if (typeof value !== "string") {
        throw new TypeError("Only string or null accepted");
      }
      const encoded = encoder.encode(value);

      if (encoded.length > 0xFFFFFFFF - byteCount) {
        throw new RangeError("Data buffer exceeds offset limit");
      }
      chunks.push(encoded);
      byteCount += encoded.length;
      validity[i >> 3] |= 1 << (i & 7);
    }
    offsets[i + 1] = byteCount;
  }

  const values = new Uint8Array(byteCount);
  let cursor = 0;
  for (const chunk of chunks) {
    values.set(chunk, cursor);
    cursor += chunk.length;
  }

  return {
    length: rows.length,
    offsets,
    values,
    validity
  };
}
~~~

Step-by-step meaning:

1. Iterate in row order; `TextEncoder` encodes strings to UTF-8.
2. After appending row `i`'s bytes, record cumulative byte count in `offsets[i+1]`.
3. For non-null rows, set the corresponding validity bit.
4. For empty strings, validity bit is still 1 while byte count does not increase.
5. For null, append zero bytes and leave the bit unset.
6. Finally allocate one contiguous `Uint8Array` and copy all byte chunks into it.

Using a `chunks` array makes the demo easy to follow, yet creates many intermediate allocations. High-performance implementations use two passes (count then write), growable buffers, or dedicated library builders to reduce allocations.

### 5.1. Reading One Row

~~~typescript
function readUtf8At(
  column: Utf8Column,
  index: number
): string | null {
  if (!Number.isSafeInteger(index) ||
      index < 0 || index >= column.length) {
    throw new RangeError("Invalid row index");
  }

  const byteIndex = index >> 3;
  const bitMask = 1 << (index & 7);
  if ((column.validity[byteIndex] & bitMask) === 0) {
    return null;
  }

  const start = column.offsets[index];
  const end = column.offsets[index + 1];
  return new TextDecoder("utf-8", { fatal: true })
    .decode(column.values.subarray(start, end));
}

const column = buildUtf8Column(["An", "", null, "Học"]);
console.log([...column.offsets]); // [0, 2, 2, 2, 7]
console.log(readUtf8At(column, 0)); // "An"
console.log(readUtf8At(column, 1)); // ""
console.log(readUtf8At(column, 2)); // null
console.log(readUtf8At(column, 3)); // "Học"
~~~

`subarray(start, end)` creates a **view** over the original byte region without copying bytes; `TextDecoder` decodes that byte slice into a new string. If a consumer only forwards bytes without needing a string, it can avoid decoding and work with the view, provided it manages ownership and the backing buffer's lifecycle.

**Note:** `Readonly<Utf8Column>` does not make `Uint8Array` or `Uint32Array` elements immutable at runtime. If another module holds a reference to the buffers and mutates a byte/offset, read results change. To provide immutable snapshots to external code, restrict access, copy buffers, or design an ownership-managing wrapper.

## 6. Validating Column Data Before Trusting It

In real systems, buffers can arrive from files, over the network, or external libraries. Just receiving a `Uint32Array` does not mean offsets are valid. A structural validation step for this lesson's **canonical format** looks like:

~~~typescript
function validateUtf8Column(column: Utf8Column): void {
  const n = column.length;
  if (!Number.isSafeInteger(n) || n < 0 ||
      column.offsets.length !== n + 1 ||
      column.validity.length !== Math.ceil(n / 8)) {
    throw new Error("Invalid buffer sizes");
  }

  if (column.offsets[0] !== 0 ||
      column.offsets[n] !== column.values.length) {
    throw new Error("Invalid start/end offsets");
  }

  for (let i = 0; i < n; i++) {
    const start = column.offsets[i];
    const end = column.offsets[i + 1];
    if (start > end || end > column.values.length) {
      throw new Error("Non-monotonic or out-of-bounds offsets");
    }

    const present =
      (column.validity[i >> 3] & (1 << (i & 7))) !== 0;
    if (!present && start !== end) {
      throw new Error("Null must have zero length");
    }
  }
}
~~~

This verifies structural integrity, **not yet confirming every string is valid UTF-8**. When extra assurance is needed, decode each `present` slice with `TextDecoder("utf-8", { fatal: true })` or run a dedicated UTF-8 validator at the ingestion boundary. Also verify actual buffer types if constructed from `unknown`, enforce input size limits, and prevent buffer mutation during validation/reads.

If source formats use 64-bit offsets or slicing where `offsets[0] > 0`, do not apply this canonical 32-bit validator verbatim; normalize first or write a validator matching the source contract.

## 7. Variable-Length Lists: Offsets Pointing into a Child Column

The offsets model is not just for strings. A **List column** can hold multiple elements per row using an offsets array pointing to **elements in a child column**, not bytes.

Suppose rows are:

~~~text
row 0: [10, 20]
row 1: []
row 2: null
row 3: [30]

list offsets: [0, 2, 2, 2, 3]
child values: [10, 20, 30]
validity:      [1,  1, 0, 1]
~~~

Row 0 spans `child[0:2]`, row 1 is an empty list `child[2:2]`, row 2 is null, and row 3 spans `child[2:3]`. Unlike strings, offsets here count **child elements**, not bytes.

~~~typescript
type IntListColumn = Readonly<{
  length: number;
  offsets: Uint32Array;
  values: Int32Array;
  validity: Uint8Array;
}>;

const scores: IntListColumn = {
  length: 4,
  offsets: new Uint32Array([0, 2, 2, 2, 3]),
  values: new Int32Array([10, 20, 30]),
  validity: new Uint8Array([0b00001011])
};

function readIntList(
  c: IntListColumn,
  row: number
): Int32Array | null {
  if (!Number.isSafeInteger(row) || row < 0 || row >= c.length) {
    throw new RangeError("Invalid row");
  }
  if ((c.validity[row >> 3] & (1 << (row & 7))) === 0) {
    return null;
  }
  return c.values.subarray(c.offsets[row], c.offsets[row + 1]);
}
~~~

`readIntList` returns a writable view. That works well inside a pipeline with exclusive memory ownership wanting to avoid copies, yet is inappropriate if the API promises immutable snapshots to callers. When independent data is required, use `slice()` or an ownership-managed read-only wrapper.

### 7.1. Lists of Strings and Multi-Level Nested Data

For a `tags: list<string>` column, we can use **two levels of offsets**:

~~~text
Rows:
  0: ["js", "data"]
  1: []
  2: ["simd"]

List offsets (unit: string count): [0, 2, 2, 3]
         |
         v
Child string column:
  strings: ["js", "data", "simd"]
  UTF-8 offsets (unit: bytes): [0, 2, 6, 10]
  UTF-8 values: concatenated bytes "js" + "data" + "simd"
~~~

To read tags of row 0:

1. Use list offsets to get child string indices from 0 to 2.
2. For each child string, use UTF-8 offsets to find its byte range.
3. Decode the corresponding byte slices.

For lists containing other lists, repeat this technique by level. Each level needs its own validity, offset, and size-limit rules. Physical structures of real nested columnar formats may include extra metadata and nesting levels, yet the core principle remains **separating boundary indices from contiguous child data**.

## 8. Null, Empty Strings, Empty Lists, and Missing Fields

Four concepts frequently conflated:

| Case | Semantics | Typical Column Representation |
|---|---|---|
| `null` | Field exists with no value | Validity bit = 0 |
| Empty string `""` | String of 0 bytes | Validity bit = 1; two equal offsets |
| Empty list `[]` | List of 0 elements | Validity bit = 1; two equal list offsets |
| Field completely absent | Field missing from source schema/record | Needs schema evolution rules, default, or distinct sentinel |

A schema-bound column does not automatically distinguish "field omitted" from "field sent as null" if normalization maps both to the same state. If domain logic must keep them distinct, design input contracts and metadata accordingly.

Never use `offsets[i] === offsets[i+1]` to infer null, because empty strings and empty lists also have length 0. Conversely, when data is guaranteed non-null, a column can omit the validity bitmap to save space if the schema and implementation allow it.

## 9. Dictionary Encoding for Many Repeated Values

When a column has very many rows yet few **distinct** values, we can keep a **dictionary** of unique strings and store integer codes per row.

Example:

~~~text
Rows:
  ["active", "pending", "active", "active", "pending"]

Dictionary (index -> value):
  0 -> "active"
  1 -> "pending"

Row codes: [0, 1, 0, 0, 1]
~~~

The dictionary itself can be represented as a UTF-8 column with offsets and data; the main column only needs an integer code array. Rough size:

\[
\text{bytes} \approx N \times \text{bytesPerCode}
+ \text{dictionaryData}
+ \text{dictionaryOffsets}
+ \text{validity}
\]

When `N` is very large and cardinality is low, this encoding can substantially cut stored/read bytes. It also enables fast code-based filtering without decoding every string.

Trade-offs to weigh:

- Incurs cost to build the dictionary and map strings to codes.
- If most strings are distinct, a dictionary can enlarge data size.
- Code meanings must align across chunks; code 0 in chunk A does not necessarily point to the same string as code 0 in chunk B.
- Null needs clear rules: a separate bitmap or a reserved sentinel that cannot collide with valid codes.
- When the dictionary changes, codes may need remapping without a stability policy.

**Do not assume dictionary encoding is always faster.** It helps filtering/aggregation on repeated values, yet fetching per-row strings adds a lookup indirection.

## 10. Alternative Representations and Trade-Offs

| Representation | Strengths | Limitations |
|---|---|---|
| Each row holds pointer to separate string | Easy per-value edits, intuitive object model | Many allocations, pointer chasing, overhead, poorer locality in some workloads |
| Fixed-width slots padded to max length | Fast position arithmetic, no offsets | Huge waste when lengths vary, hard to support long values |
| `offsets + contiguous values` | Compact, sequential scan, two offsets mark slice | Inserting/resizing may shift suffix and update many offsets |
| Separate `(start, length)` per row | Easy pointing to non-contiguous regions | Metadata larger than `N+1` offsets; needs lifetime and fragmentation management |
| Dictionary codes + dictionary values | Space-saving at low cardinality, filter by code | Encoding/decoding and dictionary lookup steps |
| Chunked variable-length columns | Bounds buffer size per chunk, supports streaming and parallelism | Chunk index metadata, boundary handling, and cross-chunk queries more complex |
| External blobs with reference IDs | Keeps huge payloads out of RAM | Extra I/O, loses locality, must manage blob failures and lifecycles |

Choose a representation after clarifying **read-heavy vs. write-heavy, filtering vs. decoding, row count, length distribution, null ratio, and update scope**.

### 10.1. Connection to Arrow and Parquet

Across many in-memory columnar formats, organizing **offset buffer + values buffer + validity bitmap** is a central pattern (e.g., Arrow-style array formats). Still, each library/format has its own offset, alignment, validity, and slicing rules.

On-disk storage formats like Parquet can use encodings, dictionaries, pages, and nested-structure representations (such as definition/repetition levels), rather than dumping RAM buffer layouts verbatim. Keep **logical model**, **in-RAM layout**, **file format**, and **wire protocol** separate.

## 11. Slicing and Zero-Copy: Fast, Yet Requires Ownership Management

One benefit of offset layouts is taking a string's byte region via `subarray` without copying:

~~~typescript
const start = column.offsets[0];
const end = column.offsets[1];
const view: Uint8Array = column.values.subarray(start, end);
~~~

`view` shares the same `ArrayBuffer` as `column.values`. Writing `view[0]` mutates the original data; transferring/detaching the backing buffer can also render the view unusable under runtime contracts. Thus "zero-copy" does not mean "free" or "immutable."

### 11.1. Slicing a Range of Rows

Suppose you want rows from `from` to `to` (excluding `to`). There are at least two ways:

1. **View with a base offset:** keep original offsets, original data, and a `rowOffset`; on read, access `offsets[rowOffset+i]`. Minimal copying, yet metadata and accessors must understand offsets not starting at 0.
2. **Normalize a new column:** take the corresponding byte slice, subtract `base = offsets[from]` from offsets, and build a new bitmap for the sliced row count. Copies metadata; whether bytes are copied or kept as a view depends on ownership rules.

For original `offsets = [0, 2, 2, 2, 7]`, slicing rows 1–3 (`""` and `null`) has normalized offsets `[0,0,0]`, bitmap `[1,0]`. Slicing rows 2–4 has normalized offsets `[0,0,5]`, bitmap `[0,1]`.

**Common bug:** taking `offsets[from:to+1]` with data containing only the sliced segment **without subtracting the base offset**. Reads then hit wrong bytes or go out of bounds.

### 11.2. Caching and Immutable Copies

When sharing a column across workers or API consumers, decide:

- Who owns memory, who may write, and when do buffers expire?
- May views outlive the parent column/chunk?
- May workers transfer buffers across threads?
- Must data be copied across trust boundaries to prevent mutable aliases?

With shared memory, guaranteeing immutability/consistency may also need synchronization protocols. Reading offsets first and bytes second does not guarantee a consistent snapshot if another thread mutates buffers mid-read.

## 12. Chunking and Very Large Datasets

One giant data buffer can hit typed-array size limits, offset limits, or allocation pressure. **Chunking** splits columns into row groups; each chunk owns its own offsets, data, and validity.

~~~text
Dataset: 1,000,000 rows

Chunk 0: rows [0..65535]
  offsets_0 | data_0 | validity_0

Chunk 1: rows [65536..131071]
  offsets_1 | data_1 | validity_1

...

Chunk K: remaining rows
  offsets_K | data_K | validity_K
~~~

Each chunk can keep `offsets[0]=0` in chunk-local coordinates. Total row / start-offset metadata maps **global row index → chunk + local row index**.

Benefits:

- Caps each allocation size and offset range.
- Supports streaming: finished chunks can be released or flushed out.
- Easy work distribution across threads when chunks have separate ownership.
- Allows per-chunk compression/encoding if the format permits.

Trade-offs:

- Adds chunk index tables and cross-chunk access logic.
- Too many tiny chunks increase metadata, call overhead, and reduce contiguous runs.
- An extremely long single value might still exceed one chunk; handle via limits, value chunking, or external blob storage.
- If dictionaries are built independently, cross-chunk dictionary mapping must be handled.

**There is no single ideal chunk size for every system.** Balance locality, parallelism, latency, copy cost, max element length, and available memory by workload.

## 13. Updating Variable-Length Data: Very Different from Fixed-Width Numbers

In an `Int32Array`, changing one element is typically writing 4 bytes in place. With variable-length strings, changing row `i` from 3 bytes to 300 bytes may require:

1. Allocating a larger data buffer or shifting trailing bytes.
2. Updating offsets of many subsequent rows.
3. Ensuring readers never observe a half-updated state.
4. Updating validity if transitioning between null and present.

In a single contiguous buffer, mid-column updates can cost `O(B_tail + N_tail)`, where `B_tail` is trailing bytes moved and `N_tail` is offsets adjusted. Hence this layout excels for **read-heavy/scan-heavy, batch-write, append, or build-once-query-many** workloads.

### 13.1. Common Update Strategies

| Strategy | When Suitable | Trade-offs |
|---|---|---|
| Rebuild entire chunk (copy-on-write) | Moderate chunk sizes, stable snapshots needed | Copies chunk and adds allocation cost |
| Append-only with tombstone marking | Write-heavy, with compaction pipeline | Wastes space on old data; reads handle versions/tombstones |
| Delta buffer / change overlay | Few rows edited compared to rows read | Must merge overlay on reads or compact |
| Mutable builder then freeze post-batch | Clear construction phase | Concurrent readers cannot see unfinished state |
| Separate blobs for huge values | Large payloads updated independently | Extra I/O and loses contiguous scan advantage |

A read-only wrapper does not protect readers from a writer mutating buffers underneath. Proper ownership, snapshot/versioning, or synchronization is required. In DOP, **separating processing from state storage** lets transformations accept an old snapshot, build a new chunk, and publish atomically.

## 14. Concrete Numerical Memory Cost Analysis

Suppose there are **1,000,000** strings averaging **12 UTF-8 bytes** each, using:

- `Uint32` per offset: 4 bytes.
- Validity bitmap: 1 bit/row.
- Contiguous data buffer concatenating strings, zero padding.

Illustrative minimum sizes:

| Component | Formula | Size |
|---|---|---|
| Offsets | `(N+1)*4` | 4,000,004 bytes |
| Data | `N*12` | 12,000,000 bytes |
| Validity | `ceil(N/8)` | 125,000 bytes |
| **Total** | Sum of three parts | **16,125,004 bytes (~16.13 MB)** |

This estimates the case of 12-byte average strings packed contiguously. Excludes object/typed-array wrapper metadata, alignment, allocator overhead, temporary buffers, null skew, compression, or secondary indexing. If the column is **non-nullable**, the bitmap can be omitted when the contract allows.

By comparison, storing each string as a separate object/string adds pointers, headers, rounded allocation sizes, and fragmentation, yet actual footprint depends on the runtime. Do not claim a fixed savings percentage without measuring.

### 14.1. Time Cost

| Operation | Cost Characteristic |
|---|---|
| Locate byte slice of row `i` | `O(1)` via two offset reads |
| Decode string of row `i` | `O(L_i)` by string byte count |
| Scan all strings | `O(N + B)` where `B` is total bytes processed/decoded |
| Build column via example builder | `O(N + B)` time and auxiliary memory for chunks |
| Replace string with different length mid-buffer | May shift suffix and adjust offsets; worst case `O(N + B)` |
| Filter purely on another numeric column | May skip decoding the string column altogether |
| Compare dictionary codes | Can compare integers after mapping target value |

These expressions are algorithmic estimates, not timings on a specific CPU. On large datasets, memory bandwidth, caches, allocations, and vectorization matter too.

## 15. Consequences for Locality, Batching, and SIMD

### 15.1. Sequential Access

When scanning an entire UTF-8 column, offsets are contiguous, validity is compact, and data bytes are contiguous. Programs can process in blocks with better prefetching than row-based traversal chasing pointers to individual strings.

However, each string still needs boundary lookup and potentially decoding; processing is not as uniform as summing a `Float32Array`.

### 15.2. Random Access

Looking up one row requires two offsets and reading a variable-length byte slice. Across scattered rows, data slices can sit far apart in cache/DRAM, reducing locality gains. If the workload is mainly random ID lookups, you may need indexes and proper partitioning; never assume columnar is always faster than row-oriented.

### 15.3. Batch Processing

A kernel can process rows in chunks: check bitmap, read offsets, apply length predicates, and decode only matching strings. This **late materialization** avoids allocating string objects for rows discarded by filters.

For example, counting names whose UTF-8 byte length is at most 10 bytes:

~~~typescript
function countNonNullShortBytes(
  c: Utf8Column,
  limitBytes: number
): number {
  let result = 0;
  for (let i = 0; i < c.length; i++) {
    if ((c.validity[i >> 3] & (1 << (i & 7))) === 0) continue;
    const byteLength = c.offsets[i + 1] - c.offsets[i];
    if (byteLength <= limitBytes) result++;
  }
  return result;
}
~~~

This check avoids UTF-8 decoding, yet **byte length is not display character count**. If business rules state "at most 10 characters/graphemes," you cannot substitute a 10-byte limit. Use the character-counting rule specified in the contract.

### 15.4. SIMD

SIMD helps when identical operations apply across many same-typed values in contiguous arrays. Offsets, dictionary codes, bitmaps, and numeric columns can supply favorable inputs for vectorization.

However, decoding variable-length strings has varying boundaries and can introduce branches. Specialized byte/vector algorithms exist, yet switching to an offset buffer does not automatically yield SIMD. Measure after the compiler and runtime apply real optimizations.

## 16. How to Benchmark Fairly?

A useful benchmark must tie to **real queries**. Do not compare only allocated bytes when the goal is API p95 latency, or measure only decode speed when the real workload mostly filters on numeric columns.

Prepare these scenarios:

| Workload | What to Measure |
|---|---|
| Materialize all names as strings | Decode time, allocations, GC, throughput |
| Read only byte lengths or count nulls | Ability to skip decoding, bytes read, and scan time |
| Fetch 1,000 random rows | Cache misses, lookup latency, accesses, and copies |
| Filter on high-repetition status codes | Does dictionary encoding help? |
| Mutate 1% of strings in the middle | Chunk copy/rebuild and snapshot publish cost |
| Append 100,000 rows | Builder speed, peak memory, chunk size impact |
| Process nested lists | Two-level offset cost, fan-out, null/empty handling |

**Measurement conditions:**

1. Use the same dataset across row count, length distribution, max length, cardinality, and null rate.
2. Separate **column build**, **scan**, **decode**, and **format conversion** costs.
3. Warm up, repeat many runs, compute median/p95, and record runtime/CPU/memory.
4. Prevent compiler/JIT dead-code elimination by consuming or verifying outputs.
5. Measure real data size, metadata, temporary allocations, GC, and end-to-end latency.
6. Vary chunk sizes, concurrency levels, and random-access ratios.
7. Verify both representations return identical results, including nulls, empties, and Unicode.

A reasonable conclusion looks like: "on a status-code filtering workload over N rows, dictionary codes reduced bytes read and improved post-warmup time," backed by numbers and configuration. Avoid claiming "columnar is always faster" for all operations.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using JS `string.length` as UTF-8 byte count | Wrong offsets on multi-byte chars | Encode with `TextEncoder` first, use byte length |
| Having offsets without a bitmap when nulls exist | Cannot distinguish null from empty | Define validity or a contracted null encoding |
| Forgetting the `(N+1)`-th offset element | Final row boundary unknown | Use `N+1` offsets for `N` rows |
| Skipping monotonicity and bounds validation | Wrong reads or buffer overruns | Validate offsets before decoding |
| Using `Uint32` when interop expects int32 | Wrong limits or binary interpretation | Agree on signedness, endianness, and format version |
| Slicing without subtracting base offset | Reading wrong bytes post-slice | Use view-aware indexing or normalize offsets |
| Allowing callers to mutate shared typed arrays | Snapshots and calculations change silently | Ownership, wrappers/copies, atomic version publish |
| Decoding every string when filtering by code or byte length | Inflates allocations and CPU | Filter first; materialize strings later |
| Using dictionary when nearly all values are unique | Wastes lookup table and metadata | Measure cardinality, size, and queries |
| Updating mid-column strings like 4-byte ints | Unaccounted byte/offset shifts | Rebuild chunk, delta overlay, or append-only |
| Holding one gigantic data buffer | Hits offset or allocator limits | Chunking, cap large values |
| Equating in-RAM Arrow with on-disk Parquet | Wrong buffers, encodings, and nested schemas | Read each format's contract, separate logical/physical |
| Trusting `readonly` for deep typed-array immutability | Elements can still be mutated via aliases | Manage ownership and write permissions |

## 18. Process for Designing a Variable-Length Column

**Step 1 — State logical contract.** Is the field `string`, `binary`, `list<number>`, `list<string>`, or nested? Are nulls allowed, and what does empty mean?

**Step 2 — Analyze workload.** Full-row reads or a few columns? Sequential scans or random lookups? Filtering by value, length, prefix, or equality?

**Step 3 — Choose encoding.** Plain offset/data, dictionary for low cardinality, or separate blobs for oversized values. Keep this choice isolated from business APIs.

**Step 4 — Choose offset type and bounds.** Signed/unsigned 32- or 64-bit, byte order, max rows, max bytes, chunk size, and overflow policy.

**Step 5 — Define buffers.** Offset count, validity bit order, data buffer, nested list metadata, and null/empty safeguards.

**Step 6 — Protect invariants.** Monotonic offsets within bounds; valid UTF-8; valid indices at every nesting level; boundary validation.

**Step 7 — Specify ownership and updates.** Mutable builder during construction, shared snapshot after publish, copy-on-write/overlay/compaction on edits.

**Step 8 — Measure and test.** Include Unicode, zero lengths, nulls, huge strings, chunk boundaries, random accesses, and concurrent writes.

## 19. Practical Exercises

### Exercise A — Compute Offsets by Hand

Given rows `["A", "", null, "Việt"]`, encode as UTF-8, compute offsets, data bytes, and validity. Explain why `string.length` cannot give byte counts. Read each row back from two offsets.

**Passing criteria:** offsets has `N+1` elements, final offset equals data length, null differs from empty, and Unicode decodes properly.

### Exercise B — Write Encoder/Decoder

Implement `buildUtf8Column` and `readUtf8At`, then add tests: zero rows, all nulls, all empty strings, accented characters, emojis, rows exceeding limits, and tampered non-monotonic offsets.

**Passing criteria:** outputs respect boundaries; decoder uses UTF-8 strictly and errors on invalid offsets.

### Exercise C — List of Strings

Represent `[["a", "bb"], [], null, ["ccc"]]` using list offsets, list validity, child UTF-8 offsets, and child bytes. Write how to read row 3 without decoding other rows.

**Passing criteria:** two offset layers use different units: list offsets count elements, string offsets count bytes.

### Exercise D — Dictionary and Memory Cost

Generate one million status values drawn from `{"new", "done", "error"}` and one million nearly unique name strings. Compare plain UTF-8 column size against dictionary encoding, including data, offsets, validity, and codes.

**Passing criteria:** show why low cardinality can benefit while high cardinality may not; do not omit metadata.

### Exercise E — Benchmark and Updates

Given a column of 500,000 strings with uneven length distribution, measure byte-length scanning, full decoding, and random access to 10,000 rows. Then change 1% of values and compare full rebuild vs. per-chunk rebuild.

**Passing criteria:** measure build/scan/decode/update separately, warm up, verify data correctness, and avoid claiming one strategy is always faster.

## 20. Self-Assessment Checklist

- [ ] Understand why string/list columns cannot always be accessed like fixed-width numeric arrays.
- [ ] Distinguish offsets, values buffer, and validity bitmap.
- [ ] Know why `N` rows normally require `N+1` offsets.
- [ ] Understand string offsets count bytes while list offsets count child elements.
- [ ] Avoid confusing null, empty string, empty list, and absent fields.
- [ ] Can validate monotonicity, bounds, and encoding contracts.
- [ ] Understand signed/unsigned 32-bit limits, 64-bit offsets, and chunking.
- [ ] Understand dictionary encoding is useful when values repeat frequently.
- [ ] Recognize zero-copy views still share mutable backing buffers.
- [ ] Know inserting/resizing variable-length values may shift bytes/offsets.
- [ ] Distinguish logical layout, in-RAM data, and on-disk storage formats.
- [ ] Weigh locality, batching, SIMD, GC, and latency against real workloads.
- [ ] Have a benchmark and test plan covering nulls, empties, Unicode, and chunk boundaries.

## Conclusion

Variable-length data can still be represented in columnar form by separating **value boundaries (offsets)** from **contiguous contents (values buffer)** and **presence state (validity bitmap)**. The same principle applies to strings, binary payloads, and nested lists, even though each offset layer has its own unit. Dictionary encoding and chunking extend the model for repeated values, large datasets, and streaming workloads.

Good design protects offset, encoding, null/empty, ownership, and update invariants, while accounting for the cost of rebuilding buffers when a value changes length. In data-oriented programming, keep business contracts separate from physical layout, pick representations matching access patterns, and use real benchmarks to evaluate cache, bandwidth, batching, and SIMD benefits.
