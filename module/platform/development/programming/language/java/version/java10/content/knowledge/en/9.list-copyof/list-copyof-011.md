# Using List Copies in Constructors and Return Types with `List.copyOf`

**Topic:** `List.copyOf` — Java 10 and later. This lesson explains how to use `List.copyOf` to protect an object's internal state when accepting lists through a constructor and returning lists from methods. The focus is on **defensive copying**, the difference between an **unmodifiable copy** and an **unmodifiable view**, shallow-copy limitations, and designing stable return types.

`List.copyOf(Collection<? extends E>)` has been available since Java 10 and continues to be supported in modern Java. The four complete programs in this lesson use syntax compilable with `javac --release 10`; rules involving `var` also belong to Java 10 and later.

## 1. Why Are Constructors and Getters Two Boundaries That Need Protection?

When a class accepts a `List` from outside, there are two directions in which internal state can be unintentionally modified:

1. **Constructor input:** the caller retains a reference to the original list, then modifies it after the object has been constructed. If the constructor stores that reference directly, the object's internal data is affected as well.
2. **Getter output:** the object returns a direct reference to an internal mutable list. Callers can call `add`, `remove`, `clear`, or `set` to alter the object's state without going through the class's controlled API.

Example **illustrating an approach that easily exposes state**, not a standalone runnable program:

~~~java
class UnsafeCatalog {
    private final List<String> topics;

    UnsafeCatalog(List<String> topics) {
        this.topics = topics; // keeps the same reference, no copy
    }

    List<String> topics() {
        return topics; // returns a direct reference to internal state
    }
}
~~~

Even though the field is `final`, that **only prevents reassigning the field**, not modifying the list the field points to. If a caller invokes `original.add("new")` or `catalog.topics().clear()`, the contents observed through the object can change.

When a class needs to preserve **a snapshot of data at initialization time** and prevent callers from modifying the list structure, `List.copyOf` is an appropriate tool.

## 2. The Contract of `List.copyOf`

Syntax:

~~~java
List<String> result = List.copyOf(source);
~~~

Here `source` is a suitable `Collection<? extends String>`. The method returns a `List<String>` with important properties:

| Property | Behavior |
| --- | --- |
| Modifiability of returned list | **Not permitted**: `add`, `remove`, `set`, `clear`, `sort`, `replaceAll`, etc. throw `UnsupportedOperationException` |
| Order and elements | Contains elements in the source's iteration order at copy time; with a `List` input, list order is preserved |
| `null` values | A `null` source or `null` element raises `NullPointerException` |
| Duplicate elements | Preserved in the `List`, not automatically deduplicated like a `Set` structure |
| Subsequent structural changes to source | Do not appear in the resulting copy per the `copyOf` contract |
| Element objects | **Not deep-copied**: still references the original elements |
| Return type | `List<E>`, so APIs should expose `List<E>` rather than relying on a concrete implementation class |
| Memory allocation | May reuse a suitable unmodifiable list; do not assume a new object is always allocated |

"Unmodifiable" refers to **the list structure and the element references in the list**. It does not turn every element object into an immutable object.

Example:

~~~java
var source = new ArrayList<>(List.of("A", "B"));
List<String> snapshot = List.copyOf(source);

source.add("C");          // modifies source
// snapshot.add("D");     // throws UnsupportedOperationException if executed
System.out.println(snapshot); // [A, B]
~~~

This snippet belongs inside a method, assuming `ArrayList` and `List` are imported. `snapshot` still keeps the two original elements even though an element was added to `source`.

**Do not use `==` to test whether `List.copyOf` created a new object:** when an input is already an unmodifiable list, returning that input directly is a valid implementation optimization. What you should test is **contract-compliant behavior**, not instance identity.

## 3. Using a Copy in the Constructor: Preventing Input Aliasing

A common pattern is:

~~~java
public final class Catalog {
    private final List<String> topics;

    public Catalog(Collection<String> submitted) {
        this.topics = List.copyOf(submitted);
    }

    public List<String> topics() {
        return topics;
    }
}
~~~

