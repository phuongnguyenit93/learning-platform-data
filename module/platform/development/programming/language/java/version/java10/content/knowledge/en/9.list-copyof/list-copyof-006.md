# Sharing Element References After Copying with `List.copyOf` (Java 10+)

## 1. Objectives and Core Principle

`List.copyOf(Collection<? extends E>)` was added in **Java 10**. The method creates a `List` **that does not support structural modifications via the list API** (*unmodifiable list*) containing the elements present in the source collection at call time. However, **`List.copyOf` does not clone individual element objects**.

If `source` contains a reference to a `Student` object, the list created by `List.copyOf(source)` can hold **the exact same reference to that `Student`**. As a result:
- Modifying the **internal state of `Student`** can be seen through both `source` and the copy.
- Adding, removing, or replacing **element positions in `source`** after copying normally does **not** alter the structure of the copy.
- You cannot call `add`, `remove`, or `set` on the list returned by `List.copyOf`; modification operations throw `UnsupportedOperationException`.
- When elements are immutable objects like `String`, sharing references normally poses no issue regarding element state changes.

This is the distinction between a **shallow copy** of elements and a **deep copy**. `List.copyOf` makes the list unmodifiable through its API, but does not guarantee that every object the list points to is immutable.

This lesson focuses specifically on **reference sharing of elements** under the `List.copyOf` topic, moving from the reference model to a runnable Java 17+ example, the impact on nested objects, and how to protect state at API boundaries. The rules still apply in modern Java.

## 2. Memory Model: Copying a List Differs from Copying Element Objects

Suppose there are two lists:

~~~java
var source = new ArrayList<Student>();
source.add(new Student("An"));

List<Student> copy = List.copyOf(source);
~~~

This is an illustrative snippet inside a method that has imported `java.util.List`, `java.util.ArrayList`, and defined the `Student` class. The complete program is in section 8.

Visualizing the state:

~~~text
source  ──► [ element 0 ] ──► Student("An")
                               ▲
copy    ──► [ element 0 ] ─────┘

source: structurally modifiable
copy:   structurally unmodifiable via List
Student: same object referenced by both
~~~

**Two things not to confuse:**
1. **List objects:** `source` and `copy` are reference variables pointing to lists. With an ordinary mutable `ArrayList` input `source`, `List.copyOf(source)` produces a structurally separate unmodifiable result.
2. **Element objects:** Element references are placed into the resulting list; `List.copyOf` **does not call `new Student(...)`** or a `deepCopy()` function for each element.

When we say `copy` is a *snapshot*, we mean **the sequence of element references at copy time**, not the deep state of every object frozen forever.

### Using `==` to Observe Element Identity

~~~java
Student student = new Student("An");
var source = new ArrayList<Student>();
source.add(student);

var copy = List.copyOf(source);
System.out.println(source.get(0) == copy.get(0)); // true
~~~

`==` on two reference variables checks **same object** (*reference identity*). A `true` result shows that both slots in the two lists point to **that very `Student`**.

Conversely, `equals()` may check value equality depending on how the class implements it. Two different objects can still have `equals() == true`. Therefore, to check reference sharing in this lesson, `==` is more direct and clearer than `equals()`.

## 3. Modifying Element State: Both Lists See It

Suppose `Student` is mutable:

~~~java
static final class Student {
    String name;

    Student(String name) {
        this.name = name;
    }
}
~~~

Below is an illustrative snippet placed inside a method where the `Student` type is accessible:

~~~java
var source = new ArrayList<Student>();
source.add(new Student("An"));

var copy = List.copyOf(source);
source.get(0).name = "Binh";

System.out.println(source.get(0).name); // Binh
System.out.println(copy.get(0).name);   // Binh
~~~

Because `source.get(0)` and `copy.get(0)` return the same `Student` object, changing the `name` field affects **that object**, not the list structure. Consequently, both positions observe the new name.

Reversing the operation works as well:

~~~java
copy.get(0).name = "Chi";
System.out.println(source.get(0).name); // Chi
~~~

Here `copy.get(0).name = "Chi"` **is not a list modification**. It simply reads the element and then modifies the state of the mutable object that element points to. There is no `UnsupportedOperationException` from `List.copyOf` for that field assignment; mutability permission comes from the `Student` class design and field or setter visibility.

