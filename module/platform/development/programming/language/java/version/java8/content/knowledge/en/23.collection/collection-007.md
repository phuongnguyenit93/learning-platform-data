# Unmodifiable Collections and UnsupportedOperationException in Java

## Lesson Objectives

After this lesson, you will be able to:

1. Explain accurately **unmodifiable collections** and when Java throws **UnsupportedOperationException** (UOE).
2. Distinguish **unmodifiable**, **immutable**, **fixed-size**, **unmodifiable view**, **snapshot**, and **mutable collection**.
3. Choose among **List.of**, **Set.of**, **Map.of**, the **copyOf** methods, **Collections.unmodifiableList**, **Arrays.asList**, **Stream.toList**, and current collectors.
4. Understand why a List/Collection/Map reference does not guarantee every mutating method is supported, as well as why UOE can occur even for operations that "do nothing".
5. Write APIs that return read-only data as intended without exposing mutable state, while understanding the limits of **shallow immutability**.
6. Identify and fix common mistakes: calling add on Stream.toList(), resizing Arrays.asList(), assuming an unmodifiable view is a copy, and misusing catch UOE.
7. Compile and run Java 17+ programs and analyze results accurately.

**Version scope:** The Java Collections Framework and UnsupportedOperationException remain core knowledge and are **still applicable** in modern Java. This lesson clearly distinguishes APIs available since Java 8 from List.of/Set.of/Map.of (Java 9), List.copyOf/Set.copyOf/Map.copyOf and Collectors.toUnmodifiableList (Java 10), and Stream.toList (Java 16). It does not use legacy APIs or make assumptions based on internal implementation classes.

## 1. A Collection Can Be "Readable" Without Being "Modifiable"

The Java Collections Framework defines interfaces such as Collection<E>, List<E>, Set<E>, and Map<K,V>. An interface declares operations, yet **not every implementation is required to support every mutating operation**.

Example:

~~~java
// Java snippet; requires importing java.util.List.
List<String> names = List.of("An", "Binh");
String first = names.get(0); // Valid: "An"
names.add("Chi");            // Throws UnsupportedOperationException.
~~~

The variable `names` has type List<String>, which includes the `add` method. However, the object created by List.of is unmodifiable. **Successful compilation does not mean the call is supported at runtime.**

~~~text
Type-valid source code
          |
       compile
          |
       runtime
          |
   does concrete object support add?
       /               \
      Yes              No
      |                 |
  add element      UnsupportedOperationException
~~~

**UOE is an unchecked exception** (a subclass of RuntimeException) indicating that an operation was requested that the object does not support. It differs from NullPointerException (null access), IndexOutOfBoundsException (index out of range), IllegalArgumentException (invalid argument), and ConcurrentModificationException (certain detected concurrent/out-of-band modifications).

Do not rely on implementation class names in stack trace messages to deduce long-term contracts; consult the JavaDoc of the corresponding **factory method and interface**.

## 2. Understanding Five Concepts Accurately

| Concept | Can Add/Remove/Replace Through the Received Reference? | Can the Source Cause Observed Contents to Change? |
|---|---|---|
| Mutable collection, e.g., ArrayList | Yes, per operations supported by the class | Yes |
| Unmodifiable collection | Not through mutators of that collection | Possibly, if element objects are mutable or there is a backing collection |
| Unmodifiable view | Not through the view | **Yes**, if another place modifies the backing collection |
| Fixed-size List from Arrays.asList | Cannot resize; **can set elements** | Yes, backing array and List reflect each other |
| Unmodifiable snapshot from List.copyOf | Not through mutators; independent of later structural changes to a mutable source | Mutable elements inside **can still change** |

### 2.1. Unmodifiable Is Not Necessarily Deeply Immutable

Unmodifiable means **collection mutators are prohibited**: you cannot use collection.add/remove/clear, list.set, map.put, or equivalent operations to directly alter structure. However, element objects themselves may be mutable:

~~~java
// Snippet: Item is an application-defined mutable object.
List<Item> items = List.of(item);
item.rename("new name"); // Can change Item's state.
~~~

The List still disallows replacing the **element reference** via `set`, yet Item's internal state can change. That is why **unmodifiable container ≠ every object reachable from the container is immutable**.

### 2.2. An Unmodifiable View Is a Read Window onto Another Source

~~~java
// Snippet, with import java.util.*.
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
source.add("B");
System.out.println(view); // [A, B]
~~~

You cannot call view.add, yet anyone holding `source` can still mutate the backing List. The view reflects the new result; it is **not a static copy**.

### 2.3. A Snapshot Separates Structure from the Source

~~~java
// Snippet, with import java.util.*.
List<String> source = new ArrayList<>(List.of("A"));
List<String> snapshot = List.copyOf(source);
source.add("B");
System.out.println(snapshot); // [A]
~~~

