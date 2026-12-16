# Testing Immutability and Detecting Source Data Mutation

An order-revenue calculation accepts a list of line items, sums them up, and returns a report. The arithmetic can be right while the program still has a serious bug if during calculation it **sorts the source list in place**, **mutates a line item's quantity**, or **returns a shared `List`** allowing the caller to alter the report after the method returns.

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = new ArrayList<>(List.of(3, 1, 2));

// Even if specified as "return elements in order", this MUTATES source:
source.sort(Integer::compareTo);

System.out.println(source); // [1, 2, 3]
~~~

If other components still hold a reference to `source`, sorting in place alters their behavior. A test asserting only that **the returned list is sorted properly** fails to catch this side effect.

By contrast:

~~~java
List<Integer> sorted = source.stream()
    .sorted()
    .toList();
~~~

This computation creates a new result without sorting `source` in place. However, `toList()` returning an unmodifiable list **does not guarantee each object inside the list is immutable**. Testing must therefore check multiple layers: source, source elements, result, aliasing, and lifecycle after the call.

This lesson belongs to the **Testing** chapter of the **FUNCTIONAL_PROGRAMMING** module: mastering functional thinking through **pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, side effects, and design trade-offs**. The direct focus here is building **test evidence** that a transformation behaves observably like a pure function, even when the implementation uses local mutable structures.

After this lesson, you will be able to:

- Distinguish **not mutating input**, **unmodifiable output**, **shallow/deep immutability**, **independent snapshots**, and **pure behavior**.
- Trace mutable reference sharing inside an object graph using diagrams and counterexample tests.
- Write Java 17/JUnit Jupiter tests verifying inputs stay intact **before, within contract scope, and after transformation**, including on failure paths.
- Verify **defensive copying** in constructors and accessors, nested collections, and mutable elements.
- Combine **example assertions**, **property-based testing**, **metamorphic testing**, and **mutation testing** to catch bugs missed by output-only tests.
- Design tests for Stream pipelines, collectors, parallel streams, and concurrent access without mistaking a single run for a race-free proof.
- Build a complete Java 17 case study: mutable line items as input, an immutable snapshot report isolated from source data as output.

Java snippets use Java 17; illustrative tests use JUnit Jupiter 5 and require the JUnit Jupiter dependency in the project. Short snippets are explained in context, while the later case study provides a standalone program.

## 1. Immutability as a Contract of Observable Behavior

In functional programming, a **pure function** ideally has two properties:

1. **Input-determined:** identical input values yield identical output values (referential transparency within the model).
2. **No observable side effects:** does not mutate external data, write to databases, or depend on clocks, randomness, or unpassed global variables.

A Java method can use a local `ArrayList` internally and still behave purely if that mutation never escapes:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> normalize(List<String> source) {
    ArrayList<String> local = new ArrayList<>();
    for (String value : source) {
        local.add(value.strip().toLowerCase(java.util.Locale.ROOT));
    }
    return List.copyOf(local);
}
~~~

`local` is mutable yet freshly allocated inside the method; callers hold no reference to it. The output is a structurally unmodifiable list of immutable `String`s. Given a `source` whose contents remain stable during the call and contain no `null`, this method leaves the source untouched.

**Do not equate purity with merely using Streams or lambdas.** A `Stream.map` writing into a shared list still has side effects. Conversely, **isolated, unobservable local mutation** can be a valid implementation optimization.

### 1.1. Testing Cannot Prove Every Possible Program State

A passing test proves that **under the executed cases and environment**, outcomes match the test oracle. It does not automatically prove immutability for **every** input, alias, or parallel schedule.

Combine:

- Type design making **invalid states hard to represent**.
- Defensive copying at ownership boundaries.
- Example and boundary-value tests.
- Property-based and metamorphic tests.
- Code review, static analysis, mutation testing, and dedicated concurrency testing when needed.

## 2. Distinguishing Six Commonly Confused Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Input preservation** | Does the method mutate caller-supplied data? | Never calling `source.sort` or `removeIf` on the input list |
| **Unmodifiable output** | Can the caller call `add`/`put` to alter output structure? | `List.copyOf`, `Stream.toList` |
| **Independent snapshot** | Does mutating source **after return** change the computed result? | Copying both containers and required elements |
| **Deep immutability** | Is there any path to mutate a nested child object in the output? | Holding only `String`, records of immutable values, or deep copies |
| **Thread-safety** | Do concurrent reads/writes obey the contract? | Immutable inputs and safe publication; no unsynchronized shared mutation |
| **Determinism/purity** | Do same inputs give same outputs with no external effects? | No reading clocks, randomness, or hidden mutable caches |

Two concrete scenarios:

~~~text
Case A:
  caller has mutable List
      |
      +-- method uses stream().sorted().toList()
      |
      +-- source unchanged
      +-- result List cannot be modified

Case B:
  caller has List<MutableItem>
      |
      +-- method uses stream().toList()
      |
      +-- source unchanged
      +-- result List forbids add
      +-- yet both Lists hold the same MutableItem references
~~~

In Case B, the caller can run `item.setPrice(...)` via the original reference, and reading `result.get(0).price()` observes the new price. **An unmodifiable list structure does not guarantee an independent data snapshot.**

### 2.1. Identify the Required Unit of Immutability

One system might require only **element positions** in a list to stay fixed while allowing inner attributes to evolve. Another requires **both structure and element state** frozen at invoice finalization. Tests must follow **the concrete contract** rather than assuming every Java object is deeply immutable.

## 3. Object Graphs and Aliasing: The Root Cause of "Invisible" Mutation

**Aliasing** happens when two or more variables or access paths point to **the same mutable object**.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("Java"));
List<String> alias = original;

alias.add("FP");
System.out.println(original); // [Java, FP]
~~~

`original` and `alias` are not two copies; they point to the same `List`:

~~~text
original --------\
                  --> ArrayList@A [Java, FP]
alias -----------/
~~~

Even when copying **the outer list**, mutable inner elements remain shared:

~~~java
final class MutablePoint {
    int x;
    MutablePoint(int x) { this.x = x; }
}

MutablePoint point = new MutablePoint(1);
List<MutablePoint> source = new ArrayList<>(List.of(point));
List<MutablePoint> copy = new ArrayList<>(source);

point.x = 9;
System.out.println(copy.get(0).x); // 9
~~~

~~~text
source List@A --[0]--\
                      --> MutablePoint@P {x=9}
copy   List@B --[0]--/
~~~

`new ArrayList<>(source)`, `List.copyOf(source)`, and `stream().toList()` all retain **the same element references**. They perform a **shallow copy** of list structure, not deep copies of underlying objects.

### 3.1. Why Comparing References Is Not Enough

~~~java
System.out.println(source == copy);        // false
System.out.println(source.get(0) == copy.get(0)); // true
~~~

The two lists are distinct objects, yet **contain the same `MutablePoint`**. A test using only `assertNotSame(source, copy)` can pass even when snapshot independence is violated.

### 3.2. Inspect Access Paths, Not Just Class Names

If `Report` holds `Map<String,List<OrderLine>>`, trace every edge:

~~~text
Report -> Map mutable?
            -> List mutable?
                -> OrderLine mutable?
                    -> tags List mutable?
                        -> Tag object mutable?
~~~

Every edge in the object graph can harbor an **alias**. You cannot conclude deep immutability merely because the outer type is a `record` or a field is `final`.

## 4. Designing a Four-Axis Testing Contract

For `R transform(Source source)`, we can write these checkpoints:

~~~text
T0: capture source state before call
T1: call transform(source) -> result
T2: compare current source with T0
T3: try mutating result -> must be rejected per contract
T4: mutate source after transform -> result must keep old snapshot
T5: call again with equivalent data -> result value is equivalent
~~~

| Test Axis | Question | Test Oracle |
| --- | --- | --- |
| **Input preservation** | Did `transform` mutate source? | Before/after snapshots match in content |
| **Output immutability** | Can result be mutated directly? | Mutation throws or no mutation API exists |
| **Alias isolation** | Does mutating source **after call** affect result? | Result still equals saved value snapshot |
| **Repeatability** | Do identical inputs give identical outputs? | Compare by value equality / canonical format |

Not every function guarantees T4: an intentional **live view** updates alongside its source. Document it clearly as a view, never calling it an **immutable snapshot**.

### 4.1. Avoid Letting the Test Mutate Its Own Fixture Before Measuring

~~~java
// Unreliable when "before" is still an alias:
List<String> before = source;
transform(source);
assertEquals(before, source); // Passes trivially since both point to the same list!
~~~

To test accurately, `before` must be an **independent snapshot of the protected state**, not a second reference to the same object.

## 5. Unmodifiable Collections vs. Defensive Copies

Java offers multiple ways to return read-only collections; they are not equivalent.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>(List.of("A"));

List<String> view = Collections.unmodifiableList(backing);
List<String> snapshot = List.copyOf(backing);

backing.add("B");

System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
~~~

