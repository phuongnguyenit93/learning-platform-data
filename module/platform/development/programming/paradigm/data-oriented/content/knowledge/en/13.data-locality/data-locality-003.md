# Reducing Pointer Chasing on Hot Processing Paths

In **DATA_ORIENTED_PROGRAMMING**, performance is often governed by how data is organized and accessed, not solely by the number of additions or multiplications in source code. A processing path may have to walk from an order to a customer, from the customer to an address, and from the address to a region before finding the fee calculation rule. Each step depending on the result of the previous one creates a **chain of dereferences** (*pointer chasing*). When objects sit in disparate memory locations, the CPU may have to stall repeatedly to fetch data.

This lesson belongs to the **Data Locality** chapter. We will identify reference chains on hot paths, distinguish latency cost from bandwidth, pack frequently used fields into a computation-friendly representation, and measure the effect of changes. The goal is to make required data accessible in an orderly manner while keeping contracts clear, ownership controlled, and the business model accurate.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Recognize **pointer chasing** and explain why a chain of dependent data loads makes it hard for the CPU to exploit memory-level parallelism.
- Distinguish number of dereferences, cache misses, TLB misses, and page faults instead of lumping them into "slow RAM access."
- Convert a processing path from traversing nested objects to a **hot projection** or contiguous data columns when appropriate.
- Compare AoS, SoA, flat arrays, ID/index mappings, and derived data caches.
- Design snapshots or batches with explicit contracts for data source, version, ordering, write ownership, and refresh timing.
- Evaluate improvements using benchmarks and profiling on representative workloads rather than simply counting dots in code.

## 2. What Is Pointer Chasing?

Consider an order model:

```text
Order
  └── Customer
        └── Address
              └── Region
                    └── TaxRule
```

If every total calculation must read tax, the program may follow the chain:

1. Read the `order.customer` reference.
2. From Customer, read `address`.
3. From Address, read `regionCode`.
4. Use the region code to look up `TaxRule`.
5. Read `taxBasisPoints` before performing the calculation.

This is a chain of **dependent loads**: the address for the next step is unknown until data from the current step has been read. The CPU can perform other independent work while waiting, but can hardly start the next load in that exact chain until it obtains the required pointer.

Pointer chasing does not mean every object access is slow. If the data is already in cache, objects were allocated close together, or the JIT optimizes effectively, the cost can be low. The concern arises when a hot path executes many dependent loads across scattered objects, making **latency** difficult to hide.

### Diagram of the Two Access Styles

```mermaid
flowchart TD
    subgraph P["Dependent reference chain"]
      A["Order"] --> B["Customer"]
      B --> C["Address"]
      C --> D["Region"]
      D --> E["TaxRule"]
    end
    subgraph F["Data gathered for computation"]
      X["Hot row / data columns"] --> Y["Price, quantity, tax"]
      Y --> Z["Batch computation"]
    end
```

The second diagram shows a data organization produced after a preparation step. It does not claim that source data must be stored flat in every system. You can preserve a rich business model at the source and produce a suitable **projection** for repeated computations.

## 3. Why Can Dependent Load Chains Be Expensive?

Modern CPUs have multiple storage tiers and prediction mechanisms to avoid waiting on RAM for every read:

| Component | General role | What can happen on a hot path |
| --- | --- | --- |
| Registers and L1 cache | Holds data/instructions close to the CPU core | Very fast access when data is already present |
| L2/L3 caches | Hold more data with larger capacity, usually higher latency than L1 | A load may have to drop to a lower cache tier |
| RAM | Holds resident memory pages | Higher access latency than caches |
| TLB | Caches virtual-to-physical address translations | A TLB miss may require a page-table walk |
| Predictors and prefetchers | Predict branches or upcoming data requests | Easier to leverage with orderly access patterns |

**Latency** is the time spent waiting for a single access or operation to complete. **Bandwidth** is the amount of data transferable per unit time. An algorithm scanning a large array may read many bytes yet achieve high bandwidth because requests are sequential and prefetchable. An algorithm following millions of pointers may read fewer total bytes yet still run slowly because each subsequent load depends on the prior one.

This is why "fewer bytes" and "fewer arithmetic operations" are insufficient to predict speed. You must look at whether data is accessed in clusters, whether it is reused, and whether the CPU can keep multiple independent requests in flight.

## 4. Four Phenomena Not to Confuse

