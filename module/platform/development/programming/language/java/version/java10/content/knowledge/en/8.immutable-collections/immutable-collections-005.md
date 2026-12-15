# Shallow Copy vs. Deep Copy When Working with Read-Only Collections (Java 10+)

## 1. Lesson Objectives

In Java, a `Collection` that **cannot be modified through its API** (*unmodifiable collection*) is not necessarily a **deep copy**, nor does it necessarily represent **deeply immutable data**.

In particular, Java 10 added `List.copyOf(...)`, `Set.copyOf(...)`, and `Map.copyOf(...)` to create collections that disallow structural edits through their respective APIs. These factories only keep **elements or key–value pairs by reference**; they do not automatically clone nested objects inside. When elements have modifiable state, data observed through the collection can still change.

After this lesson, you will be able to explain and apply:
- **Shallow copy**: copying the collection structure while sharing the element objects.
- **Deep copy**: creating independent objects for mutable parts of state that the program needs to isolate.
- **Unmodifiable view**: forbidding edits through the view while still tracking structural changes in the source collection.
- **Unmodifiable snapshot**: creating a list of references that disallows structural modification and typically does not change when elements are added to or removed from the source collection.
- The difference between **structural unmodifiability** and **immutability of individual elements' state**.
- Appropriate choices when returning data from an API to avoid leaking modifiable state.

**Versions:** `Collections.unmodifiableList(...)` existed earlier, `List.of(...)` was added in Java 9, and `List.copyOf(...)` has been available since **Java 10**. The standalone runnable example uses JDK 17+, combining `record` and `Stream.toList()` (features introduced after Java 10). The core rules regarding shallow/deep copies and `List.copyOf` continue to apply to modern Java.

## 2. Two Questions That Must Be Separated

When looking at a collection, always ask two separate questions:

**Question A — Does the collection allow structural modification?**

For example: `add`, `remove`, `clear`, `set`, or changing mappings in a `Map`. `List.copyOf(source)` returns an *unmodifiable* list: structural modification operations through that list are unsupported.

**Question B — Can the objects inside still change?**

Suppose `List<Student>` holds `Student` instances with modifiable `name` or `address` fields. Once you have a `Student` object, calling `student.rename(...)` or `student.address.city = ...` can cause the observed contents to change, **even though the list itself disallows calling `add`**.

Two independent dimensions:

| List structure | Elements | Possible? | Example |
| --- | --- | --- | --- |
| Modifiable | Modifiable | Yes | `ArrayList<MutableStudent>` |
| Unmodifiable through the list | Modifiable | Yes | `List.copyOf(listOfMutableStudents)` |
| Modifiable | Immutable | Yes | `ArrayList<String>` |
| Unmodifiable through the list | Immutable | Yes | `List.of("A", "B")` |

A structurally read-only list containing modifiable objects **does not automatically become deeply immutable**. Do not use the word "immutable" vaguely; specify **which object** and **what level of immutability**.

## 3. Shallow Copy

Example:

~~~java
List<Student> source = new ArrayList<>();
source.add(new Student("An"));

List<Student> shallow = new ArrayList<>(source);
~~~

These are illustrative lines inside a method; they require a program-defined `Student` class and importing `java.util`. A complete runnable program is in Section 8.

`new ArrayList<>(source)` creates a **new `ArrayList` object** carrying `source`'s initial set of element references. However, it does **not** invoke a copy constructor on `Student`; elements in both lists can still point to **the same `Student`**.

If you write:

~~~java
System.out.println(source == shallow);         // false
System.out.println(source.get(0) == shallow.get(0)); // true
~~~

With the data initialized above, the results are `false` and `true`, respectively.

This leads to two important behaviors:
1. **Adding or removing elements in the source list** does not automatically add or remove elements in `shallow`, because they are two separate list structures.
2. **Mutating the state of a shared element object** will be observable from both lists.

For example, if `Student` has a `rename` method:

~~~java
source.get(0).rename("Binh");
System.out.println(shallow.get(0).getName()); // Binh
~~~

A shallow copy can be completely reasonable if elements are **immutable**, or if sharing elements is an intentional design decision. Problems only arise when the author assumes copying the list also isolates the data inside.

