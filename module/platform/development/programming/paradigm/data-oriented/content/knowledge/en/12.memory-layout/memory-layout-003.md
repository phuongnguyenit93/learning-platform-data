# Array of Structures: Organizing Multiple Records by Object

> **Chapter:** Memory Layout  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Understand Array of Structures (AoS) as a way of organizing data as a sequence of records, identify when it makes good use of caches, and recognize when using only a few fields forces loading many unneeded bytes.

A simulation application has one million particles. Each particle has coordinates and velocity along two axes: `x`, `y`, `vx`, `vy`. We can place the four values of **each particle next to one another**, and then arrange the particles in a sequence. This is the idea of **Array of Structures (AoS)**.

```text
Particle 0       Particle 1       Particle 2
[x0 y0 vx0 vy0]  [x1 y1 vx1 vy1]  [x2 y2 vx2 vy2] ...
```

When a computation step needs to read **all four values of each particle**, this layout is very natural: the program fetches one record and processes it immediately. However, if a step only reads the `x` field of **every particle**, the CPU must step across the distance between `x` fields while potentially loading into cache the unused `y`, `vx`, `vy` bytes for that step.

Therefore, AoS is neither fast nor slow by default. It is a **data layout decision** that must be evaluated based on access patterns, record size, alignment, the fraction of fields actually used, record count, and how they are updated.

In **Data-Oriented Programming (DOP)**, data is represented with explicit contracts and processing is separated from model details. When optimizing caches, memory layout, ECS, batching, or SIMD, we may choose AoS, SoA, or a hybrid, as long as **identity, data immutability, and memory ownership** remain sound. This lesson provides a model for making that choice.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what AoS is and distinguish a **logical record sequence** from a **truly contiguous array of structures in memory**.
2. Describe record size (*record stride*), field ordering, *padding*, and *alignment*.
3. Estimate storage size and the bytes that may pass through cache when processing per record or scanning a single field.
4. Compare AoS with **Structure of Arrays (SoA)** and **Array of Structures of Arrays (AoSoA)** according to actual access patterns.
5. Write AoS illustrations using `std::vector<Particle>` in C++ and an interleaved `Float32Array` buffer in TypeScript.
6. Recognize issues such as **confusing identity with index**, aliasing, iterator invalidation, and false sharing in parallel processing.
7. Design a fair measurement to determine whether AoS fits your workload, rather than inferring speed from syntax alone.

## 2. What Is AoS?

A **structure** in the name AoS is a record consisting of multiple related attributes. An **array of structures** is a collection of many such records organized in **per-record order**.

Example representing a particle:

```cpp
struct Particle {
    float x;
    float y;
    float vx;
    float vy;
};

std::vector<Particle> particles;
```

Each element `particles[i]` is a particle with all four fields. When the sequence of records is stored contiguously as in the C++ example above, memory can be pictured as:

```text
Increasing address →
+-------------------+-------------------+-------------------+
| Particle[0]       | Particle[1]       | Particle[2]       |
| x y vx vy         | x y vx vy         | x y vx vy         |
+-------------------+-------------------+-------------------+
```

From this, two characteristics emerge:

- **Intra-record locality:** fields of the same particle typically sit close together.
- **Stride between records:** the `x` field of the next particle is separated from the current `x` by the **full size of one record**, including padding.

The second point often dictates speed when the system only cares about one field.

### 2.1. AoS Differs from "Every Entity Is an Object"

In application code, we might write:

```typescript
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

const particles: Particle[] = [
  { x: 0, y: 1, vx: 2, vy: 3 },
  { x: 4, y: 5, vx: 6, vy: 7 },
];
```

This is **AoS at the logical model level**: an array containing records. However, a JavaScript `Particle[]` does not guarantee that each object's four numbers occupy 16 contiguous bytes, nor does it guarantee objects sit adjacent physically. The array may hold **references** to objects at different places in the heap; the engine also has its own metadata and representation policies.

Thus, when discussing cache locality:

- **C++ `std::vector<Particle>`:** `Particle` elements are stored contiguously per the `std::vector` contract; field layout inside each element follows ABI and C++ rules.
- **JavaScript `Particle[]`:** convenient for coding, but cannot be assumed to have a contiguous binary AoS layout.
- **JavaScript interleaved `Float32Array`:** creates a numeric buffer with **explicit byte order and element size**, capable of representing fixed AoS records.

We must distinguish **data design** from **physical layout guarantees of a language/runtime**.

## 3. Single-Record Layout: Offset, Stride, and Byte Count

Assume on a platform a `float` takes 4 bytes and `Particle` consists of four consecutive `float`s without extra padding:

| Field | Offset from Record Start | Size |
| --- | ---: | ---: |
| `x` | 0 bytes | 4 bytes |
| `y` | 4 bytes | 4 bytes |
| `vx` | 8 bytes | 4 bytes |
| `vy` | 12 bytes | 4 bytes |
| **Record total** | | **16 bytes** |

Single-record diagram:

```text
Byte offset: 0       4       8       12      16
             |-------|-------|-------|-------|
Particle:    |   x   |   y   |  vx   |  vy   |
             +-------+-------+-------+-------+
```

If the array starts at address \(B\), the \(i\)-th element begins at:

\[
\operatorname{recordAddress}(i)=B+i\times S
\]

where \(S\) is the **stride between two records**. For a C++ array of homogeneous elements, stride equals `sizeof(Particle)`. With the 16-byte example:

\[
\operatorname{xAddress}(i)=B+16i+0
\]

\[
\operatorname{vyAddress}(i)=B+16i+12
\]

**Remember:** actual `sizeof` and offsets must be verified on the target compiler/ABI. 16 bytes is common for four `float32`s, yet must not be inferred from the name "AoS" without checking field types, padding, and alignment.

### 3.1. How Contiguous Is an AoS Array?

With one million records at 16 bytes each:

\[
B_{\mathrm{payload}}=1,000,000\times16
=16,000,000\ \text{bytes}
\]

That is about **16 MB** in decimal units, equivalent to roughly **15.26 MiB**.

That is the modeled **payload** size. Process memory also includes container overhead, spare capacity, allocator overhead, stack, OS structures, and other regions.

A `std::vector` may have `capacity > size`, so the allocated region holds space for more elements than currently used; do not take `size × sizeof(T)` as exact total RAM.

## 4. Padding and Alignment: A Record Is Not Always the Sum of Field Sizes

Consider a struct with three fields:

```cpp
#include <cstdint>

struct Sample {
    std::uint8_t active;
    double x;
    float vx;
};
```

On many common ABIs:

```text
Offset 0:  active  (1 byte)
Offset 1–7: padding
Offset 8:  x       (8 bytes)
Offset 16: vx      (4 bytes)
Offset 20–23: trailing padding

sizeof(Sample) is typically 24 bytes on this hypothetical ABI.
```

If you only sum logical field sizes:

\[
1+8+4=13\ \text{bytes}
\]

Yet 13 bytes is **not** the actual stride of a `Sample` array if the ABI requires `double` to be 8-byte aligned and rounds the struct size so consecutive elements stay properly aligned.

### 4.1. Why Does the Compiler Insert Padding?

**Alignment** ensures each field sits at an address matching the data type's and architecture's requirements. The compiler/ABI may insert gaps between fields or at the end of a struct to satisfy alignment constraints.

For example, if `Sample` needs 8-byte alignment, spacing array elements 24 bytes apart keeps every element starting at a multiple of 8.