This is an **illustrative class definition snippet**; a full runnable example follows later. The class stores the result of `List.copyOf(submitted)` so callers cannot affect the structure of `topics` by continuing to modify `submitted`. The getter returns the unmodifiable list stored in the field.

In design terms, the constructor can accept `Collection<String>` if it only needs to iterate and copy the data, or `List<String>` if list ordering is semantically important and the API contract requires a list. `List.copyOf` accepts `Collection<? extends E>`, so both work when generic types match.

If clearer error reporting is needed for a `null` source, you can use:

~~~java
this.topics = List.copyOf(Objects.requireNonNull(submitted, "submitted"));
~~~

`Objects.requireNonNull` provides the parameter name in the message; `List.copyOf` also rejects a null source. If the API contract intends to accept null as "no data," handle it **explicitly** before calling—such as converting to an empty list—rather than implicitly treating all nulls as valid.

### Runnable Example: Defensive Constructor and Safe Getter

Save the full program as **`ConstructorCopyDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Objects;

public class ConstructorCopyDemo {
    static final class Catalog {
        private final List<String> topics;

        Catalog(Collection<String> submitted) {
            this.topics = List.copyOf(Objects.requireNonNull(submitted, "submitted"));
        }

        List<String> topics() {
            return topics;
        }
    }

    public static void main(String[] args) {
        var submitted = new ArrayList<>(List.of("var", "copyOf"));
        var catalog = new Catalog(submitted);
        System.out.println("before=" + catalog.topics());

        submitted.add("changed outside");
        System.out.println("after-source=" + catalog.topics());

        try {
            catalog.topics().add("change through getter");
            System.out.println("getter-add=allowed");
        } catch (UnsupportedOperationException expected) {
            System.out.println("getter-add=UnsupportedOperationException");
        }

        var editable = new ArrayList<>(catalog.topics());
        editable.add("local");
        System.out.println("editable=" + editable);
        System.out.println("catalog=" + catalog.topics());
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 ConstructorCopyDemo.java
java ConstructorCopyDemo
~~~

**Exact stdout:**

~~~text
before=[var, copyOf]
after-source=[var, copyOf]
getter-add=UnsupportedOperationException
editable=[var, copyOf, local]
catalog=[var, copyOf]
~~~

Explanation:

1. When the constructor is called, the data is copied into an unmodifiable list.
2. When the caller executes `submitted.add(...)`, the list inside `Catalog` remains as initialized.
3. The getter returns a readable `List<String>`, while `add` via the getter throws `UnsupportedOperationException`. The `add` method exists on the `List` interface; whether the runtime instance supports or rejects it is decided at runtime.
4. A caller needing modifications for its own purposes creates `new ArrayList<>(catalog.topics())`. That mutable copy can be edited without mutating `Catalog`.

In real applications, an unexpected `UnsupportedOperationException` usually signals a contract error. The `try/catch` block in the example only serves to **demonstrate the behavior**, not to recommend catching and ignoring errors in business logic.

## 4. Return Types: Declare `List<T>` and Return the Stored Copy Directly

When the constructor has already stored `List.copyOf(input)`, if the elements are immutable and the class itself does not need to modify the contents, the getter should normally return the field directly:

~~~java
private final List<String> tags;

public List<String> tags() {
    return tags;
}
~~~

This is a declaration snippet **inside a class**. Returning the field directly here is safe against structural changes through the getter, because the field itself already points to an unmodifiable list. **Calling `List.copyOf(tags)` again inside every getter is unnecessary**; repeated copying adds no extra structural protection in this scenario.

An API should prefer the return type **`List<String>`** over depending on `ArrayList<String>` or an internal implementation class. That contract clearly tells callers about ordering, indexing, iteration, and generic type; method documentation should additionally note that the list is **unmodifiable** because the `List` interface itself does not guarantee that.

Notes:

- `var` is only for **local variable declarations**; you cannot write `public var tags()` to infer a method's return type.
- `List.copyOf` returns a `List<E>`, without promising an `ArrayList`. Do not cast the result to `ArrayList` to modify it.
- `final List<String>` only protects the field reference from reassignment; the unmodifiability of the data in this example comes from **`List.copyOf`**, not from `final`.
- Directly returning the copied list still **does not protect internal state of mutable element objects**. Section 7 illustrates this limitation.

## 5. If Internal State Must Continue Changing: Snapshot in the Return Method

Not every class can hold a permanently unmodifiable list. For instance, a journal with an `addEntry` method allows the object itself to mutate its internal list according to its rules.

In that case, you can use:

~~~java
private final List<String> entries = new ArrayList<>();

public void addEntry(String value) {
    entries.add(value);
}

public List<String> entriesSnapshot() {
    return List.copyOf(entries);
}
~~~

These are **members inside a class**. `entries` is a mutable list owned by the object; each call to `entriesSnapshot()` creates a read-only result representing **the state at call time**. Callers cannot modify the result, and subsequent additions to `entries` do not appear in earlier snapshots.

### Runnable Example: Getter Capturing Point-in-Time Data Snapshots

Save **`SnapshotGetterDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class SnapshotGetterDemo {
    static final class Journal {
        private final List<String> entries = new ArrayList<>();

        void addEntry(String item) {
            entries.add(item);
        }

        List<String> entriesSnapshot() {
            return List.copyOf(entries);
        }
    }

    public static void main(String[] args) {
        var journal = new Journal();
        journal.addEntry("A");
        var first = journal.entriesSnapshot();

        journal.addEntry("B");
        var second = journal.entriesSnapshot();

        System.out.println("snapshot1=" + first);
        System.out.println("snapshot2=" + second);

        try {
            first.add("X");
            System.out.println("snapshot1-add=allowed");
        } catch (UnsupportedOperationException expected) {
            System.out.println("snapshot1-add=UnsupportedOperationException");
        }
    }
}
~~~

