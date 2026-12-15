# Java 10 – Distinguishing Unreassignable Variables from Immutable Objects

> **Topic:** Java 10 → `var` Fundamentals → Distinguishing unreassignable variables from immutable objects. This lesson uses knowledge still valid in modern Java; complete examples run on Java 17 or later. `var` and `List.copyOf` were introduced in Java 10; `final`, `String`, and immutability principles existed earlier; `record` (Java 16) is used as a modern example to clarify concepts.

## 1. Objectives

After this lesson, you will be able to:

1. Explain three concepts separately: **type inference** (`var`), **non-reassignable variable** (`final`), and **unchanging object state** (immutability).
2. Distinguish **reference reassignment** from **mutating the referenced object** (`object mutation`).
3. Identify the guarantees provided by `String`, arrays, `List.of`, `List.copyOf`, and `Collections.unmodifiableList`.
4. Design data-holding classes toward immutability by defending inputs/outputs and preventing state modification through aliases.
5. Understand the implications for `final var`, lambdas, `record`, concurrency, and domain APIs.

## 2. Three independent concepts: `var`, `final`, and immutable

| Concept | Applies to | Actually guarantees | Does not guarantee |
| --- | --- | --- | --- |
| `var` | Java 10+ local variable declarations with an initializer | Compiler **infers the static type** from the initial assignment expression | Does not lock the variable, does not make the object immutable |
| `final` on a variable | Local variables, parameters, fields | Once validly assigned, cannot **assign another value/reference** to that variable itself | Does not prevent mutating the object the reference points to |
| Immutable object | Design and contract of an **object** | Observable state does not change after creation | Does not arise automatically merely from `final` on a field |
| Unmodifiable collection | Collection API | Cannot structurally modify the collection through that collection API | Not necessarily deep immutable, not necessarily detached from its source |

Short examples:

~~~java
var n = 10;             // infers int; n = 20 is still allowed
final var limit = 10;   // infers int and cannot be reassigned

var text = "A";         // String is immutable, yet variable text can be assigned another reference
text = "B";             // valid

final var names = new java.util.ArrayList<String>();
names.add("An");       // valid: mutates the object's contents
// names = new java.util.ArrayList<>(); // INVALID: reassigning a final variable
~~~

**Core idea:** The properties of a **variable** and the properties of an **object** are two independent axes. A variable can be locked against reassignment while its underlying object remains mutable; a variable can be reassignable even while pointing to an immutable object.

## 3. What is a reference and what happens upon reassignment?

For objects in Java, a reference-type variable holds a **reference value** pointing to the object, not the entire object itself. Variable assignment and mutating method calls have different effects:

~~~java
var labels = new java.util.ArrayList<>(java.util.List.of("A"));
var alias = labels;                // both variables point to the same list

labels.add("B");                   // mutates the same object
System.out.println(alias);       // [A, B]

labels = new java.util.ArrayList<>(); // only labels points to another object
System.out.println(alias);       // [A, B]
System.out.println(labels);      // []
~~~

Mental diagram:

~~~text
Initially:
labels ─┐
        ├──> ArrayList #1 ["A"]
alias  ─┘

After labels.add("B"):
labels ─┐
        ├──> ArrayList #1 ["A", "B"]
alias  ─┘

After labels = new ArrayList<>():
labels ───> ArrayList #2 []
alias  ───> ArrayList #1 ["A", "B"]
~~~

Choosing `final var labels = ...` forbids the final **reassignment** step, yet still allows `labels.add("B")` if the object is a modifiable list.

For **primitive types** such as `int`, the variable holds the primitive value directly and does not point to an object. `final int count = 2;` cannot be assigned `count = 3;`; there is no "internal object content" to mutate through this variable.

### 3.1. `var` is static type inference, not dynamic typing

~~~java
var count = 10;            // int
count = 11;               // valid
// count = "eleven";       // DOES NOT compile: String cannot be assigned to int

var values = java.util.List.of("x"); // inferred type: List<String>
values = new java.util.ArrayList<>(values); // valid: both are List<String>
values.add("y");            // valid after the variable points to an ArrayList
~~~

On the line `values = new ArrayList<>(values)`, **the declared type of the variable does not change**; only the referenced object changes. Initially `List.of` returns an unmodifiable list, and later the variable is assigned a modifiable list. Thus you cannot determine an object's immutability merely by seeing the keyword `var`.

