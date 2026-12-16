# Captured Objects Can Still Mutate Even When the Reference Is Not Reassigned

## 1. Opening Scenario: The Lambda Does Not Change the "Variable" Yet Still Sees Data Change

In Java, a lambda expression can use a local variable from an outer scope if that variable is **`final` or effectively final**. Learners sometimes misinterpret this as: "The data used by the lambda cannot change."

Consider this Java 17 example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class CaptureDemo {
    public static void main(String[] args) {
        final List<String> names = new ArrayList<>();
        names.add("An");

        Supplier<Integer> count = () -> names.size();

        System.out.println(count.get()); // 1

        names.add("Binh");

        System.out.println(count.get()); // 2
    }
}
```

The local variable `names` is declared `final`, so its **reference cannot be reassigned** to a different list. However, the `ArrayList` object it points to can still be modified via `add`, `remove`, or `set`. The `count` lambda observes **the same list**, and when called the second time, its size has changed.

This is neither a compiler bug nor a contradiction of Java's capture rule. That rule protects **the local variable binding**, not **the entire state of the object on the heap**.

This lesson belongs to the **Lambdas in Java** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will use this very distinction to understand capture, side effects, data immutability, pure-function thinking, Stream processing, and the consequences when callbacks execute later or across multiple threads.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish a **non-reassigned reference** from an **unmodifiable object**.
2. Explain the `final` / `effectively final` condition when a lambda uses a local variable.
3. Predict whether a lambda will observe a **captured snapshot value** or the **current state of an object**.
4. Identify side effects from mutating captured objects, aliasing risks, and race conditions.
5. Use snapshots, immutable types, and Stream operations to keep logic easy to reason about.
6. Choose the right boundary between **pure interfaces** and **intentional state**.

## 2. Two Different Questions: Which Reference and Which Object?

For a reference-type variable in Java, we need to distinguish:

- **Reference variable**: holds a reference to access an object.
- **Object**: may contain its own fields and data structures, which may or may not be mutable depending on design.

```text
Variable names                 Object on the heap
┌────────────────┐             ┌──────────────────────────┐
│ final reference│ ──────────> │ ArrayList                 │
│ names          │             │ ["An"]                    │
└────────────────┘             └──────────────────────────┘
           │                                  │
           │ cannot point elsewhere           │ add("Binh") is still valid
           ▼                                  ▼
     not reassigned                      ["An", "Binh"]
```

These two operations have different meanings:

```java
final List<String> names = new ArrayList<>();

names.add("An");                    // Valid: mutates the list's state.
// names = new ArrayList<>();      // Compile error: reassigns a final variable.
```

If the object is an **immutable** type, such as `String`, operations like `concat` return a new value instead of mutating the old string. However, `final` by itself does not make every kind of object immutable:

```java
final String text = "a";
String extended = text.concat("b"); // text is still "a".

final StringBuilder builder = new StringBuilder("a");
builder.append("b");                 // builder now contains "ab".
```

**Core point:** `final` on a reference variable states that **the variable is not reassigned**; immutability of the object must be guaranteed by **the type, API, ownership, or runtime design**.

## 3. Java's Rule: Captured Local Variables Must Be Effectively Final

### 3.1. `final` and `effectively final`

A local variable is called **effectively final** if it is not declared `final` yet is used in a way that satisfies the assignment rules of a `final` variable: after obtaining an appropriate value, the variable is not reassigned or modified via `++`/`--`.

```java
import java.util.function.IntSupplier;

public class FinalCapture {
    public static void main(String[] args) {
        int base = 10;              // No final keyword written.
        IntSupplier sum = () -> base + 5;

        System.out.println(sum.getAsInt()); // 15

        // base = 20;  // If this line is added, base is no longer
                       // effectively final; the lambda will not compile.
    }
}
```

At compile time, Java checks whether the captured variable is reassigned anywhere in the relevant scope; this **does not depend on whether the reassignment runs before or after the lambda is invoked**.

```java
int multiplier = 2;
java.util.function.IntUnaryOperator f = n -> n * multiplier;

// multiplier++; // Invalid while the lambda still captures multiplier.
```

A local variable **does not need the `final` keyword** if it is not actually reassigned. In readable code, write `final` when it clarifies intent; do not treat `final` as a mandatory syntactic requirement for all lambdas.

### 3.2. Why Does Java Impose This Limit?

A method's local variables belong to the method's execution scope, whereas a lambda can **be retained and executed after the method that created it has finished**.

```java
import java.util.function.IntSupplier;

static IntSupplier createSupplier(int input) {
    int local = input * 2;
    return () -> local + 1;
}

// Supplier can be called after createSupplier has returned.
```

Java lets the lambda keep **the value it needs from the local variable**, rather than letting the lambda write back to the local stack variable as a mutable slot. For primitive types, that is the primitive value; for reference types, that is the **reference value pointing to an object**.

The effectively final restriction eliminates ambiguity over whether "the lambda modifies the original method's local variable," while avoiding certain lifetime and variable-sharing issues. Still, it **does not solve** issues involving mutable state inside the referenced object.

### 3.3. Assigning Once and Then Capturing

A variable without an initializer at declaration can still be assigned exactly once along valid branches, then captured:

```java
import java.util.function.Supplier;

static Supplier<String> selectName(boolean premium) {
    String selected;

    if (premium) {
        selected = "premium";
    } else {
        selected = "standard";
    }

    return () -> selected;
}
```

This is an example of a variable **assigned before use** and effectively final. You must not reassign `selected` afterward if you want to capture it in a lambda.

## 4. A Captured Object Can Change After the Lambda Is Created

Suppose:

```java
import java.util.function.IntSupplier;

final class MutableBox {
    int value;

    MutableBox(int value) {
        this.value = value;
    }
}

public class CaptureObject {
    public static void main(String[] args) {
        final MutableBox box = new MutableBox(10);
        IntSupplier readValue = () -> box.value;

        System.out.println(readValue.getAsInt()); // 10

        box.value = 20;

        System.out.println(readValue.getAsInt()); // 20
    }
}
```

Let us trace the mechanism accurately:

1. The lambda references `box`, a `final` local variable.
2. The captured value is the **reference to MutableBox**, not a deep copy of the object.
3. The field `box.value` is read **when the lambda executes**.
4. The assignment `box.value = 20` mutates the state of the same object.
5. Thus two invocations of the lambda observe two different values.

There is no reassignment of `box`. The effectively final rule remains satisfied.

### 4.1. What If You Want to Capture a Fixed Value?

Take a snapshot of the needed data before creating the lambda:

```java
final MutableBox box = new MutableBox(10);

