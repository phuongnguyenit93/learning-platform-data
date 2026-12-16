# Moving from Per-Object Processing to Dataset Processing

## Learning Objectives

After this lesson, you can:

- Identify program segments that are **processing per object** with many small operations, repeated orchestration overhead, or unsuitable data access patterns.
- Shift from an "each object updates itself" mindset to "a transformation over a dataset" while preserving business rules.
- Distinguish between **changing the API call unit**, **changing data representation**, and **changing the algorithm**.
- Design data using AoS, SoA, or chunks to account for memory locality, batch processing, and SIMD.
- Establish contracts for IDs, ordering, mutation ownership, errors, retries, and consistency when processing sets.
- Measure transformation effectiveness via end-to-end time, throughput, memory, and latency rather than looking solely at function call counts.

This lesson belongs to the **Batch Processing** chapter of **DATA_ORIENTED_PROGRAMMING**. Data-oriented programming focuses on expressing explicit contracts, reducing hard-to-control mutable state, and separating processing from the data model. Moving to dataset processing is one way to apply that mindset, while also creating opportunities to arrange memory for caches, ECS, SIMD, and batching.

## 1. The Problem: One Million Entities Updated Together

Suppose a simulation system has millions of entities. Each entity has a position, velocity, identifier, and display name. A straightforward design lets each entity update itself:

~~~python
class Particle:
    def __init__(self, particle_id, x, y, vx, vy, name):
        self.particle_id = particle_id
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.name = name

    def advance(self, delta_time):
        self.x += self.vx * delta_time
        self.y += self.vy * delta_time

particles = [
    Particle("P-01", 1.0, 2.0, 0.5, -0.5, "Alpha"),
    Particle("P-02", 4.0, 3.0, 1.0,  0.0, "Beta"),
]

for particle in particles:
    particle.advance(0.25)
~~~

The design above is **not wrong**. For a few dozen objects, it is clear, easy to test, and appropriate. But when updating millions of positions every frame, ask these questions:

1. Does the motion calculation loop actually need the name or ID?
2. Are position and velocity located close together in memory?
3. Does each element require an expensive object allocation, lookup, or API call?
4. Is the same parameter being validated repeatedly millions of times?
5. Can a group of data be processed with the same transformation?

In Python, a list of objects holds references to objects and does not guarantee that all of their contents are contiguous in memory. In C++, a vector of records may already be contiguous; small methods may also be inlined by the compiler. Therefore, **never treat method call syntax as the cause of poor performance without measuring first**.

### 1.1. Difference in Perspective

~~~text
Per-object:

  Particle A -> advance() -> new A
  Particle B -> advance() -> new B
  Particle C -> advance() -> new C
  ...

Dataset-oriented:

  Input state set
            |
            v
   Transform entire set
            |
            v
  Output state set or published revision
~~~

When writing a transformation at the set level, the program can organize loops, data, buffers, batching, and parallelization independently of each object's definition.

**Key takeaway:** a function that accepts a list is not automatically fast. It might still allocate a temporary object per element or chase scattered pointers. We must consider **the contract, the data, and the execution strategy** together.

## 2. Three Changes That Can Be Made Independently

| What changes | Before | After | Potential benefit |
|---|---|---|---|
| **API unit** | Process one record at a time | Process a set or batch | Reduces request, setup, and orchestration overhead |
| **Data representation** | Individual objects or wide records | Arrays, columns, chunks | Increases locality, reduces loading unused fields |
| **Algorithm** | Many scattered operations | Single pass, grouping, and reduce | Eliminates redundant work, reuses data |

For example, switching from 50,000 **updateOne** requests to 100 **updateMany** requests does not require converting objects to SoA. Conversely, a loop over SoA may still run sequentially without using multiple cores.

Separating these changes makes testing and benchmarking easier. The team knows which part of the gain comes from reducing round-trips, changing layout, or changing the algorithm.

## 3. Step 1: Separate Processing Rules from the Object

For motion, the formula is:

\[
x' = x + v_x \Delta t,\qquad
y' = y + v_y \Delta t.
\]

The contract must specify:

