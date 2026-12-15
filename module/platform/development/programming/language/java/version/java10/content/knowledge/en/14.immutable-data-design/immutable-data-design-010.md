# Testing Independence Between Source and Result in Read-Only Data Design in Java

> **Java 10 Topic — Read-Only Data Design.** This guide verifies that a collection published as a **snapshot** does not change structure when the source collection is modified later, distinguishes snapshots from **unmodifiable live views**, tests defensive copying at API boundaries, and uncovers the limits of shallow copying. `List.copyOf`, `Set.copyOf`, `Map.copyOf`, and `Collectors.toUnmodifiable*` have existed since Java 10 and still apply on modern supported JDKs. Using an outdated Java 10 runtime is not required.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what **independence from the source** means for **membership and mappings** in `List`, `Set`, and `Map`, without confusing it with “deeply immutable.”
2. Design tests following the sequence **prepare source → create result → mutate source → compare both**, rather than checking values only before mutation.
3. Distinguish an **unmodifiable snapshot** created with `copyOf` from an **unmodifiable view** created with `Collections.unmodifiableList/Set/Map`.
4. Test both independent contracts: **cannot mutate the result** and **mutating the source does not change the result's structure**.
5. Write tests that do not depend on `Set/Map` iteration order, object identity, exception messages, or specific implementations.
6. Detect aliasing in **mutable elements** and **nested collections**; apply defensive copying deeply enough per domain contract.
7. Test constructors/getters returning read-only data, duplicates, and valid or invalid nulls, while understanding test limits in multi-threaded environments.
8. Run a standalone program with **19 checks and clear failure messages** on a modern JDK.

## 2. Properly Defining the Scope of “Independence”

### 2.1. Snapshot Differs from Live View

A brief example:

```java
// Lines placed inside a method.
var source = new java.util.ArrayList<>(
        java.util.List.of("A", "B"));

var snapshot = java.util.List.copyOf(source);
var view = java.util.Collections.unmodifiableList(source);

source.add("C");

System.out.println(snapshot); // [A, B]
System.out.println(view);     // [A, B, C]
```

- `snapshot` holds the elements present **at the time of `copyOf`**. Later additions/removals/replacements on `source` are not reflected in `snapshot`.
- `view` **forbids modification through the view itself**, yet every read on the view “reads through” to the original collection. `source.add("C")` causes `view` to see `C`.
- Both `snapshot.add("D")` and `view.add("D")` are unsupported and throw `UnsupportedOperationException`. Therefore, **checking only the exception from `add` is insufficient** to prove source and result are independent.

These are two separate requirements:

1. **Unmodifiable:** callers cannot modify the collection through the returned reference.
2. **Independent snapshot:** a caller or another component modifying the source collection later does not alter the **structure** of the received result.

`Collections.unmodifiableList(source)` satisfies the first requirement yet **fails the second** when the backing list continues to be modified. `List.copyOf(source)` satisfies both at the **list membership** level, provided the source is stable while creating the snapshot.

### 2.2. Structural Independence Does Not Imply Deep Immutability

If a list holds modifiable objects:

```java
var builder = new StringBuilder("v1");
var source = java.util.List.of(builder);
var snapshot = java.util.List.copyOf(source);

builder.append("-v2");
System.out.println(snapshot.get(0)); // v1-v2
```

`snapshot` did not change the element at index 0, yet **the `StringBuilder` object itself** pointed to by that element changed state. `copyOf` **does not deep-copy** elements. Testing must distinguish:

| Property to Verify | Expected Example | Directly Guaranteed by `List.copyOf`? |
| --- | --- | --- |
| Adding element to source after `copyOf` | New element does not appear in snapshot | Yes |
| Removing element from source | Snapshot keeps old membership | Yes |
| `set(index,newElement)` on source | Snapshot retains old element reference | Yes |
| Calling `add/set/remove` on snapshot | Throws `UnsupportedOperationException` | Yes |
| Changing **state** of a copied mutable element | New state is not observed | **No** |
| A map value that is a mutable `List` is edited | Value list contents remain unchanged | **No** |
| Source structure modified **concurrently with** `copyOf` | Produces an atomic, consistent snapshot | **Not guaranteed by `copyOf`** |
| Comparing result identity against source | Always two distinct objects | **No**; API may reuse a suitable unmodifiable instance |

Hence, design docs should state “snapshot of **collection structure**” or “snapshot of **all domain values**” rather than using the word *immutable* ambiguously.

