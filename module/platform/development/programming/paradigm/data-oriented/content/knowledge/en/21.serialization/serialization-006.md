# Conversion, Copy, and Allocation Costs When Encoding Data

> **Chapter:** Serialization  
> **Module:** DATA_ORIENTED_PROGRAMMING — learning data-oriented programming: expressing clear contracts, minimizing unnecessary mutable state, and separating processing from data models. This lesson analyzes the path from in-memory data to transmission/storage forms and back, connecting layout, locality, ECS, batching, and SIMD to performance evaluation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **in-memory representation**, **encoding/serialization**, **type/layout conversion**, **copying**, **allocation**, and **decoding**.
2. Trace data paths from objects/SoA through JSON, UTF-8, buffers, network/storage, and back to runtime, identifying regions alive concurrently.
3. Analyze CPU and memory costs of `JSON.stringify`, `JSON.parse`, `TextEncoder`, `TextDecoder`, Base64, and a binary codec.
4. Spot unnecessary copies caused by `slice`, `Buffer.from`, `Uint8Array.set`, spread operators, intermediate arrays, or AoS↔SoA conversions.
5. Distinguish **zero-copy payload views**, **copies**, **ownership transfer**, and **shared memory**; avoid labeling every view or “fast” API as zero-copy.
6. Design encoders/decoders with size limits, versioning, byte order, integer checks, valid UTF-8, and untrusted-input handling.
7. Estimate wire format size, temporary buffer cost, peak memory, and live retained data for a batch.
8. Compare streaming/chunking, pooling, preallocation, compression, and batching against real workload conditions.
9. Measure parse/normalize/encode/copy/send/decode/validate stages individually and end-to-end behind a correctness gate.
10. Decide whether to keep or drop an optimization once its impact on throughput, p95/p99 latency, peak memory, and maintenance complexity is known.

## 2. How Many Forms Can One Record Take?

Consider an order line:

```ts
type Order = Readonly<{
  id: string;
  quantity: number;
  unitPriceVnd: number;
}>;

const order: Order = {
  id: "D-001",
  quantity: 3,
  unitPriceVnd: 125000
};
```

From a business standpoint, this is a single order line. Yet inside the system it may simultaneously exist as:

- A TypeScript/JavaScript object with three properties.
- A JSON string containing field names and values.
- A UTF-8 byte array of that JSON string.
- A buffer handed to an I/O library.
- A copied buffer sitting in a queue or network stack.
- A new object from `JSON.parse` on the receiver.
- SoA columns or typed arrays used during processing.
- A DTO or response object at the egress boundary.

```mermaid
flowchart LR
  A["Object / domain data"] --> B["Validate and normalize"]
  B --> C["Encode: JSON or binary"]
  C --> D["Byte buffer"]
  D --> E["Queue / network / storage"]
  E --> F["Received byte buffer"]
  F --> G["Decode + validate"]
  G --> H["Domain data / SoA"]
```

This diagram shows *logical phases*; it does not claim every phase produces a copy. Libraries or runtimes may fuse, share, or duplicate data depending on APIs and conditions.

**Analyze the actual path, not merely how many times encode is called.**

### 2.1. Asking the Right Optimization Questions

Instead of merely asking “is JSON or binary faster?”, ask:

- How many new representations are created from ingress to consumption?
- Which intermediate representations can be eliminated while preserving the contract?
- How many bytes traverse CPU caches, RAM, and the network?
- How long does each copy live, and are queues retaining it?
- Can ownership be transferred or buffers reused safely?
- What percentage of total latency/CPU does the codec actually consume?
- Does changing format introduce new schema/versioning or debugging costs?

## 3. Defining Each Cost Type Clearly

| Concept | Nature | Example |
| --- | --- | --- |
| **Serialization/encoding** | Converting values to a storage or wire representation | Object → JSON text |
| **Deserialization/decoding** | Reconstructing values from received representation | JSON text → object |
| **Type conversion** | Changing representation/value domain | `number` → `float32` |
| **Layout conversion** | Changing storage placement/order | AoS → SoA |
| **Copy** | Creating an independent payload or rewriting bytes | `Uint8Array.slice()` |
| **View** | Describing a sub-region sharing backing storage | `Uint8Array.subarray()` |
| **Allocation** | Reserving memory for objects/arrays/buffers | `new Uint8Array(n)` |
| **Retention** | Keeping memory reachable | Queue holding unsent buffers |
| **GC work** | Tracking/reclaiming unreachable objects | High churn of short-lived objects |
| **I/O work** | Writing/reading across network or storage | Sockets, files, databases |

One operation can fall into multiple categories. For instance, `JSON.stringify` transforms structure to text and allocates the result string; `TextEncoder.encode` converts text to UTF-8 and allocates a new `Uint8Array`.

### 3.1. Do Not Confuse Wire Bytes with Heap Bytes

Wire size is the byte count of the transmitted/stored payload; heap footprint includes object metadata, strings, backing buffers, spare capacity, and references. A 1 MiB payload does not guarantee only 1 MiB of process memory is used during encoding.

### 3.2. Never Infer Allocations from Syntax Alone

A JavaScript engine may optimize non-escaping expressions, keep buffer pools, or copy internally. You cannot assume an object literal always uses an exact byte count or an API call always triggers one native allocation. Verify with a profiler.

## 4. JSON Stringify and UTF-8 Encoding Are Two Distinct Steps

`JSON.stringify` produces a **JavaScript string**. Transmitting over an API requires a byte buffer, typically adding a UTF-8 encoding step.

```ts
const order = {
  id: "D-001",
  quantity: 3,
  unitPriceVnd: 125000
};

const jsonText = JSON.stringify(order);
const utf8Bytes = new TextEncoder().encode(jsonText);

console.log(typeof jsonText); // "string"
console.log(utf8Bytes instanceof Uint8Array); // true
console.log(utf8Bytes.byteLength);
```

Conceptual pipeline:

```text
Object
  |
  | JSON.stringify
  v
JavaScript String
  |
  | TextEncoder.encode
  v
Uint8Array (UTF-8 bytes)
  |
  | I/O API
  v
Network / file / message queue
```

Finishing `JSON.stringify` does not mean data is already UTF-8 bytes; and a 1,000-character JSON string does not necessarily take 1,000 UTF-8 bytes.

### 4.1. Unicode: Characters, Code Units, and Bytes Differ

JavaScript `string.length` counts UTF-16 code units. UTF-8 has its own byte-length rules.

```ts
const examples = ["ABC", "é", "Đ", "🙂"];

const encoder = new TextEncoder();

for (const value of examples) {
  console.log({
    value,
    codeUnits: value.length,
    utf8Bytes: encoder.encode(value).byteLength
  });
}
```

For example, `"🙂"` takes two UTF-16 code units yet four UTF-8 bytes. For IDs, categories, or internationalized content, never use `string.length` as a UTF-8 field length in a binary protocol.

### 4.2. `TextEncoder.encode` Allocates a New Buffer

```ts
const encoder = new TextEncoder();
const first = encoder.encode("hello");
const second = encoder.encode("hello");

console.log(first === second); // false
```

Every `encode` call returns a fresh typed array. Emitting millions of short messages per second can create measurable buffer allocation pressure. Still, do not assume reuse is automatically faster; benchmark on target message sizes and runtimes.

### 4.3. `TextEncoder.encodeInto`: Writing into a Caller-Owned Buffer

```ts
const encoder = new TextEncoder();
const target = new Uint8Array(32);

const result = encoder.encodeInto("Xin chào", target);

console.log(result.read);    // UTF-16 code units read
console.log(result.written); // UTF-8 bytes written

const payloadView = target.subarray(0, result.written);
```

`encodeInto` can avoid allocating a separate payload buffer when the caller already holds a sufficiently large buffer. However:

- `target` still had to be allocated somewhere.
- `payloadView` is a small view object sharing the backing buffer.
- If `target` is too small, `read` may be less than input length; handle unwritten remainder.
- Never transmit full buffer capacity when only `written` bytes are valid.
- Never reuse `target` while a consumer still needs the previous payload view.

### 4.4. `encodeInto` Is Not Zero-Copy Magic

Text is in UTF-16 and must become UTF-8: bytes still must be computed and written. “No new payload allocation” does not mean “no conversion” or “no copy.” Reducing allocations and reducing CPU work are distinct objectives.

## 5. JSON Is Not a Faithful Clone of Every Object

JSON has a different value contract from the JavaScript runtime. Format selection impacts not only speed, but also **correctness**.

### 5.1. Undefined and Missing

```ts
console.log(JSON.stringify({ a: undefined, b: null }));
// {"b":null}

console.log(JSON.stringify([undefined, null]));
// [null,null]
```

