# Practicing Java 10 Skills on a Still-Supported JDK

> **Scope:** Review and apply capabilities introduced in Java 10 that remain useful on modern JDKs. This hands-on lab uses standard syntax and APIs, without requiring installing JDK 10 or using preview features/deprecated deployment mechanisms.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Use `var` for local variables when the type is clear from the initialization expression; explain how types are inferred at **compile time**.
2. Create unmodifiable collection snapshots via `List.copyOf`, `Set.copyOf`, and `Map.copyOf`; distinguish a snapshot from a read-only view.
3. Process Streams into unmodifiable results using `Collectors.toUnmodifiableList/Set/Map`.
4. Extract a required value from an `Optional` with argumentless `orElseThrow()` and handle missing-data cases.
5. Run a combined program, verify its output, and recognize boundaries around `null`, duplicate elements, and elements whose internal state remains mutable.

## 2. Environment Setup

Use **an LTS JDK that is currently supported and receiving patches from your vendor**; for example, JDK 21 or JDK 25 from a maintained distribution. You do not need to revert to JDK 10 to practice. At the time of writing (11/2026), both 21 and 25 have vendor-supported LTS distributions; exact lifecycles and licensing terms depend on the vendor.

Open a terminal and verify the compiler and runtime:

```bash
java -version
javac -version
```

Both commands must work and point to the appropriate JDK. If `javac` is not found, check that a **JDK** (not only a runtime) is installed, along with `JAVA_HOME` and `PATH`. Open a new terminal window after updating environment variables.

This lesson uses standard Java with no Maven, Gradle, or external libraries. Save the entire program below as **`Java10Practice.java`**, matching the `public class` name. From the directory containing the file, run:

```bash
javac Java10Practice.java
java Java10Practice
```

The `javac` command compiles it to `Java10Practice.class`; the `java` command runs the class name **without the `.class` extension**. The example uses APIs available since Java 10 or earlier, so it does not require language features newer than Java 10 even when executed on a supported modern JDK.

## 3. Java 10 Points to Practice

| Capability | Available since | What is it used for today? |
| --- | --- | --- |
| Local variable type inference `var` | Java 10 | Reduces repeating long types when the right-hand side already makes the type clear. |
| `List.copyOf`, `Set.copyOf`, `Map.copyOf` | Java 10 | Creates unmodifiable collection snapshots; useful when passing data across method/class boundaries. |
| `Collectors.toUnmodifiableList()`, `toUnmodifiableSet()`, `toUnmodifiableMap(...)` | Java 10 | Converts a Stream into a collection that prohibits adding, removing, or replacing elements. |
| Argumentless `Optional.orElseThrow()` | Java 10 | Requires a value to be present; throws `NoSuchElementException` if empty. |

Note on version milestones: `List.of`/`Set.of`/`Map.of` have existed since **Java 9**, while `Stream.toList()` appeared after Java 10. You may encounter them in modern code, yet they do not count as Java 10's own contributions. Also do not mistake `var` for a new data type: the variable's type remains a static Java type.

## 4. Complete Lab: Managing Number Collections and Unmodifiable Snapshots

Create **`Java10Practice.java`** with the following full contents:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;