List.copyOf creates an unmodifiable list that **does not reflect subsequent modifications to the source Collection** per the API contract. However, this is a **shallow copy of element references**, and does not automatically deep-copy mutable objects inside.

**Important detail:** When the input is already a suitable unmodifiable List, List.copyOf may reuse the object; **do not rely on == to check whether a copy occurred**. What you can rely on is the value/structural contract of the returned List.

## 3. Why Is UnsupportedOperationException Allowed in Interfaces?

In Java Collections, many mutating operations are **optional operations**. For example, Collection.add, remove, clear, addAll, removeAll, retainAll, or List.set may be unsupported by a specific implementation.

Therefore:

- The interface lets you **call** the method statically.
- The implementation decides whether that operation **is supported**.
- If unsupported, the implementation may throw UnsupportedOperationException per contract.

An important nuance: for an operation that *in effect changes nothing* — such as addAll(emptyList) or removing a nonexistent element — Java Collections allow some implementations **either to throw UOE or not to throw UOE**, depending on the specific contract. Hence **do not rely on "the operation will do nothing" as a trick to guarantee avoiding an exception**.

Lists created by List.of and List.copyOf have a stricter contract: calling **any mutator** on the List throws UOE, even when it appears to cause no actual change. When writing generic code, rely on the JavaDoc of the specific Collection.

### UOE Does Not Mean the Object Was Partially Modified

Standard unmodifiable factories reject mutators like add/set/remove. However, for a custom implementation from a third-party library, read its contract rather than assuming state is always rolled back when an exception occurs.

### Distinguishing Other Errors

| Exception | Common Examples |
|---|---|
| UnsupportedOperationException | List.of(...).add(...); Arrays.asList(...).remove(0) |
| NullPointerException | List.of("A", null); List.copyOf(listWithNull) |
| IllegalArgumentException | Set.of("A","A"); Map.of("x",1,"x",2) |
| IndexOutOfBoundsException | mutableList.get(99) when the list is too short |
| ConcurrentModificationException | Some iterators detect improper backing structural modifications; not guaranteed to detect every race |

In the following sections, examples include both UOE and factory-data exceptions so learners do not label every error as UnsupportedOperationException.

## 4. Current Ways to Create Collections: Comparison

| API | Version | Key Properties | Allows null? |
|---|---|---|---|
| new ArrayList<>(...) | Long-standing, current | List supporting add/remove/set | ArrayList allows null |
| Collections.unmodifiableList(list) | Older Java, still current | **Read-only view** over a backing List | Depends on backing List |
| Arrays.asList(array) | Older Java, still current | **Fixed-size view** over an array; set works, add/remove do not | Can contain null |
| List.of(elements...) | Java 9+ | Unmodifiable List, no mutable backing passed in | **No** |
| Set.of(elements...) | Java 9+ | Unmodifiable Set, elements must be distinct | **No** |
| Map.of(...), Map.ofEntries(...) | Java 9+ | Unmodifiable Map | **No** |
| List.copyOf(collection) | Java 10+ | Unmodifiable List snapshot of source contents at creation time | **No** |
| Set.copyOf(collection) | Java 10+ | Unmodifiable Set from source elements | **No** |
| Map.copyOf(map) | Java 10+ | Unmodifiable Map from source entries | **No** |
| Stream.toList() | Java 16+ | Unmodifiable List in encounter order if present | **Can contain null** |
| Collectors.toUnmodifiableList() | Java 10+ | Unmodifiable List from Stream | **No** |
| Collectors.toList() | Java 8+ | Collects into a List; API does not guarantee type/mutability | API does not guarantee rejecting null |
| Collectors.toCollection(ArrayList::new) | Java 8+ | Creates the Collection type you explicitly choose | Per that Collection type |

Do not conflate two separate things: **unmodifiable** and **null-free**. For example, Stream.toList can return an unmodifiable list **that contains null**, whereas List.of, List.copyOf, and Collectors.toUnmodifiableList disallow null.

### Special Cases of Set.of and Map.of

- Set.of can reject duplicate elements with **IllegalArgumentException**; Set.copyOf can retain one representative from duplicate elements in the source.
- Map.of disallows duplicate keys and rejects null in both keys and values; Map.ofEntries lets you specify many entries.
- **Do not infer a stable iteration order** from Set.of or Map.of. If report output order is required, use an appropriate sorted type or explicitly sort before display.
- With List.of, element order matches argument order. Still, do not treat identity or concrete implementation class as part of the contract.

## 5. Runnable Example 1 — UOE from Unmodifiable Factories

File **UnmodifiableFactoriesDemo.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

public class UnmodifiableFactoriesDemo {
    static void expectUnsupported(String operation, Runnable action) {
        try {
            action.run();
            System.out.println(operation + "=supported");
        } catch (UnsupportedOperationException expected) {
            System.out.println(operation + "=UnsupportedOperationException");
        }
    }