If business logic must distinguish **missing**, **`undefined`**, and **`null`**, JSON cannot represent all three identically out of the box. Explicit schemas or tags at boundaries are needed.

### 5.2. Numbers and BigInt

```ts
console.log(JSON.stringify({ score: Number.NaN }));
// {"score":null}

console.log(JSON.stringify({ score: Infinity }));
// {"score":null}

// JSON.stringify({ id: 9007199254740993n })
// TypeError without custom conversion rules.
```

Never transmit arbitrary 64-bit integers as JSON `number` expecting JavaScript to retain precision. For large IDs or currency exceeding safe integers, use schema-validated decimal strings or a binary integer format with supporting decoders.

### 5.3. Map, Set, Date, and Typed Arrays

```ts
console.log(JSON.stringify(new Map([["x", 1]]));
// "{}" without custom Map conversion.

console.log(JSON.stringify(new Set([1, 2])));
// "{}" without custom Set conversion.

console.log(JSON.stringify({
  createdAt: new Date("2026-01-01T00:00:00.000Z")
}));
// Date typically serializes as an ISO string.
```

A `Date` parsed back from JSON does not automatically restore a `Date` object. Likewise, `Map`/`Set`/typed arrays require application-defined conversion and schemas. Never treat `JSON.parse(JSON.stringify(value))` as a semantics-preserving clone.

### 5.4. Circular References and Shared References

```ts
const a: { name: string; self?: unknown } = {
  name: "A"
};

a.self = a;

// JSON.stringify(a) throws due to circular reference.
```

Even without cycles, JSON does not preserve shared identity automatically. Two properties pointing to the same object serialize into two separate value structures; after parsing, aliasing is gone.

### 5.5. Key Order, Canonicalization, and Hashing

Some protocols sign or hash JSON strings. Never treat arbitrary stringification as canonical JSON. Contracts must specify:

- Key ordering.
- String normalization if needed.
- Number formatting.
- Escaping rules and negative-zero handling.
- Canonical format version so all sides emit identical bytes.

For ordinary business exchange, heavy canonicalization is unnecessary; for digital signatures, byte-for-byte equivalence is strictly required.

## 6. Four Kinds of “Copy” Frequently Confused

### 6.1. Shallow Object Copy

```ts
const src = { id: "E-01", meta: { level: 3 } };
const shallow = { ...src };

console.log(shallow !== src);       // true
console.log(shallow.meta === src.meta); // true
```

The outer object is newly allocated, while nested objects remain shared. This is neither a deep clone nor a protocol-level byte copy.

### 6.2. Payload Copy via `slice`

```ts
const bytes = new Uint8Array([10, 20, 30, 40]);

const independent = bytes.slice(1, 3);
independent[0] = 99;

console.log(bytes[1]); // 20: source unaffected
```

`slice` allocates a `Uint8Array` with independent backing storage for the selected slice.

### 6.3. View via `subarray`

```ts
const bytes = new Uint8Array([10, 20, 30, 40]);

const view = bytes.subarray(1, 3);
view[0] = 99;

console.log(bytes[1]); // 99: shared backing storage
```

`subarray` does not copy elements, though it still allocates a view object. A view lacks independent ownership over the payload; if a caller retains it, the entire backing buffer stays reachable.

### 6.4. `Buffer.from` Has Different Overloads

In Node.js, `Buffer.from(typedArray)` generally copies element values into a fresh `Buffer`; whereas `Buffer.from(arrayBuffer, byteOffset, length)` creates a view sharing backing storage per API contract.

```ts
// Node.js example:
const bytes = Uint8Array.from([10, 20, 30]);

const copied = Buffer.from(bytes);

const shared = Buffer.from(
  bytes.buffer,
  bytes.byteOffset,
  bytes.byteLength
);

shared[0] = 77;

console.log(bytes[0]);  // 77: shared backing store
console.log(copied[0]); // 10: copied payload
```

Verify exact overloads and offsets. Calling `Buffer.from(bytes.buffer)` without `byteOffset`/`byteLength` can accidentally expose data outside the original slice.

## 7. End-to-End Data Path and Where Peak Memory Arises

Suppose we receive a JSON message and convert it to an SoA structure.

```mermaid
flowchart TD
  A["Network bytes"] --> B["UTF-8 decode: string"]
  B --> C["JSON.parse: object tree"]
  C --> D["Runtime validate/normalize"]
  D --> E["Pack: SoA typed arrays"]
  E --> F["System processes columns"]
  F --> G["Serialize output"]
```

At certain instants, the incoming bytes, JSON string, object tree, and SoA buffers can all remain reachable simultaneously. Peak memory can far exceed the payload's wire byte length.

### 7.1. Memory Grows at “Conversion Boundaries”

- Bytes → string: can allocate new text.
- String → JSON object tree: allocates objects/arrays/strings.
- DTO → typed arrays: allocates buffers and copies/converts values.
- Typed arrays → DTO: allocates records if an API requires objects.
- DTO → JSON string → bytes: allocates intermediate representations again.
- Buffer → queue: can retain buffers until I/O completes.

Actual copy counts depend on APIs; the diagram is an investigative tool, not a claim that every layer always copies.

### 7.2. Do Not Measure Only a Single `stringify` Call

If `JSON.stringify` takes 1 ms while producing UTF-8 bytes, copying to queues, compressing, and sending takes many more milliseconds, benchmarking only `stringify` optimizes the wrong spot. Conversely, if `stringify` consumes 80% of pipeline CPU, it is a justified hotspot.

### 7.3. Observed Results Must Actually Be Consumed

An encode microbenchmark that discards results immediately differs from real workloads. Consume the payload meaningfully, check round-trips, and include I/O or queuing if the goal is end-to-end performance.

## 8. Estimating Allocation and Memory Costs

Let:

- `N`: records per batch.
- `S`: average wire bytes per record.
- `K`: number of large data representations alive concurrently.
- `C`: concurrent batches in flight.
- `H`: runtime buffer and metadata overhead.

A simple planning estimate:

\[
M_{\mathrm{payload}} \approx C \times K \times N \times S
\]

Total memory can exceed this because representations have different footprints and `H` adds overhead. **Never treat this formula as a hard upper bound** without bounds and real measurements.

### 8.1. Hypothetical Example

A batch of 20,000 records averaging 200 bytes/record is roughly 4 MB per batch. If the pipeline holds a JSON string, a UTF-8 buffer, and a send buffer simultaneously, total payload-equivalent memory is roughly 12 MB before counting the object tree and string representation overhead. With 40 concurrent batches, peaks become substantial.

Never assume a JSON string occupies exactly 4 MB on the heap. Runtimes use varied representations and encodings; use the multiplication only for rough budgeting.

### 8.2. Allocation Rate Differs from Retained Memory

Encoding one million events/s and allocating a hypothetical 200-byte temporary buffer per event yields an allocation rate around 200 MB/s. If buffers die immediately, the retained set stays small while GC/allocator work climbs. If a queue holds 10 seconds of payloads, live memory balloons even though allocation rate is unchanged.

### 8.3. Concurrency Multiplies Peaks

Saving 2 MB per batch matters greatly with 500 batches in flight. Conversely, keeping a 100 MB buffer pool for rare requests raises baseline memory. Measure peaks under realistic concurrency and message sizes.

## 9. JSON, Text, Binary: Choose by Contract

| Aspect | JSON Text | Schema-Backed Binary |
| --- | --- | --- |
| Readability & debugging | Strong | Requires decoders/tools |
| Key names on wire | Usually present | Can use field tags/offsets |
| High-volume numeric data | Longer than raw numeric bytes | Can be compact and read directly by column |
| Schema evolution | Needs optional/default/version rules | Needs matching versions/tags/compatibility |
| Streaming/partial decode | Depends on parser and framing | Can be designed frame-by-frame |
| Allocation | Parsing typically materializes object trees | Decoder-dependent; can view or copy |
| Compatibility | Broad | Depends on codec/design |
| Security | Needs size/depth/type limits | Needs length/count/offset limits |
| SIMD/locality | Usually requires parse/pack | Can help when layout matches |
| Signing/hashing | Needs canonicalization to sign bytes | Needs canonical byte protocol |

Binary is not faster than JSON by default across every workload. A hand-written binary codec can incur heavy branching, copying, or checks, while an engine's JSON library may be deeply optimized.

### 9.1. Protobuf, CBOR, Avro, and Other Formats

Formats and libraries vary in schemas, framing, number encoding, backward compatibility, and zero-copy/view APIs. Selecting a format requires examining ecosystems, operational cost, code generation, tooling, and benchmarks on real payloads—never assume from a format name that every field is zero-copy.

### 9.2. Data That Is Already Bytes