### 3.2. `final var` combines two distinct rules

`final var items = new ArrayList<String>();` both instructs the compiler to infer type `ArrayList<String>` and forbids reassigning `items`. Elements of `items` can still be added or removed.

`final` does not make `var` infer an interface such as `List<String>`; the inferred type still depends on the initializer expression. When you want to guarantee that code depends only on the `List` interface, use `final List<String> items = new ArrayList<>();`. Use an explicit type when it makes the API contract easier to understand.

`var` is permitted only in certain **local variable** declarations that have an initializer expression (including loop variables and `try-with-resources` resources). Do not use `var` as a field type, method return type, or regular method parameter type. Forms like `var x;` and `var x = null;` are invalid because they lack an inferable type. These remain restrictions to remember in modern Java.

## 4. `final` locks variable reassignment, not object state

### 4.1. Case of a mutable object

~~~java
final var queue = new java.util.ArrayList<>(java.util.List.of("A"));
queue.add("B");          // OK: calls a method that modifies ArrayList contents
queue.set(0, "X");       // OK: replaces element
System.out.println(queue); // [X, B]

// queue = new java.util.ArrayList<>(); // compile error: queue is final
~~~

A `final` variable is a stable reference, not a "frozen" object. The same applies to fields:

~~~java
class Counter {
    private final java.util.List<Integer> history = new java.util.ArrayList<>();

    void add(int value) {
        history.add(value);  // valid: final field still points to the same List, List changes contents
    }
}
~~~

Having no setter for a field and declaring it `final` is still not enough to conclude a `Counter` instance is immutable: calling `add` changes observable state.

### 4.2. Case of an immutable object with a reassignable variable

~~~java
var label = "Java"; // String is immutable
label = label.concat(" 10");
System.out.println(label); // Java 10
~~~

`concat` does not modify the old `String` object; it returns a `String` representing the result. The statement `label = ...` updates the variable's reference. If declared as `final var label = "Java";`, you can still call `label.concat(" 10")`, yet you cannot assign the result back to `label`; keeping the result requires a new variable.

Familiar value types designed as immutable include `String`, `Integer`, `BigInteger`, `LocalDate`, and `Instant`. These are examples of immutability **by class contract**, independent of whether the reference variable is marked `final`.

### 4.3. `final` with arrays

~~~java
final int[] digits = {1, 2};
digits[0] = 9;                            // OK
System.out.println(java.util.Arrays.toString(digits)); // [9, 2]

// digits = new int[] {3, 4};            // DOES NOT compile
~~~

A Java array is an object mutable by index, even if the reference variable is declared `final`. When storing an array inside an immutable class, you must copy it on both input and output (see section 7).

### 4.4. Scope of `final`'s guarantee

- **Local variables:** Cannot be reassigned once initialized according to compiler rules. A `final` variable declared without an initializer can still be assigned **exactly once on every valid control-flow path** before use; `final var`, however, needs an initializer to infer the type.
- **Method parameters:** `final` forbids reassigning the parameter inside the body, yet does not forbid mutating the passed object. Java's parameter-passing mechanism remains **pass-by-value**, meaning the reference value is copied into the parameter variable.
- **Fields:** `final` requires the field to be assigned during object construction per language rules. If the field holds a mutable object, that object's state can still change.
- **`final` class/method:** This keyword also means "cannot be subclassed" for a class or "cannot be overridden" for a method; that is a separate rule and does not mean every object of the class becomes immutable.

## 5. Unmodifiable collections, immutable collections, and defensive copies

This is the most common source of confusion when combining `final var` with List/Set/Map.

### 5.1. Modifiable collection

~~~java
final var items = new java.util.ArrayList<>(java.util.List.of("A"));
items.add("B");
items.remove("A");
System.out.println(items); // [B]
~~~

The variable `items` cannot be reassigned, yet the collection still supports mutating operations.

### 5.2. `List.of` – structurally unmodifiable list

~~~java
var items = java.util.List.of("A", "B");
// items.add("C");  // throws UnsupportedOperationException at runtime
items = java.util.List.of("C"); // valid: variable is not final
~~~