## 4. `List.copyOf(source)` (Java 10) Is Shallow and Structurally Unmodifiable

~~~java
List<Student> snapshot = List.copyOf(source);
~~~

With `source` as a modifiable `ArrayList<Student>`, `snapshot` is an **unmodifiable** list holding references to the elements present at call time.

~~~java
// snapshot.add(new Student("Chi")); // Compiles but throws
// UnsupportedOperationException at runtime.

Student first = snapshot.get(0);
first.rename("Minh"); // If Student is mutable, this statement can still be valid.
~~~

From here we must distinguish:
- `List.copyOf` **disallows changing elements at list positions** via `snapshot.add`, `snapshot.remove`, `snapshot.set`, etc.
- It **does not deep-copy** the `Student` object or objects referenced by `Student`.
- If a shared `Student` is mutated, both `source` and `snapshot` can observe the new state.
- If a new `Student` is added to `source` after calling `List.copyOf(source)`, the `snapshot` list created from this mutable source **does not automatically receive the added element**.

**Important API details:**
- `List.copyOf` rejects `null` elements with `NullPointerException`; the source collection must not be `null` either.
- Do not rely on the result of `List.copyOf` always being a **new list object**. When the input is already a suitable unmodifiable collection, the implementation may reuse the instance. What to rely on is **the content and unmodifiability contract**, not `==` between two list objects.
- `List.copyOf` provides no built-in cloning mechanism per element type. When deep copying is required, the developer must explicitly define which parts of state need to be copied.

The corresponding principles apply to `Set.copyOf` and `Map.copyOf`: unmodifiable **does not mean** elements, keys, or values become deeply immutable.

## 5. `Collections.unmodifiableList(source)` Is a View, Not a Snapshot

Example:

~~~java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view = Collections.unmodifiableList(source);
source.add("B");

System.out.println(view); // [A, B]
~~~

*Illustrative snippet requires importing `java.util.List`, `ArrayList`, and `Collections`.*

`view` is an **unmodifiable view** of `source` itself, not a detached structural copy.

- `view.add("C")` is syntactically and type-valid, but **throws `UnsupportedOperationException`** at runtime.
- `source.add("B")` still works, and `view` sees the new element because the view references the underlying collection.
- If elements are objects with mutable state, element edits can still be seen through the view.

Direct comparison on a mutable source:

~~~java
List<String> source = new ArrayList<>();
source.add("A");

List<String> snapshot = List.copyOf(source);
List<String> view = Collections.unmodifiableList(source);

source.add("B");

System.out.println(snapshot); // [A]
System.out.println(view);     // [A, B]
~~~

This difference has **nothing to do** with `String` being immutable; it lies in `snapshot` having a structure storing the initial references, whereas `view` tracks the original collection.

**Note on combining APIs:** `Collections.unmodifiableList(new ArrayList<>(source))` creates a view wrapping a **shallow copy of the source structure**, so subsequent `source.add(...)` calls do not appear in the view. However, **element objects are still shared**, so this is still not a deep copy.

## 6. What Is a Deep Copy?

A deep copy aims to produce data **independent of the copied mutable objects**.

Suppose:

~~~text
source List ─────► Student("An") ─────► Address("Hue")
shallow List ────► same Student ───────► same Address
deep List ───────► new Student ────────► new Address
~~~

In a shallow copy, the `Student` and `Address` objects can be shared. In a deep copy of this model:
- Create a new `Student`.
- Create a new `Address` containing the corresponding value.
- Immutable properties such as `String` can be shared safely because string contents cannot be modified.

If you only write:

~~~java
Student copiedStudent = new Student(original.name, original.address);
~~~

then a new `Student` is created, **yet `Address` is still shared**. This is not a deep copy for a model where `Address` is mutable and needs isolation.

The right way when `Student` has only `name` (an immutable string) and `address` (a mutable object):

~~~java
Student copiedStudent = new Student(
        original.name,
        new Address(original.address.city)
);
~~~

These two snippets illustrate the `Student` and `Address` types defined in the program in Section 8. Java does not have a built-in universal `deepCopy` function for arbitrary object graphs: **you must design copying specifically for your data structures**.