- Each element has a stable identifier.
- Velocity does not change after one step if the business logic only updates position.
- Element count is preserved, unless the function explicitly declares filtering.
- The order of IDs and states is preserved unless another sorting rule applies.
- Inactive entities are left unchanged or skipped per the contract.
- The time step must be valid, such as finite and non-negative.
- If multiple readers access the data, define when the new state is published.

### 3.1. An Easily Testable Transformation

~~~python
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class ParticleState:
    particle_id: str
    x: float
    y: float
    vx: float
    vy: float

def move_one(particle: ParticleState, delta_time: float) -> ParticleState:
    if not isfinite(delta_time) or delta_time < 0:
        raise ValueError("delta_time must be finite and non-negative")
    return ParticleState(
        particle_id=particle.particle_id,
        x=particle.x + particle.vx * delta_time,
        y=particle.y + particle.vy * delta_time,
        vx=particle.vx,
        vy=particle.vy,
    )
~~~

**ParticleState** is a record that disallows field reassignment per the dataclass API, and **move_one** returns a new state instead of mutating the source object. That enables exact comparison between input and output. In the example, the fields contain strings and numbers, with no mutable nested objects.

### 3.2. Writing a Set-Processing API with the Same Semantics

~~~python
def move_all(
    particles: tuple[ParticleState, ...],
    delta_time: float,
) -> tuple[ParticleState, ...]:
    return tuple(move_one(p, delta_time) for p in particles)

source = (
    ParticleState("P-01", 1.0, 2.0, 0.5, -0.5),
    ParticleState("P-02", 4.0, 3.0, 1.0,  0.0),
)
updated = move_all(source, 0.25)

assert source[0].x == 1.0
assert updated[0].x == 1.125
assert updated[0].y == 1.875
~~~

This is a step forward in **contract clarity and reasonability**, not a guarantee of speed. The function still constructs a result record per element and still calls the single-record handler.

### 3.3. Validating Shared Parameters Once

If **delta_time** is the same for the entire set, validating it on every call is redundant:

~~~python
def move_all_checked(particles, delta_time):
    if not isfinite(delta_time) or delta_time < 0:
        raise ValueError("Invalid delta_time")

    return tuple(
        ParticleState(
            p.particle_id,
            p.x + p.vx * delta_time,
            p.y + p.vy * delta_time,
            p.vx,
            p.vy,
        )
        for p in particles
    )
~~~

Moving **shared-parameter** validation to the set boundary eliminates a repeated check. However, per-element data must still satisfy the contract: valid IDs, finite numbers, and business invariants. Never skip per-element checks just because shared inputs were validated.

## 4. Step 2: Look at the Most Heavily Processed Fields

In the initial object design, each Particle has a name and display metadata. MovementSystem does not need that information.

**Array of Structures (AoS)** represents data record by record:

~~~text
[id0 | x0 | y0 | vx0 | vy0 | name0]
[id1 | x1 | y1 | vx1 | vy1 | name1]
[id2 | x2 | y2 | vx2 | vy2 | name2]
...
~~~

**Structure of Arrays (SoA)** represents data by column:

~~~text
id[]       [id0 id1 id2 ...]
x[]        [x0  x1  x2  ...]
y[]        [y0  y1  y2  ...]
vx[]       [vx0 vx1 vx2 ...]
vy[]       [vy0 vy1 vy2 ...]
name[]     [n0  n1  n2  ...]
~~~

In SoA, a system that only uses position and velocity can avoid touching the **id** and **name** columns. Homogeneous numeric data stored contiguously by column can improve locality and enable SIMD.

### 4.1. A Column Representation in Python

~~~python
from array import array

x = array("d", [1.0, 4.0])
y = array("d", [2.0, 3.0])
vx = array("d", [0.5, 1.0])
vy = array("d", [-0.5, 0.0])

def move_columns(x, y, vx, vy, delta_time):
    n = len(x)
    if len(y) != n or len(vx) != n or len(vy) != n:
        raise ValueError("Columns must have the same length")
    if not isfinite(delta_time) or delta_time < 0:
        raise ValueError("Invalid delta_time")

    for i in range(n):
        x[i] += vx[i] * delta_time
        y[i] += vy[i] * delta_time