| Phenomenon | What is missing or needs handling? | Typical consequence |
| --- | --- | --- |
| **Pointer chasing** | The program must read a reference to learn the next data address | Creates dependent load chains; hard to exploit memory parallelism |
| **Cache miss** | The data line is absent from the queried cache level | Must fetch from a lower cache level or RAM |
| **TLB miss** | Virtual page translation is missing from the TLB | May require a page-table lookup to finish address translation |
| **Page fault** | Page mapping or permission needs OS intervention | May allocate a page, handle copy-on-write, read from storage, or raise an error |

A reference chain can cause cache misses, yet not every dereference is a cache miss. Likewise, a cache miss does not necessarily imply a TLB miss, nor is a page fault another name for a cache miss. When profiling, inspect the exact counters and platform conditions.

## 5. Looking at a Hot Path

Suppose an application computes the after-tax total for many order lines. Each line has a price and quantity, while tax depends on the customer's region. A readable object model:

```java
record TaxRule(int taxBasisPoints) {}
record Region(String code, TaxRule taxRule) {}
record Address(Region region) {}
record Customer(Address address) {}
record OrderLine(Customer customer, int unitPriceCents, int quantity) {}
```

A loop might traverse several fields:

```java
static long totalWithTaxNested(java.util.List<OrderLine> lines) {
    long total = 0;
    for (OrderLine line : lines) {
        int taxBps = line.customer()
                         .address()
                         .region()
                         .taxRule()
                         .taxBasisPoints();
        long subtotal = (long) line.unitPriceCents() * line.quantity();
        long tax = subtotal * taxBps / 10_000;
        total += subtotal + tax;
    }
    return total;
}
```

The code assumes non-null references and pre-validated values. For each line, it walks `Customer → Address → Region → TaxRule`. If thousands of lines share one customer, some data may be reused in cache; if lines span many scattered customers/objects, dependent loads can be hard to hide.

The point is not to erase the entire object model. We should ask: **does the hot path actually need the full object chain for every element?** If tax has already been resolved under a snapshot when preparing the order, the repeated calculation may only need three numbers: price, quantity, and tax rate.

## 6. Building a Hot Projection Instead of Re-Walking the Chain

A **hot projection** is a derived representation holding only the fields frequently needed by a group of operations. For example:

```text
OrderLine + Customer + Address + Region + TaxRule
                    │
                    │ resolve once
                    ▼
HotLine:
  unitPriceCents
  quantity
  taxBasisPoints
```

The preparation step looks up region data and validates references. Afterwards, the summation loop reads values placed side by side or in contiguous columns. We trade some upfront lookup work for a simpler repeated processing path.

A concise Java 17 example:

```java
record HotLine(int unitPriceCents, int quantity, int taxBasisPoints) {}

static long totalWithTaxHot(java.util.List<HotLine> lines) {
    long total = 0;
    for (HotLine line : lines) {
        long subtotal =
            (long) line.unitPriceCents() * line.quantity();
        long tax =
            subtotal * line.taxBasisPoints() / 10_000;
        total += subtotal + tax;
    }
    return total;
}
```

The calculation path no longer traverses Customer, Address, and Region. However, `HotLine` stored as `List<HotLine>` is still an array/list of references to records; it is not yet SoA primitive arrays. We **reduced access depth**, and if the dataset is huge and the loop uses only a few numeric fields, a columnar layout can be evaluated next.

### When Is a Projection Helpful?

- A set of computations runs repeatedly on the same snapshot.
- Resolving the reference chain is significant compared to the calculation step.
- Only a few fields of a large model are used on the hot path.
- Clear boundaries define when snapshots are created and refreshed.

### When Can a Projection Hurt?

- Data is processed only once, so projection build cost is never amortized.
- Source data mutates continuously, forcing overly frequent rebuilds.
- The projection copies too many fields or creates an uninvalidated cache.
- Business rules require real-time data, yet a stale projection continues to be treated as current.

## 7. Java 17: Converting a Batch into Primitive Columns

If the calculation needs only price, quantity, and tax rate, they can be stored in parallel primitive arrays. The example below encapsulates buffer ownership without exposing internal arrays directly.