Images, audio chunks, compressed payloads, or tensors may already sit in typed arrays or buffers. Turning them into JSON number arrays or Base64 adds unnecessary conversions. Where protocols support transmitting binary bytes alongside separate metadata, consider keeping raw bytes intact.

## 10. Base64 and Extra Encoding Layers

Base64 is often used when binary must travel through text-only fields. For `n` input bytes, encoded ASCII character length is:

\[
4 \left\lceil \frac{n}{3} \right\rceil
\]

For large payloads, Base64 inflates text size by roughly 4/3 before JSON escaping and wrappers. For example, 3,000 bytes expand to 4,000 ASCII Base64 characters.

### 10.1. Base64 Is Not Compression

Base64 is a representation encoding; it neither shrinks payloads nor protects secrecy. It may also require temporary buffers for encoding/decoding.

### 10.2. Multi-Layer Traps

```text
Raw bytes → Base64 string → JSON string
    → UTF-8 bytes → network
    → UTF-8 decode → JSON.parse
    → Base64 decode → raw bytes
```

If the protocol can transmit binary frames directly, dropping intermediate conversion layers can cut CPU, allocations, and wire bytes. Still preserve metadata, validate content types, and enforce size bounds.

## 11. Binary Formats Need Explicit Boundaries and Versioning

Some applications need only a few fixed fields across huge record counts. A binary codec can specify exact byte layout.

Illustrative format for **a batch of order lines**:

| Part | Type | Size | Meaning |
| --- | --- | ---: | --- |
| Magic | 4 bytes | 4 | Message identifier: ASCII `DOP1` |
| Version | unsigned 8-bit | 1 | Starts at version 1 |
| Count | unsigned 16-bit BE | 2 | Record count |
| Per record: ID length | unsigned 16-bit BE | 2 | UTF-8 byte count of ID |
| Per record: ID | UTF-8 | variable | No null terminator |
| Per record: quantity | unsigned 32-bit BE | 4 | Item quantity |
| Per record: unitPriceVnd | unsigned 32-bit BE | 4 | Unit price |

Layout:

```text
| D O P 1 | version | count |
| idLen | id UTF-8 bytes | quantity | unitPriceVnd |
| idLen | id UTF-8 bytes | quantity | unitPriceVnd |
| ...
```

**BE** stands for big-endian, most significant byte first. Endianness must be documented in the protocol; never rely arbitrarily on CPU byte order.

### 11.1. High-Level Contract

- At most 1,024 records.
- ID is 1 to 256 UTF-8 bytes, with no unpaired surrogates.
- Quantity is an integer from 0 to 2^32−1.
- Price in VND is an integer from 0 to 2^32−1.
- Total packet bytes must not exceed 1 MiB.
- Every packet must match a known version.
- Decoders reject truncated data, invalid UTF-8, or trailing bytes.
- Additional business rules (unique IDs, positive quantity, realistic price caps) require separate validation.

This is a teaching protocol. It lacks checksums, authentication, message IDs, compression flags, and schema registries. Never deploy directly on untrusted traffic without context-appropriate checks.

### 11.2. Why a Length Prefix?

Length prefixes tell the decoder how many bytes belong to the ID. Without framing and length, decoders must scan for delimiters or guess boundaries, adding branches, scans, or bugs when data contains delimiter characters.

Length prefixes are **untrusted** data. Check bounds before using them to allocate buffers or advance offsets.

### 11.3. Integer Values and Precision

The protocol uses `uint32` for quantity/price instead of `Float32` because money generally requires integer semantics. If `quantity × price` can exceed `Number.MAX_SAFE_INTEGER`, computing totals requires `BigInt` or contract-defined overflow checks; storing fields cleanly in a codec does not make all post-decode math automatically safe.

## 12. Binary Encoder: Two-Phase Design

One way to avoid growing/copying the output buffer is:

1. **Validate** all records and encode ID strings into byte arrays.
2. **Compute exact byte size** and check quotas.
3. **Allocate one output buffer** of exact size.
4. **Write header and records** via `DataView` and `Uint8Array.set`.
5. **Return payload** without making a second copy.

The trade-off is holding temporary ID byte arrays for all records. This is a clear trade-off: eliminating final packet growth while allocating one `Uint8Array` per ID. Once a correct baseline exists, optimize with a single-owner workspace via `encodeInto` if profiling justifies it.

### 12.1. Types and Bounds

```ts
type OrderRow = Readonly<{
  id: string;
  quantity: number;
  unitPriceVnd: number;
}>;

const MAGIC = Uint8Array.of(68, 79, 80, 49); // DOP1
const VERSION = 1;
const MAX_ROWS = 1024;
const MAX_ID_BYTES = 256;
const MAX_PACKET_BYTES = 1024 * 1024;
const UINT32_MAX = 0xFFFFFFFF;
const HEADER_BYTES = 7;
const ROW_FIXED_BYTES = 2 + 4 + 4;
```

### 12.2. Rejecting Lone Surrogates in Strings

`TextEncoder` replaces unpaired UTF-16 surrogates with U+FFFD. If encode→decode must preserve exact original IDs, reject lone surrogates beforehand.

```ts
function hasLoneSurrogate(input: string): boolean {
  for (let i = 0; i < input.length; i++) {
    const cu = input.charCodeAt(i);

    if (cu >= 0xD800 && cu <= 0xDBFF) {
      const next = input.charCodeAt(++i);
      if (!(next >= 0xDC00 && next <= 0xDFFF)) {
        return true;
      }
      continue;
    }

    if (cu >= 0xDC00 && cu <= 0xDFFF) {
      return true;
    }
  }

  return false;
}
```

If a high surrogate sits at the end of the string, `charCodeAt` returns `NaN` for the next index and the function rejects. If a high surrogate is followed by a low surrogate, both are consumed. If an isolated low surrogate appears, the function rejects as well.

### 12.3. Checking Numeric Fields

```ts
function requireUint32(
  value: number,
  name: string
): void {
  if (
    !Number.isSafeInteger(value) ||
    value < 0 ||
    value > UINT32_MAX
  ) {
    throw new RangeError(
      name + " must be an unsigned 32-bit integer"
    );
  }
}
```

Do not rely on `DataView.setUint32` to report overflows: JavaScript coerces numbers modulo 2^32 when writing; validating upfront upholds the contract.


### 12.4. Complete Size-Checked Encoder

```ts
function encodeOrders(
  rows: readonly OrderRow[]
): Uint8Array {
  if (rows.length > MAX_ROWS) {
    throw new RangeError("Too many records");
  }

  const encoder = new TextEncoder();
  const ids: Uint8Array[] = [];

  let totalBytes = HEADER_BYTES;

  // Phase 1: validate, encode IDs, and sum byte lengths.
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];

    if (
      typeof row.id !== "string" ||
      row.id.length === 0 ||
      hasLoneSurrogate(row.id)
    ) {
      throw new RangeError("Invalid ID at " + i);
    }

    requireUint32(row.quantity, "quantity");
    requireUint32(row.unitPriceVnd, "unitPriceVnd");

    const idBytes = encoder.encode(row.id);

    if (
      idBytes.byteLength === 0 ||
      idBytes.byteLength > MAX_ID_BYTES
    ) {
      throw new RangeError("ID UTF-8 too long at " + i);
    }

    ids.push(idBytes);
    totalBytes += ROW_FIXED_BYTES + idBytes.byteLength;

    if (totalBytes > MAX_PACKET_BYTES) {
      throw new RangeError("Packet exceeds max size");
    }
  }

  // Phase 2: allocate output only after validating all input.
  const output = new Uint8Array(totalBytes);
  const view = new DataView(output.buffer);

  output.set(MAGIC, 0);
  view.setUint8(4, VERSION);
  view.setUint16(5, rows.length, false); // big-endian

  let offset = HEADER_BYTES;

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    const idBytes = ids[i];

    view.setUint16(
      offset,
      idBytes.byteLength,
      false
    );
    offset += 2;

    output.set(idBytes, offset);
    offset += idBytes.byteLength;

    view.setUint32(offset, row.quantity, false);
    offset += 4;

    view.setUint32(offset, row.unitPriceVnd, false);
    offset += 4;
  }

  if (offset !== totalBytes) {
    throw new Error("Encoder invariant: byte count mismatch");
  }

  return output;
}
```

In this example:

- `ids` retains temporary ID buffers for the whole batch.
- `output` is allocated only once the exact size is known.
- `output.set` copies ID bytes once into the packet.
- `DataView` keeps endianness explicit.
- No loop reallocation/growth occurs on the packet buffer.
- No per-record numeric buffers are allocated in output, yet ID byte arrays and runtime overhead remain.

**Do not call this encoder “zero allocation” or “zero copy”: it allocates ID bytes/output and copies IDs into output.** If profiling reveals significant allocations from `ids`, test a two-pass length-measuring scheme or a workspace with `encodeInto`; keep optimizations only after benchmarking.

