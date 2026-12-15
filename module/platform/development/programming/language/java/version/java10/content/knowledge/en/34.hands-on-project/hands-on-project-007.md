# Testing Mutable Elements Inside Read-Only Collections

## 1. Goal of This Hands-on Lesson

A common and dangerous misconception when using Java Collections is assuming that **if a list forbids `add`, `remove`, or `set`**, all data inside it is also immutable.

Example:

~~~java
class Box {
    int count;
    Box(int count) { this.count = count; }
}

Box box = new Box(1);
List<Box> readOnly = List.of(box);

// readOnly.add(new Box(2)); // UnsupportedOperationException
readOnly.get(0).count = 9;    // Valid
System.out.println(readOnly.get(0).count); // 9
~~~

Here the collection container **forbids structural modification**, yet the element `box` is a **mutable** object. Reading back through the collection still reveals the new value. This **does not contradict** the contract of `List.of` or `List.copyOf`.

This topic belongs to the Java 10 **"Hands-on Project"** group: **"Testing Mutable Elements Inside Read-Only Collections."** The lesson integrates features that remain applicable today:

- `List.of`, `Set.of`, `Map.of` — unmodifiable collection factories from **Java 9**.
- `List.copyOf`, `Set.copyOf`, `Map.copyOf`, and `Collectors.toUnmodifiableList` — unmodifiable snapshot/collector mechanisms from **Java 10**.
- `Collections.unmodifiableList`, `unmodifiableSet`, `unmodifiableMap` — unmodifiable **views** over a backing collection/map.
- `Stream.toList()` — from **Java 16**, returning an unmodifiable list; useful in modern Java 17/21/25.
- Patterns for **defensive copying**, **immutable value objects**, protecting nested collections, and API encapsulation.

**Thesis to prove in code:** *An unmodifiable collection* is not the same as *unmodifiable objects referenced by the collection*. An unmodifiable collection is not a deep copy of an entire object graph.

### Expected Outcomes

After this lesson, you can:

1. Distinguish a **read-only view**, an **unmodifiable snapshot**, and **deep/effective immutability**.
2. Write tests proving structural mutators throw `UnsupportedOperationException`.
3. Write tests proving mutable elements can still be modified through references obtained from the collection.
4. Understand **aliasing**: source, snapshot, factory, and collector can all point to **the same object**.
5. Distinguish `List.copyOf` not reflecting **source membership changes** from still observing **internal object state mutations**.
6. See that `Collections.unmodifiableList(source)` is a **live read-through view**, whereas `List.copyOf(source)` captures a membership snapshot.
7. Test the same behavior for **`Map.copyOf` with mutable values** and **`Set.copyOf` with mutable elements**.
8. Build proper nested copies: **copying only the outer list is insufficient** if inner lists are mutable.
9. Know when to convert mutable entities into **immutable DTO/record snapshots**.
10. Distinguish `UnsupportedOperationException` from `NullPointerException` in factories.
11. Avoid relying on identity, iteration order, or concrete implementation types not guaranteed by Javadoc.
12. Understand why an unmodifiable collection **does not automatically guarantee thread safety**.
13. Write clear, deterministic tests with real assertions, rather than printing numbers and guessing.
14. Run a complete Java 17+ program and verify actual stdout.
15. Write dedicated tests for public collection-returning APIs to avoid leaking internal state mutation.

## 2. Three Layers to Distinguish: Container Shell, Elements, and Nested State

Consider three independent questions:

**A. Can the list of references be modified?** For example, adding/removing an element or replacing the entry at index 0.

**B. Can the state of a referenced object be modified?** For example, `user.setName("new")` or `order.setTotal(...)`.

**C. Can state nested inside an object or nested collection be modified?** For example, `user.getRoles().add("ADMIN")` or `order.getLines().get(0).setQuantity(99)`.

If you only block A while leaving B or C open, the overall data cannot be called immutable.

| Concept | Blocks outer structural edits | Blocks mutable element edits | Can reflect source edits |
| --- | --- | --- | --- |
| `Collections.unmodifiableList(source)` | **Yes** — via view | **No** | **Yes**, it is a live view. |
| `List.copyOf(source)` | **Yes** | **No** | Does not reflect source membership changes; **still sees edits to shared objects**. |
| `List.of(mutableObject)` | **Yes** | **No** | No backing source collection, yet elements can still be mutated via aliases. |
| `source.stream().collect(toUnmodifiableList())` | **Yes** | **No** | Does not track source membership, yet retains object references. |
| `source.stream().toList()` | **Yes** (Java 16+) | **No** | Does not track source membership, yet retains element references. |
| `List.copyOf(sourceOfImmutableValues)` | **Yes** | If values are truly immutable, no mutable state exists. | An **effectively immutable snapshot** if no other mutable paths exist. |

Per Oracle Javadoc for **`Collection`** and **`List`**, **unmodifiable does not mean immutable** when elements are mutable. Two unmodifiable lists can even change their `equals` or `hashCode` results after a contained object is mutated.

### 2.1. "Read-Only" Is a Constraint on an Interface, Not Object Locking

If an API returns:

~~~java
List<MutableOrder> orders = service.getOrders();
~~~

and the collection is unmodifiable, clients cannot call `orders.add(...)`. Yet a client can still call:

~~~java
orders.get(0).setStatus("CANCELLED");
~~~

if `MutableOrder` exposes setters. This is **mutation via a reference to the element**, not mutating the list. If this represents internal business state, an unmodifiable wrapper is **insufficient as an encapsulation/security boundary**.

### 2.2. Aliasing: Multiple Containers, One Element

~~~text
MutableBox box(count=1)
            ^
            |
   +--------+----------+--------------+
   |                   |              |
source ArrayList    List.copyOf     List.of
   |                   |              |
   +-------------------+--------------+
       all hold a reference to box
~~~

When one alias calls `box.setCount(7)`, every list pointing to `box` reads `count=7`. There is no guarantee that `List.copyOf` invokes `clone`, a copy constructor, or Java serialization on each element.

**Do not test deep copying merely by checking that collections have the same `size()`.** To detect aliasing, mutate **element state** and observe the effect.

## 3. Distinguishing `Collections.unmodifiableList` and `List.copyOf`

These two APIs are frequently confused.

### 3.1. `Collections.unmodifiableList` Is a Live View

~~~java
var source = new java.util.ArrayList<String>();
source.add("A");

var view = java.util.Collections.unmodifiableList(source);

source.add("B");
System.out.println(view.size()); // 2
~~~

`view` **forbids** calling `view.add("C")`. Yet `source` remains mutable, and queries on `view` **read through** to `source`; when `"B"` is added to `source`, `view` now has two elements.

Javadoc explicitly states that mutator attempts through the view—including via its iterator—must be rejected. Still, the source can change if a reference to it remains held.

**Key test point:** `Collections.unmodifiableList` is not an **independent membership snapshot**. If the caller retains the mutable source, a view cannot serve as a fixed state record.

### 3.2. `List.copyOf` Captures a Membership Snapshot

~~~java
var source = new java.util.ArrayList<String>();
source.add("A");