```java
import java.util.List;
import java.util.Objects;

record TaxRule(int taxBasisPoints) {}
record Region(String code, TaxRule taxRule) {}
record Address(Region region) {}
record Customer(Address address) {}
record OrderLine(Customer customer, int unitPriceCents, int quantity) {}

final class HotBatch {
    private final int[] prices;
    private final int[] quantities;
    private final int[] taxBasisPoints;

    // Arrays must be freshly created or have ownership transferred here.
    private HotBatch(int[] prices, int[] quantities, int[] taxBasisPoints) {
        if (prices.length != quantities.length ||
            prices.length != taxBasisPoints.length) {
            throw new IllegalArgumentException("Column length mismatch");
        }
        this.prices = prices;
        this.quantities = quantities;
        this.taxBasisPoints = taxBasisPoints;
    }

    static HotBatch from(List<OrderLine> source) {
        Objects.requireNonNull(source, "source");
        int size = source.size();
        int[] prices = new int[size];
        int[] quantities = new int[size];
        int[] tax = new int[size];

        for (int i = 0; i < size; i++) {
            OrderLine line = Objects.requireNonNull(source.get(i), "line");
            Customer customer = Objects.requireNonNull(line.customer(), "customer");
            Address address = Objects.requireNonNull(customer.address(), "address");
            Region region = Objects.requireNonNull(address.region(), "region");
            TaxRule rule = Objects.requireNonNull(region.taxRule(), "taxRule");

            if (line.unitPriceCents() < 0 || line.quantity() < 0) {
                throw new IllegalArgumentException("Negative price or quantity");
            }
            int bps = rule.taxBasisPoints();
            if (bps < 0 || bps > 100_000) {
                throw new IllegalArgumentException("Invalid tax rate");
            }

            prices[i] = line.unitPriceCents();
            quantities[i] = line.quantity();
            tax[i] = bps;
        }
        return new HotBatch(prices, quantities, tax);
    }

    int size() {
        return prices.length;
    }

    long totalWithTaxCents() {
        long total = 0;
        for (int i = 0; i < prices.length; i++) {
            long subtotal = Math.multiplyExact(
                (long) prices[i], quantities[i]
            );
            long tax = Math.multiplyExact(
                subtotal, taxBasisPoints[i]
            ) / 10_000;
            total = Math.addExact(total, Math.addExact(subtotal, tax));
        }
        return total;
    }
}
```

This is an example of **batch projection**: each line walks the reference chain once inside `from`; the summation loop then reads three primitive arrays. The arrays are allocated internally and never escape, so the class retains exclusive ownership. The class offers no mutators and methods only read data; if snapshots need to be shared broadly, safe read APIs or contractual copies can be added.

Example limitations to understand clearly:

- `taxBasisPoints` uses basis points where 10,000 = 100%; the example caps at 100,000 (1,000%). Real bounds must come from business rules.
- Arithmetic uses integer cents and integer division, truncating fractional cents of tax downward. If the business requires round-half-up or per-line vs. invoice-level rounding, define it explicitly.
- `Math.multiplyExact` and `Math.addExact` signal overflow rather than silently wrapping; error policy and maximum batch size must be specified.
- `HotBatch.from` assumes the source is a snapshot not concurrently modified during traversal. If another thread can mutate the list or nested objects, take a snapshot or synchronize before preparing the batch.

## 8. AoS, SoA, and Levels of Indirection

Three representations are commonly considered:

| Representation | Illustration | Suitable access | Trade-off |
| --- | --- | --- | --- |
| **Object AoS** | `OrderLine[]` or `List<OrderLine>` | Processing one record with many related fields and behaviors | Involves references and objects; fields can be scattered |
| **Hot record** | `HotLine[]` holding only fields needed for calculation | Shortens object chains and drops cold data | Still has an array of references to records; projection has build cost |
| **SoA** | `int[] prices`, `int[] quantities`, `int[] tax` | Column scans, vectorization, batch processing | Must keep lengths/indices synchronized; does not inherently express identity |

Do not call every SoA "free of pointer chasing." Access by ID may still need an index or hash map lookup. SoA helps sequential index scans avoid per-field object dereferences; if indices are fetched randomly from a lookup table, locality may still be poor.

### Flat Arrays and Indices

For data with stable IDs, an `entityId → index` mapping lets you access columns at the same index. You must ensure:

- Indices are valid across all columns.
- Deleting/adding entities never leaves an old ID pointing to a different entity.
- All columns update synchronously; never remove an element from one column and forget another.
- Snapshot and mapping share the same version.

If IDs are strings or sparse, you may need a map from ID to index. Map lookups still incur hashing and indirection, but once indices are resolved, a batch can scan columns sequentially. Do not assume ID lookup overhead disappears; we merely **move it out of the hot loop** when possible.