`List.of` was introduced in Java 9, and this API remains very useful in modern Java. It creates a list that forbids adding, removing, or replacing elements; it also rejects `null` elements. The variable `items` itself remains **reassignable** if not `final`. Do not confuse a runtime `UnsupportedOperationException` on content modification with a **compile error** on reassigning a `final` variable.

### 5.3. `Collections.unmodifiableList` is a read-only view, not a guaranteed snapshot

~~~java
var source = new java.util.ArrayList<>(java.util.List.of("A"));
var view = java.util.Collections.unmodifiableList(source);
source.add("B");

System.out.println(view); // [A, B]
~~~

You cannot successfully call `view.add(...)`, yet anyone holding the `source` reference can still modify the backing list and the change **shows up in the view**. "Cannot modify through the view" does not mean "the contents stay constant forever."

### 5.4. `List.copyOf` – structurally unmodifiable copy (Java 10)

~~~java
var source = new java.util.ArrayList<>(java.util.List.of("A"));
var snapshot = java.util.List.copyOf(source);
source.add("B");

System.out.println(source);   // [A, B]
System.out.println(snapshot); // [A]
~~~

`List.copyOf` is useful for preventing **structural** changes to a mutable source collection from affecting the published list. Java 10 also provides `Set.copyOf` and `Map.copyOf`; this trio remains standard in modern Java.

Exact notes:

- The `copyOf` methods return collections unmodifiable via standard APIs and reject `null` in the source/contained values. They **do not deep-copy** element objects.
- If the input is already a suitable unmodifiable collection, the implementation may reuse the object, so do not rely on new object identity such as `snapshot != source`.
- `Set.copyOf` does not guarantee iteration order and may collapse duplicate elements; `Map.copyOf` does not guarantee iteration order. Rely on ordering only when the public API promises it.
- Calling `List.copyOf(source)` and then attempting to mutate `snapshot` via `add`/`set`/`remove` throws `UnsupportedOperationException`.
- For collections holding **mutable elements**, a structural snapshot still does not mean the state of the entire object graph is immutable.

### 5.5. Objects inside an unmodifiable List can still be mutated

~~~java
final class UserProfile {
    private String name;
    UserProfile(String name) { this.name = name; }
    void rename(String newName) { name = newName; }
    @Override public String toString() { return name; }
}

var profile = new UserProfile("An");
var users = java.util.List.of(profile);
profile.rename("Binh");

System.out.println(users); // [Binh]
~~~

`users.add(...)` is disallowed, yet `profile.rename(...)` still changes the state of the existing element. The same holds for `List.copyOf`: it keeps **element references**, rather than making deep copies of each object.

If genuinely immutable data is needed, prefer lists of inherently immutable elements (such as `String` or properly designed records), or create immutable copies of each element before finalizing the list. Distinguish clearly between "structural collection unmodifiability" and "deep data immutability."

### 5.6. API selection table by need

| Declaration | Can reassign variable? | Modify collection via variable? | Do source changes appear? |
| --- | --- | --- | --- |
| `var xs = new ArrayList<String>()` | Yes | Yes | Same collection if variables are aliases |
| `final var xs = new ArrayList<String>()` | No | Yes | Yes if modified via an alias |
| `var xs = List.of("A")` | Yes | No | No mutable source passed in |
| `final var xs = List.copyOf(source)` | No | No | No for structural changes after copying from a mutable source |
| `final var xs = Collections.unmodifiableList(source)` | No | Not via view | **Yes**, if source is modified |

The last column refers to **collection structure and element positions**, without claiming every element object is deeply immutable.

## 6. What makes an object truly immutable?

From an API design perspective, an object is considered immutable if its own observable state **does not change after successful creation**. Exact implementation details can be subtle, yet you should preserve these invariants:

1. Establish complete state upon initialization.
2. Provide no methods that mutate existing state.
3. Do not directly expose mutable internal references; getters must not let callers modify internal state.
4. Copy mutable data received from outside if it must be stored, and copy mutable data when returning it if necessary.
5. For collection fields, check the **mutability of each element**; `List.copyOf` is not a deep copy.
6. Protect invariants such as `null` checks, valid values, and unvarying constraints. Do not let the `this` reference escape the constructor before state is complete.
7. Prefer `private final` fields and classes that cannot be arbitrarily subclassed when inheritance could break the immutability contract.

### 6.1. Example of an immutable class with immutable elements