var copy = java.util.List.copyOf(source);
source.add("B");

System.out.println(source.size()); // 2
System.out.println(copy.size());   // 1
~~~

Per the **Java 10+** API, `List.copyOf` returns an unmodifiable list holding the source's elements in iteration order. If the source later adds, removes, or replaces **member references**, the returned list does not reflect those changes.

However, internal mutable objects are still shared:

~~~java
var box = new MutableBox("A", 1);
var source = new java.util.ArrayList<MutableBox>();
source.add(box);

var copy = java.util.List.copyOf(source);
box.setCount(7);
System.out.println(copy.get(0).count()); // 7
~~~

**This snippet assumes a `MutableBox` class exists** and is not a standalone file. Section 7 provides the complete program.

### 3.3. `copyOf` May Reuse an Existing Unmodifiable List

Oracle Javadoc notes that when the input is already an unmodifiable list, `List.copyOf` **will generally not make another copy**. Collections from `List.of`/`List.copyOf` are also described as **value-based**; code should not rely on `==`, identity hash codes, or synchronization on the returned list.

**Do not test:**

~~~java
List<String> a = List.of("A");
List<String> b = List.copyOf(a);
// assert a != b; // WRONG: creating a distinct instance is not guaranteed
// assert a == b; // ALSO WRONG: reuse is not guaranteed
~~~

This is a **counterexample snippet**, not a test meant to pass. Test **values and behavioral contracts**, not the identity of the collection object itself.

**Critical distinction:** Comparing `copy.get(0) == box` in the lab is valid because it asks **whether the mutable element reference is shared**. That is completely different from comparing `copy == source` to infer collection implementation behavior.

## 4. Currently Applicable Factories and Collectors

| API | Since Java | Resulting collection | Deep-copies elements automatically? |
| --- | --- | --- | --- |
| `List.of(elements...)` | 9 | Unmodifiable `List` | No. |
| `Set.of(elements...)` | 9 | Unmodifiable `Set` | No. |
| `Map.of(key,value,...)` | 9 | Unmodifiable `Map` | No. |
| `List.copyOf(collection)` | 10 | Unmodifiable `List` membership snapshot | No. |
| `Set.copyOf(collection)` | 10 | Unmodifiable `Set` membership snapshot | No. |
| `Map.copyOf(map)` | 10 | Unmodifiable `Map` entries snapshot | No, keys/values remain objects. |
| `Collectors.toUnmodifiableList()` | 10 | Unmodifiable `List` | No. |
| `Collectors.toUnmodifiableSet()` | 10 | Unmodifiable `Set` | No. |
| `Collectors.toUnmodifiableMap(...)` | 10 | Unmodifiable `Map` | No. |
| `Stream.toList()` | 16 | Unmodifiable `List` | No. |
| `Collections.unmodifiableList(source)` | Long-standing | Unmodifiable **view** over `source` | No. |

**Update note:** `Stream.toList()` is concise and widely used on Java 17+, but **did not exist in Java 10**. When targeting a Java 10 runtime, use `Collectors.toUnmodifiableList()` or `List.copyOf(...)` appropriately.

### 4.1. `Collectors.toList()` Does Not Guarantee Modifiability

~~~java
var list = stream.collect(java.util.stream.Collectors.toList());
~~~

The Javadoc for `Collectors.toList()` **makes no guarantees** on concrete class, mutability, thread safety, or serializability of the returned list. Do not rely on it as an API contract guaranteeing `add` is supported.

When a mutable `ArrayList` is genuinely required:

~~~java
var list = stream.collect(
        java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));
~~~

This is an **illustrative snippet** assuming a compatible `stream`. When you want an unmodifiable collection with specific null and ordering rules, use a factory/collector with an explicit contract.

### 4.2. `Arrays.asList` Is Fixed-Size, Not Unmodifiable

~~~java
var list = java.util.Arrays.asList("A", "B");
list.set(0, "X"); // Valid
// list.add("C"); // UnsupportedOperationException
~~~

`Arrays.asList` returns a fixed-size list backed by the array: resizing is forbidden, yet **`set`** is allowed to replace existing elements. Calling this an "immutable list" is inaccurate.

**Proper testing:** test `add`, `set`, and mutating the backing array separately. "Cannot `add`" is **insufficient** to conclude "cannot modify."

## 5. Test Suite Design: Structure and State Must Be Tested Separately

| Test case | Action | Expected |
| --- | --- | --- |
| T01 — reference aliasing | Build `List.copyOf(source)` holding `MutableBox`, compare `copy.get(0)==box` | `true`. |
| T02 — live view | Add element to `source` after creating `Collections.unmodifiableList` | `view.size` increases. |
| T03 — snapshot | Add element to `source` after `List.copyOf` | `copy.size` stays unchanged. |
| T04 — factory | Create `List.of(box)` then mutate `box` via alias | Value seen via factory list changes. |
| T05 — collector | Create `toUnmodifiableList` then mutate `box` | Value seen via collector list changes. |
| T06 — Stream | Create `Stream.toList()` then mutate `box` | Value seen in list changes. |
| T07 — mutate via collection | `copy.get(0).setCount(9)` | Source observes the new object state. |
| T08 — block `add` | `copy.add(...)` | `UnsupportedOperationException`. |
| T09 — block `set` | `view.set(0,...)` | `UnsupportedOperationException`. |
| T10 — block `clear`/`remove` | `factory.clear()`, `collected.remove(0)` | `UnsupportedOperationException`. |
| T11 — new mutable container | `new ArrayList<>(copy)` then `add` | New container is mutable; elements remain shared. |
| T12 — Map snapshot | `Map.copyOf(sourceMap)`, then put mapping into source | Copy map size unchanged. |
| T13 — mutable Map value | Mutate existing value object | Value in copy reflects change. |
| T14 — Map entry | `entry.setValue(...)` on `Map.copyOf` | `UnsupportedOperationException`. |
| T15 — Set element | `Set.copyOf(Set.of(box))` | Retains element reference, blocks `set.add`. |
| T16 — nested shallow | `List.copyOf(List.of(mutableInner))`, mutate inner | Inner list inside outer changes. |
| T17 — nested copied | `List.copyOf(List.of(List.copyOf(inner)))` | Inner snapshot retains old size. |
| T18 — immutable value DTO | Create `record FrozenBox(String,int)` from mutable box, then mutate box | Record snapshot keeps old value. |
| T19 — null input | `List.copyOf(listContainingNull)` | `NullPointerException`. |
| T20 — nullable wrapper | `Collections.unmodifiableList(listContainingNull)` | Can read the `null` element. |

Do not lump all failures into a single catch block and mark PASS. Each test must verify the exact exception class and post-action state.

### 5.1. Attempting Element Replacement, Addition, and Mutating the **Object Itself**

These three operations are not equivalent:

~~~java
List<MutableBox> copy = List.copyOf(source);

copy.add(new MutableBox("X", 1));     // Structural change -> UOE
copy.set(0, new MutableBox("Y", 1));   // Element replacement -> UOE
copy.get(0).setCount(99);             // Mutable element edit -> allowed
~~~