Run:

~~~bash
javac --release 10 SnapshotGetterDemo.java
java SnapshotGetterDemo
~~~

Stdout:

~~~text
snapshot1=[A]
snapshot2=[A, B]
snapshot1-add=UnsupportedOperationException
~~~

`first` is the earlier snapshot; `second` additionally includes `B` after the object changed state. Neither allows callers to modify through the returned reference. Naming the method `entriesSnapshot` helps API users understand that the result **does not automatically update upon later changes**.

**Cost:** for a mutable list and standard usage, taking a snapshot requires iterating and copying the corresponding elements, so calling the getter in a tight loop can incur repeated cost. When conditions permit, take one snapshot and process it; or design the object with data fixed in the constructor to return the field directly. Do not cache a snapshot indefinitely if internal state continues changing without invalidating the cache.

**Multithreading note:** `List.copyOf` by itself does not turn reading a concurrently modified source into an atomic snapshot operation, and does not automatically provide thread safety for the source collection. When multiple threads are involved, use an appropriate synchronization or data-ownership strategy before taking a snapshot.

## 6. Distinguishing `List.copyOf` from `Collections.unmodifiableList`

Another way to return an unmodifiable list is `Collections.unmodifiableList(source)`. Both reject `add` via the result, yet their semantics when **`source` remains mutable** differ significantly.

| Criterion | `List.copyOf(source)` | `Collections.unmodifiableList(source)` |
| --- | --- | --- |
| Does the result allow add/remove/modify via the returned reference? | No | No |
| Does it reflect subsequent modifications to `source`? | No, per the copy contract | **Potentially yes**, as a view wrapping the backing list |
| Does it accept `null` in `source`? | No | The wrapper can reflect `null` from `source` if the backing list allows it |
| Does it allocate a new object every time? | Not guaranteed; an already unmodifiable source may be reused | Typically creates a view wrapper; view semantics are what matter |
| When to use? | Need a stable structural snapshot | Need read access to current state through a view without allowing edits through the view |

`Collections.unmodifiableList` **does not copy** data in `source` at all; if `source` is altered elsewhere, readers of the view can see those changes. For an API promising a snapshot, this is a hazard if callers expect the result to remain unchanged.

### Runnable Example: Live View vs. Copy

