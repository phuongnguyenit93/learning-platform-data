# Distinguishing API Contracts from JDK Implementation Details

> **Context:** Guidance for Java 11 and modern Java versions. The principles here continue to apply when upgrading JDKs or switching JVM vendors: rely only on behaviors guaranteed by the target version's API documentation and specification.

## 1. Two Concepts to Distinguish

An **API contract** is the set of conditions and behaviors that users of an API are permitted to expect: how to invoke it, data types, return values, ordering (if guaranteed), `null` rules, mutability, exceptions, thread safety, and other specified conditions. A contract may reside in the documentation of an interface, concrete class, method, or the Java SE specification.

An **implementation detail** is how a particular JDK build realizes that behavior: internal data structures, specific algorithms, internal classes, memory layout, JIT/GC strategies, thread scheduling, optimizations, or environment-dependent values. These details may change when upgrading the JDK, switching JVMs, changing configuration, or varying input data while the API still fully satisfies its contract.

| Criterion | API Contract | Implementation Detail |
| --- | --- | --- |
| Question | “What does the API **guarantee**?” | “How is this JDK build **currently implementing** it?” |
| Source of truth | Java SE specification, public Javadoc for the exact version, explicit API rules | JDK source code, debugger, benchmarks, runtime observation, internal classes or fields |
| Dependability | Yes, within the published version, conditions, and API scope | Only when the application intentionally accepts coupling to a specific implementation |
| Example | `List.copyOf` returns a list unmodifiable via the API; `HashMap` makes no iteration order guarantees | Internal class name of the list, hash table size, `HashMap` iteration order observed on a local machine |
| When changing JDK | Specified behavior must still be honored within compatibility guarantees | May differ without being a JDK bug |

**Key takeaway:** “It worked on my machine” is an observation, not an API promise. Conversely, not every trait of a concrete class is an unreliable detail: if a class's documentation explicitly commits to a behavior, that commitment is part of that class's contract.

## 2. Boundaries: Java Language, APIs, and JDK Builds

- **Java Language Specification (JLS)** defines language rules such as types, expressions, exceptions, and the Java Memory Model.
- **Java Virtual Machine Specification (JVMS)** defines virtual machine requirements as well as class file format and execution semantics.
- **Java SE API Specification** defines the contracts of public Java SE APIs, such as `java.util.List`, `java.util.Map`, and `java.lang.String`.
- **A specific JDK** provides the compiler, libraries, tools, VM, and concrete choices implementing those rules. A JDK may include extra vendor-specific APIs or tools; being `public` or importable does not automatically prove something belongs to the Java SE contract.

For example, from the `Map<K,V>` type we know how to work with key–value mappings per the `Map` contract. When choosing `HashMap`, we gain additional traits published in `HashMap`'s Javadoc (such as allowing one `null` key); we do **not** have the right to infer iteration order just because our current machine consistently outputs the same order. When choosing `LinkedHashMap` in its default mode, insertion order is guaranteed by that class. Contracts must be read at the **exact level of abstraction** being used.

An “unspecified” behavior is not necessarily random or constantly changing. It simply means a correct program must not require that behavior to stay identical.

## 3. How to Read Javadoc to Identify Guarantees

For any API you intend to use, read the documentation for the **exact target JDK version** in this sequence:

1. **The interface/class description**, then the called method: read both preconditions before calling and postconditions upon return.
2. **`@param`, `@return`, `@throws`**: identify valid arguments, result semantics, and specified exceptions; do not rely on exception messages or stack trace line numbers unless documented as guaranteed.
3. **Notes on `null`, ordering, mutability, and concurrency**: important rules sometimes live in the general class/interface description rather than directly under individual methods.
4. **Conditional terms** such as “may”, “optional”, “if”, “generally”, “typically”, and “unspecified”: these do not equate to an unconditional guarantee.
5. **`Since`, `Deprecated`, doc version, and API category**: an API found in a newer JDK may not exist in Java 11; an API marked experimental/preview or vendor-specific must be evaluated against its own support scope.

Within JDK documentation, specific tags also carry distinct meanings:

| Javadoc Tag / Section | Practical Interpretation |
| --- | --- |
| Main API description and `Parameters`, `Returns`, `Throws` | The contract callers must abide by and can rely on within documented bounds |
| **API Note** (`@apiNote`) | Explanations, usage advice, examples; helpful for understanding, but distinct from normative guarantees |
| **Implementation Requirements** (`@implSpec`) | Describes requirements/behavior of default implementations or overridable methods; especially useful when **implementing/overriding**; do not mechanically assume every override behaves identically |
| **Implementation Note** (`@implNote`) | Information about a specific implementation; do not elevate it into a contract across all JDKs/versions |

For instance, `List.copyOf`'s **main API description** guarantees returning an unmodifiable `List` preserving the iteration order of the input `Collection` and isolated from later modifications to the source collection. Its **Implementation Note** may state that calling it with an already unmodifiable list typically avoids creating a new copy. What callers should rely on is the **semantics of the result**, not whether a new object is allocated or an existing one is returned.

## 4. Commonly Confused Cases in Real-World Java

### 4.1. `HashMap`: Correct Mapping, No Iteration Order Guarantee

**Documented guarantee:** `HashMap` maps keys to values, supports documented operations, and permits `null` keys and values. **Not guaranteed:** the order in which `entrySet()`, `keySet()`, or `values()` are iterated; nor is that order guaranteed to remain constant over time.

Flawed by design:

~~~java
Map<String, Integer> scores = new HashMap<>();
scores.put("B", 2);
scores.put("A", 1);
System.out.println(scores); // Do not assume this is always "{A=1, B=2}"
~~~

Choose a solution matching your actual requirement:

- Need **insertion order**: use `LinkedHashMap` in default insertion-order mode.
- Need **key order**: use `TreeMap` with natural ordering or an appropriate comparator.
- Only need ordered output when displaying: **sort explicitly** before printing. Choosing an order is an application requirement, not guesswork about how `HashMap` distributes buckets.

Nor should you test once and conclude that “Java 11's `HashMap` always iterates in key order,” because test inputs, hash functions, and implementation choices can create an illusion of stability.

### 4.2. `List.copyOf`: API Unmodifiability Guaranteed, Internal Class Not Promised

`List.copyOf(source)` (since Java 10) creates a `List` that cannot be modified through list mutation methods; element order matches the source's iteration order; later changes to the source do not alter the returned list. If the input contains `null`, creating the list throws `NullPointerException`.

Do not assume:

- The class name returned by `copy.getClass().getName()`.
- Whether `copy` and `source` share object identity; documentation permits reusing an already unmodifiable source list.
- That the list is “deeply immutable”. If elements are mutable objects, changes to **element state** are still observable through the list.

Further distinction: `Collections.unmodifiableList(source)` returns an unmodifiable **view** through which mutations are disallowed, yet changes made to `source` remain visible through the view. `List.copyOf(source)` detaches from later additions/removals/replacements on the source collection. Neither performs a deep copy of element objects.

### 4.3. `Map.get` Returning `null`: Not Enough to Conclude a Key Is Absent

In a `Map` implementation that permits `null` values, `map.get(key) == null` can occur either when **the key is absent** or when **the key is present and mapped to `null`**. If the application must distinguish these two cases, use `containsKey(key)` per contract instead of guessing from `get`.

Also read the concrete class documentation: `HashMap` allows `null`, whereas that rule cannot be generalized to every `Map` implementation.

### 4.4. Performance, Internals, and Environment Are Not Unconditional Promises

- `HashMap` documentation states expected near-constant-time performance for basic operations **assuming** a reasonable hash dispersion; it does not mean every operation always takes O(1) for every possible input.
- GC, JIT, caches, object layout, memory sizes, internal class names, and the CPU count observed by the JVM can all vary by JDK, OS, or configuration.
- Never require two threads to run in the exact sequence observed during one debug session; to guarantee ordering and visibility, rely on Java's specified happens-before rules and synchronization primitives (`synchronized`, `volatile`, and appropriate concurrency utilities).
- Never assert exact error messages, execution durations, `HashMap` iteration order, or thread execution order unless the documentation specifies them as required outputs.

