# Using Primitive Arrays to Reduce Indirection and Boxing

## Lesson Objectives

In Java, two structures holding one million integer values can look almost identical at the API level while having very different internal representations and execution costs:

- `int[]` stores primitive `int` elements directly within a contiguous element region of one array object.
- `Integer[]` stores **references** to `Integer` objects; the integer values reside inside the objects those references point to.
- `ArrayList<Integer>` manages an internal backing array of references and `Integer` wrapper elements while providing a flexible API for adding/removing.

When an algorithm scans large numbers of values, this difference can alter the **number of indirections**, cache working set, count of managed objects, and garbage collector (GC) workload. Java's automatic conversion between `int` and `Integer` (*autoboxing/unboxing*) keeps syntax concise, but does not eliminate all data-level costs.

The topic of this **Java and JVM** chapter lesson is **deliberate use of primitive arrays** within **Data Oriented Programming (DOP)** thinking: data has explicit contracts, processing functions are separated from storage structures, mutable state is bounded by ownership, and optimizations are applied only when workloads prove they are needed.

After this lesson, you will be able to:

1. Explain the differences among `int[]`, `Integer[]`, `List<Integer>`, and record/object arrays regarding **boxing** and **indirection**.
2. Identify when autoboxing/unboxing occurs, `NullPointerException` pitfalls, `==` comparison traps, and integer overflow traps.
3. Estimate the **memory payload** of primitive arrays; distinguish theoretical estimates from actual heap size on a specific JVM.
4. Design **columnar projections** using `int[]`, `long[]`, and `byte[]` from clear boundary record lists.
5. Write batch computations over primitive arrays without leaking mutable buffers or breaking data invariants.
6. Evaluate `IntStream`/`LongStream`, `BitSet`, missing data, ID indexing, chunking, and concurrency safety.
7. Design fair JMH benchmarks measuring conversion, allocation, and GC costs rather than inferring speed from syntax.

> **Illustrative environment:** Java code uses standard features from **Java 17**, including `record`. Details of object layout, compressed references, JIT compilation, vectorization, and GC optimization **depend on the JVM distribution, version, flags, and hardware**. Numbers in this lesson are theoretical payloads or assumption-based examples, not actual benchmark measurements.

## 1. How Do Primitive Arrays Differ from Object Arrays?

In Java, `byte`, `short`, `int`, `long`, `float`, `double`, `char`, and `boolean` are **primitive types**. `Integer`, `Long`, `Double`, etc. are **wrapper classes**. The two type systems have different semantics.

~~~java
int[] primitive = {10, 20, 30};
Integer[] boxed = {10, 20, 30};
List<Integer> list = new ArrayList<>();
list.add(10);
list.add(20);
list.add(30);
~~~

At the representation level:

~~~text
int[] primitive
  ┌──────────────── one array object ─────────────────┐
  │ header, length ... │ 10 │ 20 │ 30 │ ...          │
  └───────────────────────────────────────────────────┘
                         int values stored directly
                         in the array element region

Integer[] boxed
  ┌──────────────── one array object ─────────────────┐
  │ header, length ... │ ref │ ref │ ref │ ...       │
  └───────────────────────┬─────┬─────┬───────────────┘
                          │     │     │
                          ▼     ▼     ▼
                     Integer Integer Integer
                     value=10 value=20 value=30
                     (separate or reused objects)

ArrayList<Integer>
  ArrayList object ──► Object[] backing array ──► Integer objects
~~~

Each `ref` arrow represents a **reference** that must be followed to obtain the value from the target object. With `int[]`, the numeric element sits directly at the slot computed from the index in the array element region; no separate `Integer` object needs to be fetched per value.

**Do not read the diagram as meaning the JVM must emit exactly two load instructions for every `Integer[]` element.** The JIT, caches, and optimizations can alter actual machine instructions. The diagram describes the **data model** the program must maintain, not fixed disassembly output.

### What Is Guaranteed vs. Not Guaranteed

| Structure | Java Semantic Guarantees | Do Not Automatically Assume |
| --- | --- | --- |
| `int[]` | `int` elements, default `0`, no `null` elements | Array header is always N bytes on every JVM |
| `long[]` | Each element is a 64-bit `long`; indexed access | Every scan is auto-vectorized |
| `Integer[]` | Each element is an `Integer` reference or `null` | Each element is necessarily a newly allocated distinct object |
| `List<Integer>` | List API of `Integer`; generics do not accept `int` as a type argument | All implementations use the same backing array |
| `ArrayList<Integer>` | Ordered, resizable list; holds references to elements | Capacity equals size or byte count equals `int[]` |
| `int[][]` | Array whose elements are references to row `int[]` objects | Entire matrix is a single contiguous 2D block |

**Specifically:** `List<int>` is invalid in standard Java: generic type arguments must be reference types, not primitives. Therefore, storing many integers in standard collections like `List<Integer>` introduces boxing semantics at the API boundary, even though the JVM may sometimes optimize away certain allocations.

## 2. Which Steps Do Autoboxing and Unboxing Hide?

Java can automatically convert `int` to `Integer` (**boxing**) and `Integer` back to `int` (**unboxing**) where context requires it.

~~~java
List<Integer> values = new ArrayList<>();

int n = 42;
values.add(n);           // Boxing: semantically equivalent to Integer.valueOf(n)
Integer object = values.get(0);
int copied = object;     // Unboxing: semantically uses intValue()
int total = copied + 5;  // Arithmetic on int
~~~

The syntax is convenient, but has three important caveats.

### 2.1. An Element Can Be Null

~~~java
Integer[] boxed = new Integer[3];
int[] primitive = new int[3];

System.out.println(boxed[0]);     // null
System.out.println(primitive[0]); // 0