### 12.5. Transactional Consistency During Encoding

If any record is invalid, the encoder must reject. The code above validates all records before allocating output. However, if callers mutate `rows` between phases (or pass getters with side effects), phase 2 can see different data than phase 1.

The encoder contract assumes arrays/records are not mutated concurrently during encoding. Options include:

- Forbidding mutation during the call under single-thread ownership.
- Copying needed inputs into a snapshot before phase 2.
- Single-pass encoding into a bounded growing buffer when snapshotting is too costly.
- Versioning or transaction boundaries when reading from shared state.

TypeScript `readonly` is strictly compile-time and does not guarantee runtime immutability.

## 13. Binary Decoder: Validate Before Allocating

Decoders receive bytes from potentially untrusted networks, files, or storage. A forged length prefix can trick code into huge allocations, out-of-bounds reads, or ignoring trailing bytes.

Decoder contract:

1. Check packet size before decoding.
2. Verify magic/version.
3. Bound `count` before creating arrays.
4. For each record, check remaining bytes for lengths and numeric fields.
5. Validate ID length, UTF-8 validity, and domain invariants.
6. Reject trailing bytes.
7. Return results only when the entire packet is valid.

### 13.1. Bounds-Checked Decoder

```ts
function decodeOrders(
  packet: Uint8Array
): OrderRow[] {
  if (
    packet.byteLength < HEADER_BYTES ||
    packet.byteLength > MAX_PACKET_BYTES
  ) {
    throw new RangeError("Invalid packet size");
  }

  // Do not assume packet starts at offset 0
  // of the backing ArrayBuffer.
  const view = new DataView(
    packet.buffer,
    packet.byteOffset,
    packet.byteLength
  );

  for (let i = 0; i < MAGIC.length; i++) {
    if (view.getUint8(i) !== MAGIC[i]) {
      throw new Error("Invalid magic");
    }
  }

  const version = view.getUint8(4);
  if (version !== VERSION) {
    throw new Error("Unsupported version " + version);
  }

  const count = view.getUint16(5, false);
  if (count > MAX_ROWS) {
    throw new RangeError("Record count exceeds limit");
  }

  const decoder = new TextDecoder(
    "utf-8",
    { fatal: true, ignoreBOM: true }
  );
  const rows: OrderRow[] = [];

  let offset = HEADER_BYTES;

  function requireBytes(length: number): void {
    if (
      !Number.isSafeInteger(length) ||
      length < 0 ||
      length > packet.byteLength - offset
    ) {
      throw new RangeError("Truncated packet or invalid length");
    }
  }

  for (let i = 0; i < count; i++) {
    requireBytes(2);
    const idLength = view.getUint16(offset, false);
    offset += 2;

    if (idLength === 0 || idLength > MAX_ID_BYTES) {
      throw new RangeError("Invalid ID length");
    }

    requireBytes(idLength + 8);

    const idView = packet.subarray(
      offset,
      offset + idLength
    );

    // fatal=true rejects invalid UTF-8.
    // ignoreBOM=true preserves BOM if part of ID data.
    const id = decoder.decode(idView);

    if (id.length === 0) {
      throw new Error("Decoded ID is empty");
    }

    offset += idLength;

    const quantity = view.getUint32(offset, false);
    offset += 4;

    const unitPriceVnd = view.getUint32(offset, false);
    offset += 4;

    rows.push({ id, quantity, unitPriceVnd });
  }

  if (offset !== packet.byteLength) {
    throw new Error("Packet contains trailing bytes");
  }

  return rows;
}
```

This decoder allocates:

- `rows` array up to `MAX_ROWS` entries.
- One object per record.
- JavaScript strings for IDs.
- `subarray` views passed to `decode` without copying slice elements.
- Small objects like `DataView` and `TextDecoder`.

If the consumer only filters or aggregates, a decoder can write directly into SoA or invoke a per-record callback to avoid materializing the full array. Yet streaming outputs must handle errors in later records after earlier records ran; when packet-level atomicity is required, validate completely before committing side effects.

### 13.2. Round-Trip Verification

```ts
const inputRows: OrderRow[] = [
  { id: "D-001", quantity: 3, unitPriceVnd: 125000 },
  { id: "Đ-002", quantity: 1, unitPriceVnd: 89000 },
  { id: "🙂", quantity: 0, unitPriceVnd: 0 }
];

const bytes = encodeOrders(inputRows);
const restored = decodeOrders(bytes);

if (restored.length !== inputRows.length) {
  throw new Error("Round-trip record count mismatch");
}

for (let i = 0; i < inputRows.length; i++) {
  const before = inputRows[i];
  const after = restored[i];

  if (
    before.id !== after.id ||
    before.quantity !== after.quantity ||
    before.unitPriceVnd !== after.unitPriceVnd
  ) {
    throw new Error("Round-trip mismatch at " + i);
  }
}
```

Never use `bytes.byteLength > 0` alone as a correctness gate. Compare every field, ordering, and domain rule.

### 13.3. Unicode and ID Caveats

This format stores valid UTF-8 and returns Unicode strings by code point. It does not auto-normalize NFC/NFD; visually identical representations can differ in bytes. If IDs require canonical normalization, define it in the validate/normalize step and enforce it identically on both sides.

### 13.4. Decoders Do Not Authenticate Origin

Checking magic, version, and length **does not guarantee** the packet came from a trusted sender, escaped tampering, or holds valid business values. Across untrusted boundaries, enforce proper authentication/integrity, authorization, and domain checks outside byte layout parsing.

## 14. Sizing, Reservation, and Buffer Growth

Three common encoding strategies:

| Strategy | Benefit | Trade-Off |
| --- | --- | --- |
| Precompute exact size | Single output buffer, no growth | May require two passes or temporary byte arrays |
| Growable buffer capacity | Single-pass encoding, flexible | Grow/copy overhead, spare capacity, higher peaks |
| Chunked streaming | Keeps each chunk small, supports backpressure | Framing, more I/O calls, partial-failure handling |

### 14.1. Two-Pass Is Not Always Cheapest

With variable-length UTF-8 IDs, exact byte length cannot come from `string.length`. You can encode each ID upfront to measure and keep temporary bytes, as above. To avoid keeping ID byte arrays, you can compute byte lengths via a string scan and encode a second time at higher CPU cost.

Choose based on payload length distributions, allocation profiles, peak memory, and throughput.

### 14.2. Growth Factor and Total Copying

Growing a buffer by just one record each time copies data repeatedly. Geometric growth reduces copies while raising spare capacity and transient peak memory during reallocation.

Example growth calculation:

```ts
function nextCapacity(
  current: number,
  required: number,
  maxCapacity: number
): number {
  if (
    !Number.isSafeInteger(current) ||
    !Number.isSafeInteger(required) ||
    !Number.isSafeInteger(maxCapacity) ||
    current < 0 ||
    current > maxCapacity ||
    required < 0 ||
    maxCapacity < required
  ) {
    throw new RangeError("Invalid capacity");
  }

  let capacity = Math.min(maxCapacity, Math.max(64, current));

  while (capacity < required) {
    capacity = Math.min(maxCapacity, capacity * 2);
    if (capacity < required && capacity === maxCapacity) {
      throw new RangeError("Insufficient capacity");
    }
  }

  return capacity;
}
```

This shows a simple doubling policy without allocating buffers itself. When applying it, check runtime `TypedArray`/`ArrayBuffer` limits and memory budgets too.

### 14.3. Byte Length Differs from Capacity

```ts
const output = new Uint8Array(4096);
const usedBytes = 300;

const payload = output.subarray(0, usedBytes);
```

`payload.byteLength` is 300, yet the backing buffer remains 4,096 bytes. If a queue holds `payload` long-term, it keeps the entire 4,096-byte buffer alive. A small view does not prove retained memory is small.

### 14.4. Reducing Peaks Under High Concurrency

With 100 concurrent encode requests each holding two 8 MiB buffers during growth, peak memory spikes dramatically. Cap concurrency, max packet size, output queues, and bytes in flight.

## 15. “Zero-Copy” Means Not Copying Payload Where?

The phrase *zero-copy* is often overused. An API creating a view avoids copying payload in memory, yet subsequent layers may still copy during enqueue, kernel send, TLS, compression, or serialization.

### 15.1. `subarray` Is Zero-Copy **for View Payloads**

```ts
const full = new Uint8Array([1, 2, 3, 4, 5]);
const part = full.subarray(1, 4);

part[0] = 99;

console.log(full[1]); // 99
```

This proves `part` shares the backing buffer—not that sending `part` across the network avoids all copies.

### 15.2. A View Can Pin a Large Buffer