Those observations and optimizations remain useful for **diagnostics and benchmarking**, but should never become correctness conditions in business logic.

## 5. Runnable Java Program: Testing Contracts Instead of Guessing Implementation

Create **`ApiContractDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class ApiContractDemo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("B", 2);
        scores.put("A", 1);

        // HashMap does not promise iteration order. Sort to guarantee output.
        List<String> ordered = scores.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .map(entry -> entry.getKey() + "=" + entry.getValue())
                .collect(Collectors.toList());
        System.out.println(ordered);

        List<String> source = new ArrayList<>(List.of("B", "A"));
        List<String> copy = List.copyOf(source);
        List<String> view = Collections.unmodifiableList(source);
        source.add("C");

        // Copy is isolated from structural changes in the source collection.
        System.out.println("copy=" + copy);

        // View observes changes in the source collection.
        System.out.println("view=" + view);

        try {
            copy.add("D");
        } catch (UnsupportedOperationException ex) {
            // Rely only on the exception type, not its message.
            System.out.println("UnsupportedOperationException");
        }

        Map<String, Integer> nullable = new HashMap<>();
        nullable.put("present", null);
        System.out.println(nullable.containsKey("present"));
        System.out.println(nullable.containsKey("missing"));
    }
}
~~~

Compile and run with a JDK supporting Java 11 or later:

~~~bash
javac --release 11 ApiContractDemo.java
java ApiContractDemo
~~~

**Exact stdout:**

~~~text
[A=1, B=2]
copy=[B, A]
view=[B, A, C]
UnsupportedOperationException
true
false
~~~

**Why these results are reliable:**

1. `ordered` is **explicitly sorted** by key, so the output does not depend on `HashMap`'s iteration order.
2. `List.copyOf` preserves the `B, A` order from creation time and does not reflect `source.add("C")`; `unmodifiableList` is a view and therefore sees `C`.
3. `copy.add("D")` must throw `UnsupportedOperationException`; we do not print the message or stack trace because those do not need to remain stable.
4. `containsKey` distinguishes a `present` key mapped to `null` from a non-existent `missing` key.
5. The program uses only APIs available in Java 11. `--release 11` verifies API and syntax at the target release level when compiling with a newer JDK; you should still test on the intended deployment runtime.

Note: the short standalone snippet in section 4.1 is **not** a complete Java program. The file in this section is the full example with `main` and run commands.

## 6. Switching JDKs, Testing, and Reviewing Properly

A change can be **contract-compatible** even if external observations differ. For instance, if a newer JDK changes the internal class created by `List.of` or causes `HashMap` to iterate in a different order, it remains valid as long as documented API guarantees hold. Conversely, if an API promises insertion order and an implementation violates it, that is a bug against the published contract.

When upgrading a runtime from Java 11 or moving to a modern JDK:

1. **Lock down the target version:** read Javadoc matching the compile/runtime version; check `Since` for new APIs and any API removal/change notes. For projects supporting Java 11, avoid accidentally calling APIs introduced in later releases.
2. **Prefer standard, stable APIs:** use JDK-specific, preview, or incubator APIs only when requirements permit and support scope is verified. Names under `jdk.internal.*` or deep runtime hooks should never be the default choice for application logic.
3. **Eliminate reliance on accidental observations:** do not depend on reflecting private JDK fields, `HashMap` order, `List.of` internal classes, specific bytecode/JIT details, or exception message wording.
4. **Write tests against semantics:** assert guaranteed values, exception types, and ordering relationships. For unordered containers, compare as sets or sort before asserting. Test edge cases such as `null`, empty collections, duplicates, and source mutations where relevant to behavior.
5. **Test on real runtimes:** run the same test suite on all intended supported JDKs/versions; use dedicated benchmarks for performance requirements. Benchmarks measure implementation traits in a specific environment and do not create a Java SE contract.
6. **Check internal API dependencies if needed:** `jdeps --jdk-internals app.jar` can help detect references to JDK internal APIs inside JARs; evaluate tool output against your target JDK.

**Can you ever intentionally depend on an implementation detail?** Yes, when an application genuinely needs a **vendor-supported and documented JDK feature** or specific operational capability. In that case, document the exact JDK/version, configuration, upgrade risks, and corresponding tests. That is a conditional engineering decision, not a general guarantee of the Java language.

## 7. Common Reasoning Errors

| Flawed Inference | Correct Understanding |
| --- | --- |
| “Same input produced the same order five times, so order is guaranteed.” | Repeated observation does not replace documented guarantees; `HashMap` still has no guaranteed order. |
| “`List.copyOf` always allocates a new object.” | The API guarantees the resulting list's behavior; instance reuse may occur. |
| “`List.copyOf` makes all contained elements immutable.” | Structural modification via the `List` API is disallowed; element objects can still mutate. |
| “Every `Map` allows `null` because `HashMap` does.” | A concrete implementation's properties do not generalize to a contract for every `Map`. |
| “The API is `public`, so everything about it is stable.” | Java visibility, support scope, and documented contract are three separate concepts. |
| “`Implementation Note` is the same as `API Specification`.” | Implementation notes describe how a specific build works; never treat them as API guarantees. |
| “Benchmark numbers are language-guaranteed time complexity.” | Measurements depend on data, JVM, and hardware; trust only conditional complexity claims stated in documentation. |
| “Changing a JDK's internal class name breaks compatibility.” | As long as guaranteed behaviors remain intact, internal changes usually do not break the contract. |

## 8. Quick Checklist When Reading or Writing Java Code

Before writing logic that relies on a behavior, ask yourself:

- **Which API and which version** is making the guarantee? An interface, a concrete class, or a JDK-specific extension?
- Does the documentation say **“must/returns/throws”**, or only **“may/typically/implementation note”**?
- Have you checked `null`, ordering, exceptions, mutability, thread safety, and applicable preconditions?
- Are you testing **semantics**, or accidentally asserting internal class names, accidental ordering, error messages, timing, or allocation behavior?
- If the application needs a stronger property, can you **pick an API that guarantees it** or perform an explicit step (sort, copy, synchronize, pass charset)?
- Will tests remain valid when changing OpenJDK builds, altering configuration, or upgrading within the supported version range?

## 9. Self-Check

**Scenario A.** Running `new HashMap<>(...)` repeatedly prints `{a=1, b=2}`. Should a test assert `toString()` against that string? **No.** `HashMap` order is not guaranteed. Verify the key–value entries, or sort explicitly if ordered output is part of the requirement.

**Scenario B.** `List<String> result = List.copyOf(source)`, followed by `source.add("X")`. Can you require `result` to keep its element count unchanged? **Yes**, with respect to structural modifications of the source collection. However, if elements are mutable objects, you cannot assume their internal state is frozen.

**Scenario C.** An application needs to iterate keys in insertion order. Can it use `HashMap` because one run appeared “in order”? **No.** Use `LinkedHashMap` in insertion order or another API that explicitly guarantees the required ordering.

**Scenario D.** A JDK change alters `List.of("a", "b").getClass().getName()`, while `get(0)` still returns `"a"` and the list remains unmodifiable. Can the internal class rename alone be considered an API bug? **No.** The factory's concrete implementation class name is not a contract to depend on.

## Official References

- [Java Language Specification and Java Virtual Machine Specification](https://docs.oracle.com/javase/specs/) — select the Java SE version to inspect.
- [`List` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html) — `copyOf`, unmodifiable lists, ordering, `null`, and Implementation Note.
- [`HashMap` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html) — lack of iteration-order guarantees and performance conditions.
- [`LinkedHashMap` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html) — insertion/iteration ordering documented by the class.
- [`Collection` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html) — meaning of unmodifiable and how it differs from deep immutability.
- [`List` — Java SE 11 API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/List.html) — cross-check APIs available when projects require Java 11 compatibility.

**Remember:** Choose an API for **what it guarantees**, test against **guaranteed behavior**, and inspect JDK internals only when explaining or tuning performance in a defined environment.