    static void expectNullPointer(String operation, Runnable action) {
        try {
            action.run();
            System.out.println(operation + "=accepted");
        } catch (NullPointerException expected) {
            System.out.println(operation + "=NullPointerException");
        }
    }

    static void expectIllegalArgument(String operation, Runnable action) {
        try {
            action.run();
            System.out.println(operation + "=accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println(operation + "=IllegalArgumentException");
        }
    }

    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh");
        Set<String> tags = Set.of("java", "stream");
        Map<String, Integer> scores = Map.of("An", 90, "Binh", 80);

        System.out.println("names=" + names);
        System.out.println("first=" + names.get(0));

        expectUnsupported("list.add", () -> names.add("Chi"));
        expectUnsupported("list.set", () -> names.set(0, "Mai"));
        expectUnsupported("list.clear", names::clear);
        expectUnsupported("set.add", () -> tags.add("collect"));
        expectUnsupported("map.put", () -> scores.put("Chi", 70));

        expectNullPointer("list.null", () -> List.of("A", (String) null));
        expectIllegalArgument("set.duplicate",
                () -> Set.of("A", "A"));
        expectIllegalArgument("map.duplicate",
                () -> Map.of("key", 1, "key", 2));

        System.out.println("still=" + names);
    }
}
~~~

Compile/run with JDK 17+:

~~~text
javac --release 17 UnmodifiableFactoriesDemo.java
java UnmodifiableFactoriesDemo
~~~

Stdout:

~~~text
names=[An, Binh]
first=An
list.add=UnsupportedOperationException
list.set=UnsupportedOperationException
list.clear=UnsupportedOperationException
set.add=UnsupportedOperationException
map.put=UnsupportedOperationException
list.null=NullPointerException
set.duplicate=IllegalArgumentException
map.duplicate=IllegalArgumentException
still=[An, Binh]
~~~

**Explanation:** List.of supports reading and iterating but disallows adding, replacing, or removing. Set.of/Map.of also block modifications. When calling a factory with invalid arguments, the error is NPE or IllegalArgumentException **at creation time**, not UOE. The program avoids printing Set/Map directly to avoid depending on non-guaranteed iteration order.

**Do not adopt a "catch UOE and ignore" pattern in business logic.** Helper methods like `expectUnsupported` are solely for testing API behavior. In applications, choose mutable data structures when modification is needed rather than throwing and catching exceptions.

## 6. Collections.unmodifiableList: A View, Not a Snapshot

Collections.unmodifiableList(list) creates an **unmodifiable view**. Query operations read from the backing List; mutating operations through the view are forbidden. Yet if someone still holds a reference to the backing List and mutates it, the view reflects the changes.

File **ViewAndSnapshotDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ViewAndSnapshotDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(
                List.of("red", "blue")
        );

        List<String> view = Collections.unmodifiableList(source);
        List<String> snapshot = List.copyOf(source);
        List<String> mutableCopy = new ArrayList<>(source);

        System.out.println("before.view=" + view);
        System.out.println("before.snapshot=" + snapshot);

        source.set(0, "green");
        source.add("yellow");

        System.out.println("after.view=" + view);
        System.out.println("after.snapshot=" + snapshot);
        System.out.println("after.mutableCopy=" + mutableCopy);

        try {
            view.add("black");
        } catch (UnsupportedOperationException expected) {
            System.out.println("view.add=UnsupportedOperationException");
        }

        mutableCopy.add("white");
        System.out.println("editedCopy=" + mutableCopy);
        System.out.println("source=" + source);
    }
}
~~~

Run:

~~~text
javac --release 17 ViewAndSnapshotDemo.java
java ViewAndSnapshotDemo
~~~

Stdout:

~~~text
before.view=[red, blue]
before.snapshot=[red, blue]
after.view=[green, blue, yellow]
after.snapshot=[red, blue]
after.mutableCopy=[red, blue]
view.add=UnsupportedOperationException
editedCopy=[red, blue, white]
source=[green, blue, yellow]
~~~

**Analysis:**

1. `view` and `source` are linked through the backing List; `source.set`/`source.add` change the contents observed through `view`.
2. `snapshot` is an unmodifiable list **structurally detached** from `source`. After `source` is mutated, `snapshot` remains `[red, blue]`.
3. `mutableCopy` is a separate ArrayList; mutating `source` does not affect the copied list, and `mutableCopy.add` succeeds.
4. `view.add` throws UOE because the view does not support mutators, even though `source` supports `add`.
5. The copy from `new ArrayList<>(source)` is also a **shallow copy**; this example uses `String` (immutable), so there is no case where a mutable element alters observed results.

### When Should You Use a View?

Use a view when you **intentionally want readers to see live changes** of the backing collection while preventing them from mutating it through the returned reference. For example, an internal read-only interface with controlled lifecycle and synchronization.

