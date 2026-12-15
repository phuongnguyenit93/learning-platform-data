# Distinguishing API Contracts from JDK-Specific Implementation Details

## 1. Does the Program Rely on Guaranteed Behavior or Accidental Observation?

When learning a Java API, we can encounter three kinds of information:

1. Documentation stating what behavior the operation **must have**.
2. JDK source code showing **how** one implementation currently does it.
3. A single run showing **what happened on this environment**.

All three kinds of information are useful, but they do not carry the same scope of guarantee.

For example, a list promised by documentation to preserve element order is a contract we can rely on when writing a program. The private class name a factory chooses when creating a list is usually not a contract an application is allowed to depend on.

The practical question when reading docs or source is:

> If we change the JDK update, vendor, or runtime configuration, what does the program still have the right to require to remain true?

This lesson uses examples on modern Java to illustrate principles that still apply today. The module name Java 6 does not mean running an old runtime or relying on historical docs when the current contract differs.

## 2. What Does an API Contract Include?

An API contract is more than method names and return types. It can specify:

- Input conditions and caller responsibilities.
- Results, ordering, and effects on objects.
- Exceptions when conditions are violated.
- Mutability or the relationship between a view and backing data.
- Null, identity, and equality rules.
- Concurrency and memory visibility requirements.
- Performance characteristics when explicitly stated in docs.
- Behavior of default methods or extension points for subclasses.

Contracts can also deliberately leave parts open: "no ordering guarantee," "optional operation," "best effort," or "may reuse objects." Those open parts are an important part of what to learn.

Do not turn "hasn't failed in a few runs" into a guaranteed condition that the documentation never promised.

## 3. What Information Is Typically an Implementation Detail?

| Information | Classification |
| --- | --- |
| Results and exceptions specified by docs | API contract |
| An algorithm required to be stable by docs | Guaranteed property |
| Internal array growing by an exact specific ratio | Implementation detail unless specified by API |
| Private class name returned by a factory | Usually internal detail |
| Object size under a specific JVM configuration | Implementation/configuration-dependent result |
| Which thread runs a task when API makes no promise | Must not be assumed as a contract |
| HashMap order observed on one dataset | Observation, not a guaranteed order |
| Duration of one call in a single benchmark run | Measurement of that environment and methodology |

An easy trap: **performance is not always just an implementation detail**. If Javadoc specifies complexity, that is public information to consider. What remains open may be constant factors, allocation strategy, or the specific algorithm, rather than the entire characteristic.

Similarly, documentation for a specific provider may commit to additional behavior of that provider. That is a narrower-scoped contract, not automatically a guarantee across all JDKs/providers.

## 4. ArrayList Example: Know the Guarantees, Do Not Hardcode Array Growth Policy

`ArrayList` documentation describes operations like `get()` and `set()` as constant time and `add()` as amortized constant time. It also states that the details of the capacity growth policy are not specified beyond the amortized constant time requirement. See [ArrayList](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayList.html).

Therefore:

- You can use that public characteristic when analyzing data structure choices.
- Do not assume every `add` call has the exact same latency.
- Do not write application logic relying on an array growth formula read from one JDK's source.
- If you want to preallocate capacity, use public APIs such as the capacity constructor or `ensureCapacity()`.

Observing one large resize does not contradict **amortized** constant time. Amortization refers to total cost over a sequence of operations, not identical latency per individual call.

A test checking an exact private array growth factor may break when the JDK changes its optimization even though public behavior remains correct. Such a test is only appropriate if the goal is verifying that specific implementation, not application business logic.

## 5. Sorting Example: Stability Can Be a Contract While the Algorithm Changes

For polymorphic algorithms in `Collections`, documentation separates implementation description from behavioral requirements. For example, `sort` must be stable, yet does not require every implementation to use the same internal algorithm. See [Collections](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html).

"Stability" here means elements considered equal by the comparator retain their original relative order after sorting.

Example:

```text
Input:
first  : priority 1
second : priority 1
third  : priority 0

Sorted by ascending priority:
third, first, second
```

That `first` remains before `second` relies on the stability contract. The algorithm name, run-splitting approach, or internal thresholds do not need to be known by the application to achieve that goal.

Do not extend this guarantee to every sorting method, every data type, or a different algorithm just because the name contains "sort". Read the exact method and overload being used.

## 6. Runnable Program: Views, Copies, and Guaranteed Behavior

The example below uses public APIs without accessing private fields or casting factory results to an internal class.