## 3. Mandatory Tests to Confirm Independence

### 3.1. Test A — Correct Initial State

Take a known mutable source, create a snapshot, and check it holds expected values:

```java
var source = new java.util.ArrayList<>(
        java.util.List.of("X", "Y"));
var result = java.util.List.copyOf(source);

if (!result.equals(java.util.List.of("X", "Y"))) {
    throw new AssertionError("Wrong initial contents");
}
```

This test is **necessary**, yet does not prove independence. A view over the source would pass too because at this moment both show `[X,Y]`.

### 3.2. Test B — Mutating the Source After Creating the Result

```java
source.set(0, "NEW");
source.add("Z");

if (!result.equals(java.util.List.of("X", "Y"))) {
    throw new AssertionError("Result changed after source mutation");
}
```

This is the core check: `result` must keep the membership from copy time. If `List.copyOf(source)` were replaced with `Collections.unmodifiableList(source)`, this test **fails** because the view reflects edits from the source.

### 3.3. Test C — The Source Remains Mutable

Do not accidentally lock the source itself:

```java
if (!source.equals(java.util.List.of("NEW", "Y", "Z"))) {
    throw new AssertionError("Source did not change as expected");
}
```

This proves the test stimulus **actually mutated the source**. If the test code failed to alter the source, concluding “the result stayed independent” could be a **false positive**.

### 3.4. Test D — Result Rejects Direct Modification

```java
try {
    result.add("NOT_ALLOWED");
    throw new AssertionError("Expected UnsupportedOperationException");
} catch (UnsupportedOperationException expected) {
    // Unmodifiable contract satisfied.
}
```

The snippet intentionally catches the exception type, **without depending on the JDK's message** or stack trace. Yet as noted, Test D **does not replace** Test B.

### 3.5. Test E — Mutating the Source in Different Ways

When the source is a `List`, test at least:
- `add`: adding a member.
- `remove`: removing a member.
- `set`: replacing an element at a position.

For `Set`, try `add` and `remove`; for `Map`, try `put` on an existing key, `put` on a new key, and `remove`. Trying multiple mutation forms helps catch wrappers, aliases, or non-compliant copies.

There is no need to write hundreds of duplicate tests. Pick each high-risk mutation group for the API being built along with a combined contract test for snapshots.

## 4. Test Matrix for List, Set, Map, and Collectors

| Mutable Input | Result-Creating API | Stimulus After Creation | Pass Condition for Independence | Other Checks |
| --- | --- | --- | --- | --- |
| `ArrayList<String>` | `List.copyOf(source)` | `set/add/remove` on source | Resulting `List` keeps order and old elements | `result.add` is rejected |
| `LinkedHashSet<String>` | `Set.copyOf(source)` | `add/remove` on source | Resulting set membership unchanged per `equals/contains` | Do not assert iteration order |
| `HashMap<String,Integer>` | `Map.copyOf(source)` | `put/remove` on source | `get(key)`, `size`, `containsKey` reflect old version | `result.put` is rejected |
| `ArrayList<String>` | `Collections.unmodifiableList(source)` | `source.add` | **Expect view to change**; this is the distinguishing test | `view.add` is still rejected |
| `HashMap<String,Integer>` | `Collections.unmodifiableMap(source)` | `source.put` | **Expect view to reflect new value** | `view.put` is rejected |
| `ArrayList<String>` | `source.stream().collect(toUnmodifiableList())` | `source.set` after terminal operation | Collected collection does not reflect source membership changes | Disallows modification |
| `List<List<String>>` or `Map<K,List<V>>` | `copyOf` only at outer layer | Mutate inner collection via old reference | **Inner changes remain visible** | Test highlights need for deeper defensive copying |
| Data containing `null` | `List/Set/Map.copyOf` | Perform copy | `NullPointerException` per contract | Invalid-input case, distinct from independence testing |
| List with repeated values | `Set.copyOf` | Create set | `size` equals distinct value count | Do not assume first element is kept |

Important note for `Set.copyOf`: when source elements are equal under `equals`, the result retains one representative per group. Which representative is chosen and Set iteration order are not stable test bases. For `Map.copyOf`, the source map already has one entry per key, so **duplicate keys** must be tested during builder construction, not at copy time.

## 5. Complete Program Running 19 Checks with Zero External Dependencies

### 5.1. Environment