`Collections.unmodifiableList` creates a **view forbidding writes through that view**; the backing list can still mutate through another reference. `List.copyOf` creates a **structurally unmodifiable list** independent of subsequent mutations to the backing mutable list.

**Note:** `List.copyOf` may return the existing instance when already unmodifiable; never assert it always allocates a new reference. The contract is **independence from mutable backing** and structural unmodifiability, not identity.

### 5.1. Comparison Table

| Expression | Allows mutation via returned reference? | Subsequent backing edits visible on output? | Deep-copies elements? |
| --- | --- | --- | --- |
| `new ArrayList<>(source)` | Yes | No for list structure | No |
| `Collections.unmodifiableList(source)` | No | **Yes** | No |
| `List.copyOf(source)` | No | No for list structure | No |
| `source.stream().toList()` | No | No for list structure | No |
| `source.stream().collect(toList())` | Mutability unspecified | No for list structure | No |

Do not infer from current `Collectors.toList()` behavior that it **always returns a mutable `ArrayList`**; Java's API makes no such guarantee.

### 5.2. `null` Is Part of the Copy Contract

`List.copyOf` rejects `null` elements. `Stream.toList()` permits `null` elements by contract while remaining unmodifiable. Therefore, switching from `stream().toList()` to `List.copyOf` can **change behavior on nullable inputs**. Write tests for nullability policies instead of guessing.

## 6. `record` and `final`: Reduce Mutation, Yet Insufficient for Deep Immutability

Java `record`s generate constructors, accessors, and value equality for components, without automatically making referenced objects immutable.

~~~java
import java.util.ArrayList;
import java.util.List;

record Basket(List<String> tags) {}

List<String> mutableTags = new ArrayList<>(List.of("java"));
Basket basket = new Basket(mutableTags);

mutableTags.add("fp");
System.out.println(basket.tags()); // [java, fp]
~~~

`Basket.tags` is formally a **final field** of the record, yet points to a mutable `List`.

### 6.1. Defensive Copying in Constructors

~~~java
import java.util.List;
import java.util.Objects;

record SafeBasket(List<String> tags) {
    SafeBasket {
        Objects.requireNonNull(tags, "tags");
        tags = List.copyOf(tags);
    }
}
~~~

In a compact constructor, reassigning parameter `tags` causes the component field to receive **the copy** once the constructor finishes. This protects the `List` structure:

~~~java
List<String> external = new ArrayList<>(List.of("java"));
SafeBasket safe = new SafeBasket(external);

external.add("fp");
System.out.println(safe.tags()); // [java]
// safe.tags().add("kotlin"); // UnsupportedOperationException
~~~

### 6.2. What If Components Hold Mutable Objects?

~~~java
record Box(List<MutablePoint> points) {
    Box {
        points = List.copyOf(points);
    }
}
~~~

Here the `List` structure cannot change, yet `MutablePoint.x` can still be altered via an alias. For a **deep snapshot**, convert each `MutablePoint` to `record Point(int x)` or an immutable value type before calling `List.copyOf`.

### 6.3. `final` Does Not Lock Child Object State

~~~java
final class Holder {
    final List<String> values;

    Holder(List<String> values) {
        this.values = values;
    }
}
~~~

`final` only prevents **reassigning the field** after construction; it does not prevent `values.add(...)`. Tests must explore mutation **through the reference**.

## 7. Testing Immutability for Arrays, `Date`, and Other Mutable Types

Java arrays are mutable even when held in `private final` fields:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class KeyBytes {
    private final byte[] bytes;

    KeyBytes(byte[] bytes) {
        Objects.requireNonNull(bytes, "bytes");
        this.bytes = bytes.clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof KeyBytes that
            && Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

We copy **on input** and **on output**. Copying only in the constructor while returning `bytes` directly from the getter lets callers mutate internal state after construction.

### 7.1. Two-Way Ownership Test

~~~java
byte[] raw = {1, 2, 3};
KeyBytes key = new KeyBytes(raw);

raw[0] = 99;
System.out.println(key.bytes()[0]); // 1

byte[] exposed = key.bytes();
exposed[1] = 88;
System.out.println(key.bytes()[1]); // 2
~~~

These are two **distinct** properties: not retaining an input alias, and not leaking an internal alias on return.

### 7.2. `Date` vs. `Instant`

`java.util.Date` is mutable:

~~~java
import java.util.Date;

Date date = new Date(0);
Date alias = date;
alias.setTime(12_345L);
System.out.println(date.getTime()); // 12345
~~~

For time snapshots, `java.time.Instant` is immutable and expresses **instants** cleanly; if compatibility requires accepting/returning `Date`, copy with `new Date(date.getTime())` on both boundaries and test post-call time mutation.

### 7.3. `ByteBuffer`, Builders, and Views

`ByteBuffer` has mutable position/limit state and can share backing storage across `slice`/`duplicate`/read-only views. `Collections.unmodifiableList` is likewise a view. Hence naming something "readOnly" does not prove an independent byte snapshot; test both **backing contents** and **alias paths**.

## 8. Deep Immutability: Deciding Where Copying Stops

Suppose input has structure:

~~~text
List<Order>
  -> Order
     -> String id
     -> List<Tag>
        -> Tag { mutable String name }
~~~

A snapshot might require:

~~~text
List<OrderView>
  -> OrderView record
     -> String id
     -> List<String> tagNames
~~~

Here each `Tag.name` is **extracted into an immutable `String`** during conversion; the name list goes through `List.copyOf`, and the outer `OrderView` list uses `List.copyOf` or `Stream.toList()`. Without keeping mutable `Tag` instances in the output, all alias paths back to source tags are severed.

### 8.1. Rule of Thumb: Copy "Deep Enough" for the Invariant

You do not necessarily deep-copy every object in the graph regardless of type:

- `String`, `BigInteger`, `LocalDate`, `Instant`, and records containing only immutable components can safely be shared.
- `List`, `Map`, arrays, builders, and setter-bearing objects must be copied or converted to immutable representations.
- Nested structures require inspecting **every reference** retained by the output.
- Cyclic graphs make naive deep-copying non-trivial; you may need an identity map during copying or a tree DTO with cycle-breaking rules.
- For huge datasets, deep snapshots incur CPU/memory costs; consider **ownership transfer**, persistent data structures, or versioned snapshots with explicit contracts.

### 8.2. Watch Out for `Map`s Holding `List` Values

~~~java
Map<String, List<String>> groups = new java.util.HashMap<>();
groups.put("A", new ArrayList<>(List.of("java")));

Map<String, List<String>> outerOnly = Map.copyOf(groups);
groups.get("A").add("fp");

System.out.println(outerOnly.get("A")); // [java, fp]
~~~

`Map.copyOf` does not deep-copy list values. One way to snapshot a two-layer structure:

~~~java
Map<String, List<String>> deepStructure =
    groups.entrySet().stream()
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
            Map.Entry::getKey,
            entry -> List.copyOf(entry.getValue())
        ));
~~~

With immutable `String`s, both collection layers are structurally protected. If values were `List<MutablePoint>`, each point must also convert to an immutable type.

## 9. Snapshotting Source State Before Transformation: Choosing the Right Oracle

To detect mutation, tests must capture **the protected values** before calling the function, not merely copy a reference.

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = new ArrayList<>(List.of(3, 1, 2));
List<Integer> before = List.copyOf(source);

List<Integer> actual = source.stream().sorted().toList();

org.junit.jupiter.api.Assertions.assertEquals(
    List.of(3, 1, 2), source
);
org.junit.jupiter.api.Assertions.assertEquals(
    before, source
);
org.junit.jupiter.api.Assertions.assertEquals(
    List.of(1, 2, 3), actual
);
~~~

With immutable `Integer`, `List.copyOf(source)` suffices to preserve the checked state: **order and values**. With `List<MutableOrder>`, it copies only the outer list; to verify `MutableOrder.quantity` stayed intact, **capture `quantity` values** in a separate DTO/record.

### 9.1. Snapshotting Using Records of Immutable Values

~~~java
record Order(String id, int quantity) {}
record OrderState(String id, int quantity) {}

List<Order> orders = List.of(
    new Order("A", 2),
    new Order("B", 3)
);

List<OrderState> before = orders.stream()
    .map(order -> new OrderState(order.id(), order.quantity()))
    .toList();
~~~

Both records here contain only `String` and `int`, leaving no mutable components. In a test against a mutable `MutableOrder` class with setters, constructing `OrderState` snapshots captures values **before the method under test has any chance to mutate them**.

### 9.2. Why Comparing Original Objects with `equals` Can Mask Bugs

If an entity's `equals` compares only `id`, changing `amountCents` leaves `equals` unchanged:

~~~java
final class MutableInvoice {
    final String id;
    long amountCents;