### Deep Copy Does Not Always Mean "Copy Every Single Object"

A proper deep copy depends on the *independence contract* you need:
- Immutable objects such as `String` can usually be shared.
- Nested mutable lists, maps, or fields holding mutable objects may need further copying.
- For graphs with cyclic references or multiple branches pointing to the same object, consider preserving sharing relationships and avoiding infinite recursion when copying; you can use an original-object → new-object mapping table.
- For resources such as sockets, file handles, threads, or database connections, **do not** assume general cloning creates valid independent resources.

Therefore, the label *deep copy* must be tied to a concrete data model rather than a fixed API operation.

## 7. An Important Invariant: Deep Copy ≠ Deep Immutability

Making a deep copy of `List<Student>` and `Address` **isolates state from the source**, but if `Student` and `Address` still have setters, the owner of the copy can still mutate them.

For example:

~~~java
List<Student> deepCopy = source.stream()
        .map(Student::deepCopy)
        .toList();

deepCopy.get(0).address.city = "Da Nang"; // Valid if address is mutable
// deepCopy.add(new Student(...));        // Stream.toList() returns an unmodifiable list.
~~~

`Stream.toList()` was introduced in Java 16, and this example runs on JDK 17+. It returns a list that disallows structural modification; **the `Student` and `Address` objects inside the list remain mutable** if you designed them that way.

If an API requires state **not to be changeable through published objects**, consider:
1. Switching to immutable value objects, such as `record StudentSnapshot(String name, String city)` when all components are immutable.
2. Capturing values from mutable objects into new immutable objects.
3. Returning `List.copyOf(snapshotValues)` or an unmodifiable list of those value objects.

**Records are not deeply immutable by default either.** A record holding a `List<MutableStudent>` field or a mutable `Address` can still expose changeable state. With `record StudentSnapshot(String name, String city)`, two immutable `String` components make the example a genuinely independent value snapshot.

## 8. Complete Java 17+ Example: Observing All Four Cases

Create the file **ShallowDeepCopyDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ShallowDeepCopyDemo {
    static final class Address {
        String city;

        Address(String city) {
            this.city = city;
        }

        Address deepCopy() {
            return new Address(city);
        }
    }

    static final class Student {
        String name;
        Address address;

        Student(String name, Address address) {
            this.name = name;
            this.address = address;
        }

        Student deepCopy() {
            return new Student(name, address.deepCopy());
        }
    }

    record StudentSnapshot(String name, String city) {}

    public static void main(String[] args) {
        var source = new ArrayList<Student>();
        source.add(new Student("An", new Address("Hue")));

        // (1) Shallow copy, structurally modifiable.
        var shallow = new ArrayList<>(source);

        // (2) Java 10: unmodifiable structure, elements still shared.
        List<Student> readOnlySnapshot = List.copyOf(source);

        // (3) Unmodifiable view, observes changes to source.
        List<Student> view = Collections.unmodifiableList(source);

        // (4) Copies Student and Address; list returned by toList() is unmodifiable.
        List<Student> deep = source.stream()
                .map(Student::deepCopy)
                .toList();

        // Immutable snapshot consisting of String values.
        List<StudentSnapshot> immutableValues = source.stream()
                .map(s -> new StudentSnapshot(s.name, s.address.city))
                .toList();

        // Mutate nested mutable object of the source element.
        source.get(0).address.city = "Da Nang";

        System.out.println("source city = " + source.get(0).address.city);
        System.out.println("shallow city = " + shallow.get(0).address.city);
        System.out.println("copyOf city = " + readOnlySnapshot.get(0).address.city);
        System.out.println("view city = " + view.get(0).address.city);
        System.out.println("deep city = " + deep.get(0).address.city);
        System.out.println("immutable city = " + immutableValues.get(0).city());

        // Change structure of the source list.
        source.add(new Student("Binh", new Address("Ha Noi")));

        System.out.println("source size = " + source.size());
        System.out.println("shallow size = " + shallow.size());
        System.out.println("copyOf size = " + readOnlySnapshot.size());
        System.out.println("view size = " + view.size());
        System.out.println("deep size = " + deep.size());

        // Compare object identities, not just values.
        System.out.println("same shallow student = "
                + (source.get(0) == shallow.get(0)));
        System.out.println("same copyOf student = "
                + (source.get(0) == readOnlySnapshot.get(0)));
        System.out.println("same deep student = "
                + (source.get(0) == deep.get(0)));
        System.out.println("same deep address = "
                + (source.get(0).address == deep.get(0).address));

        try {
            readOnlySnapshot.add(new Student("Chi", new Address("Hue")));
        } catch (UnsupportedOperationException ex) {
            System.out.println("copyOf add = blocked");
        }

        // Even though adding is blocked, mutable elements can still be edited via copyOf.
        readOnlySnapshot.get(0).address.city = "Nha Trang";
        System.out.println("source after element edit = "
                + source.get(0).address.city);
        System.out.println("deep after element edit = "
                + deep.get(0).address.city);
        System.out.println("immutable after element edit = "
                + immutableValues.get(0).city());

        // Deep copy does not automatically make elements immutable.
        deep.get(0).address.city = "Sai Gon";
        System.out.println("deep changed separately = "
                + deep.get(0).address.city);
        System.out.println("source still = " + source.get(0).address.city);
    }
}
~~~