Use a **maintained and patched JDK**, such as JDK 21 or 25 LTS per project policy. Examples use the Java 10 APIs `List.copyOf`/`Set.copyOf`/`Map.copyOf`/`Collectors.toUnmodifiableList` and modern Java-compatible syntax. Installing an outdated Java 10 runtime is unnecessary.

```bash
java -version
javac -version
```

Create the exact file **`SnapshotIsolationLab.java`** with the following source code:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class SnapshotIsolationLab {
    private static int tests;

    // Do not depend on JVM assert: Java disables -ea by default.
    private static void check(String name, boolean condition) {
        if (!condition) {
            throw new AssertionError("FAILED " + name);
        }
        tests++;
        System.out.println("PASS " + name);
    }

    // Verify exact exception type per contract.
    private static void expect(String name,
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException ex) {
            if (!expected.isInstance(ex)) {
                throw new AssertionError(
                        name + ": unexpected exception", ex);
            }
            check(name, true);
            return;
        }
        throw new AssertionError(
                name + ": expected " + expected.getSimpleName());
    }

    // Class modeling an API receiving mutable data from caller.
    private static final class Catalog {
        private final List<String> codes;
        private final Set<String> roles;
        private final Map<String, Integer> limits;

        Catalog(Collection<String> codes,
                Collection<String> roles,
                Map<String, Integer> limits) {
            this.codes = List.copyOf(codes);
            this.roles = Set.copyOf(roles);
            this.limits = Map.copyOf(limits);
        }

        List<String> codes() { return codes; }
        Set<String> roles() { return roles; }
        Map<String, Integer> limits() { return limits; }
    }

    public static void main(String[] args) {
        // A. List.copyOf vs unmodifiable live view.
        var codesSource = new ArrayList<>(List.of("A", "B"));
        var codesSnapshot = List.copyOf(codesSource);
        var codesView = Collections.unmodifiableList(codesSource);

        codesSource.set(0, "X");
        codesSource.add("C");

        check("list-snapshot-isolated",
                codesSnapshot.equals(List.of("A", "B")));
        check("list-view-tracks-source",
                codesView.equals(List.of("X", "B", "C")));
        expect("snapshot-rejects-add",
                UnsupportedOperationException.class,
                () -> codesSnapshot.add("D"));
        expect("view-rejects-add",
                UnsupportedOperationException.class,
                () -> codesView.add("D"));

        // B. Set.copyOf: old membership unchanged, do not test ordering.
        var rolesSource = new LinkedHashSet<>(
                List.of("read", "write"));
        var rolesSnapshot = Set.copyOf(rolesSource);
        rolesSource.add("admin");
        check("set-snapshot-isolated",
                rolesSnapshot.equals(Set.of("read", "write")));

        // C. Map.copyOf vs unmodifiable live view.
        var limitsSource = new HashMap<String, Integer>();
        limitsSource.put("max", 3);
        var limitsSnapshot = Map.copyOf(limitsSource);
        var limitsView = Collections.unmodifiableMap(limitsSource);

        limitsSource.put("max", 5);
        limitsSource.put("extra", 2);

        check("map-snapshot-isolated",
                limitsSnapshot.equals(Map.of("max", 3)));
        check("map-view-tracks-source",
                limitsView.equals(Map.of("max", 5, "extra", 2)));

        // D. Defensive copy on receipt; getters preserve contract.
        var catalog = new Catalog(
                codesSource, rolesSource, limitsSource);
        codesSource.add("Z");
        rolesSource.remove("read");
        limitsSource.put("max", 8);

        check("catalog-list-defensive",
                catalog.codes().equals(List.of("X", "B", "C")));
        check("catalog-set-defensive",
                catalog.roles().contains("read")
                        && catalog.roles().size() == 3);
        check("catalog-map-defensive",
                catalog.limits().get("max") == 5);
        expect("catalog-getter-unmodifiable",
                UnsupportedOperationException.class,
                () -> catalog.codes().add("D"));

        // E. Shallow immutability: same element object mutated.
        var builder = new StringBuilder("v1");
        var builders = new ArrayList<StringBuilder>();
        builders.add(builder);
        var shallow = List.copyOf(builders);

        builder.append("-v2");
        check("shallow-element-shared",
                shallow.get(0).toString().equals("v1-v2"));

        // F. Map.copyOf does not deep-copy List values.
        var nested = new HashMap<String, List<String>>();
        var tags = new ArrayList<>(List.of("t1"));
        nested.put("tags", tags);

        var shallowOuter = Map.copyOf(nested);
        var stableInner = Map.copyOf(
                Map.of("tags", List.copyOf(tags)));

        tags.add("t2");
        check("nested-value-still-mutable",
                shallowOuter.get("tags")
                        .equals(List.of("t1", "t2")));
        check("nested-defensive-copy",
                stableInner.get("tags").equals(List.of("t1")));

        // G. Invalid input: null rejected by copyOf.
        var badList = new ArrayList<String>();
        badList.add(null);
        expect("null-list-copy-rejected",
                NullPointerException.class,
                () -> List.copyOf(badList));

        var badMap = new HashMap<String, String>();
        badMap.put("x", null);
        expect("null-map-copy-rejected",
                NullPointerException.class,
                () -> Map.copyOf(badMap));

        // H. Set.copyOf deduplicates equal elements.
        check("set-copy-deduplicates",
                Set.copyOf(List.of("a", "a", "b")).size() == 2);

        // I. Terminal Stream.collect produces separate result.
        var eventSource = new ArrayList<>(
                List.of("red", "blue"));
        var streamResult = eventSource.stream()
                .collect(Collectors.toUnmodifiableList());

        eventSource.set(0, "green");
        check("collector-independent",
                streamResult.equals(List.of("red", "blue")));
        expect("collector-unmodifiable",
                UnsupportedOperationException.class,
                () -> streamResult.add("pink"));

        System.out.println("ALL TESTS PASSED: " + tests);
    }
}
```

### 5.2. Compiling and Running

In the directory containing the file, run:

```bash
javac SnapshotIsolationLab.java
java SnapshotIsolationLab
```

`check` throws `AssertionError` immediately when a condition is false. `expect` verifies the **exact exception type** and also throws `AssertionError` if no exception occurs. Because Java's `assert` keyword is not used, you **do not need `-ea` enabled** to detect failed tests. The program terminates abnormally whenever a test fails.

### 5.3. Expected Stdout — 19 PASS Tests

```text
PASS list-snapshot-isolated
PASS list-view-tracks-source
PASS snapshot-rejects-add
PASS view-rejects-add
PASS set-snapshot-isolated
PASS map-snapshot-isolated
PASS map-view-tracks-source
PASS catalog-list-defensive
PASS catalog-set-defensive
PASS catalog-map-defensive
PASS catalog-getter-unmodifiable
PASS shallow-element-shared
PASS nested-value-still-mutable
PASS nested-defensive-copy
PASS null-list-copy-rejected
PASS null-map-copy-rejected
PASS set-copy-deduplicates
PASS collector-independent
PASS collector-unmodifiable
ALL TESTS PASSED: 19
```

These checks were run on a modern JDK. Output **does not print `HashMap` or `Set.copyOf` iteration order**, does not depend on object identity, and does not compare exception messages, so it tests **API contracts** rather than implementation details.

## 6. Analyzing Each Test Group in the Lab

### 6.1. List Group — Proving Two Separate Properties

Both `codesSnapshot` and `codesView` were created when `codesSource` was `[A,B]`. After `codesSource.set(0,"X")` and `add("C")`:

- `codesSnapshot` remains `[A,B]`.
- `codesView` is now `[X,B,C]` because it is a view over the source.
- Both reject `add("D")`.

The decisive check is verifying **contents after source mutation**. If a test only verifies that both throw `UnsupportedOperationException`, it fails to distinguish a snapshot from a view.

### 6.2. Set Group — Comparing by Membership, Not Order

`rolesSource` is a `LinkedHashSet` initially containing `read` and `write`, then `admin` is added after `Set.copyOf`. `rolesSnapshot.equals(Set.of("read","write"))` returns `true`.

Here the test **does not require** `iterator().next()` to return `read` or `write` first, because `Set.copyOf` iteration order is not guaranteed. A test like `assertEquals("[read, write]", snapshot.toString())` is fragile even when snapshot logic is right.

### 6.3. Map Group — Comparing Maps by Entries and Keys

`limitsSnapshot` captured `max=3`. After the source was changed to `max=5` and `extra=2` added:

- `limitsSnapshot.equals(Map.of("max",3))` stays true.
- `limitsView.equals(Map.of("max",5,"extra",2))` is true because the view reads through to the backing map.

`Map.equals` compares the set of key/value mappings without requiring a specific iteration order. It is therefore more accurate and maintainable than comparing `Map.toString()`.

### 6.4. Catalog Group — Testing Defensive Copying in the Constructor

`new Catalog(codesSource,rolesSource,limitsSource)` creates snapshots right inside the constructor. Then the test mutates **all three sources** from outside. Had `Catalog` stored raw mutable source references, the `catalog-*-defensive` checks would fail.

The `codes()` getter returns an unmodifiable list; `expect("catalog-getter-unmodifiable",...)` verifies callers cannot add a code through the getter.

This is a very useful test pattern for configuration classes, repository return values, or permission lists that callers must not interfere with.

### 6.5. Shallow-Element Group — Demonstrating a Practical Limitation

A `StringBuilder` can be modified while keeping the same identity. `List.copyOf` does not replace it with a `String` or a copy of `StringBuilder`. The `shallow-element-shared` test **intentionally confirms element changes remain visible**, preventing false claims that `copyOf` yields deeply immutable data.

### 6.6. Nested Map Group — Inner Values Must Also Be Copied to Stay Fixed

Both maps have static type `Map<String,List<String>>`:

- `shallowOuter = Map.copyOf(nested)`: the `List<String>` value is still the mutable `tags`.
- `stableInner = Map.copyOf(Map.of("tags", List.copyOf(tags)))`: the value was already turned into a list snapshot before copying the outer map.

After `tags.add("t2")`, the first map sees `[t1,t2]`; the second keeps `[t1]`. With immutable `String` elements, this copy depth suffices to stabilize the string values in the example. If the value list holds mutable beans, copy the beans themselves or convert them into immutable value objects.

### 6.7. Nulls, Duplicates, and Collectors Are Related Contracts

`List.copyOf` rejects null elements; `Map.copyOf` rejects null keys or values; `Set.copyOf` also rejects null. These are **input validation** test cases distinct from independence checks, yet belong in the suite so the API does not silently alter data.

`Set.copyOf(List.of("a","a","b"))` has two distinct members and throws no duplicate error. Do not use the input size `3` as the expected size for a Set snapshot.

`Collectors.toUnmodifiableList()` produces an unmodifiable list once the Stream finishes. Subsequent structural modifications to the source do not change the collected list. However, if the Stream passes through **mutable elements**, reference sharing just like `copyOf` still must be evaluated.

## 7. Regression Testing to Distinguish Right from Wrong Implementations

### 7.1. An Error-Prone Implementation

The snippet below illustrates a class holding **a view over the caller's mutable source**, instead of a snapshot:

```java
import java.util.Collections;
import java.util.List;