~~~java
import java.util.List;
import java.util.Objects;

public final class ProductSnapshot {
    private final String id;
    private final List<String> tags;

    public ProductSnapshot(String id, List<String> tags) {
        this.id = Objects.requireNonNull(id);
        this.tags = List.copyOf(Objects.requireNonNull(tags));
    }

    public String id() { return id; }
    public List<String> tags() { return tags; }
}
~~~

Explanation:

- `String` is inherently immutable; there is no setter for `id`.
- `tags` is locked via `List.copyOf` so callers cannot modify structure through the list passed into the constructor. The list returned by the getter cannot be modified.
- Since elements have type `String`, which is immutable, there is no risk of callers invoking a method that alters individual element contents.
- If `List<String>` were changed to `List<MutableItem>`, this pattern would **no longer suffice**: you would need to snapshot each `MutableItem` into an appropriate immutable data type.

### 6.2. With arrays, copy both on input and on output

~~~java
public final class Packet {
    private final byte[] payload;

    public Packet(byte[] input) {
        this.payload = input.clone(); // breaks alias with caller's array
    }

    public byte[] payload() {
        return payload.clone(); // caller cannot mutate internal array via getter
    }
}
~~~

If the constructor wrote `this.payload = input;`, the caller could modify `input[0]` after creating `Packet`. If the getter returned `payload` directly, the caller could do `packet.payload()[0] = 9;`. `final` on the field locks only the **array reference**, not individual slots. Calling `clone()` on a primitive array copies the byte contents, which is appropriate here.

### 6.3. `record` does not automatically provide deep immutability

Java 16 introduced `record` to the language. A record has unreassignable component fields, yet a reference to a mutable collection can still point to a mutable object:

~~~java
record UnsafeTeam(java.util.List<String> members) {}

var input = new java.util.ArrayList<>(java.util.List.of("An"));
var team = new UnsafeTeam(input);
input.add("Binh");
System.out.println(team.members()); // [An, Binh]
~~~

A better design:

~~~java
record SafeTeam(java.util.List<String> members) {
    SafeTeam {
        members = java.util.List.copyOf(members);
    }
}
~~~

In the record's compact canonical constructor, the `members` parameter is replaced with an unmodifiable copy before Java initializes the component field. For `List<String>`, this is an appropriate structure to share; for mutable element objects, you must still copy them or design the elements to be immutable. `record` is a helpful example on modern JDKs, **not a new feature specific to Java 10**.

## 7. Complete, compilable, and runnable Java 17+ example

Save the following code as **`FinalVsImmutable.java`**. The program demonstrates ten scenarios: `final var` still allowing object mutation, reassignable `var`, immutable `String`, view vs. snapshot, mutable elements, defensive copy, record, array, and lambda.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class FinalVsImmutable {
    static final class MutableItem {
        private String name;
        MutableItem(String name) { this.name = name; }
        void rename(String newName) { this.name = newName; }
        @Override public String toString() { return name; }
    }

    static final class Catalog {
        private final List<String> names;
        Catalog(List<String> names) {
            this.names = List.copyOf(Objects.requireNonNull(names));
        }
        List<String> names() { return names; }
    }

    record SafeConfig(List<String> flags) {
        SafeConfig { flags = List.copyOf(flags); }
    }

    public static void main(String[] args) {
        final var fixed = new ArrayList<>(List.of("A"));
        fixed.add("B");
        System.out.println("final-var list: " + fixed);

        var replaceable = List.of("A");
        replaceable = new ArrayList<>(replaceable);
        replaceable.add("B");
        System.out.println("var reassigned: " + replaceable);

        final var text = "Java";
        var newText = text.concat(" 10");
        System.out.println("string old/new: " + text + " / " + newText);

        var source = new ArrayList<>(List.of("core"));
        var view = Collections.unmodifiableList(source);
        var snapshot = List.copyOf(source);
        source.add("api");
        System.out.println("view: " + view);
        System.out.println("copy: " + snapshot);

        var item = new MutableItem("draft");
        var shallow = List.of(item);
        item.rename("changed");
        System.out.println("shallow: " + shallow);

        var names = new ArrayList<>(List.of("stable"));
        var catalog = new Catalog(names);
        names.add("later");
        System.out.println("safe catalog: " + catalog.names());

        var flags = new ArrayList<>(List.of("fast"));
        var config = new SafeConfig(flags);
        flags.add("slow");
        System.out.println("record: " + config.flags());

        final int[] digits = {1, 2};
        digits[0] = 9;
        System.out.println("array: " + Arrays.toString(digits));

        var state = new ArrayList<>(List.of("one"));
        Runnable action = () -> System.out.println("lambda sees: " + state.size());
        state.add("two");
        action.run();
    }
}
~~~