Compile and run in the directory containing the file using JDK 17 or higher:

~~~bash
javac ShallowDeepCopyDemo.java
java ShallowDeepCopyDemo
~~~

**Exact output:**

~~~text
source city = Da Nang
shallow city = Da Nang
copyOf city = Da Nang
view city = Da Nang
deep city = Hue
immutable city = Hue
source size = 2
shallow size = 1
copyOf size = 1
view size = 2
deep size = 1
same shallow student = true
same copyOf student = true
same deep student = false
same deep address = false
copyOf add = blocked
source after element edit = Nha Trang
deep after element edit = Hue
immutable after element edit = Hue
deep changed separately = Sai Gon
source still = Nha Trang
~~~

### Analysis of Results

1. **Mutating `source.get(0).address.city`:** `shallow`, `readOnlySnapshot`, and `view` see `Da Nang` because all hold references to the same original `Student` and `Address`. `deep` and `immutableValues` retain the value `Hue` from copy time.
2. **Adding `Binh` to `source`:** only `source` and `view` have size 2; `shallow`, `readOnlySnapshot`, and `deep` continue to have size 1. The view tracks source structure; the copies do not.
3. **`==` comparison:** the shallow copy and `copyOf` keep the same `Student` object; the deep copy creates a new `Student` and `Address`.
4. **`readOnlySnapshot.add`:** throws `UnsupportedOperationException` because the list does not support adding elements.
5. **Mutating `readOnlySnapshot.get(0).address.city`:** allowed because the element object is modifiable, and that change shows back up through `source`. A read-only list **does not protect internal element state**.
6. **Mutating an element in `deep`:** can change it to `Sai Gon`, while `source` still keeps `Nha Trang`. A deep copy isolates state from the source without necessarily making data immutable.
7. **`immutableValues`:** holds records consisting only of `String`s from capture time, so it is unaffected by editing the source `Address`.

The example requires no external libraries. `Stream.toList()` and `record` are used appropriately for JDK 17+, without claiming these features existed in Java 10.

## 9. How to Deep-Copy Using Only Features Available Since Java 10?

If the target is code that compiles with **JDK 10** (no `record`, no `Stream.toList()`), you can still create a deep copy with a loop:

~~~java
List<Student> deepMutable = new ArrayList<>();
for (Student student : source) {
    deepMutable.add(student.deepCopy());
}
List<Student> deepReadOnly = List.copyOf(deepMutable);
~~~

The snippet above assumes `Student` has a `deepCopy()` method as in Section 8, with imports `java.util.List` and `ArrayList`. This is an **illustrative snippet**, not a standalone file.

Analysis:
- `new ArrayList<>()` creates a new collection structure.
- Each `student.deepCopy()` creates a new `Student` object and the nested mutable objects that need isolation.
- `List.copyOf(deepMutable)` returns an unmodifiable structure holding **the newly deep-copied objects**.
- Because `Student` in the example is still mutable, `deepReadOnly` still lets callers mutate element object state after retrieving it with `get`. It is independent of `source` but not yet *deeply immutable*.