move_columns(x, y, vx, vy, 0.25)
assert x.tolist() == [1.125, 4.25]
assert y.tolist() == [1.875, 3.0]
~~~

**array("d")** in CPython stores contiguous C doubles using the platform representation, unlike a list holding references to Python float objects. Yet **the for loop is still executed by Python**: changing storage alone does not automatically turn the loop into SIMD.

For heavy compute needs, you can use C/C++, vector libraries like NumPy, or an appropriate runtime, and measure on realistic workloads.

### 4.2. Using Vector Operations Across Entire Arrays

An example when NumPy is available:

~~~python
import numpy as np

x = np.array([1.0, 4.0], dtype=np.float64)
vx = np.array([0.5, 1.0], dtype=np.float64)

x_next = x + vx * 0.25
assert np.allclose(x_next, [1.125, 4.25])
~~~

Here, the transformation is expressed over arrays rather than iterating over objects at the Python layer. The library can execute the processing in native code, using optimized loops or SIMD when conditions permit.

**x_next** is a new result while **x** is unmodified by this assignment. However, the expression may allocate temporary buffers depending on the implementation. If peak memory is a concern, consider fusing operations or using a dedicated destination buffer with explicit write ownership.

## 5. Step 3: Comparing AoS and SoA in C++

### 5.1. AoS Can Already Have a Contiguous Layout

~~~cpp
#include <cstdint>
#include <vector>

struct Particle {
    std::uint32_t id;
    float x, y, vx, vy;
    bool active;
};