Save **`ViewVersusCopyDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ViewVersusCopyDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B"));
        List<String> view = Collections.unmodifiableList(source);
        List<String> copy = List.copyOf(source);

        source.set(0, "Z");
        source.add("C");
        System.out.println("view=" + view);
        System.out.println("copy=" + copy);

        List<String> copyOfView = List.copyOf(view);
        source.add("D");
        System.out.println("view-later=" + view);
        System.out.println("copy-of-view=" + copyOfView);
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 ViewVersusCopyDemo.java
java ViewVersusCopyDemo
~~~

Output:

~~~text
view=[Z, B, C]
copy=[A, B]
view-later=[Z, B, C, D]
copy-of-view=[Z, B, C]
~~~

`view` reflects edits from `source`. `copy` keeps the original data. In this example, `List.copyOf(view)` creates a result independent of subsequent backing list edits, so `D` does not appear in `copyOfView`.

Do not rely on concrete implementation classes or `==` comparisons to decide between snapshot and view. Rely on the contracts of `List.copyOf` and `Collections.unmodifiableList`, as well as whether **any other path exists to modify the backing list**.

## 7. Important Limitation: `List.copyOf` Is a Shallow Copy

Suppose the list contains objects with state-mutating methods:

~~~java
var note = new MutableNote("draft");
var source = new ArrayList<MutableNote>();
source.add(note);
var snapshot = List.copyOf(source);

note.rename("published");       // mutates the element object itself
// snapshot.get(0).text() may observe "published"
~~~

This is an **illustrative snippet**; classes will be fully defined in the program below. `List.copyOf` prevents callers from adding, removing, or replacing **references in the list**, but still holds a reference to `note` itself. If callers hold another reference to the object, element state can change.

### Runnable Example: Shallow Copy and Capturing Immutable Values

Save **`ShallowCopyDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;

public class ShallowCopyDemo {
    static final class Note {
        private String value;

        Note(String value) {
            this.value = value;
        }

        void rename(String next) {
            this.value = next;
        }

        String text() {
            return value;
        }
    }

    static final class NoteHolder {
        private final List<Note> notes;

        NoteHolder(Collection<Note> source) {
            this.notes = List.copyOf(source);
        }

        List<Note> notes() {
            return notes;
        }
    }

    static final class FrozenNames {
        private final List<String> names;

        FrozenNames(Collection<Note> source) {
            var items = new ArrayList<String>();
            for (var note : source) {
                items.add(note.text());
            }
            this.names = List.copyOf(items);
        }

        List<String> names() {
            return names;
        }
    }

    public static void main(String[] args) {
        var note = new Note("draft");
        var input = new ArrayList<Note>();
        input.add(note);

        var holder = new NoteHolder(input);
        var frozen = new FrozenNames(input);

        input.clear();
        note.rename("published");

        System.out.println("holder-size=" + holder.notes().size());
        System.out.println("mutable-element=" + holder.notes().get(0).text());
        System.out.println("frozen-values=" + frozen.names());

        try {
            List.copyOf(Arrays.asList("A", null));
            System.out.println("null-copy=allowed");
        } catch (NullPointerException expected) {
            System.out.println("null-copy=NullPointerException");
        }
    }
}
~~~

Run:

~~~bash
javac --release 10 ShallowCopyDemo.java
java ShallowCopyDemo
~~~

Exact stdout:

~~~text
holder-size=1
mutable-element=published
frozen-values=[draft]
null-copy=NullPointerException
~~~

Explanation:

- `NoteHolder` keeps a structural copy; `input.clear()` does not cause `holder.notes()` to lose elements.
- `NoteHolder` still references the same `Note`. Calling `note.rename("published")` changes the value observed through `holder.notes().get(0)` as well.
- `FrozenNames` extracts **immutable `String`s** from the mutable objects at construction time before calling `List.copyOf`. It preserves `[draft]` regardless of renaming `Note` afterward.
- `List.copyOf` rejects `null` elements with `NullPointerException`, caught separately for demonstration.

If the goal is protecting **all deep state**, design immutable elements or copy each element into an appropriate immutable value type. For example, in modern Java you can use records with immutable components; however, a record with mutable reference fields still needs corresponding defensive copying. Calling `List.copyOf` at the outer layer alone is not enough to assert deep immutability.

## 8. Choosing a Strategy for Constructors and Return Methods

