# Collector.of and creating custom collectors in Java Stream

**Topic:** Java 8 → Custom Collectors → Collector.of and creating collectors.

When using Stream, many needs can be solved right away with **Collectors.toList()**, **groupingBy()**, **joining()**, **counting()**, or **summarizingInt()**. Sometimes, however, the result requires a dedicated structure, specialized accumulation rules, validation during collection, or a transition from an accumulation state to an immutable result. **Collector.of(...)** lets you define a **Collector** out of functions with clear responsibilities, and then use it with **Stream.collect(collector)**.

This API was introduced in Java 8 and still applies in modern Java. This lesson uses Java 17+ for runnable standalone examples; newer syntax such as **List.of(...)** (Java 9+) and **record** (Java 16+) is distinguished from the Collector API itself.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain **Collector<T, A, R>** and the roles of the three types **T**, **A**, and **R**.
2. Create a collector with **Collector.of(supplier, accumulator, combiner)** or the overload with an additional **finisher**.
3. Understand why **combiner** must be correct even when code usually runs sequentially.
4. Distinguish **IDENTITY_FINISH**, **UNORDERED**, and **CONCURRENT**; declare a characteristic only when its contract is genuinely satisfied.
5. Write collectors with immutable results, controlled empty-source handling, and support for acting as a downstream of **groupingBy(...)**.
6. Verify correctness in sequential mode, parallel mode, and when datasets are split into multiple partitions.

**Scope:** This lesson focuses on **custom collectors and the Collector contract**. Grouping, reduction, and numeric-handling techniques appear only where needed to explain how to build collectors, without turning the lesson into a general guide to the entire Stream API.

## 2. What is Collector<T, A, R>?

**Collector<T, A, R>** describes how to perform a **mutable reduction**: creating an intermediate container, feeding each source element into that container, combining containers during parallel execution, and optionally transforming into the final result type.

| Symbol | Meaning | Example |
|---|---|---|
| **T** | Type of a single Stream input element | **String**, **Order**, **Product** |
| **A** | Type of the intermediate accumulation state, typically mutable | **ArrayList<String>**, **StringJoiner**, **OrderBuffer** |
| **R** | Type of the final result returned by **collect(...)** | **List<String>**, **String**, **OrderReport** |

Example: **Collector<String, StringJoiner, String>** takes each input **String** (**T**), accumulates with a **StringJoiner** (**A**), and returns a **String** (**R**). Another collector might use **ArrayList<String>** for both A and R.

Conceptual model:

~~~text
Stream<T>
   │
   ├─ supplier()       ─→ creates a new A
   ├─ accumulator(A,T) ─→ updates A for each element
   ├─ combiner(A,A)    ─→ merges partial A containers (if needed)
   └─ finisher(A)      ─→ final R

Stream<T>.collect(Collector<T,A,R>) ─→ R
~~~

In a sequential flow, the collection process can be equivalent to:

~~~java
A state = supplier.get();
for (T item : source) {
    accumulator.accept(state, item);
}
R result = finisher.apply(state);
~~~

This is **pseudocode using generic types**, not a standalone compilable program. The Stream API has the right to split data and coordinate intermediate results differently from the loop above. Therefore, a collector must be designed with **supplier**, **accumulator**, **combiner**, and **finisher** all in mind, even when sequential streams are the common case.

A **Collector** is a **description of how to collect**. It is not the same as a container already holding data. Each invocation of **collect(...)** must create containers on demand via **supplier**.

## 3. Two overloads of Collector.of(...)

Java provides two main factory methods:

~~~java
// When A and R have the same type:
static <T, R> Collector<T, R, R> of(
        Supplier<R> supplier,
        BiConsumer<R, T> accumulator,
        BinaryOperator<R> combiner,
        Collector.Characteristics... characteristics);

// When A and R may have different types:
static <T, A, R> Collector<T, A, R> of(
        Supplier<A> supplier,
        BiConsumer<A, T> accumulator,
        BinaryOperator<A> combiner,
        Function<A, R> finisher,
        Collector.Characteristics... characteristics);
~~~

These are **API signatures presented for reading**, not two methods to declare in your own application class.

**Three-function overload:** The intermediate result is the final result itself (**A = R**). This overload automatically attaches **Collector.Characteristics.IDENTITY_FINISH**. Example: a collector that gathers elements into an **ArrayList** and returns that ArrayList directly.

**Four-function overload:** Adds a **finisher** that converts **A → R**, such as **StringJoiner → String** or **ArrayList → immutable List**. In this case, do **not** declare **IDENTITY_FINISH** when the finisher performs a real transformation.