```ts
function sliceHeaderView(
  hugePacket: Uint8Array
): Uint8Array {
  return hugePacket.subarray(0, 8);
}
```

If a caller retains this 8-byte view long-term, the entire huge backing buffer stays reachable. When only a small header must outlive the packet, copying 8 bytes via `slice` lowers retained memory despite adding one small allocation.

This is a case where **copying beats a view** under lifetime contracts.

### 15.3. Transferring Ownership Between Workers

In supporting environments:

```ts
const buffer = new ArrayBuffer(4096);
const payload = new Uint8Array(buffer);

// Worker postMessage API with transfer list:
worker.postMessage({ buffer }, [buffer]);

// After transfer succeeds, the sender's backing buffer
// is detached. Do not read/write payload afterward.
```

Transferring avoids payload copies across contexts, provided the sender accepts losing access. Accompanying metadata may still undergo structured cloning. Never transfer a buffer if the sender must continue using it.

### 15.4. `SharedArrayBuffer` and Synchronization

`SharedArrayBuffer` allows shared access without copying payloads across workers. In exchange, it demands memory-ordering protocols, atomic flags/barriers, phase-scoped write permissions, and lifetime rules. Otherwise, readers observe half-written data or concurrent mutations.

Never pick shared memory just for “zero-copy”; synchronization cost and correctness risks must be weighed.

## 16. Difference Between Encoding and Compression

Encoding determines how values are represented on the wire. Compression attempts to shrink byte count by exploiting repetition and statistical structure.

```text
Domain data
   |
   | serialize
   v
Serialized bytes
   |
   | compress (optional)
   v
Compressed bytes
   |
   | send/store
   v
Receiver
   |
   | decompress
   v
Serialized bytes
   |
   | deserialize
   v
Domain data
```

Compression reduces network/storage bytes at the cost of CPU, temporary buffers, latency, and decompression expansion risks.

### 16.1. When Compression Helps

- Payloads are large and highly repetitive.
- Network/storage bandwidth is the bottleneck.
- Extra CPU/latency fits budgets.
- Codecs support bounded streaming/chunking.
- Compression gains are measured on real data.

### 16.2. When Compression May Not Pay Off

- Messages are tiny, so initialization/header overhead dominates.
- Data is already compressed or high-entropy.
- CPU is already saturated.
- p95 latency budgets are tight.
- Compressing/decompressing forces extra large buffer copies.

### 16.3. Decompression Bombs

A compact compressed payload can expand enormously when decompressed. Decoders must cap **decoded output bytes**, CPU/time budgets, and nesting depth for nested structures. Never inspect only compressed input size and assume output stays small.

## 17. Streaming/Chunked Serialization

With large datasets, building one giant JSON string and UTF-8 buffer causes huge peaks. Streaming emits bounded chunks sequentially.

A design sketch:

```text
Source batches
   |
   v
Validate / normalize chunk
   |
   v
Encode chunk to bounded buffer
   |
   v
Await sink/backpressure
   |
   v
Release/reuse workspace after sink finishes
```

### 17.1. JSON Streaming Requires Valid Framing

You cannot simply concatenate JSON objects and call `JSON.parse` as one valid document without framing. Options include:

- JSON Lines/NDJSON: one JSON value per line, with clear newline/escaping rules.
- Streaming JSON array: emitting opening brackets, separators, and closing brackets cleanly.
- Length-prefixed frames per message.
- A binary format supporting frames/chunks.

### 17.2. NDJSON Example with Backpressure

```ts
type RowSink = (bytes: Uint8Array) => Promise<void>;

async function emitNdjson<T>(
  source: AsyncIterable<T>,
  sink: RowSink
): Promise<void> {
  const encoder = new TextEncoder();

  for await (const row of source) {
    const text = JSON.stringify(row);

    if (typeof text !== "string") {
      throw new TypeError(
        "Row cannot be represented as JSON text"
      );
    }

    const bytes = encoder.encode(text + "\n");

    // Sink must finish consuming bytes before resolving
    // if the caller intends to reuse buffers.
    await sink(bytes);
  }
}
```

This still allocates at least a JSON string and a UTF-8 buffer per row. Its main benefit is avoiding materializing the whole dataset at once. Production code also needs byte/row limits, deadlines, retries, framing, error handling, and input validation; `JSON.stringify` throws on BigInt and circular references.

### 17.3. Does Sink Returning Mean Finished?

A `write` API might merely enqueue bytes and resolve before the consumer actually reads them. Before reusing a buffer, verify the exact contract: **does Promise resolution mean bytes were copied, written, or only queued?**

If the API retains a buffer reference until a completion callback/event, early reuse corrupts outgoing data. Never infer ownership return from `await` alone.

### 17.4. Backpressure Does Not Automatically Bound Upstream

`await sink` throttles this producer loop, yet upstream sources or brokers may still buffer unboundedly beforehand. Enforce end-to-end limits: max queued bytes, concurrency, retries, spill-to-disk, and overload errors.

## 18. Batching Reduces Overhead at the Cost of Larger Working Sets

Instead of sending 1 record at a time, a batch can carry 1,000 records. Potential benefits:

- Less header/protocol overhead per record.
- Fewer encoder/sink calls or transactions.
- Higher throughput from sequential access.
- Easier columnar layout for numeric workloads.

Trade-offs:

- Larger batches raise buffer sizes and peak memory.
- One invalid record can fail the whole batch if atomic.
- Canceling or retrying a huge batch is expensive.
- First-record latency increases while waiting to fill a batch.
- May require large chunk-copy or compression buffers.

### 18.1. Sizing Batches to Budgets

Let `B` be max bytes/batch and `C` be in-flight batch count. Minimum live payload memory scales at least with `B × C`, excluding multiple representations, copies, and spare capacity. Cap both, not just record count.

### 18.2. Grouping by Schema and Version

Batches holding heterogeneous message types need per-item framing or an explicit union schema. Never write only lengths without version/type tags; decoders can misread fields across schema changes.

## 19. Parse/Validate/Normalize/Encode: Ordering to Avoid Waste

A pipeline may flow as:

```mermaid
flowchart LR
  A["Unknown input"] --> B["Bounds + parse"]
  B --> C["Validate schema"]
  C --> D["Normalize domain"]
  D --> E["Encode"]
  E --> F["Output bytes"]
```

A useful optimization is **rejecting invalid inputs as early as possible while upholding the contract**:

- Check max byte size before parsing.
- Check count/depth before building large structures when supported by the parser.
- Check field types/ranges before packing typed arrays.
- Avoid allocating output buffers once input is known invalid.
- Once messages are valid, stream/chunk to avoid holding every record.

### 19.1. Validation Is Not Optional for Performance

For untrusted external data, stripping validation to win benchmarks alters safety and correctness conditions. You may benchmark post-validation compute separately, yet end-to-end reports must include validation whenever production requires it.

### 19.2. Normalize Once, Reuse Repeatedly

If multiple systems require the same conversion from JSON strings to domain codes, normalize once at the boundary and reuse validated structures within valid scope. Avoid letting every system re-parse or re-convert the same fields if profiling shows overhead.

### 19.3. Avoid Materializing When Only Aggregating

If a receiver only counts or sums, a streaming decoder with callbacks or accumulators avoids intermediate record arrays. Still decide atomicity: if record #999 fails, were the first 998 committed or must the batch roll back? That contract matters far more than a few microseconds.

## 20. AoS ↔ SoA, ECS, and Serializing Data Columns

In ECS or numeric batch applications, internal data may live in SoA:

```ts
type MotionSoA = {
  entityIds: Uint32Array;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  count: number;
};
```

If a JSON API expects each entity as an `{ id, x, y, vx, vy }` object, you must materialize AoS/DTO objects or write an encoder reading columns directly.

### 20.1. Two Paths

```text
Path A:
  SoA → AoS objects → JSON.stringify → UTF-8 → network

Path B:
  SoA → schema-aware binary encoder → bytes → network
```

Path B skips AoS object materialization when schemas align, yet introduces versioning, endianness conversion, padding, checksums, and tooling costs. Never declare a winner just because one diagram has fewer boxes.

### 20.2. ECS Snapshots Must Define Identity and Lifetime

Internal entity IDs may be slot indexes + generations, not durable long-term IDs. When serializing a world:

- Use stable/persistent IDs for long-term reloads.
- Or define snapshot scope/epoch when transmitting session-local runtime state.
- Explicitly select which components are serialized.
- Ensure no serialization runs during unsynchronized structural changes to component tables.
- Define missing components, defaults, and schema versions.

### 20.3. `Float32` Types and Money

Position columns may fit `Float32` under simulation tolerances. Yet VND prices, IDs, and counts must never silently downgrade to `Float32` when exactness is required. Every column needs its own numeric contract.