    MutableInvoice(String id, long amountCents) {
        this.id = id;
        this.amountCents = amountCents;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableInvoice that
            && id.equals(that.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
~~~

`assertEquals(beforeEntity, afterEntity)` can pass even though `amountCents` changed, because equality ignores that field. Compare **all attributes guarded by the immutability contract**, or snapshot them in a value record.

### 9.3. Check Order Too If Order Is in the Contract

`assertEquals` on `List` checks order. On `Set`, equality ignores iteration order. On `Map`, equality ignores key traversal order.

If source order must be preserved, do not convert to `Set` before comparing:

~~~java
// Can mask reordering bugs if elements stay the same.
// assertEquals(new HashSet<>(before), new HashSet<>(source));
~~~

Your oracle must match **the exact property**: ordered list, deduplicated set, key/value map, or canonically sorted sequence.

## 10. JUnit Jupiter: "Input Unchanged" Test Pattern

Method under test:

~~~java
import java.util.List;

static List<String> normalizedSorted(List<String> source) {
    return source.stream()
        .map(String::strip)
        .sorted()
        .toList();
}
~~~

JUnit Jupiter tests:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class NormalizationTest {

    static List<String> normalizedSorted(List<String> source) {
        return source.stream()
            .map(String::strip)
            .sorted()
            .toList();
    }

    @Test
    void transformationDoesNotMutateInputList() {
        List<String> source = new ArrayList<>(
            List.of(" Z ", "A ", "B")
        );
        List<String> before = List.copyOf(source);

        List<String> output = normalizedSorted(source);

        assertEquals(List.of("A", "B", "Z"), output);
        assertEquals(before, source);
        assertEquals(List.of(" Z ", "A ", "B"), source);
    }

    @Test
    void resultDoesNotAllowStructuralChange() {
        List<String> output = normalizedSorted(
            List.of(" B ", " A ")
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> output.add("C")
        );
    }

    @Test
    void laterMutationOfSourceDoesNotChangeResult() {
        List<String> source = new ArrayList<>(List.of(" B ", " A "));
        List<String> output = normalizedSorted(source);
        List<String> expected = List.of("A", "B");

        source.clear();
        source.add("X");

        assertEquals(expected, output);
    }
}
~~~

These three tests check **three distinct axes**: right output with input intact, unmodifiable output, and output isolated from post-call source mutations.

### 10.1. Capture Element Values Beforehand Too

If `source` is `List<MutableInvoice>`, `List.copyOf(source)` still holds **the same `MutableInvoice` instances**. To detect setters invoked during calculation:

~~~java
record InvoiceState(String id, long amountCents) {}

static List<InvoiceState> snapshot(List<MutableInvoice> invoices) {
    return invoices.stream()
        .map(x -> new InvoiceState(x.id, x.amountCents))
        .toList();
}
~~~

Then:

~~~java
List<InvoiceState> before = snapshot(invoices);
var result = computeReport(invoices);
assertEquals(before, snapshot(invoices));
~~~

In this snippet, `computeReport` represents the function under test, implemented according to the domain problem. All values inside `InvoiceState` are immutable, so source aliases cannot alter expectations.

## 11. Attempting Output Mutation: Check Both Outer and Inner Layers

If output is:

~~~java
Map<String, List<String>> report =
    Map.of("Tech", List.of("java", "fp"));
~~~

at least two structural mutation attempts should be checked:

~~~java
import static org.junit.jupiter.api.Assertions.*;

assertThrows(
    UnsupportedOperationException.class,
    () -> report.put("Ops", List.of())
);

assertThrows(
    UnsupportedOperationException.class,
    () -> report.get("Tech").add("sql")
);
~~~

Yet if output were `Map<String,List<MutablePoint>>`, forbidding `put` and `add` **is still not enough**: callers could still execute `report.get("Tech").get(0).x = 42`. Tests must probe every mutation path forbidden by the contract.

### 11.1. Testing Constructor and Getter Bugs

For `KeyBytes` from Section 7, two mutation probes are:

~~~java
byte[] original = {1, 2, 3};
KeyBytes key = new KeyBytes(original);

original[0] = 7;
assertEquals(1, key.bytes()[0]);

byte[] returned = key.bytes();
returned[1] = 9;
assertEquals(2, key.bytes()[1]);
~~~

Testing only input mutation misses a getter returning the internal array directly. Testing only the returned array misses a constructor lacking a defensive copy. Test **both ownership directions**.

### 11.2. `assertThrows` Only Makes Sense When the Contract Forbids Mutation

An API intentionally returning a mutable `ArrayList` **does not need** to throw when callers call `.add`. Its contract might instead be **input stays untouched when caller mutates output**:

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> result = new ArrayList<>(source);

result.add("B");
assertEquals(List.of("A"), source);
~~~

In other words, **unmodifiable output** and **not aliasing input** are independent properties. Base tests on the real contract rather than forcing every API to return immutable collections.

## 12. Failure Paths: Exceptions Must Not Leave Mutated Sources Behind

A subtle bug is **mutating before detecting invalid input**:

~~~java
import java.util.List;

static List<Integer> badTransform(List<Integer> values) {
    values.sort(Integer::compareTo); // Already mutated source.
    if (values.contains(-1)) {
        throw new IllegalArgumentException("Invalid item");
    }
    return List.copyOf(values);
}
~~~

A test checking only the exception:

~~~java
assertThrows(
    IllegalArgumentException.class,
    () -> badTransform(new ArrayList<>(List.of(3, -1, 2)))
);
~~~

will **pass** even though `source` was sorted. Better test:

~~~java
List<Integer> values = new ArrayList<>(List.of(3, -1, 2));
List<Integer> before = List.copyOf(values);

assertThrows(IllegalArgumentException.class,
    () -> badTransform(values));

assertEquals(before, values); // FAILS: source was sorted.
~~~

### 12.1. Fix: Validate First, Then Build New Output

~~~java
static List<Integer> safeTransform(List<Integer> values) {
    if (values.stream().anyMatch(x -> x == -1)) {
        throw new IllegalArgumentException("Invalid item");
    }
    return values.stream().sorted().toList();
}
~~~

`safeTransform` does not mutate `values` whether it succeeds or throws along the defined validation path. If `null` can appear, `x == -1` auto-unboxing throws `NullPointerException`; define an explicit null policy if inputs are nullable.

### 12.2. Do Not Confuse "Input Unchanged" with System-Wide Transactions

A method might leave Java inputs untouched yet **already write to a database** before throwing. In-memory tests do not prove transaction rollback. When contracts forbid side effects on failure, test at **I/O boundaries** or use fakes to observe calls/commits alongside real transaction integration tests.

## 13. Choose Value-Based Oracles Over References or Display Strings

In Java:

~~~java
record Price(long cents) {}

Price a = new Price(100);
Price b = new Price(100);

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
~~~

Functional result tests should generally compare **values**, not demand `assertSame` for newly constructed objects. `assertSame` helps when **identity itself is the contract** (e.g., singleton or cache ownership), not as the default way to verify immutability.

### 13.1. Test Oracles Must Be Implementation-Independent

Never build expected values by calling the function under test again:

~~~java
// Zero independent verification value:
// assertEquals(report(input), report(input));
~~~

That passes even when the function is deterministically wrong. Instead:

- Use small examples with hand-calculated expectations.
- Use a simple, independently written reference implementation.
- Use properties or metamorphic relations the function must satisfy.
- Combine input-preservation tests and alias-isolation tests.

### 13.2. Avoid `toString()` as the Primary Oracle

`toString()` formats can change or omit mutable fields. If deterministic **serialization** output is needed, test formatting separately; check immutability via **meaningful state**.

## 14. Stream Pipelines: `map`/`filter` Can Hide Mutation

`Stream.map` names a transformation, yet **passing a lambda does not make it pure**:

~~~java
import java.util.List;

final class MutableScore {
    final String id;
    int points;

    MutableScore(String id, int points) {
        this.id = id;
        this.points = points;
    }
}

List<MutableScore> scores = List.of(
    new MutableScore("A", 2),
    new MutableScore("B", 4)
);

List<MutableScore> result = scores.stream()
    .map(score -> {
        score.points *= 2; // MUTATES source object.
        return score;
    })
    .toList();
~~~

A test checking only that `result` has scores 4 and 8 misses the bug, because `scores` **was also mutated**. Snapshot `List<ScoreState>` beforehand:

~~~java
record ScoreState(String id, int points) {}

List<ScoreState> before = scores.stream()
    .map(x -> new ScoreState(x.id, x.points))
    .toList();
~~~

**Important:** `before` must be captured **before** executing the mutating pipeline. Here the snapshot snippet appears after the anti-pattern merely to illustrate the snapshot type; in real tests, order execution properly.

### 14.1. Proper Transformation: Construct New Value Objects

~~~java
record DoubledScore(String id, int points) {}

List<DoubledScore> correct = scores.stream()
    .map(s -> new DoubledScore(
        s.id, Math.multiplyExact(s.points, 2)
    ))
    .toList();
~~~

Source objects remain untouched while computing `DoubledScore`. In tests, build a fresh fixture instead of reusing `scores` already mutated in the anti-pattern snippet.

### 14.2. `peek` and Lazy Evaluation

~~~java
long count = scores.stream()
    .peek(s -> s.points++)
    .count();
~~~

Do not rely on `peek` to guarantee mutation occurs on every element. Terminal operations like `count()` on sized sources can optimize away **running intermediate callbacks**. Furthermore, short-circuiting operations like `findFirst`, `anyMatch`, or `limit` skip remaining elements.

To verify a pure pipeline, assert **returned values and source state**, not how many times `peek` ran as part of the core contract.

## 15. Parallel Streams: Testing Data Races and Source Stability

An anti-pattern:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = java.util.stream.IntStream
    .range(0, 100_000)
    .boxed()
    .toList();
List<Integer> shared = new ArrayList<>();

source.parallelStream().forEach(shared::add); // Unsafe.
~~~

`ArrayList` has no concurrent `add` contract. Bugs can drop items, reorder them, corrupt internal state, or throw exceptions. A single run where `shared.size() == source.size()` **does not prove race freedom**.

### 15.1. Better Design

~~~java
List<Integer> result = source.parallelStream()
    .map(n -> n * 2)
    .toList();
~~~

Each callback computes from its own input; the framework preserves encounter order for an ordered `List` source and terminal `toList`. `source` stays unmodified.

### 15.2. An Immutable Result Does Not Make Concurrent Input Safe

Suppose Thread A executes:

~~~java
List<String> snapshot = mutableSource.parallelStream()
    .map(String::strip)
    .toList();
~~~

while Thread B **adds/removes elements in `mutableSource`**. Having an unmodifiable final `List` **does not guarantee** traversal read a consistent snapshot. Stream callbacks must be non-interfering, and sources must be stable or use proper snapshot/concurrent semantics.

### 15.3. Do Not Assert Worker Execution Order

On an ordered stream, `parallelStream().map(f).toList()` preserves **input order** even if `f` runs out of order. Tests should assert:

~~~java
List<Integer> expected = List.of(2, 4, 6, 8);
List<Integer> actual = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * 2)
    .toList();

assertEquals(expected, actual);
~~~

Never assert which worker runs `f` or require `1→2→3→4` callback order. Nor can `forEachOrdered` at the end protect **intermediate-step** mutations.

## 16. Testing Sequential vs. Parallel Equivalence

For a pure transformation with **immutable inputs, lawful reduction, and matching contract**, sequential and parallel execution should yield equivalent values.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> source = List.of(9, 3, 2, 7);

List<Integer> sequential = source.stream()
    .map(n -> n * n)
    .sorted()
    .toList();

List<Integer> parallel = source.parallelStream()
    .map(n -> n * n)
    .sorted()
    .toList();

org.junit.jupiter.api.Assertions.assertEquals(
    sequential, parallel
);
~~~

Yet this test alone **is not enough** to check whether `source` was mutated. If both pipelines mutate `source` identically, output equality still passes. Add **before/after input snapshots** and **alias-isolation checks**.

### 16.1. Non-Associative Operations and Floating Point

A reduction like `reduce(0, (a,b) -> a-b)` is not associative for parallel execution. `double` addition is likewise not strictly associative due to rounding, so demanding **bitwise-identical** results across schedules can conflict with numeric contracts.

For exact money arithmetic, use `long` with overflow checks or `BigInteger`/`BigDecimal` under explicit scale/rounding rules. Property tests must choose **relations valid for the numeric domain**, avoiding false properties.

### 16.2. Stress Tests Are Detection Tools, Not Proofs

Running large inputs repeatedly increases the odds of catching races, yet cannot guarantee covering all schedules. Combine state-ownership review, immutable types, collector laws, and specialized concurrency tools where needed.

## 17. Mutation Testing: Checking Whether Tests Actually Catch Source Changes

**Mutation testing** injects small intentional faults into production code (called *mutants*) and runs the test suite. A strong test suite **detects and fails** contract-breaking mutants.

For immutability, worthwhile mutants to check include:

| Correct Code | Faulty Mutant | Test That Must Fail |
| --- | --- | --- |
| `source.stream().sorted().toList()` | `source.sort(...); return source;` | Input snapshot unchanged |
| `List.copyOf(input)` in constructor | `this.items = input` | Source mutation after construction leaves object unchanged |
| `bytes.clone()` in getter | `return bytes` | Mutating returned array leaves internal state unchanged |
| `map(x -> new View(x.value()))` | `map(x -> { x.setValue(...); return x; })` | Element content snapshot unchanged |
| `List.copyOf(labels)` in nested output | Return mutable labels directly | Nested collection mutation rejected, snapshot unchanged |
| `Math.addExact(...)` | Use `+` that silently overflows | Boundary/overflow test |
| Validate input before processing | Mutate input before validating | Exception-path test + source unchanged |

A **surviving** mutant (tests still pass) does not automatically prove the suite is poor: it could be behaviorally equivalent or outside the tested contract. Yet if a mutant clearly **mutates source** and all tests stay green, the suite is missing key assertions.

### 17.1. Distinguish Mutation Testing from Mutating Fixtures

Two activities with different goals:

- **Mutation testing:** tool or developer mutates **implementation code** to measure test strength.
- **Mutating fixtures:** the test intentionally mutates **source or output data** after an operation to test ownership and aliasing.

In Java, mutation tools like PIT generate many mutant types, though you should not assume they automatically create every "omit defensive copy" mutant. Add **manual negative/alias tests or code checks** for specific aliasing risks.

## 18. Property-Based Testing: Checking More Inputs Than One Fixed Example

**Property-based testing (PBT)** goes beyond single example inputs; it generates many domain-valid inputs and verifies **properties that must hold across all valid values**.

For:

~~~java
static List<Integer> sortedCopy(List<Integer> input) {
    return input.stream().sorted().toList();
}
~~~

we can specify properties:

1. **Input preservation:** `input` retains original order and values after the call.
2. **Permutation:** output contains the same *multiset* of values as input, neither dropping nor duplicating elements.
3. **Sortedness:** every adjacent pair in output is non-decreasing.
4. **Content idempotence:** `sortedCopy(sortedCopy(input))` equals `sortedCopy(input)`.
5. **Collection-level alias isolation:** adding/removing elements in a mutable input afterward leaves output unchanged.

### 18.1. Writing Properties Formally

With `f = sortedCopy`:

\[
\operatorname{sort}(f(xs)) = f(xs)
\]

\[
\operatorname{multiset}(f(xs)) = \operatorname{multiset}(xs)
\]

\[
\operatorname{state}(xs)_{\text{after } f}
= \operatorname{state}(xs)_{\text{before } f}
\]

Emphasize **multiset**, not `Set`: for `[2,2,1]`, valid output is `[1,2,2]`, not `[1,2]`.

### 18.2. Generated Pseudo-Test Pattern

~~~text
property("sortedCopy does not mutate source"):
    for each generatedList in many random lists of non-null integers:
        source = mutable copy of generatedList
        before = immutable value snapshot of source

        result = sortedCopy(source)

        assert source == before
        assert result is sorted
        assert frequencyMap(result) == frequencyMap(before)

        mutate source (add / remove / reorder)
        assert result still equals savedResult
~~~

In Java, property-based libraries like **jqwik** or QuickTheories can power this; verify API/dependencies per project version. This is a **test algorithm**, not ready-to-compile JUnit code if pasted verbatim.

### 18.3. Shrinking Finds Minimal Counterexamples

Suppose a test finds a bug only when a list has duplicate elements and a mutable key object. A PBT framework can **shrink** the input to a minimal clear case, such as:

~~~text
Initial: 1,000 elements with many IDs
Shrunk:  2 elements sharing an ID, one mutable key
Counterexample: [MutableKey("A"), MutableKey("A")]
~~~

A minimal counterexample highlights **equality/hashing/aliasing** bugs much faster than sifting through thousands of elements.

### 18.4. Do Not Generate Out-of-Domain Inputs and Claim the API Is Broken

If `sortedCopy`'s contract forbids `null`, generators must produce **non-null** inputs, or a separate property should assert nulls trigger the right error. If all elements require `quantity > 0`, generate within the valid domain and test invalid quantities in dedicated validation tests.

An inaccurate domain property produces **false alarms** or nudges the team toward invalid changes.

## 19. Metamorphic Testing: Checking Relations Under Controlled Input Changes

When exact outputs are hard to compute for large sets, **metamorphic testing** verifies **relations across invocations**.

Example: `totalQuantity(lines)` sums non-negative quantities using `BigInteger` without reading external state:

~~~text
totalQuantity(permutation(lines)) == totalQuantity(lines)
totalQuantity(lines ++ moreLines)
  == totalQuantity(lines) + totalQuantity(moreLines)
totalQuantity([]) == 0
~~~

These properties hold because exact integer addition is associative and commutative. For functions returning **lists in encounter order**, permuting inputs **is allowed to change output**. Never apply permutation invariance mechanically to every function.

### 19.1. Re-Checking After Mutating and Restoring Input

~~~text
original = source snapshot
result1 = transform(source)

mutate source in a permitted way
result2 = transform(source)

restore source to values equivalent to original
result3 = transform(source)

assert result1 == result3
assert result2 may differ as specified
assert result1 was not retroactively changed
~~~

`result1 == result3` checks **repeatability**; `result1` staying unaffected after mutation checks **snapshot isolation**. These are two separate properties requiring separate verification.

### 19.2. Splitting Input Then Merging

For a parallel-ready aggregation:

~~~text
aggregate(A ++ B) == combine(aggregate(A), aggregate(B))
~~~

This tests **monoid-like** laws: identity and associativity. If `combine` uses a mutable container that leaks aliases or drops items, comparing split-and-merge against the whole catches it.

**Floating-point caution:** `double` addition is not strictly associative, so exact equality across split/merge strategies may not hold. Use exact arithmetic or meaningful tolerances when testing floating point.

## 20. Designing Fixtures That Expose Aliasing

A fixture containing only `String` and `Integer` cannot uncover every deep-immutability bug. Deliberately build inputs with **multiple ownership paths**:

~~~text
Caller A --> outer List ------\
                              --> MutableLine@X
Caller B --> direct reference /
                              \
                               --> nested mutable tags
~~~

Cases to include:

| Case | Goal |
| --- | --- |
| Mutable outer list, immutable elements | Catch `sort`, `removeIf`, `clear` on source |
| Input list containing mutable elements | Catch setters invoked on source elements |
| Multiple elements pointing to same mutable object | Catch intra-element aliasing |
| Mutable nested list/map/array | Catch shallow copies |
| Source mutated after building result | Catch live views or retained aliases |
| Empty, single-element, duplicate inputs | Catch boundary branches |
| Invalid input throwing exception | Catch mutation occurring before validation |
| Source in non-sorted encounter order | Catch sorting source instead of a copy |
| Large parallel source | Increase odds of surfacing shared mutation |
| Object whose `equals` checks only ID | Catch test oracles missing field mutations |

### 20.1. Build Fresh Fixtures for Every Test

If one test calls `source.get(0).setQuantity(100)`, the next test must never reuse that same static mutable fixture. Doing so introduces **test-order dependencies** and flaky failures.

Solutions:

- Use a `newFixture()` factory creating fresh instances.
- Capture expectations before mutating.
- Avoid mutable sources in static singletons.
- Give each test independent data, with verified rollback/reset when using databases.

### 20.2. Never Let `expected` Mutate Alongside `actual`

Faulty example:

~~~java
List<MutablePoint> expected = actual;
actual.get(0).x = 99;
assertEquals(expected, actual); // Compares the same object graph.
~~~

Replace with an **immutable value snapshot**:

~~~java
List<Integer> expectedXs = actual.stream()
    .map(p -> p.x)
    .toList();
// Capture before mutating point.
~~~

After mutating the object, build a fresh `actualXs` list and compare against `expectedXs`. Because `Integer` is immutable, `expectedXs` retains original values. For richer objects, define a snapshot record holding all protected fields.

## 21. Java 17 Case Study: Snapshotting a Report from Mutable Sources

### 21.1. Problem and Contract

A system receives cart lines from a legacy input layer. Each line has a **quantity setter**, **mutable SKU**, and **mutable tag list**. The reporting layer must construct a snapshot isolated from the source.

**Input:**

~~~text
List<DraftLine>
  lineId: String
  sku: String (may have extra whitespace/mixed case)
  quantity: int > 0
  tags: mutable List<String>
~~~

**Output:**

~~~text
Report
  lines: unmodifiable List<LineView>
      LineView:
        lineId: String
        sku: normalized String
        quantity: int
        tags: normalized, distinct, sorted, unmodifiable List<String>
  totalUnits: long
~~~

**Invariants to check:**

1. During build, call no setters and mutate no source list or tags.
2. Output retains no `DraftLine` or mutable source tag lists.
3. Mutating `DraftLine` or source lists **after building** leaves `Report` unchanged.
4. `Report` forbids modifying the outer list or any `tags` list.
5. Output order is `(normalizedSku, lineId)`; do not sort the input list in place.
6. `lineId` must be unique within a report; summation uses `Math.addExact` to avoid silent overflow.
7. Invalid inputs throw exceptions **without mutating the source**.

### 21.2. Standalone Program with No External Libraries

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

public final class ImmutableOrderReport {

    // Legacy mutable data: used intentionally in this example.
    static final class DraftLine {
        private final String lineId;
        private String sku;
        private int quantity;
        private final List<String> tags;

        DraftLine(
            String lineId, String sku, int quantity, List<String> tags
        ) {
            this.lineId = Objects.requireNonNull(lineId, "lineId");
            this.sku = Objects.requireNonNull(sku, "sku");
            if (lineId.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid draft");
            }
            this.quantity = quantity;
            this.tags = new ArrayList<>(
                Objects.requireNonNull(tags, "tags")
            );
        }

        String lineId() { return lineId; }
        String sku() { return sku; }
        int quantity() { return quantity; }

        // Legacy API intentionally allows mutation to simulate source data.
        List<String> tags() { return tags; }

        void setSku(String sku) {
            this.sku = Objects.requireNonNull(sku, "sku");
        }

        void setQuantity(int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity <= 0");
            }
            this.quantity = quantity;
        }
    }

    // Value object: inner structure is also protected.
    record LineView(
        String lineId, String sku, int quantity, List<String> tags
    ) {
        LineView {
            Objects.requireNonNull(lineId, "lineId");
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(tags, "tags");
            if (lineId.isBlank() || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid view");
            }
            tags = List.copyOf(tags);
        }
    }

    record Report(List<LineView> lines, long totalUnits) {
        Report {
            Objects.requireNonNull(lines, "lines");
            if (totalUnits < 0) {
                throw new IllegalArgumentException("totalUnits < 0");
            }
            lines = List.copyOf(lines);
        }
    }

    static String normalizeSku(String sku) {
        String value = Objects.requireNonNull(sku, "sku")
            .strip()
            .toUpperCase(Locale.ROOT);
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Blank sku");
        }
        return value;
    }

