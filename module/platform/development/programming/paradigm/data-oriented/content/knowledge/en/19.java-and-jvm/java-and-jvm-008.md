# Escape Analysis and Temporary Allocation Elimination

Imagine a service processing millions of entity positions in a loop. To keep code readable, a developer creates intermediate `Vector2` objects when adding two vectors:

```java
record Vector2(double x, double y) {}

static double squaredLength(
        double x, double y, double dx, double dy
) {
    Vector2 original = new Vector2(x, y);
    Vector2 delta = new Vector2(dx, dy);
    Vector2 next = new Vector2(
            original.x() + delta.x(),
            original.y() + delta.y()
    );

    return next.x() * next.x()
            + next.y() * next.y();
}
```

Looking at the source code, every call contains three `new` expressions. Does the JVM necessarily have to allocate three real objects on the heap and hand them to the garbage collector?

**Not necessarily.** Under certain conditions, the JVM's optimizing compiler can prove these objects never need to exist as independently observable instances. Their `x` and `y` fields can then be replaced by scalar values in intermediate representations or CPU registers, and **the allocations are eliminated**. A foundational technique behind this is **escape analysis**, often paired with **scalar replacement**.

However, this capability is **not a guarantee for every `new`**, does not mean Java simply "allocates objects on the stack," and does not justify allocating objects carelessly inside hot loops. Optimization effectiveness depends on the JVM, JDK version, JIT, inlining success, actual execution paths, and whether an object can be observed or shared.

This lesson belongs to the **Java and JVM** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We will analyze escape analysis, object lifetimes, locality and GC impacts, limits of JIT optimization, and how to measure before deciding to move from object-oriented representations to primitive arrays, SoA, batching, or ECS.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **heap allocation**, **TLAB**, **escape analysis**, **scalar replacement**, and **allocation elimination** as distinct concepts.
2. Distinguish non-escaping objects from objects returned, stored in fields, placed in collections, or published to other threads.
3. Understand why **method inlining** lets an object appear to "escape a method" in source yet still be eliminated across call boundaries.
4. Recognize factors that inhibit optimization: aliasing, object identity, callbacks, dynamic dispatch, publication, and complex control flow.
5. Understand the relationship between escape analysis, lock elimination, and concurrency models, while avoiding the misconception that the JIT can omit required synchronization.
6. Write Java 17 code with temporary objects alongside a primitive variant to reason about optimization potential.
7. Design measurements using **JMH**, **JFR**, and GC metrics without confusing benchmarks with guaranteed proof of specific machine code.
8. Evaluate when primitive arrays/SoA/ECS still pay off even when the JVM eliminates temporary allocations.
9. Avoid premature object pooling or complex data-structure rewrites based solely on guesswork.
10. Frame optimization decisions within total costs across **CPU, memory bandwidth, cache, allocation, GC, and code clarity**.

## 2. Heap Allocation on the JVM Does Not Equal a Slow Operation

An expression:

```java
Point p = new Point(3.0, 4.0);
```

has the semantics of creating a new `Point` instance. Yet actual execution cost varies by situation:

- The object may allocate very quickly inside a thread-local heap region.
- Short-lived objects may be collected cheaply in the young generation.
- The JIT may optimize field reads and writes.
- If proven unnecessary as a materialized instance, the JIT may **eliminate the allocation**.
- If the object survives past the method or crosses system boundaries, real allocation may still be required.

Never attach a fixed heavy penalty to every `new` keyword. Conversely, if a loop materializes millions of observable objects, they still put pressure on memory, caches, and GC.

### 2.1. What Is a TLAB?

A **Thread-Local Allocation Buffer (TLAB)** is an allocation region inside the **heap** dedicated to a thread for fast object allocation in many JVMs and collectors.

Conceptual diagram:

```text
JVM managed heap
    |
    +-- TLAB region for thread A
    |       +-- object A1
    |       +-- object A2
    |
    +-- TLAB region for thread B
    |       +-- object B1
    |
    +-- other heap regions
```

In favorable cases, allocation is close to a pointer bump and bounds check inside the TLAB. This does **not** make allocation free: objects still occupy memory, may need zeroing/initialization, and affect GC if materialized.

**A TLAB is not the stack.** Objects allocated in a TLAB are still heap objects. Confusing these two concepts easily leads to false conclusions about escape analysis.

### 2.2. Costs Must Be Measured Holistically

A hot path can incur costs from:

```text
Total =
    CPU computation
  + memory / cache accesses
  + allocation and initialization
  + GC and memory management
  + synchronization / thread contention
  + I/O or downstream systems
```

Even if a code change reduces allocated objects, it can still run slower if it introduces extra lookups, branches, array copies, or blocks inlining.

## 3. What Question Does Escape Analysis Answer?

Escape analysis is a family of analyses determining **whether an object can be observed or used outside the scope currently being optimized by the compiler**.

Intuition:

- An object used purely locally to compute a value with no surviving reference: strong candidate to avoid materialization.
- An object stored in a long-lived object's field, a returned collection, or published through a shared reference: may need to exist for external access.
- An object returned from a method: it "escapes the method" in source code, yet **may not escape the combined code after inlining**.
- An object passed to another method: the compiler must know whether that callee retains, returns, or publishes the reference.

**Escape** is about **reference paths and observability**, not simply whether a method contains `return`.

### 3.1. Example of a Purely Local Object

```java
record Pair(int left, int right) {}

static long compute(int x, int y) {
    Pair p = new Pair(x, y);
    return (long) p.left() * p.right();
}
```

If the JIT sees what the constructor and accessors do, and no identity-observing or reference-storing behavior occurs, it can transform the logic into something equivalent to:

```java
static long computeOptimizedForm(int x, int y) {
    return (long) x * y;
}
```

This is an **illustrative model of an achievable optimization result**, not a promise that the JVM rewrites code in this exact form every time.

### 3.2. Example Escaping Through a Field

```java
final class Holder {
    private Pair value;

    void remember(int x, int y) {
        value = new Pair(x, y);
    }

    Pair current() {
        return value;
    }
}
```

`Pair` is stored in `Holder.value`. If `Holder` survives or can be observed elsewhere, the `Pair` instance generally needs a representation outliving the `remember` call.

The JIT might still optimize more broadly if neither `Holder` nor `Pair` escapes a larger scope after inlining; **never judge escape from a single method without considering callers**.

### 3.3. Example Published Elsewhere

```java
static volatile Object published;

static void publish(int x, int y) {
    published = new Pair(x, y);
}
```

The reference is written to a `volatile` field readable by other threads. The object has **observable identity and lifetime**; publication semantics must be preserved.

You cannot assume an object is eliminated merely because it is constructed locally. Escape analysis must respect all valid observation paths.

### 3.4. Example Returning an Object to a Caller