Save as `ApiContractDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class ApiContractDemo {
    record Entry(String name, int priority) {}

    public static void main(String[] args) {
        List<String> backing =
                new ArrayList<>(List.of("Ada", "Linus"));
        List<String> view = Collections.unmodifiableList(backing);
        List<String> copy = List.copyOf(backing);

        backing.set(0, "Grace");
        System.out.println("view=" + view);
        System.out.println("copy=" + copy);

        try {
            view.add("Ken");
        } catch (UnsupportedOperationException ex) {
            System.out.println("view.add=UnsupportedOperationException");
        }

        List<String> mutable = new ArrayList<>(copy);
        mutable.add("Ken");
        System.out.println("mutable=" + mutable);

        List<Entry> entries = new ArrayList<>(List.of(
                new Entry("first", 1),
                new Entry("second", 1),
                new Entry("third", 0)));
        Collections.sort(entries, Comparator.comparingInt(Entry::priority));
        System.out.println("stableSort="
                + entries.stream().map(Entry::name).toList());

        Map<String, Integer> counts = new HashMap<>();
        counts.put("z", 1);
        counts.put("a", 2);
        counts.put("m", 3);
        List<String> keys = new ArrayList<>(counts.keySet());
        Collections.sort(keys);
        System.out.println("sortedKeys=" + keys);

        if (args.length > 0 && args[0].equals("--observe")) {
            System.out.println("observedCopyClass=" + copy.getClass().getName());
        }
    }
}
```

Compile and run with JDK 17+:

```shell
javac --release 17 -encoding UTF-8 ApiContractDemo.java
java ApiContractDemo
```

Stdout:

```text
view=[Grace, Linus]
copy=[Ada, Linus]
view.add=UnsupportedOperationException
mutable=[Ada, Linus, Ken]
stableSort=[third, first, second]
sortedKeys=[a, m, z]
```

The fixed output lines here rely on the chosen API contracts, not HashMap's internal ordering.

### Unmodifiable Views Differ from Unmodifiable Copies

`Collections.unmodifiableList(backing)` creates a view that disallows modification through the view while still reading from the backing list. Thus changing an element in `backing` is reflected when reading the view.

`List.copyOf(backing)` creates an unmodifiable list with elements in the source order; subsequent structural or element changes to the source are not reflected in that copy. Documentation also specifies characteristics such as disallowing null elements and making no identity guarantees for the returned object. See [List.copyOf and Unmodifiable Lists](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).

Both copy/hold element references according to the collection contract rather than deep-copying every object. The example uses immutable `String` elements so the boundary is easy to see. If elements are mutable objects, mutating such an object itself can be observed from multiple lists holding the same reference.

### When You Want a Mutable List, Create One via the Right API

`new ArrayList<>(copy)` creates a new list that can have elements added. There is no need to know which class `List.copyOf()` uses.

What you should write is "I need an ArrayList with these contents," not cast a result only promised to be a List to ArrayList and hope the current JDK returns that exact class.

### Explicitly Determine Key Order

HashMap does not promise a stable iteration order; documentation states it makes no guarantee that order will remain constant over time. See [HashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HashMap.html).

The snippet copies keys into a list and sorts them, so `sortedKeys=[a, m, z]` is explained by the sort operation. It does not treat HashMap's incidental order as a report format.

If business logic requires insertion order or key order directly in the map structure, choose a structure with the corresponding ordering contract.

## 7. Observe Class Names for Diagnosis, Not for Business Branching

Run additionally:

```shell
java ApiContractDemo --observe
```

After the lines above, a run on JDK 24 also prints:

```text
observedCopyClass=java.util.ImmutableCollections$List12
```

This is an observation about the object selected by that runtime for the sample data. Do not require another machine or update to print the same name.

Conceptual mistake:

```java
if (result.getClass().getName().equals("some.internal.ListClass")) {
    // Infer business behavior from an internal class name.
}
```

The snippet illustrates a dependency you should avoid, not a compatibility check. Another internal class can still satisfy the entire List contract.

Class names, source code, and bytecode are useful when investigating a bug or performance issue. If a problem must rely on a runtime-specific characteristic, document the deployment condition, isolate the dependency, and test it in the target environment. Do not promote that finding as a general Java rule.

## 8. How to Read Javadoc Without Mixing Information Types

When opening an API page, read in order:

1. Class/interface description and general conditions.
2. Exact method/overload description.
3. Parameters, return values, exceptions, and preconditions/postconditions.
4. Contracts inherited from interfaces or superclasses.
5. Notes and implementation requirements sections, paying attention to scope.
6. Only then check the source of the exact JDK version to explain how it executes.

Common section headings:

| Heading | How to Read |
| --- | --- |
| API Note | Explains usage, examples, or context; does not turn every suggestion into a new guarantee |
| Implementation Requirements | Documented requirements/behavior for the corresponding implementation; read exact scope, especially default methods and inheritance |
| Implementation Note | Information about the implementation; not implicitly binding on alternative implementations |
| Since | API version of introduction; does not prove all implementation details stayed unchanged since then |
| Deprecated | Read the reason and replacement guidance; does not mean the method was removed immediately |

Do not lump "Implementation Requirements" into things that can be skipped. For example, `Collection.removeIf()` has a public description for how the default implementation traverses and removes via iterator; an overriding class may implement it in a way suited to that class while still upholding the required contract. See [Collection.removeIf](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collection.html#removeIf(java.util.function.Predicate)).

If a method is only redeclared with a brief summary, check `Specified by`, `Overrides`, and parent-type contracts. Do not pick out an isolated sentence while ignoring general conditions at the top of the page.

## 9. Lack of Guarantee Is Also Information to Use Properly

Some APIs state limitations explicitly:

- Operations may be optional and throw UnsupportedOperationException.
- An implementation does not allow null.
- Concurrent modification detection is best effort only.
- No guarantee of ordering or identity.
- An aggregate value is not an atomic snapshot.

For example, ArrayList documentation states that fail-fast behavior cannot be guaranteed in the presence of unsynchronized concurrent modification. Do not use "it will definitely throw ConcurrentModificationException" as a correctness guarantee for multithreaded programs.

An algorithm calling an API outside its guaranteed domain is not redeemed just because current source happens to handle that case as desired.

On the other hand, there is no need to avoid every publicly documented detail. If a concrete class such as ArrayList commits to specific properties, an application may rely on them once it chooses that class; just do not generalize them into a contract for every List.

## 10. Which Compatibility Layers Need Checking When Changing JDKs?

When switching versions/runtimes, break down the questions:

| Aspect | What to Verify |
| --- | --- |
| Source code | Are used APIs/language features within target support level? |
| Class files | Can the target runtime execute the compiled output? |
| API behavior | Do the preconditions and guarantees the app relies on hold? |
| Config/providers | Which properties are selected or altered by deployment configuration? |
| Performance | How do throughput, latency, memory, and startup change? |
| Internal dependencies | Are any casts, reflection, or private class names hardcoded? |

Behavioral compatibility does not automatically mean unchanged performance. Two implementations can return identical results while differing in memory allocation or execution time.

Conversely, a change in metrics does not prove the runtime violated the API. Check whether that characteristic was promised or was merely an observation of the prior deployment.

Use the right documentation for the supported baseline. For example, the program in this lesson compiles with `--release 17`; being in Java 6 orientation material does not make `List.copyOf()`, records, or `Stream.toList()` exist on JDK 6.

## 11. Writing Contract-Based Checks

Appropriate checks for the example:

- The view reflects source changes per the backing-view contract.
- The copy preserves source order and elements at copy time, unaffected by subsequent element changes to the source.
- Adding through an unmodifiable list is rejected.
- Relative order of two Entries with equal priority is preserved after stable sort.
- Key reporting is ordered because the program explicitly sorts.

Things you should not fix as business requirements:

- Internal class name of the copy.
- Exact allocation counts.
- Private array capacity after each add.
- HashMap order when no guarantee applies.
- Latency of a single call on a developer machine.

Running across multiple JDKs/vendors helps uncover accidental dependencies, but does not turn a series of similar observations into a specification promise. Execution evidence and reading contracts complement each other.

When recording a finding in technical documentation, you can write with clear scope:

```text
API guarantee: ...
Applicable conditions: ...
Observed on specific runtime/version/config: ...
Does the application depend on that observation: ...
```

## 12. Self-Check Exercises

1. A method returns an unmodifiable List. Why shouldn't you cast it to ArrayList to add elements? Create a mutable version using public APIs.
2. HashMap currently prints keys in ascending order for a few integers. Explain why a test asserting that order still violates the contract.
3. Documentation states "sort must be stable," while current source uses algorithm X. What must be preserved if the implementation changes algorithms?
4. A class overrides a default method that has Implementation Requirements. Which contracts must be read before assuming it can be replaced arbitrarily?
5. With view and copy in the program, replace `String` elements with a mutable object. Why can't a shallow copy be called deeply immutable?
6. Record the returned class name on two different environments if available. Are differing names enough to conclude one side is buggy?

The habit to build is separating **what the API promises**, **what an implementation chooses**, and **what a test observes**. That way, code depends on the right layer for portability across environments, while source code and diagnostics serve to explain specific JDKs.