    static List<String> normalizeTags(List<String> tags) {
        Objects.requireNonNull(tags, "tags");
        return tags.stream()
            .map(tag -> Objects.requireNonNull(tag, "tag")
                .strip()
                .toLowerCase(Locale.ROOT))
            .filter(tag -> !tag.isEmpty())
            .distinct()
            .sorted()
            .toList();
    }

    static Report build(List<DraftLine> input) {
        Objects.requireNonNull(input, "input");

        // Validate duplicate IDs without mutating input.
        Set<String> seen = new HashSet<>();
        for (DraftLine draft : input) {
            Objects.requireNonNull(draft, "draft");
            if (!seen.add(draft.lineId())) {
                throw new IllegalArgumentException(
                    "Duplicate lineId: " + draft.lineId()
                );
            }
        }

        // Each source line is CONVERTED into a new record.
        List<LineView> lines = input.stream()
            .map(draft -> new LineView(
                draft.lineId(),
                normalizeSku(draft.sku()),
                draft.quantity(),
                normalizeTags(draft.tags())
            ))
            .sorted(
                Comparator.comparing(LineView::sku)
                    .thenComparing(LineView::lineId)
            )
            .toList();

        long totalUnits = lines.stream()
            .mapToLong(LineView::quantity)
            .reduce(0L, Math::addExact);

        return new Report(lines, totalUnits);
    }