final class BuggyCatalog {
    private final List<String> codes;

    BuggyCatalog(List<String> supplied) {
        this.codes = Collections.unmodifiableList(supplied);
    }

    List<String> codes() {
        return codes;
    }
}
```

If the caller still holds `supplied`, they can invoke `supplied.add("INJECTED")`. `BuggyCatalog`'s getter will reflect that element, even though the getter disallows direct modification.

### 7.2. Fixed Version Matching the Snapshot Contract

```java
import java.util.List;

final class SafeCatalog {
    private final List<String> codes;

    SafeCatalog(List<String> supplied) {
        this.codes = List.copyOf(supplied);
    }

    List<String> codes() {
        return codes;
    }
}
```

These two classes are **illustrative code separate from the lab program** and should only be placed in Java files matching project naming/paths. Regression tests can run the same scenario:

```java
// Inside a method:
var mutable = new java.util.ArrayList<>(
        java.util.List.of("A"));

var unsafe = new BuggyCatalog(mutable);
var safe = new SafeCatalog(mutable);

mutable.add("B");

// unsafe.codes().size() == 2
// safe.codes().size() == 1
```

A single source mutation after the constructor immediately exposes the difference. If business logic **genuinely wants a live view**, `BuggyCatalog` is not necessarily wrong; the point is that the contract must state that results track the source. In this example, the stated goal is a snapshot, so a view is the wrong choice.

### 7.3. Mutation Testing on the Test Suite Itself

A way to self-check test quality is to **intentionally replace `List.copyOf` with `Collections.unmodifiableList`** in a temporary copy of the code under test. Tests on `add` will still pass, yet tests mutating `source.add`/`source.set` after creating the snapshot must fail. If all tests stay green, the suite has not yet verified the expected independence.

Do not perform mutation testing directly on the main branch or production data. Test on a reversible fixture/test branch purely to confirm tests catch the intended defect.

## 8. Expressing the Same Idea with JUnit in a Project

The program in section 5 runs standalone on the JDK. When a project **already has JUnit Jupiter** configured, the same contract can be written using `assertEquals` and `assertThrows`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class SnapshotContractTest {
    @Test
    void copyOfIsIndependentFromMutableSource() {
        var source = new ArrayList<>(
                List.of("A", "B"));
        var snapshot = List.copyOf(source);

        source.set(0, "X");
        source.add("C");

        assertEquals(List.of("A", "B"), snapshot);
        assertEquals(List.of("X", "B", "C"), source);
        assertThrows(UnsupportedOperationException.class,
                () -> snapshot.add("D"));
    }

    @Test
    void unmodifiableViewStillTracksSource() {
        var source = new ArrayList<>(List.of("A"));
        var view = Collections.unmodifiableList(source);

        source.add("B");

        assertEquals(List.of("A", "B"), view);
        assertThrows(UnsupportedOperationException.class,
                () -> view.add("C"));
    }
}
```