```java
static Pair makePair(int x, int y) {
    return new Pair(x, y);
}

static long usePair(int x, int y) {
    Pair p = makePair(x, y);
    return p.left() + (long) p.right();
}
```

Inside `makePair`, the instance is **returned**. However, if the JIT inlines `makePair` into `usePair`, it can prove `p` does not escape `usePair` and eliminate the allocation.

If `makePair` is called by an API where the caller stores the `Pair` long-term, the outcome differs. **The same method can be optimized differently at different call sites.**

## 4. Three Conceptual Levels of Escape

In compiler literature and mental models, we often see rough categories:

| Intuitive Level | Meaning | Example |
| --- | --- | --- |
| **No escape from optimization scope** | Used only for local computation | `Pair` fields are read and discarded |
| **Arg/caller escape** | Passed across a call boundary | Object passed into an un-inlined helper |
| **Global/thread escape** | Retained where visible outside processing scope | Stored in static or shared field |

This is a **learning model**, not a public API with guaranteed identical classification across JVMs. Implementations use their own analyses and algorithms.

An object can:

- Semantically not escape, yet fail compiler proof.
- Escape **one method**, yet not escape **an inlined call chain**.
- Not escape a **thread**, yet still need to exist for use across multiple methods on that thread.

**Non-escaping is an enabling condition, not automatic proof that allocation was eliminated.**

## 5. Where Does Escape Analysis Fit in the JVM Pipeline?

Java source compiles to bytecode:

```text
Java source
     |
     v
javac -> .class bytecode
     |
     v
JVM interpreter / compilation tiers
     |
     v
Runtime profiling and hot method detection
     |
     v
JIT compilation and call-site inlining
     |
     v
Reference-flow analysis, object & scalar optimizations
     |
     v
Optimized machine code (when conditions permit)
```

This diagram is conceptual. **Exact pass ordering and implementation mechanics are not identical across all JDKs or JVMs**.

### 5.1. C2, C1, and Other Runtimes

On many modern **HotSpot Server VM** builds, the top-tier **C2** compiler performs optimizations tied to escape analysis, scalar replacement, and lock elimination. During startup, code may execute in the interpreter and lower JIT tiers, so performance behavior can change significantly after warm-up.

Do not assume:

- The JIT has already optimized on the first call.
- Every JVM runs the same escape analysis algorithm.
- Every JDK release eliminates the same set of allocations.
- Using `record` or `final` signals the object will definitely vanish.
- Enabling a JVM flag guarantees all non-escaping allocations disappear.

If targeting another JVM or compiler backend, measure directly in that environment.

### 5.2. Profiling and Speculative Optimization

The JIT uses runtime profiles to inline frequent call sites. If those assumptions break later, the JVM can **deoptimize** back to a more conservative execution tier.

Thus, steady-state allocation rate after warm-up can differ from:

- Initial application startup runs.
- Rarely executed cold paths.
- When a new runtime subtype appears at a polymorphic call site.
- During deoptimization/recompilation phases.

**A brief benchmark does not capture an application's full lifecycle.**

## 6. Inlining and Escape Analysis Usually Go Together

Opportunities to eliminate temporary objects typically arise once the compiler sees **both where an object is created and where it is consumed**.

Example:

```java
record Vec2(double x, double y) {
    Vec2 add(Vec2 other) {
        return new Vec2(
                x + other.x(),
                y + other.y()
        );
    }

    double lengthSquared() {
        return x * x + y * y;
    }
}
```

Caller:

```java
static double step(
        double x, double y, double dx, double dy
) {
    Vec2 base = new Vec2(x, y);
    Vec2 change = new Vec2(dx, dy);
    Vec2 moved = base.add(change);
    return moved.lengthSquared();
}
```

Once the constructor, `add`, and accessors inline, the compiler sees the underlying primitive fields and confirms none of the objects are stored or returned for external observation.

An optimized form may resemble:

```java
double nx = x + dx;
double ny = y + dy;
return nx * nx + ny * ny;
```

**This does not prove the code actually ran scalarized.** Only appropriate disassembly, JIT diagnostics, or solid empirical observation provides stronger evidence.

### 6.1. When Inlining Is Limited

Factors that can restrict optimization opportunities:

- Methods that are too large or have complex branching.
- **Polymorphic** call sites with many distinct implementations.
- Callbacks or lambdas passing through deep abstraction layers.
- Objects passed to native methods or un-analyzable/un-inlined libraries.
- Recursion or complex object graphs.
- Objects stored into long-lived collections.
- Exception boundaries, synchronization, or object identity demands restricting compiler freedom.
- JIT compilation budgets.

These are **risk factors**, not absolute prohibitions: a runtime may optimize some patterns and skip others.

## 7. What Is Scalar Replacement?

**Scalar replacement** is the technique of replacing an object with its individual field/component values when the compiler proves the object does not need to be observed as an entity with independent identity.

Logical code:

```java
record Pixel(int red, int green, int blue) {}

static int brightness(int r, int g, int b) {
    Pixel pixel = new Pixel(r, g, b);
    return pixel.red()
            + pixel.green()
            + pixel.blue();
}
```

The compiler may internally represent this roughly as:

```text
pixel.red   -> r
pixel.green -> g
pixel.blue  -> b

brightness = r + g + b
```

In that case, allocation may **never happen on the hot path**.

### 7.1. Scalar Replacement Is Not "Stack Allocation"

Compare these two statements:

**Incorrect or misleading:**

> "The JVM sees the object does not escape, so it moves the object onto the stack."

**More accurate:**

> "The JIT can prove an object never needs to be materialized, replace its fields with scalar values, and eliminate the allocation."

There is an important difference:

- **Stack allocation:** an object or memory block with some layout is still allocated on the stack.
- **Allocation elimination:** no physical instance needs to exist on the hot path at all; values can live in CPU registers, scalar stack slots, or even be constant-folded away.

Never promise that non-escaping Java objects are moved onto the stack. For modern HotSpot, **scalar replacement and allocation elimination** describe what happens much more accurately.

### 7.2. When Materialization Is Required

If an execution path requires the object to exist to preserve Java semantics, the JIT must maintain behavior. Speculative optimizations can require **re-materializing the object upon deoptimization**, or avoiding the optimization for that object altogether.

Developers must never rely on an object "disappearing" to alter exception behavior, identity, or synchronization logic.

## 8. Allocation Elimination Differs from Dead-Code Elimination

Two different optimizations can make allocations disappear.

### 8.1. Object Used but Scalarizable

```java
static int used(int x) {
    Box box = new Box(x);
    return box.value() * 2;
}
```

The logical object computes a needed value; scalar replacement preserves the result while removing the allocation.

### 8.2. Entire Computation Has No Observable Effect

```java
static void unused() {
    Box box = new Box(123);
}
```