**Never assert that every CPU always requires 8-byte alignment for `double` or that every compiler produces `sizeof(Sample) == 24`.** To inspect the actual layout:

```cpp
#include <cstddef>
#include <iostream>
#include <type_traits>

struct Sample {
    unsigned char active;
    double x;
    float vx;
};

int main() {
    static_assert(std::is_standard_layout_v<Sample>);

    std::cout << "sizeof(Sample)="
              << sizeof(Sample) << "\n";
    std::cout << "alignof(Sample)="
              << alignof(Sample) << "\n";
    std::cout << "offset active="
              << offsetof(Sample, active) << "\n";
    std::cout << "offset x="
              << offsetof(Sample, x) << "\n";
    std::cout << "offset vx="
              << offsetof(Sample, vx) << "\n";
}
```

The example requires C++17 for `std::is_standard_layout_v`. The code does not force offsets; it **measures the type on the actual compiler/ABI**.

### 4.2. Reordering Fields Can Reduce Padding

On a hypothetical ABI, placing larger fields first:

```cpp
struct ReorderedSample {
    double x;
    float vx;
    std::uint8_t active;
};
```

May yield the layout:

```text
Offset 0–7:   x      (8 bytes)
Offset 8–11:  vx     (4 bytes)
Offset 12:    active (1 byte)
Offset 13–15: trailing padding

sizeof(ReorderedSample) may be 16 bytes.
```

Compared to 24 bytes, 16 bytes per record can substantially reduce memory with millions of records. Yet reordering fields is not always allowed: the struct might belong to an existing ABI, file format, or binary protocol.

**Rule:** order fields by access pattern and actual layout when changes are permitted; never break an external contract just to shave a few bytes.

### 4.3. Packed Structs Are Not a Free Solution

Some compilers support requesting *packing* to reduce padding. This can place members at addresses misaligned relative to what the compiler/CPU expects and introduce costs or compatibility risks depending on architecture.

Do not turn on packed for every struct to "save RAM." You must understand:

- How the compiler implements unaligned accesses.
- Risks when taking a field's address and passing it where alignment is required.
- Limitations across ABIs, compiler versions, and architectures.
- Speed impact on the actual workload.

If a fixed-size binary format is needed on the wire, build an **explicit byte serializer with a clear schema** rather than treating in-memory struct layout as a protocol.

## 5. Cache Lines: AoS Is Loaded in Blocks, Not by Field Name

CPU caches typically organize data in **cache lines**. Assume a 64-byte line and favorably aligned 16-byte records:

```text
One 64-byte cache line:

+----------------+----------------+----------------+----------------+
| Particle 0     | Particle 1     | Particle 2     | Particle 3     |
| x y vx vy      | x y vx vy      | x y vx vy      | x y vx vy      |
+----------------+----------------+----------------+----------------+
       16 B            16 B             16 B             16 B
```

One line can hold **four records**.

Suppose a loop processes all fields of each particle:

```cpp
for (auto& p : particles) {
    p.x += p.vx * dt;
    p.y += p.vy * dt;
}
```

The loop uses all four fields and moves sequentially from one record to the next. If data sits contiguously, loading a single line can serve multiple computations. This is a case where AoS has good **spatial locality**.

### 5.1. When Reading Only `x` of Each Particle

```cpp
float sumX = 0.0f;
for (const auto& p : particles) {
    sumX += p.x;
}
```

Each record is 16 bytes, yet only 4 bytes of `x` serve this calculation. In the 64-byte line model holding four records, the program uses:

\[
4\ \text{particles}\times 4\ \text{bytes x}
=16\ \text{useful bytes per 64-byte line}
\]

The useful-byte ratio for **this scan alone** is:

\[
u_{\mathrm{AoS,x}}=\frac{16}{64}=25\%.
\]

If reading only `x` and `y`:

\[
u_{\mathrm{AoS,xy}}
=\frac{4\times(4+4)}{64}
=50\%.
\]

That is a **model of payload contained within a cache line**, not a direct prediction of runtime or DRAM bandwidth. Data might already be cached, or the other fields might be used right afterward, amortizing the load cost across tasks.

### 5.2. Cache Line Boundaries and Alignment

If an AoS region starts mid-cache-line, a group of four records can straddle two lines. With large record counts, start/end alignment cost is usually less significant than full-scan behavior, though it matters when structs are very large, records straddle lines, or accesses are uneven.

**Not all CPUs share the same line size or cache-miss cost.** 64 bytes is a common illustrative assumption, not a law of C++ or JavaScript.

### 5.3. Cache Hits, Misses, and Actual Bandwidth

One access to field `x` **does not equal** one 64-byte read from DRAM. If the line is already in L1 or L2, the CPU can serve it from cache. If absent, the system may fetch the line from a lower cache level or memory; buses also employ prefetching and buffers.

Therefore, 25% is the **assumed fraction of line bytes used by the algorithm**. To measure performance, use time, throughput, and if possible hardware counters for cache/memory traffic.

## 6. AoS Favors Per-Record Processing

An algorithm often takes the form:

```text
for each particle:
    read x, y, vx, vy
    compute new position
    update x, y
```

This is **per-record processing**: most fields of the same record are used close together in time.

Common AoS benefits:

1. **Intra-record locality:** fields processed together sit near each other.
2. **Intuitive data modeling:** a `Particle` or `CustomerRow` represents an entity with cohesive fields.
3. **Random access by index:** given position `i`, `particles[i]` brings you to the record containing its fields.
4. **Easy interop with struct-based APIs:** many C/C++ libraries and system interfaces take pointers to records with a defined layout.
5. **Whole-record operations:** inserting, moving, sorting, or copying a record has clear semantics.
6. **Keeping related facts together:** if domain logic regularly processes all fields at once, this matches the access pattern.

However, these benefits depend on records **truly being contiguous** and the ratio of hot fields to total record size. A huge struct with dozens of rarely used fields can waste bandwidth even when the loop "processes one entity at a time."

### 6.1. A Business Example

Suppose shipping fee calculation needs, for **each parcel**:

```text
length, width, height, weight
```

If each parcel reads all four values to compute volume and dimensional weight, a four-value AoS can make great sense. Conversely, a dashboard plotting only the `weight` distribution across millions of parcels may benefit from a separate array holding weights.

**Do not optimize by domain noun** (parcel, particle, order); optimize by **the fields actually read on the hot task**.

## 7. Where AoS Hits Limits: Scanning a Few Columns of Millions of Records

Consider `N = 1,000,000` particles, four `float32`s per record, total AoS payload around 16 MB.

A step that only sums `x` over all particles meaningfully needs to read **4 MB of x values**. In AoS, `x` values are spaced 16 bytes apart.

```text
AoS:
[x y vx vy] [x y vx vy] [x y vx vy] ...
 ^           ^           ^
 only x      only x      only x
```

With a contiguous sequence and assuming uncached data, cache lines carrying AoS may bring in nearly **the entire 16 MB payload**, even though only about 4 MB serves this sum.

With a separate contiguous `x` array, loaded cache lines can contain **entirely values being used**. The modeled bytes that need to be fed can drop substantially.

However:

- Hardware may prefetch lines, making latency differ from expectations.
- If tasks before/after `sumX` use `y`, `vx`, `vy` while data is still cached, the overall chain cost may differ.
- SoA introduces extra access streams and sometimes requires ID gathering or synchronized multi-column updates.
- Effectiveness also depends on CPU, compiler, JIT, working set size, cache conflicts, and other computations.

**Reasonable conclusion:** AoS is prone to **read amplification** when each hot task uses only a small subset of a record; the actual impact must be measured across the full workload.