## 9. Hot/Cold Splitting: Carrying Only Necessary Data

A business object may carry many fields:

```text
Customer:
  customerId
  displayName
  avatarUrl
  address
  taxRegion
  supportNotes
  marketingPreferences
  auditMetadata
```

If the tax calculation loop only needs `taxRegion`, pulling the entire Customer along with UI fields and notes onto the hot path can cause unnecessary memory traffic. **Hot/cold splitting** separates frequently computed fields from rarely used data:

```text
Hot customer data:
  customerIndex
  taxBasisPoints

Cold customer data:
  displayName
  avatarUrl
  supportNotes
  marketingPreferences
  auditMetadata
```

You do not necessarily have to copy every hot field into a new object per order. They can be resolved and gathered per batch, or formed into a columnar snapshot reused over an interval. What matters is stating **which version the projection comes from**, and which data is allowed to be stale.

Hot/cold splitting also does not mean deleting cold data. When UI rendering or auditing is needed, the system still reads from the appropriate source. A hot projection must not replace the source of truth if it omits the full contracts and lifecycle of the original data.

## 10. Grouping Operations and Reusing Lookup Results

An expensive pattern is looping over every line and repeatedly resolving the same reference data:

```java
for (OrderLine line : lines) {
    // May repeatedly resolve the Customer -> Region -> Rule chain.
    process(line.customer().address().region().taxRule(), line);
}
```

If many lines share the same customer or region, you can group by key or build a batch-local cache:

```text
Input batch
  ├── resolve customer/region/rule
  ├── store lookup results by key
  └── compute each line using resolved data
```

This is **batch-scoped memoization/projection**, not a reason to introduce a global cache by default. Local caches are short-lived and naturally bound to a snapshot; long-lived caches require expiration, invalidation, and versioning policies. If tax rules change mid-batch, decide whether the batch uses the prior snapshot or aborts and recomputes.

You can also group lines by region, compute shared parts once, or sort data by key so related items sit close together. However, sorting has a cost and can alter output order; if order is contractual, retain source indices or use a grouping structure that preserves order.

## 11. ECS: Reducing Reference Chains in Entity-Update Systems

In an **Entity Component System (ECS)**, an entity is typically an ID; components such as Position, Velocity, and Health are stored separately; systems process the entities possessing the required components. Rather than navigating from an entity to an aggregate object and walking nested fields, a system iterates components in a data group.

For example, a movement system only needs:

```text
Position: x[], y[]
Velocity: vx[], vy[]

for each active entity i:
    x[i] += vx[i] * dt
    y[i] += vy[i] * dt
```

Contiguous arrays can improve locality and facilitate vectorization. Still, ECS must manage **archetypes/chunks**, component addition/removal, ID-to-slot mappings, entity migration across groups, and rules when multiple systems read/write the same component. If a system jumps from an entity to arbitrary external objects outside the ECS, pointer chasing reappears.

ECS is a data and execution organization model, not a performance guarantee. For small CRUD applications, a standard object model can be simpler and more than adequate.

## 12. SIMD and the Limits of Reducing Indirection

**SIMD** enables one instruction to operate across multiple data lanes simultaneously, depending on the CPU and how code is compiled/executed. Homogeneous, contiguous numeric arrays are generally friendlier to SIMD than loops walking objects, branching on multiple states, and chasing dependent addresses.

However:

- Contiguous data is only a favorable condition; the JIT or compiler still has to recognize a vectorizable loop.
- Complex branches, random accesses, loop-carried dependencies, or error handling can block vectorization.
- SIMD can alter floating-point summation order, so rounding errors may differ. Arithmetic contracts must specify acceptable tolerances or precision rules.
- Vector operations can still be slow if data misses in cache or spans many virtual pages.

Therefore, the sensible sequence is **cut redundant accesses → group data → improve locality → measure → then optimize vectorization**. Do not pursue SIMD before identifying the real bottleneck.

## 13. Design Mistakes When Optimizing Hot Paths