Do not use a view as a mechanism to "freeze data at return time" when `source` can still change. When a public API needs an independent snapshot, `List.copyOf(source)` usually expresses intent more clearly.

### When Should You Use a Copy?

- Need an **unmodifiable list that does not reflect structural changes to the source**: `List.copyOf(source)`, if there are no nulls.
- Need a **new mutable list**: `new ArrayList<>(source)`.
- Need a **snapshot for data that may contain null**: consider an `ArrayList` copy wrapped in `Collections.unmodifiableList(copy)` if nulls must be allowed, or normalize/filter out nulls before using `List.copyOf`.
- Need **deep immutability**: you must create copies/immutable objects for each element per data policy, not merely wrap the List.

## 7. Arrays.asList: Fixed-Size, Not Completely Unmodifiable

One of the most common sources of UOE is `Arrays.asList(array)`.

`Arrays.asList` returns a **fixed-size List** **backed by the passed array**. It supports reading and **`set`** (replacing an element at an index), but does not support operations that **change size** such as `add`/`remove`.

File **FixedSizeListDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class FixedSizeListDemo {
    public static void main(String[] args) {
        String[] names = {"An", "Binh"};
        List<String> fixed = Arrays.asList(names);

        fixed.set(0, "Chi");
        System.out.println("array.afterSet="
                + Arrays.toString(names));

        names[1] = "Dung";
        System.out.println("list.afterArrayChange=" + fixed);

        try {
            fixed.add("Ha");
        } catch (UnsupportedOperationException expected) {
            System.out.println("fixed.add=UnsupportedOperationException");
        }

        try {
            fixed.remove(0);
        } catch (UnsupportedOperationException expected) {
            System.out.println("fixed.remove=UnsupportedOperationException");
        }

        List<String> resizable = new ArrayList<>(fixed);
        resizable.add("Ha");

        System.out.println("resizable=" + resizable);
        System.out.println("fixed.final=" + fixed);
    }
}
~~~

Run:

~~~text
javac --release 17 FixedSizeListDemo.java
java FixedSizeListDemo
~~~

Stdout:

~~~text
array.afterSet=[Chi, Binh]
list.afterArrayChange=[Chi, Dung]
fixed.add=UnsupportedOperationException
fixed.remove=UnsupportedOperationException
resizable=[Chi, Dung, Ha]
fixed.final=[Chi, Dung]
~~~

**Explanation:**

- `set` replaces an element, so the backing array changes too; changing an element in the array is also visible through the List.
- `add`/`remove` require changing size while an array has fixed length, so that List does not support them.
- `new ArrayList<>(fixed)` creates a resizable List independent of the original array.
- `Arrays.asList` **is not the same as** `List.of`: `List.of` disallows `set`; `Arrays.asList` allows `set`.
- `Arrays.asList` **is not the same as** `Collections.unmodifiableList`: an unmodifiable wrapper forbids `set`, though its backing List can still be modified elsewhere.

### Tip on Checking Primitive Arrays

`Arrays.asList(intArray)` does not produce a `List<Integer>` of individual integers if `intArray` is an `int[]`. Because generic varargs receives **a single `int[]` element**, the result is typically a `List<int[]>` of size 1. To get `List<Integer>`, use `IntStream.of(intArray).boxed().toList()` (Java 16+) or an appropriate collector. This is an **element type** mistake rather than directly a UOE error, yet it is very easy to confuse when working with array-backed Lists.

## 8. Stream.toList and Collectors: Differences to Remember

With the same desire of "getting a List from a Stream", different APIs have **different mutability contracts**:

~~~java
// Snippet, JDK 17+:
List<String> unmodifiable = Stream.of("A", "B").toList();

List<String> explicitlyMutable = Stream.of("A", "B")
        .collect(Collectors.toCollection(ArrayList::new));

List<String> unspecifiedMutability = Stream.of("A", "B")
        .collect(Collectors.toList());

List<String> noNulls = Stream.of("A", "B")
        .collect(Collectors.toUnmodifiableList());
~~~

The snippet above assumes corresponding imports. Key conclusions:

- **Stream.toList() (Java 16+)**: returns an **unmodifiable** List; mutators throw UOE. **Can contain null**. Element order follows encounter order if the Stream is ordered.
- **Collectors.toList() (Java 8+)**: does not guarantee a concrete List type, mutability, serializability, or thread safety. You may observe an ArrayList in one JDK, but do not rely on that as a contract.
- **Collectors.toCollection(ArrayList::new)**: explicitly creates a mutable ArrayList supporting add/remove/set per API.
- **Collectors.toUnmodifiableList() (Java 10+)**: returns an unmodifiable List and **rejects null**.

### Runnable Example 4 — Streams, Null, and Modifiability