If the constructor has no side effects and the object cannot be observed, the compiler can remove the **entire** object-creation expression. That is **dead-code elimination**, not necessarily escape analysis.

In a benchmark that constructs objects without consuming any result, the JIT may eliminate **all the work being measured**, yielding near-zero timings.

### 8.3. Constructors with Side Effects

```java
static long createdCount;

record LoggedItem(int value) {
    LoggedItem {
        createdCount++;
    }
}
```

This pattern illustrates an idea (real static mutable state would also require thread safety). More importantly: the compiler **must not drop observable side effects** like incrementing a counter simply because the object does not escape. It can eliminate the allocation while still preserving all required program effects.

Eliminating an object does not mean skipping instructions inside its constructor.

## 9. When Must an Object Retain Observable Identity or Lifetime?

Certain operations make replacing an object with scalars difficult or impossible:

### 9.1. Objects Retained in Long-Lived Collections

```java
List<Vec2> positions = new ArrayList<>();

for (int i = 0; i < count; i++) {
    positions.add(new Vec2(i, i * 2.0));
}
```

If the list continues to be used or returned and each element's identity/values must persist, the JVM usually has to store representations for those elements. Never assume objects in a long-lived graph are "temporary" just because they were allocated inside a loop.

### 9.2. Object Identity

```java
Object object = new Object();
int hash = System.identityHashCode(object);
```

Demanding identity, monitors, or similar operations can restrict scalar replacement. Do not claim **every** `identityHashCode` call blocks escape analysis in all JDKs; compilers may have special cases. Still, it makes proving "this object needs no identity" substantially harder.

### 9.3. Objects Published to Other Threads

```java
private static volatile Vec2 latest;

static void publish(Vec2 value) {
    latest = value;
}
```

Other readers can retain the reference and inspect the object later. The compiler must preserve publication semantics, memory visibility, and the object graph.

### 9.4. Native Calls, Reflection, and Dynamic APIs

When an object passes into an API whose side effects the compiler cannot inspect, it must remain conservative. Reflection, JNI/native calls, and certain callbacks are key cases to watch.

**Conclusion:** not escaping a method to human eyes is **not enough**; examine observability across the whole program.

## 10. Escape Analysis and Lock Elimination

Java supports synchronizing on an object's monitor:

```java
final class LocalCounter {
    private int value;

    synchronized void addOne() {
        value++;
    }

    synchronized int value() {
        return value;
    }
}
```

If each call allocates a local `LocalCounter` and never exposes the reference:

```java
static int countLocally(int times) {
    LocalCounter counter = new LocalCounter();

    for (int i = 0; i < times; i++) {
        counter.addOne();
    }
    return counter.value();
}
```

The JIT **may** prove this instance's monitor faces no contention from other threads and eliminate redundant lock operations, and even scalarize the object under suitable conditions.

### 10.1. Lock Elimination Must Not Break the Java Memory Model

If an object is genuinely shared across threads, lock elimination must preserve synchronization relationships and observable behavior. The JIT is forbidden from "optimizing" away a required happens-before constraint.

**Never substitute escape analysis for safe concurrent design.**

### 10.2. Never Add `synchronized` Assuming the JIT Will Remove It

Even for local objects, the compiler does not guarantee lock elimination. Use synchronization when contracts require it, and omit it when ownership proves it unnecessary—never rely on the JIT to rescue flawed designs.

## 11. Complete Java 17 Example: Non-Escaping, Returning, and Publishing

The following program shows several patterns with verifiable outputs:

- `localTemporary` creates `Vec2` instances used only to compute a number.
- `returnVector` returns an object, potentially escaping the callee.
- `consumeReturned` immediately consumes the returned object; after inlining it still **has a chance** for scalar replacement.
- `sumWithTemporaryPair` creates an `IndexedValue` per element and reads its two fields.
- `retainVectors` stores `Vec2` in a list so values persist after the loop.
- `publishVector` publishes an object via a `volatile` field.
- `localCounter` illustrates a monitor on a purely local instance.

**This demonstrates semantics and optimization opportunities, not proof that allocations were eliminated.** It runs on standard Java 17 without special JIT flags.

Save as `EscapeAnalysisDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class EscapeAnalysisDemo {
    private EscapeAnalysisDemo() {}

    public record Vec2(double x, double y) {
        public Vec2 add(Vec2 other) {
            Objects.requireNonNull(other, "other");

            return new Vec2(
                    x + other.x(),
                    y + other.y()
            );
        }

        public double squaredLength() {
            return x * x + y * y;
        }
    }

    public record IndexedValue(int index, int value) {}

    public static final class LocalCounter {
        private int value;

        public synchronized void increment() {
            value++;
        }

        public synchronized int get() {
            return value;
        }
    }

    // Published to other readers via shared field.
    private static volatile Vec2 published;

    public static double localTemporary(
            double x, double y,
            double dx, double dy
    ) {
        Vec2 base = new Vec2(x, y);
        Vec2 change = new Vec2(dx, dy);
        Vec2 next = base.add(change);
        return next.squaredLength();
    }

    public static Vec2 returnVector(
            double x, double y
    ) {
        return new Vec2(x, y);
    }

    public static double consumeReturned(
            double x, double y
    ) {
        Vec2 value = returnVector(x, y);
        return value.squaredLength();
    }

    public static long sumWithTemporaryPair(
            int[] values
    ) {
        long total = 0L;

        for (int i = 0; i < values.length; i++) {
            IndexedValue pair =
                    new IndexedValue(i, values[i]);

            total += ((long) pair.index() + 1L)
                    * pair.value();
        }

        return total;
    }

    public static long sumWithPrimitives(
            int[] values
    ) {
        long total = 0L;

        for (int i = 0; i < values.length; i++) {
            total += ((long) i + 1L) * values[i];
        }
        return total;
    }

    public static List<Vec2> retainVectors(
            int count
    ) {
        if (count < 0) {
            throw new IllegalArgumentException(
                    "count must be non-negative"
            );
        }

        List<Vec2> result = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            result.add(new Vec2(i, i * 2.0));
        }

        return List.copyOf(result);
    }

    public static void publishVector(
            double x, double y
    ) {
        published = new Vec2(x, y);
    }

    public static Vec2 latestPublished() {
        return published;
    }

    public static int localCounter(int count) {
        if (count < 0) {
            throw new IllegalArgumentException(
                    "count must be non-negative"
            );
        }

        LocalCounter counter = new LocalCounter();
        for (int i = 0; i < count; i++) {
            counter.increment();
        }
        return counter.get();
    }

    public static void main(String[] args) {
        double local = localTemporary(
                3.0, 4.0, 1.0, 2.0
        ); // (4,6): squared length = 52

        double consumed = consumeReturned(
                3.0, 4.0
        ); // squared length = 25

        int[] values = {3, 5, -2};
        long objectTotal = sumWithTemporaryPair(values);
        long primitiveTotal = sumWithPrimitives(values);
        // 1*3 + 2*5 + 3*(-2) = 7

        List<Vec2> stored = retainVectors(3);
        // [Vec2(0,0), Vec2(1,2), Vec2(2,4)]

        publishVector(10.0, 20.0);
        Vec2 publishedResult = latestPublished();

        int counterValue = localCounter(5);

        if (local != 52.0
                || consumed != 25.0
                || objectTotal != 7L
                || objectTotal != primitiveTotal
                || stored.size() != 3
                || stored.get(2).y() != 4.0
                || publishedResult == null
                || publishedResult.x() != 10.0
                || publishedResult.y() != 20.0
                || counterValue != 5) {
            throw new AssertionError(
                    "Incorrect example result"
            );
        }

        System.out.println(
                "localTemporary = " + local
        );
        System.out.println(
                "consumeReturned = " + consumed
        );
        System.out.println(
                "both sums = " + objectTotal
        );
        System.out.println(
                "retained vectors = " + stored.size()
        );
        System.out.println(
                "published = " + publishedResult
        );
        System.out.println(
                "local counter = " + counterValue
        );
    }
}
```