**Conclusion:** *unmodifiable list* does not mean *immutable elements*. If an API exposes a list containing mutable objects, callers can mutate the shared objects and affect the state of other components.

## 4. Modifying Source Structure: The Copy Keeps Old References

Distinguish **mutating the element object itself** from **replacing the object at a position in the list**.

~~~java
var first = new Student("An");
var source = new ArrayList<Student>();
source.add(first);

var copy = List.copyOf(source);

// Replace the reference at position 0 in the source list:
source.set(0, new Student("Binh"));

System.out.println(source.get(0).name); // Binh
System.out.println(copy.get(0).name);   // An
System.out.println(copy.get(0) == first); // true
~~~

When `source.set(0, ...)` runs:
- The source list changes **the reference at position 0** to a new `Student` object.
- The `copy` list still holds **the original reference** to `first`.
- Therefore `copy.get(0).name` remains `An`, unless the `first` object itself is modified elsewhere.

Similarly, when adding or removing elements in a mutable source list:

~~~java
var source = new ArrayList<String>();
source.add("A");

var copy = List.copyOf(source);
source.add("B");

System.out.println(source); // [A, B]
System.out.println(copy);   // [A]
~~~

`copy` does not automatically receive the new element. This kind of structural modification of the source **is not reflected** in the snapshot created by `List.copyOf` from a standard mutable list.

This is the fundamental difference: **mutating an object referenced by both is seen by both; changing a reference inside the source collection changes only the source**.

## 5. Forbidding List Modification Does Not Mean Forbidding Element Modification

Every collection returned by `List.copyOf` does not support structural modification operations through the `List` API:

~~~java
var source = new ArrayList<Student>();
source.add(new Student("An"));
var copy = List.copyOf(source);

// copy.add(new Student("Binh")); // Syntactically/type valid,
// but throws UnsupportedOperationException at runtime.

// copy.set(0, new Student("Chi")); // Also throws UnsupportedOperationException.

// copy.remove(0); // Also throws UnsupportedOperationException.
~~~

However:

~~~java
copy.get(0).name = "Minh"; // May be valid if Student.name is allowed to be modified
~~~

There is no contradiction:
- `copy.set(0, replacement)` tries to **change the element stored at position 0**, which is forbidden.
- `copy.get(0).name = "Minh"` only **changes the state of the object that position 0 points to**, without changing the list structure.

If `Student` is designed to be immutable (no fields or APIs allowing state mutation after creation), modifying `name` would not be valid. Yet in that case **the immutability comes from the `Student` class**, not from `List.copyOf`.

Additional note: `List.copyOf` does not accept a `null` source collection or `null` elements inside the source; those cases raise `NullPointerException`. This is an API precondition, unrelated to shallow versus deep copying.

## 6. Nested References: Shallow Copy Extends to Child Objects

An element object may hold references to other mutable objects, for instance `Student` holding `Address`:

~~~java
static final class Address {
    String city;
    Address(String city) { this.city = city; }
}

static final class Student {
    String name;
    Address address;

    Student(String name, Address address) {
        this.name = name;
        this.address = address;
    }
}
~~~

This is an illustrative type model; the full code is in section 8.

If both `source` and `copy` reference the same `Student`, they can also observe the same `Student.address`:

~~~java
var source = new ArrayList<Student>();
source.add(new Student("An", new Address("Hue")));

var copy = List.copyOf(source);
source.get(0).address.city = "Da Nang";

System.out.println(copy.get(0).address.city); // Da Nang
~~~

`List.copyOf` does not traverse the object graph to create a new `Student` or a new `Address`. It only records element references at the `List` level.

**An easily overlooked point:** even if the `Student` class uses `final Address address`, the `address` field cannot point to a different `Address` after initialization, yet **the `Address` object itself can still be mutable**. Likewise, a `record` containing a mutable `Address` does not automatically become deeply immutable.

Ask whether **the state the API intends to protect** resides only in the list, in the element objects, or deeper inside fields of the element objects.

## 7. Comparing `List.copyOf`, Copy Constructor, and Unmodifiable View