final int frozenValue = box.value;

IntSupplier liveReader = () -> box.value;
IntSupplier snapshotReader = () -> frozenValue;

box.value = 20;

System.out.println(liveReader.getAsInt());     // 20
System.out.println(snapshotReader.getAsInt()); // 10
```

The two suppliers hold **two different kinds of data**:

| Lambda | What does it capture? | Value after `box.value` changes |
| --- | --- | --- |
| `() -> box.value` | Reference to a mutable object | Reads current state at invocation time |
| `() -> frozenValue` | Copied `int` value | Remains 10 |

This is especially important for callbacks that run later, run asynchronously, or are stored in an event system.

## 5. Does a Lambda "Capture a Reference" or "Capture an Object"?

Expressed accurately at the level of Java semantics: **a reference-type local variable is captured by its reference value**. In other words, Java **does not automatically clone objects**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> source = new ArrayList<>(List.of("A"));

Supplier<List<String>> getSameList = () -> source;
Supplier<Integer> getSize = () -> source.size();

source.add("B");

System.out.println(getSize.get());     // 2
System.out.println(getSameList.get()); // [A, B]
```

`getSameList` returns the exact captured list. The caller can even modify that list:

```java
getSameList.get().add("C");
System.out.println(source); // [A, B, C]
```

This is a **mutable reference leak across an interface**. If the goal is a pure function returning unchanging data, avoid returning a mutable object directly owned by other code.

### 5.1. Non-Reassigned Reference vs. Data Snapshot

With a list:

```java
final List<String> source =
    new ArrayList<>(List.of("A", "B"));

final List<String> snapshot = List.copyOf(source);

Supplier<List<String>> live = () -> source;
Supplier<List<String>> fixed = () -> snapshot;

source.add("C");

System.out.println(live.get());  // [A, B, C]
System.out.println(fixed.get()); // [A, B]
```

`List.copyOf` creates a **structurally unmodifiable** list from existing elements, unaffected by later additions or removals on `source`. The example assumes elements are non-null; `List.copyOf` disallows null elements.

However, this snapshot is **shallow**: if inner elements are mutable objects, those objects can still be modified from elsewhere. We will analyze this closely in a later section.

## 6. `final` on a Field Does Not Freeze the Object Either

The effectively final rule for **captured local variables/parameters** does not mean an object's fields cannot change. A `final` field pointing to a mutable list still permits mutating the list:

```java
import java.util.ArrayList;
import java.util.List;

final class EventBuffer {
    private final List<String> events = new ArrayList<>();

    void append(String event) {
        events.add(event);
    }

    int size() {
        return events.size();
    }
}

EventBuffer buffer = new EventBuffer();
buffer.append("created");
buffer.append("paid");

System.out.println(buffer.size()); // 2
```

The `events` field is never reassigned to another `List` after initialization; **the elements inside the `List` still change**.

This directly impacts lambdas:

```java
import java.util.function.IntSupplier;

final class EventCounter {
    private final List<String> events = new ArrayList<>();

    IntSupplier createCounter() {
        return () -> events.size();
    }

    void append(String event) {
        events.add(event);
    }
}
```

The `Supplier` returned by `createCounter` will see the size change as `append` adds elements. In an instance lambda, `events` is accessed through `this`, not as a size snapshot taken at lambda creation time.

### 6.1. Lambdas and `this` in Java

In Java, `this` inside an instance lambda refers to the **lexically enclosing object**, not a separate "lambda instance" `this` like in an anonymous inner class.

```java
import java.util.function.Supplier;

final class Dashboard {
    private int refreshCount = 0;

    Supplier<Integer> readRefreshCount() {
        return () -> this.refreshCount;
    }

    void refresh() {
        refreshCount++;
    }
}
```

Calling `refresh` after creating the supplier can change `get`'s result. That is the state of the `Dashboard` object, and the lambda can retain a reference to `this` long enough for that state to continue being observed.

Key distinction: **a field is not a local variable**. The effectively final requirement does not govern reading/writing fields the way it governs captured local variables.

## 7. Local Variables, Fields, and Static Fields: Three Mechanisms to Distinguish

| Data source used by lambda | Requires effectively final? | What happens when data changes? |
| --- | --- | --- |
| Primitive `int` local variable | Yes | Variable cannot be reassigned after capture; lambda uses fixed value |
| Reference `Box` local variable | Yes for **the reference variable** | Fields of `Box` can still change |
| Instance field `this.counter` | Not under local capture rule | Lambda can read the new field value at execution time |
| Static field `AppConfig.current` | Not under local capture rule | Lambda reads current static state at execution time |
| Immutable value snapshotted into local | Yes | Unaffected if the original source changes later |

Mutable field example:

```java
import java.util.function.IntSupplier;

final class Scorer {
    private int bonus = 5;

    IntSupplier scoreFromField(int base) {
        // base is effectively final; bonus is an instance field.
        return () -> base + bonus;
    }

    void setBonus(int nextBonus) {
        bonus = nextBonus;
    }
}
```

Sequential usage:

```java
Scorer scorer = new Scorer();
IntSupplier score = scorer.scoreFromField(100);

System.out.println(score.getAsInt()); // 105
scorer.setBonus(20);
System.out.println(score.getAsInt()); // 120
```

If you want "the score at task-creation time," snapshot `bonus` into a local variable:

```java
IntSupplier scoreFromSnapshot(int base) {
    final int fixedBonus = bonus;
    return () -> base + fixedBonus;
}
```

Choosing **live field** vs. **snapshot** is a business decision, not an inconsequential syntax detail.

## 8. Ways to "Work Around Effectively Final" and Why to Be Careful

Learners sometimes run into compile errors when trying to increment a counter inside a lambda:

```java
int count = 0;

// Fails to compile because count is modified inside the lambda:
// Runnable increase = () -> count++;
```

A common workaround is a single-element array:

```java
final int[] count = {0};

Runnable increase = () -> count[0]++;

increase.run();
increase.run();

System.out.println(count[0]); // 2
```

The program compiles because `count` is a `final` reference to an array, while `count[0]` is a mutable element. Yet compiling **does not turn the callback into a pure function**.

With an array:

- Every callback holding `count` shares the same numeric cell.
- Results depend on how many times and in what order callbacks execute.
- Under multi-threading, `count[0]++` is **not atomic** and lost updates can occur.
- Readers must track a stateful temporary variable instead of a computation expressed via a return value.

If you only want to count elements, prefer operations expressing that intent directly:

```java
import java.util.List;

List<String> values = List.of("a", "bbb", "cc");

long longNames = values.stream()
    .filter(value -> value.length() >= 2)
    .count();

System.out.println(longNames); // 2
```

If you need to accumulate a result structure, consider `collect`, `reduce`, or an explicit loop. **Do not invent a "mutable box" merely to bypass language restrictions** when appropriate Stream operations already exist.

## 9. `AtomicInteger`: Safer Mutation Does Not Mean Pure

`AtomicInteger` is a tool for numeric state with atomic operations in multi-threaded environments:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger(0);

Runnable increment = counter::incrementAndGet;

increment.run();
increment.run();

System.out.println(counter.get()); // 2
```

`counter` is an effectively final reference if used inside a lambda, yet the internal contents of `AtomicInteger` still change. It is appropriate when you need an **intentionally shared counter**.

Important points:

- `AtomicInteger.incrementAndGet` guarantees atomic updates for that counter itself.
- `AtomicInteger` **does not make the callback pure**.
- It does not automatically guarantee correctness across multiple interdependent business operations.
- It does not replace transactions or locks when multiple fields must be updated consistently.

An example to avoid when the goal is merely counting elements matching a condition:

```java
AtomicInteger count = new AtomicInteger();

values.stream()
    .filter(value -> value.length() >= 2)
    .forEach(value -> count.incrementAndGet());

int result = count.get();
```

In a simple sequential run, the result may look right. Yet the number of matching elements is already clearly and directly expressed by `stream.filter(...).count()`. Using side effects in `forEach` makes the code harder to reason about, especially if later switched to a parallel stream.

### 9.1. Callbacks to Atomic Update Methods Should Be Pure

Some atomic update operations such as `updateAndGet` may **re-invoke the update function** if compare-and-set fails due to contention.

```java
AtomicInteger balance = new AtomicInteger(10);

balance.updateAndGet(current -> current + 1);
```

The function `current -> current + 1` has no side effects, so it can be safely retried. If the callback sent an email or logged a business action inside, retries could cause the effect to occur multiple times. Therefore, even when using concurrency primitives, **the new-value computation function should have no side effects**.

## 10. In Streams, Lambdas May Run Later Than When Created

A stream pipeline generally evaluates intermediate operations like `map` and `filter` **lazily**: building the pipeline does not necessarily execute the callbacks immediately. They run when a **terminal operation** such as `toList`, `collect`, `reduce`, or `count` executes, and may not run on all elements depending on optimizations and short-circuiting.

```java
import java.util.List;
import java.util.stream.Stream;

final MutableBox factor = new MutableBox(2);

Stream<Integer> pipeline = List.of(1, 2, 3)
    .stream()
    .map(n -> n * factor.value);

factor.value = 3;

List<Integer> result = pipeline.toList();

System.out.println(result); // [3, 6, 9]
```

When `pipeline` is created, the lambda holds a reference to `factor`. The field `factor.value` is read only when the `map` steps actually execute, i.e., when the terminal operation drives the pipeline. Because the value is `3` by then, the output multiplies by `3`.

If you want the computation to always use the initial factor, capture the primitive value:

```java
final MutableBox factor = new MutableBox(2);
final int snapshotFactor = factor.value;

Stream<Integer> pipeline = List.of(1, 2, 3)
    .stream()
    .map(n -> n * snapshotFactor);

factor.value = 3;

System.out.println(pipeline.toList()); // [2, 4, 6]
```

### 10.1. A Stream Cannot Be Reused After a Terminal Operation

A `Stream` is not an immutable list you can iterate over repeatedly. After running a terminal operation, do not reuse that stream:

```java
Stream<Integer> numbers = List.of(1, 2, 3).stream();

long count = numbers.count();

// Cannot reuse a consumed stream:
// List<Integer> again = numbers.toList();
```

To run the computation again, create a new stream or keep the source data and appropriate computation structure.

### 10.2. Source State Must Also Remain Stable

If the source is a mutable list and is modified between creating the pipeline and running the terminal operation, the program may observe altered state or encounter errors depending on the source type and mutation timing. Different collections/spliterators have different characteristics; never assume every stream is a snapshot.

For reproducible computations, take a **data snapshot** at an appropriate boundary, or ensure no other party modifies the source during processing.

## 11. Hazards in Streams: Non-Interference and Stateless Behavior

Java's Stream API requires paying close attention to **non-interfering** callbacks and, in most cases, **stateless** callbacks that do not depend on mutable state shared across elements.

Anti-example:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("a", "b", "c"));

source.stream()
    .forEach(item -> source.add(item.toUpperCase()));
```

This snippet mutates the very source being traversed. With `ArrayList`, it can trigger `ConcurrentModificationException` or behavior violating the pipeline's processing assumptions. Even if another collection structure does not throw, you cannot conclude that an interfering callback is safe or properly ordered.

A better approach is **creating a new list**:

```java
List<String> source = List.of("a", "b", "c");

List<String> uppercased = source.stream()
    .map(String::toUpperCase)
    .toList();

// source: [a, b, c]
// uppercased: [A, B, C]
```

In Java 16+ and Java 17, `Stream.toList()` returns a structurally unmodifiable list. However, if elements are mutable objects, those elements can still be modified through other references; it does not automatically perform a deep copy.

### 11.1. Do Not Rely on Side Effects in `peek` to Build Results

`peek` is mainly useful for observation/debugging, yet callbacks in Stream operations might not run under certain optimizations, especially when the terminal operation's result does not need to inspect element contents.

```java
List<String> words = List.of("a", "b", "c");

long size = words.stream()
    .peek(System.out::println)
    .count();
```