This snippet **assumes `source` already exists** and is not a standalone file. The first two calls fail and, if run sequentially without catching, would halt at `add`. In the full test, each call is checked via an `expectUoe` helper.

### 5.2. Tests Should Observe Aliasing in Both Directions

- **Mutate source:** `box.setCount(7)` → `copy.get(0).count()==7`.
- **Mutate via element fetched from copy:** `copy.get(0).setCount(9)` → `source.get(0).count()==9`.

If both hold, what you have is a **shared mutable element**—neither a deep copy nor a `set`-permitting collection.

## 6. Test Dataset

We use a simple mutable object:

~~~java
static final class MutableBox {
    private final String label;
    private int count;

    MutableBox(String label, int count) {
        this.label = label;
        this.count = count;
    }

    String label() { return label; }
    int count() { return count; }
    void setCount(int count) { this.count = count; }
}
~~~

**`label` holds a final reference** to a `String` (`String` is immutable), while `count` changes through a setter. We deliberately do not override `equals`/`hashCode`, so the `Set.copyOf` experiment checks reference sharing without running into mutable-hash-key issues.

We also use:

~~~java
record FrozenBox(String label, int count) {}
~~~

In this lab, `FrozenBox` is a snapshot of a `String` and a primitive `int`. Since `String` is immutable and `int` is a value, this record **is unaffected by later edits to the original `MutableBox`**.

**Do not overgeneralize** that every Java `record` is deeply immutable. A record holding a mutable `List<String>` or `MutableBox` can still expose mutable references unless defensively copied.

## 7. Complete Java 17+ Program with Assertions

Create **`ReadOnlyElementMutationLab.java`**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class ReadOnlyElementMutationLab {
    static final class MutableBox {
        private final String label;
        private int count;

        MutableBox(String label, int count) {
            this.label = label;
            this.count = count;
        }

        String label() { return label; }
        int count() { return count; }
        void setCount(int count) { this.count = count; }
    }

    record FrozenBox(String label, int count) {}

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void expectUoe(String label, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError(
                    label + " must reject structural change");
        } catch (UnsupportedOperationException expected) {
            System.out.println(label + "=UOE");
        }
    }

    static void expectNpe(String label, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError(
                    label + " must reject null");
        } catch (NullPointerException expected) {
            System.out.println(label + "=NPE");
        }
    }

    public static void main(String[] args) {
        MutableBox box = new MutableBox("A", 1);
        List<MutableBox> source = new ArrayList<>();
        source.add(box);

        List<MutableBox> liveView =
                Collections.unmodifiableList(source);
        List<MutableBox> snapshot = List.copyOf(source);
        List<MutableBox> factory = List.of(box);
        List<MutableBox> collected =
                source.stream()
                      .collect(Collectors.toUnmodifiableList());
        List<MutableBox> streamList =
                source.stream().toList();

        boolean shared = snapshot.get(0) == box
                && liveView.get(0) == box
                && collected.get(0) == box
                && factory.get(0) == box
                && streamList.get(0) == box;
        check(shared,
                "All lists must refer to the same element");
        System.out.println("sharedElementReference=" + shared);

        source.add(new MutableBox("B", 2));
        check(liveView.size() == 2
                && snapshot.size() == 1
                && factory.size() == 1
                && collected.size() == 1
                && streamList.size() == 1,
                "Structural sizes");
        System.out.println(
                "sizesAfterSourceAdd=view:" + liveView.size()
                + ",copy:" + snapshot.size()
                + ",factory:" + factory.size()
                + ",collector:" + collected.size()
                + ",stream:" + streamList.size());

        box.setCount(7);
        check(snapshot.get(0).count() == 7
                && liveView.get(0).count() == 7
                && collected.get(0).count() == 7
                && factory.get(0).count() == 7
                && streamList.get(0).count() == 7,
                "Mutable element aliasing");
        System.out.println(
                "countsAfterElementEdit=view:"
                + liveView.get(0).count()
                + ",copy:" + snapshot.get(0).count()
                + ",factory:" + factory.get(0).count()
                + ",collector:" + collected.get(0).count()
                + ",stream:" + streamList.get(0).count());

        snapshot.get(0).setCount(9);
        check(source.get(0).count() == 9,
                "Reverse aliasing");
        System.out.println("sourceCountAfterEditViaCopy="
                + source.get(0).count());

        expectUoe("copy.add", () ->
                snapshot.add(new MutableBox("C", 3)));
        expectUoe("view.set", () ->
                liveView.set(0, new MutableBox("Z", 3)));
        expectUoe("factory.clear", factory::clear);
        expectUoe("collector.remove", () ->
                collected.remove(0));
        expectUoe("stream.add", () ->
                streamList.add(box));

        List<MutableBox> mutableContainer =
                new ArrayList<>(snapshot);
        mutableContainer.add(new MutableBox("C", 3));
        check(mutableContainer.size() == 2
                && snapshot.size() == 1,
                "Container copy must be independently modifiable");
        System.out.println("mutableContainerSize="
                + mutableContainer.size());

        Map<String, MutableBox> mapSource =
                new LinkedHashMap<>();
        mapSource.put("first", box);
        Map<String, MutableBox> mapSnapshot =
                Map.copyOf(mapSource);
        mapSource.put("second", new MutableBox("D", 4));

        check(mapSnapshot.size() == 1
                && mapSnapshot.get("first") == box,
                "Map snapshot must hold same value reference");
        System.out.println("mapSnapshotSize="
                + mapSnapshot.size());

        box.setCount(11);
        check(mapSnapshot.get("first").count() == 11,
                "Map value mutability");
        System.out.println("mapValueAfterEdit="
                + mapSnapshot.get("first").count());

        expectUoe("map.put", () ->
                mapSnapshot.put("new", box));
        expectUoe("map.entry.setValue", () ->
                mapSnapshot.entrySet().iterator().next()
                        .setValue(new MutableBox("X", 0)));

        Set<MutableBox> setSnapshot =
                Set.copyOf(Set.of(box));
        check(setSnapshot.iterator().next() == box,
                "Set copy must preserve element reference");
        System.out.println("setSharedElementReference="
                + (setSnapshot.iterator().next() == box));
        expectUoe("set.add", () ->
                setSnapshot.add(new MutableBox("Y", 0)));

        List<String> inner =
                new ArrayList<>(List.of("x"));
        List<List<String>> shallowOuter =
                List.copyOf(List.of(inner));
        List<List<String>> deepOuter =
                List.copyOf(List.of(List.copyOf(inner)));

        inner.add("y");
        check(shallowOuter.get(0).size() == 2
                && deepOuter.get(0).size() == 1,
                "Nested collections need nested copies");
        System.out.println(
                "nestedSizes=shallow:"
                + shallowOuter.get(0).size()
                + ",deep:" + deepOuter.get(0).size());
        expectUoe("deep.inner.add", () ->
                deepOuter.get(0).add("z"));

        MutableBox mutable =
                new MutableBox("frozen", 3);
        List<FrozenBox> frozen = List.of(
                new FrozenBox(mutable.label(),
                              mutable.count()));
        mutable.setCount(50);
        check(frozen.get(0).count() == 3,
                "Immutable value snapshot must not change");
        System.out.println(
                "frozenCountAfterOriginalEdit="
                + frozen.get(0).count());

        List<String> allowsNull =
                Collections.unmodifiableList(
                        new ArrayList<>(
                                Arrays.asList("A", null)));
        check(allowsNull.size() == 2
                && allowsNull.get(1) == null,
                "Unmodifiable wrapper may contain null");
        System.out.println(
                "wrapperAllowsNull="
                + (allowsNull.get(1) == null));

        expectNpe("copyOf.null", () ->
                List.copyOf(Arrays.asList("A", null)));
        expectNpe("of.null", () ->
                List.of("A", null));
        expectNpe("collector.null", () ->
                Arrays.asList("A", (String) null)
                        .stream()
                        .collect(
                                Collectors.toUnmodifiableList()));
        expectNpe("mapCopy.nullValue", () ->
                Map.copyOf(
                        Collections.singletonMap(
                                "k", null)));

        System.out.println("RESULT=PASS");
    }
}
~~~