This is a **JUnit test class** depending on JUnit Jupiter provided by the project's build system; it cannot be run with `javac SnapshotContractTest.java` on a bare JDK without configuring dependencies and a test runner. Do not confuse this test framework example with the standalone program in section 5.

### Principles for Using Assertions

- Use `assertEquals` for ordered Lists; use `assertEquals` on Sets/Maps or check `contains/size/get` for types without guaranteed iteration order.
- Use `assertThrows(UnsupportedOperationException.class, ...)` to confirm mutations are blocked; still include a test modifying the source after copying.
- Use `assertNotEquals` when there is a concrete reason; avoid assertions that merely check neither source nor result is `null`.
- **Do not use `assertNotSame(source,snapshot)` as proof of independence.** `copyOf` is permitted to reuse a suitable instance when the source is already unmodifiable; object identity is not a contract of value-based collections.
- Do not assert exact exception message strings; messages can differ across JDK versions even when the exception type is right.

## 9. Pitfalls Leading to False Conclusions

### 9.1. Source Never Modified: False Positive

Checking `copy.equals(source)` right after creation does not prove the result is independent. Any view will equal the source initially.

**Tests need concrete action:** add, remove, or replace elements/entries in the source **after** copying and compare the snapshot against initial values.

### 9.2. Source No Longer Retained: Missing Evidence