The **characteristics...** argument is an optional varargs parameter, meaning nothing needs to be passed. To learn the mechanics accurately, the main examples in this lesson **do not declare UNORDERED or CONCURRENT**: they have explicit ordering rules, and their accumulators use mutable state that does not support concurrent access on the same container.

### The four components and responsibilities

| Component | Function type | Responsibility |
|---|---|---|
| **supplier** | **Supplier<A>** | Creates a **new, independent container** on each call |
| **accumulator** | **BiConsumer<A,T>** | Adds one element T into container A by mutating state |
| **combiner** | **BinaryOperator<A>** | Merges two intermediate containers into one A and **returns the resulting container** |
| **finisher** | **Function<A,R>** | Converts the final state A into result R |
| **characteristics** | Set of attributes | Declares guarantees that the collector genuinely satisfies |

**Note on return types:** **accumulator** is a **BiConsumer** so it returns nothing; **combiner** is a **BinaryOperator** so it **must return an A**. ArrayList's **add(...)** method returns **boolean**, yet the method reference **ArrayList::add** can be used as a **BiConsumer** because its return value is ignored in a void context.

## 4. Example 1 — Collector.of with a finisher to join strings

Requirement: join a list of names into a string in encounter order, separated by **" | "**, returning a **String**. We use **StringJoiner** to manage the delimiter. This collector **preserves element order for streams with an encounter order**, such as a **List** source.

Save as **JoinNamesCollectorDemo.java**:

~~~java
import java.util.List;
import java.util.StringJoiner;
import java.util.stream.Collector;
import java.util.stream.Stream;

public class JoinNamesCollectorDemo {
    static Collector<String, StringJoiner, String> joinNames() {
        return Collector.of(
                () -> new StringJoiner(" | "),
                StringJoiner::add,
                StringJoiner::merge,
                StringJoiner::toString
        );
    }

    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh", "Chi");

        String sequential = names.stream().collect(joinNames());
        String parallel = names.parallelStream().collect(joinNames());
        String empty = Stream.<String>empty().collect(joinNames());

        System.out.println("seq=" + sequential);
        System.out.println("parallel=" + parallel);
        System.out.println("empty='" + empty + "'");

        System.out.println("identityFinish="
                + joinNames().characteristics().contains(
                    Collector.Characteristics.IDENTITY_FINISH));
    }
}
~~~

Compile and run on Java 17+:

~~~bash
javac -encoding UTF-8 JoinNamesCollectorDemo.java
java JoinNamesCollectorDemo
~~~

**Stdout:**

~~~text
seq=An | Binh | Chi
parallel=An | Binh | Chi
empty=''
identityFinish=false
~~~

**Breakdown of each function:**

1. **supplier:** Whenever a container is needed, **new StringJoiner(" | ")** creates a new, empty container.
2. **accumulator:** **StringJoiner::add** appends a name to the container; StringJoiner manages the delimiter so no leading or trailing extra characters appear.
3. **combiner:** **StringJoiner::merge** merges two containers and returns the merged container. When the source is ordered, the collector does not declare **UNORDERED**, so the collected result must preserve source order.
4. **finisher:** **StringJoiner::toString** creates the final **String**. Because A is StringJoiner and R is String, this is **not** an identity finish.
5. **empty source:** the supplier creates an empty StringJoiner; the finisher returns an empty string. No error occurs simply because the Stream contains no elements.

**Why not write StringBuilder in all cases?** You could, but you would have to handle the delimiter yourself when merging two parts. **StringJoiner** has **merge(...)**, which reduces delimiter bugs during parallel collection.

In typical applications, this exact need is already served by **Collectors.joining(" | ")**. The example here is meant to explain the mechanics of creating a collector; do not write a custom collector when the standard API already expresses the intent fully.

### Thinking about the combiner

If splitting the data creates two containers:

~~~text
A1 = "An | Binh"
A2 = "Chi"

combiner(A1,A2) → "An | Binh | Chi"
~~~

If **combiner** simply returned A1 and discarded A2, sequential execution might pass by chance, whereas parallel execution would drop elements. If merged in reverse order, the output order would also be wrong for an ordered stream.

Never assume **combiner is a minor technical parameter**: it is part of correctness.

## 5. Example 2 — three-function Collector.of and IDENTITY_FINISH

When the accumulation state itself is the object to be returned, use the three-function overload. Example creating a new **ArrayList<String>**:

Save as **ListCollectorDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