Three common designs:

### Design A — Value Object with a Fixed List After Construction

~~~java
public final class Permissions {
    private final List<String> allowedActions;

    public Permissions(Collection<String> actions) {
        this.allowedActions = List.copyOf(actions);
    }

    public List<String> allowedActions() {
        return allowedActions;
    }
}
~~~

This is a **standalone class definition** without `main`; import `Collection` and `List` if saved to a file. The list is only set at creation time, so copy once in the constructor and return it directly from the getter. With immutable `String`s, this is a simple way to keep an ordered dataset stable.

### Design B — Aggregate with Mutable State Whose Getter Returns a Snapshot

~~~java
private final List<String> events = new ArrayList<>();

public void append(String event) {
    events.add(event);
}

public List<String> eventsSnapshot() {
    return List.copyOf(events);
}
~~~

This is a **snippet of class members**, not runnable standalone. The class can append events via its own method while preventing callers from modifying the internal list. Older snapshots remain independent of later structural changes.

### Design C — Intentionally Returning a Live Unmodifiable View

~~~java
private final List<String> events = new ArrayList<>();
private final List<String> readOnlyView =
        Collections.unmodifiableList(events);

public List<String> liveEventsView() {
    return readOnlyView;
}
~~~

This is a **snippet of class members**, not runnable standalone. Callers cannot modify via the view, yet when the class modifies `events`, the view changes accordingly. Choose this only if the API contract **requires a live view** and callers understand changes can appear during use. Do not describe it as a "snapshot."

**Practical decision:** if no internal modification is needed, use Design A. If the class needs to mutate while callers should only see snapshots, use B. If observing changes over time via a read-only reference is truly required, consider C and clearly specify concurrency, iterator, and backing-list lifecycle rules.

## 9. Why Should the Return Type Still Be `List<T>`?

`List.copyOf` returns the `List<E>` interface type. An API with the signature:

~~~java
public List<String> topics()
~~~

states clearly that callers can iterate in order, access by index, and receive `String` elements; it keeps implementation details private. To prevent callers from mistakenly thinking they can modify it, choose a clear name (`snapshot` if it is a snapshot) or document it explicitly:

> Returns an unmodifiable list snapshot. Modifying methods throw `UnsupportedOperationException`.

This is an **example contract comment**, without needing `var` in the return type. In Java, the `var` keyword is invalid in a method's return-type position.

In some APIs, `Collection<T>` or `Iterable<T>` may be a better return type if callers do not need ordering/indices. However, when intentionally committing to an **ordered list**, `List<T>` expresses that better. Choosing an interface does not by itself create immutability: unmodifiability comes from the `List.copyOf(...)` object or an equivalent mechanism.

### What Happens If Callers Need to Modify the Result?

Let callers create a new mutable list:

~~~java
List<String> editable = new ArrayList<>(catalog.topics());
editable.add("extra"); // edits the local copy, does not modify Catalog
~~~

Do not provide a mutable getter merely for the convenience of a caller needing to add elements if that breaks invariants or data ownership. If mutating the object's state is genuinely intended, create a domain method like `catalog.addTopic(...)` to enforce validation, permissions, and consistency.

## 10. Limitations and Common Mistakes

| Case | Issue | Resolution |
| --- | --- | --- |
| Constructor only writes `this.items = incoming;` | Keeps mutable reference from caller, creating an alias | Use `List.copyOf(incoming)` when an unmodifiable snapshot is needed |
| Getter returns mutable `ArrayList` field directly | Caller can call `clear`/`add` directly, breaking invariants | Return `List.copyOf(items)` or store an unmodifiable list from the start |
| Storing `Collections.unmodifiableList(incoming)` to "copy" | That is a view; caller can still modify `incoming` and alter data | Use `List.copyOf(incoming)` to detach from the backing source |
| Calling `List.copyOf` in every getter even when the field is already a `copyOf` result | Semantically redundant; obscures protection intent | Return the unmodifiable field directly, provided elements and contract match |
| Passing `null` into `List.copyOf` | Throws `NullPointerException` | Validate at boundaries, filter, or convert null per domain requirements |
| Holding mutable objects and claiming "deeply immutable" | Callers or source can still mutate element state | Choose immutable elements or copy element contents individually |
| Casting `List.copyOf` result to `ArrayList` | Concrete type is not guaranteed; may throw `ClassCastException` | Use `List<T>`; if editing is needed, use `new ArrayList<>(result)` |
| Using `==` to verify a physical copy was made | `copyOf` can reuse an unmodifiable input | Test data contract instead of identity |
| Expecting `copyOf` to handle synchronization | Does not turn concurrent source access into an atomic snapshot | Own/synchronize data before copying |
| Returning a snapshot but naming/documenting it as a live view | Callers misunderstand subsequent changes after the call | Name and document clearly as snapshot vs. view |