If a factory creates `List.copyOf` from a local List and discards the source reference, it may look hard to simulate caller aliasing. In unit tests, deliberately create a mutable source on the caller side, pass it to the constructor, and keep the reference to mutate afterward. This reproduces aliasing risks.

### 9.3. Comparing Two Objects by Identity

The Javadocs for `List.of/copyOf`, `Set.of/copyOf`, and `Map.of/copyOf` note value-based instances and possible reuse. Whether `source == result` or `source != result` is **not** a valid criterion for declaring independence. Compare **state and behavior** after mutating the source.

### 9.4. Asserting Unguaranteed Ordering

`Set.copyOf` and `Map.copyOf` do not guarantee iteration order. Tests like `result.toString().equals(...)` or `result.iterator().next()` may fail on another JDK even when all members are right.

Use instead:
- `set.equals(Set.of("A","B"))` or `set.size()==2 && set.contains("A")`.
- `map.equals(Map.of("A",1,"B",2))` or `map.get("A")==1` and `containsKey("B")`.
- Only test order when the contract **genuinely guarantees** order, such as `List` or a structure with an explicit ordering contract.

### 9.5. Confusing Snapshot with Deep Copy

If values/elements are mutable, tests modifying only the **outer** list/map may pass while internal state still changes. A test suite should test at least one business-relevant nested case: `List<MutableItem>`, `Map<String,List<String>>`, or `Map<Id,MutableRecord>`.

For Map keys or Set members, if `equals/hashCode` depends on mutable fields that change, mutating after insertion can make lookups behave inconsistently. Avoid such key types; use value objects with stable equality or convert to immutable keys.

### 9.6. Nulls and Duplicates Causing Tests to Fail for Other Reasons

`List/Set/Map.copyOf` reject null. With inputs containing null, an exception occurs **before** you verify the effect of source edits. Separate **input validation** test cases from **snapshot independence** test cases.

`Set.copyOf` automatically deduplicates. Resulting `size` can be smaller than source size **even before** mutation. Do not attribute that initial difference to a snapshot bug; account for Set semantics.