## 21. Copying Can Be Correct and Cheaper Than Reworking Ownership

Not every copy should be eliminated.

Suppose a decoder returns a view into a 64 MiB receive buffer, while the consumer must hold a 16-byte header for several minutes. Holding the view pins the entire 64 MiB buffer. Copying 16 bytes for long-term retention saves huge amounts of retained memory.

Other worthwhile copies:

- Immutable snapshots for cross-thread consumers.
- Avoiding aliasing when one system writes a buffer another still reads.
- Security or tenant boundaries requiring isolated memory.
- Guaranteeing decoded values cannot mutate unexpectedly.
- Decoupling message lifetimes from pooled buffers being recycled.
- Releasing I/O resources faster.

**Smart optimization chooses where copies pay off and where sharing is safe—not hitting zero copies everywhere.**

## 22. Input Limits: Depth, Length, Expansion Ratio, and Quotas

A safe decoder assumes inputs may be malformed or crafted to exhaust resources.

| Risk | Control |
| --- | --- |
| Oversized packet bytes | Max input bytes before parsing |
| Huge count | Max records before array allocation |
| Excessively long ID/string | Max UTF-8 bytes and validation |
| Deeply nested JSON | Depth/shape limits post-parse or budget-aware parser |
| Bad binary length | Check remaining bytes before every read/copy |
| Integer overflow | Validate ranges before encode, check math after decode |
| Unsupported version | Reject or dispatch compatible decoder |
| Huge inflated output | Max decompressed bytes and resource budgets |
| Unbounded sink queue | Backpressure, max queued bytes |
| Excessive CPU time | Application deadlines/time budgets |
| Duplicate messages | ID/idempotency policies |
| Partial frames | Stateful framing parser with bounds |

### 22.1. Never Trust Length Prefixes

A length prefix is simply a sender-supplied value. Allocating an array from it before checking limits lets a tiny packet trigger a massive allocation.

### 22.2. Max Count and Max Total Bytes Must Coexist

A packet with many tiny records and a packet with a few gigantic records pose distinct risks. Count caps do not replace byte caps, and byte caps do not replace nesting-depth or CPU budgets.

### 22.3. Quotas Do Not Replace Authentication

A schema-valid packet can still be unauthorized. Authentication, authorization, replay protection, and application-boundary policies remain separate responsibilities.


## 23. Measuring Individual Phases and the Full Pipeline

An encode/decode pipeline may flow through:

```mermaid
flowchart LR
  A["Domain data"] --> B["Validate / normalize"]
  B --> C["Serialize"]
  C --> D["UTF-8 / binary bytes"]
  D --> E["Compress / queue / I/O"]
  E --> F["Receive / decompress"]
  F --> G["Decode / validate"]
```

Measuring each phase locates hotspots; measuring end-to-end tells whether an optimization actually matters in production.

| Measurement Point | Question |
| --- | --- |
| Validate | Does rejecting invalid inputs consume significant CPU? |
| Normalize/project | Are unnecessary intermediate structures materialized? |
| Serialize | How long do `JSON.stringify` or binary encoding take? |
| UTF-8 conversion | How many new buffers does `TextEncoder` create? |
| Copy/pack | How many bytes are copied? |
| Compression | Do byte savings outweigh CPU and memory cost? |
| Enqueue/send | How long do queues hold buffers? |
| Receive/decompress | How much CPU do decoding and decompression take? |
| Parse/validate decoded | Does it enforce the exact same schema and domain? |
| End-to-end | p50/p95/p99, throughput, peak RSS, and GC? |

### 23.1. Useful Metrics to Track

- Wire bytes per record/batch.
- Records/s and packets/s.
- Encode, decode, compression, and transport latencies.
- Allocation rate or allocation profiling.
- Heap used, external/`ArrayBuffer` memory, and RSS if exposed by runtime.
- Peak memory during parse/encode/growth/queuing.
- GC pause time and p95/p99 latencies.
- Batches/bytes currently in flight.
- Rejection rate by schema, size, or version error.
- CPU and memory behavior under slow sinks.

### 23.2. Do Not Measure Just One Call

If `stringify` takes 1 ms while UTF-8 encoding, copying, and sending take 8 ms, optimizing `stringify` changes total time very little. Only when the codec dominates CPU is it a well-founded optimization target.

## 24. Encode Benchmarks with Warm-Up and Multiple Samples

A JavaScript microbenchmark needs warm-up, multiple samples, and result consumption rather than single-run timing.

### 24.1. Median and p95 Summary

```ts
function percentile(
  sorted: readonly number[],
  p: number
): number {
  if (
    sorted.length === 0 ||
    !Number.isFinite(p) ||
    p < 0 || p > 1
  ) {
    throw new RangeError("Invalid percentile");
  }

  const index = Math.max(
    0,
    Math.ceil(p * sorted.length) - 1
  );

  return sorted[index];
}

function summarizeMs(samples: readonly number[]) {
  if (samples.length === 0) {
    throw new RangeError("No samples");
  }

  const sorted = [...samples].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  const median = sorted.length % 2 === 0
    ? (sorted[middle - 1] + sorted[middle]) / 2
    : sorted[middle];

  return {
    minMs: sorted[0],
    medianMs: median,
    p95Ms: percentile(sorted, 0.95),
    maxMs: sorted[sorted.length - 1]
  };
}
```

### 24.2. Harness

```ts
type BenchmarkCase = Readonly<{
  name: string;
  run: () => number;
}>;

function benchmark(
  testCase: BenchmarkCase,
  warmupRounds = 20,
  sampleCount = 30,
  roundsPerSample = 5
) {
  if (
    !Number.isSafeInteger(warmupRounds) ||
    warmupRounds < 0 ||
    !Number.isSafeInteger(sampleCount) ||
    sampleCount < 1 ||
    !Number.isSafeInteger(roundsPerSample) ||
    roundsPerSample < 1
  ) {
    throw new RangeError("Invalid benchmark configuration");
  }

  let checksum = 0;

  for (let i = 0; i < warmupRounds; i++) {
    checksum += testCase.run();
  }

  const samples: number[] = [];

  for (let sample = 0; sample < sampleCount; sample++) {
    const start = performance.now();

    for (let i = 0; i < roundsPerSample; i++) {
      checksum += testCase.run();
    }

    samples.push(
      (performance.now() - start) / roundsPerSample
    );
  }

  return {
    name: testCase.name,
    ...summarizeMs(samples),
    sampleCount,
    checksum
  };
}
```

`checksum` ensures outputs are observed, though it does not rule out all runtime optimizations. `run` must execute the exact same workload on every iteration. If it mutates inputs, reset cleanly and decide explicitly whether resets sit inside or outside timed sections.

### 24.3. Comparing UTF-8 JSON vs. Binary Codec

```ts
const fixture: OrderRow[] = Array.from(
  { length: 1000 },
  (_, i) => ({
    id: "D-" + i,
    quantity: (i % 20) + 1,
    unitPriceVnd: 50000 + (i % 100)
  })
);

const jsonEncoder = new TextEncoder();

const jsonCase: BenchmarkCase = {
  name: "JSON + UTF-8",
  run: () => {
    const jsonText = JSON.stringify({
      version: VERSION,
      rows: fixture
    });
    const bytes = jsonEncoder.encode(jsonText);
    return bytes.byteLength;
  }
};

const binaryCase: BenchmarkCase = {
  name: "Binary DOP1",
  run: () => {
    const bytes = encodeOrders(fixture);
    return bytes.byteLength;
  }
};

const jsonResult = benchmark(jsonCase);
const binaryResult = benchmark(binaryCase);

console.log(jsonResult);
console.log(binaryResult);
```

These two cases measure **only encoding to bytes**. They do not yet compare decoding, runtime schema validation, compression, networking, storage, or compatibility.

### 24.4. Correctness Gate Before Timing

```ts
function assertRowsEqual(
  expected: readonly OrderRow[],
  actual: readonly OrderRow[]
): void {
  if (expected.length !== actual.length) {
    throw new Error("Record count mismatch");
  }

  for (let i = 0; i < expected.length; i++) {
    const a = expected[i];
    const b = actual[i];

    if (
      a.id !== b.id ||
      a.quantity !== b.quantity ||
      a.unitPriceVnd !== b.unitPriceVnd
    ) {
      throw new Error("Record mismatch at " + i);
    }
  }
}

assertRowsEqual(fixture, decodeOrders(encodeOrders(fixture)));
```

JSON must also have an equivalent decoder and schema validator. `JSON.parse` alone does not enforce type, range, and version contracts. Never proclaim “binary is faster than JSON” from encode-only numbers when the application requires round-trips.

### 24.5. Observing Memory in Node.js