    public static void main(String[] args) {
        DraftLine first = new DraftLine(
            "L02", " java ", 2, List.of(" NEW ", "sale", "new")
        );
        DraftLine second = new DraftLine(
            "L01", "FP", 3, List.of("tutorial")
        );

        List<DraftLine> source = new ArrayList<>(
            List.of(first, second)
        );
        Report report = build(source);

        System.out.println(report);
        // Report[lines=[
        //   LineView[lineId=L01, sku=FP,
        //            quantity=3, tags=[tutorial]],
        //   LineView[lineId=L02, sku=JAVA,
        //            quantity=2, tags=[new, sale]]
        // ], totalUnits=5]

        // Source remains in L02, L01 order.
        System.out.println(source.get(0).lineId()); // L02

        // Mutate source AFTER finalizing report.
        first.setQuantity(99);
        first.setSku("CHANGED");
        first.tags().add("urgent");
        source.clear();

        System.out.println(report.totalUnits()); // 5
        System.out.println(report.lines().get(1).sku()); // JAVA
        System.out.println(report.lines().get(1).tags()); // [new, sale]
    }
}
~~~

In this example, `DraftLine` is a mutable class **intentionally exposing** legacy mutation paths. `LineView` and `Report` are records holding `String`, primitives, and structurally copied lists. `String` is immutable, so no hidden mutable element sits inside the report.

### 21.3. Where Does the Conversion Flow Sever Aliases?

~~~text
Source:
  ArrayList<DraftLine>@A
    --> DraftLine@D1 --tags--> ArrayList<String>@T1
    --> DraftLine@D2 --tags--> ArrayList<String>@T2
          |
          | read values and normalize
          v
Result:
  Report record@R
    --> unmodifiable List<LineView>@L
         --> LineView(id,sku,quantity)
             --> unmodifiable List<String> tag snapshot