### 7.1. Compile and Run

~~~bash
javac -encoding UTF-8 --release 17 ReadOnlyElementMutationLab.java
java ReadOnlyElementMutationLab
~~~

**No dependencies outside the JDK are needed.** The program uses `record` and `Stream.toList()`, so choose **Java 17+**. The APIs mentioned from Java 9/10 remain present in modern Java.

### 7.2. Verified Stdout on OpenJDK 24.0.2

~~~text
sharedElementReference=true
sizesAfterSourceAdd=view:2,copy:1,factory:1,collector:1,stream:1
countsAfterElementEdit=view:7,copy:7,factory:7,collector:7,stream:7
sourceCountAfterEditViaCopy=9
copy.add=UOE
view.set=UOE
factory.clear=UOE
collector.remove=UOE
stream.add=UOE
mutableContainerSize=2
mapSnapshotSize=1
mapValueAfterEdit=11
map.put=UOE
map.entry.setValue=UOE
setSharedElementReference=true
set.add=UOE
nestedSizes=shallow:2,deep:1
deep.inner.add=UOE
frozenCountAfterOriginalEdit=3
wrapperAllowsNull=true
copyOf.null=NPE
of.null=NPE
collector.null=NPE
mapCopy.nullValue=NPE
RESULT=PASS
~~~

**Actual verification:** `javac --release 17` succeeded on JDK 24.0.2; running `java ReadOnlyElementMutationLab` produced the exact stdout above and **exit code 0**. If any assertion fails or a collection accepts a structural change contrary to expectation, the code throws `AssertionError` and never prints `RESULT=PASS`.

### 7.3. Reading the Output According to Principle

- `sharedElementReference=true`: source, view, copy, factory, collector, and stream result all reference the same initial `MutableBox`.
- `sizesAfterSourceAdd=view:2,...copy:1`: the view reads through to `source`, while snapshots keep the membership before `source` added `B`.
- `countsAfterElementEdit=...:7`: all lists see the new `count` **because they hold the same `box`**.
- `sourceCountAfterEditViaCopy=9`: a caller can fetch `box` from an unmodifiable list and invoke its setter; `source` observes that edit too.
- Lines ending in `=UOE`: structural mutations on the **collection/container** are rejected.
- `mutableContainerSize=2`: `new ArrayList<>(snapshot)` is a separate container allowing element additions, while **existing element references remain shared**.
- `mapSnapshotSize=1`: modifying entries in the source map does not add entries to the copy map.
- `mapValueAfterEdit=11`: mutating a mutable object referenced as a value in the copy map still takes effect.
- `map.entry.setValue=UOE`: you cannot bypass an unmodifiable map by mutating an entry obtained from `entrySet()`.
- `setSharedElementReference=true`: `Set.copyOf` preserves element references without cloning objects.
- `nestedSizes=shallow:2,deep:1`: copying only the outer list does not freeze a mutable inner list.
- `frozenCountAfterOriginalEdit=3`: the immutable value snapshot captured `3` before the mutable source changed to `50`.
- `wrapperAllowsNull=true`: an unmodifiable wrapper can hold `null` if the source contains `null`.
- Lines ending in `=NPE`: the tested factories/collectors reject `null`, **distinct from the `UOE` of structural mutators**.

## 8. Why Exception-Checking Helpers Matter

The lesson uses:

~~~java
static void expectUoe(String label, Runnable operation) {
    try {
        operation.run();
        throw new AssertionError(
                label + " must reject structural change");
    } catch (UnsupportedOperationException expected) {
        System.out.println(label + "=UOE");
    }
}
~~~

It states the contract clearly:

- If the mutator throws `UnsupportedOperationException` → test **PASS**.
- If the mutator **unexpectedly succeeds** → helper throws `AssertionError` → test **FAIL**.
- If an unexpected exception such as `NullPointerException` is thrown → uncaught by the helper → test **FAIL**.

A poorer test is:

~~~java
try {
    list.add(element);
} catch (Exception ignored) {
    // treats every error as PASS
}
~~~

**This is a counterexample, not standalone code.** Catching every `Exception` loses diagnostic precision: if `add` failed due to a null element, validation error, or another bug, you have not proven the unmodifiable contract.

### 8.1. Do Not Overgeneralize from No-Op Mutators

Per the `Collection` Javadoc, some mutator operations may **skip throwing when the operation changes nothing**, even if the implementation does not support modification and the contract permits it. For example, `removeAll(Collections.emptySet())` might leave data unchanged.

For `List.of` and `List.copyOf`, Javadoc guarantees every mutator method on the returned list throws `UnsupportedOperationException`. Still, when testing general collection implementations, choose an operation that **would clearly alter structure if allowed**, such as `add(newElement)`, and assert specifically.

**Never** treat a non-throwing `removeIf(x -> false)` or `remove("absent")` call as proof that a collection is mutable.

### 8.2. Know Which API Belongs to Which Java Version

- Java 9: `List.of`, `Set.of`, `Map.of`.
- Java 10: `List.copyOf`, `Set.copyOf`, `Map.copyOf`, `Collectors.toUnmodifiableList`, and related collectors.
- Java 16: `Stream.toList()`.
- Java 17: `record` API is stable; the demo uses `record FrozenBox`.

If a codebase mandates `--release 10`, the Java 17+ demo program cannot compile **verbatim** because of `record` and `Stream.toList()`. You can replace `record` with a traditional `final` class and `stream().toList()` with `collect(Collectors.toUnmodifiableList())`. Yet the distinction between **shallow unmodifiable vs. immutable values** applies identically.

## 9. Nested Collections: An Unmodifiable Outer Shell Is Not Enough

Consider:

~~~java
List<String> inner =
        new ArrayList<>(List.of("x"));

List<List<String>> outer =
        List.copyOf(List.of(inner));

inner.add("y");
System.out.println(outer.get(0).size()); // 2
~~~