public class ListCollectorDemo {
    static Collector<String, ArrayList<String>, ArrayList<String>>
            mutableCollector() {
        return Collector.of(
                ArrayList::new,
                ArrayList::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                }
        );
    }

    static Collector<String, ArrayList<String>, List<String>>
            immutableCollector() {
        return Collector.of(
                ArrayList::new,
                ArrayList::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                },
                List::copyOf
        );
    }

    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh", "Chi");

        Collector<String, ArrayList<String>, ArrayList<String>> mutable =
                mutableCollector();
        Collector<String, ArrayList<String>, List<String>> immutable =
                immutableCollector();

        ArrayList<String> editable = names.stream().collect(mutable);
        List<String> readOnly = names.stream().collect(immutable);

        System.out.println("mutable=" + editable);
        System.out.println("identity="
                + mutable.characteristics().contains(
                    Collector.Characteristics.IDENTITY_FINISH));
        System.out.println("immutable=" + readOnly);
        System.out.println("immutableIdentity="
                + immutable.characteristics().contains(
                    Collector.Characteristics.IDENTITY_FINISH));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ListCollectorDemo.java
java ListCollectorDemo
~~~

**Stdout:**

~~~text
mutable=[An, Binh, Chi]
identity=true
immutable=[An, Binh, Chi]
immutableIdentity=false
~~~

**Distinguishing the two results:**

- **mutableCollector():** supplier creates a new ArrayList; accumulator adds elements; combiner does **left.addAll(right); return left;**. Because there is no separate finisher, **A = R = ArrayList<String>** and **IDENTITY_FINISH=true**.
- **immutableCollector():** still accumulates in an ArrayList, but the **List::copyOf** finisher creates an **unmodifiable** list. Because A differs from R in result contract, **IDENTITY_FINISH=false**.
- **List.copyOf** does not accept **null** elements; the example uses **List.of** so there are no nulls. With inputs that may contain null, a clear policy must be defined.
- Immutable results are suitable when you want to publish collected data without letting callers accidentally mutate the state.

This is a pedagogical example. For everyday needs, use **Collectors.toCollection(ArrayList::new)** if you specifically need a mutable ArrayList, **Collectors.toUnmodifiableList()** if you want an unmodifiable list, or **Stream.toList()** (Java 16+) if you want an unmodifiable list with no specific implementation requirement. **Collectors.toList()** does not guarantee the List type or mutability; do not rely on an accidental implementation.

**Do not manually set IDENTITY_FINISH on the overload with List::copyOf:** if the runtime is allowed to skip the finisher, the result could have the wrong type or lack immutability guarantees. This characteristic is only valid when the result can directly use the accumulation state with a safe cast from A to R.

## 6. Example 3 — A collector that genuinely needs customization: immutable report with overflow checks

A system needs to aggregate **order count, total cents, and minimum/maximum order value**. Because the total amount must be checked for **overflow** on every operation, and min/max of an empty set must be represented explicitly, we create a custom collector:

- **T:** **Order** — an input order.
- **A:** **OrderBuffer** — mutable state holding count, total, min, max.
- **R:** **OrderReport** — immutable result record; min/max are represented with **OptionalLong** to distinguish empty data.

This is a situation with a real reason to write a collector rather than merely replicating **summarizingLong(...)**: we want to enforce **Math.multiplyExact/Math.addExact**, define the published result type, and compute multiple metrics over **a value derived from each order**.