~~~

`LineView` **holds no reference to `DraftLine`**. `normalizeTags()` builds a new `String` list from read values, then `LineView` guards `tags` with `List.copyOf`. `Report` guards `lines` likewise.

### 21.4. Why Does the Local Mutable `HashSet` Not Break the Contract?

`seen` is freshly allocated on each call to `build` and used solely to validate ID uniqueness. Callers have no reference to it, and the method mutates no `DraftLine` or `input`. This is **contained local mutable state** implementing pure observable behavior, unlike updating an externally shared `Set`.

### 21.5. Remaining Contract Details to Specify

- `build` assumes `input` **is not mutated concurrently by another thread during execution**. If concurrent writes occur, enforce snapshotting/locking at the owning layer or supply immutable structures upfront.
- `Locale.ROOT` is an illustrative SKU/tag normalization policy; real domains may differ.
- `Math.addExact` catches `long` sum overflow; for non-negative quantities, totals within `long` succeed. If valid totals can exceed `long`, switch to `BigInteger`.
- If duplicate `lineId`s should merge instead of fail, define the merge rule; never silently pick one record.
- If report creation must be **atomic with a data transaction**, a pure method reading mutable objects alone is insufficient; wrap it in an appropriate snapshot/transaction protocol.

## 22. JUnit: Comprehensive Test Suite for the Case Study

Place this test class in **the same package** as `ImmutableOrderReport` and add `org.junit.jupiter:junit-jupiter` in your project configuration.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableOrderReportTest {

    record DraftState(
        String lineId, String sku, int quantity, List<String> tags
    ) {
        DraftState {
            tags = List.copyOf(tags);
        }
    }

    static List<ImmutableOrderReport.DraftLine> fixtures() {
        return new ArrayList<>(List.of(
            new ImmutableOrderReport.DraftLine(
                "L02", " java ", 2, List.of(" NEW ", "sale", "new")
            ),
            new ImmutableOrderReport.DraftLine(
                "L01", "FP", 3, List.of("tutorial")
            )
        ));
    }

    // Value snapshot instead of aliasing mutable DraftLines.
    static List<DraftState> snapshot(
        List<ImmutableOrderReport.DraftLine> source
    ) {
        return source.stream()
            .map(x -> new DraftState(
                x.lineId(), x.sku(), x.quantity(), x.tags()
            ))
            .toList();
    }

    @Test
    void preservesAllInputStateOnSuccess() {
        var source = fixtures();
        List<DraftState> before = snapshot(source);

        var report = ImmutableOrderReport.build(source);

        assertEquals(before, snapshot(source));
        assertEquals(List.of("L02", "L01"),
            source.stream()
                .map(ImmutableOrderReport.DraftLine::lineId)
                .toList());
        assertEquals(5L, report.totalUnits());
    }

    @Test
    void outputHasExpectedNormalizedSortedValues() {
        var report = ImmutableOrderReport.build(fixtures());

        assertEquals(List.of("L01", "L02"),
            report.lines().stream()
                .map(ImmutableOrderReport.LineView::lineId)
                .toList());
        assertEquals("JAVA", report.lines().get(1).sku());
        assertEquals(List.of("new", "sale"),
            report.lines().get(1).tags());
    }

    @Test
    void rejectsMutationAtEveryCollectionLayer() {
        var report = ImmutableOrderReport.build(fixtures());

        assertThrows(UnsupportedOperationException.class,
            () -> report.lines().clear());
        assertThrows(UnsupportedOperationException.class,
            () -> report.lines().get(1).tags().add("urgent"));
    }

    @Test
    void sourceMutationAfterBuildCannotChangeSnapshot() {
        var source = fixtures();
        var first = source.get(0);
        var report = ImmutableOrderReport.build(source);
        var savedLines = report.lines();

        first.setQuantity(200);
        first.setSku("OTHER");
        first.tags().add("urgent");
        source.clear();

        assertEquals(savedLines, report.lines());
        assertEquals(5L, report.totalUnits());
        assertEquals("JAVA", report.lines().get(1).sku());
        assertEquals(List.of("new", "sale"),
            report.lines().get(1).tags());
    }

    @Test
    void invalidInputDoesNotMutateSource() {
        var source = fixtures();
        // Legacy setter allows blank strings; build must reject.
        source.get(0).setSku("  ");
        List<DraftState> before = snapshot(source);

        assertThrows(IllegalArgumentException.class,
            () -> ImmutableOrderReport.build(source));
        assertEquals(before, snapshot(source));
    }

    @Test
    void duplicateIdsAreRejectedWithoutMutation() {
        var source = fixtures();
        source.add(new ImmutableOrderReport.DraftLine(
            "L02", "OTHER", 1, List.of("x")
        ));
        List<DraftState> before = snapshot(source);

        assertThrows(IllegalArgumentException.class,
            () -> ImmutableOrderReport.build(source));
        assertEquals(before, snapshot(source));
    }

    @Test
    void resultDoesNotDependOnInputIterationOrder() {
        var source = fixtures();
        var reversed = new ArrayList<>(source);
        java.util.Collections.reverse(reversed);

        assertEquals(
            ImmutableOrderReport.build(source),
            ImmutableOrderReport.build(reversed)
        );
    }

    @Test
    void emptySourceProducesEmptyReport() {
        var report = ImmutableOrderReport.build(List.of());

        assertEquals(List.of(), report.lines());
        assertEquals(0L, report.totalUnits());
    }

    @Test
    void repeatedCallsYieldEquivalentValues() {
        var source = fixtures();

        assertEquals(
            ImmutableOrderReport.build(source),
            ImmutableOrderReport.build(source)
        );
    }
}
~~~

### 22.1. A Subtle Flaw in the `savedLines` Check

In `sourceMutationAfterBuildCannotChangeSnapshot`, `savedLines = report.lines()` is a **reference to the exact result list**, so `assertEquals(savedLines, report.lines())` alone **is not strong enough** to prove independence; both could mutate together if output contained mutable aliases.

The test **succeeds in value** via the subsequent assertions: total units, SKU, and tags are compared against **pre-computed immutable literals**. To strengthen it further, capture:

~~~java
List<ImmutableOrderReport.LineView> savedValue =
    List.copyOf(report.lines());
~~~

Because `LineView` is designed to be immutable, copying the outer list suffices in this specific case. If `LineView` held mutable child objects, capture separate value snapshots like `DraftState`.

### 22.2. Why Is the Permutation Test Valid in This Case Study?

The case study validates unique `lineId`s and sorts by `(sku, lineId)`, so changing input iteration order **does not change report order**. If the problem instead required preserving encounter order, this property would be **invalid** and should be dropped.

### 22.3. Try Diverse Mutations

Beyond the example's:

~~~text
setQuantity
setSku
tags.add
source.clear
~~~

try `tags.remove`, `tags.set`, `Collections.reverse(source)`, replacing an element in the source list, duplicate tags, whitespace characters, and empty inputs. Each operation should be **permitted on the mutable source** and leave the finalized report unchanged.

### 22.4. What Does This Test Suite Not Verify?

- Does not exercise or analyze **all** concurrent access schedules.
- Does not verify transaction consistency when reading a database.
- Does not benchmark copy/sort performance on huge datasets.
- Does not automatically catch all Unicode/normalization bugs.
- Does not prove every complex object graph is deeply immutable.

Those questions require **dedicated tests** and corresponding source-data contracts. Stating scope limits makes test outcomes more honest.

## 23. Common Test Bug: Expected and Actual Mutate Together

A test that looks reasonable:

~~~java
List<String> source = new ArrayList<>(List.of("B", "A"));
List<String> expected = source;

source.sort(String::compareTo);

org.junit.jupiter.api.Assertions.assertEquals(expected, source);
~~~

**This test passes** even though `source` was sorted, because `expected` and `source` point to the same object.

Fix:

~~~java
List<String> source = new ArrayList<>(List.of("B", "A"));
List<String> expected = List.copyOf(source);

source.sort(String::compareTo);

// assertEquals(expected, source) will FAIL, properly catching the mutation.
~~~

Nested scenario:

~~~java
MutablePoint point = new MutablePoint(1);
List<MutablePoint> source = new ArrayList<>(List.of(point));
List<MutablePoint> expected = List.copyOf(source);

point.x = 9;

// Both lists still hold the same point object!
// equals comparison can still PASS even though the source object changed.
~~~

Here, `expected` must be **primitives or immutable DTOs**:

~~~java
List<Integer> expectedX =
    source.stream().map(p -> p.x).toList();
// Capture before mutating point.
~~~

### 23.1. Tests Holding Output References Can Also Mask Bugs

~~~java
List<MutablePoint> report = makeReport(source);
List<MutablePoint> expected = report;

source.get(0).x = 99;
assertEquals(expected, report); // Can still pass.
~~~

Here `makeReport` is the application method under test. Snapshot **the report's field values** into `List<PointValue>` before mutating the source; then take a fresh value snapshot afterward to compare.

### 23.2. Immutable View Tests Must Mutate Afterward