// int first = boxed[0];
// If uncommented: throws NullPointerException when unboxing null.
~~~

`0` and "no data" are not synonymous. Changing `Integer[]` to `int[]` can **lose nullability information** unless a new contract is designed.

### 2.2. Comparing Wrappers with `==` Compares References

~~~java
Integer a = Integer.valueOf(1_000);
Integer b = Integer.valueOf(1_000);

System.out.println(a.equals(b));  // true: equal values
// Do not rely on (a == b) to compare Integer values.
~~~

`==` on two references checks **object identity**. Java mandates caching/reuse for certain small boxed values, and JVMs may extend caching via configuration. Consequently, `==` between wrappers is not a reliable value-comparison contract. Use `equals` on wrappers for value equality, and handle `null` explicitly.

For two primitive `int` values, `==` compares **numeric values**. Never switch back and forth between wrappers and primitives without watching type conversions and nullability.

### 2.3. Boxing Can Allocate Additional Objects

~~~java
List<Integer> oneMillion = new ArrayList<>();

for (int i = 0; i < 1_000_000; i++) {
    oneMillion.add(i); // Inserting int into List<Integer> triggers boxing semantics.
}
~~~

Many values in this example fall outside the standard wrapper cache range, so the program may have to allocate many objects. This increases live heap, the number of objects GC must track, and potential indirections.

However, the claim "every boxing operation always allocates a new object" is also **false**:

- Some wrapper values may be cached/reused.
- The JIT may perform **escape analysis** and eliminate or scalar-replace certain allocations when provably non-escaping.
- Optimization behavior depends on the JVM, machine code, and whether objects must actually survive for later access.

With an `ArrayList<Integer>` holding one million elements surviving across many reads, do not assume the JIT will make all wrappers disappear. Measure allocation and GC rather than guessing from one line of source code.

## 3. Why Do Memory Layout and Locality Change?

When a CPU executes a loop over `int[]`, the next element's address is typically calculated from the base address and an `int`-sized stride. Values sit contiguously in the element region, favoring **spatial locality** and sequential access patterns.

With `Integer[]`, the array stores contiguous **references**; the wrapper objects they point to are not guaranteed to be contiguous. A loop may need to load a reference and then fetch the `value` field of the corresponding object.

~~~java
static long sumIntArray(int[] data) {
    long result = 0;
    for (int i = 0; i < data.length; i++) {
        result += data[i];
    }
    return result;
}

static long sumIntegerArray(Integer[] data) {
    long result = 0;
    for (int i = 0; i < data.length; i++) {
        result += data[i]; // Unboxing; throws NPE if element is null.
    }
    return result;
}
~~~

Both functions share the same summation goal when `Integer[]` has no nulls and holds the same numbers. However, their **data paths** differ:

| Aspect | `int[]` | `Integer[]` |
| --- | --- | --- |
| Element region | `int` values | References |
| `null` elements | Impossible | Possible |
| Value access | Indexed into value array | Indexed, then to wrapper object |
| Live objects | Primarily the array object | Array plus referenced wrappers |
| GC tracking | Array region and references to it | Reference array and associated wrappers |
| Locality | Contiguous `int` values | Contiguous references; values may be scattered |
| Suitability for some vectorization | Typically more favorable | Typically harder due to indirection/unboxing |

**Not every `data[i]` access is a DRAM read.** Data may reside in registers or caches, and the JIT can eliminate some bounds checks when proven valid. Locality differences matter most when datasets are large and scanned repeatedly; on tiny datasets, the difference may be negligible.

### Cache Lines and Working Set

On many CPUs, a cache line is commonly **64 bytes**. Under that assumption, a 4-byte `int` payload allows **16 contiguous `int` values** to fit in one favorably aligned 64-byte line. A cache line holding `Integer[]` references **does not guarantee** the wrapper objects themselves reside nearby.

The **working set** is the amount of data a program actively needs during a phase. For summing a million integers, `int[]` concentrates the numeric elements into one easy-to-scan region; a boxed array retains both references and wrappers, which can enlarge the working set and increase pressure on cache levels.

Details such as TLB, prefetching, cache replacement, compressed object pointers, and GC type all interact; you cannot deduce a fixed speedup ratio simply from switching to primitive arrays.

## 4. Estimating Size: Payload vs. Total Heap Size

Suppose we have one million `int` elements:

\[
1{,}000{,}000 \times 4\ \text{bytes}
= 4{,}000{,}000\ \text{bytes}
\approx 3.81\ \text{MiB}.
\]

This is the **numeric payload** of `int[]`. The array object also has a header, length, alignment, and other JVM-dependent management overhead.

With one million `long` elements:

\[
1{,}000{,}000 \times 8\ \text{bytes}
= 8{,}000{,}000\ \text{bytes}
\approx 7.63\ \text{MiB}.
\]

With `Integer[]`, the element region holds **one million references**. On a HotSpot configuration with **compressed object references**, a reference may take 4 bytes; on another configuration, 8 bytes. Thus, **just the reference slots** may take around 4 or 8 million bytes, **excluding** the referenced `Integer` objects.

Each wrapper has a header, value field, and alignment. Exact size varies by runtime and may involve caching/reuse; do not state "every Integer is always 16 bytes" as a language rule. Accurate heap measurement requires tools and a specific JVM configuration.

`ArrayList<Integer>` also includes:

- The `ArrayList` object itself.
- An `Object[]` backing array whose **capacity** may exceed `size`.
- References and wrapper objects for live elements.
- Intermediate objects/arrays if the program frequently copies or mutates the list.

### Payload Arithmetic Table