Save the full code as **OrderReportCollectorDemo.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.OptionalLong;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class OrderReportCollectorDemo {
    record Order(String category, long unitPriceCents, int quantity) {}

    record OrderReport(
            long count,
            long totalCents,
            OptionalLong minOrderCents,
            OptionalLong maxOrderCents) {}

    static final class OrderBuffer {
        long count;
        long totalCents;
        long min = Long.MAX_VALUE;
        long max = Long.MIN_VALUE;

        void add(Order order) {
            long value = Math.multiplyExact(
                    order.unitPriceCents(), (long) order.quantity());

            count = Math.addExact(count, 1L);
            totalCents = Math.addExact(totalCents, value);
            min = Math.min(min, value);
            max = Math.max(max, value);
        }

        OrderBuffer merge(OrderBuffer other) {
            count = Math.addExact(count, other.count);
            totalCents = Math.addExact(totalCents, other.totalCents);

            if (other.count > 0) {
                min = Math.min(min, other.min);
                max = Math.max(max, other.max);
            }
            return this;
        }

        OrderReport finish() {
            return new OrderReport(
                    count,
                    totalCents,
                    count == 0 ? OptionalLong.empty() : OptionalLong.of(min),
                    count == 0 ? OptionalLong.empty() : OptionalLong.of(max)
            );
        }
    }

    static Collector<Order, OrderBuffer, OrderReport> reportCollector() {
        return Collector.of(
                OrderBuffer::new,
                OrderBuffer::add,
                OrderBuffer::merge,
                OrderBuffer::finish
        );
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("books", 1500, 2),
                new Order("books", 800, 1),
                new Order("tools", 2000, 3)
        );

        OrderReport all = orders.stream().collect(reportCollector());
        OrderReport parallel =
                orders.parallelStream().collect(reportCollector());

        System.out.println("all count=" + all.count()
                + ", total=" + all.totalCents()
                + ", min=" + all.minOrderCents().orElseThrow()
                + ", max=" + all.maxOrderCents().orElseThrow());

        System.out.println("parallel equals=" + all.equals(parallel));

        Map<String, OrderReport> byCategory = orders.stream().collect(
                Collectors.groupingBy(
                        Order::category,
                        reportCollector()
                )
        );

        System.out.println("books total="
                + byCategory.get("books").totalCents());
        System.out.println("tools total="
                + byCategory.get("tools").totalCents());

        OrderReport empty =
                Stream.<Order>empty().collect(reportCollector());

        System.out.println("empty count=" + empty.count()
                + ", minPresent=" + empty.minOrderCents().isPresent());
    }
}
~~~

~~~bash
javac -encoding UTF-8 OrderReportCollectorDemo.java
java OrderReportCollectorDemo
~~~

**Stdout:**

~~~text
all count=3, total=9800, min=800, max=6000
parallel equals=true
books total=3800
tools total=6000
empty count=0, minPresent=false
~~~

### 6.1. Explanation of calculations

There are three orders:

| Category | Unit price (cents) | Quantity | Line total (cents) |
|---|---:|---:|---:|
| books | 1500 | 2 | 3000 |
| books | 800 | 1 | 800 |
| tools | 2000 | 3 | 6000 |

The total is **9800 cents**, minimum **800 cents**, maximum **6000 cents**, with **3 orders**. **Map<String, OrderReport>** after **groupingBy** holds the statistics for each category; do not assume a particular iteration order for keys in the Map.

**OrderBuffer.add(...)** computes the line total first, then updates count, total, min, and max. For values exceeding the **long** range, **Math.multiplyExact** or **Math.addExact** throws **ArithmeticException**; the application must handle invalid data appropriately. **Math.addExact** detects overflow on intermediate additions, so it can throw even if the final mathematical sum (after offsetting values) would fit in range — that is a step-by-step arithmetic check policy, not arbitrary-precision arithmetic.