Given the same mutable source collection, common approaches have different consequences:

| Creation approach | Modify structure via result? | Source structural edits affect result? | Mutating original element object affects result? |
| --- | --- | --- | --- |
| `new ArrayList<>(source)` | Yes | No | Yes |
| `List.copyOf(source)` | No | No | Yes |
| `Collections.unmodifiableList(source)` | No | **Yes** | Yes |
| `Collections.unmodifiableList(new ArrayList<>(source))` | No | No | Yes |

Explanation:
- **`new ArrayList<>(source)`** creates a new **modifiable** list structure, while shallow-copying element references.
- **`List.copyOf(source)`** captures element references into an **unmodifiable** list; when the source is a mutable `ArrayList`, subsequent structural changes do not change the snapshot.
- **`Collections.unmodifiableList(source)`** only creates a **view** wrapping `source` itself. If other code adds/removes/replaces elements in `source`, the view reflects the new structure.
- **`Collections.unmodifiableList(new ArrayList<>(source))`** wraps a structural copy, does not track the source structure, yet still **shares elements**.

`List.copyOf` and `Collections.unmodifiableList` are often informally referred to together as "read-only lists," but **snapshot and view are two different contracts**.

Small example:

~~~java
var source = new ArrayList<String>();
source.add("A");

var snapshot = List.copyOf(source);
var view = Collections.unmodifiableList(source);

source.set(0, "B");
source.add("C");

System.out.println(snapshot); // [A]
System.out.println(view);     // [B, C]
~~~

The `set` and `add` statements change the structure or element at a position in `source`. The view tracks `source`; the snapshot retains the references captured at call time.

## 8. Standalone Java 17+ Program: Checking References, Mutating Objects, and Replacing Elements