How to run:

```bash
javac EscapeAnalysisDemo.java
java EscapeAnalysisDemo
```

Expected output:

```text
localTemporary = 52.0
consumeReturned = 25.0
both sums = 7
retained vectors = 3
published = Vec2[x=10.0, y=20.0]
local counter = 5
```

### 11.1. Reading the Optimization Opportunity Table

| Method | Reference Path | What May Happen |
| --- | --- | --- |
| `localTemporary` | `Vec2`s used only within computation | May be scalar-replaced after inlining |
| `returnVector` | Returns `Vec2` | May require object depending on caller |
| `consumeReturned` | Immediately reads `Vec2` and returns scalar | May be eliminated via inlining |
| `sumWithTemporaryPair` | `Pair` only has fields read in loop | Opportunity to eliminate many allocations |
| `sumWithPrimitives` | No `Pair` in source | Does not rely on EA for `Pair` |
| `retainVectors` | Stores `Vec2` in returned `List` | Values must exist to be read |
| `publishVector` | Writes reference to `volatile` field | Object can be observed outside method |
| `localCounter` | Counter lives only inside method | May scalarize/elide locks if compiler proves safety |

**Never turn this table into a promise about allocation counts.** It is conceptual escape analysis; actual outcomes must be measured per JVM, version, and workload.

### 11.2. Why Doesn't This Example Benchmark Inside `main`?

Calls inside `main` are far too few to ensure the JIT optimized hot paths. On a single execution, most methods may never reach top compilation tiers. Use `main` to **verify semantics**, then use JMH/JFR for performance.

### 11.3. Floating-Point Note in the Example

`Vec2` uses `double`. For independent per-element math preserving addition/multiplication order, semantics match. However, switching to FMA, vector reductions, or reordering additions across entities can change results because floating-point arithmetic is not strictly associative.

**Escape analysis cannot arbitrarily change Java's observable results.** Compiler optimizations must respect language semantics; changing the algorithm yourself is a separate decision.

## 12. `record` Does Not Mean a Zero-Allocation Value Type

Java `record` is very useful for expressing **concise, readable data contracts**:

```java
record Position(double x, double y) {}
```

It generates a class with components, accessors, constructor, and defined record behaviors. However:

- `record` is still a **reference class** in Java 17.
- `new Position(...)` semantically constructs an instance.
- Records can be stored in collections, returned, or published.
- The JIT **may** scalarize a non-escaping record, though it is not guaranteed.
- Records are only **shallowly immutable** if components reference mutable objects.

Example:

```java
record Snapshot(int[] values) {}

int[] values = {1, 2};
Snapshot snapshot = new Snapshot(values);

values[0] = 99;
// snapshot.values()[0] is now 99.
```

DOP design should distinguish **business value semantics** from **runtime execution as a reference object**. Using records clarifies APIs; choosing SoA for hot paths is an independent workload-driven decision.

### 12.1. `final` Is Also Insufficient

A `final` class tells the compiler there are no subclasses, yet does not prove instances never escape. Conversely, an instance of a non-`final` class can still be optimized if call sites and concrete types are sufficiently resolved.

**Do not try to "unlock EA" by marking every class `final` when it serves no design purpose.**

## 13. Non-Obvious Boxing and Temporary Objects

Wrappers and collections can allocate objects:

```java
List<Integer> numbers = new ArrayList<>();

for (int i = 0; i < count; i++) {
    numbers.add(i);
}
```

`Integer` is a reference type; autoboxing is semantically equivalent to `Integer.valueOf(i)`. Some wrapper values may be cached per API/runtime policy, so **not every element necessarily allocates a new `Integer`**.

Yet when the list is retained, every element remains a **reference**, not a contiguous `int` column. For hot numeric scans, `int[]` or specialized structures avoid boxing and indirection overhead.

### 13.1. `Optional`, Streams, and Lambdas

Abstractions like `Optional`, Stream pipelines, and lambdas make intent expressive. Some temporary objects may be eliminated by the JIT via inlining and escape analysis. However:

- Not every Stream operation fuses or scalarizes in every JDK.
- Pipelines may allocate intermediate state, iterators/spliterators, or lambda objects.
- Terminal operations vary in performance profile.
- Actual allocations must be measured at runtime.

**There is no rule that "Streams always allocate heavily and run slow" or "the JIT always eliminates all Stream overhead."**

### 13.2. Hidden Allocations and Captures

Example:

```java
int threshold = 10;
Predicate<Integer> predicate =
        value -> value > threshold;
```

A capturing lambda may store `threshold` in an object implementing the functional interface, depending on runtime lambda implementation. Still, the JIT can inline and eliminate it when used purely locally.

If the lambda is stored in a long-lived field/collection or passed outward, it may need to exist as a real reference. Never deduce exact allocation counts from `->` syntax without measuring.

## 14. Escape Analysis Does Not Replace Layout Optimization

Suppose a loop processes one million entities:

```java
List<Entity> entities;
for (Entity entity : entities) {
    result += entity.position().x()
            * entity.velocity().x();
}
```

If `entities`, `Position`, and `Velocity` are existing objects retained in collections, the primary issue may be **layout and locality**:

- Multiple references must be dereferenced.
- Objects may be scattered across the heap.
- The CPU may pull cache lines containing unused fields.
- Object headers and alignment bytes can add up significantly.
- The JIT **cannot eliminate objects that genuinely must exist and remain observable to other APIs**.

Meanwhile, SoA:

```java
double[] posX;
double[] velX;

double total = 0.0;
for (int i = 0; i < count; i++) {
    total += posX[i] * velX[i];
}
```