| Structure / Field | Assumption | Element Payload, 1 Million Values |
| --- | --- | ---: |
| `int[]` | 4 bytes/value | 4,000,000 bytes |
| `long[]` | 8 bytes/value | 8,000,000 bytes |
| `double[]` | 8 bytes/value | 8,000,000 bytes |
| `byte[]` | 1 byte/value | 1,000,000 bytes |
| `Integer[]` | 4 bytes/ref when compressed | 4,000,000 bytes **for references alone** |
| `Integer[]` | 8 bytes/ref when uncompressed | 8,000,000 bytes **for references alone** |

This table **excludes** object headers and wrappers; it is not a comparison of measured heap footprint. Even with `int[]`, if each value is wrapped in another object or copied into multiple regions, total application memory can still be high.

## 5. Practical Problem: Revenue from Paid Transactions

We design a feature to compute the value of paid transactions. Each transaction has:

- `purchaseId`: stable ID.
- `sku`: product code, used in detail screens, not needed for summation.
- `quantity`: positive integer quantity.
- `unitPriceVnd`: price in VND, typed as `long`.
- `paid`: whether payment is completed.

Example rule:

\[
\text{paidValueVnd}
=
\sum_{\text{paid transactions}}
\text{quantity}\times\text{unitPriceVnd}.
\]

This value is a **simple total metric** for the example; it excludes discounts, taxes, refunds, and real revenue-recognition conditions.

We keep an understandable record at the business boundary and add a **columnar projection** for high-volume scan paths:

~~~mermaid
flowchart LR
    A["Input data / List<Purchase>"] --> V["Validate contract"]
    V --> B["Immutable Purchase record"]
    B --> C["Project to PurchaseColumns"]
    C --> D["int[] quantity"]
    C --> E["long[] unitPrice"]
    C --> F["byte[] paid"]
    C --> G["long[] purchaseId"]
    D --> H["Batch sum function"]
    E --> H
    F --> H
    B --> I["Detail queries using sku/metadata"]
~~~

A `Purchase` as a Java record does not imply `Integer` wrappers: `int`, `long`, and `boolean` fields inside a record are still primitives. **However**, a `List<Purchase>` holds **references to record objects**. It can have more indirection and object instances than a columnar projection. We must distinguish **object/record indirection** from **wrapper boxing**; they are related but not identical issues.

### Complete Java 17 Program

The following example is standalone and can be saved as `PrimitivePurchaseExample.java` and run on a configured Java 17+ environment:

~~~java
import java.util.List;
import java.util.Objects;

public final class PrimitivePurchaseExample {

    // Inside the projection, 1 byte represents the paid flag.
    private static final byte NOT_PAID = 0;
    private static final byte PAID = 1;

    // Record is the domain read/write model; no numeric wrappers used.
    record Purchase(
        long purchaseId,
        String sku,
        int quantity,
        long unitPriceVnd,
        boolean paid
    ) {
        Purchase {
            if (purchaseId <= 0) {
                throw new IllegalArgumentException("Invalid purchaseId");
            }
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid SKU");
            }
            if (quantity <= 0 || unitPriceVnd < 0) {
                throw new IllegalArgumentException("Invalid quantity/price");
            }
        }
    }

    static long sumPaidRows(List<Purchase> purchases) {
        long total = 0L;

        for (Purchase purchase : purchases) {
            Objects.requireNonNull(purchase, "purchase");
            if (!purchase.paid()) continue;

            long lineTotal = Math.multiplyExact(
                (long) purchase.quantity(),
                purchase.unitPriceVnd()
            );
            total = Math.addExact(total, lineTotal);
        }
        return total;
    }

    // Projection with clear owner: allocates its own arrays, never exposes mutable refs.
    static final class PurchaseColumns {
        private final long[] ids;
        private final int[] quantities;
        private final long[] pricesVnd;
        private final byte[] paidFlags;

        private PurchaseColumns(
            long[] ids,
            int[] quantities,
            long[] pricesVnd,
            byte[] paidFlags
        ) {
            this.ids = ids;
            this.quantities = quantities;
            this.pricesVnd = pricesVnd;
            this.paidFlags = paidFlags;
        }

        static PurchaseColumns from(List<Purchase> purchases) {
            Objects.requireNonNull(purchases, "purchases");

            int n = purchases.size();
            long[] ids = new long[n];
            int[] quantities = new int[n];
            long[] pricesVnd = new long[n];
            byte[] paidFlags = new byte[n];

            for (int i = 0; i < n; i++) {
                Purchase p = Objects.requireNonNull(
                    purchases.get(i), "purchase"
                );

                ids[i] = p.purchaseId();
                quantities[i] = p.quantity();
                pricesVnd[i] = p.unitPriceVnd();
                paidFlags[i] = p.paid() ? PAID : NOT_PAID;
            }

            return new PurchaseColumns(ids, quantities, pricesVnd, paidFlags);
        }

        int size() {
            return quantities.length;
        }

        long sumPaidVnd() {
            long total = 0L;

            for (int i = 0; i < quantities.length; i++) {
                if (paidFlags[i] != PAID) continue;

                long lineTotal = Math.multiplyExact(
                    (long) quantities[i], pricesVnd[i]
                );
                total = Math.addExact(total, lineTotal);
            }

            return total;
        }

        // If IDs must be exposed externally: return a copy.
        long[] copyPurchaseIds() {
            return ids.clone();
        }
    }

    public static void main(String[] args) {
        List<Purchase> source = List.of(
            new Purchase(101, "P-01", 2, 150_000L, true),
            new Purchase(102, "P-02", 1, 80_000L, false),
            new Purchase(103, "P-03", 3, 100_000L, true),
            new Purchase(104, "P-04", 1, 50_000L, true)
        );

        long fromRows = sumPaidRows(source);
        PurchaseColumns columns = PurchaseColumns.from(source);
        long fromColumns = columns.sumPaidVnd();

        System.out.println(fromRows);     // 650000
        System.out.println(fromColumns);  // 650000
        System.out.println(columns.size()); // 4

        if (fromRows != fromColumns) {
            throw new AssertionError("Representations gave different results");
        }
    }
}
~~~