`outer` forbids adding another sublist or replacing a sublist reference. Yet `outer.get(0)` is `inner` itself, which remains mutable.

### 9.1. Copy Each Layer Whose Data Is Mutable

~~~java
List<List<String>> nestedFrozen =
        List.copyOf(List.of(List.copyOf(inner)));
~~~

When `inner` holds only `"x"` before `"y"` is added, `nestedFrozen.get(0).size()` remains `1` even after `inner.add("y")`.

In this example, the inner layer was copied and `String` is immutable, so the nested list can be treated as effectively immutable in data. If the inner layer holds **`MutableBox`**, copying the inner list still **does not copy `MutableBox`**.

### 9.2. Deep Copy Means Copying **Until No Unintended Mutable Alias Remains**

Example:

~~~text
List<List<MutableBox>>
      |
      +-- outer list (List.copyOf)
             |
             +-- inner list (List.copyOf)
                    |
                    +-- MutableBox(count=1)
                           ^
                           |
                      caller alias
~~~

If the caller mutates `MutableBox.count`, the snapshot still changes. You must **materialize immutable values** from each `MutableBox` or copy objects per business policy.

There is no general `List.deepCopyOf(ObjectGraph)` method in the Java Collections Framework capable of safely handling arbitrary graphs, cycles, shared references, synchronization, and domain invariants automatically.

### 9.3. With Nested Mutable Maps

Similarly:

~~~java
Map<String, List<String>> source = new HashMap<>();
var roles = new ArrayList<>(List.of("USER"));
source.put("alice", roles);

var outer = Map.copyOf(source);
roles.add("ADMIN");

System.out.println(outer.get("alice")); // [USER, ADMIN]
~~~

**This is an illustrative snippet, not a standalone file.** `Map.copyOf` only fixes the mapping from key to the **`List` reference**. To freeze the structure of each list value:

~~~java
Map<String, List<String>> snapshot = new HashMap<>();
source.forEach((key, value) ->
        snapshot.put(key, List.copyOf(value)));

Map<String, List<String>> frozen =
        Map.copyOf(snapshot);
~~~

Conditions for the snapshot to be **effectively immutable**: keys are `String` (immutable), every inner list was copied, and `String` elements are immutable too. If values are mutable objects, copy deeper by design.

## 10. Maps and Sets: Subtler Bugs from Equality and Hashing

In `Map.copyOf`:

~~~java
Map<String, MutableBox> map = Map.copyOf(sourceMap);
map.get("first").setCount(11); // Can still mutate MutableBox
// map.put("new", box);        // UOE
~~~

An unmodifiable map blocks **adding, removing, or replacing entries**; it does not freeze mutable values.

### 10.1. `Map.Entry.setValue` Is Not a Backdoor

If a map is unmodifiable, entries returned from `entrySet()` must not open a path to mutate the map either. In the lab:

~~~java
mapSnapshot.entrySet()
           .iterator()
           .next()
           .setValue(new MutableBox("X", 0));
~~~

threw `UnsupportedOperationException`. However:

~~~java
mapSnapshot.get("first").setCount(11);
~~~

still altered the state of the **value object**.

This distinguishes replacing the **value reference in the map** from mutating the **contents of the value object**.

### 10.2. Mutable Keys Are Even More Dangerous Than Mutable Values

If a key object's `equals`/`hashCode` depends on a mutable field, modifying that field after insertion into a `HashMap`, `HashSet`, or hash-based structure can cause:

- `contains` or `get` to miss the key unexpectedly.
- Previously distinct keys to become equal.
- Unpredictable lookup invariants and duplicate semantics.
- The collection's own `equals` or `hashCode` to change even without calling a mutator on the container.

**Do not** write a test assuming `contains(key)` must return `false` after mutation across all `Set.of`/`Set.copyOf` implementations: bucket/entry layout is an implementation detail. The safe contract is **avoiding mutable state in key `equals`/`hashCode`** or using immutable key types.

In the lab, `MutableBox` **does not override `equals`/`hashCode`**, so checking reference sharing in `Set.copyOf` does not depend on hashes shifting mid-run.

### 10.3. Do Not Expect Deterministic Iteration Order from Set/Map Factories

Unmodifiable Set/Map factories do not promise a fixed iteration order; on some JVMs, order may vary across runs. When testing `Set.copyOf` or `Map.copyOf`:

- Compare sets of mappings/elements by **meaning**, without hardcoding return order.
- Use an explicit key like `map.get("first")` rather than `iterator().next()` to identify a meaningful first item; in the lab, `map.entrySet().iterator().next()` is only used to call `setValue` on a map with **exactly one** entry.
- Do not rely on concrete implementation class or container object identity.

### 10.4. Duplicates and Nulls

- `Set.of("A","A")` throws `IllegalArgumentException` due to duplicate elements.
- `Set.copyOf(collection)` collapses duplicate elements; which representative reference is retained can be unspecified when multiple equal objects differ in identity.
- `Map.of(...)` rejects duplicate keys.
- `List.of`/`List.copyOf` reject `null`.
- `Set.copyOf`/`Map.copyOf` enforce corresponding null restrictions on their elements/keys/values.

**Do not test `Set.copyOf` by requiring it to preserve a specific reference when the input contains multiple objects equal under `equals`.** That is not promised in the contract.

## 11. Nulls, Exception Types, and Differences Among APIs

In the lab:

~~~java
List<String> wrapper = Collections.unmodifiableList(
        new ArrayList<>(Arrays.asList("A", null)));
System.out.println(wrapper.get(1) == null); // true

List.copyOf(Arrays.asList("A", null)); // NPE
List.of("A", null);                    // NPE
~~~

`Collections.unmodifiableList` **does not strip `null`** from the source. If a valid source holds `null`, the wrapper exposes `null`.

Meanwhile, `List.of` and `List.copyOf` **reject null elements**. `Collectors.toUnmodifiableList` also **rejects null values** per Javadoc.

### 11.1. Distinguishing Three Result Categories

| Situation | Expected | What does it prove? |
| --- | --- | --- |
| `list.copyOfSource.add(e)` | `UnsupportedOperationException` | Structural changes are forbidden. |
| `List.copyOf(listWithNull)` | `NullPointerException` | Null input elements are forbidden. |
| `mutableBox.setCount(99)` | Succeeds; observable state changes | Element is mutable despite unmodifiable list. |

**Never write tests catching any `RuntimeException` and reporting PASS.** If a test expects UOE and receives NPE, that is a different situation and must FAIL.

### 11.2. `Stream.toList()` and Collectors Differ in Guarantees

`Stream.toList()` (Java 16+) returns an unmodifiable list and does not state the same null prohibition as `Collectors.toUnmodifiableList()`. Unmodifiable APIs can have **different null policies**. When working with potentially nullable data, check the exact Javadoc and include null cases in tests.

**Do not infer** that because both return an unmodifiable list, they share identical behavior for nulls, concrete implementation, serialization, or performance.

### 11.3. `List.copyOf(null)`

Passing a `null` collection reference rather than a collection containing a `null` element is also invalid. Distinguish these two cases:

~~~java
List.copyOf((Collection<String>) null); // NPE: null source reference
List.copyOf(Arrays.asList("A", null));   // NPE: null element
~~~

These are **illustrative snippets**; do not run them sequentially without catching. The main lab includes element-null verification.

## 12. "Immutability" Sufficient for Business APIs: Snapshotting into Immutable Values

A stronger solution is creating a **value snapshot** that callers cannot modify via setters or nested references.

Example from a mutable domain object:

~~~java
record FrozenBox(String label, int count) {}

MutableBox source = new MutableBox("A", 3);
List<FrozenBox> result =
        List.of(new FrozenBox(source.label(),
                              source.count()));

source.setCount(50);
System.out.println(result.get(0).count()); // 3
~~~

**This is an illustrative snippet inside a class with `MutableBox`**; Section 7 verified the exact same mechanism. `FrozenBox` holds only `String` and `int`, so the value `3` is captured once and does not reflect later mutations.

### 12.1. Records Are Not Automatically Deeply Immutable

Consider:

~~~java
record UserView(String name, List<String> roles) {}

var roles = new ArrayList<>(List.of("USER"));
var user = new UserView("Alice", roles);
roles.add("ADMIN");
System.out.println(user.roles()); // [USER, ADMIN]
~~~

`record` generates final fields and accessors automatically, yet `roles` still points to the passed mutable list. Records are **shallow** when components are mutable.

Better form:

~~~java
record UserView(String name, List<String> roles) {
    public UserView {
        roles = List.copyOf(roles);
    }
}
~~~

This defensively copies **the structure of `roles`**. Since `roles` contains immutable `String`s, the returned record can be considered effectively immutable across both components. If components contained `MutableRole`, you would need to copy those into immutable values first.

**Note:** These two snippets are side-by-side comparisons; do not place **two records with the same name** in the same Java file.

### 12.2. Ingress and Egress: Copy at the Right Boundaries

An API managing internal state typically has two boundaries:

**Input boundary:** the caller hands a mutable list to a constructor/method. Retaining the reference directly lets the caller mutate it afterward.

**Output boundary:** the service returns a list to the caller. Returning the mutable internal list lets the caller alter structure. Wrapping only in an unmodifiable view still lets the caller mutate **mutable elements**.

Effective pattern:

1. Map mutable entities → immutable DTOs explicitly.
2. For nested collections, copy each mutable layer and each mutable element per policy.
3. Use `List.copyOf` to lock structure at the output boundary.
4. When data changes over time, define whether each call takes a snapshot or a live view.
5. Never rely on `List.copyOf` to **deep-copy** an entire object graph automatically.

### 12.3. Example API Returning an Immutable Snapshot

~~~java
record OrderLineView(String sku, int quantity) {}

List<OrderLineView> snapshotLines(
        List<MutableOrderLine> source) {
    return source.stream()
            .map(line -> new OrderLineView(
                    line.getSku(),
                    line.getQuantity()))
            .toList();
}
~~~

**This is an architectural illustration, not a standalone program:** `MutableOrderLine` and the method are declared in your domain code. With immutable `String sku` and primitive `int quantity`, the result is an unmodifiable list of immutable values. For a Java 10 target, use `collect(Collectors.toUnmodifiableList())` instead of `Stream.toList()`.

All snapshotting must occur under appropriate synchronization or ownership policies if the source can be updated concurrently.

## 13. Concurrency: Unmodifiable Collections Do Not Create Thread Safety Automatically

Using `List.copyOf` prevents another thread from calling `add` or `remove` through the returned reference. Yet **if elements are mutable**, Thread A can update `box.count` while Thread B reads `snapshot.get(0).count`.

Example:

~~~text
Thread A: box.setCount(99)
Thread B: snapshot.get(0).count()
~~~

Without proper synchronization/happens-before, the Java Memory Model **does not guarantee** Thread B sees the new value at a specific point; moreover, a **data race** can exist. This lesson's single-threaded tests intentionally avoid nondeterminism to prove aliasing; they **do not prove thread safety**.

### 13.1. Three Distinct Kinds of Safety

| Type | What is needed? | Guaranteed by `List.copyOf` alone? |
| --- | --- | --- |
| Block mutators via returned collection | Unmodifiable container | **Yes**, per contract. |
| Block external mutation of elements | Immutable elements or defensive copies | **No**. |
| Safe concurrent observation | Immutable values + safe publication or proper synchronization | **Not automatically** for mutable elements. |

An unmodifiable **view** wrapping an `ArrayList` does not make concurrent modifications to the backing list safe. Iterating the view while the backing list is mutated must still obey the source implementation's contract and synchronization rules.

### 13.2. Snapshotting While the Source Is Mutated Concurrently

`List.copyOf(source)` is not an **atomic transaction** capturing the full state of a mutable collection actively updated by multiple threads. If producers can mutate the source concurrently, you need locking, immutable state handoff, snapshot versioning, or a suitable concurrent collection/transaction mechanism.

Even after obtaining stable list membership, the snapshot can still hold mutable objects that another thread edits later. If consistency of **individual element state** is required, snapshot those fields under corresponding synchronization.

### 13.3. Why Race Conditions Are Excluded from Main Stdout

No scheduler or CPU timing guarantees identical interleavings across machines. A test saying "Thread A mutates, Thread B must read X" without synchronization is **flaky**.

The main lab is deterministic, sequential, and assertion-driven. For concurrency, write unit tests using latches/barriers alongside an explicitly thread-safe design; never infer race-freedom from one passing run.

## 14. Mutable Keys and Equality: A Risk Case Solved by Design

Suppose:

~~~java
class MutableKey {
    String id;
    MutableKey(String id) { this.id = id; }

    @Override public boolean equals(Object obj) {
        return obj instanceof MutableKey other
                && java.util.Objects.equals(id, other.id);
    }

    @Override public int hashCode() {
        return java.util.Objects.hashCode(id);
    }
}
~~~

If you place `MutableKey` in a `HashSet` or use it as a key in a `HashMap`, and then mutate `id`, lookup assumptions break because hashing and equality shifted. **An unmodifiable `Set`/`Map` does not make key objects immutable.**

Safe practices:

- Use `String`, primitive wrappers, or value records with **immutable components** as hash keys.
- Never include mutable fields in `equals`/`hashCode` while an object serves as a hash-collection key for the lifetime of the mapping.
- If an ID genuinely changes, remove the mapping under the old key and insert the new object/key under your synchronization policy.
- In tests, check **domain invariants** rather than hardcoding internal behavior like "`Set.contains` must always return `false` after mutation"—implementations can vary.

**This illustrates a potential design bug**, not advice to mutate real keys in production.

## 15. Diagnosing a "Read-Only" API Where Data Still Changes

An application might encounter:

~~~text
GET /orders -> response shows quantity=1
Client receives List<Order> marked unmodifiable
Client mutates order.setQuantity(7)
Later GET /orders -> response shows quantity=7
~~~

If the domain service returned **the same mutable entity reference**, the caller mutated object state via a getter; the API only blocked **changing list membership**.