```ts
function memorySnapshot(label: string) {
  const m = process.memoryUsage();

  return {
    label,
    rssBytes: m.rss,
    heapUsedBytes: m.heapUsed,
    heapTotalBytes: m.heapTotal,
    externalBytes: m.external,
    arrayBufferBytes: m.arrayBuffers
  };
}
```

This targets Node.js and will not run directly in browsers. Before/after snapshots do not capture cumulative allocated bytes or intermediate peaks. Use an allocation profiler or sampling profiler to find allocation sources and retained references.

### 24.6. Controlling Noise

- Warm up with identical types and data distributions.
- Collect multiple samples; report median/p95.
- Alternate execution order of the two variants.
- Never generate fixtures inside the timed region for only one variant.
- Never call `console.log` inside measurement loops.
- Avoid running competing CPU-bound benchmarks concurrently.
- Test multiple realistic payload sizes and distributions.
- Record runtime/OS/hardware/commit/seed.
- Never force GC arbitrarily for one case when comparing against another.
- Also measure cold-start if the runtime calls the codec infrequently.

## 25. Interpreting Benchmark Results by Workload

The following table is **strictly a hypothetical example**, not real measurements:

| Approach | Encode p50 | Decode p50 | Transient Peak | Wire Size |
| --- | ---: | ---: | --- | --- |
| JSON + UTF-8 | 2.4 ms | 3.0 ms | Medium | 300 KiB |
| Two-phase binary | 1.7 ms | 2.1 ms | Medium | 180 KiB |
| Grow-buffer binary | 1.9 ms | 2.1 ms | Can spike on growth | 180 KiB |
| Chunked streaming | 2.7 ms total | Per chunk | Low if queue bounded | Depends on framing |

How to read it:

- Binary can cut wire size yet demands schema/version tooling.
- Two-pass avoids growth copies yet holds intermediate ID bytes.
- Streaming can raise total CPU while lowering peak memory.
- Measuring p95/p99 is essential for latency-sensitive apps.
- Gains smaller than sample-to-sample noise do not justify keeping complexity.

### 25.1. Speedup vs. Time Reduction

\[
\text{Speedup} =
\frac{T_{\mathrm{base}}}{T_{\mathrm{new}}}
\]

\[
\text{Time reduction} =
\frac{T_{\mathrm{base}} - T_{\mathrm{new}}}
{T_{\mathrm{base}}} \times 100\%
\]

Reducing 5 ms to 4 ms is a 1.25× speedup and a 20% time reduction—not the same metric.

### 25.2. Unoptimized Phases Still Dominate

If encoding is only 10% of total time, even making encoding 2× faster trims total time by at most ~5% while other phases stay constant. Never adopt a complex binary format just because an encode microbenchmark improved 2× when encoding is not the bottleneck.

## 26. Case Study: Syncing ECS Simulation State

Suppose a server must transmit 100,000 entity positions per second. Internal data lives in SoA with IDs and two `Float32` columns.

### 26.1. JSON via DTOs

```ts
type PositionDto = Readonly<{
  id: number;
  x: number;
  y: number;
}>;

function buildDtos(
  ids: Uint32Array,
  x: Float32Array,
  y: Float32Array,
  count: number
): PositionDto[] {
  if (
    !Number.isSafeInteger(count) ||
    count < 0 ||
    count > ids.length ||
    count > x.length ||
    count > y.length
  ) {
    throw new RangeError("Invalid count");
  }

  const result: PositionDto[] = [];

  for (let i = 0; i < count; i++) {
    result.push({
      id: ids[i],
      x: x[i],
      y: y[i]
    });
  }

  return result;
}
```

Typical path: SoA → DTO objects → JSON string → UTF-8 buffer → transport.

### 26.2. Binary Encoder Reading Columns Directly

If the protocol accepts a fixed schema, an encoder can write `id` via `DataView.setUint32` and `x, y` via `setFloat32` directly from columns without materializing 100,000 DTO objects.

Yet you must still specify:

- Framing, version, count, endianness.
- Is entity ID a runtime handle, network ID, or persistent ID?
- Snapshot tick/time, full state vs. delta update?
- Are `Float32` error tolerances, NaN, and Infinity handled/allowed?
- Do memory views stay valid throughout encoding?
- Can ECS structural changes execute concurrently?
- Packet size quotas and chunking rules.

### 26.3. Compare More Than Allocation Counts

If data is transmitted once and discarded, converting AoS↔SoA may not pay off. If an SoA snapshot also serves many systems and batches, packing cost amortizes. Benchmarks must match entity counts, numeric precision, compression settings, and output semantics.

## 27. Schema Evolution Has Costs

An unversioned binary codec can misinterpret data after schema changes.

| Change | Problem |
| --- | --- |
| Add optional field | Does old decoder skip it or read wrong offsets? |
| Change `uint32` to `uint64` | Precision and layout both change |
| Change units meters to centimeters | Identical bytes carry different meaning |
| Add enum value | How do old decoders handle unknowns? |
| Change ID to persistent ID | Requires remapping and migration |
| Change endianness/framing | Breaks every offset |
| Change JSON missing/null policy | Loses value distinctions |
| Change Unicode normalization | Hashes/IDs may shift |

Our DOP1 format supports only version 1. Introducing version 2 requires a separate decoder or migration protocol; never read v2 bytes using v1 offsets.

Migrations may require keeping **both old and new representations alive simultaneously**, copying multiple times, and raising peak memory. Measure multi-version workloads if products must preserve long-term compatibility.


## 28. Checklist Before Optimizing Encoding

### 28.1. Data Contract

- [ ] Defined input/output domains and round-trip semantics.
- [ ] Distinguished missing, `null`, `undefined`, and values JSON cannot represent directly.
- [ ] Selected numeric widths/endianness, overflow policies, and float precision rules.
- [ ] Specified UTF-8, Unicode normalization, and byte-length checks.
- [ ] Established schema version, framing, and unknown-field policies.
- [ ] Set limits on bytes, counts, depth, and decompressed output.
- [ ] Validated all lengths before advancing offsets or allocating buffers.
- [ ] Decoder rejects truncated packets and out-of-contract trailing bytes.
- [ ] Tested malformed UTF-8, byte order, zero-length, and max-length inputs.
- [ ] Defined policy when a decode failure occurs mid-batch.

### 28.2. Copies, Allocations, and Ownership

- [ ] Identified where payloads are copied vs. viewed.
- [ ] Distinguished `slice` payload copy from `subarray` shared view.
- [ ] Used the proper Node `Buffer.from` overload and byte offsets.
- [ ] Ensured small views do not pin huge backing buffers past their lifetime.
- [ ] Workspaces/pools reused only once consumers finish reading.
- [ ] Transferred buffers never reused after detachment.
- [ ] Shared memory governed by clear synchronization protocols.
- [ ] Growth strategies bounded by peak memory budgets and capacity caps.
- [ ] Byte quotas enforced across packets, batches, queues, and concurrency.
- [ ] Copies kept intentionally where needed for snapshots or isolation.

### 28.3. Benchmarks and Decisions

- [ ] Built reference codec and round-trip tests.
- [ ] Measured both encode and decode on identical data/schemas.
- [ ] Measured text→bytes, copies, compression, and I/O.
- [ ] Used warm-up, multiple samples, and median/p95.
- [ ] Tested small/large payloads, Unicode, and boundary cases.
- [ ] Measured allocation rate, GC, peak RSS/external memory where relevant.
- [ ] Measured end-to-end pipelines, not kernels alone.
- [ ] Verified gains exceed noise and justify maintenance/versioning costs.
- [ ] Dropped complex variants that fail to deliver real gains.

## 29. Common Mistakes in Conversion and Serialization

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating `stringify` as already UTF-8 bytes | Misses conversion and allocation cost | Measure `TextEncoder` too |
| Using `string.length` as UTF-8 length | Wrong length prefix for Unicode | Use UTF-8 `byteLength` |
| Skipping validation before `setUint32` | Silent out-of-range truncation | Check integer/range first |
| Ignoring `byteOffset` in `DataView` | Reads wrong packet region from views | Pass buffer, offset, length |
| Treating `subarray` as a copy | Aliasing/stale data | Explicit view lifetimes |
| Retaining small view into huge buffer | Pins entire backing buffer | Copy the small piece kept long-term |
| Reusing buffer while sink still reads | Corrupts outgoing data | Completion/ownership protocol |
| Trusting network count/length | Resource exhaustion | Quotas before allocate/read |
| Ignoring trailing bytes | Accepts malformed frames | Strict framing |
| Ignoring partial frames | Dropped or mis-parsed records | State machines and tests |
| Trusting TypeScript types for JSON input | Accepts out-of-schema runtime values | Validate `unknown` |
| Changing schema without versioning | Decoders read wrong offsets | Versioning/migration |
| Compressing every tiny message | Higher CPU/latency | Measure by payload size |
| Bounding only compressed bytes | Decompression bombs | Cap decoded bytes |
| Equating zero-copy with zero-allocation | Ignores views/metadata/retention | Distinguish payload copies |
| Benchmarking encode-only | Ignores decode/copy/I/O | Measure full pipeline |
| Skipping round-trip checks | Speeding up by dropping data | Correctness gate |
| Checking only average memory | Peaks/OOMs still occur | Measure peaks and concurrency |
| Switching to binary prematurely | Higher compatibility/debug cost | Profile before deciding |