### 9.7. Concurrency: Do Not Write Flaky Race Tests

If a source collection is mutated **while** `copyOf` is iterating, `copyOf` provides no built-in transaction or lock to ensure an atomic snapshot. A multi-threaded test running “randomly” can pass or fail depending on scheduling.

To test snapshot independence per contract, **prepare the source in a stable state, copy it, and then mutate the source**. For concurrency, design and test the synchronization/publication mechanism separately—e.g., writer builds a private copy → publishes via `AtomicReference` or `volatile` under a suitable model. Do not treat `List.copyOf` as a substitute for thread synchronization.

## 10. Testing Independence in Multi-Version Data APIs

A system may update configuration multiple times. Check both snapshots:

```java
// Inside a method:
var working = new java.util.HashMap<String, Integer>();
working.put("timeoutMs", 500);

var v1 = java.util.Map.copyOf(working);
working.put("timeoutMs", 1000);
var v2 = java.util.Map.copyOf(working);

if (v1.get("timeoutMs") != 500) {
    throw new AssertionError("v1 changed");
}
if (v2.get("timeoutMs") != 1000) {
    throw new AssertionError("v2 wrong");
}
```

This checks that `v1` retains the initial value while `v2` reflects the state at its creation time. `Map.copyOf` itself does not keep history or attach version numbers; naming `v1/v2` and managing lifecycles belong to the application.

When storing snapshots inside a service, good tests also verify that:
1. A new version is published **only after full validation**.
2. A request grabs one snapshot reference at the start of an operation and uses it consistently, rather than reading individual keys across multiple fetches that could hit different versions.
3. If loading a new config fails, the active snapshot is not replaced by a half-built map.

These are system requirements **built around** `Map.copyOf`, not automatic guarantees from the copy method.

## 11. Practice Exercises with Solutions

### Exercise 1 — Proving List Independence

```java
var source = new java.util.ArrayList<>(java.util.List.of("A"));
var result = java.util.List.copyOf(source);
source.add("B");
```

**Question:** What does `result` still contain? Which assertions are needed?

**Answer:** `result.equals(List.of("A"))` must be true. Also add `source.equals(List.of("A","B"))` to verify the source mutation took place. Checking `result.size()==1` helps too, yet comparing full values catches more bugs.

### Exercise 2 — Weak Test

A unit test writes only:

```java
var view = java.util.Collections.unmodifiableList(source);
assertThrows(UnsupportedOperationException.class,
        () -> view.add("C"));
```

**Question:** Does this prove `view` is independent from `source`?

**Answer:** No. The test only shows `view` rejects mutations through the returned reference. You must mutate `source` **after** creating the result and verify the snapshot retains old contents; with `unmodifiableList`, `view` will see that change.

### Exercise 3 — Using Proper Set Assertions

```java
var source = new java.util.LinkedHashSet<>(
        java.util.List.of("A", "B"));
var snapshot = java.util.Set.copyOf(source);
source.add("C");
```

**Answer:** `snapshot.equals(Set.of("A","B"))` is true; `snapshot.contains("C")` is false. Do not require `snapshot.toString()` to have order `[A,B]`. If `source` already had duplicates, remember Set retains only distinct values.

### Exercise 4 — Mutated Map Entry

```java
var source = new java.util.HashMap<String, Integer>();
source.put("limit", 5);
var snapshot = java.util.Map.copyOf(source);
source.put("limit", 9);
```

**Answer:** `snapshot.get("limit")==5`, while `source.get("limit")==9`. You can also check `snapshot.size()==1`. Do not depend on Map print order.

### Exercise 5 — Testing Defensive Copying in Constructor

A service receives `List<String> ids` from callers and stores it. How should it be tested?

**Answer:** Pass a mutable `ArrayList`, instantiate the service, mutate the caller's `ArrayList`, and read the getter again. If the contract requires a snapshot, the getter must retain the pre-mutation IDs. Add a test calling `getter.add(...)` expecting `UnsupportedOperationException`; the two tests verify two distinct properties.

### Exercise 6 — Deep-Copy Assumption Bug

```java
var item = new StringBuilder("old");
var snapshot = java.util.List.copyOf(
        java.util.List.of(item));
item.append("-new");
```

**Answer:** `snapshot.get(0).toString()` is `"old-new"`. `copyOf` retains element references. To snapshot the string content, convert the item to `String` first: `List.copyOf(List.of(item.toString()))`.