In the directory containing the file:

~~~bash
javac --release 17 FinalVsImmutable.java
java FinalVsImmutable
~~~

Exact output (verified against compiled and executed code on a modern JDK):

~~~text
final-var list: [A, B]
var reassigned: [A, B]
string old/new: Java / Java 10
view: [core, api]
copy: [core]
shallow: [changed]
safe catalog: [stable]
record: [fast]
array: [9, 2]
lambda sees: 2
~~~

Interpretation:

- `fixed` is `final`, so it cannot point to a new list, yet `fixed.add("B")` still succeeds.
- `replaceable` is not final and is inferred as `List<String>`, so it can switch from `List.of` to `ArrayList` and then have its contents modified.
- `text.concat` produces a new result without modifying the old `String`.
- `view` reflects changes when `source` changes, whereas `snapshot` is fixed via `List.copyOf`.
- `shallow` cannot have elements added, yet `item.rename` changes the element's state.
- `Catalog` and `SafeConfig` lock down their input `List<String>` so mutating the caller's list afterward does not affect their state.
- `digits` is a mutable array, even though the reference variable is `final`.
- `state` is captured by the lambda and is not reassigned, yet elements can still be added; the lambda sees the current size of the same list.

## 8. "Effectively final" in lambdas does not mean immutable

Java requires a local variable captured by a lambda to be `final` or **effectively final** (not reassigned after initialization, even without writing the `final` keyword). This rule concerns the stability of the **captured local variable**, and does not automatically freeze the object.

~~~java
var messages = new java.util.ArrayList<String>();
Runnable report = () -> System.out.println(messages.size());
messages.add("ok");
report.run(); // 1
~~~

`messages` is effectively final because there is no reassignment `messages = ...`; it still points to an `ArrayList` that permits `add`. If you add `messages = new ArrayList<>();` in the same scope, the capture **fails to compile** because the variable is no longer effectively final.

Do not use mutable object tricks inside lambdas solely to "bypass" the capture restriction; if business logic needs to accumulate values, consider return values, stream reductions, collectors, or dedicated controlled state design. In concurrent threads, capturing a reference does not automatically guarantee thread-safe access.

## 9. Immutability and thread safety: related but not synonymous

Immutable data helps avoid scenarios where multiple threads modify the same shared state. However:

- `final` on a reference does **not** make a mutable object thread-safe. `final var list = new ArrayList<String>();` is still an unsynchronized `ArrayList` under concurrent modifications.
- `Collections.unmodifiableList(mutableSource)` does not create a snapshot; if one thread mutates the source, another thread reading the view may still require synchronization.
- An immutable object that is **properly initialized and safely published** is convenient to share across threads. Java's final-field semantics support certain initialization guarantees, yet do not replace safe publication, alias control, and synchronization rules for mutable data.
- Deep immutability of an object containing other objects is achieved only when **observable components are also immutable** or are properly copied/defended.
- Mutable state is not always bad: an object serving local processing within a single thread can reasonably use an `ArrayList`; create an immutable snapshot when passing results across API boundaries or sharing between modules/threads.

In real projects, choose immutable DTOs/snapshots for configuration, return values, and shared data; use mutable builders/buffers during construction phases. Do not assume `final` suffices to prevent race conditions.

## 10. Mental traps to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "`var` means the variable's type changes at runtime" | The type is inferred **once at compile time**; subsequent assignments must still be type-compatible |
| "`final List` cannot have elements added" | Only the reference variable cannot be reassigned; `ArrayList.add` still works |
| "`final String` is what makes a String immutable" | `String` is immutable by class design, even in non-final variables; `final` locks variable reassignment |
| "`List.of` means the variable cannot be reassigned" | `List.of` creates an unmodifiable object; the variable can still point to another object |
| "`Collections.unmodifiableList` keeps data unchanged forever" | The wrapper is a view; if the source changes, the view can change accordingly |
| "`List.copyOf` deep-copies all elements" | It only creates a structurally unmodifiable collection; mutable elements remain mutable |
| "`record` is always deeply immutable" | Component fields have fixed references; mutable components still require defense |
| "`final` makes data safe across threads" | Insufficient when the object is mutable or state is published unsafely |
| "Returning an array directly from a getter is fine because the field is final" | Callers can mutate the returned array; defensive copying is required |