**Manual calculation:**

- Transaction 101: `2 × 150,000 = 300,000 VND`.
- Transaction 102: unpaid, excluded.
- Transaction 103: `3 × 100,000 = 300,000 VND`.
- Transaction 104: `1 × 50,000 = 50,000 VND`.
- **Total: 650,000 VND.**

### Contracts Demonstrated in the Code

1. `Purchase` has `int`, `long`, and `boolean` fields; no separate `Integer` or `Long` is needed per attribute.
2. `PurchaseColumns.from` allocates fresh buffers rather than borrowing a mutable array from the caller. Raw arrays are never returned via getters.
3. Columns `ids[i]`, `quantities[i]`, `pricesVnd[i]`, and `paidFlags[i]` belong to **the same transaction**. Sorting one column alone breaks semantics.
4. The summation loop **does not read `ids` or `sku`**. The ID column is retained for traceability if needed, while `sku` stays in the source representation for detail queries.
5. `Math.multiplyExact` and `Math.addExact` check for **`long` overflow**. Overflow does not silently wrap to negative numbers like standard `long` multiplication/addition.
6. The projection is **derived data** from the source list: if payment status or quantity changes, the projection must be version-updated or rebuilt from the authoritative snapshot.

The demo uses trusted synthetic data. In a real API, the parser must validate formats, duplicate IDs, permissions, numeric types, and versions before constructing records or writing to a database. Validating each individual `Purchase` does not automatically guarantee that **every `purchaseId` in a list is unique**.

## 6. AoS and SoA: Separating Data Layout from Domain Semantics

The problem above illustrates two representations:

- **Array of Structures (AoS) at the logical level:** `List<Purchase>`, where each element fully describes one transaction with all its attributes.
- **Structure of Arrays (SoA):** the `int[]`, `long[]`, and `byte[]` columns in `PurchaseColumns`, where each column groups the same field across transactions.

~~~text
Logical records:
  Purchase(101, "P-01", qty=2, price=150000, paid=true)
  Purchase(102, "P-02", qty=1, price=80000, paid=false)
  Purchase(103, "P-03", qty=3, price=100000, paid=true)

Columnar representation:
  id:        [101, 102, 103]
  quantity:  [  2,   1,   3]
  price:     [150000, 80000, 100000]
  paidFlag:  [  1,   0,   1]
~~~

Benefits can emerge when a task only needs to scan `quantity`, `unitPriceVnd`, and `paid` over a huge number of transactions. There is no need to follow object references to read each numeric field; elements of the same column sit near each other.

However, SoA also carries **costs and risks**:

| Aspect | Record / List Form | Primitive Columnar Form |
| --- | --- | --- |
| Reading a complete transaction | Direct via object | Must fetch multiple columns at same index, possibly join metadata |
| Scanning a few fields | May traverse many references | Often favorable for sequential scans |
| Inserting/deleting rows | Collection APIs are more convenient | Must update multiple columns and mappings |
| Source data changes | Can create new records | Must rebuild/update projection |
| Ownership | Shallowly immutable records; List may be mutable | Arrays are mutable by default; requires clear owner |
| Memory | Objects and references; JVM-dependent | Fixed-size contiguous element payloads |
| Auto-vectorization | Cannot be inferred from syntax alone | Uniform numeric data is often more favorable, not guaranteed |

In Java, **a record/object array is not a contiguous array of C structs**. `Purchase[]` is an array of references to `Purchase` objects. A record's primitive fields are stored inside that object as the JVM sees fit, which differs from boxing each field as an `Integer`. This distinction prevents conflating **AoS objects**, **boxed values**, and **SoA primitive arrays**.

### Sample Projection Payload

With one million transactions and the four columns in the example:

\[
\begin{aligned}
\text{ids: } &1{,}000{,}000\times8 = 8{,}000{,}000\ \text{B}\\
\text{quantities: } &1{,}000{,}000\times4 = 4{,}000{,}000\ \text{B}\\
\text{prices: } &1{,}000{,}000\times8 = 8{,}000{,}000\ \text{B}\\
\text{paidFlags: } &1{,}000{,}000\times1 = 1{,}000{,}000\ \text{B}
\end{aligned}
\]

The total payload is **21,000,000 bytes**, roughly **20.03 MiB**. This excludes array headers, source metadata, `Purchase` objects, GC, or copies. During summation, `sumPaidVnd` **does not scan the ID column**, so retaining payload in a projection does not mean every byte is read on every pass.

Do not deduce an `S/H` speedup solely from record size reduction. JVM JIT, caches, bandwidth, operation count, and projection build cost all matter.

## 7. When Do Primitive Arrays Actually Avoid Boxing?

Using primitive arrays means **elements inside the array** are not boxed. However, a pipeline can still box at other layers.

~~~java
int[] values = {10, 20, 30};

// No per-element boxing when accessed directly:
long total = 0;
for (int value : values) {
    total += value;
}

// Passing values through generic APIs:
// List<Integer> list = Arrays.stream(values).boxed().toList();
// boxed() semantically produces a stream of Integer.
~~~

Signals to check:

- `Map<Integer, Something>`, `Set<Long>`, or `List<Double>` use **wrappers as elements or keys**; boxing can occur on insertion/lookup.
- `Stream<Integer>` is an object stream; `IntStream`, `LongStream`, and `DoubleStream` are specialized for their respective primitives.
- `Comparator<Integer>`, `Function<Integer,...>`, and generic APIs may require wrappers; primitive-specialized interfaces like `IntPredicate`, `IntUnaryOperator`, or `ToLongFunction<T>` can reduce boxing on some paths.
- `Object[]` cannot directly hold `int` values as primitive elements; inserting an integer requires a corresponding object.
- A `Map` or ID set using wrappers on a **rare validation step** can be completely acceptable even when the hot loop uses primitive arrays.

**Selective optimization:** you do not need to replace every `List<Integer>` with `int[]`. Identify frequently executed paths with many elements and significant allocation/GC or indirection, and replace only where measured gains justify the effort.

## 8. Primitive Streams: `IntStream`, `LongStream`, and Re-Boxing

The Java Stream API includes classes specialized for primitive data:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.IntStream;

int[] values = {1, 2, 3, 4};

long sumLoop = 0;
for (int value : values) {
    sumLoop += value;
}

long sumPrimitiveStream = Arrays.stream(values)
    .asLongStream()
    .sum();

long sumIndexed = IntStream.range(0, values.length)
    .mapToLong(i -> values[i])
    .sum();

List<Integer> boxed = Arrays.stream(values)
    .boxed()
    .toList(); // Java 16+

System.out.println(sumLoop);            // 10
System.out.println(sumPrimitiveStream); // 10
System.out.println(sumIndexed);         // 10
System.out.println(boxed);              // [1, 2, 3, 4]
~~~

`IntStream`/`LongStream` represent primitive elements throughout the pipeline contract rather than forcing every element into an `Integer`/`Long`. However:

- `.boxed()` **converts to a wrapper stream**.
- `Stream<Integer>.map(...)` may allocate or reuse wrappers depending on the transformation.
- Using lambdas, pipelines, and iterators introduces its own overhead; never assume `IntStream` is always faster than an optimized `for` loop.
- `IntStream.sum()` returns `int` and can **overflow**. If sums can exceed `int` range, use `.asLongStream().sum()` or `.mapToLong(...)`; if sums can exceed `long`, choose a different representation.
- `parallel()` is not "free speedup": it requires proper splitting, valid reduction, overhead measurement, and understanding the thread-pool environment.

Integer `sum()` methods and parallel reductions also require overflow contracts. With floating-point numbers, changing reduction order can alter results because IEEE 754 addition is not strictly associative.

**Engineering recommendation:** use a clear `for` loop as a reliable baseline, then compare against primitive streams if the API is convenient or workload characteristics show a benefit.

## 9. Avoiding Loss of Semantics When Replacing Wrappers with Primitives

A serious mistake is treating the conversion from `Integer[]` to `int[]` as merely a type change.

### 9.1. Null and Default Values

In many systems, a `null` `Integer` means "no data yet," whereas `0` is a real value. Never replace all `null`s with `0` unless the contract permits it.

You can separate **value** and **presence**:

~~~java
import java.util.BitSet;

int[] temperatureTenths = {235, 0, 241, 0};
BitSet present = new BitSet(temperatureTenths.length);

present.set(0);
present.set(2);

for (int i = 0; i < temperatureTenths.length; i++) {
    if (!present.get(i)) {
        System.out.println("missing");
    } else {
        System.out.println(temperatureTenths[i] / 10.0);
    }
}
// 23.5, missing, 24.1, missing
~~~

`BitSet` can encode presence efficiently when managing many flags, though it is also an object with its own operational cost. `boolean[]` or `byte[]` are alternatives depending on access patterns. Do not assume `boolean[]` always occupies exactly one byte per element on every JVM, as its physical representation is implementation-dependent.

### 9.2. Domain Limits and Overflow

For example, product codes might exceed `Integer.MAX_VALUE`: putting them into `int[]` breaks validity. Prices might exceed `int` yet fit in `long`. Type selection must be based on **units and value domains**, not just byte savings.

~~~java
int a = 2_000_000_000;
int b = 2;

// int overflowed = a * b; // Overflows int without throwing an exception.
long correct = (long) a * b;
System.out.println(correct); // 4000000000

long checked = Math.multiplyExact((long) a, b);
System.out.println(checked); // 4000000000
~~~

Cast to `long` **before multiplying**. Writing `(long) (a * b)` is too late because the `int` multiplication may already have overflowed.

### 9.3. IDs, Order, and Columns Must Stay Aligned

With SoA, `ids[i]`, `quantities[i]`, and `prices[i]` must belong to **the same transaction**. Filtering one column while leaving the others untouched can produce a valid total attributed to the wrong customer.

If identities are strings, you can keep `String[] ids` or an ID-to-index table while the hot scan uses only primitive columns. When using `Map<String, Integer>`, the index values are boxed as `Integer` on the **ID lookup path**; that can be completely reasonable if the hot path is scanning numbers continuously rather than looking up IDs element by element.

## 10. Array Ownership: `final` Does Not Mean Immutable Elements

In Java:

~~~java
final int[] numbers = {1, 2, 3};
numbers[0] = 99; // Valid: final prevents reassigning the reference, not locking elements.
~~~

`private final int[] data` also does not guarantee immutability if a method returns the raw array or the constructor retains a mutable array from the caller.

~~~java
final class UnsafeSeries {
    private final int[] values;

    UnsafeSeries(int[] values) {
        this.values = values; // Retains alias to caller's array.
    }

    int[] values() {
        return values;        // Leaks mutable alias.
    }
}
~~~

The caller can mutate elements before or after passing the array to this class, corrupting a snapshot that readers expect to be immutable.

A safer boundary:

~~~java
final class IntSeries {
    private final int[] values;