1. **Counting dots and jumping to conclusions:** access depth in source code does not equal cache misses or stall cycles; the JIT may optimize and data may already sit in cache.
2. **Flattening everything:** erodes domain boundaries, makes columns hard to keep in sync, and raises conversion costs on cold paths.
3. **Treating an old hot projection as the source of truth:** prices or tax rates become stale when primary data changes.
4. **Building a projection for a one-off task:** lookup and allocation overhead can exceed loop savings.
5. **Keeping unversioned caches:** calculations may mix rules or metadata from different points in time inconsistently.
6. **Splitting into SoA with misaligned indices:** every column has the right type, yet fields are paired to the wrong entities.
7. **Ignoring nulls and missing values:** converting to primitive arrays requires explicit handling for absent values rather than arbitrary sentinels.
8. **Letting multiple workers mutate the same buffer:** improving locality does not solve write contention; explicit ownership or synchronization is required.
9. **Assuming objects are always scattered:** allocation sites and GC compaction can place objects close together; actual layout must be measured.
10. **Assuming SoA is always faster than AoS:** workloads reading all fields or updating continuously may favor AoS.
11. **Measuring only the final loop:** omitting projection construction, sorting, index lookup, conversion, and snapshot publication costs.
12. **Conflating cache, TLB, and page faults:** each mechanism has a distinct role; pick the right profiler counters.

## 14. Controlled Performance Measurement

To know whether reducing pointer chasing genuinely improves the system:

1. **Choose a real hot path:** e.g., computing tax for 100,000 lines, updating positions of 2 million entities, or scanning 1 million sensor temperatures.
2. **Keep the contract identical:** same inputs, rounding rules, output order, and error policies.
3. **Compare variants:** nested objects; hot records; SoA; batch with local lookup cache. Measure projection build time too.
4. **Use warm-up and repeated runs:** on the JVM, use JMH where appropriate to handle JIT compilation, dead-code elimination, and benchmark noise.
5. **Track multiple metrics:** throughput, latency, bytes allocated/op, GC, CPU cycles, cache misses, and TLB misses/page walks if supported by CPU and tooling.
6. **Test different sizes:** smaller than cache, near cache capacity, and exceeding cache/TLB reach; behavior can shift with working set size.
7. **Verify correctness:** validate outputs, verify source data was not mutated out of contract, and check snapshot version consistency.

Some hardware counters depend on CPU model and OS. Benchmarks inside VMs or containers may lack PMU access; missing counters do not mean zero misses. Avoid drawing conclusions from a single short run skewed by JIT, GC, CPU thermals, or OS scheduling.

### Experiment Recording Table

| Variant | Data prep time | Processing time | Bytes allocated | GC | Cache/TLB counters | Correct output |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Nested objects | Measure | Measure | Measure | Measure | If available | Yes/No |
| Hot record | Measure | Measure | Measure | Measure | If available | Yes/No |
| SoA | Measure | Measure | Measure | Measure | If available | Yes/No |
| Batch + local lookup | Measure | Measure | Measure | Measure | If available | Yes/No |

Do not fill the table with fabricated numbers. Draw conclusions only after running under the same environment, dataset, and measurement protocol.

## 15. Applied Exercise

A shipping analytics platform processes **500,000 parcels** per batch. Each parcel has `shipmentId`, `customer`, `address`, `region`, `weightGrams`, `shippingMethod`, and `status`. Fee calculation runs repeatedly on the same batch, while the admin dashboard needs full record details.

1. Trace the reference chain the current fee calculation walks. Mark which fields are actually needed for calculation and which serve only UI/auditing.
2. Propose a **hot projection** containing the values required to calculate fees. Specify measurement units, value ranges, rounding rules, and pricing/region table snapshots.
3. Sketch Java code converting from nested objects to SoA or hot records. Keep source data intact and verify all columns have equal length.
4. If 40% of parcels share the same region, propose how to group/look up region rules once per batch. State the policy when rules change during processing.
5. Compare nested objects, hot records, and SoA using JMH. Measure both projection build cost and repeated fee calculation.
6. If the batch can be processed in parallel, specify buffer ownership, write partitioning, and when results are published to readers.
7. Describe when keeping the object model is preferable despite optimization potential — e.g., small volume, cold path, or projection staleness risk.

**Self-check:** a good improvement must show which access chains were shortened, what data was grouped, what preparation and snapshot-refresh costs were incurred, and which contract guarantees correct outputs. Changing structures without measuring the complete path cannot establish better performance.

**Takeaway:** reducing pointer chasing means eliminating unnecessary dependent loads on hot paths. Hot projections, SoA, batching, and ECS can bring frequently used data closer to the access pattern, but all carry preparation, synchronization, and versioning costs. Keep source data and business contracts clear, organize hot data purposefully, and measure cache, TLB, GC, and throughput on real workloads.