A test checking only:

~~~java
assertThrows(UnsupportedOperationException.class,
    () -> result.add(item));
~~~

still passes when `result = Collections.unmodifiableList(source)` is a **live view**. If the contract demands an **independent snapshot**, also mutate **the backing source** afterward and verify `result` stays unchanged.

### 23.3. Do Not Compare Every Object with `==`

With immutable value objects, two newly created objects can be equal in value yet differ in identity. `assertEquals` works when types implement `equals` properly; for entities whose equality checks only ID, snapshot protected fields into a separate DTO.

## 24. Testing at API, Persistence, and Cache Boundaries

Pure transformation functions usually sit inside systems with I/O. At boundaries, data can mutate after being returned:

~~~text
Repository reads mutable entity (ORM)
          |
          v
     Domain mapper
          |
          v
   Immutable response DTO
          |
          v
      JSON serializer
~~~

Common bugs:

- DTO retains a **reference to a lazy ORM collection**, which the ORM/session later mutates.
- Cache holds a mutable `List` and returns **that exact list** to multiple callers.
- Service mutates a caller-passed entity instead of creating a new command or domain value.
- Serializer calls a getter returning a mutable array; another component mutates the array mid-serialization.
- Transformation causes a side effect then throws, leaving stored state altered even though the method returned no result.

### 24.1. Testing That Snapshots Do Not Depend on Entities After Mapping

~~~text
given:
  entity has tags = ["A"]
when:
  dto = mapper.toView(entity)
  entity.tags.add("B")
then:
  dto.tags is still ["A"]
~~~

In unit tests, use a fake entity with a mutable `List` to catch aliasing. In integration tests, verify real ORM behavior, especially collection proxies, lazy loading, and versioning.

### 24.2. Testing Caches with Explicit Ownership

~~~java
// Hypothetical API sketch:
List<String> fromCache = cache.getTags("U1");
fromCache.add("MUTATION");
~~~

If the cache promises an **unmodifiable snapshot**, the mutation must be rejected or never affect cached data. If the cache promises a mutable copy, the mutation may succeed yet subsequent calls to `cache.getTags("U1")` **must remain unpolluted**. Those are two distinct contracts requiring separate tests.

### 24.3. Unit Tests Do Not Replace Integration Tests

A pure mapper can pass every unit test while the framework deserializes JSON with an unexpected null policy or the ORM accesses entities in a separate transaction. Keep tests at both layers:

- **Unit:** verify transformation/copy logic within in-memory object graphs.
- **Integration:** verify serialization/deserialization contracts, persistence, transactions, caching, and aliasing through adapters.

Similarly, `Optional.empty()` represents absence, not a substitute for testing infrastructure errors.

## 25. Performance Trade-Offs: Copy Everything or Define Ownership?

Defensive copying has costs:

| Technique | Benefit | Trade-Off |
| --- | --- | --- |
| `List.copyOf` | Easy unmodifiable list structure | Traversal/copy overhead when needed; shallow only |
| `stream().map(toValue).toList()` | Breaks aliases to mutable elements via new DTOs | Allocates DTOs and list; CPU overhead |
| Deep-copy object graph | Strong snapshot isolation | High cost, must handle cycles/relationships |
| Persistent data structures | Structural sharing of immutable values | Extra abstraction/dependencies, distinct cost profile |
| Ownership transfer | Avoids copying when no mutators remain | Needs strict ownership discipline; Java does not enforce it |
| Versioned views | Reduces copying in some cases | Not a pure snapshot if versions mutate without locking |

### 25.1. Do Not Optimize by Breaking the Contract

If a report is a **finalized invoice**, retaining references to mutable prices after generation can create severe discrepancies. The copy cost is usually worth paying for accurate historical records.

For huge datasets, batch snapshotting, persisted immutable events, or copy-on-write may make more sense than deep-copying everything at once. Before optimizing, establish **who may mutate data**, **when the snapshot takes effect**, and **who can observe changes**.

### 25.2. Immutability Does Not Solve Source Data Changing Mid-Copy

If another thread updates `DraftLine.quantity` **while** `build` reads `sku`, `quantity`, and `tags`, the output may mix values from **different points in time**. Making the final output an unmodifiable record/list merely **freezes a potentially inconsistent combination**.

If a consistent concurrent snapshot is required, use a mechanism such as:

- Reading within a transaction at an appropriate isolation level.
- Locking or version-checking/retrying by design.
- Accepting immutable, safely published inputs.
- Copying under synchronization with clear ownership.

No single `List.copyOf` automatically provides an **atomic snapshot** of nested mutable objects.

## 26. Misconceptions to Eliminate

| Misconception | Accurate Understanding |
| --- | --- |
| "Right output alone means a pure function." | Right output does not prove **source stayed unmutated** or no side effects occurred. |
| "`final` fields guarantee immutability." | `final` prevents field reassignment, not mutating the referenced object. |
| "`record` automatically deep-copies components." | Records retain references unless constructors explicitly protect them. |
| "`assertNotSame(source, result)` proves a deep copy." | Two collections can hold **the same mutable elements**. |
| "`List.copyOf` always allocates a new object." | The API can reuse qualifying instances; identity is not the contract. |
| "`List.copyOf` deep-copies every element." | It only protects list structure. |
| "`Collections.unmodifiableList` is a snapshot." | It is a view: backing mutations show through the view. |
| "A getter returning a `final byte[]` is safe." | Arrays remain mutable; clone/copy on return. |
| "Comparing two lists with `equals` is enough." | If elements are mutable or `equals` uses only ID, field mutations go unseen. |
| "`before = source` suffices to check source." | That creates an alias to the same object. |
| "`assertThrows` proves no side effects on failure." | The function may have mutated source before throwing. |
| "Rejecting `add` on output means it won't track source." | An unmodifiable live view still reflects backing mutations. |
| "All internal mutation violates FP." | **Isolated** internal mutation can implement pure behavior. |
| "`Stream.map` never mutates input." | Lambdas can invoke setters on source objects. |
| "`peek` always runs once per element." | Lazy evaluation, optimizations, or short-circuiting can skip callbacks. |
| "One passing parallel test proves race freedom." | Different schedules can expose races; analyze thread-safety contracts. |
| "`synchronizedList` preserves input order." | Synchronizing each `add` does not guarantee encounter order. |
| "Mutation testing needs only automated PIT." | Aliasing and defensive-copy mutants may need manual or targeted tests. |
| "Controlling copies equals having transactions." | Java data snapshots and I/O commit/rollback are separate contracts. |
| "Immutable output means consistent concurrent snapshot." | Atomic/consistent read mechanisms are needed if source changes during copy. |
| "More test lines are always better." | Independent oracles, strong counterexamples, and fixture stability matter most. |

## 27. Practice Exercises with Solutions

### Exercise 1 — Detecting Mutation Despite Correct Output

~~~java
static List<Integer> sort(List<Integer> xs) {
    xs.sort(Integer::compareTo);
    return xs;
}
~~~

**Question:** For `[3,1,2]`, the output is `[1,2,3]`. Why is this method wrong if the contract is a pure transformation?

**Solution:** It sorts the input list in place. Use `xs.stream().sorted().toList()` or copy before sorting. Tests must snapshot `[3,1,2]` beforehand, call the function, and re-verify the input.

### Exercise 2 — Unmodifiable View vs. Snapshot

~~~java
List<String> backing = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(backing);
backing.add("B");
~~~

**Solution:** `view` still sees `[A,B]`. For a list-structure snapshot, call `List.copyOf(backing)` at **snapshot time**, then mutate `backing` afterward to verify the snapshot stays unchanged.

### Exercise 3 — Record Containing a List

~~~java
record Profile(List<String> tags) {}
~~~

**Question:** Is `Profile` deeply immutable?

**Solution:** Not by default. Callers can pass a mutable `List` and mutate it after construction; `record` does not deep-copy. Use a compact constructor `tags = List.copyOf(tags)` to protect list structure; if elements are mutable, copy or convert element types too.

### Exercise 4 — Two-Way Array Copying

A class has `private final byte[] bytes`. It clones the array in the constructor, yet the getter returns `bytes` directly. What is the bug?

**Solution:** Callers can mutate the array returned by the getter and alter internal state. The getter must also return `bytes.clone()` (or another immutable representation). Test mutating both the input array after construction and the array returned by the getter.

### Exercise 5 — Broken Expected Value Pattern

~~~java
List<String> expected = source;
method(source);
assertEquals(expected, source);
~~~

**Solution:** `expected` aliases `source`, so mutations go undetected. Capture `List.copyOf(source)` before calling if elements are immutable, or build DTO snapshots for mutable elements.

### Exercise 6 — ID-Only Equality

`Customer.equals` compares only `customerId`, yet tests must ensure `creditLimit` stays unchanged. Is `assertEquals(customerBefore, customerAfter)` enough?

**Solution:** No. Two objects with the same ID compare equal even when limits differ. Compare `creditLimit` directly against a captured value or use an immutable `CustomerState(id,creditLimit,...)`.