places numeric data in contiguous primitive arrays, often more favorable for caches and SIMD.

**Two different kinds of optimization:**

- Escape analysis: eliminates **unnecessary intermediate objects**.
- SoA/layout: improves how **long-lived data that must exist** is stored and accessed.

Even if EA eliminates every temporary `new Pair` in a hot loop, long-lived entity objects can still incur random-access costs.

## 15. AoS vs. SoA: When Does EA Help, and When Does It Not?

**Array of Structures (AoS)** at the Java level:

```text
Entity(101, Position(...), Velocity(...))
Entity(102, Position(...), Velocity(...))
Entity(103, Position(...), Velocity(...))
```

**Structure of Arrays (SoA):**

```text
ids[]       [101, 102, 103, ...]
posX[]      [1.0, 2.0, 3.0, ...]
posY[]      [...]
velX[]      [...]
velY[]      [...]
```

Decision table:

| Data Pattern | Can Escape Analysis Help? | Remaining Layout Issues? |
| --- | --- | --- |
| Temporary compute object, non-escaping | Potentially large benefit | Often negligible |
| Returned object whose fields caller reads immediately | Possibly after inlining | Depends on whole call chain |
| `List<Entity>` retaining millions of entities | Unlikely to delete whole graph | Yes, pointer chasing/cache |
| `List<Integer>` for numeric scans | Cannot eliminate retained wrappers | Yes, wrappers and references |
| Large `double[]` array | No per-element object | Yes, memory bandwidth/cache |
| DTO returned over an API | DTO must be observable | Serialization and API design cost |

**Avoid false conflation:** "EA is good" does not mean ignore SoA; "SoA is good" does not mean ban all records at API boundaries.

### 15.1. Laying Out Data Around Consumers

In Data Oriented Programming, a sound design pattern is:

- Use records/DTOs at **ingress/egress boundaries** for clear contracts.
- Convert to primitive arrays/SoA for **hot batch paths** when benchmarks prove worthwhile.
- Avoid recreating per-item records inside loops unnecessarily.
- Construct detailed objects only when consumers actually need them.
- Measure conversion costs into and out of SoA, not just the kernel.

If an API handles infrequent requests needing all fields, a full record can make more sense than SoA with multiple lookups.

## 16. ECS and Temporary Component Wrappers

In **Entity–Component–System (ECS)**, a physics system may scan `Position` and `Velocity` columns.

A readable API:

```java
Position p = storage.position(entityId);
Velocity v = storage.velocity(entityId);
Position next = update(p, v, dt);
storage.setPosition(entityId, next);
```

If `position()` and `velocity()` construct temporary records while `setPosition()` writes primitives into an SoA store, the JIT **may** eliminate some wrappers after inlining, depending on code and runtime.

However, if each record is retained, sent as a message, captured for debugging, or placed into a long-lived collection, allocations become observable.

### 16.1. When Hot Loops Should Access Columns Directly

```java
for (int i = 0; i < count; i++) {
    posX[i] += velX[i] * dt;
    posY[i] += velY[i] * dt;
}
```

This loop does not rely on EA to eliminate per-entity wrappers. However, it increases code responsibilities:

- Every column must share the same entity index.
- On compact/swap-remove, update ID-to-index maps and all aligned columns.
- Under multithreading, guard mutations and phase boundaries.
- If reordering math, check floating-point tolerance.

**Never sacrifice ECS correctness just to avoid a few temporary objects the JVM might already eliminate.**

### 16.2. ECS Archetypes and Batching

When components are laid out by archetype/chunk, systems process homogeneous entities together. The main gains typically come from **layout, cache locality, and scheduling**, not merely Java object allocation.

If one system wraps components into temporary objects and pushes them onto a queue, those objects escape across the queue boundary and are unlikely to be eliminated by EA. Consider passing IDs, phase-valid indexes, or properly owned data buffers instead.

## 17. Object Pooling Is Not the Default Answer

When spotting many short-lived objects, a common impulse is building an **object pool**:

```text
Pool -> acquire object -> use -> reset -> release
```

Object pooling helps for genuinely expensive or scarce resources, such as connections, threads, or large controlled buffers. However, pooling small, immutable, short-lived objects causes issues:

- Introduces mutation and risk of forgetting to reset state.
- Increases contention when multiple threads share a pool.
- Extends object lifetimes, increasing pressure on older heap generations.
- Increases pointer chasing and hurts locality.
- Requires strict ownership/lease rules to avoid use-after-release bugs.
- Blocks allocation elimination because pooled objects now have observable identity and managed lifecycles.

Compare:

```text
temporary new Record(x,y) -> JIT may scalarize
pool.acquire()            -> shared/lifecycle-managed object
```

Pooling can **prevent the compiler from eliminating objects**, even while reducing `new` calls in source code.

### 17.1. Buffer Reuse Requires Ownership

Reusing `byte[]`, `double[]`, or direct buffers for batches can be worthwhile. Yet if a producer overwrites a buffer while a consumer is still reading it, data corruption occurs.

A strict protocol is needed:

1. Acquire an idle buffer.
2. Producer writes.
3. Publish with explicit ownership transfer.
4. Consumer processes.
5. Release/reuse only after the consumer finishes.

**Never use pooling as a workaround for missing synchronization and data-lifecycle discipline.**

## 18. Escape Analysis and GC: What Actually Shrinks?

When allocations are eliminated, temporary objects need not be created on the heap along that path, which can reduce:

- Byte allocation rate.
- Frequency of TLAB refills or slow-path allocations.
- Number of objects GC must trace or collect.
- Some memory traffic and object-header overhead.
- Young-generation pressure, depending on workload.

However, this **does not guarantee**:

- GC pauses drop dramatically.
- Throughput improves by a fixed percentage.
- Peak RSS/heap shrinks proportionally.
- CPU cache misses decrease.
- Every allocation in the method disappeared.

If an application is bottlenecked on a database or an `O(n^2)` algorithm, removing a few wrapper objects may make zero difference to user experience.

### 18.1. Young-Generation Allocation Can Be Cheap

Many garbage collectors are heavily tuned for short-lived objects. Workloads allocating temporaries can still perform well without rewriting all code around primitive arrays.

**Optimize measured costs**, not the raw count of `new` keywords in source.

### 18.2. GC Logs Alone Do Not Prove a Specific Allocation Was Eliminated

A drop in process-wide allocation rate can result from:

- Escape analysis / scalar replacement.
- Dead-code elimination.
- Fewer invocations.
- Changes in object sizes or lifetimes.
- Caching, batching, or workload shifts.
- Non-EA JIT optimizations.

To establish cause, combine multiple sources of evidence while holding the workload constant.

## 19. Measuring with JMH: Avoiding "False-Good" Benchmarks

A flawed microbenchmark easily tricks you into thinking objects cost nothing:

```java
@Benchmark
public void wrong() {
    new Vec2(3.0, 4.0);
}
```

If the object is unused and the constructor has no side effects, the JIT can dead-code-eliminate the entire body. You cannot infer from this that **all** `Vec2` objects are free.

### 19.1. Keep Computations Observable

A better benchmark compares two variants **returning equivalent results**:

```java
@Benchmark
public double withTemporaryObject() {
    double total = 0.0;

    for (int i = 0; i < xs.length; i++) {
        Vec2 value = new Vec2(xs[i], ys[i]);
        total += value.squaredLength();
    }

    return total;
}
```

Compared against:

```java
@Benchmark
public double withPrimitives() {
    double total = 0.0;

    for (int i = 0; i < xs.length; i++) {
        total += xs[i] * xs[i] + ys[i] * ys[i];
    }

    return total;
}
```

Both use index-varying data and return a sum. Still, on small inputs and compiler-friendly formulas, both methods can compile down to very similar machine code.

**That is something to observe empirically, not an outcome to force.**

## 20. Complete Example-Level JMH Benchmark

JMH is the standard harness for JVM microbenchmarking with controlled warm-up and repeated measurement. It is an **external dependency outside the JDK**: running this example requires a project configured with JMH and its annotation processor. Do not mistake a JMH file for a Java 17 file runnable via plain `javac` without dependencies.

Example `EscapeAnalysisBenchmark.java`:

```java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Fork(3)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
public class EscapeAnalysisBenchmark {
    @Param({"256", "4096", "16384"})
    public int size;

    private double[] xs;
    private double[] ys;

    public record Vec2(double x, double y) {
        public double squaredLength() {
            return x * x + y * y;
        }
    }

    @Setup(Level.Trial)
    public void setup() {
        xs = new double[size];
        ys = new double[size];

        for (int i = 0; i < size; i++) {
            xs[i] = (i % 97) * 0.25 + 0.1;
            ys[i] = (i % 89) * 0.5 + 0.3;
        }
    }

    @Benchmark
    public double withTemporaryObject() {
        double total = 0.0;

        for (int i = 0; i < size; i++) {
            Vec2 value = new Vec2(xs[i], ys[i]);
            total += value.squaredLength();
        }

        return total;
    }

    @Benchmark
    public double withPrimitives() {
        double total = 0.0;

        for (int i = 0; i < size; i++) {
            double x = xs[i];
            double y = ys[i];
            total += x * x + y * y;
        }

        return total;
    }
}
```

### 20.1. Interpreting the Benchmark

Both methods use **the exact same formula and accumulation order**, so differences stem mainly from source representation and JIT optimizations applied.

If runtime and allocation rates are nearly identical, likely explanations include:

- Temporary objects were eliminated.
- Their overhead is small relative to arithmetic/memory access.
- The JIT generated machine code of similar cost via other optimizations.
- Benchmark noise masked a tiny difference.

**Do not conclude for certain that "EA succeeded" solely because two numbers are close.** Confirming machine code or IR requires proper JIT diagnostics.

If the temporary-object version runs slower, investigate why: real allocations, failed inlining, register pressure, different machine code, or benchmark setup effects.

### 20.2. Measuring Object Allocations

Once the project builds an executable JMH jar, you can enable JMH's GC profiler, e.g.:

```bash
java -jar target/benchmarks.jar EscapeAnalysisBenchmark -prof gc
```

The jar path depends on build configuration and is not an automatic default artifact in every project.

Metrics like `gc.alloc.rate.norm` report bytes allocated **normalized per operation** as defined by JMH. In this example, one *operation* is **one full loop execution over `size` elements**, not one element.

Therefore:

```text
bytes per element
    ≈ gc.alloc.rate.norm / size
```

is a useful estimate only when allocations scale with the operation and normalization matches. Never read JMH's `B/op` as `B/item` when the benchmark processes a whole batch.

### 20.3. Varying Parameters and Scenarios

Test across:

- `size=256`, `4096`, `16384`, and production-representative sizes.
- The exact JDK used in production.
- Target JDKs if an upgrade is planned.
- The GC configured for the application.
- Varying thread counts if concurrent.
- Monomorphic vs. polymorphic call sites when interfaces are used.
- Temporary objects retained/returned/published vs. non-escaping ones.

Run across multiple forks and avoid concurrent noisy workloads on the test machine.

## 21. JFR and JIT Diagnostics: How to Observe?

**JDK Flight Recorder (JFR)** captures runtime information such as allocations, GC, CPU, and events with configuration-dependent overhead.

Example enabling recording on an application run:

```bash
java -XX:StartFlightRecording=filename=allocation.jfr,settings=profile \
     -jar app.jar
```

You can inspect it in **JDK Mission Control** or compatible recording viewers. This shell snippet uses `\` for line continuation; on Windows PowerShell, place the command **on one line** or use PowerShell's line continuation syntax.

### 21.1. What JFR Shows and What It Does Not Show

JFR helps identify:

- Allocation sites producing many objects/bytes.
- Allocation pressure over time.
- GC pauses and heap behavior.
- Workload burst moments.
- Hot-method CPU profiles.

However, many allocation events are **sampled** or configuration-dependent; the absence of an allocation in a report **is not definitive proof** that zero allocations occurred at that site.

Allocation-related event names across JDKs/configs may include `jdk.ObjectAllocationSample`, `jdk.ObjectAllocationInNewTLAB`, and `jdk.ObjectAllocationOutsideTLAB`; availability, sampling rate, and activation depend on your exact JDK.

### 21.2. Inlining Diagnostics

On supporting HotSpot builds, diagnostic flags can print JIT/inlining decisions, such as:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintInlining \
     EscapeAnalysisDemo
```

Output can be huge, noisy, and varies across JVMs/JDKs; some options are supported only in specific builds. Do not turn this into "dump huge logs" and infer every method inlined or every object disappeared.

Deeper flags like `PrintEscapeAnalysis` or `PrintEliminateAllocations` are **not reliably present in standard product HotSpot builds**; many require special debug/fastdebug JVM builds. Never build production workflows assuming those flags exist.

### 21.3. Using a Flag to Disable Escape Analysis for Comparison?

On certain HotSpot setups, you can run a **targeted probe** with:

```bash
java -XX:-DoEscapeAnalysis EscapeAnalysisDemo
```

If the runtime accepts the flag, it can serve as **an exploratory baseline** under identical workloads. However:

- Disabling EA can alter several coupled optimizations.
- JIT compilation, register allocation, and inlining can change indirectly.
- A speed gap does not prove which specific object was scalar-replaced.
- Never deploy diagnostic/experimental flags to production just for benchmarking.
- Not every JVM/runtime exposes the same option.

For strong evidence, combine measurements with disassembly, JIT IR, or environment-supported diagnostics while respecting each tool's observation limits.