## 8. AoS vs. SoA: Same Data, Reordered Bytes

With four fields `x`, `y`, `vx`, `vy`:

### 8.1. Array of Structures (AoS)

```text
+------+-----+-----+-----+------+-----+-----+-----+...
| x0   | y0  | vx0 | vy0 | x1   | y1  | vx1 | vy1 |
+------+-----+-----+-----+------+-----+-----+-----+...
  \_________Particle 0______/ \________Particle 1______/
```

### 8.2. Structure of Arrays (SoA)

```text
x:  [x0 x1 x2 x3 x4 ...]
y:  [y0 y1 y2 y3 y4 ...]
vx: [v0 v1 v2 v3 v4 ...]
vy: [w0 w1 w2 w3 w4 ...]
```

In SoA, each field forms a contiguous array. A loop needing only `x` can read a single contiguous stream without interleaving other fields.

| Criterion | AoS | SoA |
| --- | --- | --- |
| Data of the same record | Fields placed near each other | Spread across columns/arrays |
| Scanning all fields per record | Usually convenient | Multiple read streams, can still be good |
| Scanning one field across all records | Stride equal to record size | Sequential read of one column |
| Adding a record | Append one struct | Append synchronously to all columns |
| Deleting / reordering | Move record as one block | Must move same position across all columns |
| Vectorizing multiple elements of one field | May require shuffle/gather or compiler analysis | Often easy to organize into contiguous vectors |
| Payload bytes | Depends on struct padding | Depends on length and type of each array |
| Accessing one record by ID/index | Direct if position is known | Must read corresponding slots across columns |
| Binary struct API compatibility | Convenient if ABI matches | Usually requires conversion |
| Data invariant management | One object/struct per element | Length and ID-mapping invariants across all columns |

**There is no absolute winner.** SoA helps when workloads focus on columns; AoS can be simple and efficient when tasks process full records. Hybrid options exist to mitigate the downsides of both.

### 8.3. Raw Payload Comparison

For one million particles and four `float32`s:

- AoS **if struct is 16 bytes**: \(1,000,000\times16 = 16\) MB.
- SoA four `Float32Array` columns: \(4\times1,000,000\times4 = 16\) MB.

**Total payload can be identical**, while the byte ordering differs. Switching to SoA does not automatically cut total RAM for storing all fields; gains usually appear in **the amount of data moved through cache for a specific computation**.

If AoS has heavy padding in each struct, SoA can reduce total payload. Conversely, SoA may need separate per-array metadata/capacity or extra index mappings.

## 9. C++: Contiguous AoS with `std::vector<Particle>`

Complete C++17 example:

```cpp
#include <cassert>
#include <cmath>
#include <cstddef>
#include <iostream>
#include <stdexcept>
#include <type_traits>
#include <vector>

struct Particle {
    float x;
    float y;
    float vx;
    float vy;
};

void advance(std::vector<Particle>& particles, float dt) {
    if (!std::isfinite(dt)) {
        throw std::invalid_argument("dt must be finite");
    }

    for (Particle& p : particles) {
        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}

int main() {
    static_assert(std::is_standard_layout_v<Particle>);
    static_assert(std::is_trivially_copyable_v<Particle>);

    std::vector<Particle> particles = {
        {0.0f, 0.0f, 2.0f, -1.0f},
        {5.0f, 3.0f, 0.5f, 1.0f},
        {8.0f, 2.0f, -2.0f, 0.0f},
    };

    std::cout << "record stride: "
              << sizeof(Particle) << " bytes\n";
    std::cout << "record alignment: "
              << alignof(Particle) << " bytes\n";

    advance(particles, 0.5f);

    assert(particles[0].x == 1.0f);
    assert(particles[0].y == -0.5f);
    assert(particles[1].x == 5.25f);
    assert(particles[1].y == 3.5f);

    // For a non-empty vector, elements are contiguous.
    const Particle* first = particles.data();
    assert(&first[1] == &first[0] + 1);
}
```

Key takeaways:

- `std::vector<Particle>` guarantees elements are stored contiguously; `vector<bool>` is a special exception unrelated to `Particle`.
- `sizeof(Particle)` gives the byte stride between two elements on the target compilation platform.
- `std::is_standard_layout_v` and `std::is_trivially_copyable_v` describe type properties; **they do not guarantee 16 bytes, zero padding, or suitability as a wire format**.
- The `advance` loop mutates the container's own memory; in large applications you must define who owns write access to this container.
- With floating-point numbers, addition/multiplication can round or overflow; the example uses small values for simple testing.

### 9.1. Record Access vs. Field Access

```cpp
// Scan per record, using multiple fields:
for (auto& p : particles) {
    p.x += p.vx * 0.1f;
    p.y += p.vy * 0.1f;
}

// Scan one field across records:
float sumX = 0.0f;
for (const auto& p : particles) {
    sumX += p.x;
}
```

The two loops **differ in the set of fields read**. The second loop has a stride between `x` values of `sizeof(Particle)`, not `sizeof(float)`.

### 9.2. Pointers to Elements Can Become Invalid

```cpp
std::vector<Particle> particles;
particles.reserve(2);
particles.push_back({0, 0, 1, 1});

Particle* saved = &particles[0];

// Adding enough elements may cause the vector to reallocate.
// When that happens, saved becomes an invalid pointer.
particles.push_back({1, 1, 2, 2});
particles.push_back({2, 2, 3, 3});

// Do not dereference saved if reallocation occurred.
```

Here `reserve(2)` guarantees capacity for at least two elements. The third `push_back` grows size to 3; since capacity may exceed 2 depending on the implementation, do not claim the third push **always** causes reallocation in every situation. Core point: **when a vector reallocates, pointers/references/iterators to old elements are invalidated**.

Even without reallocation, `erase` or `insert` in the middle has its own invalidation rules. If an entity ID is held elsewhere, validate lifecycles and map ID → position instead of keeping stale pointers.

## 10. TypeScript: Two AoS-Looking Approaches with Different Memory Contracts

### 10.1. Object Array: Expressive, No Binary Layout Guarantee

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const objects: Particle[] = [
  { x: 0, y: 1, vx: 2, vy: 3 },
  { x: 4, y: 5, vx: 6, vy: 7 },
];
```

This is natural, readable, and easy to pass around an application. Yet you should not apply `N × 16 bytes` to conclude this array's total RAM: `number`, object headers, array references, GC, and engine storage all carry their own costs.

To explicitly lay out `float32` values at a fixed record stride, use a typed array.

### 10.2. Interleaved Buffer by Record

```typescript
// Four float32s per particle: x, y, vx, vy.
const STRIDE = 4;

const raw = new Float32Array(3 * STRIDE);

// Particle 0: [x=0, y=1, vx=2, vy=3]
raw.set([0, 1, 2, 3], 0);

// Particle 1: [x=4, y=5, vx=6, vy=7]
raw.set([4, 5, 6, 7], STRIDE);

// Particle 2: [x=8, y=9, vx=10, vy=11]
raw.set([8, 9, 10, 11], 2 * STRIDE);