### 10.1. Code review checklist

Before concluding "immutable," ask yourself:

1. Am I talking about the **variable** (`final`) or the **object**?
2. Does the object have any methods that mutate its state?
3. Does the caller retain an alias to mutable input? Does any getter expose a mutable field?
4. If a field is a List/Map/Set, do I have a view or a snapshot? Are the elements mutable?
5. Are `var` variables inferred as the intended type? Is an explicit interface type needed?
6. Does the object cross a thread boundary? Is there any mutable part that is unsynchronized or not snapshotted?
7. Am I relying on collection ordering, nulls, or object identity that the API does not guarantee?

## 11. Self-check exercises and answers

**Exercise 1.** Identify which snippet fails compilation and why:

~~~java
final var text = "A";
// text = "B";     // (a)
var other = "A";
other = "B";        // (b)
~~~

**Answer:** (a) fails to compile if uncommented because `text` is `final`; (b) is valid because `other` is not final and the type of both values is `String`. Both `String` objects are immutable.

**Exercise 2.** What happens?

~~~java
final var list = new java.util.ArrayList<>(java.util.List.of("A"));
list.add("B");
System.out.println(list);
~~~

**Answer:** Prints `[A, B]`. `final` does not forbid mutating the `ArrayList` object.

**Exercise 3.** How do these two approaches differ?

~~~java
var input = new java.util.ArrayList<>(java.util.List.of("X"));
var view = java.util.Collections.unmodifiableList(input);
var copy = java.util.List.copyOf(input);
input.add("Y");
~~~

**Answer:** `view` reads `[X, Y]`; `copy` remains `[X]`. The view observes the same source, while the copy fixes the structure at the moment the snapshot is created from the mutable list.

**Exercise 4.** Can an object inside `List.copyOf` be modified?

**Answer:** Yes, if the element itself is mutable and a reference to mutate it still exists. `copyOf` does not create deep immutability. With `List<String>`, `String` elements cannot change state; with `List<MutableItem>`, individual items can still change.

**Exercise 5.** Why can a class containing `private final byte[] bytes` still be modified?

**Answer:** Because array elements are mutable. If the constructor keeps the input reference as-is or a getter returns the array directly, callers can modify the data. `clone()`/copying on both ends is needed to keep state fixed.

**Exercise 6.** If `var state = new ArrayList<String>()` is used by a lambda, is calling `state.add("X")` afterward valid?

**Answer:** Yes, as long as `state` is not reassigned; it is effectively final. The lambda still sees the mutable contents of the same object; capturing does not take a snapshot.

**Exercise 7.** To return a simple list of labels whose structure the caller must not modify, what should you choose?

**Answer:** For a fixed list, `List.of("A", "B")`. For data coming from a mutable collection, `List.copyOf(source)`. If elements are mutable objects, you must also decide on a snapshot/deep-copy policy for each element.

**Exercise 8.** How many layers of protection does `final var list = List.of("A")` provide, and what limitations remain?

**Answer:** `final` prevents reassigning the variable; `List.of` prevents structural modification; the `String` element is immutable. However, these do not equate to a general mechanism to deep-freeze every object if `String` is replaced with a mutable type.

## 12. Official reference documentation

- [JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286) – meaning and scope of `var` since Java 10.
- [Java Language Specification – Final Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.4) – `final` and effectively final rules.
- [Java SE API – List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html) – `List.of`, `List.copyOf`, unmodifiability, and element constraints.
- [Java SE API – Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html) – `unmodifiableList` and views.
- [Java SE API – String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html) – `String`'s immutability contract.
- [Java SE API – Record](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html) – basis of records; designing immutable components requires separate handling.

**Principle to carry into every modern Java version:** `var` governs how **static types** are declared; `final` restricts **variable reassignment**; immutability is an **object state contract**. When designing APIs, check all three questions independently rather than treating them as synonyms.