### Exercise 7 — Map Containing a Mutable List

```java
var tags = new java.util.ArrayList<>(
        java.util.List.of("A"));
var source = java.util.Map.of("tags", tags);
var copy = java.util.Map.copyOf(source);
tags.add("B");
```

**Answer:** `copy.get("tags")` sees `[A,B]` because the `tags` value is still a shared mutable `List`. To snapshot nested collections, copy `List.copyOf(tags)` **before** adding `B`, then publish the outer map. Elements inside the list must also be immutable values if deep immutability is required.

### Exercise 8 — Copying an Already-Unmodifiable Result

Why should you not test:

```java
var original = java.util.List.of("A", "B");
var copied = java.util.List.copyOf(original);
if (copied == original) {
    throw new AssertionError("Copy did not allocate!");
}
```

**Answer:** There is no requirement for `copyOf` to always allocate a new instance; it may reuse a suitable unmodifiable list. The contract is unmodifiability and not reflecting source structural changes, **not** distinct identity. That test also wrongly uses `==` as its criterion.

### Exercise 9 — Race Condition

One thread executes `Map.copyOf(sharedHashMap)` while another repeatedly calls `put`. Can you conclude the snapshot is atomic because tests usually pass?

**Answer:** No. `HashMap` is not designed for unsynchronized concurrent writes and `copyOf` does not lock the source. Control how data is built/copied and published using appropriate synchronization/ownership. For snapshot unit tests, copy from a stable source first.

### Exercise 10 — Designing a Regression Test for a Library

A refactor replaces `List.copyOf(input)` in a constructor with `Collections.unmodifiableList(input)`. Which test must fail to catch the bug?

**Answer:** A test that **mutates the source after construction** and asserts the getter still holds creation-time state. Testing only that the getter rejects edits will not catch the change, because both implementations reject `add`.

## 12. Testing Checklist in Code Reviews

- [ ] Confirmed whether the result is a snapshot or live view per **API contract**; do not infer merely from the word “read-only.”
- [ ] Created **mutable** source data with **at least two distinct elements/entries** during setup.
- [ ] Created the result first, then **actually** called `add/set/remove/put` on the source.
- [ ] Compared result values against **the known state at snapshot time**.
- [ ] Verified the source actually changed, avoiding false-green tests.
- [ ] Tested that mutating the result throws `UnsupportedOperationException`, separately from independence tests.
- [ ] For `Set/Map`, compared members/entries instead of display strings or iteration order.
- [ ] Did not use `==`/`assertNotSame` as proof that `copyOf` allocated a new object.
- [ ] Verified defensive copying in constructors and getters at module boundaries.
- [ ] Tested at least one mutable value/element case to avoid deep-copy misconceptions.
- [ ] Tested nested collections if the domain contains inner `List`/`Map` structures.
- [ ] Tested nulls and duplicates as **separate input-validation cases**, not mixed into independence checks.
- [ ] Did not assume consistency when the source is modified concurrently during copying.
- [ ] `SnapshotIsolationLab.java` compiles, runs, prints **19 PASS lines**, and the correct summary line.
- [ ] Tests verify **public contracts**, without locking onto JDK implementation details or exception messages.

## 13. Conclusion

**To prove a result is independent from its source, you must mutate the source *after creating the result* and verify the result retains its initial state.** Tests checking only that a collection rejects `add/put` are insufficient, because an **unmodifiable live view** also blocks edits through the view yet reflects changes from the backing collection.

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` (Java 10) are solid tools for publishing **collection-structure** snapshots. To protect entire business state, ensure elements/keys/values are sufficiently immutable, make defensive copies at nested layers, and apply concurrency-safe policies when data is shared across threads. These testing rules remain useful in modern Java.

## Official References

- [Oracle Java SE 25 API — List.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): snapshot in source order, rejects null, disallows edits.
- [Oracle Java SE 25 API — Set.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): membership snapshot, deduplicates, unguaranteed iteration order.
- [Oracle Java SE 25 API — Map.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): entry snapshot, rejects null keys/values, unguaranteed iteration order.
- [Oracle Java SE 25 API — Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): unmodifiable view reading through to backing list.
- [Oracle Java SE 25 API — Collection: View Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): distinguishing unmodifiable views from collections managing their own state.
- [Oracle Java SE 25 API — Collectors.toUnmodifiableList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList()): Java 10 collector producing unmodifiable results from Streams.
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): guidance on choosing `copyOf` vs. views.