const particle1X = raw[STRIDE * 1 + 0];   // 4
const particle1Vy = raw[STRIDE * 1 + 3];  // 7
```

Data in `Float32Array` consists of contiguous 32-bit IEEE 754 floating-point elements. One record has four elements, so stride is **4 elements = 16 bytes**.

Compared to an object array, we now have a **more predictable** layout:

```text
float index:  0  1  2  3  |  4  5  6  7  |  8  9 10 11
meaning:      x0 y0 vx0 vy0 | x1 y1 vx1 vy1 | x2 y2 vx2 vy2
```

Still, `Float32Array` has a wrapper object and an `ArrayBuffer`; the 16-byte/particle model describes the **payload inside the buffer**, not total process memory.

### 10.3. Accessing Each Field in an Interleaved Buffer

```typescript
function integrateAoS(
  data: Float32Array,
  dt: number
): void {
  if (
    data.length % 4 !== 0 ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Invalid data");
  }

  for (let base = 0; base < data.length; base += 4) {
    const x = data[base + 0];
    const y = data[base + 1];
    const vx = data[base + 2];
    const vy = data[base + 3];

    data[base + 0] = x + vx * dt;
    data[base + 1] = y + vy * dt;
  }
}

const example = new Float32Array([
  0, 0, 2, -1,
  5, 3, 0.5, 1,
]);

integrateAoS(example, 0.5);
console.log(Array.from(example));
// [1, -0.5, 2, -1, 5.25, 3.5, 0.5, 1]
```

The function intentionally updates **in place**. It should only be called when the caller owns the buffer or uses proper synchronization. `Readonly<Float32Array>` in TypeScript **does not make buffer elements immutable at runtime**.

The function checks length and `dt`, while assuming input values have already been validated as finite numbers within an acceptable range. With large datasets or extreme values, arithmetic can overflow float32 range or round; production code must add arithmetic bounds if this is critical data.

## 11. Encapsulating AoS into a Type with Clear Ownership

A numeric buffer can be passed to many functions and mutated unexpectedly. We can create a small class to **keep write authority internal**, returning only value copies when callers read.

This example illustrates an **append-only** container that does not manage entity IDs, deletion, or persistence.

```typescript
type ParticleValue = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

class OwnedParticleAoS {
  private readonly buffer: Float32Array;
  private used = 0;

  constructor(capacity: number) {
    if (
      !Number.isSafeInteger(capacity) ||
      capacity < 0 ||
      capacity > 1_000_000
    ) {
      throw new RangeError("Invalid capacity");
    }

    this.buffer = new Float32Array(capacity * 4);
  }

  get length(): number {
    return this.used;
  }

  append(p: ParticleValue): number {
    const values = [p.x, p.y, p.vx, p.vy];

    if (!values.every(Number.isFinite)) {
      throw new RangeError("Particle must contain finite numbers");
    }
    if (this.used >= this.buffer.length / 4) {
      throw new RangeError("Insufficient capacity");
    }

    const index = this.used;
    const base = index * 4;
    for (let i = 0; i < 4; i++) {
      this.buffer[base + i] = values[i];
    }
    this.used++;
    return index;
  }

  read(index: number): ParticleValue {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= this.used
    ) {
      throw new RangeError("Invalid index");
    }

    const base = index * 4;

    // New object: does not return a reference to the internal buffer.
    return {
      x: this.buffer[base + 0],
      y: this.buffer[base + 1],
      vx: this.buffer[base + 2],
      vy: this.buffer[base + 3],
    };
  }

  integrate(dt: number): void {
    if (!Number.isFinite(dt)) {
      throw new RangeError("dt must be finite");
    }

    for (let i = 0; i < this.used; i++) {
      const base = i * 4;

      const nextX =
        this.buffer[base] + this.buffer[base + 2] * dt;
      const nextY =
        this.buffer[base + 1] + this.buffer[base + 3] * dt;

      const x32 = Math.fround(nextX);
      const y32 = Math.fround(nextY);

      if (!Number.isFinite(x32) || !Number.isFinite(y32)) {
        throw new RangeError("Result exceeds float32 range");
      }

      this.buffer[base] = x32;
      this.buffer[base + 1] = y32;
    }
  }

  snapshot(): readonly ParticleValue[] {
    const result: ParticleValue[] = [];

    for (let i = 0; i < this.used; i++) {
      result.push(Object.freeze(this.read(i)));
    }

    return Object.freeze(result);
  }
}

const owned = new OwnedParticleAoS(2);
owned.append({ x: 0, y: 0, vx: 2, vy: -1 });
owned.append({ x: 5, y: 3, vx: 0.5, vy: 1 });

owned.integrate(0.5);
console.log(owned.read(0)); // x=1, y=-0.5, vx=2, vy=-1
console.log(owned.snapshot().length); // 2
```

Main points:

- `buffer` is never returned directly to callers; numeric data is governed by the container's ownership.
- `append` writes four contiguous fields for a record.
- `read` creates a **new object**: modifying it does not modify the buffer.
- `snapshot` creates independent records and freezes them so they are safe to share with read-only consumers.
- `integrate` uses local in-buffer mutation, with no I/O and without allocating an object per element on every loop iteration.

**Important limitation:** `integrate` does not guarantee *all-or-nothing* atomicity if a particle near the end errors out. Earlier particles may already have been updated. If business transactions demand it or a snapshot must complete entirely before publishing, **compute into a separate workspace, validate all results, and then replace/publish once**. Do not equate "buffer managed by one owner" with "every update is automatically atomic."

### 11.1. Index in the Example Is Not a Business ID

`append` returns the particle's current position, not a durable ID. Because this class is append-only, positions remain valid when there is no deletion or sorting. If deletion, compaction, or sorting is added later, add identifiers and a lifecycle policy.

Never use a buffer index as an ID stored in a database or exposed through an API if records can move.

## 12. Converting Between AoS and SoA: Simple in Principle, Not Free

When two subsystems need different layouts, sometimes the best solution is **converting data at a boundary**: APIs or editors use objects, while compute loops use SoA. This adds conversion cost yet can lower total cost on the hot path.

Example of a logical object collection:

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type ParticleSoA = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function toSoA(
  rows: readonly Particle[]
): ParticleSoA {
  const n = rows.length;
  const x = new Float32Array(n);
  const y = new Float32Array(n);
  const vx = new Float32Array(n);
  const vy = new Float32Array(n);

  for (let i = 0; i < n; i++) {
    const p = rows[i];
    x[i] = p.x;
    y[i] = p.y;
    vx[i] = p.vx;
    vy[i] = p.vy;
  }

  return { x, y, vx, vy };
}

function toRows(
  columns: ParticleSoA
): Particle[] {
  const n = columns.x.length;

  if (
    columns.y.length !== n ||
    columns.vx.length !== n ||
    columns.vy.length !== n
  ) {
    throw new Error("Mismatched column lengths");
  }

  const result: Particle[] = [];
  for (let i = 0; i < n; i++) {
    result.push({
      x: columns.x[i],
      y: columns.y[i],
      vx: columns.vx[i],
      vy: columns.vy[i],
    });
  }
  return result;
}
```

The code uses `Float32Array`, so numbers may be **rounded to float32** during conversion. It does not mean every input `number` stays bit-for-bit identical; verify domain bounds and error policies.

Conversion complexity in each direction is \(O(N)\) time and allocates new data proportional to \(N\). If you run only one tiny calculation, conversion cost may outweigh the benefit. If you run hundreds of columnar calculations over the same set of particles, the initial conversion cost can pay for itself.

### 12.1. Principles for Placing Conversion Boundaries

- **Convert once, use many times** for large compute phases when possible.
- Do not convert AoS ↔ SoA inside every small loop.
- Do not let both copies be mutated independently while assuming they stay in sync.
- Identify the *source of truth* and when derived copies must be refreshed.
- When changing the entity list, update all columns and ID mappings together.