## 30. Practice Exercises

### Exercise 1 — Listing Representations

An API turns an object → `JSON.stringify` → `TextEncoder.encode` → `Buffer.from(Uint8Array)` → queue. List all representations that may live simultaneously. Where can copies occur? How do you measure instead of guessing?

### Exercise 2 — UTF-8 Length

A protocol writes length into `uint16` followed by UTF-8 bytes. Why is `id.length` wrong when IDs contain `"Đ"`, `"é"`, or emoji? Write how to compute the byte length.

### Exercise 3 — View or Copy?

A receiver reads an 8-byte header from a 64 MiB packet and keeps the header for an entire day. Compare `packet.subarray(0, 8)` vs. `packet.slice(0, 8)` in terms of allocation/copy and retained memory.

### Exercise 4 — `Buffer.from` Overloads

`bytes = parent.subarray(100, 150)`. If you build a Node `Buffer` from `bytes.buffer` without offset/length, what goes wrong? Write how to create a view of the exact 50 bytes.

### Exercise 5 — Computing Packet Length

Format DOP1: 7-byte header; each record has 2-byte ID length, `L_i`-byte ID, 8 bytes for two numbers. Write the total size formula for `N` records and compute size for 3 ID lengths 2, 3, and 5.

### Exercise 6 — Truncated Packets

Drop the last byte of a valid packet. What must the decoder do? Why must earlier records not be committed if the batch requires atomicity?

### Exercise 7 — Versioning

Protocol v2 adds a discount field after price. Without versioning/framing, what can a v1 decoder misread? Propose two migration strategies.

### Exercise 8 — Corrupted UTF-8

Replace an ID byte with `0xFF`. What should `TextDecoder("utf-8", { fatal: true })` do? Why can silent U+FFFD replacement corrupt IDs?

### Exercise 9 — Fair Benchmarks

Compare JSON+UTF-8 vs. binary on batches of 1,000 and 100,000 records. Describe your correctness gate, warm-up, samples, median/p95, heap/RSS/GC, and stage timings across parse/encode/copy/queue/decode.

### Exercise 10 — End-to-End Gain

Binary encoding is 2× faster, yet encoding accounts for 8% of total latency. What is the theoretical end-to-end improvement if all other stages stay unchanged? Why might real gains be smaller?

### Exercise 11 — NDJSON and Backpressure

A source produces 30,000 records/s while the sink processes 10,000 records/s. What happens to an unbounded queue? Design quotas, backpressure, and retries.

### Exercise 12 — Decompression Bombs

A compressed payload is 50 KiB yet decompresses to 300 MiB. Why is `max input bytes` insufficient? Name three resources to bound.

### Exercise 13 — ECS Snapshots

An ECS stores runtime `index + generation` and `Position`/`Velocity` in SoA. When saving to reload after a restart, which IDs and which fields/versions do you encode? Why can direct views into working buffers be unsafe?

### Exercise 14 — Keep or Drop Optimization?

A new codec reduces wire bytes by 35% and encode time by 20%, yet raises peak memory by 60%, worsens p95 by 12%, and makes debugging harder. When should you keep, fix, or drop it?

<details>
<summary>Answer Hints</summary>

**Exercise 1.** Object, JSON string, UTF-8 bytes, Node Buffer, and queued payload can coexist. `Buffer.from(Uint8Array)` usually copies; queues/networks may also copy. Use allocation profilers, memory snapshots, and per-stage timings.

**Exercise 2.** `string.length` counts UTF-16 code units, whereas UTF-8 byte counts differ. Use `new TextEncoder().encode(id).byteLength`; validate against the length-prefix limit.

**Exercise 3.** `subarray` avoids copying payload yet can pin the 64 MiB backing buffer; `slice` copies 8 bytes into an independent buffer. For long-lived headers, a tiny copy wins heavily on retained memory.

**Exercise 4.** `Buffer.from(bytes.buffer)` exposes bytes before/after the 50-byte slice. Use `Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength)` for a shared view of the exact region; `Buffer.from(bytes)` creates an independent copy.

**Exercise 5.** `7 + Σ(10 + L_i) = 7 + 10N + ΣL_i`; for lengths 2, 3, 5: `7 + 30 + 10 = 47 bytes`.

**Exercise 6.** Reject the packet due to missing bytes; when atomic batches are required, do not commit earlier records if a later record fails. Validate fully before committing or provide rollback.

**Exercise 7.** V1 may read discount bytes as another record or reject trailing bytes. Add versioning and separate v1/v2 decoders, or use tagged fields and boundary migration.

**Exercise 8.** A fatal decoder throws instead of substituting U+FFFD. For identifiers, silent replacement alters IDs and corrupts lookups/permissions.

**Exercise 9.** Same logical records; full round-trip and runtime schema validation before timing. Warm-up, multiple samples, measure encode/decode/bytes/peak/GC across multiple sizes and end-to-end.

**Exercise 10.** Out of 100 units, 8 units of encode shrink to 4, total becomes 96: ~4% overall gain while other phases remain unchanged. Copy, GC, and queue costs may shrink gains further.

**Exercise 11.** Queue grows by 20,000 records/s net and eventually hits OOM. Use backpressure, max queued bytes, bounded concurrency, durable overflow, or overload responses; retries need deadlines and idempotency.

**Exercise 12.** Output size can exceed input by orders of magnitude. Cap decompressed bytes, CPU/time budget, and memory/concurrency; add parser depth limits for nested content.

**Exercise 13.** Use durable persistent/network IDs instead of runtime slots across restarts. Record schema/version, IDs, units, numeric widths, component sets, and relations. Snapshots must pass through a barrier or copy so data cannot mutate mid-encode.

**Exercise 14.** If peak memory and p95 are primary SLOs, fix or drop it. Keep only for bandwidth-constrained workloads within budgets, preserving correctness, with end-to-end benchmarks proving value.

</details>

## 31. Glossary and Conclusion

- **Serialization/encoding:** converting data into a representation for storage or transmission.
- **Deserialization/decoding:** restoring data from a received representation.
- **Wire format:** the byte/text structure of a message.
- **UTF-8:** variable-length byte encoding of Unicode.
- **Byte length:** payload size in bytes, distinct from `string.length`.
- **Buffer:** memory region storing bytes or fixed-type elements.
- **View:** a reference into a backing buffer, potentially shared.
- **Copy:** creating an independent payload or writing bytes into another buffer.
- **Zero-copy:** avoiding payload copying along a specific segment, without automatically eliminating all allocations.
- **Transfer:** passing backing-buffer ownership to another context.
- **Shared memory:** shared memory region requiring synchronization.
- **Allocation rate:** memory allocated per unit of time.
- **Retained set:** data kept alive by references.
- **Peak memory:** maximum memory observed during a measurement window.
- **Framing:** rules separating messages in a stream.
- **Length prefix:** field storing the byte length of the following payload.
- **Endianness:** byte ordering of multi-byte values.
- **Canonicalization:** rules producing a deterministic byte representation for signing/hashing.
- **Schema evolution:** evolving schemas across versions.
- **Compression:** shrinking byte counts at the expense of CPU/memory.
- **Backpressure:** throttling producers when downstream slows down.
- **Batching:** grouping multiple records for processing or transport in one step.
- **SoA:** Structure of Arrays, storing fields in separate contiguous arrays.
- **ECS:** Entity–Component–System.
- **SIMD:** processing multiple data lanes in one instruction.
- **Correctness gate:** verifying result accuracy before comparing speeds.
- **Round-trip:** encode then decode, comparing against original data.
- **End-to-end benchmark:** measuring the entire pipeline, not only codec kernels.

**Conclusion:** Optimizing serialization is never just picking JSON vs. binary. Real costs arise where data changes representation, allocates buffers, copies, compresses, sits in queues, and decodes. Views can avoid copies while pinning huge backing memory; small copies sometimes cut retained memory. In DOP, define data contracts at boundaries, validate versions/lengths/byte order and ownership, cap resources, and measure every stage plus the full pipeline. Keep an optimization only when round-trip correctness holds and throughput, latency, or memory gains clearly outweigh added complexity and compatibility costs.