If an immutable snapshot is needed, construct immutable elements from the start rather than merely wrapping a list with an unmodifiable API.

## 10. Summary Table: All "Unmodifiable," Yet Fundamentally Different

Suppose `source` is an `ArrayList<MutableStudent>` containing elements:

| Creation approach | Add/remove through result | Does `source.add(...)` affect the result? | Does modifying the original `Student` affect the result? |
| --- | --- | --- | --- |
| `new ArrayList<>(source)` | Allowed | No | Yes |
| `List.copyOf(source)` | Not allowed | No, for normal mutable sources | Yes |
| `Collections.unmodifiableList(source)` | Not allowed | Yes | Yes |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Not allowed | No | Yes |
| `source.stream().map(Student::deepCopy).toList()` (JDK 16+) | Not allowed | No | No, if deep copy covers all mutable state needing isolation |
| Snapshot into new immutable objects then `List.copyOf(...)` | Not allowed | No | No, if all published state has been captured as immutable values |

**Note on identity:** If `source` is already an unmodifiable list, `List.copyOf(source)` may reuse the input list object. Do not write `assertNotSame(source, copied)` as a general truth condition for `copyOf`. The table above considers a mutable `ArrayList` source to accurately compare snapshots and views.

**Note on `Map.copyOf` and `Set.copyOf`:** They also do not deep-copy individual elements/keys/values. Furthermore, mutating state affecting `equals` or `hashCode` of **map keys or set elements** can break consistent collection lookups; avoid using keys or elements whose hashing-related state is mutated after insertion into the collection.

## 11. Common Misconceptions

### Misconception 1: "`List.copyOf()` is a deep copy"

No. It creates an unmodifiable list containing **the existing elements**, without arbitrarily cloning each mutable object. To isolate state, you must copy elements and nested references yourself.

### Misconception 2: "`Collections.unmodifiableList()` is a snapshot"

No. When wrapping a modifiable list directly, the view still observes structural changes in the underlying list. If a snapshot whose element count does not change is needed, create a structural copy first or use `List.copyOf` with a normal mutable source.

### Misconception 3: "An unmodifiable list never has changing data"

No. An unmodifiable list disallows structural modification through its API; **mutable elements** can still change state. With a view, the source structure can also change.

### Misconception 4: "`new ArrayList<>(source)` creates brand-new elements"

No. It creates a new list structure while keeping references to the old elements.

### Misconception 5: "Calling `clone()` is the default deep copy method"

No. By default, `Object.clone()` copies an object's fields; reference fields remain references, so the result is usually a shallow copy without additional logic. Using `Cloneable`/`clone()` is not the default choice for explicit copy design in modern Java code. You can use copy constructors, factories, or purpose-built mappers.

### Misconception 6: "Using `record` makes data deeply immutable"

Not always true. A record provides final components per its data model, but if a component points to a mutable object, that object can still be modified. Choose immutable components or copy defensively when building and publishing.

### Misconception 7: "A read-only collection is thread-safe"

No. Unmodifiability and snapshot/deep copy are properties distinct from thread safety. If multiple threads still have paths to mutate elements or a view's source, appropriate synchronization/concurrent design is required. Do not treat `List.copyOf` as a thread-safety promise for arbitrary object graphs.

### Misconception 8: "`List.copyOf` keeps `null` like `new ArrayList<>(source)`"

No. `List.copyOf` rejects `null` in the input. Validate data and decide how to represent missing state before building a snapshot.

## 12. Recommendations by Real-World Scenario

| Need | Usually appropriate option | Caveats |
| --- | --- | --- |
| Only want structural isolation, allowing the resulting list to be modified | `new ArrayList<>(source)` | Still shares mutable elements |
| Want a structural snapshot unmodifiable via the List API (Java 10+) | `List.copyOf(source)` | Shallow copy, not deeply immutable |
| Want a read-only view *tracking the source* | `Collections.unmodifiableList(source)` | If source changes, view changes |
| Want a structural snapshot, but need pre-Java 10 APIs | `Collections.unmodifiableList(new ArrayList<>(source))` | Still a shallow copy |
| Want a copy isolating mutable object state from the source | Copy each element and nested mutable state | Handle all reference branches required by the contract |
| Want to return long-lived immutable data from an API | Snapshot into immutable value objects, unmodifiable collection | Do not leak mutable objects via getters, constructors, or nested references |
| Want to avoid expensive copying when elements are truly immutable | Can keep and share immutable elements | Must clearly understand deep vs. shallow immutability |