**Layout optimization is usually an internal choice.** Do not force API clients to exchange data in a CPU-optimized byte layout if consumers need a differently structured contract.

## 13. AoSoA: Combining Per-Record and Per-Column Processing

**Array of Structures of Arrays (AoSoA)** splits records into small blocks. Inside each block, elements of the same field are stored contiguously; blocks sit adjacent to one another.

Suppose one block holds four particles:

```text
AoS:
[x0 y0 vx0 vy0] [x1 y1 vx1 vy1] [x2 y2 vx2 vy2] [x3 y3 vx3 vy3]

SoA:
[x0 x1 x2 x3 ...]
[y0 y1 y2 y3 ...]
[vx0 vx1 vx2 vx3 ...]
[vy0 vy1 vy2 vy3 ...]

AoSoA, a block of 4 particles:
[x0 x1 x2 x3] [y0 y1 y2 y3] [vx0 vx1 vx2 vx3] [vy0 vy1 vy2 vy3]
                    followed by the next block of 4 particles
```

AoSoA can:

- Increase contiguity for **one field across a few elements** in a block.
- Allow a block to hold all fields needed for a few elements.
- Create natural boundaries aligned with batches or SIMD widths.
- Keep the working set per block relatively controllable.

However, AoSoA also adds index-mapping arithmetic. If block size is \(B\) and each record has \(F\) fields, the position of element \(i\), field \(f\), can be computed as:

\[
b=\left\lfloor\frac{i}{B}\right\rfloor,\qquad
r=i\bmod B
\]

\[
\operatorname{index}(i,f)=b(BF)+fB+r
\]

This assumes full blocks stored sequentially. The last block may be partially full, requiring **padding or remainder handling**. Choosing \(B\) must be based on measurements and algorithm requirements; setting \(B\) to nominal SIMD width is not automatically optimal.

### 13.1. Is AoSoA Always Faster Than Both AoS and SoA?

No. It can help some operations while making code more complex, raising per-ID lookup cost, and introducing padding in the last block. If the workload only scans one field across the entire dataset, pure SoA may be better. If processing full records individually, pure AoS may be fast enough and simpler.

**AoSoA is an option to benchmark**, not a formula replacing every other layout.

## 14. SIMD: AoS May Require Separating Fields from Records

**SIMD (Single Instruction, Multiple Data)** allows one instruction to process multiple data elements simultaneously, when supported by compiler/runtime and ISA.

Suppose you want to add 8 `x` values of 8 particles:

- **SoA:** `x0, x1, ..., x7` lie contiguously, convenient for loading a homogeneous data vector.
- **AoS:** `x0`, `x1`, ... are separated by the full record stride; may need gather, shuffle, or load/deinterleave operations depending on CPU, compiler, and algorithm.
- **AoSoA:** `x` values of one block sit together, potentially matching a vector group.

However, do not state "AoS cannot use SIMD." Compilers can vectorize AoS in many situations, especially with regular access, small structs, no tricky aliasing, or efficient data-shuffling capabilities. Some architectures support gather/scatter and vector instructions for non-contiguous data.

Similarly, having `Float32Array` or SoA **does not mean JavaScript automatically uses SIMD instructions**. Rely on profiling, compiler/JIT behavior, or suitable vector APIs/libraries.

### 14.1. Obstacles Beyond Layout

Even with SoA, vectorization can be hindered by:

- Loop-carried dependencies, especially writing to a location read on the next iteration.
- Different business branches per element.
- Aliasing preventing the compiler from proving two arrays are independent.
- Small datasets or overly fragmented batches.
- Strict floating-point precision requirements or non-reorderable summation.
- Saturated memory bandwidth where increasing ops per instruction yields little gain.

AoS/SoA/AoSoA is only one piece of the overall optimization decision.

## 15. IDs, Sorting, and Deletion: AoS Position Is Not Identity

An AoS array makes `particles[i]` simple. Yet **`i` is the current position**, not necessarily a stable identifier of a particle or order.

Suppose:

```text
index 0 → entity E-10
index 1 → entity E-20
index 2 → entity E-30
```

Delete the entity at index 1 using **swap-and-pop**:

```text
Before:
  [E-10, E-20, E-30]

Move E-30 into position 1 and drop the last element:
  [E-10, E-30]
```

Entity `E-30` is still the same entity, but its index changed from 2 to 1. A system storing `index = 2` as an ID will point to the wrong item or go out of bounds.

### 15.1. A Safer Representation

Separate two concepts:

```text
Entity ID / handle: E-30
Dense position:     1

mapping[E-30] = 1
particles[1]  = data of E-30
```

When deleting or sorting, update the ID → position mapping. If internal IDs can be reused, use **generation/version** inside handles to detect stale references.

### 15.2. Never Use a Memory Address as a Persistent ID

A pointer to `Particle` in `std::vector` can become invalid after the vector grows capacity. Even if the current address stays stable, it has no meaning when serialized across networks, processes, restarts, or other allocators.

In data APIs, business IDs like `orderId` need their own **scope and lifecycle** contract, never relying on AoS offsets.

## 16. AoS in ECS: Component Group Access and Archetype Choices

In **Entity–Component–System (ECS)**, not every entity has the same set of components. Some entities have `Position`, `Velocity`, `Health`; others have only `Position`.

Storing all attributes of every entity in one giant struct can waste memory on nonexistent components and force many branch checks every frame. Yet that **does not mean AoS is useless in ECS**.

There are at least three ways to combine them:

1. **AoS per archetype/chunk:** entities with the same component set are grouped together; fields used together can be packed as records.
2. **SoA per component within a chunk:** entities share an archetype while each component column sits contiguously; suits systems scanning a few components.
3. **Hybrid layout:** hot components packed into a small AoS, while rarely used data lives outside or in SoA.

A `MovementSystem` using `Position + Velocity` may suit a four-float AoS `x,y,vx,vy` if most calculations need all four. Yet a `RenderSystem` reading only `x,y` might have to load unused velocities if all are inside the same struct.

### 16.1. Do Not Join Two AoS Arrays by Index When Entities Differ

```text
Position records:
index 0 → E-1
index 1 → E-2
index 2 → E-5

Velocity records:
index 0 → E-2
index 1 → E-5
```

`Position[0]` and `Velocity[0]` **do not belong to the same entity**. To join them, use IDs or a shared archetype/chunk contract guaranteeing corresponding rows belong to the same entity.

AoS solves **how fields are grouped inside a record**; it does not solve **how component sets are joined**.

## 17. Hot and Cold Fields: Avoiding Oversized Records

A domain record might contain:

```text
Entity:
  positionX, positionY, velocityX, velocityY
  displayName, description, icon, metadata
  lastAuditTime, debugFlags, history, ...
```

If the physics loop only needs the first four numbers, placing all descriptive info and metadata inside each element can make the stride huge.

One strategy is **hot/cold splitting**:

```text
Hot AoS (used every frame):
  [x y vx vy] [x y vx vy] ...

Cold data (rarely read):
  entityId → name, description, audit, ...
```

We keep **AoS for the hot field group** while moving cold fields elsewhere. That way, a physics scan does not step past unrelated bytes.

### 17.1. When to Inline Fields vs. Use References?

Placing a field directly in the struct can increase stride yet improve local access if that field is commonly used with the record. Placing large data elsewhere shrinks the hot struct, yet if accessed frequently, you pay an indirection cost.

Example:

```cpp
struct HotParticle {
    float x, y, vx, vy;
    std::uint32_t metadataId;
};

// Cold data is managed elsewhere by metadataId.
```