void advance_objects(std::vector<Particle>& particles, float dt) {
    for (auto& p : particles) {
        if (!p.active) continue;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}
~~~

**std::vector<Particle>** already holds contiguous records. One cannot conclude that every AoS allocates a separate heap object per element. If most operations use all fields of each Particle, AoS can be convenient and fast enough.

### 5.2. SoA Separates Unused Fields from the Hot Path

~~~cpp
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <vector>

struct MotionData {
    std::vector<std::uint32_t> id;
    std::vector<float> x, y, vx, vy;
    std::vector<std::uint8_t> active;

    bool valid() const {
        const auto n = id.size();
        return x.size() == n && y.size() == n &&
               vx.size() == n && vy.size() == n &&
               active.size() == n;
    }
};

void advance_data(MotionData& d, float dt) {
    if (!d.valid()) {
        throw std::invalid_argument("Column size mismatch");
    }
    for (std::size_t i = 0; i < d.x.size(); ++i) {
        if (d.active[i] == 0) continue;
        d.x[i] += d.vx[i] * dt;
        d.y[i] += d.vy[i] * dt;
    }
}
~~~

The SoA version has these properties:

- **id[i]**, **x[i]**, **y[i]**, **vx[i]**, **vy[i]**, and **active[i]** must belong to the same entity.
- Columns must remain consistent in size upon insertion, deletion, or sorting.
- When only x/y/vx/vy are needed, the processing loop does not have to read the entire ID column.
- The active flag introduces a branch; if active-element distribution is irregular, vectorization effectiveness may drop.

When data undergoes structural changes, an API is needed to manage all columns consistently. Adding an element to x while forgetting vx can cause the program to read wrong data even though the compiler reports no type error.

### 5.3. Logical ID Is Not Array Index

SoA typically requires a stable **entity ID** and an **ID → current position** mapping. When removing or compacting arrays, indices of other entities can shift; stale indices must not be stored long-term as identifiers.

For reused slots, a **generational handle** can detect stale handles pointing to slots reassigned to new objects.

### 5.4. Floating-Point Arithmetic and Execution Order

Loop optimizations, SIMD, or fused multiply-add can alter floating-point rounding details. When bit-for-bit deterministic results are required, specify the arithmetic mode, operation order, and parallelization strategy rather than assuming all implementations behave identically.

## 6. Step 4: Splitting the Dataset into Chunks

For very large sets, you can split them into bounded blocks:

~~~text
Set of N elements
     |
     +--> Chunk 0:  [0, B)
     +--> Chunk 1:  [B, 2B)
     +--> Chunk 2:  [2B, 3B)
     ...
     +--> Last chunk: may contain fewer than B elements
~~~

If the chunk size is a positive B, the number of chunks is:

\[
K=\left\lceil\frac{N}{B}\right\rceil.
\]

A chunked loop in C++:

~~~cpp
#include <algorithm>

void advance_range(
    MotionData& d,
    std::size_t begin,
    std::size_t end,
    float dt
) {
    // Precondition: d.valid(), 0 <= begin <= end <= size.
    for (std::size_t i = begin; i < end; ++i) {
        if (d.active[i] == 0) continue;
        d.x[i] += d.vx[i] * dt;
        d.y[i] += d.vy[i] * dt;
    }
}

void advance_chunked(
    MotionData& d, float dt, std::size_t chunk_size
) {
    if (!d.valid() || chunk_size == 0) {
        throw std::invalid_argument("Invalid data or chunk_size");
    }
    const auto count = d.x.size();
    for (std::size_t begin = 0; begin < count;) {
        const auto length = std::min(chunk_size, count - begin);
        const auto end = begin + length;
        advance_range(d, begin, end, dt);
        begin = end;
    }
}
~~~

This is still **sequential** processing. Chunks create a clear unit for distributing work, measuring, bounding memory, or handing off to a worker pool when chunks are independent.

### 6.1. Chunk Too Large or Too Small?

**Large chunks** reduce setup and scheduling counts, but can exceed the cache working set, increasing latency, peak memory, or load-balancing difficulty.

**Small chunks** allow fine-grained load sharing and cancellation, but increase setup counts, scheduling overhead, and sometimes lose data reuse opportunities.

A good size depends on bytes read/written per element, processing time, cache, worker count, and data distribution. There is no single standard size for all systems.

### 6.2. Bounding by Element Count and Total Bytes

For nearly fixed-length records, bounding by element count may be clear enough. But if each record carries payloads ranging from a few bytes to megabytes, a 1,000-record batch can vary enormously in size.

Consider multiple simultaneous limits:

- Maximum element count.
- Maximum total bytes.
- Maximum batch accumulation wait time.
- Maximum processing or transaction duration.
- Downstream request, buffer, and quota limits.

## 7. Moving I/O Operations to Batch Processing

Sometimes the primary bottleneck is not CPU, but the **fixed cost per communication round-trip** with a database or external service.

### 7.1. Individual Processing

~~~text
for each enrollment:
    validate(enrollment)
    database.update_one(enrollment)
~~~

If each call triggers a request or transaction, hundreds of thousands of elements produce hundreds of thousands of setups, validations, network round-trips, and commits.

### 7.2. Batch Processing

~~~text
validated = validate_all(enrollments)
for each batch in partition(validated, limit=500):
    database.update_many(batch)
~~~

Batching can reduce round-trips, yet **it does not mean one request is automatically atomic**. Check the target service's contract:

- Does one invalid record fail the entire batch?
- Can valid records be committed before an error occurs?
- On timeout, how do you know which IDs succeeded?
- Does the API impose parameter-count, byte, or time limits?
- Must update ordering for the same key be preserved?

### 7.3. Cost Model

Suppose there are N elements, useful processing time t per element, setup cost c per call, and batch size B:

\[
T_{\mathrm{one}}\approx Nt+Nc,
\qquad
T_{\mathrm{batch}}\approx Nt+\left\lceil\frac{N}{B}\right\rceil c.
\]

If **N=10,000**, **c=2 ms**, and **B=500**:

- Individual processing: **10,000 × 2 ms = 20 seconds** fixed overhead.
- Batched: **20 × 2 ms = 40 ms** fixed overhead.

This is only an **illustrative model**. In real systems, batches also incur serialization, validation, server-side execution, locking, and error-handling time. User-perceived latency may rise if waiting to fill a batch.

## 8. Set-Transformation Mindset: Filter, Map, Group, and Aggregate

Dataset processing is not merely updating many records at once. It also expresses a clear transformation pipeline:

~~~text
Data source
     |
     +--> validate
     +--> filter
     +--> transform/map
     +--> group by key
     +--> reduce/aggregate
     +--> publish
~~~

For example, a learning or commerce platform needs to compute revenue by product code. Instead of asking each order line to mutate a global total, you can represent the data and aggregation function separately:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderLine:
    order_id: str
    sku: str
    quantity: int
    unit_price_vnd: int

def revenue_by_sku(lines: tuple[OrderLine, ...]) -> dict[str, int]:
    totals = {}
    for line in lines:
        if line.quantity <= 0 or line.unit_price_vnd < 0:
            raise ValueError("Invalid order line")
        totals[line.sku] = totals.get(line.sku, 0) + (
            line.quantity * line.unit_price_vnd
        )
    return totals

lines = (
    OrderLine("O-01", "KB-01", 2, 100_000),
    OrderLine("O-02", "MS-01", 1, 250_000),
    OrderLine("O-03", "KB-01", 3, 100_000),
)

assert revenue_by_sku(lines) == {
    "KB-01": 500_000,
    "MS-01": 250_000,
}
~~~

The function simply scans the data and returns an aggregated mapping. It does not need to know whether the data came from an API, file, or database, and it does not mutate the input set.

### 8.1. Aggregating Per Chunk and Merging

Totals per SKU can be computed within each chunk, then summed across results:

~~~python
def merge_totals(left, right):
    merged = dict(left)
    for sku, amount in right.items():
        merged[sku] = merged.get(sku, 0) + amount
    return merged
~~~

With integer currency units that stay within representation bounds, addition can be merged per chunk while preserving semantics. In systems using bounded integers, an overflow policy is required; with floating-point numbers, addition order can affect rounding error.

**Not every whole-set operation merges easily from local results.** Computing an exact median, checking ID uniqueness across chunks, or global ranking requires extra merge steps, indexes, or appropriate algorithms.

### 8.2. Distinguishing Execution Unit from Logical Scope

A **whole-set** revenue total can be executed across many chunks and a reduction step. Conversely, an independent per-row update can be grouped into batches to reduce I/O.

Therefore, state clearly:

- **Logical contract:** does the result depend on a single element, a key group, or the whole set?
- **Execution unit:** a call, a chunk, a worker, or a transaction?
- **Layout:** record, column, chunk, or index?

These are three distinct design axes.

## 9. Ownership, Immutability, and Publication Timing

Batch processing can involve multiple systems accessing one block of data. If one place mutates while another reads, readers may observe an incomplete state.

A sound workflow:

1. Receive and validate data against the contract.
2. Build or copy data into a **region owned by a single component**.
3. Transform by batch or chunk.
4. Check invariants such as equal column lengths and valid IDs.
5. Publish a complete revision to readers.
6. Reuse old buffers only when no readers still need them.

~~~text
Source revision R
        |
        v
  validate/build
        |
        v
  mutable work buffer -- transform batches --> completed buffer
                                                 |
                                                 v
                                         publish revision R+1
                                                 |
                                                 v
                                         readers see R+1
~~~

Data-Oriented Programming does not require every byte to be immutable at all times. **Controlled mutation within private ownership** is often reasonable, especially for large datasets. Immutability is a commitment about the state observable by readers; layout is how bytes are organized to fulfill that commitment.

### 9.1. A Snapshot Is Not a Live View

An unmodifiable view may prohibit mutation through the returned reference while still reflecting changes in the underlying list. When a reporting task needs state at a point in time, it must capture a consistent snapshot or read from a designated revision.

Copying a list structure is usually a **shallow copy**; if element objects remain mutable, a structural snapshot does not guarantee nested data immutability.

### 9.2. Avoid Copying the Entire Set After Every Element

Updating one element and cloning the whole set of N elements on every step can push total copy cost across N updates to **O(N²)**. Using a single-owner builder or buffer and capturing a snapshot **once at the publication boundary** is usually better when only the final result is needed.

If multiple versions must coexist, structural sharing or double buffering can be considered, but read/write cost and version lifecycle management must be measured.

## 10. Batch Failures, Transactions, and Safe Retries

When changing from per-object to batch APIs, the blast radius when failures occur also changes.

### 10.1. Partial Success

A batch can return per-element outcomes:

~~~json
{
  "batchId": "B-202",
  "results": [
    {"id": "E-01", "status": "ok"},
    {"id": "E-02", "status": "invalid", "reason": "missing-course"},
    {"id": "E-03", "status": "ok"}
  ]
}
~~~

Under a **partial success** policy, valid elements can succeed even if another element fails. The API must return enough information for the caller to know which items need retrying.

### 10.2. All-or-Nothing

If business rules require either the entire batch to be accepted or no changes at all, a transaction or equivalent mechanism is needed. An HTTP request containing multiple records is **not automatically** atomic.

Large transactions can also lengthen lock-holding times, increasing contention or latency. Transaction boundaries must come from **business invariants**, not merely from the desire to reduce request count.

### 10.3. Timeout Does Not Prove Non-Processing

When a client receives no response, the server may have already processed some elements. Retrying the entire batch risks creating duplicate side effects.

The contract should include:

- Operation IDs or **idempotency keys** per element when needed.
- Status queries by ID for reconciliation.
- Rules for handling duplicate submissions of the same request.
- Detailed results for partial success.
- Checkpoints or cursors if the job is very large.

These concerns are especially critical for payments, enrollments, notifications, and operations that mutate external data.

## 11. Ordering and Inter-Element Dependencies

Chunks cannot always be processed in an arbitrary order.

### 11.1. Independent Transformations

Position updates that only read velocity and write position for the same entity can be chunked independently, provided there is no shared write region causing data races and snapshot/concurrency contracts are upheld.

### 11.2. Key-Based Dependencies

Transactions modifying the balance of the same account usually depend on order; you can partition by account, preserving internal order while running independent accounts in parallel:

~~~text
Account A:  tx1 -> tx2 -> tx3
Account B:  tx4 -> tx5
Account C:  tx6 -> tx7 -> tx8
~~~

If there are transfer transactions between two accounts, cross-account constraints must also be resolved; simple key partitioning does not automatically guarantee atomicity.

### 11.3. Reduction and Floating-Point Error

For floating-point numbers, summing per chunk and merging partial sums can differ slightly from sequential addition because rounding order changes:

\[
(a+b)+c \neq a+(b+c)
\]

for certain value sets. If bit-for-bit reproducibility is required, specify the algorithm, reduction order, and arithmetic mode. For currency, use appropriate types and rounding policies.

## 12. ECS: One System Transforming a Set of Components

In **Entity-Component-System (ECS)**:

- **Entity:** typically an ID.
- **Component:** data groups such as Position and Velocity.
- **System:** processing over entities that possess the required components.

Instead of each entity looking up its own Position and Velocity to update itself, MovementSystem can iterate over chunks that already hold both components:

~~~text
Archetype Position + Velocity:

  Chunk 0:
    Position[]  P0 P1 P2 P3 ...
    Velocity[]  V0 V1 V2 V3 ...

  Chunk 1:
    Position[]  P4 P5 P6 P7 ...
    Velocity[]  V4 V5 V6 V7 ...

MovementSystem:
  for each matching chunk:
      update Position from Velocity
~~~

Potential benefits include eliminating repeated component lookups, improving locality, separating cold data from the hot path, and enabling work distribution by chunk.

Trade-offs:

- Adding or removing components can move an entity to a different chunk/archetype.
- The entity → position mapping must be kept updated.
- If a system accesses very sparse relationships, indices and indirection may dominate.
- Chunks are not automatically independent if the system holds shared state.

ECS implementations may use archetypes, sparse sets, or other layouts. Do not assume all ECS frameworks share identical performance or memory layouts.

## 13. SIMD, Cache, and Bandwidth Limits

A loop applying the same multiply/add across numeric elements with a suitable layout may be vectorized by the compiler or library using **SIMD (Single Instruction, Multiple Data)**.

However, speed also depends on **RAM bandwidth**, **cache misses**, **latency**, **branching**, and useful computation volume.

- **Compute-bound:** arithmetic execution capacity is the bottleneck; optimizing algorithms, instructions, and vectorization can help.
- **Bandwidth-bound:** total bytes transferred dominates; eliminating unused data loads and reusing data in cache may matter more than SIMD.
- **Latency-bound:** many dependent memory addresses, such as pointer chasing, force the CPU to wait on each read.

Batching and SoA can improve locality, but do not guarantee SIMD. Inspect compiler/profiler output when appropriate and measure on datasets larger than the cache.

### 13.1. Measure Layout Conversion Costs Too

If source data is a list of objects and every processing run must:

1. Convert objects to SoA.
2. Run the optimized loop.
3. Convert results back into objects.

the total cost may exceed processing directly on AoS. Benchmarking only the pre-prepared kernel misses conversion overhead.

### 13.2. Check Memory Allocation

A vectorized expression may allocate intermediate arrays. A large batch may consume large buffers, while creating overly tiny tasks increases scheduler overhead. Choose organization based on **total bytes allocated, data lifetime, and hot access paths**.

## 14. Step-by-Step Refactoring Workflow

### Step 1. Pick the Hot Path

Measure where time is concentrated: per-record requests, object access, CPU, RAM, allocations, GC, or I/O. Do not optimize a section representing a small fraction of total time.

### Step 2. Write Down the Correctness Contract

Define IDs, ordering, missing states, duplicates, transformations, arithmetic rules, and side effects. Prepare tests for edge cases.

### Step 3. Separate Processing from the Object

Express the transformation as a function taking data and returning a result or updating a clearly owned region. Avoid accessing global state absent from the contract.

### Step 4. Change the API Unit

Try switching **updateOne(record)** to **updateMany(records)** or **updateRange(dataset, begin, end)**. Check gains from reduced round-trips and orchestration before rewriting layouts.

### Step 5. Change Layout When Evidence Supports It

Try contiguous AoS, SoA, or chunks when the hot path uses only a subset of fields. Define the source of truth, IDs, and how indices are maintained on insertions/deletions.

### Step 6. Control Ownership

Specify who may mutate buffers, when new data is published, when readers stop needing old revisions, and when memory regions may be reused.

### Step 7. Design Failure and Retry Handling

Define transaction scopes, partial success, idempotency, and checkpoints. Ensure retry behavior does not alter data semantics.

### Step 8. Measure End-to-End

Compare total time, throughput, p95/p99, allocations, bandwidth, cache misses, layout conversion cost, error rates, and retry overhead. Keep the same dataset and business outcomes.

## 15. Common Misconceptions

### "Having a function that takes a list means it is data-oriented"

Not necessarily. The function may still call per-object methods over scattered layouts. A true batch needs a clear contract and should amortize overhead or exploit appropriate access patterns.

### "SoA is always faster than AoS"

False. Contiguous AoS already has good locality when an operation uses most fields of a record. SoA requires multiple columns and keeping them synchronized.

### "Bigger batches are always faster"

Large batches can increase peak memory, wait latency, transaction duration, and retry cost. Measure size across element count, bytes, and time.

### "SIMD means linear speedup equal to lane count"

No. Bandwidth, branches, extra instructions, non-contiguous data, and non-vectorizable code can limit speedup.

### "Immutability means forbidding all in-place updates"

A builder or buffer owned by a single system may be mutated during the processing phase. What matters is not leaking intermediate state and maintaining clear publication boundaries.

### "Any chunk can run in parallel"

True only when there are no cross-dependencies or conflicting shared writes. Ordering, state dependencies, data races, and reductions must be accounted for.

### "One batch request equals one transaction"

Atomicity depends on the capabilities of the API, DBMS, and transaction mechanism, not the number of requests.

### "Benchmarking the loop alone is enough"

Not if the real application must convert data, build indices, allocate buffers, or persist results. Measure the full processing path.

## 16. Decision Checklist

Before moving to dataset processing, answer:

1. Can elements be transformed independently?
2. Does the input/output contract specify IDs, ordering, and missing values?
3. Which fields actually appear in the hot path?
4. Is the bottleneck in CPU, cache, RAM, network, or database?
5. Does a set-processing API meaningfully reduce fixed overhead?
6. Should chunks/batches be bounded by record count, bytes, or time?
7. Are there key-based or inter-element dependencies?
8. How does a single-element error affect the entire batch?
9. Who owns buffers and when is state published?
10. Does the benchmark verify both correctness and end-to-end performance?

Batching is not always appropriate. A single interactive operation needing immediate response may be better served by a single-element API.

## 17. Self-Check Exercises

### Exercise 1. API Unit Change or Layout Change?

A system switches from 50,000 individual learner-update requests to 100 requests of 500 learners each, while still keeping learners as objects.

**Question:** Where is the primary change, and why might it speed things up?

**Hint:** Primarily the API unit; it reduces round-trips, setup, validation, and transactions. There is no evidence yet that memory layout improved.

### Exercise 2. Writing a Motion Contract

A system skips inactive entities and only modifies x/y during updates. List at least five invariants to preserve when switching to SoA.

**Hint:** Stable IDs, equal column lengths, inactive entities left unchanged, x/y updated by dt, velocities unchanged, ordering, and clear arithmetic policy.

### Exercise 3. Changing the Loop Without Changing the Data

A team changes from calling **particle.advance(dt)** per object to **advance_all(particles, dt)**, yet inside the new function it still calls **particle.advance(dt)**. Why can't we conclude it will be faster?

**Hint:** Layout and total work may be unchanged; the compiler might have already inlined the old method.

### Exercise 4. Calculating Chunk Count

There are **125,000** elements and maximum chunk size is **4,096**. How many chunks are needed, and how many elements are in the last chunk?

**Answer:** \(\lceil125000/4096\rceil=31\) chunks; the first 30 chunks hold 4,096 elements and the last chunk holds **2,120** elements.

### Exercise 5. Choosing AoS or SoA

A record has x, y, vx, vy, name, and description. MovementSystem only uses the four numeric fields; the profile screen needs all fields.

**Hint:** SoA or chunks for hot numeric data, while AoS can be convenient when querying a full record. If splitting hot/cold, consistent IDs and indices are required.

### Exercise 6. Byte Limits

A batch holds up to 1,000 records, but each record has a payload from 1 KB to 10 MB. Why is bounding by record count alone insufficient?

**Hint:** Total bytes can become huge; add byte limits, wait-time limits, and processing-time limits.

### Exercise 7. Fixed Cost

A service processes 10,000 objects, each request costing 2 ms setup. With a batch size of 500 elements, what does the ideal setup cost drop from and to?

**Answer:** From **20 seconds** down to **40 ms**, excluding processing time and batch overhead.

### Exercise 8. Whole-Set Duplicate Check

A learner ID appears in chunk 1 and chunk 100. Why does checking duplicates within each chunk alone fail to catch it? Propose a solution.

**Hint:** Uniqueness is a whole-set constraint; use a global hash set, partition by key, or sort and check adjacent items.

### Exercise 9. Safe Retry

A batch of 100 enrollment commands times out; the server processed 70 commands, but the client does not know which ones. What contract is needed to avoid duplicate enrollments?

**Hint:** Stable operation IDs, per-element idempotency keys, status lookup by ID, and retrying only unconfirmed items.

### Exercise 10. When Not to Batch?

A user changes a setting and needs an immediate result. Traffic is low, with no similar operations to group together.

**Hint:** A batch waiting 500 ms can increase latency without meaningfully reducing cost; single-element processing makes more sense.

### Exercise 11. SIMD Not Improving Total Time

A loop is vectorized, yet overall program time barely changes. Give two hypotheses and how to verify them.

**Hint:** The loop accounts for little total time or memory bandwidth is already saturated. Measure hot-path share, bytes/s, cache misses, and throughput.

### Exercise 12. ECS with Optional Components

MovementSystem runs over one million entities; some lack Velocity, and some are added/removed between frames. Describe how to select chunks and protect correctness.

**Hint:** Query only entities possessing both Position and Velocity; update mappings on chunk moves, keep columns aligned, and define read/write boundaries.

## Summary

**Moving from per-object processing to dataset processing** is the process of clarifying transformations and contracts, grouping work to reduce fixed costs, laying out data around the most frequently used fields, and splitting into appropriate chunks. IDs, ordering, business rules, error scopes, and ownership must remain intact throughout the transition.

In **DATA_ORIENTED_PROGRAMMING**, keep processing separated from the data model, publish state at clear boundaries, and adopt AoS/SoA, ECS, batching, or SIMD when access patterns genuinely benefit. There is no need to abandon all per-element processing: small, independent operations requiring instant responses still fit that approach well. **Start with correctness, optimize measured bottlenecks, and verify both contracts and end-to-end performance.**