Do not assume this example always prints three lines: if the source size is known and intermediate operations do not alter element count, `count` may leverage the known size without iterating through elements. Therefore **do not use `peek` as a place where a required business effect must happen**.

### 11.2. A `map` with Side Effects Is No Longer Purely a Value Transformation

```java
final List<String> audit = new ArrayList<>();

List<String> values = List.of("a", "b").stream()
    .map(item -> {
        audit.add("processed:" + item);
        return item.toUpperCase();
    })
    .toList();
```

In typical sequential execution, `audit` receives entries. Yet the callback mutated a `List` outside the pipeline. Switching to a parallel stream, or using another terminal operation with different optimizations, can change execution order, frequency, or timing. Separate generated data from I/O/auditing:

```java
record ProcessedItem(String value, String auditText) {}

List<ProcessedItem> processed = List.of("a", "b").stream()
    .map(item -> new ProcessedItem(
        item.toUpperCase(),
        "processed:" + item
    ))
    .toList();

// The orchestration layer can emit auditText afterward,
// under a defined ordering and failure contract.
```

This creates **data describing the work**, rather than performing audit side effects inside the callback. Actually writing audits to external systems still belongs at the effect boundary, where appropriate write, error, and synchronization policies exist.

## 12. Parallelism Amplifies Risk: `final` Does Not Guarantee Thread Safety

One of the most common reasoning errors is: "The captured variable is `final`, so the lambda is thread-safe." That is **false**.

```java
import java.util.stream.IntStream;

final int[] counter = {0};

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> counter[0]++);

System.out.println(counter[0]);
// Not guaranteed to be 100000.
```

`counter` is a `final` reference to a one-element array. Yet `counter[0]++` consists of a read, increment, and write; multiple threads can interleave and lose updates.

**`final` only prevents reassigning the reference variable**; it does not make `counter[0]++` atomic, does not synchronize threads, and does not establish a consistency protocol for the object.

### 12.1. What Is a Data Race?

A **data race** can occur when multiple threads access the same mutable variable, at least one access is a write, and the accesses lack proper synchronization (*happens-before*).

Consequences can include:

- Lost updates when incrementing counters.
- Reading stale values or observing unexpected ordering.
- Violating invariants of a multi-field object.
- Hard-to-reproduce behavior dependent on scheduling.

This is a **Java Memory Model** issue, not a lambda syntax issue.

### 12.2. Better Ways to Count

When you only need to count:

```java
long count = IntStream.range(0, 100_000)
    .parallel()
    .count();

System.out.println(count); // 100000
```

No shared mutable array is needed. If the problem is a sum:

```java
long total = IntStream.rangeClosed(1, 100)
    .parallel()
    .mapToLong(n -> n)
    .sum();

System.out.println(total); // 5050
```

Terminal operations like `count` and `sum` are designed to combine results according to Stream semantics without requiring users to manage a shared counter.

### 12.3. `volatile` Does Not Make Increment Atomic

A `volatile int count` field gives accesses visibility and ordering guarantees under the Java Memory Model, yet `count++` remains a sequence of **read -> increment -> write**, not an atomic operation.

When you intentionally need to update a shared counter, you can use `AtomicInteger`, `LongAdder`, or appropriate synchronization. But if the computation merely needs a final aggregate from input elements, prefer a **no-shared-state** design using `reduce`/`collect`.

## 13. `Collectors`: Aggregating Results Without Manually Sharing an Accumulator

Java Streams provide `Collector` implementations for common aggregations:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Purchase(String category, int quantity) {}

List<Purchase> purchases = List.of(
    new Purchase("book", 2),
    new Purchase("pen", 3),
    new Purchase("book", 1)
);

Map<String, Integer> quantityByCategory =
    purchases.stream().collect(
        Collectors.groupingBy(
            Purchase::category,
            Collectors.summingInt(Purchase::quantity)
        )
    );

System.out.println(quantityByCategory);
// {book=3, pen=3}, Map display order is not guaranteed here.
```

Instead of mutating an external `HashMap` inside a `forEach` callback, we describe the aggregation via a Collector with a **supplier, accumulator, and combiner** conforming to the Stream contract.

### 13.1. A Collector May Use Mutation Internally, Yet Encapsulates It

Aggregating data may involve updating intermediate structures internally. What matters is:

- The accumulator is managed according to Collector rules.
- The combiner knows how to merge partial results.
- The result has a clear contract rather than depending on a race over a shared variable.
- When running in parallel, compatible Collectors and sources achieve the expected semantics.

This illustrates a Functional Programming idea: **local mutation can exist inside an implementation, while the interface expresses a clean value aggregation**.

However, not every Collector returns an immutable structure. For example, `Collectors.toList()` makes no guarantees about the exact `List` type or immutability; check the API and choose `Stream.toList()`, `Collectors.toUnmodifiableList()`, or take a snapshot if the contract requires it.

### 13.2. Associativity and Ordering Under Parallelism

Parallel reduction generally requires an **associative** combining operation (independent of parenthesization) along with a suitable identity element. Still, if the operation is **non-commutative**, element ordering can remain part of the result.

For instance, string concatenation is associative but non-commutative. When designing a custom Collector, determine whether encounter order must be preserved and which Stream/Collector constraints must be honored.

Do not use an external accumulator and hope parallel stream execution matches the input order.

## 14. Aliasing: Two Lambdas Can Hold the Same Object

Not just one lambda—multiple callbacks can capture **the same reference**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

final List<String> messages = new ArrayList<>();

Runnable writer = () -> messages.add("hello");
Supplier<Integer> reader = () -> messages.size();

writer.run();
System.out.println(reader.get()); // 1

writer.run();
System.out.println(reader.get()); // 2
```

`messages` is a shared mutable object. One callback writes while another reads. In sequential execution, behavior is straightforward to predict; in asynchronous or multi-threaded code, it requires synchronization and can create races.

### 14.1. Capture Does Not Copy Objects

Diagrammatically:

```text
Lambda A ── captured reference ──┐
                                 ▼
                             ┌─────────┐
                             │  List   │
                             └─────────┘
                                 ▲
Lambda B ── captured reference ──┘

One lambda mutates List → the other lambda can see the change.
```

When reading code, check **who else still holds the reference**:

- The code that created the lambda.
- Another lambda.
- An object registering the callback.
- A thread/task submitted to an executor.
- An object returned from a method.
- A singleton or static field.

You cannot prove data will not change solely because the variable used in a lambda is `final`.

## 15. Shallow Snapshots, Deep Snapshots, and Ownership

### 15.1. `Collections.unmodifiableList` Is Only a View

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> original = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(original);

original.add("B");

System.out.println(view); // [A, B]

// view.add("C"); // Throws UnsupportedOperationException.
```

`view` blocks modification **through the view itself**, yet still reflects mutations made to the underlying list.

### 15.2. `List.copyOf` Creates a Structural Snapshot

```java
List<String> original = new ArrayList<>(List.of("A"));
List<String> snapshot = List.copyOf(original);

original.add("B");

System.out.println(snapshot); // [A]
```

`snapshot` is unaffected by adding `"B"` to the source list because its membership was copied. Still, mutable element objects share references.

### 15.3. A `record` May Only Be Immutable at the Field Level

```java
import java.util.ArrayList;
import java.util.List;

record Profile(String name, List<String> roles) {}

List<String> mutableRoles = new ArrayList<>(List.of("reader"));
Profile profile = new Profile("Lan", mutableRoles);

mutableRoles.add("admin");

System.out.println(profile.roles()); // [reader, admin]
```

`Profile` is a record whose component fields are final, yet the `List` itself remains mutable. To protect the snapshot, normalize it in the constructor:

```java
record SafeProfile(String name, List<String> roles) {
    SafeProfile {
        roles = List.copyOf(roles);
    }
}
```

The record compact constructor lets you reassign parameter values before they are stored in the record's fields. Then `roles` is structurally unmodifiable and does not share additions/removals with the original list.

If elements of `roles` are mutable objects, a **deeper copying/encapsulation** strategy is needed. Since `String` is immutable, the example above fits ordinary role lists.

### 15.4. Capturing a Snapshot into a Lambda

```java
List<String> mutableSource =
    new ArrayList<>(List.of("A", "B"));

final List<String> capturedSnapshot =
    List.copyOf(mutableSource);

Supplier<Integer> count = () -> capturedSnapshot.size();

mutableSource.add("C");

System.out.println(count.get()); // 2
```

If the requirement is "the count at the time the task was scheduled," a snapshot is right. If the requirement is "the latest count at processing time," a snapshot may be wrong for the business logic. **Immutability is a tool to uphold a contract, not a goal isolated from requirements.**

## 16. Business Case: Policy Changes After Callback Creation

A scoring system has a bonus-point policy. If a callback is created now but runs later, you must decide whether it uses the **current policy** or the **policy at scheduling time**.

### 16.1. Live-State Reading Version

```java
import java.util.function.IntUnaryOperator;

final class MutablePolicy {
    int bonus;

    MutablePolicy(int bonus) {
        this.bonus = bonus;
    }
}

final MutablePolicy policy = new MutablePolicy(5);

IntUnaryOperator score = base -> base + policy.bonus;

System.out.println(score.applyAsInt(100)); // 105

policy.bonus = 20;

System.out.println(score.applyAsInt(100)); // 120
```

The `score` function gives **different results for the same `base`**, because it also depends on mutable `policy.bonus`. It is not a pure function purely from `int` to `int`.

### 16.2. Policy Snapshot Version

```java
final MutablePolicy policy = new MutablePolicy(5);

final int bonusAtScheduling = policy.bonus;

IntUnaryOperator score =
    base -> Math.addExact(base, bonusAtScheduling);

policy.bonus = 20;

System.out.println(score.applyAsInt(100)); // 105
```

This function uses a fixed value. `Math.addExact` can throw `ArithmeticException` on integer overflow; within valid non-overflowing inputs, the calculation is deterministic. We have decoupled the mutable dependency from the callback.

### 16.3. Modeling Policy as Explicit Data

```java
record ScoringPolicy(int bonus) {}

static int calculateScore(
    int base,
    ScoringPolicy policy
) {
    return Math.addExact(base, policy.bonus());
}
```

The caller decides which policy version to pass:

```java
ScoringPolicy oldPolicy = new ScoringPolicy(5);
ScoringPolicy newPolicy = new ScoringPolicy(20);

calculateScore(100, oldPolicy); // 105
calculateScore(100, newPolicy); // 120
```

This makes the dependency explicit in the signature and aligns with **functional core, imperative shell**: the orchestration layer picks the policy version; the computation core solely transforms values.

### 16.4. Choosing Live vs. Snapshot Based on Actual Requirements

| Need | Suitable model |
| --- | --- |
| Compute using the policy active when transaction was created | Policy snapshot, store version |
| Always reflect the latest configuration | Live state read across a synchronized boundary |
| Audit computed results | Pure function taking input data + policy version |
| Task dispatched to run hours later | Pass immutable payload and idempotency key if needed |
| Global config dependency that should stay easy to test | Dependency injection or parameter snapshot |

What must be preserved is the **business definition of effective timing**, not simply asking "did we write `final`?"

## 17. When Callbacks Escape Call Scope: Lifetime and Memory

A lambda can be stored in a field, collection, event listener, or task queue. When that happens, objects it holds may live longer than anticipated.

```java
import java.util.ArrayList;
import java.util.List;

final class JobQueue {
    private final List<Runnable> jobs = new ArrayList<>();

    void add(Runnable job) {
        jobs.add(job);
    }
}

JobQueue queue = new JobQueue();

List<byte[]> largeData = new ArrayList<>();
largeData.add(new byte[1_000_000]);

queue.add(() -> System.out.println(largeData.size()));
```

While the queue retains the lambda, the lambda may keep a reference to `largeData` and prevent the garbage collector from reclaiming it, even after the method creating the lambda finishes. Exact retention depends on which references the lambda actually uses and how the JVM implements it, yet **captured data lifetime is an important thing to review**.

Avoid capturing a whole large object or `this` of a long-lived service merely to read a couple of values. You can extract a small snapshot with just the needed values:

```java
final int initialSize = largeData.size();

queue.add(() -> System.out.println(initialSize));
```

This version only needs to capture an `int`, and it also changes semantics from "current size" to "size at scheduling time." Only do so if that matches the business contract.

### 17.1. Registering and Unregistering Listeners

If an API requires **the exact same listener object** to unregister, creating a fresh lambda on each call may fail to unregister the old listener:

```java
Runnable listener = () -> System.out.println("changed");