    IntSeries(int[] source) {
        this.values = source.clone(); // Does not retain input alias.
    }

    int size() {
        return values.length;
    }

    int get(int index) {
        return values[index];
    }

    int[] copyValues() {
        return values.clone(); // Does not return internal buffer.
    }

    long sum() {
        long total = 0;
        for (int value : values) {
            total = Math.addExact(total, value);
        }
        return total;
    }
}
~~~

`IntSeries` manages an internal mutable array while **exposing no write access** through its API. Provided no other write path exists, readers can treat it as a stable value. That is **immutability by contract**, not Java turning arrays into an immutable type.

Other valid options:

- **Exclusive owner** allowed to mutate `int[]` in place during a processing phase before publishing results.
- **Copy-on-write** when older snapshots must be preserved.
- **Double buffering** with a read array and a write array swapped at a barrier.
- **Read-only view via API** without exposing raw arrays.

Copying arrays costs `O(n)`, so not every getter needs to clone if module architecture strictly enforces ownership. However, across untrusted boundaries, never compromise snapshot contracts just to skip a clone.

## 11. Converting from List to Arrays: The Cost Does Not Vanish

If initial data arrives from an ORM, JSON, or an API as `List<Purchase>`, creating primitive columns requires:

1. Iterating over source objects.
2. Validating business rules and numeric types.
3. Allocating the arrays.
4. Copying the needed fields.
5. Building `ID ↔ slot` mappings if needed.
6. Managing the lifecycles of source data and projections.

A rough cost model:

\[
T_{\text{record}}
\approx K \times T_{\text{scan-records}}
\]

\[
T_{\text{columns}}
\approx T_{\text{convert}}
+ K \times T_{\text{scan-columns}}
+ T_{\text{refresh}}.
\]

Here `K` is the number of scans over **the same snapshot**, and `T_refresh` is the refresh cost when the source changes. These two expressions are only hypothesis-forming models: real costs also depend on GC, caches, record width, and cold query counts.

If `K = 1`, building SoA may cost more than running a single loop directly over `List<Purchase>`. If `K` is very large and each pass reads only a few fields, primitive arrays have a chance to pay back the conversion cost. If the source is already columnar or parsed directly into `long[]`/`int[]`, conversion overhead may not apply.

### Counting Passes Is Not Enough

Two scans can both have `O(n)` complexity, yet:

- One scan may traverse many objects and references.
- Another scan reads two or three contiguous numeric columns.
- Null checks, virtual calls, bounds checks, or branches can alter the execution path.
- The JIT may inline, eliminate bounds checks, or vectorize in certain cases.
- Buffers may fit inside caches or spill beyond them.

Therefore, measure the **entire pipeline**, not just the source loop count.

## 12. 1D Arrays, Multidimensional Arrays, and Flat Layouts

In Java, `int[][]` is an **array of references to sub-arrays**, not a rectangular matrix guaranteed to sit in one contiguous block of integers.

~~~java
int[][] matrix = new int[3][4];

matrix[0][0] = 7;
// Rows matrix[0], matrix[1], matrix[2]
// are separate int[] objects.
~~~

If a task needs to scan all elements sequentially and the shape does not change, it can be stored flat:

~~~java
final class FlatIntGrid {
    private final int rows;
    private final int cols;
    private final int[] values;

    FlatIntGrid(int rows, int cols) {
        if (rows <= 0 || cols <= 0) {
            throw new IllegalArgumentException("Invalid dimensions");
        }
        this.rows = rows;
        this.cols = cols;
        this.values = new int[Math.multiplyExact(rows, cols)];
    }

    private int index(int row, int col) {
        if (row < 0 || row >= rows || col < 0 || col >= cols) {
            throw new IndexOutOfBoundsException();
        }
        return row * cols + col;
    }

    void set(int row, int col, int value) {
        values[index(row, col)] = value;
    }

    int get(int row, int col) {
        return values[index(row, col)];
    }
}
~~~

A flat layout makes row-major order and contiguous positions explicit, but requires managing index math, bounds, and types manually. For very sparse matrices, allocating `rows × cols` elements can be wasteful; consider sparse structures instead of forcing everything into dense arrays.

**Do not turn "flat arrays are good for locality" into a rule for every calculation.** An algorithm reading column-wise over row-major data takes large strides; choose the layout according to the actual access pattern.

## 13. Concurrent Processing: Local First, Reduce Later

Primitive arrays can support chunked processing. An ownership-safe pattern:

- Partition data into **non-overlapping** index ranges or let workers **read** from a shared stable snapshot.
- Each worker uses a **local accumulator variable**.
- Once workers finish, the coordinator thread collects and reduces the results.
- Never let multiple workers mutate the same accumulator slot without proper synchronization.

Illustrative example with `ExecutorService`; `Future<Long>` boxes **one result per chunk**, unlike boxing every element across one million values:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

static long parallelSum(
    int[] values,
    int workerCount,
    ExecutorService executor
) throws InterruptedException, ExecutionException {
    if (workerCount <= 0) {
        throw new IllegalArgumentException("workerCount must be positive");
    }

    // Ceiling division without (n + workerCount - 1)
    // to avoid overflow when n is very large.
    int n = values.length;
    int chunkSize = Math.max(
        1, n / workerCount + (n % workerCount == 0 ? 0 : 1)
    );

    List<Future<Long>> tasks = new ArrayList<>();

    for (int from = 0; from < n;) {
        final int begin = from;
        final int end = (int) Math.min((long) n, (long) begin + chunkSize);
        tasks.add(executor.submit(() -> {
            long subtotal = 0L;
            for (int i = begin; i < end; i++) {
                subtotal += values[i];
            }
            return subtotal;
        }));
        from = end;
    }

    long total = 0L;
    for (Future<Long> task : tasks) {
        total = Math.addExact(total, task.get());
    }
    return total;
}
~~~