`List.copyOf` also does not validate business rules such as blank elements, duplicate names, or priority order. For instance, a permission list must not contain empty strings? Validate input in the constructor, then copy. If you need to inspect elements for null to provide a more detailed error, run separate validation; `List.copyOf` only guarantees rejecting null according to its own contract.

## 11. Testing Suggestions for APIs Using `List.copyOf`

For a class taking `List<T>` in its constructor, you should have tests with **distinct goals**:

1. **Constructor anti-aliasing:** after creating the object, modify the source list via `add`, `remove`, or `set`; internal object state must remain unchanged.
2. **Getter prevents structural modification:** attempt `add`, `set`, `remove` through the result and check for `UnsupportedOperationException` where unsupported.
3. **Point-in-time snapshot:** if the object mutates its own state, an older snapshot getter result must retain old contents; a new getter call has the new data.
4. **Mutable elements:** if the domain requires deep immutability, mutate an original element object and verify returned data does not change; if it changes, add element copying.
5. **Invalid input:** test null source/null element and business validation, without confusing `NullPointerException` with `UnsupportedOperationException`.
6. **Typed API contract:** signature should properly expose `List<T>`, and clients should not depend on implementation classes.

When proving a getter does not leak a mutable list, test modifying from **both the original source** and **the returned getter result**. Checking only that the getter throws `UnsupportedOperationException` is insufficient: an unmodifiable view can still be affected from the external source.

## 12. Self-Check Questions

1. With `this.names = names;` in a constructor, if the caller keeps `names` and calls `names.clear()`, what can happen?
2. With `this.names = List.copyOf(names);`, does calling `names.clear()` after construction still modify the object's list?
3. How does a getter returning `List.copyOf(internal)` differ from returning `Collections.unmodifiableList(internal)` when `internal` continues to be modified by the object?
4. When a field is already stored using `List.copyOf` and contains only `String`, does the getter have to call `copyOf` again?
5. Why can't `List.copyOf(List<MutableNote>)` guarantee that the contents of `MutableNote`s won't change?
6. Why isn't `final List<T> items` enough to prevent `items.add(...)`?
7. Which Java version supports `List.copyOf`? Can `var` be used as a method's return type?
8. When a caller needs to edit a copy from a getter, what `ArrayList` creation pattern is safe?

**Answers:** (1) sharing the same reference can cause the object to lose data; (2) no, the `List.copyOf` copy is detached from source structural changes; (3) `copyOf` gives a snapshot, while the unmodifiable wrapper gives a live view; (4) no, returning the already-unmodifiable field directly suffices for structural protection; (5) shallow copying retains element references; (6) `final` protects the field variable rather than making the object immutable; (7) Java 10+, and `var` is invalid as a return type; (8) `new ArrayList<>(getterResult)`.

## 13. Currently Applicable API Documentation

- **`List.copyOf` and Unmodifiable Lists Contract:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)
- **`Collections.unmodifiableList`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)
- **`ArrayList`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayList.html
- **`Objects.requireNonNull`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)
- **JEP 286 — Local-Variable Type Inference (Java 10):** https://openjdk.org/jeps/286

**Remember:** Copy in the constructor when you want to prevent input data from being modified unexpectedly; return an already-unmodifiable `List` directly if state is truly fixed; return `List.copyOf` from getters when a snapshot of mutable state is needed; and always evaluate the mutability of **each element** if immutability requirements extend beyond the list structure.