## 22. Escape Analysis, Exceptions, and Deoptimization

Code may have a simple normal path that occasionally throws an exception:

```java
static int compute(int value) {
    Box box = new Box(value);

    if (value < 0) {
        throw new IllegalArgumentException(
                "value must be non-negative"
        );
    }

    return box.value() * 2;
}
```

The JIT may focus optimization on the **hot path**, yet exception paths and deoptimization states must preserve exact semantics. It cannot skip validation or alter exception behavior just because the temporary object normally does not escape.

### 22.1. Uncommon Paths

Very rare branches may be handled differently from the hot path, affecting:

- Latency on the first exception occurrence.
- Deoptimization and recompilation.
- Materializing objects needed to support observable exception/stack state.
- P99 latency during rare error bursts.

Never inspect average throughput alone while ignoring error paths if tail latency is a product requirement.

### 22.2. Optimizations Only Need to Preserve Observable Behavior

The compiler may eliminate unneeded internal representations, **but must never drop effects observable under Java's contract**, such as:

- Required exceptions.
- Arithmetic results matching Java semantics.
- Writes to observable fields.
- Synchronization required for concurrency.
- Identity-observable behavior where demanded.

That is why escape analysis is fundamentally a **proof of observational equivalence**, not merely counting references in source code.

## 23. Choosing Between Temporary Objects and Primitive Data Structures

A decision table for design:

| Scenario | Approach | Reason |
| --- | --- | --- |
| Small helper creating a record purely to compute a number | Write clear code first; profile JIT | May be scalarized |
| DTO must survive past an API call | Accept allocation or optimize at boundary | Object exists for a reason |
| Hot scan over millions of entities | Consider primitive arrays/SoA | Locality and memory bandwidth |
| `List<Integer>` for numeric math | Consider `int[]`/primitive collections | Boxing and indirection |
| Large buffer reused repeatedly | Consider reuse with clear ownership | Cuts large allocations/copies |
| Small non-escaping object in compute loop | Avoid pooling by default | JIT/young GC may handle it well |
| Multiple consumers needing distinct layouts | Projections tailored to access patterns | Optimizes total workload |
| ECS components by archetype | Scan chunks/batches, preserve ID alignment | Locality and semantics |

### 23.1. Locality and Allocation Are Separate Goals

Suppose a loop iterates over one million `Vec2` objects **retained in a `List`**, plus allocates one temporary `Vec2` per calculation.

EA may eliminate the temporary objects. However, the one million retained `Vec2` instances still consume memory and cause pointer chasing. Thus:

```text
Allocation elimination helps:
  avoid allocating temporary objects during calculations.

SoA helps:
  improve layout of long-lived data
  scanned repeatedly.
```

A system may need **both**, or only one, depending on the true bottleneck.

### 23.2. Do Not Let Abstractions Corrupt Ownership

If an API returns a fresh `Position` on every call:

```java
Position positionOf(long entityId);
```

immutability and clarity may be great, yet if callers retain all `Position`s, they escape at the API boundary. To avoid hot-path allocations, provide an internal batch API operating directly on numeric columns.

Never hand out write access to SoA arrays across consumers without an ownership contract; that invites races and non-determinism.

## 24. Misconceptions and Premature Optimization Mistakes

**Mistake 1 — "Every `new` causes an expensive heap allocation."** The JIT may eliminate allocations, and TLABs make remaining allocations quite cheap.

**Mistake 2 — "EA moves every local object onto the stack."** Scalar replacement eliminates the object; stack allocation in that sense is not guaranteed.

**Mistake 3 — "If an object doesn't escape, its allocation definitely disappears."** The compiler might fail to prove non-escape or hit optimization limits.

**Mistake 4 — "Returning an object from a method kills EA."** Callers can inline the callee and consume the object locally.

**Mistake 5 — "`record` is a zero-allocation value type."** Java 17 records are reference classes; real allocations can still occur.

**Mistake 6 — "`final` is enough for scalar replacement."** Non-subclassability is different from reference escape.

**Mistake 7 — "Zero allocations seen in JFR means zero allocations occurred."** Sampling and configuration have blind spots.

**Mistake 8 — "Two equally fast benchmarks prove EA happened."** Allocation cost might simply be tiny, masked by noise, or handled by another optimization.

**Mistake 9 — Benchmarking `new Object()` and discarding it.** Dead-code elimination can erase the entire benchmark body.

**Mistake 10 — Measuring un-warmed code.** The interpreter and JIT tiers behave very differently.

**Mistake 11 — Pooling every temporary record.** Adds mutation, contention, longer lifetimes, and blocks EA optimizations.

**Mistake 12 — Using `ConcurrentHashMap` or `volatile` and assuming ownership no longer matters.** Thread safety still requires analyzing the whole object graph and mutations.

**Mistake 13 — Assuming all Stream/`Optional` temporaries are eliminated.** Depends on code, call sites, and runtime.

**Mistake 14 — Reducing allocations while increasing lookups or cache misses.** Can make the overall system slower.

**Mistake 15 — Monitoring only average throughput.** Watch P95/P99, GC pauses, and error paths.

**Mistake 16 — Treating process-wide allocation rate as equal to objects created in one method.** Other allocation sources and optimizations exist.

**Mistake 17 — Switching AoS to SoA without preserving ID-to-slot alignment.** Entity misattribution bug, not a GC win.

**Mistake 18 — Assuming a diagnostic JVM flag always exists.** Verify against your exact distribution, build, and version.

**Mistake 19 — Creating millions of retained/published DTOs expecting EA to delete them.** Objects with real observable lifetimes must be respected.

**Mistake 20 — Rewriting everything into primitive arrays before profiling.** Hurts maintainability for potentially negligible gain.

## 25. Practice Exercises

### 25.1. Exercise 1 — Classifying Escape

Given:

```java
record Pair(int a, int b) {}

static int local(int x) {
    Pair p = new Pair(x, x + 1);
    return p.a() + p.b();
}

static Pair returned(int x) {
    return new Pair(x, x + 1);
}

static void store(List<Pair> list, int x) {
    list.add(new Pair(x, x + 1));
}
```

Answer:

1. Which object has the greatest **scalar-replacement opportunity**?
2. Why doesn't `returned` necessarily allocate on every call site?
3. Why can `store` make the object outlive the call?
4. If `list` is a local non-escaping list consumed after inlining, could the conclusion change?
5. Which factors prevent guaranteeing JIT outcomes from source code alone?

### 25.2. Exercise 2 — TLAB vs. Stack

Explain the differences among:

- Allocating an object in a heap **TLAB**.
- Holding scalar values in registers or stack slots.
- Scalar replacement avoiding object materialization.
- A heap object retained by a collection.
- GC collecting a short-lived object.

**Hint:** ask "is a real instance allocated with an observable heap address?" before describing costs.