This snippet is a **method to place inside a Java class**, not a standalone program. The `ExecutorService` is created and shut down by the caller; never create a new pool per summation. Because `Future` tasks complete before `get()`, the coordinator thread has proper synchronization/visibility boundaries. However, **the `values` source must not be concurrently mutated** while tasks read; a `final` or supposedly read-only array that is still mutated via an alias breaks the assumption.

For small arrays, the overhead of submitting/starting tasks, creating `Future` objects, and reducing sums can outweigh the benefits. For very large arrays, the program may be memory-bandwidth bound, so adding more workers will not necessarily make it faster. Parallelizing also has to respect chunk sizing, fairness, and actual core/pool counts.

### If Multiple Workers Write to an Array

Disjoint indexes are a helpful condition, but you must also consider shared resources, publication order, and the Java Memory Model. Workers must not write `position[i]` while another worker reads that same slot without an explicit **happens-before** relationship. Computing local results and merging in a single owner is easier to reason about.

If multiple workers concurrently update the same counter or array slot, appropriate mechanisms are required—locks, atomics, thread-local reductions, or partitioned write ownership. Marking an array reference `volatile` does not automatically turn individual `int[]` elements into atomic counters.

## 14. JIT, GC, SIMD: Opportunities and Limits in Java

### What Can the JIT Help With?

Modern JVMs often use JIT compilation to optimize hot methods:

- **Inlining:** reduces call overhead for small methods in suitable cases.
- **Escape analysis / scalar replacement:** sometimes eliminates allocations of objects that do not need independent existence.
- **Bounds-check elimination:** eliminates certain index checks when provably safe.
- **Loop optimization / unrolling:** restructures loop forms.
- **Auto-vectorization:** on some JVMs/architectures and access patterns, may use vector instructions, though not guaranteed.

Primitive arrays provide a predictable representation for numeric scans, but **merely changing `Integer[]` to `int[]` does not automatically emit SIMD instructions**. The compiler must also respect data dependencies, overflow possibilities, floating-point semantics, and branches.

### GC Can Help or Skew Measurements

If an older approach created many short-lived wrappers, GC may collect them efficiently in some scenarios; if wrappers survive with many references, heap footprint and tracing overhead can be larger.

Primitive arrays are not scanned **element-by-element by GC as object references** because their elements are not references. However, **the array object itself is still allocated on the heap and managed by GC**. If the program repeatedly allocates and discards very large arrays, allocation and GC can still become a problem.

Do not state "primitive arrays are never GC'd" or "the JVM always allocates wrappers" as universal rules.

### Data Near the CPU and the ECS Model

In **Entity–Component–System (ECS)**, a `MovementSystem` can store `x[]`, `y[]`, `vx[]`, and `vy[]` as `float[]` or `double[]` arrays and scan elements contiguously. This separates movement data from per-entity metadata or behavior.

**Batch processing** applies the same principle: group elements of matching types and operations to process in a single loop, avoiding unnecessary object lookups. When the runtime supports appropriate vectorization, the model may leverage **SIMD**, though it must be measured. **SoA does not replace** entity ID management, slot mapping, ownership, and structural-change consistency.

## 15. Benchmarking: Measuring Fairly with JMH

A naive microbenchmark like wrapping `System.nanoTime()` around a single loop is easily skewed because:

- The JIT has not warmed up or changes optimization tiers mid-run.
- GC, class loading, CPU frequency scaling, and background tasks interfere.
- The compiler may dead-code-eliminate computations whose results go unused.
- Datasets are too small, stay cache-resident, or run too few iterations.
- The two candidates do not perform the **exact same work**.
- Data-creation time is included for one side but excluded for the other.

For Java, **JMH (Java Microbenchmark Harness)** is a dedicated tool for microbenchmarking. It requires the JMH dependency and proper runner configuration; the code below illustrates benchmark structure and is **not an already-executed benchmark result**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class PrimitiveVsBoxedBenchmark {

    @Param({"1024", "65536", "1048576"})
    public int size;

    private int[] primitive;
    private Integer[] boxedArray;
    private List<Integer> boxedList;

    @Setup(Level.Trial)
    public void setup() {
        primitive = new int[size];
        boxedArray = new Integer[size];
        boxedList = new ArrayList<>(size);

        for (int i = 0; i < size; i++) {
            int value = i + 1_000; // Avoid testing solely small cached values.
            primitive[i] = value;
            boxedArray[i] = Integer.valueOf(value);
            boxedList.add(Integer.valueOf(value));
        }
    }

    @Benchmark
    public long sumPrimitive() {
        long sum = 0L;
        for (int x : primitive) {
            sum += x;
        }
        return sum;
    }

    @Benchmark
    public long sumBoxedArray() {
        long sum = 0L;
        for (Integer x : boxedArray) {
            sum += x;
        }
        return sum;
    }

    @Benchmark
    public long sumBoxedList() {
        long sum = 0L;
        for (Integer x : boxedList) {
            sum += x;
        }
        return sum;
    }
}
~~~

### Interpreting Results Correctly

This benchmark measures **scanning pre-built data**. `@Setup` performs allocation and boxing before the timed loop; therefore, **its results alone cannot measure array construction or `Integer` creation costs**. To compare the full pipeline, run separate measurements for converting sources into representations, live heap bytes, allocation rate, and GC activity.

An experiment report should include:

| Measurement Dimension | Recommendation |
| --- | --- |
| Dataset size | 1,024; 65,536; 1,048,576, and application-representative sizes |
| Work performed | Identical `long` summation, identical data values |
| Representations | `int[]`, `Integer[]`, `ArrayList<Integer>`, record projection if applicable |
| Creation cost | Time and allocations to build or convert data |
| Scan cost | Latency/throughput with warm-up and multiple iterations |
| GC | Allocation rate, GC pauses, object count, and live heap |
| Environment | JVM vendor/version, GC, CPU, memory, runtime flags |
| Correctness | All variants return the exact same sum |
| Stability | Median, variance/percentiles, and multiple forks |
| Real pipeline | Total time from source ingestion to final output/response |

You can also inspect JFR or allocation, CPU, and cache profilers (if supported by hardware and tools). A faster loop that requires building an expensive projection on every request can increase **end-to-end latency**.

**Measurement lesson:** start with a clear, correct baseline. Never treat a single microbenchmark number as proof that similar structures will be faster on every JVM or in every application.

## 16. When You Should Not Force Primitive Arrays

Primitive arrays are a strong tool, but carry design costs:

1. **Very small datasets:** object overhead is usually negligible compared to code readability and maintainability.
2. **Reading nearly every field of an entity:** a record/class may be more convenient and offer better locality than joining multiple columns.
3. **Missing/null data:** requires extra bitmaps/flags or empty-value contracts; never blindly turn `null` into `0`.
4. **Very sparse or volatile IDs:** indexing arrays directly by ID wastes memory and requires mappings or different structures.
5. **Frequent inserts/deletes/reorders:** multiple columns and `id → slot` mappings must update together; maintaining invariants can become expensive.
6. **API data processed only once:** building SoA just for a single scan can increase total work.
7. **Asynchronous or I/O-bound bottlenecks:** optimizing a CPU loop may barely affect latency.
8. **Need a rich collection API:** keep lists at the boundary and build projections only for critical numeric work.
9. **Unclear data ownership:** leaking mutable arrays across modules causes worse bugs than allocation savings are worth.
10. **No representative benchmark:** cache intuition alone does not justify rewriting a complex data model.

A practical combination is keeping `List<Purchase>`/records as the **business model** and building `PurchaseColumns` **only for reporting or high-volume batch processing**. This creates a clean boundary: data stays testable, projections do not alter semantics, and compute layers choose suitable layouts.

## 17. Applied Exercises

**Exercise 1 — Distinguishing boxing from indirection.** Given `int[]`, `Integer[]`, `ArrayList<Integer>`, and `Purchase[]` (a record with an `int quantity` field), identify which structures require `Integer` wrappers and which hold **object references** while keeping primitive fields. Why is `Purchase[]` not equivalent to `int[]`?

**Exercise 2 — Nullability.** A legacy API uses `Integer[]` to store temperatures multiplied by 10, where `null` means "no sample." Convert it to `int[]` combined with `BitSet` or a flag array while distinguishing `0` from missing. Write a test where all elements are missing.

**Exercise 3 — Payload arithmetic.** For one million elements, compute the element byte count of `int[]`, `long[]`, and `byte[]`. If `Integer[]` uses 4-byte references, how many bytes is **just the reference array**? Why can't that number be used as total heap usage?

**Exercise 4 — Overflow-free totals.** Given `quantity = 2_000_000_000` and `unitPriceVnd = 2`, compare `(long) (quantity * 2)` with `(long) quantity * 2`. Write a version using `Math.multiplyExact` and test data exceeding `long` bounds.

**Exercise 5 — Protecting columnar representations.** From the four transactions in Section 5, construct `ids[]`, `quantities[]`, `pricesVnd[]`, and `paidFlags[]`. Verify the paid-only total is **650,000 VND**. Then reorder one column without reordering the others, and explain how results become wrong or misattributed.

**Exercise 6 — Tracing autoboxing.** Write two versions summing one million numbers: one using `int[]`, one using `List<Integer>`. Identify where type conversions can occur during insertion and reading. Use JMH to measure the scan, then measure data-creation cost separately.

**Exercise 7 — Array ownership.** A constructor accepts `int[]` and a getter returns the internal array directly. Write two tests proving the caller can corrupt data before or after object construction. Then refactor using cloning or a non-leaking API and analyze the copy cost.

**Exercise 8 — 2D representations.** Given an `int[][]` matrix and a flat `int[]` of the same dimensions, write functions to sum row-wise and column-wise. Explain why access order and memory structure must be evaluated; do not claim one structure is always faster without measuring.

**Exercise 9 — Concurrency.** Partition a one-million-element `int[]` into four ranges. Each worker returns `long subtotal` and the coordinator merges them. Compare this against multiple workers updating an unsynchronized shared `total`. Why doesn't adding more workers solve a memory-bandwidth limit?

**Exercise 10 — When not to use projections.** A system receives 100 records per request, computes a sum once, and discards the data. Build a cost table comparing `List<Purchase>` vs. `PurchaseColumns`. Propose measurements to guide the decision, including keeping the original design.

## Key Takeaways

**Primitive arrays let Java store numeric elements directly and contiguously in the array element region, avoiding per-element wrapper storage and reducing indirection on many processing paths.** `Integer[]` and `ArrayList<Integer>` carry different reference, boxing, and nullability semantics than `int[]`. Still, the JIT may eliminate some allocations; actual GC behavior, object layout, and performance depend on the JVM and workload.

Start with the **data contract**: units, value domain, nullability, IDs, ordering, versions, and write ownership. Use records and lists where they make business APIs clear; use `int[]`, `long[]`, `double[]`, or SoA columns when high-volume processing genuinely benefits from locality, batching, or SIMD opportunities. **Measure projection construction, scanning, synchronization, and GC costs** before changing architecture. That is how Data Oriented Programming balances **correctness, clarity, and performance**, rather than chasing a single data type everywhere.