### Exercise 7 — Shallow vs. Deep Immutability

~~~java
List<MutablePoint> source = List.of(point);
List<MutablePoint> out = source.stream().toList();
point.x = 999;
~~~

**Solution:** `out` has an unmodifiable list structure, yet `out.get(0).x` still becomes `999` because it shares the same `point`. For a deep snapshot of `x`, convert `point` into `record PointValue(int x)` inside the mapper.

### Exercise 8 — Exception Still Mutates Source

A method calls `source.sort` first and then checks for negative elements to throw. How should you test this?

**Solution:** Snapshot source beforehand; run `assertThrows`; **afterward**, compare source against the snapshot. A test asserting only the exception misses the pre-error mutation.

### Exercise 9 — Testing Output and Input Together

Write three core assertions for `f(List<String>) -> List<String>` whose contract returns a new list, leaves input untouched, and returns an unmodifiable list.

**Solution:**

~~~java
List<String> source = new ArrayList<>(List.of(" B ", "A"));
List<String> before = List.copyOf(source);
List<String> result = f(source);

assertEquals(List.of("A", "B"), result); // assuming f strips + sorts
assertEquals(before, source);
assertThrows(UnsupportedOperationException.class,
    () -> result.add("C"));
~~~

Variables and `assert*` assume a test context with imports; `expected` reflects `f`'s contract in the prompt.

### Exercise 10 — Nested Map

A `Map<String,List<String>>` is wrapped with `Map.copyOf(map)`. Why is testing `assertThrows` on `map.put` insufficient?

**Solution:** `List` values can still be mutable. Test mutating `result.get(key).add(...)` and mutating the backing list after creation; when an immutable snapshot is required, copy list values first before wrapping the outer map.

### Exercise 11 — Effectful Stream

~~~java
orders.stream().map(order -> {
    order.setQuantity(order.quantity() + 1);
    return order;
}).toList();
~~~

**Solution:** The lambda mutates source objects. Test with before/after quantity snapshots to expose the mutation; replace with a mapper building an immutable `OrderView` with the new quantity without calling setters.

### Exercise 12 — `peek` for Auditing

Why is `.peek(logService::record).count()` not a reliable guarantee that every element gets logged?

**Solution:** `peek` is an intermediate operation and must not be used for mandatory side-effect contracts; pipelines can optimize away or short-circuit callbacks unexpectedly. Auditing belongs at an I/O boundary with explicit execution guarantees.

### Exercise 13 — Property-Based Test

Propose two properties for `sortedCopy` accepting a non-null list of integers.

**Solution:** (1) input remains unchanged after the call, (2) output is sorted and preserves the exact **frequency of each value** from input. You can add idempotence, alias isolation, and empty/duplicate tests.

### Exercise 14 — Which Metamorphic Relation Is Invalid?

A function returns a list preserving exact encounter order. Can you assert `f(reverse(input)) == f(input)`?

**Solution:** No, because input order is part of the contract. Permutation invariance applies only to **order-independent** aggregations or functions performing canonical sorting afterward.

### Exercise 15 — Parallel Stream with Correct Output

A test runs `source.parallelStream().forEach(sharedList::add)` and observes the right `sharedList.size()` across 100 runs. Does that prove thread safety?

**Solution:** No. A shared `ArrayList` suffers from data races; tests do not cover every schedule. Use a lawful collector or `toList`, review shared state, and add stress/concurrency tests as supporting tools.

### Exercise 16 — Immutable Snapshot While Source Changes

Thread A creates `List.copyOf(source)` while Thread B concurrently mutates elements inside `source`. Can we claim the result is a consistent concurrent snapshot?

**Solution:** No. `List.copyOf` protects only list structure and does not deep-copy elements. Under concurrent writes, use locking, versioned snapshots, or a contractually consistent read mechanism.

### Exercise 17 — Case Study Mutated After Build

After calling `report = ImmutableOrderReport.build(source)`, run:

~~~java
source.get(0).setSku("NEW");
source.get(0).tags().add("urgent");
source.clear();
~~~

**Solution:** `report` must retain build-time values. Unit tests should compare `Report` against literals or immutable snapshots captured before source edits. Comparing `report.lines()` only to an alias of itself is too weak.

### Exercise 18 — Case Study Duplicate IDs

Why does `build` using a local `HashSet` to validate IDs not violate the input-preservation contract?

**Solution:** The set is freshly allocated and never escapes; it only tracks seen IDs to detect duplicates. This is **isolated internal mutation** affecting neither source data nor global state.

### Exercise 19 — Boundary Test with ORM

A DTO is mapped from an ORM entity whose `tags` is a mutable collection. After the mapper returns the DTO, elements are added to `entity.tags`. What tests are needed?

**Solution:** Assert DTO tags still match the initial snapshot, try mutating DTO tags if the contract demands unmodifiability, and add integration tests with the real ORM to catch lazy proxies, sessions, and transaction differences from fakes.

### Exercise 20 — When to Avoid Full Deep Copying?

An immutable structure with millions of nodes is used across many places. Must you deep-copy every node whenever creating a view?

**Solution:** No. If nodes are genuinely immutable and published/owned per contract, **structural sharing is safe**. Deep-copy only across mutable boundaries or when distinct ownership is required. Consider persistent data structures and structural sharing where appropriate.

## 28. Checklist for Testing Immutability and Source Data

When reviewing a seemingly "functional" transformation, ask:

1. **What sources are caller-owned?** Outer list, map, elements, nested arrays, caches, ORM entities?
2. **Does the contract forbid source mutation?** Only structure, or child object values too?
3. **Was state captured before calling?** Is the snapshot genuinely isolated from mutable aliases?
4. **Was source checked after the success path?** Order, count, and every protected field?
5. **Was source checked after exceptions?** Validate before mutating; never partially mutate then throw?
6. **Must output be unmodifiable?** Did you try mutating the outer collection?
7. **Are there nested collections?** Did you try mutating lists/maps/arrays at every layer?
8. **Are there mutable elements?** Did you create immutable DTO snapshots or deep-copy where needed?
9. **Do constructors defensively copy?** Did you try mutating inputs after construction?
10. **Do accessors leak mutable references?** Did you try mutating arrays/lists returned by getters?
11. **Are there intentional live views?** If so, tests should reflect the contract rather than forcing snapshot behavior.
12. **Do `final`/`record` objects hold mutable reference fields?**
13. **Is the oracle independent of actual?** Avoid `before = source` or `expected = result`.
14. **Does equality cover all contract fields?** If entity `equals` checks only ID, build separate value snapshots.
15. **Does order matter?** Can `Set` or `Map` equality mask reordering bugs?
16. **Do Stream callbacks mutate external state?** `map`, `filter`, `peek`, `forEach`?
17. **Is source stable during traversal?** Under concurrent mutation, is a consistent snapshot mechanism used?
18. **Are parallel reduction laws valid?** Supplier/accumulator/combiner, mutable identities, `double` rounding?
19. **Are there property/metamorphic tests?** Checking input unchanged, valid permutations, idempotence, split-merge?
20. **Was mutation testing tried?** Do mutants removing copies or adding setters fail tests?
21. **Are boundary inputs covered?** Empty, duplicates, null, invalid, overflow, large sizes?
22. **Are fixtures independent across tests?** No shared static mutable objects causing order sensitivity?
23. **Are there I/O or transactions?** In-memory source checks do not prove DB or cache stayed untouched.
24. **Was source mutated after finalizing output?** Snapshots must stay unchanged.
25. **Was copy cost measured?** Never optimize by silently breaking ownership or semantics.

## 29. Summary: Verify Immutability by Actively Trying to Break It

A pure function test **should not only ask "is the result right?"**, it must also ask **"is the input intact?", "can the output be mutated from outside?", and "do later source edits change the computed result?"**.

~~~text
                      Source data
                    /      |      \
             outer list  element  nested data
                    \      |      /
                       snapshot
                           |
                           v
                  Pure transformation
                           |
                           v
                    Immutable result
                           |
              +------------+-------------+
              |            |             |
        Input unchanged  No mutable   Result stable
        after call/error alias leak   after source edit
~~~

Never mistake `final`, `record`, `List.copyOf`, or `Stream.toList` for **absolute deep immutability**. Those tools help construct safer contracts, yet every object graph must still be analyzed by **reference paths and mutation permissions**. Apply **defensive copies**, **immutable value types**, **value snapshots**, and **alias-attacking tests** at the exact boundaries.

When writing tests, store expected values independently, verify exception paths, and deliberately mutate inputs and outputs to search for counterexamples. Strengthen coverage with property-based, metamorphic, and mutation testing, while respecting the limits of parallel tests: one passing run never proves race freedom.

**Core principle of FUNCTIONAL_PROGRAMMING:** separate the **functional core** computing over data from the **imperative shell** performing I/O; local mutation may be used for optimization, yet must **leave source data intact and leak no mutable references into results** per contract. Good tests provide repeatable evidence for those boundaries, keeping software **easy to reason about, safe to compose, and resilient against unwanted side effects**.