**OrderBuffer.merge(other)** combines two intermediate reports. If **other** is empty, current min/max are unchanged. If **left** itself is empty, the initial sentinel values **Long.MAX_VALUE**/**Long.MIN_VALUE** still combine properly with the real min/max from **other**. After merging, **left** (`this`) is returned.

**OrderBuffer.finish()** creates a **record** and OptionalLong values independent of the buffer. For an empty source: count/total are 0 and min/max are **OptionalLong.empty()**; technical sentinels are never exposed as business values.

The example code does not define business rules such as forbidding negative prices or quantities. In a real system, validate inputs, currency units, amount bounds, and refund policies before computing.

### 6.2. Why can the result be used inside groupingBy?

**reportCollector()** returns a **Collector<Order, OrderBuffer, OrderReport>**, so it can be passed as a downstream collector:

~~~java
// Illustrative snippet assuming Order and reportCollector() are declared.
Map<String, OrderReport> grouped = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                reportCollector()
        ));
~~~

Each group gets its own accumulation state and is finalized into an **OrderReport**. This leverages **Collector composition**, rather than manually maintaining an external **Map<String, OrderBuffer>** outside the stream.

**Important condition:** the classifier function must return valid keys (for standard groupingBy, it should not be null), and the buffer must not be shared via a static variable or an external mutable variable.

## 7. Laws required for Collector.of to be correct

A valid collector must satisfy **identity** and **associativity/compatibility** per the **Collector** specification. Simply "working on a small list in sequential mode" is not enough.

### 7.1. Identity law — merging with an empty state does not change the result

Call **supplier.get()** to create a new empty container. For any valid accumulated state **a**, combining **a** with an empty container must produce a result **equivalent** to a:

~~~text
combiner(a, supplier()) ≃ a
~~~

The **≃** sign denotes **result equivalence**, not requiring two variables to reference the exact same Java object. If the collector preserves order, the final result must keep the same elements in order; if the collector is genuinely **UNORDERED**, equivalence may disregard order.

Correct example for lists:

~~~java
(left, right) -> {
    left.addAll(right);
    return left;
}
~~~

When **right** is empty, **left**'s contents remain unchanged.

### 7.2. Associativity law — splitting and merging must match direct accumulation

For example, with the element sequence **[A, B, C]**, both ways must yield equivalent results:

~~~text
accumulate all:              accumulate(A,B,C)
split into [A,B] and [C]:    combine(accumulate(A,B), accumulate(C))
split into [A] and [B,C]:    combine(accumulate(A), accumulate(B,C))
~~~

When input order matters, **combiner** must not reorder groups or drop elements.

The Collector specification states this law in terms of results after **finisher**, because intermediate state A may differ from final object R. On a parallel stream, partitioning into sub-parts and the merge tree can vary; a collector must not depend on the combiner being called in one accidental order.

**Buggy example:**

~~~java
// WRONG: drops all data in right.
(left, right) -> left
~~~

Another bug is concatenating contents in reverse order when the result must preserve encounter order:

~~~java
// WRONG if the result requires input order like a List:
(left, right) -> {
    right.addAll(left);
    return right;
}
~~~

### 7.3. Accumulator and combiner must be compatible

**accumulator** feeds one source element T; **combiner** merges two A containers. Both functions must implement the same aggregation.

For example, if the accumulator adds **line total** (`unitPrice * quantity`) while the combiner adds **unit price** without multiplying by quantity, sequential runs may pass while parallel runs fail. If the accumulator applies a string normalization rule that the combiner ignores, branches produce inconsistent results.

With **double** operations, addition order and rounding can alter result bits even though the mathematical intent is a sum. If an application requires exact decimal totals, design the data domain and algorithm accordingly rather than claiming a double collector is bit-exact.

### 7.4. Functions must not rely on external side effects

**supplier**, **accumulator**, **combiner**, and **finisher** must follow the Stream contract: do not modify the source being traversed, do not rely on external shared state, and avoid side effects that make the result depend on execution scheduling. **Mutable state inside A** is normal, whereas **shared global mutable variables** are a different risk.

Example of what not to do:

~~~java
// WRONG: every container creation call returns the same pre-existing ArrayList.
List<String> shared = new ArrayList<>();
Collector<String, ?, List<String>> broken = Collector.of(
        () -> shared,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
~~~

This is an **illustrative error snippet**, requiring imports of **java.util.List/ArrayList** and **java.util.stream.Collector** if tested separately. Such a supplier violates the requirement to create **new independent containers**. In a parallel stream, multiple branches can write concurrently to an unsafe list; results can even be duplicated or mutate across multiple `collect` calls.

**Correct:** use **ArrayList::new** or a lambda returning **new ArrayList<>()** on every invocation.

## 8. Characteristics: declaring the contract accurately

**Collector.Characteristics** has three values:

| Characteristic | Meaning | When appropriate? |
|---|---|---|
| **IDENTITY_FINISH** | Finisher can be skipped; A can be used directly as R with a valid cast | A and R are truly compatible, finisher is identity |
| **UNORDERED** | Result does not promise to preserve encounter order | E.g., sets where element order has no meaning |
| **CONCURRENT** | Accumulator supports multiple threads updating **the same container** safely | Only when the container and update logic are genuinely concurrency-safe |

### 8.1. IDENTITY_FINISH

The **Collector.of(supplier, accumulator, combiner)** overload adds **IDENTITY_FINISH** automatically. When using the overload with a **transforming finisher**, do not attach this characteristic.

If **IDENTITY_FINISH** is wrongly declared on a collector whose **finisher converts an ArrayList into a String or an immutable list**, the runtime may skip the finisher and expose the intermediate state as the final result, leading to type errors or broken guarantees.

**Do not use IDENTITY_FINISH to mean "the finisher is very fast".** It is a contract about **identity between A and R**, not an arbitrary performance trick.

### 8.2. UNORDERED

**UNORDERED** means the collected result **does not promise** to preserve the encounter order of elements. It does not mean "shuffle randomly" or "automatically go faster".

If you need to output **"An | Binh | Chi"** in List order, do not declare **UNORDERED**. If you are collecting into a **Set** and truly only care about membership, a suitable collector may be designed as unordered. Both result type and business semantics must be considered.

### 8.3. CONCURRENT

**CONCURRENT** allows the collector's accumulator to be called concurrently on **the same container**. **ArrayList**, **StringJoiner**, and **OrderBuffer** in the examples above **are not inherently safe for that**, so CONCURRENT must not be attached.

**A parallel stream can still use a non-CONCURRENT collector**: the system creates **separate** containers for branches and then calls the combiner to merge them. This is **parallel reduction via partitioned state**, not multiple threads mutating a single shared container.

Under the Stream contract, concurrent reduction can occur when **the Stream is parallel**, the collector has **CONCURRENT**, and **the source is unordered or the collector is UNORDERED**. Even when those conditions hold, do not assume the combiner is guaranteed never to be called; a valid combiner must still be provided.

**Declaring CONCURRENT does not automatically make ArrayList thread-safe.** Declare it only after proving that the accumulator and all shared state tolerate concurrent updates and that the ordering guarantees match requirements.

## 9. Distinguishing Collector.of from similar alternatives

### 9.1. Stream.collect(supplier, accumulator, combiner)

Besides **Stream.collect(Collector)**, Java also has a direct three-function overload:

~~~java
// Complete illustrative expression, with List/ArrayList imported:
ArrayList<String> values = Stream.of("An", "Binh")
        .collect(
                ArrayList::new,
                ArrayList::add,
                ArrayList::addAll
        );
~~~

Note that this is **Stream.collect(...)**, not **Collector.of(...)**:

| Aspect | **Stream.collect(supplier, accumulator, combiner)** | **Collector.of(...)** |
|---|---|---|
| Where used | Called directly on a Stream | Creates a reusable Collector object |
| Combiner type | **BiConsumer<R,R>** — merges into target container, returns void | **BinaryOperator<A>** — merges and **returns A** |
| Finisher | No separate finisher parameter | Has an overload with **Function<A,R>** |
| Characteristics | Not declared in this call | Can be declared per contract |
| Use as groupingBy downstream | Cannot pass three functions directly | Can pass the created **Collector** |

**Do not confuse combiner signatures**: in three-function **Stream.collect**, **ArrayList::addAll** works as a **BiConsumer**; in **Collector.of**, you must write a lambda like **left.addAll(right); return left;**.

The illustrative snippet above uses **Stream.of(...)** and requires importing **java.util.stream.Stream** and **java.util.ArrayList**.

### 9.2. reduce(...) vs collect(...)

**reduce(...)** typically expresses value-based aggregation via an associative operation; **collect(...)** expresses updating a **mutable result container**. Do not pass a **mutable ArrayList** as the identity to **reduce(...)** and mutate it in the accumulator, especially in parallel execution. Collector provides the mechanism where **supplier creates independent state**, accumulator adds elements, and combiner merges states.

If you only need to sum **int** values or find **max**, specialized operations such as **sum()**, **max()**, or **reduce(...)** may be clearer. Do not reach for Collector.of out of habit for every terminal operation.

### 9.3. Prefer built-in Collectors when they fit the requirement

| Requirement | Usually prefer |
|---|---|
| Collect elements into a list | **toList()**, **Collectors.toList()**, **Collectors.toCollection(...)** |
| Collect into a set | **Collectors.toSet()**, **Collectors.toCollection(...)** |
| Join strings with a delimiter | **Collectors.joining(delimiter)** |
| Group by key | **Collectors.groupingBy(...)** |
| Build a Map from key/value | **Collectors.toMap(...)** with a merge policy if keys can collide |
| Transform the result of a built-in collector | **Collectors.collectingAndThen(...)** |
| Sum, count, min/max, basic stats | Corresponding collectors in **Collectors** |
| Custom accumulation state/rules/finisher | **Collector.of(...)** |

**Alternative to a custom immutable-list collector:**

~~~java
// Illustrative snippet requiring List, ArrayList, and Collectors imports:
List<String> result = names.stream().collect(
        Collectors.collectingAndThen(
                Collectors.toCollection(ArrayList::new),
                List::copyOf
        )
);
~~~

Or in Java 17+ when appropriate, **names.stream().toList()** already returns an unmodifiable list. Using Collector.of pays off when you want to reuse **new collection logic**, rather than rewriting an existing standard API.

## 10. How to test custom collectors

For a new collector, testing one example that "runs and looks right" is not enough. You need to verify:

1. **Empty source:** supplier and finisher yield a valid result per the problem specification.
2. **Single element:** accumulator loads the value properly.
3. **Multiple ordered elements:** result preserves encounter order when required.
4. **Splitting into two or three groups:** use separate buffers, merge them, and compare with direct accumulation.
5. **Parallel stream:** result is equivalent to sequential execution per collector semantics, not just one lucky run.
6. **Unusual data:** nulls, negative numbers, int/long limits, empty strings, missing group keys, depending on the business contract.
7. **Result properties:** whether the list is modifiable, whether the result is isolated from the accumulation container.
8. **Characteristics:** declare only those attributes that have been verified.

### Testing the combiner directly

You can invoke Collector components directly to verify the contract without depending on how the runtime partitions a parallel stream:

~~~java
// Illustrative snippet requiring java.util.StringJoiner,
// java.util.stream.Collector; assuming joinNames() is declared.
Collector<String, StringJoiner, String> c = joinNames();

StringJoiner left = c.supplier().get();
StringJoiner right = c.supplier().get();

c.accumulator().accept(left, "An");
c.accumulator().accept(left, "Binh");
c.accumulator().accept(right, "Chi");

StringJoiner combined = c.combiner().apply(left, right);
String result = c.finisher().apply(combined);

// result.equals("An | Binh | Chi") == true
~~~

Two containers are created via **two independent supplier.get() calls**, then merged. You can add tests merging with an empty container and merging three parts under different groupings.

**Do not call the accumulator again on a container already passed to the finisher** to infer Stream behavior: under the Collector contract, once an intermediate result has been passed to the finisher or consumed in a finalizing step, the runtime may treat the prior state as no longer usable. Manual test examples should follow the same discipline.

### Equivalence rather than relying on object identity

Some collectors return **A** after mutating **left**; others allocate a new **A** container when merging. Base tests on **result contents** per contract instead of asserting that every combiner call returns the exact same **left** reference.

If the collector declares **UNORDERED**, tests may compare element sets and occurrence counts rather than list order. If the collector preserves order, compare the finalized lists/signatures in exact source order.

## 11. Common mistakes when writing a Collector

### Mistake 1 — supplier reuses a single container

~~~java
// Do not share the same instance across all collect calls.
() -> sharedAccumulator
~~~

The supplier must create a new, independent container. Using a **static ArrayList** or shared instance causes state leakage across collections and risks race conditions in parallel execution.

### Mistake 2 — combiner discards data or fails to return a container

~~~java
// WRONG: ignores right
(left, right) -> left
~~~

**Collector.of** requires **BinaryOperator<A>** to return A. Even after adding all elements from right into left, you still need **return left**; unlike the **BiConsumer** combiner in **Stream.collect(...)**.

### Mistake 3 — declaring IDENTITY_FINISH incorrectly

~~~java
// Conceptually WRONG: finisher converts A to String,
// so IDENTITY_FINISH must not be declared.
Collector.of(
    StringBuilder::new,
    (builder, value) -> builder.append(value),
    (left, right) -> left.append(right),
    StringBuilder::toString,
    Collector.Characteristics.IDENTITY_FINISH
);
~~~

This is an **illustrative error snippet**, not for production use. The finisher may be skipped due to the characteristic, yielding the wrong result type. For any converting finisher, omit **IDENTITY_FINISH**.

### Mistake 4 — adding CONCURRENT to a non-thread-safe accumulator

~~~java
// WRONG if A is an unprotected mutable ArrayList or StringBuilder:
// Collector.Characteristics.CONCURRENT
~~~

**parallelStream()** with an ordinary collector does not require the accumulator itself to be safe for multiple threads writing to the same A; the runtime can keep separate state per branch. **CONCURRENT** is specifically a promise allowing concurrent writes to the same A, so never declare it merely to "enable parallelism".

### Mistake 5 — expecting order while declaring UNORDERED

If you want names joined in List order, keep the collector **ordered**. **UNORDERED** grants the runtime permission to drop encounter-order guarantees on the result; business correctness must match before selecting this characteristic.

### Mistake 6 — combining group averages directly

Suppose the first group has one value **10**, and the second group has nine values **0**. The overall average is **1**, whereas the average of the two group averages is **5**. A combiner taking **(averageLeft + averageRight) / 2** is wrong whenever group sizes differ. Store **sum and count** (or equivalent state) in A, and compute the average in the finisher. If using floating-point numbers, rounding error must also be considered.

### Mistake 7 — failing to handle empty sources

Collectors such as **min**, **max**, **average**, or **ratios** need defined behavior when count is 0. **Optional**, a structured empty result, or a meaningful domain exception may be better than a fake sentinel. The order report example uses **OptionalLong** for min/max.

### Mistake 8 — mapper/accumulator has side effects outside the collector

Do not increment global variables, call write APIs, modify the source being traversed, or write into a shared mutable map in the accumulator just to "save" allocating buffers. In parallel streams, invocation frequency and order are not a contract for external side effects.

### Mistake 9 — assuming a collector is always faster than a loop

A collector can increase temporary allocations, merge overhead, and memory usage. The decision to use **Collector.of** should rest on **clarity, reusability, and correctness**. If performance matters, benchmark with realistic data sizes and types; never assume parallel is faster than sequential.

### Mistake 10 — equating result immutability with immutability of A

Using **List.copyOf** in the finisher produces an unmodifiable result. Yet A was still a mutable **ArrayList** during accumulation. Do not expose or store references to A elsewhere and continue mutating it; if R holds direct references to mutable objects inside A, recognize that as potential state exposure even when R has a read-only interface type.

## 12. Collector design checklist before coding

A practical approach:

- **What is the result R?** Define its exact shape, units, empty rule, and whether it is modifiable.
- **What must be accumulated in A?** Usually enough information to merge accurately: sum/count, min/max, ordered list, etc.
- **Does supplier always create a new A?** Never share mutable variables across calls.
- **How does accumulator handle each T?** Does it validate null, numeric bounds, and data rules?
- **How does combiner merge two A instances?** Is data from both branches fully preserved? Does it depend on order?
- **Are A and R the same?** If not, choose the overload with **finisher**.
- **Which characteristics are guaranteed?** Defaulting to none is the safe choice until proven.
- **Does a standard collector already meet the requirement?** If so, prefer reusing it.
- **Have sequential, parallel, empty, and grouped cases been compared?** This catches combiner bugs that rarely appear in sequential runs alone.

## 13. Self-check exercises

**Question 1.** In **Collector<String, StringJoiner, String>**, what are the three types T, A, and R?

**Question 2.** For a collector accumulating into an **ArrayList** and returning that exact ArrayList, which **Collector.of** overload should be used? Which characteristic is added automatically?

**Question 3.** In **Collector.of**, does the combiner have type **BiConsumer<A,A>** or **BinaryOperator<A>**? How does that affect the code?

**Question 4.** A string-joining collector works in sequential mode but loses half the data in parallel mode. Which component should you inspect first?

**Question 5.** If the finisher creates **List.copyOf(accumulator)**, may **IDENTITY_FINISH** be declared?

**Question 6.** Does **parallelStream().collect(collector)** necessarily require the collector to have **CONCURRENT**?

**Question 7.** A collector computing an average keeps only the current average, and the combiner averages the two results. Why can this be wrong?

**Answers:**

1. **T = String**, **A = StringJoiner**, **R = String**.
2. Use the **three-function** overload: supplier, accumulator, combiner. It automatically carries **IDENTITY_FINISH**.
3. **BinaryOperator<A>**; it must return a merged **A**. **BiConsumer** is the combiner type of the **Stream.collect(supplier, accumulator, combiner)** overload.
4. Inspect the **combiner**: check whether it merges all elements from the right branch into the left branch and returns the result properly; then check identity/associativity laws.
5. **No.** The finisher converts A into an unmodifiable List, so this step must execute.
6. **No.** An ordinary collector can run in parallel using separate containers and the combiner; **CONCURRENT** is a promise supporting concurrent updates to the same container.
7. Groups can have different element counts. You must store at least **sum and count** or equivalent state to compute the weighted average accurately.

## 14. Key takeaways

**Collector.of(...)** lets you package how containers are created, elements are loaded, partial results are merged, and the final result is produced. View it through the four responsibilities **supplier → accumulator → combiner → finisher**, together with the **identity, associativity, and compatibility** laws.

Use the three-function overload when **A = R** and the result needs no transformation; use the overload with **finisher** when you need to create a different object, normalize data, or lock down the result against mutation. Do not attach **IDENTITY_FINISH**, **UNORDERED**, or **CONCURRENT** unless their contracts are genuinely satisfied. **A correct combiner** is mandatory even when most executions are sequential.

### Official documentation

- [Collector<T,A,R> and Collector.of — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.html): factory signatures, identity/associativity contracts, and collection constraints.
- [Collector.Characteristics — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.Characteristics.html): **IDENTITY_FINISH**, **UNORDERED**, **CONCURRENT**.
- [Stream.collect — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): both **collect(...)** overloads and mutable reduction semantics.
- [Collectors — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): **toCollection**, **groupingBy**, **collectingAndThen**, and built-in collectors.