Create the file **ListCopyOfReferencesDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class ListCopyOfReferencesDemo {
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
        final String id;
        String name;
        final Address address;

        Student(String id, String name, Address address) {
            this.id = id;
            this.name = name;
            this.address = address;
        }

        Student deepCopy() {
            return new Student(id, name, address.deepCopy());
        }
    }

    record StudentSnapshot(String id, String name, String city) {}

    public static void main(String[] args) {
        var source = new ArrayList<Student>();
        var original = new Student("01", "An", new Address("Hue"));
        source.add(original);

        List<Student> snapshot = List.copyOf(source);
        List<Student> shallow = new ArrayList<>(source);
        List<Student> view = Collections.unmodifiableList(source);

        System.out.println("same list = " + (source == snapshot));
        System.out.println("same student = "
                + (source.get(0) == snapshot.get(0)));
        System.out.println("same address = "
                + (source.get(0).address == snapshot.get(0).address));

        // Mutate the state of the shared Student and Address.
        original.name = "Binh";
        original.address.city = "Da Nang";
        System.out.println("source name = " + source.get(0).name);
        System.out.println("snapshot name = " + snapshot.get(0).name);
        System.out.println("snapshot city = " + snapshot.get(0).address.city);

        // Change references in the source structure.
        source.set(0, new Student("02", "Chi", new Address("Ha Noi")));
        source.add(new Student("03", "Dung", new Address("Hue")));

        System.out.println("source size = " + source.size());
        System.out.println("snapshot size = " + snapshot.size());
        System.out.println("view size = " + view.size());
        System.out.println("source first = " + source.get(0).name);
        System.out.println("snapshot first = " + snapshot.get(0).name);
        System.out.println("view first = " + view.get(0).name);

        // Another shallow copy also keeps the same old Student.
        snapshot.get(0).name = "Minh";
        System.out.println("shallow first = " + shallow.get(0).name);
        System.out.println("source first after edit = " + source.get(0).name);

        // Deep copy according to the Student/Address model.
        var deepMutable = new ArrayList<Student>();
        for (var student : snapshot) {
            deepMutable.add(student.deepCopy());
        }
        List<Student> deepReadOnly = List.copyOf(deepMutable);

        // Capture data into value objects consisting of immutable Strings.
        List<StudentSnapshot> immutableValues = snapshot.stream()
                .map(s -> new StudentSnapshot(s.id, s.name, s.address.city))
                .toList();

        snapshot.get(0).address.city = "Nha Trang";
        System.out.println("snapshot city now = "
                + snapshot.get(0).address.city);
        System.out.println("deep city = "
                + deepReadOnly.get(0).address.city);
        System.out.println("immutable city = "
                + immutableValues.get(0).city());
        System.out.println("same deep student = "
                + (snapshot.get(0) == deepReadOnly.get(0)));

        try {
            snapshot.set(0, new Student("04", "Hoa", new Address("Hue")));
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot set = blocked");
        }

        try {
            List.copyOf(Arrays.asList("A", null));
        } catch (NullPointerException ex) {
            System.out.println("copyOf null element = rejected");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac ListCopyOfReferencesDemo.java
java ListCopyOfReferencesDemo
~~~

**Exact output:**

~~~text
same list = false
same student = true
same address = true
source name = Binh
snapshot name = Binh
snapshot city = Da Nang
source size = 2
snapshot size = 1
view size = 2
source first = Chi
snapshot first = Binh
view first = Chi
shallow first = Minh
source first after edit = Chi
snapshot city now = Nha Trang
deep city = Da Nang
immutable city = Da Nang
same deep student = false
snapshot set = blocked
copyOf null element = rejected
~~~

### Explanation of Output Groups

1. **`same list = false`:** because `source` in the example is a mutable `ArrayList`, while `snapshot` is a structurally separate unmodifiable result. Do not conclude that every `List.copyOf(input)` must return a new instance for every kind of input.
2. **`same student = true`:** the copy retains the same original `Student`, without creating a new element.
3. **`same address = true`:** because the list retains the same `Student`, the nested `Address` object is also still a shared object.
4. **Mutating `original`:** the `name` and `city` values observed through `snapshot` change as well.
5. **`source.set` and `source.add`:** `source` and `view` see the new structure, while `snapshot` keeps the one original element `original`.
6. **Mutating through `snapshot.get(0)`:** the new name `Minh` appears in the shallow copy `shallow` because they share `original`, but does not affect the object at `source.get(0)` after the source was `set` to a new object.
7. **`deepReadOnly`:** copies both `Student` and `Address`, so changing `Address` in the shallow copy does not change `deepReadOnly`.
8. **`immutableValues`:** stores `String` values into `StudentSnapshot` records instead of exposing mutable `Student` or `Address`, thus representing an independent value snapshot.
9. **`snapshot.set`:** `UnsupportedOperationException` confirms you cannot replace an element at a list position via the `snapshot` API.
10. **`List.copyOf` with `null`:** throws `NullPointerException` per the API contract.

This is a **Java 17+** example because `record` and `Stream.toList()` were supported in versions after Java 10. The `List.copyOf` operations, reference comparisons, and object copying remain applicable from Java 10 onward.

## 9. How to Create Independent Copies When State Must Be Protected

`List.copyOf(source)` is suitable when you want to **capture structure** while accepting element sharing, especially if elements are already immutable. When you want an API whose data cannot be modified from the outside, determine **which mutable objects must be isolated**.

### Approach A — Copy Each Element, Including Nested Mutable State

Assuming the `Student` class has `deepCopy()` as in the program in section 8:

~~~java
var independent = new ArrayList<Student>();
for (var student : source) {
    independent.add(student.deepCopy());
}
List<Student> result = List.copyOf(independent);
~~~

This is an illustrative snippet inside a method, not a standalone runnable program.

Step order:
1. Iterate over the source collection.
2. Create a new `Student` for each element.
3. Inside `Student.deepCopy()`, create a new `Address` or other mutable objects that need separation.
4. Use `List.copyOf` to prevent modifying the **structure** of the resulting list.

**Result:** `result` does not share `Student` and `Address` with the source in this model, yet those new `Student` instances are still mutable. Anyone holding `result` could still write `result.get(0).name = ...` if access allows. **Deep copy does not mean deep immutability.**

### Approach B — Capture Data into Truly Immutable Value Objects

In JDK 17+, you can define:

~~~java
record StudentSnapshot(String id, String name, String city) {}
~~~

Then:

~~~java
List<StudentSnapshot> safe = source.stream()
        .map(s -> new StudentSnapshot(s.id, s.name, s.address.city))
        .toList();
~~~

`safe` contains only `String` values and holds no references to mutable `Student` or `Address`. `Stream.toList()` returns an unmodifiable list, and each `StudentSnapshot` in this model has immutable `String` components.

**Do not generalize** that every `record` is deeply immutable: a record containing a mutable `Address` or `List<MutableStudent>` component can still expose mutable state.

### Approach C — Share References When Elements Are Truly Immutable

Example:

~~~java
var source = new ArrayList<String>();
source.add("A");

var copy = List.copyOf(source);
source.set(0, "B");

System.out.println(source); // [B]
System.out.println(copy);   // [A]
~~~

Because `String` is immutable, a shared `String` reference cannot lead to "editing the string's content" after creation. Replacing `source[0]` with another string **changes the reference in the source list**, so it does not change `copy`.

There is no need to deep-copy `String` by allocating new `String` objects for state isolation; the string object itself already disallows content modification.

## 10. Special Condition: `List.copyOf` Does Not Guarantee Creating a New List Instance

With a mutable `ArrayList` `source` as in the main examples, you can rely on the result not being affected by subsequent `add`, `set`, or `remove` calls on the source. However, with an input that is already a suitable unmodifiable list, **`List.copyOf` may not create a new list object**.

~~~java
List<String> original = List.of("A", "B");
List<String> copy = List.copyOf(original);

// Do not rely on the expression original == copy to test the contract.
System.out.println(copy); // [A, B]
~~~

Do not write tests requiring `copy != original` in all cases. Java only promises the behavior of an unmodifiable list containing the appropriate elements; identity of the resulting instance is not an API goal.

**Distinguish two levels of identity:**
- **Identity of the resulting list itself:** not guaranteed by `List.copyOf` to always be new.
- **Identity of each element object:** not copied by `List.copyOf`; the same element object can appear in multiple lists.

The `source.get(0) == copy.get(0)` checks in this lesson observe **element objects**, rather than using list identity to conclude whether elements were cloned.

## 11. Common Mistakes When Understanding `List.copyOf`

| Claim or code | What is wrong? | Correct understanding |
| --- | --- | --- |
| "`List.copyOf` deep-copies all elements." | The API does not clone element objects. | The result holds element references; copy per model if isolation is needed. |
| "If `add` is disallowed, then `Student` is immutable too." | Mutating an object is not a list structural modification. | Design `Student` to be immutable, or copy defensively. |
| "Mutating `source.get(0).name` does not affect `copy`." | Both lists can share the same `Student` at that position. | Mutating a shared object can be observed in both. |
| "`source.set(0, replacement)` will change `copy.get(0)`." | It only changes the reference in the source list. | The snapshot still points to the old object. |
| "`Collections.unmodifiableList(source)` is a copy." | It is a view wrapping the source directly. | If the source changes structure, the view reflects the changes. |
| "`copy == source` is always false." | `List.copyOf` can reuse an unmodifiable input list. | Do not rely on list identity to verify a new instance was created. |
| "A `final` field holding an `Address` means the address is immutable." | `final` prevents reassigning the field reference, not mutating `Address` state. | Need an immutable `Address` or a defensive copy. |
| "`List.copyOf` handles `null` like `new ArrayList<>(source)`." | `List.copyOf` rejects `null` elements. | Check/remove `null` per contract before calling. |
| "An unmodifiable result is definitely thread-safe." | Thread safety is independent of whether the list and element objects can be modified. | Protect shared mutable data and have an appropriate synchronization strategy. |

**Note on `Set.copyOf`/`Map.copyOf`:** These two Java 10 APIs also do not deep-copy elements, keys, or values. In particular, for `Map` keys or `Set` elements, do not mutate fields affecting `equals()`/`hashCode()` after placing them into hash-based collections, as that can break lookup correctness.

## 12. Choosing an Implementation When Exposing Data from an API

Suppose a service manages an internal `List<Student>`. Each way of returning data implies a different degree of sharing:

**Returning the source directly:**

~~~java
return internalStudents;
~~~

Callers can modify the structure of `internalStudents` if the reference has a mutable collection type; they can also mutate individual elements if they are mutable.

**Returning an unmodifiable view of the source:**

~~~java
return Collections.unmodifiableList(internalStudents);
~~~

Blocks structural modifications *through the view*, but callers can observe later structural changes to `internalStudents`; mutable elements are still shared.

**Returning `List.copyOf` of the source:**

~~~java
return List.copyOf(internalStudents);
~~~

Creates a structural snapshot of element references at call time, disallowing structural modifications through the result; mutable `Student` objects can still be shared with internal state.

**Returning isolated data without exposing mutable objects:**

~~~java
return internalStudents.stream()
        .map(s -> new StudentSnapshot(s.id, s.name, s.address.city))
        .toList();
~~~

This applies the `StudentSnapshot` type from section 9 in JDK 17+. The result contains captured `String` values, so modifying internal `Student` or `Address` later does not alter the published values.

The optimal choice depends on **the ownership contract**, update requirements, object graph size, copying cost, data consistency, and thread-safety requirements. Do not unconditionally deep-copy large data when elements are already genuinely immutable; conversely, do not expose mutable references if callers are not allowed to alter internal data.

## 13. Self-Check Questions

**Question 1.** After `var copy = List.copyOf(source);`, if `source.get(0)` is a mutable `Student` object, can `copy.get(0) == source.get(0)` be `true`?

**Answer:** Yes, and when the source list contains that element without having replaced the reference at index 0, both expressions typically retrieve the exact same object. `List.copyOf` does not deep-copy elements.

**Question 2.** Why can `copy.get(0).name = "Binh"` succeed, whereas `copy.set(0, new Student(...))` throws an exception?

**Answer:** The first statement mutates the state of the retrieved mutable object without changing the list structure. The second attempts to replace an element at a position in an unmodifiable list.

**Question 3.** After `source.set(0, anotherStudent)`, does `copy.get(0)` automatically point to `anotherStudent`?

**Answer:** No, if `copy` is a snapshot created from a mutable `ArrayList` before the `set`. It retains the reference to the object captured at copy time.

**Question 4.** What is the difference between `List.copyOf(source)` and `Collections.unmodifiableList(source)` when `source.add(x)` is called?

**Answer:** With a mutable source, `List.copyOf` keeps the structure at call time; the direct view `Collections.unmodifiableList(source)` observes changes to the source structure.

**Question 5.** Does `List.copyOf(source)` create a new `Address` inside each `Student`?

**Answer:** No. It only takes `Student` references; if `Student` holds a mutable `Address`, that object can continue to be shared.

**Question 6.** Does a deep copy automatically turn elements into immutable objects?

**Answer:** No. It can create new mutable objects independent of the source. For deep immutability, value objects and exposed components must be designed as immutable or have appropriate defensive copies performed.

**Question 7.** With `List<String>`, why is sharing element references generally safer?

**Answer:** `String` is immutable; there is no operation that edits the contents of a shared string object. Replacing an element in the source changes the reference inside the source list, without modifying the old object in the snapshot.

**Question 8.** Can you rely on `List.copyOf(source) != source` for every source to verify a new copy was created?

**Answer:** No. The API can reuse an input list that is already suitably unmodifiable. Verify contract and content rather than using list identity as a general criterion.

## 14. End-of-Lesson Takeaways

1. **`List.copyOf` creates an unmodifiable list containing element references, without deep-copying element objects.**
2. **Mutating a shared element object** can be reflected in both the source and the snapshot.
3. **Adding, removing, or replacing positions in a mutable source list** does not alter an already-created snapshot.
4. **`Collections.unmodifiableList(source)` is a view**, different from the snapshot of `List.copyOf(source)`; both can still share mutable elements.
5. To isolate state, you must **copy each element and nested mutable object**, or publish **immutable value objects** captured from the source.
6. Do not equate *unmodifiable list*, *deep copy*, *deep immutability*, and *thread safety*. These are distinct properties that must be ensured according to the specific contract.

**Currently applicable references:**
- [Java SE 17 — `List.copyOf(Collection)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).
- [Java SE 17 — `Collections.unmodifiableList(List)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)).
- [Java SE 17 — `ArrayList(Collection)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ArrayList.html#%3Cinit%3E(java.util.Collection)).
- [Java SE 17 — `Stream.toList()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#toList()).