File **StreamCollectionDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamCollectionDemo {
    public static void main(String[] args) {
        List<String> streamed = Stream.of("A", null, "B").toList();
        System.out.println("streamed=" + streamed);

        try {
            streamed.add("C");
        } catch (UnsupportedOperationException expected) {
            System.out.println("streamed.add=UnsupportedOperationException");
        }

        List<String> mutable = Stream.of("A", "B")
                .collect(Collectors.toCollection(ArrayList::new));
        mutable.add("C");
        System.out.println("mutable=" + mutable);

        List<String> collected = Stream.of("A", "B")
                .collect(Collectors.toList());
        System.out.println("collectors.toList=" + collected);

        try {
            Stream.of("A", null, "B")
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException expected) {
            System.out.println("toUnmodifiableList.null=NullPointerException");
        }

        List<String> copied = List.copyOf(mutable);
        System.out.println("copied=" + copied);

        try {
            copied.remove(0);
        } catch (UnsupportedOperationException expected) {
            System.out.println("copied.remove=UnsupportedOperationException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 StreamCollectionDemo.java
java StreamCollectionDemo
~~~

Stdout:

~~~text
streamed=[A, null, B]
streamed.add=UnsupportedOperationException
mutable=[A, B, C]
collectors.toList=[A, B]
toUnmodifiableList.null=NullPointerException
copied=[A, B, C]
copied.remove=UnsupportedOperationException
~~~

**Key explanations:**

1. `Stream.toList()` keeps null elements but **does not allow structural modification**.
2. `toCollection(ArrayList::new)` makes explicit that the program needs to mutate the collection after collecting.
3. With `Collectors.toList`, the program **does not attempt add/remove**, because mutability is not guaranteed by the API.
4. `toUnmodifiableList` forbids null during collection itself.
5. `List.copyOf(mutable)` takes an unmodifiable snapshot without null elements. Calling `copied.remove` is blocked.

**Do not mechanically replace** `collect(Collectors.toList())` with `toList()` if downstream code adds or removes elements: the new call can throw UOE, even if the list in the old environment happened to be an ArrayList.

## 9. Unmodifiable Structure Can Still Have Mutable Elements Inside

An unmodifiable collection **does not automatically create a deep immutable object graph**. If elements are mutable objects, calling methods on those objects can change the contents seen through the List.

File **ShallowUnmodifiableDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class ShallowUnmodifiableDemo {
    static final class Item {
        private String name;

        Item(String name) {
            this.name = name;
        }

        void rename(String value) {
            this.name = value;
        }

        @Override
        public String toString() {
            return name;
        }
    }

    public static void main(String[] args) {
        Item item = new Item("A");
        List<Item> source = new ArrayList<>();
        source.add(item);

        List<Item> snapshot = List.copyOf(source);
        source.add(new Item("C"));
        item.rename("B");

        System.out.println("snapshot=" + snapshot);
        System.out.println("source=" + source);

        List<String> inner = new ArrayList<>(List.of("x"));
        List<List<String>> nested = List.of(inner);
        inner.add("y");

        System.out.println("nested=" + nested);
        try {
            nested.add(List.of("z"));
        } catch (UnsupportedOperationException expected) {
            System.out.println("nested.add=UnsupportedOperationException");
        }
    }
}
~~~

Run:

~~~text
javac --release 17 ShallowUnmodifiableDemo.java
java ShallowUnmodifiableDemo
~~~

Stdout:

~~~text
snapshot=[B]
source=[B, C]
nested=[[x, y]]
nested.add=UnsupportedOperationException
~~~

**Why did `snapshot` become `[B]`?** It copied the initial list structure containing a single `Item` reference. When a second `Item` was added to `source`, `snapshot` did not receive that element. However, the first `Item` is still **the exact same mutable object**, so when `rename("B")` ran, `snapshot` saw the new name.

**Why did `nested` become `[[x, y]]`?** `List.of` only makes the **outer** List unmodifiable. The inner List is still a mutable `ArrayList` and allows `add`. Thus `nested.add` is blocked while `inner.add` still succeeds.

### Designing Deeper Immutability

If you want a truly stable snapshot, ensure **the elements themselves** are immutable or defensively copied. For example, a `record` whose components are `String`/`long` (data-immutable) is generally suitable to store in `List.copyOf`. If a record has a `List` or mutable object component, copy that component inside the constructor and avoid exposing mutable references.

Sample pattern with a record holding strings (this is a **standalone type-definition snippet** requiring importing `List`):

~~~java
record Team(String name, List<String> members) {
    Team {
        members = List.copyOf(members);
    }
}
~~~

Thanks to the compact constructor, the record holds an unmodifiable copied List. Because `String` is also immutable, the member name list is effectively immutable. If the component were `List<Item>` with a mutable `Item`, `List.copyOf` alone would still **not be enough** to guarantee deep immutability.

## 10. UOE on Iterator, ListIterator, Views, and Default Operations

It is not only direct add/remove calls that trigger UOE. For unmodifiable collections, indirect mutation paths must also be considered:

- `Iterator.remove()` on an unmodifiable collection.
- `ListIterator.add` or `ListIterator.set` on an unmodifiable List.
- `List.set(index, value)`, `replaceAll`, `sort`, and `removeIf` on an unmodifiable List per their contracts.
- `Map.put`, `remove`, `clear`, `replace`, `compute`, or `entry.setValue` on an unmodifiable Map when those operations attempt modification.
- `Collection.removeAll/retainAll/clear` on unmodifiable views.

**Be careful with no-ops and optional operations:** at the general Collection contract level, an implementation may choose not to throw UOE for an operation that does nothing, or it may throw UOE. Therefore, do not write code relying on `removeIf(alwaysFalsePredicate)` definitely succeeding on every unmodifiable Collection.

Also distinguish:

- A **fail-fast iterator** may throw ConcurrentModificationException if it detects improper source modification.
- An **unmodifiable iterator** may throw UOE when iterator.remove is called.
- These are two separate mechanisms. Fail-fast is not guaranteed to detect all concurrent modifications and is not a data synchronization mechanism.

## 11. Returning Data from an API: View or Snapshot?

Suppose a service stores a mutable List in a field:

~~~java
// Snippet with application-defined User and users.
List<User> getUsers() {
    return users;
}
~~~

This directly exposes the mutable reference, allowing callers to call add/remove and corrupt internal service state.

There are three options depending on the contract:

~~~java
// 1) View: caller cannot mutate through the result,
// yet still sees subsequent changes to users.
return Collections.unmodifiableList(users);

// 2) Unmodifiable snapshot: caller sees the structure at return time.
return List.copyOf(users);

// 3) Mutable copy: caller mutates the copy, not the field directly.
return new ArrayList<>(users);
~~~

All three are **illustrative snippets**, not three consecutive returns inside the same method. Only use `List.copyOf` when the input collection contains no null (and when a shallow copy suffices for the domain).

### Questions When Designing an API

1. Does the recipient need to add/remove elements?
2. Should the recipient **see new updates** from the source after the call?
3. Can the source contain null?
4. Are elements mutable? If so, is the recipient allowed to mutate element state?
5. Will the data be accessed concurrently from multiple threads?
6. Is a stable snapshot needed for logging, auditing, or consistent computation?
7. Must data cross module/process boundaries and require serialization or an appropriate DTO?

**No single factory fits every purpose.** A read-only view is useful when reflecting live state; a snapshot is usually right at API boundaries requiring stability; a mutable copy fits when the caller needs to work with data without touching the source.

## 12. Unmodifiable Does Not Mean Thread-Safe

Wrapping an ArrayList with `Collections.unmodifiableList` **does not automatically make the underlying ArrayList thread-safe**. If the backing List is still modified by another thread, reading the view during changes must still obey Java synchronization and memory-safety rules.

Similarly, a `List.of` containing mutable elements does not guarantee safety if threads concurrently mutate **individual element state**. Being "an unmodifiable List" only locks down operations on **collection structure**, not automatically synchronizing every referenced object.

When sharing data across threads:

- Prefer **immutable elements** and explicit snapshots whenever the design allows.
- If data genuinely needs concurrent mutation, choose an appropriate concurrent collection (such as ConcurrentHashMap) or a suitable synchronization/safe-publication mechanism.
- With an unmodifiable view over a mutable backing collection, manage `synchronized`/locks or snapshots at access boundaries according to consistency requirements.
- Do not use `Collections.unmodifiableList` as a substitute for `Collections.synchronizedList`; the two APIs solve **two different problems**.

Do not deduce from the name "immutable" that an object graph is deeply immutable or that all concurrent accesses are automatically safe.

## 13. Notes for Unmodifiable Maps and Sets

### Map.of, Map.copyOf, and Collections.unmodifiableMap

~~~java
// Snippet:
Map<String, Integer> map = Map.of("An", 1, "Binh", 2);
map.put("Chi", 3); // UnsupportedOperationException.
~~~

Map.of rejects null keys/values; duplicate keys are rejected immediately at creation time. `Map.copyOf(sourceMap)` creates an unmodifiable Map from the source's entries; per contract it does not reflect later structural modifications of the source Map, though mutable value objects can still be mutated elsewhere.

~~~java
// Snippet:
Map<String, Integer> source = new HashMap<>();
source.put("A", 1);
Map<String, Integer> view = Collections.unmodifiableMap(source);
source.put("B", 2); // The view can see B.
~~~

Views such as `keySet()`, `values()`, and `entrySet()` of an unmodifiable Map provide no backdoor to mutate Map structure. Avoid trying to use `Iterator.remove` or `Map.Entry.setValue` on a view expecting hidden mutation.

### Set.of and Set.copyOf

~~~java
// Snippet:
Set<String> tags = Set.of("java", "collections");
tags.add("stream"); // UnsupportedOperationException.
~~~

Set.of requires non-null, distinct elements; Set.copyOf takes a source Collection and deduplicates according to Set semantics without requiring the input to already be a Set. With Set.of/Map.of, iteration order is not guaranteed; do not rely on an incidentally observed order for assertions or printing.

If a deterministic order is needed, use a Comparator/TreeSet/TreeMap or sort elements before output. A mutable object used as a key in a Map/Set also risks breaking the equals/hashCode contract if mutated after insertion; that is a **key stability** issue, which an unmodifiable Map/Set does not solve.

## 14. Fixing UOE at the Root Cause

When encountering UnsupportedOperationException, determine where the actual object came from and **what modification rights** the application needs.

| Symptom | Common Cause | Intentional Fix |
|---|---|---|
| `List.of(...).add(...)` throws UOE | Unmodifiable List | Create `new ArrayList<>(list)` if mutation is needed |
| `Stream.toList().remove(...)` throws UOE | `Stream.toList` returns an unmodifiable List | Use `collect(toCollection(ArrayList::new))` or `new ArrayList<>(...)` |
| `Arrays.asList(...).add(...)` throws UOE | Fixed-size List | `new ArrayList<>(Arrays.asList(...))` |
| `Collections.unmodifiableList(...).set(...)` throws UOE | Read-only view | If you own the backing list, mutate it per contract, or create a mutable copy |
| `Iterator.remove` on an unmodifiable List | Iterator is not allowed to mutate | Filter into a new list, or mutate a mutable copy |
| `Map.of(...).put(...)` throws UOE | Unmodifiable Map | `new HashMap<>(map)` if updates are needed |
| `Collections.unmodifiableMap` changes when source mutates | View reflects backing map | Use `Map.copyOf(backing)` if a structural snapshot is needed |
| `List.copyOf(listWithNull)` throws NPE | Factory rejects null | Normalize/remove nulls or use an option supporting null |
| `Set.of(...)` with duplicates throws IllegalArgumentException | Factory requires distinct inputs | Choose `Set.copyOf` when deduplication is desired, or preprocess data |

**Do not "fix" by catching UOE and ignoring the mutator.** When the program genuinely needs to add data and the exception is swallowed, business results will miss elements. Conversely, if a collection is intentionally immutable, trying to mutate it is a design bug on the caller side.

### When You Need to Copy to a Mutable Collection

~~~java
// Snippet:
List<String> editableList = new ArrayList<>(readOnlyList);
Map<String, Integer> editableMap = new HashMap<>(readOnlyMap);
Set<String> editableSet = new HashSet<>(readOnlySet);
~~~

These are shallow copies whose structure can be edited. They do **not** convert element objects to immutable. The constructors also have implementation-specific null/type requirements. For hash-based Maps/Sets, keys need consistent equals/hashCode.

## 15. Real-World Scenarios

### 15.1. Returning Read-Only Configuration

A configuration module receives non-null strings and does not want other modules mutating the list after initialization. `List.copyOf(input)` is a reasonable way to create an unmodifiable snapshot. For immutable Strings, the resulting data is effectively stable absent other constraints.

### 15.2. Displaying Live-Updating Data

An internal UI component needs to view a changing list inside a service and wants to prevent callers from mutating through the reference. `Collections.unmodifiableList(backing)` can make sense, **provided** you think through concurrency, snapshots during iteration, and consistency across reads.

### 15.3. Building a Request Payload and Appending Items

A pipeline builds a list using `Stream.toList()` and then calls `add` to append a default item, which throws UOE. If business logic requires editing, collect straight into an ArrayList via `toCollection` or construct an ArrayList copy before calling `add`.

### 15.4. Nested Structures in a Domain Model

A `Map<String, List<Order>>` whose outer Map is unmodifiable is not enough to protect the value Lists or mutable Order objects. For full read-only protection, handle each layer intentionally: create List snapshots for each key, copy Orders or use immutable value objects where appropriate, and then build the Map snapshot.

### 15.5. Sharing Across Multiple Threads

Do not treat an unmodifiable view of an actively updated ArrayList as a **thread-safe snapshot**. When point-in-time consistency is needed, capture a snapshot under proper synchronization or use an immutable state model published safely.

## 16. Testing Collections with Mutability Restrictions

When your code returns a Collection expected to be unmodifiable, test:

1. **Initial contents**: all elements present, preserving order if the List has encounter order.
2. **Primary mutators**: add, remove, set, clear, iterator.remove, replaceAll/sort where applicable.
3. **Nulls and duplicates**: what does the factory require of inputs? Does it throw NPE/IllegalArgumentException properly?
4. **Backing source**: do changes to the source after creation show up in the result? Does that match the API design?
5. **Shallow copy**: does mutating an element object alter observed contents? Is that acceptable?
6. **Concurrent access**: if shared across threads, are snapshots or synchronization handled properly?
7. **No implementation assumptions**: do not assert internal class names or object identity of `List.of`/`copyOf`.
8. **Java version**: verify against the JDK the application runs on, especially `Stream.toList` (Java 16+) and `List.copyOf` (Java 10+).

For a custom Collection, remember that **optional mutators** may or may not throw UOE on no-op cases; test according to the implementation's contract rather than applying a single blanket assumption to all collections.

## 17. Self-Check Questions

**Question 1.** Does `List.of("A").add("B")` compile? What happens at runtime?

*Answer:* It compiles because `List` declares `add`. However, the object from `List.of` does not support `add`, so at runtime it throws `UnsupportedOperationException`.

**Question 2.** Must `Arrays.asList("A","B").set(0,"C")` throw UOE?

*Answer:* No. `Arrays.asList` creates a fixed-size List that allows replacing elements at existing positions with `set`. Adding/removing to change size is what fails.

**Question 3.** Call `Collections.unmodifiableList(backing)`, then `backing.add("X")`. Does the view see X?

*Answer:* Yes. It is an unmodifiable **view**, not a snapshot; if the source is modified, queries through the view reflect the backing list.

**Question 4.** Does `List.copyOf(backing)` make mutable element objects immutable?

*Answer:* No. It only creates a structural snapshot of the List and blocks modification through the List. Objects inside can still change state.

**Question 5.** Is `Stream.toList` the same as `Collectors.toList` regarding mutability?

*Answer:* No. `Stream.toList` returns an unmodifiable List; `Collectors.toList` makes no commitment on mutability. If a mutable ArrayList is needed, use `toCollection(ArrayList::new)`.

**Question 6.** Does `List.copyOf(collectionWithNull)` return an unmodifiable List containing null?

*Answer:* No, it throws `NullPointerException`. If an unmodifiable List accepting null is needed, create an ArrayList copy and wrap it with `Collections.unmodifiableList(copy)`.

**Question 7.** Is `addAll(Collections.emptyList())` guaranteed not to throw an exception on every unmodifiable Collection?

*Answer:* No. With Collection optional operations, some no-op cases may or may not throw UOE depending on the implementation's contract. Do not use no-ops as a safety guarantee.

**Question 8.** Does `Collections.unmodifiableList` automatically make concurrent access to a backing ArrayList thread-safe?

*Answer:* No. It forbids modification through the view, without synchronizing modifications made elsewhere on the backing list.

**Question 9.** If `Set.of("A","A")` fails, what exception is thrown?

*Answer:* `IllegalArgumentException` due to a duplicate element at Set creation time; not `UnsupportedOperationException`.

**Question 10.** When an API needs to return unmodifiable data whose structure will not change later, use a view or a snapshot?

*Answer:* Usually a snapshot via `List.copyOf` or an appropriate copying mechanism, while checking null handling and mutable element objects.

## 18. Project Application Checklist

Before choosing how to return or accept a Collection, ask yourself:

- **Who owns the data?** Can you return a direct reference or is a defensive copy needed?
- **Should structural modification be allowed?** Does the recipient need add/remove/set?
- **Should element objects be modifiable?** If not, use immutable elements / deep copy.
- **Is a point-in-time snapshot needed?** If so, do not use only an unmodifiable view over a mutable backing source.
- **Are nulls or duplicates possible?** `List.of`, `copyOf`, `Set.of`, and `Map.of` each have specific constraints.
- **Is ordering required?** `List` preserves order; `Set.of`/`Map.of` do not guarantee iteration order.
- **Are you operating in a Stream?** Distinguish `Stream.toList` from `Collectors.toList`/`toCollection`.
- **Is there concurrent reading/writing?** Unmodifiable does not equal synchronized.
- **Are you relying on internal class names or exception message text?** Rely on the API contract instead.
- **Is pure Java 8 compatibility required?** Java 9+ factories, Java 10+ `copyOf`, and Java 16+ `Stream.toList` must be replaced with version-compatible APIs.

## Official, Maintained References

- Oracle Java SE 25 — Collection (optional operations, unmodifiable, and views): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html
- Oracle Java SE 25 — List (List.of, List.copyOf): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html
- Oracle Java SE 25 — Collections (unmodifiableList): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html
- Oracle Java SE 25 — Arrays (asList): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html
- Oracle Java SE 25 — Stream.toList: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- Oracle Java SE 25 — Collectors: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html
- Oracle Java SE 25 — Creating Immutable Lists, Sets, and Maps: https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html

**Conclusion:** UnsupportedOperationException is the proper response when a Collection object does not support the mutating operation you requested. Do not look only at the `List`/`Set`/`Map` type on the left; know **which factory** the object came from, whether it is a **view, snapshot, or fixed-size list**, and what level of modification rights the caller needs. If mutation is needed, intentionally create a mutable collection; if immutability is needed, protect the structure, backing references, and element objects alike.