This struct does not guarantee `sizeof(HotParticle) == 20`: it still depends on alignment and padding. Check `sizeof`, `alignof`, layout, and actual access patterns.

**Decisive question:** is the cold data accessed inside the hot loop itself? If yes, splitting it out can cause pointer chasing and slow things down. If rarely read, splitting is often worth considering.

## 18. Parallel Processing: Partitioning AoS and False Sharing

With a contiguous AoS array, index ranges can be split across multiple workers:

```text
Worker 0: records [0, 1000)
Worker 1: records [1000, 2000)
Worker 2: records [2000, 3000)
```

The goal is for each worker to **write only to records in its owned range**. Yet a hardware risk remains: **false sharing**.

### 18.1. Two Different Records Can Share a Cache Line

If each `Particle` is 16 bytes and a cache line is 64 bytes:

```text
One line:
+-----------+-----------+-----------+-----------+
| Particle0 | Particle1 | Particle2 | Particle3 |
+-----------+-----------+-----------+-----------+

Worker A writes Particle1
Worker B writes Particle2
```

Both workers write different records, so there is not necessarily a data race on the same variable, yet they may contend for **write ownership of the same cache line**. Coherence traffic can degrade performance.

In parallel programs, separate two issues:

- **Correctness / data race:** do workers mutate the same data cell or have unsynchronized dependencies?
- **False sharing:** workers mutate different cells in the same coherence unit, causing performance cost.

Fixing data races with proper ownership/synchronization **does not automatically eliminate false sharing**.

### 18.2. Aligning Ranges to Boundaries and Partitioning Work

If data starts line-aligned and records are 16 bytes, each line holds 4 records. Partitioning at multiples of 4 records can reduce the chance of two workers writing the same line at boundaries.

However, if the base address is not 64-byte aligned, a 4-record split may not match cache-line boundaries. Also, hot fields in AoS may have different strides or actual cache lines may not be 64 bytes.

Strategies to measure:

- Split into **sufficiently large chunks**, reducing boundary points between workers.
- Give each worker exclusive write rights during the processing phase.
- Use per-worker private buffers and merge/commit in phases.
- Align/pad when false sharing's impact is proven significant.
- Avoid letting multiple threads frequently write to the same cache line.

Padding each record to 64 bytes can remove some false sharing, but expands a four-float particle's payload from 16 to 64 bytes. That is a **huge trade-off in locality and RAM**; usually try line-aware chunking before padding every record.

### 18.3. Concurrency Safety Does Not Come from AoS

AoS, SoA, and AoSoA do not provide synchronization on their own. If one worker adds/deletes records while another scans the vector, reallocation or reordering can invalidate data or iterators.

A clear model:

```mermaid
flowchart LR
    A["Pre-phase snapshot / entity list"] --> B["Split chunks + assign write ownership"]
    B --> C["Workers process private ranges"]
    C --> D["Synchronization point"]
    D --> E["Apply add/remove, compact, or publish results"]
```

If a module boundary publishes immutable snapshots, multiple readers can read while a private workspace updates and publishes a new version. This allows efficient internal mutation while maintaining a stable external contract.

## 19. In-RAM Binary Layout Is Not a File or API Contract

A common mistake is treating C++ `struct Particle` layout as a fixed wire protocol:

```cpp
// Do not treat this as a portable wire format:
file.write(
    reinterpret_cast<const char*>(&particle),
    sizeof(particle)
);
```

This may work in tightly controlled scenarios, yet **does not guarantee portability** across compilers, ABIs, architectures, or schema versions. Factors to consider:

- Numeric type sizes, endianness, and floating-point representations.
- Inter-field padding and trailing struct padding.
- Schema versions and new fields.
- Pointers/references if the struct contains non-directly-serializable members.
- Integrity, size, and bounds checks when reading untrusted input.

### 19.1. Serialization Should Be a Transformation with Its Own Contract

At an API boundary, a particle may be emitted as JSON:

```json
{
  "x": 1.5,
  "y": 2.25,
  "velocity": {
    "x": 0.1,
    "y": -0.4
  }
}
```

This is an interchange shape **designed for consumers**, not forced to mirror the 16 binary bytes inside AoS.

If a binary protocol is needed, specify:

- Field order.
- Numeric sizes and formats.
- Byte order.
- Alignment/padding rules if any.
- Schema version and evolution rules.
- Record count determination and length limits.
- Validation before bringing bytes into the domain model.

JavaScript's `DataView` can read/write `float32` at byte offsets with an explicitly chosen endianness:

```typescript
const bytes = new ArrayBuffer(16);
const view = new DataView(bytes);

// littleEndian = true is the choice of this illustrative format.
view.setFloat32(0, 1.5, true);
view.setFloat32(4, 2.25, true);
view.setFloat32(8, 0.1, true);
view.setFloat32(12, -0.4, true);

const x = view.getFloat32(0, true);
console.log(x); // 1.5
```

This illustrates serializing a 16-byte record, not a complete production protocol. Real data APIs also need version management and input constraints.

## 20. Cost Model: When Can the Difference Become Significant?

Consider three tasks on one million records of four `float32`s:

| Task | Data Bytes Actually Needed per Record | 16 B/record AoS: Loaded by Layout | SoA: Columns Needed |
| --- | ---: | --- | --- |
| Sum `x` | 4 bytes | May scan nearly 16 MB of AoS payload | About 4 MB of `x` column |
| Plot `x,y` points | 8 bytes | May scan nearly 16 MB of AoS payload | About 8 MB of `x,y` columns |
| Update `x,y` by `vx,vy` | 16 bytes | Uses fields within 16 MB AoS | Reads/writes across four columns totaling 16 MB payload |

These numbers model **data residing in the touched lines**, not directly measured DRAM traffic. Writes can generate extra traffic via write-back, write-allocate, or coherence; cache hits and reuse can change total traffic at each level.

### 20.1. Which Problems Can AoS Be Faster On?

When every record requires reading many fields together, the struct is small, and hot fields sit next to each other, AoS can:

- Reduce the number of regions/columns to manage.
- Allow finishing work on one record before moving to the next.
- Avoid column-joining or index-lookup operations.
- Limit conversions between representations.
- Simplify code and per-record invariants.

AoS can also be good for small element counts where all approaches fit in cache and complex code costs outweigh optimization gains.

### 20.2. Which Problems Can SoA Be Faster On?

When hot computations use one or a few fields on a large dataset, SoA can:

- Raise the fraction of used bytes per cache line.
- Avoid loading cold fields.
- Produce sequential load streams for compiler/hardware prefetching.
- Facilitate SIMD across many homogeneous values.

Yet if every frame must convert SoA back to AoS for other work, or join multiple ID sets in different orders, conversion and lookup costs can erode gains.

### 20.3. Time Complexity Does Not Replace a Byte Model

Both scans are \(O(N)\), yet constant factors and access patterns differ. To reason about performance, also include:

- Size and stride of a record.
- Number of hot fields and how they are distributed.
- Working set and cache capacity to retain lines.
- Sequentiality, branches, indirection, and memory-level parallelism.
- Bytes written and coherence policies.
- Layout conversion, allocation, and lifecycle management time.

A calculation reading 4 bytes while stepping across 16 bytes/record may be bandwidth-bound; another following long pointer chains may be **latency-bound**. Never use a single model for every case.

## 21. Benchmarking AoS/SoA: Comparing the Same Work

To compare layouts, keep **the same data and the same operations**. For instance, to sum `x` coordinates across all particles, build two typed-array representations with identical `x` values.