// service.addListener(listener);
// ...
// service.removeListener(listener); // Use the same listener reference.
```

Do not assume two lambdas with identical expressions always share the same object identity. Capturing extra mutable objects can also keep resources alive until the listener is removed.

## 18. Do Method References Avoid Mutable State?

**No.** A method reference such as `list::size` or `counter::incrementAndGet` is just another way to provide a functional interface.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

List<String> list = new ArrayList<>();
IntSupplier size = list::size;

System.out.println(size.getAsInt()); // 0

list.add("A");

System.out.println(size.getAsInt()); // 1
```

`list::size` is a **bound method reference**: the receiver expression is evaluated when creating the method reference, and subsequent calls invoke the method on that receiver. It does not capture the result of `size()` at creation time.

Similarly:

```java
AtomicInteger counter = new AtomicInteger(0);
Runnable increment = counter::incrementAndGet;

increment.run();
```

The method reference still mutates state inside `counter`. Therefore choose method references when they **clarify the call**, not to "purify" a stateful operation.

### 18.1. Do Not Confuse Capturing the Receiver with Capturing the Return Value

```java
List<String> names = new ArrayList<>();
names.add("A");

IntSupplier live = names::size;
final int fixed = names.size();
IntSupplier snapshot = () -> fixed;

names.add("B");

live.getAsInt();     // 2
snapshot.getAsInt(); // 1
```

The code looks similar yet carries different data semantics.

## 19. Lambdas in Loops: Capturing Index Values Properly

The control variable of a classic `for` loop is usually **not effectively final** because it keeps incrementing:

```java
import java.util.ArrayList;
import java.util.List;

List<Runnable> jobs = new ArrayList<>();

for (int i = 0; i < 3; i++) {
    // Does not compile if capturing i because i changes:
    // jobs.add(() -> System.out.println(i));

    final int index = i;

    jobs.add(() -> System.out.println(index));
}

jobs.forEach(Runnable::run); // 0, 1, 2
```

Each iteration creates a new `index` variable with a fixed value; the lambdas capture their respective values.

### 19.1. Variables in Enhanced-For

With enhanced-for, the loop variable can be captured when it remains effectively final within each iteration:

```java
List<String> names = List.of("An", "Binh");
List<Runnable> jobs = new ArrayList<>();

for (String name : names) {
    jobs.add(() -> System.out.println(name));
}

jobs.forEach(Runnable::run); // An, Binh
```

An important distinction remains: if `name` is a **reference to a mutable object**, that object can be mutated after the lambda is created. Having a valid per-iteration variable binding does not mean the input objects are immutable.

## 20. Mutating a Captured Object Can Break Pure-Function Laws

Algebraic laws in FP such as Functor identity/composition or equational substitution are typically reasoned about for **pure functions**.

Consider multiplying by a mutable factor:

```java
final MutableBox factor = new MutableBox(2);

java.util.function.IntUnaryOperator multiply =
    n -> n * factor.value;
```

If `factor.value` changes between two calls, `multiply(3)` can return `6` and then `9`. The function is no longer an `int → int` mapping depending solely on `n`.

### 20.1. Two `map` Calls with Shared State

```java
final MutableBox box = new MutableBox(1);

java.util.function.UnaryOperator<Integer> f = n -> {
    box.value++;
    return n + box.value;
};
```

If `f` is used in a Stream or pipeline, the result depends on **invocation count** and **element ordering**. Fusing two `map` calls, switching to a parallel stream, or using a different terminal operation can alter when state is mutated.

Do not mechanically apply the law:

```text
map(g, map(f, xs)) = map(x -> g(f(x)), xs)
```

when `f`/`g` carry mutable shared state. With pure functions and appropriate value equality, the law is a sound basis for refactoring; with side effects, **observable semantics** can diverge.

### 20.2. Converting to a Pure Function

Instead of letting the function read an external mutable factor:

```java
static int multiply(int n, int factor) {
    return Math.multiplyExact(n, factor);
}
```

At the boundary, select the factor to use:

```java
final int factorSnapshot = factor.value;

List<Integer> result = List.of(1, 2, 3)
    .stream()
    .map(n -> multiply(n, factorSnapshot))
    .toList();
```

With controlled input data and no overflow, the same elements and factor yield the same result. Pipeline transformations are now far easier to reason about.

## 21. When Is a Stateful Lambda the Right Choice?

Not all state is bad. Some callbacks are designed to produce **intentional effects**:

- A `Consumer<Event>` sending events to a logger.
- A `Runnable` updating UI on the UI thread.
- A `Consumer<Message>` writing to a synchronized buffer.
- A `Supplier<Instant>` reading the current time from a clock.
- A `Runnable` incrementing an operational monitoring counter.

In those cases, **use honest names and contracts**:

```java
import java.util.function.Consumer;

Consumer<String> logEvent =
    event -> System.out.println("event=" + event);

logEvent.accept("started");
```

`logEvent` has an I/O side effect. It can fit perfectly inside an orchestration layer, but should not be advertised as a pure function merely because it is written as a lambda.

### 21.1. Functional Core, Imperative Shell

One way to partition responsibilities:

```text
Input from user or API
             │
             ▼
Imperative shell
  - read clock / DB / network
  - take data snapshot
  - verify permissions and state
             │
             ▼
Functional core
  - value-taking functions
  - immutable data
  - pure map / filter / reduce
  - return plan or result
             │
             ▼
Imperative shell
  - execute I/O
  - write logs
  - manage transactions
  - retry, timeout, cancellation
```

Lambdas can appear in both layers. **Lambda syntax does not determine whether a function is pure or effectful**; that depends on what data is read, what state is written, and the callback's contract.

## 22. Turning State Mutation into Explicit Data

When a computation genuinely has state, you can model state passed via parameters instead of holding a mutable object outside the lambda.

```java
record CounterState(int count) {}

static CounterState increment(
    CounterState state,
    int delta
) {
    return new CounterState(
        Math.addExact(state.count(), delta)
    );
}
```

Usage:

```java
CounterState start = new CounterState(0);
CounterState first = increment(start, 1);
CounterState second = increment(first, 2);

// start.count()  = 0
// first.count()  = 1
// second.count() = 3
```

Each step returns a new state value. In this style, results depend on the passed state and delta, rather than the history of a hidden counter variable.

Conceptually, the **State Monad** describes a computation of the shape:

```text
State<S, A> ≈ S → (A, S)
```

It represents threading state as part of the computation's value. Java can implement similar ideas via records, functional interfaces, and state-transition functions, though **you do not need to build a generic State Monad just to increment a number**. Use abstractions proportional to the problem at hand.

### 22.1. Encapsulated Local Mutation Can Also Be Reasonable

If you simply need the final sum of a large list, a loop updating a local variable and returning a number can still expose a clean, pure interface:

```java
static long sumPositive(
    List<Integer> input
) {
    long total = 0;

    for (int value : input) {
        if (value > 0) total += value;
    }

    return total;
}
```

Given an appropriate numeric domain and stable input, `total` never escapes. A **local mutable variable** differs vastly from a **mutable object captured across multiple callback invocations**. Distinguish state ownership and lifetime rather than banning every assignment statement mechanically.

If the sum might exceed `long` range, use `Math.addExact`, `BigInteger`, or an appropriate large-number contract.

## 23. Performance, Memory, and Design Considerations

Several techniques can reduce overhead, each carrying conditions:

| Technique | Benefit | What must be safeguarded |
| --- | --- | --- |
| Capture mutable reference | Less copying, always sees latest state | Synchronization, lifetime, timing dependence |
| Capture primitive snapshot value | Stable result, low aliasing risk | Snapshot might become stale vs. live needs |
| `List.copyOf` | Structural snapshot of List | Mutable elements can still change |
| Record with immutable types only | Clear API, easy to test | Avoid including mutable references |
| `AtomicInteger` | Atomic counter updates | Still stateful/effectful; not multi-variable atomic |
| Stream collector | Aggregate results without manual shared state | Collector contract, ordering, and associativity |
| Local loop | Easy cost control and early exit | Do not mutate input, do not leak accumulator |
| Parallel Stream | Can leverage CPU on suitable workloads | Non-interference, no shared state, valid reduction |

When doing functional programming in Java, do not force every algorithm into a chain of `map`/`flatMap`. What matters is **clear input–output values, explicit side effects, and no unintended shared state**.

If worried about copying costs, measure with real benchmarks instead of abandoning snapshots before proving copying is a bottleneck. If using Java Microbenchmark Harness (JMH), design benchmarks properly; short wall-clock comparisons over tiny datasets are easily distorted by JIT/GC.

## 24. Checklist When Reviewing Lambda Capture in Java

Before a lambda that references external data, ask:

| Question | What to verify |
| --- | --- |
| Does it capture a **local variable** or read a **field**? | Locals require effectively final; fields can change |
| Is the captured value a primitive or a reference? | A reference is not an object copy |
| Is the object mutable? | `final` does not make an object immutable |
| Who else holds the same reference? | Are there aliases and mutation paths? |
| Does the lambda run immediately or later? | Streams, callbacks, executors, listeners can defer |
| Can the lambda run across multiple threads? | Data races, visibility, atomicity, ordering |
| Does the callback mutate the Stream source? | Non-interference and stateless behavior |
| As of what point in time is the data needed? | Live read vs. snapshot per business contract |
| Does the result expose mutable objects? | Deep/shallow snapshots, collection views |
| Can standard aggregations replace side effects? | `count`, `sum`, `collect`, `groupingBy` |
| Does the lambda keep objects alive too long? | Lifetimes of listeners/tasks and resources |
| Are there tests mutating data after lambda creation? | Catch wrong capture assumptions |

Code that passes the compile-time effectively final check has only cleared **one language check**. Purity and multi-threaded correctness require further analysis.

## 25. Testing Commonly Misunderstood Cases

### 25.1. Live Read vs. Snapshot

```java
MutableBox box = new MutableBox(1);
final int snapshot = box.value;

IntSupplier live = () -> box.value;
IntSupplier fixed = () -> snapshot;

box.value = 9;

// Expected:
// live.getAsInt() == 9
// fixed.getAsInt() == 1
```

This test distinguishes **capturing a reference to `box`** from **taking an `int` snapshot**.

### 25.2. Testing That the Input List Is Not Mutated

```java
List<String> input =
    new ArrayList<>(List.of("a", "b"));

List<String> result = input.stream()
    .map(String::toUpperCase)
    .toList();

// Expected:
// input.equals(List.of("a", "b"))
// result.equals(List.of("A", "B"))
```

If elements are mutable objects, tests should also cover aliasing and deep snapshots.

### 25.3. Testing No Shared Accumulator Across Invocations

An aggregation function using a local `Map` should be called repeatedly with the same input snapshot and return equivalent contents, rather than accumulating counts across calls. If the `Map` is accidentally a static field, repeated-call tests expose the defect.

### 25.4. Multi-Threaded Testing Is More Than Running Once

A test doing `parallel().forEach(i -> counter[0]++)` might **coincidentally** produce the expected result on a single run. Passing once does not prove the absence of a data race.

Prefer designs that eliminate shared state; when concurrency is genuinely needed, rely on primitives with sound guarantees and test invariants under load. Stress tests assist in finding bugs, but do not by themselves substitute for proving thread safety.

### 25.5. Testing Stream Evaluation Timing

Build a pipeline using a `MutableBox`, mutate `box.value`, and then call the terminal operation. Next write the primitive-snapshot version. The two tests should produce different outputs as in Section 10; that is direct proof that capturing a reference does not mean capturing the object's state.

## 26. Practice Exercises

### Exercise 1 — Predict and Explain the Output

```java
final StringBuilder text = new StringBuilder("A");

Supplier<String> reader = () -> text.toString();

System.out.println(reader.get());
text.append("B");
System.out.println(reader.get());
```

Predict the two printed lines and explain why `final` does not prevent `append`.

**Guidance:** `"A"` then `"AB"`. The reference variable did not change; the `StringBuilder` object mutated.

### Exercise 2 — Find the Compile Error Related to Effectively Final

```java
int factor = 2;
IntUnaryOperator multiply = n -> n * factor;
factor = 3;
```

Why does the code fail to compile? Write two ways to meet two different requirements:

1. Always use factor `2`.
2. Allow changing the factor between callback calls.

**Hint:** For requirement 1, capture a primitive snapshot. For requirement 2, pass `factor` as a parameter at computation time or model a mutable configuration with an explicit contract; do not mistake it for a pure function taking only `n`.

### Exercise 3 — Final Object with Changing Contents

```java
final List<String> labels =
    new ArrayList<>(List.of("A"));

Supplier<Integer> length = labels::size;

labels.add("B");
```

What does `length.get()` return? Replace `labels` with `List.copyOf(labels)` at the right moment so the callback reads an unchanging size when the original list adds elements.

### Exercise 4 — Capture in a Loop

Create a list of three `Runnable`s printing `0,1,2` from a `for (int i=0; i<3; i++)` loop. Explain why you must use `final int index = i` or an equivalent value in each iteration.

### Exercise 5 — Why Is a Single-Element Array Not a Parallel Solution?

```java
final int[] counter = {0};

IntStream.range(0, 1000).parallel()
    .forEach(i -> counter[0]++);
```

Explain why the result is not guaranteed to be `1000`. Rewrite using a terminal operation suited to **counting elements**, without a mutable shared counter.

### Exercise 6 — Java-Style `Readonly` Semantics

Compare three approaches:

- `Collections.unmodifiableList(source)`.
- `List.copyOf(source)`.
- `new ArrayList<>(source)`.

For each approach, try mutating `source` after creating the new list and try calling `add` on the returned list. Explain the difference between a **view**, an **unmodifiable snapshot**, and a **mutable copy**.

### Exercise 7 — Records Are Not Automatically Deeply Immutable

Define `record Profile(String name, List<String> tags)`. Construct it from an `ArrayList`, then mutate the original list. Predict `profile.tags()`. Write a compact constructor using `List.copyOf` and explain why that is still insufficient if `tags` contains mutable elements.

### Exercise 8 — Lazy Streams and Mutable References

Create a stream `List.of(1, 2, 3).stream().map(n -> n * factor.value)`. Change `factor` after creating the stream but before `toList`. Then use `final int snapshot = factor.value` read **before the change**. Predict both results.

### Exercise 9 — Choosing an API by Timing Contract

A system sends invoices after 24 hours. The discount policy can change during the wait. Design two interfaces:

1. Compute using the policy **at invoice creation time**.
2. Compute using the policy **at actual processing time**.

Specify what is snapshotted, what is read live, and what is needed to audit the computed value.

### Exercise 10 — Avoiding Reference Leaks via Callbacks

An event listener captures both `CustomerRepository` and a large cache just to print customer count on an event. Propose ways to reduce unnecessary object retention: take a primitive snapshot if matching requirements, limit listener registration lifetime, unregister using the same callback reference, or pass a narrower dependency.

### Exercise 11 — Reviewing a `Collector`

Write an aggregation summing `quantity` by `category` using `Collectors.groupingBy` and `Collectors.summingInt`. Compare it with `parallelStream().forEach` updating a shared `HashMap`. Why does the second approach risk races? If a stable group order is needed, what else must be specified?

### Exercise 12 — Defining the Functional Core Boundary

Suppose a screen loads orders from a DB, filters valid orders, and writes an audit log. Propose:

- A pure function taking an order snapshot and returning filtered results.
- An I/O layer executing queries and writing audits.
- Which callbacks can be written as lambdas.
- Why `filter` should not emit audits or mutate the source list directly.

## 27. Self-Assessment Questions

1. What does `final` on a reference variable in Java guarantee, and what does it **not** guarantee?
2. What is an `effectively final` local variable?
3. Does Java capture a reference value or automatically copy the whole object?
4. Why can `box.value` change even though `box` is not reassigned?
5. What is the difference between `() -> box.value` and `() -> snapshotValue`?
6. Why are an object's fields not subject to the effectively final condition like local variables?
7. By what mechanism does a lambda reference `this` in Java?
8. Why can `int[] counter = {0}` be used in a lambda yet still cause a race?
9. What property does `AtomicInteger` solve, and how does it fail to solve purity?
10. Does `volatile` make `count++` atomic?
11. Why can Stream callbacks run after a pipeline is constructed?
12. Should `peek` be used as a mandatory place to write business data?
13. What is non-interference when using Streams?
14. How does `List.copyOf` differ from `Collections.unmodifiableList`?
15. Why is a record with a `List` component not necessarily deeply immutable?
16. Does `parallelStream` automatically preserve the order of side effects in `forEach`?
17. When should an aggregation use `count`/`sum`/`collect` instead of mutating an external accumulator?
18. Why can a long-registered closure keep objects alive for a long time?
19. Why can the same `IntUnaryOperator` return two different results if it reads a mutable field?
20. How can you design a pure scoring function when the bonus policy can change?
21. Why must Functor/Monad laws be reconsidered when composing callbacks with side effects?
22. In what cases is **live state** right, and in what cases is a **snapshot** right?
23. If multiple aliases refer to the same object, what must be checked before running concurrently?
24. Why can a transformation using a loop with a mutable local variable still expose a pure interface?
25. What tests do you need to verify that refactoring a lambda did not alter its contract?

## 28. Conclusion: `final` Protects the Binding, Not the Entire State

Rules to remember:

```text
Local variables captured by a lambda:
    must be final or effectively final.

If the variable holds a reference:
    reference not reassigned
    ≠
    object cannot change.

A lambda reading a mutable object:
    can observe new state at execution time.

Concurrency:
    a final reference does not guarantee atomicity,
    visibility, or consistency of a mutable object.
```

When writing Java lambdas in a Functional Programming style, distinguish **pure value-transforming functions** from **stateful/effectful callbacks**. When reproducible results are required, pass data snapshots or immutable values; when observing latest state is needed, state that in the contract and ensure proper synchronization. Use `map`, `reduce`, and `collect` to describe transformations, avoiding shared accumulators inside pipelines unless part of an intentionally designed state protocol.

**Final message:** "A reference that is not reassigned" does not mean "an immutable object." Recognizing the boundary between these two helps you avoid capture mistakes, data races, history-dependent callbacks, and false assumptions about purity—while harnessing Java lambdas to write software that is readable, testable, and faithful to business semantics.