### 25.3. Exercise 3 — Analyzing a Record-Returning Method

Given:

```java
record Speed(double value) {}

static Speed makeSpeed(double x) {
    return new Speed(x * 2);
}

static double run(double x) {
    Speed speed = makeSpeed(x);
    return speed.value() + 1;
}
```

1. Draw the reference flow across the two methods.
2. When the compiler does not inline, how do analysis opportunities change?
3. If `makeSpeed` inlines, what is the equivalent scalar expression?
4. If `run` returns `Speed` instead of `double`, what changes?
5. If the record is stored in a static map, what do you predict?

### 25.4. Exercise 4 — Running the Java 17 Example

Starting from `EscapeAnalysisDemo`:

1. Run `main` and confirm computations match.
2. Add a method returning `List<IndexedValue>` for many elements.
3. Explain why `Pair` instances retained in a list have different lifetimes than purely temporary ones.
4. Add a lambda computing a value solely from a local `Pair`.
5. Assess whether you have enough evidence to claim the compiler eliminated allocations.
6. If you wanted to measure, how would you configure JMH/JFR?

### 25.5. Exercise 5 — Benchmarking Records vs. Primitives

Using `EscapeAnalysisBenchmark`:

1. Run sizes `256`, `4096`, and `16384`.
2. Record mean time and `gc.alloc.rate.norm` for both approaches.
3. Convert `B/op` into estimated `B/item` where appropriate.
4. Verify both methods return equivalent results.
5. State at least three reasons why nearly identical timings **do not prove EA**.
6. Describe how to increase experimental confidence.

### 25.6. Exercise 6 — Does Object Pooling Really Help?

A team proposes pooling temporary `Point(int x, int y)` objects used in every coordinate calculation.

List:

- Pool acquire/release costs.
- Resetting and correctness on reuse.
- Thread contention.
- The possibility that the JIT already scalarized `Point`.
- Object lifetimes and GC impact.
- Code simplicity and aliasing risks.

Design a benchmark comparing **new Point**, **primitive expression**, and **pool**, explaining why you should not choose by counting `new` keywords.

### 25.7. Exercise 7 — SoA and Retained Objects

A simulation holds 500,000 `Particle` instances with Position/Velocity objects in `List<Particle>`, scanned 60 times/second.

1. If each iteration allocates a temporary `Pair`, what can EA help with?
2. Why do the retained `Particle` objects still incur layout costs?
3. Compute the **value-data** size in bytes of four `double[]` columns (`x, y, vx, vy`).
4. Without object header/index data, can you claim exact RAM savings?
5. Design an end-to-end measurement including AoS → SoA conversion cost.

**Hint:** four double columns hold `500,000 × 4 × 8 = 16,000,000` primitive bytes, excluding headers and auxiliary structures.

### 25.8. Exercise 8 — ECS Ownership and Snapshots

An ECS calls:

```java
Position p = store.position(id);
Position next = update(p, velocity, dt);
store.setPosition(id, next);
```

1. When can `Position` be scalarized?
2. If `next` is pushed onto a queue for another worker, does the conclusion change?
3. If using SoA with multiple workers updating concurrently, what must be protected?
4. If the store swap-removes an entity between two calls, are `id` and a cached slot still valid?
5. When should you provide a direct batch API to avoid wrapper creation?

### 25.9. Exercise 9 — Observing with JFR

Propose a workflow:

1. Run appropriate warm-up.
2. Capture a JFR recording of a representative workload.
3. Inspect allocation hot spots and GC behavior.
4. Compare before and after changing implementation.
5. Explain limitations due to allocation sampling.
6. Explain how to distinguish allocation drops due to EA from drops caused by removing an unnecessary computation.

### 25.10. Exercise 10 — Improving an API Without Breaking Contracts

Suppose an API returns:

```java
List<CourseView> listCourses();
```

and a dashboard only needs two numbers to sum.

1. Should you replace the entire API with primitive arrays?
2. Could you add `countCompletedByCourse()` or a compact projection?
3. Which objects must exist at the API boundary?
4. Where is the true hot loop, and where is serialization?
5. How do you measure gains without breaking access control or consistency?

## 26. Self-Check Questions

1. What is escape analysis?
2. Why doesn't a `new` statement guarantee real allocation in optimized runtime execution?
3. Does a TLAB reside on the heap or on the stack?
4. How does scalar replacement differ from stack allocation?
5. Does returning an object from a method always prevent allocation elimination?
6. By what mechanism does inlining assist EA?
7. What escape opportunity does an object stored in a field or long-lived collection have?
8. What observability requirements apply to an object published via `volatile`?
9. Is a Java 17 `record` a primitive value type?
10. Does `final class` automatically guarantee non-escaping?
11. Does `Map.copyOf` deep-copy mutable values?
12. How does dead-code elimination differ from scalar replacement?
13. Why do constructor side effects complicate optimization?
14. Can lock elimination drop a necessary synchronization relationship?
15. How do C1/C2 and warm-up affect observed performance?
16. Why must JMH consume benchmark outputs?
17. Is `gc.alloc.rate.norm` bytes per item or bytes per operation?
18. Why doesn't zero allocations in JFR guarantee zero actual allocations?
19. Why should you not depend on non-product JVM flags?
20. How does `List<Integer>` differ from `int[]` in layout and boxing?
21. Can EA remove long-lived objects retained in an observable API?
22. Why can retained AoS still suffer cache misses even if temporary `Pair`s are scalarized?
23. Why can object pooling make EA harder to apply?
24. When should you pick primitive arrays/SoA over many objects?
25. In ECS, how do ownership and ID-to-index mapping relate to correctness?
26. Why should allocation, GC, and throughput be measured together?
27. Is a variant 3% faster yet several times harder to maintain always worth picking?
28. Which experiment proves you are optimizing **the real bottleneck**?

## 27. Summary

**Escape analysis** lets the compiler identify objects that **never need to exist as observable instances** within a code region. Together with **method inlining, scalar replacement, and allocation elimination**, the JVM can reduce or eliminate temporary allocations and potentially elide unneeded locks. Yet this is **not guaranteed for every `new`**, does not mean objects automatically "go on the stack," and depends heavily on JIT, runtime, and call sites.

For **Data Oriented Programming**, the lesson has two complementary sides: use clear structures like `record` for contracts and readable logic **without avoiding temporary objects out of superstition about GC**; simultaneously, identify data that genuinely persists long-term and gets scanned repeatedly, because it can benefit from **SoA, cache locality, batching, and ECS** regardless of how well EA handles temporary wrappers.

A reliable workflow is: **correct data and ownership → identify hot path → measure with JMH/JFR/GC → test controlled optimization → verify both performance and correctness**. A good change does not merely reduce `new` calls—it lowers **actual workload cost** without sacrificing contracts, determinism, or maintainability.