```typescript
const N = 200_000;

// AoS interleaved: [x, y, vx, vy] for each particle.
const aos = new Float32Array(N * 4);

// SoA: create only the x column to illustrate scanning x.
const soaX = new Float32Array(N);

for (let i = 0; i < N; i++) {
  const x = i % 100;
  aos[i * 4 + 0] = x;
  aos[i * 4 + 1] = i % 7;
  aos[i * 4 + 2] = 1;
  aos[i * 4 + 3] = -1;
  soaX[i] = x;
}

function sumXAoS(): number {
  let sum = 0;
  for (let i = 0; i < N; i++) {
    sum += aos[i * 4 + 0];
  }
  return sum;
}

function sumXSoA(): number {
  let sum = 0;
  for (let i = 0; i < N; i++) {
    sum += soaX[i];
  }
  return sum;
}

console.log(sumXAoS() === sumXSoA()); // true for small integer data
```

Here both functions perform the same number of additions in the same sequence of `x` values. This compares **access patterns**. However, SoA stores only the `x` column in the example while AoS stores all four columns. In a full SoA system, other columns still exist in storage, though an `x`-scan benchmark only touches the `x` column.

### 21.1. Multi-Run Timing

```typescript
function measure(
  label: string,
  fn: () => number,
  repetitions: number
): void {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions < 1
  ) {
    throw new Error("Invalid repetitions");
  }

  // Rough warm-up, not enough to replace a rigorous benchmark.
  let checksum = fn();
  checksum += fn();

  const start = performance.now();
  for (let i = 0; i < repetitions; i++) {
    checksum += fn();
  }
  const elapsed = performance.now() - start;

  console.log({
    label,
    milliseconds: elapsed,
    checksum,
  });
}

measure("AoS: sum x", sumXAoS, 30);
measure("SoA: sum x", sumXSoA, 30);
```

This snippet uses `performance.now()` in environments supporting it. Results are **observed timings on a specific environment**, not proof that AoS is always slow or SoA is always fast.

### 21.2. Benchmark Pitfalls

- **Warm-up/JIT:** JavaScript engines can re-optimize code during execution; a few warm-up runs do not guarantee stability.
- **Hot/cold cache:** running AoS first can alter cache state for SoA; alternate order and gather multiple samples.
- **Mismatched workload:** comparing updating all four fields against reading only `x` is unfair.
- **Different data types:** `Particle[]` and `Float32Array` differ in more than layout; isolate representation vs. algorithm effects.
- **Conversion cost:** if the real system must convert AoS to SoA every run, include that time in the benchmark.
- **Compiler dead-code elimination:** results must be used/checked so the runtime does not skip the loop.
- **Synthetic access pattern:** real data may be filtered, looked up randomly by ID, or partially updated, unlike sequential scans.
- **Float rounding:** changing addition order can alter results; verify tolerance criteria or use suitable data.
- **Resources:** monitor GC, peak memory, bandwidth, thread count, and background tasks.

### 21.3. Designing a More Complete Benchmark Suite

| Scenario | Task | What to Learn |
| --- | --- | --- |
| A | Read `x` of all particles | Does SoA cut single-column scan cost? |
| B | Update `x,y` using `vx,vy` | How do AoS and SoA compare when all fields are hot? |
| C | Random access 1% of particles by ID | Does lookup/index dominate layout? |
| D | Continuous add/remove and compaction | Cost of managing columns, records, and IDs |
| E | Convert DTO objects ↔ compute layout | Conversion cost vs. hot compute |
| F | Parallel chunk processing | Is there false sharing or load imbalance? |
| G | Scale \(N\) from small to larger-than-cache | Transition point from cache-bound to memory-bound |

A good benchmark must **verify result correctness** before comparing timings.

## 22. Testing Invariants When Using AoS

An optimized layout with bad ID mapping, wrong-particle updates, or lost values is not a useful optimization.

### 22.1. Testing Field Order and Stride

With interleaved `Float32Array`:

```typescript
const data = new Float32Array([
  1, 2, 3, 4,
  5, 6, 7, 8,
]);

const getParticle = (index: number) => {
  const base = index * 4;
  return {
    x: data[base],
    y: data[base + 1],
    vx: data[base + 2],
    vy: data[base + 3],
  };
};

console.log(getParticle(0));
// { x: 1, y: 2, vx: 3, vy: 4 }

console.log(getParticle(1));
// { x: 5, y: 6, vx: 7, vy: 8 }
```

Tests must catch wrong offsets, wrong strides, and mixing data from two records.

### 22.2. Testing Equivalent Results Between AoS and SoA

If both updates use the same `dt`, same rounding rules, and same per-particle operation order, results can be compared:

```typescript
function advanceSoA(
  x: Float32Array,
  y: Float32Array,
  vx: Float32Array,
  vy: Float32Array,
  dt: number
): void {
  const n = x.length;
  if (
    y.length !== n ||
    vx.length !== n ||
    vy.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Invalid data");
  }

  for (let i = 0; i < n; i++) {
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
  }
}

const row = new Float32Array([0, 1, 2, 3]);
const colX = new Float32Array([0]);
const colY = new Float32Array([1]);
const colVx = new Float32Array([2]);
const colVy = new Float32Array([3]);

integrateAoS(row, 0.5);
advanceSoA(colX, colY, colVx, colVy, 0.5);

console.assert(row[0] === colX[0]);
console.assert(row[1] === colY[0]);
```

This is a single-particle check for illustration, not a full test suite. With many particles and reduction sums, floating-point rules can cause differences when vectorized or reordered; define clear acceptance tolerances.

### 22.3. Testing Other Specific Invariants

- **Length:** AoS buffer element count must be divisible by fields per record, unless there is a contracted header/other structure.
- **Numeric domain:** each numeric field falls within accepted bounds, with no non-finite values outside policy.
- **IDs:** add/delete/sort neither drops nor duplicates IDs; ID → index maps update properly.
- **Column synchronization:** if converting to SoA, all columns have the same entity count and entity order.
- **Ownership:** published snapshots are not silently mutated when compute workspaces change.
- **Serialization:** bytes emitted across an API do not leak padding or internal data outside the schema.
- **Semantic preservation:** layout optimization does not alter business rules, numeric units, or calculation behavior.

## 23. Common Misconceptions

**"An object array in JavaScript is definitely a 16-byte contiguous AoS."** No. It is a logical record sequence; the engine may store objects and references differently from packed structs.

**"AoS is always faster than SoA because each object sits together."** No. AoS is often good when many fields of each record are used together; scanning a single field with a large stride can load unneeded data.

**"SoA is always faster than AoS because of SIMD."** No. SIMD also depends on the compiler, data dependencies, real layout, branches, and bandwidth. For tasks using all fields, AoS can fit well or be faster.

**"`sizeof(struct)` always equals the sum of field sizes."** No. Alignment and padding can make record stride larger.

**"Using `#pragma pack` is an automatic optimization."** No. Unaligned accesses and ABI compatibility must be evaluated.

**"With four `float32`s, every cache line always holds exactly four records."** Only under the 64-byte line model, 16-byte struct, favorable alignment, and absent other factors.

**"Switching to SoA definitely reduces total RAM fourfold."** No. If storing all four float32 fields, total payload can be identical; the gain is usually reducing bytes read for operations touching only a few columns.

**"An array index is an entity ID."** No. Sorting, deletion, compaction, and reallocation can change indexes or addresses.