Diagnostic steps:

1. Determine whether the API returns a **live view** or a **snapshot**.
2. Checking `returnedList == internalList` is not the primary criterion; check whether **element references** are shared.
3. Mutate **source list membership** after creating the returned list; observe size/contents.
4. Mutate a **mutable field** in a source element; observe through the returned list.
5. Try mutators on the returned collection; assert the exact UOE type.
6. With nested collections, mutate an inner list via a retained reference.
7. With maps, mutate a value object via the returned map; verify entry/put are blocked.
8. If set/map keys are mutable, inspect `equals`/`hashCode` rules and redesign keys.
9. Audit write access in the API: can callers obtain references to mutable entities?
10. When an immutable snapshot is needed, create DTOs with immutable fields and defensively copy each layer.
11. Under concurrency, establish thread ownership and happens-before.
12. Distinguish expected object updates from bugs in serialization, caching, or database persistence.

### 15.1. "Changed" Means Which Change?

| Symptom | First question |
| --- | --- |
| `view.size()` increases | Was an entry added to the backing source? |
| `List.copyOf` `size()` stays 1 yet values change | Do elements have mutable state or shared aliases? |
| `hashCode()` of list/map changes | Do mutable elements/keys/values participate in `equals`/`hashCode`? |
| `Set.contains` behaves erratically | Is there a mutable hash key or equality inconsistency? |
| Returned record's list gets mutated | Are constructor/accessors missing defensive copies? |
| Snapshot read in another thread shows inconsistent data | Is there a race while reading/copying source or mutating elements? |

This is why you must define **the exact thing under test**: container membership, element fields, nested data, or cross-thread visibility.

## 16. Testing Practices That Lead to Wrong Conclusions

| Anti-pattern | Why it is wrong | Proper test |
| --- | --- | --- |
| Testing only `list.add` and concluding elements are immutable. | `add` tests structure, not element object state. | Invoke a setter on `list.get(0)`. |
| Testing only `list.get(0) == object` and concluding the object is mutable. | Reference sharing alone doesn't prove setters exist. | Mutate state via one alias and observe. |
| Treating `List.copyOf` as a deep clone. | API does not run copy constructors per element. | Create immutable DTOs / defensive deep copies. |
| Treating `Collections.unmodifiableList` as a snapshot. | It reads through to the source. | Mutate source and check `view.size`. |
| Treating `Stream.toList` as a mutable `ArrayList`. | Result is unmodifiable in Java 16+. | Test UOE; don't rely on concrete type. |
| Treating `Collectors.toList` as always mutable. | Javadoc makes no mutability guarantee. | Use `toCollection(ArrayList::new)`. |
| Using `Arrays.asList` as immutable because `add` fails. | `set` can replace elements. | Test fixed-size vs. unmodifiable. |
| Catching any `Exception` and reporting PASS. | Masks NPE/IO/other bugs. | Assert the exact exception type. |
| Calling `removeIf(x->false)` without error and concluding mutable. | No-op mutators have different semantics. | Use an operation that would mutate if permitted. |
| Asserting `List.copyOf(a) != a`. | Factory may reuse unmodifiable inputs. | Test contents and mutator contract. |
| Asserting iteration order of `Set.copyOf`. | Order is not guaranteed. | Compare Set equality/`contains`. |
| Keeping a mutable key in a `Set` expecting stable hash lookup. | Changing `equals`/`hashCode` breaks lookup consistency. | Use immutable keys. |
| Using a `record` with a mutable list and assuming deep immutability. | Records are shallow if components are mutable. | Defensively copy in canonical constructor. |
| Copying only the outer list and stopping. | Inner mutable list remains aliased. | Copy inner layers and elements as needed. |
| Assuming unmodifiable = thread-safe. | Mutable elements or backing sources still race. | Immutable values, synchronization, safe publication. |
| Treating `NullPointerException` as proof of UOE. | Null policy differs from structural mutability. | Test each exception separately. |
| Depending on concrete class `ImmutableCollections...`. | Internal implementations can change. | Rely on public Javadoc. |
| Calling `toArray` and assuming the array holds deep copies. | Array slots still reference the same objects. | Copy values if needed. |
| JSON serialization not mutating means object is immutable. | Serialization is a separate pipeline; domain references may be mutable. | Check state encapsulation before serializing. |
| Running a race-prone concurrency test once. | Races are flaky. | Write deterministic tests and synchronized designs. |

## 17. Exercises with Solutions

### Exercise 1 — Unmodifiable List, Mutable Element

~~~java
var box = new MutableBox("A", 1);
var list = List.of(box);
box.setCount(4);
~~~

**Question:** What is `list.get(0).count()`?

**Answer:** **4**. `List.of` blocks list mutators, not `box`'s setter.

### Exercise 2 — View Reflects Source

~~~java
var source = new ArrayList<String>();
source.add("A");
var view = Collections.unmodifiableList(source);
source.add("B");
~~~

**Answer:** `view.size() == 2`. Views read through to the backing source.

### Exercise 3 — Copy Does Not Reflect Membership Changes

~~~java
var source = new ArrayList<String>();
source.add("A");
var snapshot = List.copyOf(source);
source.add("B");
~~~

**Answer:** `snapshot.size() == 1`. The copy retains elements as of creation time and does not track subsequent source membership edits.

### Exercise 4 — What About Mutable Values?

~~~java
var item = new MutableBox("A", 1);
var snap = List.copyOf(List.of(item));
item.setCount(9);
~~~

**Answer:** `snap.get(0).count() == 9`. A shallow snapshot retains element references.

### Exercise 5 — Mutating Through the Snapshot

~~~java
var box = new MutableBox("A", 1);
var source = new ArrayList<>(List.of(box));
var snap = List.copyOf(source);
snap.get(0).setCount(8);
~~~

**Answer:** `source.get(0).count() == 8`. This mutates the object, not the list.

### Exercise 6 — Replacing Element at Index 0

~~~java
List<String> list = List.of("A");
list.set(0, "B");
~~~

**Answer:** `UnsupportedOperationException`, because replacing an element reference in the list is forbidden.

### Exercise 7 — New `ArrayList` from a Copy

~~~java
List<String> a = List.of("A");
List<String> b = new ArrayList<>(a);
b.add("B");
~~~

**Answer:** `b.size()==2` and `a.size()==1`. A new mutable container, though if elements are mutable objects their references remain shared.

### Exercise 8 — Nested List

~~~java
var inner = new ArrayList<>(List.of("x"));
var outer = List.copyOf(List.of(inner));
inner.add("y");
~~~

**Answer:** `outer.get(0).size()==2`. An unmodifiable outer list does not protect a mutable inner list.

### Exercise 9 — Proper Nested Snapshot

If you create `var outer = List.copyOf(List.of(List.copyOf(inner)));` **before** `inner` has `"y"`, and then call `inner.add("y")`, what happens?

**Answer:** The inner snapshot stays at size 1. With immutable `String` elements, the nested snapshot structure can be considered effectively immutable.

### Exercise 10 — Mutable Map Value