### Defensive Copying Principles at API Boundaries

Suppose a service stores internal state and returns a list to a caller:
- Returning `internalList` directly allows callers to modify the list if it is mutable.
- Returning `Collections.unmodifiableList(internalList)` prevents modifications **through the wrapper**, but callers can still observe internal changes later.
- Returning `List.copyOf(internalList)` captures the structure at call time (for a mutable source), but if elements are mutable, callers can mutate **the shared objects** and affect internal state.
- If state must be fully protected, **copy elements and internal mutable state**, then return only immutable values or safe copies under an explicit contract.

Deep copying is not needed all the time: for large data, deep copying has CPU and memory costs. Choose the right level of protection based on **ownership**, immutability requirements, update frequency, and data lifecycle.

## 13. Self-Check Questions

**Question 1.** Does `List.copyOf(source)` create a new `Student` for each `Student` element in `source`?

**Answer:** No. It creates an unmodifiable list containing element references; this is a shallow copy of the contents.

**Question 2.** After creating `view = Collections.unmodifiableList(source)`, if `source.add("B")` is called, does `view` see `"B"`?

**Answer:** Yes, if `view` directly wraps `source` itself: the view reflects the structure of the underlying collection.

**Question 3.** Why does `snapshot.add(x)` fail while `snapshot.get(0).rename("New")` can still succeed?

**Answer:** `List.copyOf` forbids structural modification of the list through its API, but does not make `Student` element objects immutable. The `rename` method mutates `Student` itself.

**Question 4.** Does `new ArrayList<>(source)` isolate the state of a mutable `Address` nested inside `Student`?

**Answer:** No. It only copies the structure and element references, so `Address` can still be shared.

**Question 5.** Does `deep = source.stream().map(Student::deepCopy).toList()` guarantee that `Student` instances in `deep` cannot be modified?

**Answer:** No. `Stream.toList()` returns an unmodifiable list, but the new `Student` objects can still be mutable. Deep copy means independence from the source, not absolute immutability.

**Question 6.** Should you deep-copy `String` by creating a separate new string for each element?

**Answer:** Normally unnecessary. `String` is immutable, so it can be shared safely if the contract only needs to protect string contents.

**Question 7.** Why can `record StudentSnapshot(String name, String city)` in the example serve as an effective immutable snapshot?

**Answer:** It directly stores two immutable `String` values captured from the source, without exposing a mutable `Address` reference. Do not infer that **all** records are deeply immutable.

**Question 8.** Does `List.copyOf` guarantee always returning a list with a new identity distinct from the input?

**Answer:** No. For a suitable unmodifiable input, the implementation may reuse the instance; test values and contracts rather than relying on `==` between two lists.

## 14. End-of-Lesson Takeaways

1. **Shallow copy:** new collection structure but **old element references**; changes to element objects can be seen in multiple places.
2. **Deep copy:** copies objects and nested mutable state needing isolation; there is no single universal default algorithm for arbitrary object graphs.
3. **`List.copyOf` (Java 10):** a structurally unmodifiable list, yet **does not automatically deep-copy elements**; rejects `null`.
4. **`Collections.unmodifiableList`:** a view that disallows modification through the wrapper, yet can observe structural changes in the original collection.
5. **Unmodifiable differs from deeply immutable**; **deep copy differs from deeply immutable**; neither automatically guarantees thread safety.
6. When publishing data through an API, clearly state **snapshot vs. view**, **shallow vs. deep**, and **which parts of state are guaranteed not to change**.

**Still-applicable reference documentation:**
- [Java SE 17 — List.copyOf(Collection)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Java SE 17 — Collections.unmodifiableList(List)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List))
- [Java SE 17 — Stream.toList()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Java SE 17 — List.of(...)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#of(E...))