public class Java10Practice {
    public static void main(String[] args) {
        // 1) var: compiler infers ArrayList<Integer> from the right-hand side.
        var source = new ArrayList<>(List.of(5, 8, 10, 12));

        // 2) Java 10 snapshot differs from a read-only view.
        var snapshot = List.copyOf(source);
        var view = Collections.unmodifiableList(source);
        source.add(14);

        // 3) Java 10 collectors, without relying on Set/Map order.
        var even = snapshot.stream()
                .filter(n -> n % 2 == 0)
                .collect(Collectors.toUnmodifiableList());
        var unique = snapshot.stream()
                .collect(Collectors.toUnmodifiableSet());
        var squares = snapshot.stream()
                .collect(Collectors.toUnmodifiableMap(n -> n, n -> n * n));

        // 4) Set.copyOf and Map.copyOf preserve data at creation time.
        var frozenSet = Set.copyOf(snapshot);
        var settings = new HashMap<String, String>();
        settings.put("mode", "safe");
        var copiedSettings = Map.copyOf(settings);
        settings.put("mode", "fast");

        // 5) Argumentless Optional.orElseThrow(), since Java 10.
        var first = snapshot.stream()
                .filter(n -> n > 9)
                .findFirst()
                .orElseThrow();

        System.out.println("Snapshot: " + snapshot);
        System.out.println("Source: " + source);
        System.out.println("View: " + view);
        System.out.println("Even: " + even);
        System.out.println("Unique has 8: " + unique.contains(8));
        System.out.println("Set.copyOf has 8: " + frozenSet.contains(8));
        System.out.println("Square of 10: " + squares.get(10));
        System.out.println("Copied mode: " + copiedSettings.get("mode"));
        System.out.println("First > 9: " + first);

        try {
            snapshot.add(99);
        } catch (UnsupportedOperationException ex) {
            System.out.println("Snapshot: no mutation");
        }

        try {
            Optional.<Integer>empty().orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println("Optional: no value");
        }

        try {
            List.copyOf(Arrays.asList("A", null));
        } catch (NullPointerException ex) {
            System.out.println("List.copyOf: rejects null");
        }
    }
}
```

### Expected Output

```text
Snapshot: [5, 8, 10, 12]
Source: [5, 8, 10, 12, 14]
View: [5, 8, 10, 12, 14]
Even: [8, 10, 12]
Unique has 8: true
Set.copyOf has 8: true
Square of 10: 100
Copied mode: safe
First > 9: 10
Snapshot: no mutation
Optional: no value
List.copyOf: rejects null
```

The output intentionally **avoids printing `Set` or `Map` contents directly**: iteration order of unmodifiable collections produced by these factories/copies/collectors is not a guarantee to write tests against. Accessing by key or `contains` keeps verification deterministic and repeatable.

### Output Analysis

**Step 1 — `var`:** `source` is inferred as `ArrayList<Integer>`. The compiler knows the exact type when checking `add`, `stream`, and other calls; `var` does not allow changing the variable's type at runtime. `snapshot` has type `List<Integer>`, `even` has type `List<Integer>`, `unique` has type `Set<Integer>`, and `squares` has type `Map<Integer,Integer>` even though those type names are not repeated in the declarations.

**Step 2 — snapshot and view:** `snapshot` holds the four numbers at the moment `List.copyOf(source)` is called. When `14` is added to `source`, `snapshot` still has four numbers. `Collections.unmodifiableList(source)` only creates a wrapper that forbids modification **through the view**, yet reflects changes to the original list. Hence `14` appears in `view`. This is an important difference when returning data to callers that might retain a reference.

**Step 3 — Stream:** `Collectors.toUnmodifiableList()` preserves the Stream's encounter order in this example, so `even` is `[8, 10, 12]`. `toUnmodifiableSet()` deduplicates and does not guarantee iteration order. `toUnmodifiableMap()` builds a map from each number to its square; key `10` maps to `100`. All three results forbid structural modifications via update methods.

**Step 4 — copying collections:** `Set.copyOf(snapshot)` creates an unmodifiable set; if the source contains duplicate values, the set retains only distinct values. `Map.copyOf(settings)` preserves the `mode=safe` entry at copy time; changing `settings` to `fast` does not update the copy.

**Step 5 — `Optional`:** Because a number greater than `9` exists, `findFirst()` returns a non-empty `Optional<Integer>` and `orElseThrow()` returns the first match, `10`. If absent, the argumentless version throws `NoSuchElementException`; the program catches that exact exception to illustrate the failure branch.

**Step 6 — edge cases:** adding to `snapshot` throws `UnsupportedOperationException`. Calling `List.copyOf` on a list containing `null` throws `NullPointerException`; handle this at input boundaries rather than assuming null is accepted.

## 5. Rules for Using `var` Readably

`var` is used for local variables with an initializer expression, `for` loop variables, enhanced `for` variables, and resource variables in `try-with-resources`. It does not replace types for class fields, method parameters, or return types. It cannot infer types from `null` alone or from a lambda without a target type.

Short examples placed **inside a method**:

```java
var count = 3;                         // int
var names = new ArrayList<String>();   // ArrayList<String>
for (var name : List.of("Lan", "Minh")) {
    System.out.println(name);
}
```

The following examples **do not compile** and are shown to recognize errors, not to copy into runnable programs:

```java
// var missing = null;   // No type to infer.
// var x;                // Missing initializer.
// var x = 1; x = "A";  // x is already int, cannot assign String.
// class Demo { var id = 1; } // Cannot use var to declare fields.
```

Be careful with `var items = new ArrayList<>();`: without a suitable generic context, the expression can be inferred as `ArrayList<Object>`. If elements need an explicit type, write `new ArrayList<String>()` or declare `List<String> items = new ArrayList<>();` explicitly. Use `var` when the variable name and right-hand side make intent sufficiently clear; an explicit type declaration is sometimes easier to maintain.

## 6. Practical Pitfalls with Unmodifiable Collections

### 6.1 Structural Unmodifiability Does Not Mean Deep Immutability

`List.copyOf` creates a collection that forbids adding, removing, or replacing elements **through the List API**. If the elements inside are mutable objects, the contents of those objects can still be mutated. Snippet placed **inside a method** to observe this:

```java
var builder = new StringBuilder("A");
var copied = List.copyOf(List.of(builder));
builder.append("B");
System.out.println(copied.get(0)); // AB
```

When truly immutable data is needed, design immutable element types or make deep copies suited to your application's data structures. Do not rely on the object identity returned by `copyOf`; an implementation may reuse the input collection if the input is already unmodifiable.

### 6.2 Nulls and Duplicate Keys

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` reject null elements (and null keys and values for `Map`). The `Collectors.toUnmodifiable*` family also rejects null mapped results. For external data, validate, filter, or normalize nulls before creating the collection.

`Collectors.toUnmodifiableMap(keyMapper, valueMapper)` throws `IllegalStateException` if two elements produce the same key. When business rules allow merging, pass an explicit merge function:

```java
// Example snippet inside a method:
var words = List.of("aa", "ab", "c");
var countByFirstChar = words.stream()
        .collect(Collectors.toUnmodifiableMap(
                s -> s.charAt(0),
                s -> 1,
                Integer::sum));
System.out.println(countByFirstChar.get('a')); // 2
```

Choose the merge rule according to business requirements; do not arbitrarily keep one value when duplicates indicate an error. `Set.copyOf` has different semantics: it deduplicates values rather than failing on duplicates.

### 6.3 When to Choose Snapshot, Wrapper, or Stream Collector?

| Situation | Choice | Key point to remember |
| --- | --- | --- |
| Already have a `List`, need a snapshot independent of source structural changes | `List.copyOf(source)` | Shallow snapshot; does not reflect source additions/removals. |
| Need a set of distinct values from a collection | `Set.copyOf(source)` | Do not rely on iteration order. |
| Need a read-only mapping from an existing map | `Map.copyOf(source)` | Null keys/values are invalid. |
| Filtering/mapping a Stream, need an unmodifiable output | `Collectors.toUnmodifiableList/Set/Map` | Handle nulls and duplicate keys per the contract. |
| Intentionally need a view reflecting source changes | `Collections.unmodifiableList(source)` | Cannot modify through the view, yet source can still change. |

The term “immutable collection” is often used in documentation, yet to explain accurately, treat the collections here as **structurally unmodifiable** and snapshots as described by each API.

## 7. Hands-On Exercises and Completion Criteria

**Exercise A — type inference and snapshots.** Change `source` to `new ArrayList<>(List.of(2, 3, 3, 6))`, keep the `snapshot` and `view` creation, and then add `14` to the source. Before running, predict each list; confirm `snapshot` does not gain `14` while `view` includes `14`. Use `Set.copyOf(snapshot)` to explain why the distinct element count is **3**, without printing set order. Explain why you cannot assign a `String` to a `var` variable inferred as `ArrayList<Integer>`.

**Exercise B — unmodifiable collectors.** From `List.of(1, 2, 2, 3, 4, 5)`, use a Stream to create a list of squares of even numbers using `toUnmodifiableList()`. The result must be `[4, 4, 16]` in encounter order. Try `result.add(36)`, catch `UnsupportedOperationException`, and explain why the duplicate value stays in the `List`. Switch to `toUnmodifiableSet()` to deduplicate, checking only `size()` and `contains()` rather than order.

**Exercise C — Maps and duplicate-key errors.** From `List.of("an", "anh", "binh")`, try collecting into a map with the first character as key and string length as value. Predict the exception when no merge function is provided; then choose an explicit merge rule (for example, keeping the maximum length via `Integer::max`) and verify key `'a'` produces **3**.

**Exercise D — Optional.** Search for a number greater than `100` in `snapshot`. With `orElseThrow()`, catch `NoSuchElementException` and print a clear message. If you want a domain-meaningful error in business code, you can use the overload `orElseThrow(() -> new IllegalArgumentException("No matching data found"))`; this supplier overload existed before Java 10, so do not treat it as a new Java 10 feature.

### Self-Check Checklist

- [ ] Compiled and ran successfully on a vendor-supported JDK without depending on JDK 10.
- [ ] Correctly explained that `var` performs compile-time type inference and identified invalid cases.
- [ ] Distinguished a `copyOf` snapshot from an `unmodifiableList` view via an actual source mutation.
- [ ] Created at least one unmodifiable `List`, `Set`, and `Map` using Java 10 APIs.
- [ ] Did not depend on `Set`/`Map` iteration order; explicitly handled nulls, duplicate keys, and shallow immutability.
- [ ] Tested both present and empty branches of `Optional.orElseThrow()`.

## 8. Applying This in Projects

When receiving a list or map from elsewhere (configuration, repositories, services), validate the data and create `copyOf` if you need to prevent source structural changes from affecting published data. In Stream pipelines, use `toUnmodifiable*` when callers must receive a read-only result. Use `Optional.orElseThrow()` when the contract strictly requires a value to be found, or the supplier overload to raise a clearer domain exception. For `var`, keep it in local scopes and use it only when the inferred type is sufficiently obvious to readers.

The examples above focus on Java 10 features **that remain usable on supported JDKs**; they do not instruct installing an end-of-life Java 10 runtime, nor do they depend on VM flags or preview APIs from old releases.

## Official Reference Documentation

- [Oracle Java Language Updates – Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html) — scope and limits of `var`.
- [Oracle JDK 10 – Creating Immutable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/10/core/creating-immutable-lists-sets-and-maps.htm) — `copyOf`, snapshots, and collectors.
- [Java 10 API – Optional](https://docs.oracle.com/en/java/javase/10/docs/api/java/util/Optional.html) — argumentless `orElseThrow()`.
- [Microsoft Build of OpenJDK – Support roadmap](https://learn.microsoft.com/en-us/java/openjdk/support) — look up vendor support lifecycles for LTS JDKs.