`Map.copyOf` holds a value `MutableBox(count=1)`. The caller calls `map.get("x").setCount(6)`.

**Answer:** Succeeds, updating to 6; `Map.copyOf` does not deep-copy values.

### Exercise 11 — `Map.Entry.setValue`

Calling `map.entrySet().iterator().next().setValue(newBox)` when `map` was created via `Map.copyOf`.

**Answer:** `UnsupportedOperationException`; you cannot bypass an unmodifiable map to replace a mapping.

### Exercise 12 — Set Hash Key

An object whose `hashCode` depends on a mutable field is kept in a `HashSet`, and that field is later mutated. What is the risk?

**Answer:** Lookup/`contains` and equality invariants can become inconsistent. Use immutable key types or avoid mutating fields used in `equals`/`hashCode`.

### Exercise 13 — Nulls and Wrapper

Can `Collections.unmodifiableList(new ArrayList<>(Arrays.asList("A", null)))` read `null`?

**Answer:** Yes, the wrapper does not strip `null` from the source. However, `List.copyOf` on a list containing `null` throws NPE.

### Exercise 14 — Collector Null

What does `Stream.of("A", null).collect(Collectors.toUnmodifiableList())` do?

**Answer:** Throws `NullPointerException` per the collector's contract. Do not confuse this with a structural-mutation error.

### Exercise 15 — `Stream.toList`

Does `Stream.of(box).toList()` on Java 17 permit `add`, and can `box` still be mutated?

**Answer:** `add` throws UOE. If `box` has setters and an alias exists, `box` can still be mutated. `Stream.toList` is unmodifiable yet shallow.

### Exercise 16 — Record Alone Is Insufficient

`record UserView(List<String> roles) {}` receives a mutable `ArrayList`. If the caller mutates the list afterward, can the record show observable changes?

**Answer:** Yes. The record keeps the list reference; defensive copying is needed in the canonical constructor, and elements must also be immutable for effective immutability.

### Exercise 17 — Truly Independent Record Values

`record FrozenBox(String label, int count) {}` is built from a box with `count=3`; afterward the box's `count` changes to `50`.

**Answer:** `FrozenBox.count()` stays `3`, because the value snapshot uses primitive `int` and immutable `String`.

### Exercise 18 — Thread Safety

Is an unmodifiable list holding `MutableBox` safe for two threads to read and mutate `count` without synchronization?

**Answer:** No safety is guaranteed by the unmodifiable list alone. Synchronization, immutable values, or an explicit thread-ownership strategy is needed.

### Exercise 19 — Identity of a Copy

Should you test `List.copyOf(List.of("A")) == List.of("A")` as stable behavior?

**Answer:** No. Returned lists may be value-based and reused, with no identity promise. Test by contents and public contracts.

### Exercise 20 — Internal Data API

A method returns `Collections.unmodifiableList(internalOrders)` while `Order` exposes setters. What can a client do?

**Answer:** Clients cannot add or remove through the view, yet they can mutate each `Order` retrieved. To protect internal state, return immutable DTO snapshots or copy values at the API boundary.

## 18. Testing and Implementation Checklist

- [ ] Clearly identified which data needs to be **read-only** and which needs to be **immutable**.
- [ ] Distinguished **unmodifiable view**, **membership snapshot**, and **deep copy**.
- [ ] Did not treat `Collections.unmodifiableList` as an independent snapshot.
- [ ] Understood `List.copyOf` does not clone elements automatically.
- [ ] Aware `List.of` can contain mutable objects.
- [ ] Aware `Collectors.toUnmodifiableList` and `Stream.toList` also retain element references.
- [ ] Tested mutating **source membership** after creating views and copies.
- [ ] Tested mutating **element state** via the original reference.
- [ ] Tested mutating **an element retrieved through `copy.get(0)`**.
- [ ] Verified both directions of aliasing without confusing them with structural mutation.
- [ ] Used `expectUoe` to verify the exact exception for mutators.
- [ ] Used `expectNpe` separately for null constraints.
- [ ] Avoided catching all exceptions and marking PASS.
- [ ] Tested `set` and `add`, not merely no-op methods.
- [ ] Made no assertions about a fixed concrete class or identity of returned collections.
- [ ] Did not rely on unguaranteed iteration order of `Set`/`Map` factories.
- [ ] Verified `Map.copyOf` does not deep-copy values.
- [ ] Avoided mutable hash keys in `Set`/`Map` when `equals`/`hashCode` depend on mutable state.
- [ ] Checked nested lists/maps and copied every necessary mutable layer.
- [ ] Did not assume Java `record`s are automatically deeply immutable.
- [ ] Used immutable DTO/value snapshots when APIs must protect internal state.
- [ ] Aware `List.copyOf` may reuse an unmodifiable list input.
- [ ] Did not treat an unmodifiable list as proof of thread safety for mutable elements.
- [ ] Applied synchronization when snapshotting a concurrently mutated source.
- [ ] Distinguished release milestones between Java 10 `copyOf` and Java 16 `Stream.toList`.
- [ ] Tested on Java 17+ with deterministic assertions.
- [ ] Read the Javadoc for the target JDK and avoided relying on private/internal implementation details.

## 19. Official Current References

1. [Oracle Java SE 25 — Collection: Unmodifiable Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): unmodifiability concepts, mutable elements, and no-op mutator caveats.
2. [Oracle Java SE 25 — List.of / List.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): unmodifiable lists, shallow mutable elements, null rejection, snapshots, and value-based semantics.
3. [Oracle Java SE 25 — Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): read-through view of a backing list.
4. [Oracle Java SE 25 — Map.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): unmodifiable maps, mutable keys/values, and null restrictions.
5. [Oracle Java SE 25 — Set.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): unmodifiable sets, duplicate elements, and mutable objects.
6. [Oracle Java SE 25 — Collectors.toUnmodifiableList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList()): Java 10 collector, unmodifiable output, null rejection.
7. [Oracle Java SE 25 — Stream.toList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#toList()): Java 16+, unmodifiable list, preserves encounter order if the stream has encounter order.
8. [Oracle Java SE 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): comparing factory methods, shallow mutability, use cases, and best practices.
9. [Oracle Java SE 25 — Arrays.asList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#asList(T...)): array-backed fixed-size list, not synonymous with unmodifiable.
10. [Oracle Java SE 25 — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): record components and canonical constructors; records can still hold mutable references.
11. [Oracle Java SE 25 — java.util.concurrent package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): concurrency and memory consistency distinct from unmodifiable containers.

**Summary:** An **unmodifiable** collection only prevents modifying the list/set/map via mutator methods; it does not automatically freeze **mutable elements**, nested lists, map values, or mutable hash keys. `Collections.unmodifiableList` is a **live view**; `List.copyOf` is a **collection-membership snapshot** that still shares element references. Proper tests must verify both that **structural mutations are rejected** and that **element-state mutations remain observable**. When a truly stable snapshot is needed for public APIs or multiple threads, build **immutable value objects**, defensively copy each required mutable layer, and design proper synchronization; never rely on the label "read-only" to claim an entire object graph is immutable.