**"An owned mutable buffer inside a class makes every update atomic."** No. Updating record-by-record and hitting an error mid-way leaves partial state. Use a workspace and explicit commit if all-or-nothing is required.

**"Two workers writing two different records definitely don't share a cache line."** No. Multiple records can sit on the same line, causing false sharing even without writing the same variable.

**"An in-RAM struct can be sent as raw bytes over the network."** Cannot be assumed. Padding, endianness, schema version, and security contracts may not match.

**"A benchmark just needs one run and a glance at elapsed time."** No. You must check results, working set size, JIT/warm-up, noise, and real layout/conversion costs.

## 24. Checklist When Choosing AoS

| Question Group | What to Confirm |
| --- | --- |
| **Access pattern** | Do hot tasks usually use all fields of one record or one field of all records? |
| **Physical layout** | Is AoS a real packed struct/vector or just a list of object references? |
| **Size** | What are actual `sizeof` and alignment? Is there heavy padding? |
| **Cache** | How many bytes per line are used? Is there a large working set and notable stride? |
| **Count** | How many records exist and do they fit in cache? |
| **Updates** | Are there append/delete/sort/compact? How are indexes or pointers affected? |
| **Identity** | Are entity IDs independent of array positions and do they use generations on slot reuse? |
| **Loops** | Is SIMD, batching, or joining multiple component sets needed? |
| **Concurrency** | Who holds write rights? Could data races, false sharing, or mid-read mutations occur? |
| **Data boundary** | Is data transformed to an API/DTO per its own contract or leaking internal layout? |
| **Precision** | Does using float32 round/overflow beyond domain constraints? |
| **Benchmark** | Does it compare equivalent work, matching results, and measure conversion/allocation costs? |

This checklist evaluates AoS in context, rather than forcing every small problem into byte-level optimization. With a few hundred records or rarely run tasks, readable and low-bug types can be far more valuable than a complex layout.

## 25. Practical Exercises

### Exercise 1: Calculate Stride and Offset

A data type is guaranteed to have exactly four `float32`s in order `x,y,vx,vy`, zero padding, 16-byte stride.

**Task:** Determine the offset of `vx` and the relative address of `x` for the 25th record (0-indexed).

**Hint:** `vx` is at offset 8 bytes; `x` of the 25th record is at offset `25 × 16 = 400` bytes from buffer start.

### Exercise 2: Cache Line Utilization

Assume a 64-byte cache line and 16-byte/record AoS, favorably aligned.

**Task:** Calculate useful-byte ratio if a step reads only `x`, if it reads `x,y`, and if it reads all four fields. Explain why these ratios are not the measured cache-hit rate.

**Hint:** 25%, 50%, and 100% respectively under the payload-byte model. Cache hit rate also depends on already-loaded data, access patterns, and cache levels.

### Exercise 3: Padding

A struct has `uint8_t active`, `double x`, `float vx`. On a hypothetical ABI, `double` is 8-byte aligned, `float` is 4-byte aligned, and struct max alignment is 8 bytes.

**Task:** Draw field offsets, compute size with `active` first vs. `double` first. Explain why `sizeof` must be checked on the real platform.

**Hint:** Initial layout may take 24 bytes; putting `double` first can drop to 16 bytes. Only conclude according to the given ABI assumptions.

### Exercise 4: Write a TypeScript Loop on Interleaved AoS

Given buffer:

```typescript
const data = new Float32Array([
  1, 2, 3, 4,
  5, 6, 7, 8,
  9, 10, 11, 12,
]);
```

**Task:** Write a function returning the sum of `x` across the three records without accidentally reading `vx` or `y`.

**Hint:** Loop `i = 0..2`, read `data[i * 4]`; result `1 + 5 + 9 = 15`.

### Exercise 5: Converting AoS to SoA

There are 100,000 `(x,y,vx,vy)` records. A pipeline computes statistics on `x` every frame, while full position updates happen only every 100 frames.

**Task:** Propose a layout, conversion points if needed, and benchmark metrics to measure.

**Hint:** A separate `x` column can help frequent stats, though synchronization cost with the remaining data must be weighed. Full SoA or a hybrid layout can be used if the workload proves beneficial.

### Exercise 6: Deleting a Record Without Losing IDs

Initial AoS holds `(E-1, E-2, E-3, E-4)`. Delete `E-2` via swap-and-pop.

**Task:** Write down the order after deletion and the entries to update in `ID → denseIndex`.

**Hint:** `E-4` moves into `E-2`'s old slot; `E-2` is removed from the map; `E-4` points to its new slot. Do not use `E-4`'s old index as a business ID.

### Exercise 7: False Sharing Between Records

Two workers update integers of different records, yet those records sit in the same cache line.

**Task:** Distinguish data race and false sharing. Propose two mitigation options to benchmark.

**Hint:** Partition write ranges into suitable chunks, or accumulate locally then merge. Padding is an option with RAM and locality trade-offs.

### Exercise 8: AoS and API Format

A `struct Customer` stores `customerId`, `displayName`, `riskScore`, and `internalFlags`. A client needs only ID and display name.

**Task:** Explain why raw struct bytes should not be sent; design the output DTO.

**Hint:** The DTO can be `{ customerId, displayName }`. Do not leak internal fields, padding, addresses, or runtime-dependent string formats.

### Exercise 9: Equivalence Testing Across Layout Changes

A position update in AoS and an SoA version are implemented separately.

**Task:** Design tests comparing outputs across datasets including edge cases and floating-point numbers. State when tolerance checks are needed instead of exact equality.

**Hint:** Check all IDs and every field; watch float32 rounding, operation order, overflow, and non-finite values per application policy.

### Exercise 10: Block-Based AoSoA

Choose block size 4, four fields per particle. Represent 10 particles.

**Task:** Draw the blocks, explain how the two particles in the last block are processed, and compute float slots allocated if every block always reserves space for 4 particles.

**Hint:** 3 blocks; each full block has 4 particles × 4 fields = 16 numbers; 48 float slots allocated while only 40 hold valid data. Need mask/count for the last block and avoid reading padding slots as real particles.

## 26. Key Takeaways

**Array of Structures (AoS) places each record's fields next to each other and arranges those records sequentially.** It is natural, cleanly expresses operations handling a whole entity, and can exploit locality well when hot fields are used together.

However, correctness and performance depend on concrete details:

- **Types and ABI:** record stride is affected by field sizes, alignment, and padding; do not just sum logical field sizes.
- **Language/runtime:** `std::vector<Particle>` provides contiguous record layout, whereas JavaScript `Particle[]` does not guarantee objects are packed like 16-byte structs.
- **Cache locality:** with AoS, scanning one field can load other unused fields; SoA or AoSoA may better suit column-oriented tasks.
- **SIMD and batching:** layout affects how data is fetched for vector ops, yet does not alone decide whether the compiler vectorizes.
- **Identity and ownership:** array position is not a durable ID; deletion, sorting, compaction, and parallel processing must preserve mappings and write rights.
- **API boundaries:** internal layout should not serve as a data-transfer contract; use serializers with defined schemas, numeric types, and access rights.
- **Measurement:** only measurements on real workloads, with identical semantics and correctness tests, prove whether AoS, SoA, or AoSoA is the better choice.

The spirit of **DATA_ORIENTED_PROGRAMMING** is not replacing every object with numeric arrays, but **clarifying the data exchanged and processed, choosing layouts matching access patterns, keeping mutable regions under clear ownership, and verifying with measurements**. AoS is a strong option when each entity's fields are used together — and worth reconsidering when most work shifts to per-column scans.
