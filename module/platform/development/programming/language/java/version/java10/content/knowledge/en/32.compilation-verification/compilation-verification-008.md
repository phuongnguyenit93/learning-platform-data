# Evaluating Reference Lifetime in For-Each Loops by Usage Scope

*Topic: Java 10 — Compilation and Verification. This Knowledge lesson focuses on the element variable in an **enhanced `for` / for-each** loop, especially the `for (var element : source)` syntax supported since Java 10 via JEP 286. The goal is to distinguish **source-code variable lexical scope**, **how long a reference value is still needed for computation (liveness)**, **reachability of an object via strong reference chains (strong reachability)**, and **when the GC can reclaim it**. Primary programs are compiled with Java 17 and tested on HotSpot JDK 24; these mechanisms remain applicable in modern JDKs.*

## 1. The Core Answer

The code:

~~~java
for (var item : items) {
    process(item);
}
~~~

has a local variable `item` **declared in the enhanced for header**. According to the Java Language Specification (JLS §6.3 and §14.14.2), the scope of the name `item` is the **loop body statement**. Each iteration assigns the current element to that variable. The name `item` **cannot be used after the loop**.

However, four very different claims must be kept apart:

1. **Variable name leaves scope:** you cannot write `System.out.println(item)` outside the loop because the identifier is no longer valid there.
2. **Variable value is no longer needed:** the JVM/JIT can determine a reference is no longer needed for subsequent computation even **before scope ends**.
3. **Object has no remaining strong references:** this depends on every reference path from GC roots, not just the single `item` variable.
4. **Object has already been reclaimed by GC:** this cannot be deduced directly from the previous three points; reclamation timing and decisions belong to the JVM/GC.

**Accurate rule:** loop-variable scope is a **compile-time and identifier-accessibility property**, **not** a guarantee that "the object stays alive until the closing `}`" or "GC reclaims it immediately on the next iteration."

In particular, if `items` is a `List<Item>` or an `Item[]` array still holding elements via strong references, the objects remain reachable through that container **even after `item` has left scope**.

## 2. Java 10 Connection: `var` in Enhanced For

Java 10's JEP 286 allows type inference for local variables and enhanced-for element variables:

~~~java
List<String> names = List.of("Lan", "Minh");
for (var name : names) {
    System.out.println(name.toUpperCase());
}
~~~

The compiler knows `names` has type `List<String>`, so the compile-time type of `name` is `String`. The `var` token creates neither dynamic typing nor weak references.

This is equivalent in **variable type** to:

~~~java
for (String name : names) {
    System.out.println(name.toUpperCase());
}
~~~

`var` merely omits the explicit type declaration when context makes it clear. It **does not** alter object lifetime, GC policy, how a collection holds references, or identifier scope.

### 2.1. `var` Is Compile-Time Type Inference

| Expression After `:` | Typical Inferred Variable Type | Consequence |
| --- | --- | --- |
| `List<String>` | `String` | Can call `String` methods |
| `List<Person>` | `Person` | Can access `Person` API |
| `Iterable<? extends Number>` | Appropriate type based on element and wildcard | Safe to use as `Number` in illustrative code |
| `List<?>` | Inferred type with appropriate upper bound | Only operations permitted on that type |
| Raw `Iterable` | Typically `Object` | May require checks/casts |
| `int[]` | `int` | Primitive variable, **no object reference** |
| `String[]` | `String` | Reference variable pointing to array element |

Never write a lesson on "reference lifetime" and implicitly treat `for (var n : intArray)` as a reference lifetime. With a primitive array, element values are copied into a primitive variable, and object GC reachability is not directly tied to `n`.

### 2.2. `var` Takes No Initializer on the For-Each Variable Name

In an ordinary local-variable statement:

~~~java
var label = "done";
~~~

the compiler infers the type from the initializer. In an enhanced for loop:

~~~java
for (var label : labels) {
    System.out.println(label);
}
~~~

the type is inferred from the **element type of the array/`Iterable`** on the right side of `:`. Do not write `= ...` after `label`: for-each syntax does not permit a separate initializer on the variable declarator like a traditional `for`.

### 2.3. Is `final var` Allowed?

Yes. Example:

~~~java
for (final var person : people) {
    person.setDisplayName("updated");
}
~~~

`final` forbids **reassigning `person`** inside the loop body, yet if the `Person` object is mutable, code can still mutate its state. `final` **does not turn a strong reference into a weak one** and **does not make the object immutable**.

## 3. Loop Variable Scope: Exact JLS Rules

JLS §6.3 specifies that the scope of a local variable declared in an enhanced-for header is the **contained Statement**. When the body is a block `{...}`, the variable is in scope inside that block:

~~~java
for (var item : items) {
    System.out.println(item); // valid
}
~~~

However, the following **does not compile**:

~~~java
for (var item : items) {
    System.out.println(item);
}
System.out.println(item); // error: item is out of scope
~~~

This snippet is **intentionally invalid to illustrate scope**, not a standalone runnable program. `javac` diagnostics typically report `cannot find symbol`, though exact wording varies by context and release.

### 3.1. Distinguishing from Variables Declared Outside

~~~java
String last = null;
for (var element : List.of("A", "B")) {
    last = element;
}
System.out.println(last); // B
~~~

`last` is declared **outside** the loop, has a wider scope, and receives a reference to the last element. The fact that `element` ceases to be in scope after the loop **does not make the last object vanish**: `last` still holds a reference.

If you need a result after a for-each loop, declare an **explicit result variable** outside the loop or return from the method. Avoid hoisting every element variable outside the loop merely to reuse its name afterward.

### 3.2. Variable Name Inside the Source Expression

You cannot use the `element` name being declared in the header to refer to itself in the iterable expression on the right:

~~~java
for (var element : element) {
    // Not a way to reference the loop variable being initialized.
}
~~~

The JLS defines the variable's scope as the **contained Statement**, excluding the **Expression** after `:`. If an outer scope happens to declare another variable named `element`, lookup inside the expression follows outer scope/shadowing rules; avoid writing such confusing code.

### 3.3. Cannot Redeclare the Same Name in the Body Block

~~~java
for (var item : items) {
    var item = "another"; // compile error: duplicate local variable name
}
~~~

This snippet is **intentionally invalid**. Use a different name, or a separate block/method with a non-overlapping scope. Reusing the name `item` in a **subsequent for-each loop after the first finishes** is a different case because their scopes do not overlap.

### 3.4. `break`, `continue`, and Exceptions

When `break`, `return`, or an exception exits the loop, code can no longer access `item` outside its scope. Even then, this **does not** guarantee all objects are cleaned up immediately upon exit: the source, iterator, other variables, closures, and GC roots may still hold references.

## 4. How Does Each Iteration Receive an Element?

Per JLS §14.14.2, enhanced `for` is defined via translation to an equivalent basic `for` loop. There are two important cases:

### 4.1. With `Iterable<E>`: An Iterator Under the Hood

~~~java
List<Item> items = ...;
for (var item : items) {
    use(item);
}
~~~

Semantically, this corresponds to a structure like:

~~~java
for (Iterator<Item> iterator = items.iterator();
     iterator.hasNext();) {
    Item item = iterator.next();
    use(item);
}
~~~

This is an **illustrative translation**. The name `iterator` does not literally appear in source code; the compiler generates synthetic variables and applies appropriate casts/checks per the JLS.

Key details:

1. The expression `items` is **evaluated once** to obtain the iterator, not re-evaluated on every iteration.
2. `iterator.hasNext()` and `iterator.next()` yield the elements.
3. On each pass, `item` receives the newly retrieved element.
4. The iterator or its backing collection **may retain references** the program still needs.
5. `item` cannot be referenced after the loop, yet `items`/the iterator/other holders may retain the element objects.

### 4.2. With Arrays: Index Variable and Hidden Array Variable

~~~java
Item[] array = ...;
for (var item : array) {
    use(item);
}
~~~

Semantically corresponds to:

~~~java
Item[] storedArray = array;
for (int i = 0; i < storedArray.length; i++) {
    Item item = storedArray[i];
    use(item);
}
~~~

If `array` is an object array, each `item` is a **copy of the reference value** in that array slot (pointing to the same object until reassigned). If `array` is a primitive array, the primitive element is copied by value.

This translation explains why reassigning `item` **does not** modify the original array slot.

### 4.3. Arrays and `Iterable` Hold Elements Differently

| Source Structure | How Elements Are Fetched | Where References Remain Besides `item` |
| --- | --- | --- |
| `List<Item>` | `Iterator<Item>` | Backing list, aliases/copies/snapshots, iterator depending on implementation |
| `Set<Item>` | Set's iterator | The set and other references |
| `Map<K,V>.entrySet()` | Iterator over entries | Map/backing entries, keys/values |
| `Item[]` | Array + index | The array slots themselves |
| `int[]` | Array + index | No reference in the primitive loop variable |
| Custom `Iterable<Item>` | Implementation-supplied iterator | Depends on `Iterator`/`Iterable` implementation |

**Avoid overgeneralizing:** having an iterator does not mean every implementation stores the entire collection in the same structure. Inspect the actual implementation. Still, eliminating `item` is **insufficient** to prove elements are unreachable.

## 5. Reassigning a Reference vs. Mutating an Object Are Different Operations

Consider:

~~~java
class Item {
    String name;
    Item(String name) { this.name = name; }
}

List<Item> items = new ArrayList<>();
items.add(new Item("A"));
items.add(new Item("B"));

for (var item : items) {
    if ("B".equals(item.name)) {
        item = new Item("TEMP");
    }
}
~~~

After the loop, the second element in `items` **still has `name="B"`**. Why? `item` only holds a local reference value. `item = new Item(...)` assigns that variable a **different** reference without updating the slot in `List`.

Similarly with an object array:

~~~java
for (var item : array) {
    item = new Item("TEMP");
}
~~~

this does not alter the reference stored at `array[i]`.

Conversely:

~~~java
for (var item : items) {
    if ("B".equals(item.name)) {
        item.name = "B*";
    }
}
~~~

mutates the state of **the object referenced by the `List`**, because `item.name` writes directly to the same object identity.

### 5.1. Predicting Mutation Effects

| Operation Inside For-Each | Changes Element in Collection? | Explanation |
| --- | --- | --- |
| `item = new Item("X")` | **No** | Rebinds only local alias |
| `item = null` | **No** | Does not clear `List`/array slot |
| `item.name = "X"` | **Visible** if object is mutable | Multiple references point to the same object |
| `item.setValue("X")` | **Visible** if method mutates object | Method modifies the shared instance |
| `array[index] = new Item("X")` | **Yes** | Writes directly to array slot when index is valid |
| `list.set(index, new Item("X"))` | **Yes** | Uses `List` API to replace element |
| `list.removeIf(predicate)` | **Yes** on suitable mutable collection | Alters collection structure via API |
| `list.clear()` after loop | **Yes** | Clears references held by `List`, not other references |

Immutable/unmodifiable collections or read-only array views must be evaluated against their specific contracts. `List.copyOf` produces a **structurally unmodifiable** list while still holding references to the same objects (shallow copy), not deep-cloning them.

### 5.2. Evaluating Lifetime After Reassignment

Setting `item = null` inside the loop body clears what the **local alias** points to. However, the object may still be held by the `List`, array, iterator, callback, or field. **You cannot rely on `item = null` as a guarantee of object reclamation or memory-leak prevention.**

## 6. Three Terms That Must Always Be Distinguished

### 6.1. Lexical Scope — Scope of the Name

JLS §6.3 answers: "Where in source code may the name `item` be used to refer to this local variable?" For enhanced `for`, that is the **contained Statement**.

This is a **compile-time** rule, enforced even before the program runs.

### 6.2. Liveness — Is the Value Needed for Subsequent Computation?

A compiler/JIT can determine a local reference has reached its **last use**, even while source scope continues. Value liveness and bytecode local-slot or JIT-register usage can differ from what a reader imagines from `{ }` braces.

Example:

~~~java
for (var item : items) {
    use(item);
    expensiveCalculationThatDoesNotUse(item);
}
~~~

If `expensiveCalculationThatDoesNotUse` genuinely does not need the `item` reference, the VM may optimize within Java semantics. **Do not assume `item` is strongly retained until the end of the method merely because the name remains lexically in scope.**

Conversely, the liveness of `items`, the iterator, the array, or captured variables can extend well beyond one iteration's body.

### 6.3. Reachability — Does the Object Still Have a Strong Reference Path?

An object is **strongly reachable** if it can be reached from GC roots through a chain of strong references without traversing the referent of a `SoftReference`/`WeakReference`/`PhantomReference`.

GC roots include stack/thread-state references, static fields, JNI handles, and VM-managed roots; exact root sets depend on the runtime and collector. An object can be retained along **multiple paths**:

~~~text
GC roots
   ├─ main thread → List<Item> items → Item B
   ├─ main thread → List<Item> snapshot → Item B
   ├─ main thread → lambda/Supplier → Item B
   └─ static cache → Item B
~~~

Once local `item` leaves scope, those other paths can persist.

### 6.4. Reclamation — When Does GC Actually Collect It?

An object becoming eligible for collection **does not mean** the JVM reclaims it immediately. The JVM may defer GC or exit before running GC. `System.gc()` is only an API request/best effort, not a guarantee to collect a specific object.

**Do not write tests like this:**

~~~java
WeakReference<Item> ref = ...;
System.gc();
assert ref.get() == null; // flawed test: GC timing is not guaranteed immediately
~~~

This snippet is **intentionally an anti-pattern**: it can fail flakily across JVMs, GC algorithms, and execution timings. Reference-lifetime tests should verify **reference graphs/ownership** and deterministic behaviors; use heap profiling to inspect memory retention.

## 7. When Can a For-Each Variable "Escape" Its Iteration?

The loop variable's name never escapes scope, yet **the reference value it holds can be stored outside**.

### 7.1. Storing Into Another Collection

~~~java
List<Item> selected = new ArrayList<>();
for (var item : items) {
    if (isImportant(item)) {
        selected.add(item);
    }
}
~~~

This is a snippet inside a method, where `isImportant` is an application method. `selected` retains the added references. Even if `items.clear()` is called, objects in `selected` remain retained.

To snapshot **values** without holding the original objects, copy the needed fields into an immutable DTO/record when appropriate rather than copying object references.

### 7.2. Capturing via a Lambda

~~~java
List<Supplier<String>> callbacks = new ArrayList<>();
for (var item : items) {
    callbacks.add(() -> item.name());
}
~~~

Each lambda can retain a reference to that iteration's `item` if captured. After the loop finishes, the callbacks sit in `callbacks` and can still access their referenced objects.

**Important:** a variable `item` captured by a lambda must be `final` or **effectively final**. Advancing the loop to the next element **does not violate** this rule; semantically each iteration has its own freshly initialized local variable.

### 7.3. Capture Fails If the Variable Is Reassigned

This **does not compile**:

~~~java
for (var item : items) {
    Runnable action = () -> System.out.println(item);
    item = anotherItem; // item is no longer effectively final
}
~~~

Java does not permit a lambda to capture a reassigned local variable under the effectively-final rule. This is not a mechanism to "keep objects safe for GC"; it is a compile-time rule ensuring capture stability.

Fix by **not reassigning** the captured variable, or by introducing a clearly named snapshot variable:

~~~java
for (var item : items) {
    var selected = item;
    Runnable action = () -> System.out.println(selected);
    enqueue(action);
}
~~~

Here `enqueue` is an application method not defined in the snippet, so **this is not a standalone program**. `selected` still holds the **same object reference**, not a deep copy.

### 7.4. Async Tasks Can Extend Object Lifetime

~~~java
for (var item : items) {
    executor.submit(() -> process(item));
}
~~~

This snippet assumes application-defined `executor` and `process`. The executor retains the task until execution; the task captures `item` and keeps a strong reference **long after the for-each loop finishes**. With a large queue backlog, retained memory can grow rapidly.

Appropriate practices:

- Bound queue/task concurrency and apply backpressure.
- Avoid passing a large object graph when only an ID or small fields are needed.
- Do not let `Future` objects, callbacks, or completed task lists accumulate unboundedly.
- Manage shutdown/cancellation and lifecycle per the `Executor` contract.
- If an object is a closeable resource, define ownership and close it after task completion.

**Do not** treat the closing `}` of a for-each loop as releasing native resources for async tasks.

### 7.5. Method Returns and Static Fields Also Cause Escapes

~~~java
for (var item : items) {
    cache.put(item.id(), item);
}
~~~

`cache` can hold objects longer than the enclosing method. Likewise, returning `item` or storing it in a field of a long-lived object ties retention to **that container/owner**, not the original loop variable's scope.

## 8. The Source Collection Still Holds Objects After the Loop

Many mistaken memory-leak explanations look only at:

~~~java
for (var item : largeList) {
    consume(item);
}
~~~

and claim "GC frees each item after each iteration." That promise is **false** when `largeList` still holds references to all items.

Although the previous iteration's `item` name is no longer active on the next pass, `largeList` still references every element (unless the collection/producer itself mutates or drops them).

### 8.1. `List.clear` and Ownership

~~~java
List<Item> items = loadBatch();
try {
    for (var item : items) {
        consume(item);
    }
} finally {
    items.clear();
}
~~~

This snippet assumes application APIs `loadBatch` and `consume`. If `items` is a mutable `List` and processing is complete, `clear()` removes the references held by `List`. However:

- References captured in callbacks still exist.
- Any `List.copyOf(items)` created earlier still retains elements.
- Other fields/static caches can still hold the objects.
- An iterator or another thread may still hold references depending on implementation.
- Clearing alone does not force GC to collect every `Item` immediately.

Do not call `clear` arbitrarily on a collection **shared** across threads or owned by another module. Evaluate ownership and synchronization; on unmodifiable collections, `clear` throws an exception.

### 8.2. `List.copyOf` Does Not Deep Copy

~~~java
List<Item> snapshot = List.copyOf(items);
~~~

This method exists since Java 10. It creates an **unmodifiable** list containing the element references without deep-cloning each `Item`'s state.

If `item.setName("changed")` runs, both `items` and `snapshot` observe the mutated object. If `items.clear()` runs, `snapshot` still holds references to those objects.

Never adopt `List.copyOf` expecting it to shorten element lifetimes; it can **extend** lifetimes if the snapshot is retained.

### 8.3. `Stream.toList` Also Retains References

~~~java
var selected = items.stream().filter(this::important).toList();
~~~

`Stream.toList()` (Java 16+) creates an unmodifiable list per contract, whose elements are references to the selected objects; it does not deep-copy object graphs. `selected` can retain objects after the initial loop.

`this::important` illustrates an application instance method, not a standalone program.

## 9. Arrays: Replacing a Slot vs. Mutating an Object

Object array:

~~~java
StringBuilder[] builders = {
        new StringBuilder("X"), new StringBuilder("Y")
};
for (var builder : builders) {
    builder = new StringBuilder("OTHER");
}
~~~

After the loop:

~~~text
[X, Y]
~~~

because `builder` was only a local variable being reassigned.

However:

~~~java
for (var builder : builders) {
    builder.append("!");
}
~~~

yields:

~~~text
[X!, Y!]
~~~

because the existing `StringBuilder` objects were mutated.

To **replace array elements**, assign to the slot by index, for example:

~~~java
for (int i = 0; i < builders.length; i++) {
    builders[i] = new StringBuilder("new-" + i);
}
~~~

**Memory caveat:** replacing a slot drops that array's reference to the old object, yet other holders may still reference it. Do not assume immediate GC.

### 9.1. Primitive Arrays

~~~java
int[] numbers = {1, 2, 3};
for (var number : numbers) {
    number = 99;
}
~~~

`Arrays.toString(numbers)` prints:

~~~text
[1, 2, 3]
~~~

because `number` is a copy of the `int` value, not a reference to an array slot that reassignment would modify.

### 9.2. `null` Elements

With a `List<String>` allowing `null`, the loop variable `var element` has static type `String`, yet its runtime value may be `null`:

~~~java
for (var element : nullableList) {
    if (element != null) {
        System.out.println(element.length());
    }
}
~~~

Do not confuse "local `var` needs a non-null initializer" with thinking a for-each variable cannot hold `null`. Java `var` infers type **at compile time** from the collection's element type, whereas runtime elements may be `null` if the collection permits them.

If **the source expression itself** is `null`, for-each has no iterable/array to traverse and throws `NullPointerException` when starting the loop; that is a null-source error, not a valid null element.

## 10. Complete Program: Loop Variables, Reference Copies, and Resource Scope

This example compiles with Java 17, runs on Java 17+, uses only Java SE, and intentionally avoids GC-timing assertions.

### 10.1. File `ForEachReferenceLifetimeDemo.java`

~~~java
import java.lang.ref.Reference;
import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class ForEachReferenceLifetimeDemo {
    static final class Item {
        private String name;

        Item(String name) {
            this.name = name;
        }

        String name() {
            return name;
        }

        void rename(String changed) {
            name = changed;
        }

        @Override
        public String toString() {
            return name;
        }
    }

    static final class TrackedResource implements AutoCloseable {
        private final String name;
        private final List<String> events;

        TrackedResource(String name, List<String> events) {
            this.name = name;
            this.events = events;
            events.add("open-" + name);
        }

        void use() {
            events.add("use-" + name);
        }

        @Override
        public void close() {
            events.add("close-" + name);
        }
    }

    static List<WeakReference<Item>> buildWeakReferences() {
        var values = new ArrayList<Item>();
        values.add(new Item("temporary-1"));
        values.add(new Item("temporary-2"));

        var refs = new ArrayList<WeakReference<Item>>();
        for (var item : values) {
            refs.add(new WeakReference<>(item));
        }
        values.clear();
        return refs;
    }

    public static void main(String[] args) {
        var items = new ArrayList<>(
                List.of(new Item("A"), new Item("B"), new Item("C")));

        // (1) Rebind local alias: DOES NOT alter List slot.
        for (var item : items) {
            if ("B".equals(item.name())) {
                item = new Item("TEMP");
            }
        }
        System.out.println("list after alias rebinding = " + items);

        // (2) final var forbids rebinding but allows mutating mutable object.
        for (final var item : items) {
            if ("B".equals(item.name())) {
                item.rename("B*");
            }
        }
        System.out.println("list after object mutation = " + items);

        // (3) Other owners hold the same object references.
        var snapshot = List.copyOf(items);
        var tasks = new ArrayList<Supplier<String>>();
        for (var item : items) {
            tasks.add(() -> item.name());
        }

        items.clear();
        System.out.println("source size after clear = " + items.size());
        System.out.println("snapshot still sees = " + snapshot);
        System.out.println("closures still see = "
                + tasks.stream().map(Supplier::get).toList());

        // (4) Iterable expression creates an iterator once per loop.
        var calls = new AtomicInteger();
        Iterable<String> values = () -> {
            calls.incrementAndGet();
            return List.of("x", "y").iterator();
        };
        var visited = new ArrayList<String>();
        for (var text : values) {
            visited.add(text);
        }
        System.out.println("iterable visited = " + visited);
        System.out.println("iterator() calls = " + calls.get());

        // (5) Rebinding on an array vs. mutating element object.
        StringBuilder[] array = {
                new StringBuilder("X"), new StringBuilder("Y")
        };
        for (var value : array) {
            if (value.toString().equals("X")) {
                value = new StringBuilder("OTHER");
            }
        }
        System.out.println("array after rebinding = "
                + Arrays.toString(array));
        for (var value : array) {
            value.append("!");
        }
        System.out.println("array after mutation = "
                + Arrays.toString(array));

        // (6) Primitive values are copied.
        int[] numbers = {1, 2, 3};
        for (var value : numbers) {
            value = 99;
        }
        System.out.println("primitive array after loop = "
                + Arrays.toString(numbers));

        // (7) Resource closed deterministically per iteration.
        var events = new ArrayList<String>();
        for (var id : List.of("r1", "r2")) {
            try (var resource = new TrackedResource(id, events)) {
                resource.use();
            }
        }
        System.out.println("resources = " + events);

        // (8) Weak refs created; DO NOT assert GC timing.
        var weak = buildWeakReferences();
        System.out.println("weak references created = " + weak.size());

        // Ensure snapshot stays strongly reachable until here if needed.
        Reference.reachabilityFence(snapshot);
        System.out.println("completed = true");
    }
}
~~~

### 10.2. Compile and Run

~~~bash
javac --release 17 ForEachReferenceLifetimeDemo.java
java ForEachReferenceLifetimeDemo
~~~

If the `.java` file is in another folder, adjust `-cp` accordingly. The program requires no special libraries or JVM flags. `Stream.toList()` used in the demo is available in Java 17.

### 10.3. Exact Stdout Verified on HotSpot JDK 24

~~~text
list after alias rebinding = [A, B, C]
list after object mutation = [A, B*, C]
source size after clear = 0
snapshot still sees = [A, B*, C]
closures still see = [A, B*, C]
iterable visited = [x, y]
iterator() calls = 1
array after rebinding = [X, Y]
array after mutation = [X!, Y!]
primitive array after loop = [1, 2, 3]
resources = [open-r1, use-r1, close-r1, open-r2, use-r2, close-r2]
weak references created = 2
completed = true
~~~

These lines intentionally **do not claim GC reclaimed** any object, since reclamation timing is non-deterministic without explicit synchronization or guarantees.

### 10.4. Meaning of Each Output Group

**Rebinding alias:** after `item = new Item("TEMP")`, `List` remains `[A, B, C]`. Without `list.set(...)`, the list keeps the original object.

**Mutating object state:** `final var item` still calls `rename("B*")` on object B; `List` reflects `[A, B*, C]`. `final` applies to the variable, not the object's fields.

**Snapshot and closures:** `items.clear()` drops source size to 0, yet `snapshot` and the `Supplier`s still hold references to the three `Item`s, so they print `[A, B*, C]`. This provides repeatable evidence of **retained references** without waiting on GC.

**Iterable:** `iterator() calls = 1` confirms the `Iterable` implementation is queried once in the sample run. JLS `14.14.2` specifies translation via an iterator.

**Arrays:** local rebinding does not alter array slots; calling a method on the object mutates the object the slot points to.

**Resources:** each iteration records `open/use/close` because of `try-with-resources`, not because end-of-scope closes resources automatically.

**Weak references:** creates 2 weak references without assuming when they are cleared.

**Reachability fence:** `Reference.reachabilityFence(snapshot)` ensures `snapshot` remains strongly reachable through that point when semantics require keeping an object alive for resource handling. Never use it as a memory-reclamation mechanism.

## 11. Inspecting Bytecode to See Iterator and Array Handling

Alongside compile and run, you can run:

~~~bash
javap -c -p ForEachReferenceLifetimeDemo
~~~

In the tested `javac --release 17` build, the relevant bytecode includes instructions/calls for:

~~~text
java/util/Iterator.hasNext
java/util/Iterator.next
arraylength
java/lang/ref/Reference.reachabilityFence
~~~

**What this means:**

- The `Iterable` traversal emits `Iterator` calls.
- The array traversal uses array length and indexing.
- `reachabilityFence` appears because it was explicitly invoked in source.

Never treat local slot numbers, line offsets, or synthetic variable names emitted by one compiler version as an object-lifetime contract. The JVM/JIT can reuse slots, inline methods, and optimize register/stack liveness independently of bytecode.

### 11.1. Distinguishing Bytecode Local Slots from Object Identity

One slot can hold different references across iterations. That does **not** make distinct `Item`s "the same object," nor does it make that slot a permanent strong GC root across subsequent execution.

Layers of analysis:

~~~text
Java source lexical scope
       ↓ javac
bytecode / local variable slots / stack maps
       ↓ runtime/JIT
liveness/reachability used by the collector and optimized code
       ↓
conditions where GC may reclaim objects once unreachable
~~~

Each layer has its own rules and role; avoid mechanically projecting one layer onto another.

### 11.2. `LocalVariableTable` May Be Incomplete

Debug info like `LocalVariableTable` depends on compiler flags and class-file generation. Whether a debugger displays or hides a local variable at a breakpoint is no proof of whether the object has been reclaimed or remains strongly reachable.

**Never** base product invariants on bytecode/local slot numbers of a specific HotSpot build.

## 12. GC Reachability and JIT Optimization: Why Closing `}` Is Not a Clock

Per JLS §12.6.1, compilers/JVMs may apply optimizations that make fewer objects reachable **than source intuition suggests** within specification limits. For example, a local variable that is no longer used may stop retaining its object even before its enclosing block ends.

Example:

~~~java
void handle(Item item) {
    long code = item.id();
    doWorkUsingOnly(code);
}
~~~

`handle` here is illustrative inside a class with `Item.id()` and undefined `doWorkUsingOnly` — **not a standalone program**. If the JVM no longer needs `item` after reading `code`, the optimizer may shorten strong reachability within Java rules. However, if `item` is also held by a list, static field, or captured task, the object stays reachable.

### 12.1. What Makes an Object "Uncollectable" at a Given Moment?

You cannot determine this from lexical scope alone. Inspect the **GC roots graph** and whether the object is needed for subsequent actions.

Example:

~~~text
Root 1:  appController → cachedList → Item B
Root 2:  taskQueue → Runnable capture → Item B
Root 3:  pendingResult → ResultDTO → Item B

End of one iteration:
  local item B is no longer used → Roots 1/2/3 still remain.
~~~

Only after all such paths disappear does the object become eligible. Physical collection still follows GC scheduling.

### 12.2. Special Case: Native Handles / `Cleaner`

Sometimes a resource is cleaned up when its Java wrapper becomes unreachable, while a native operation still needs the resource alive up to a certain point. The JIT can determine the Java object is no longer needed earlier than the programmer expected.

Java provides:

~~~java
Reference.reachabilityFence(resource);
~~~

to **keep `resource` strongly reachable at least past that invocation**. This API was introduced in Java 9 and works on JDK 17+.

`reachabilityFence` is useful when **object liveness affects resource cleanup** (such as `Cleaner` or native handles), not as a default for every loop. When managing resources via `AutoCloseable`/`try-with-resources`, explicit closing is normally clearer.

### 12.3. `reachabilityFence` Does Not Force GC

`Reference.reachabilityFence(x)`:

- Extends strong reachability of `x` past the call site.
- **Does not** trigger garbage collection.
- **Does not** close streams, sockets, or direct buffers.
- **Does not** fix references accidentally retained in caches.
- Does not replace resource ownership/lifecycle management.

Do not call `reachabilityFence(null)` expecting it to "clean up" anything: documentation confirms calling it with `null` has no effect.

### 12.4. Avoid Solutions Based on Finalization

Patterns relying on `Object.finalize()` running on time are a legacy mechanism **deprecated for removal** in modern Java. Never use finalizers to manage resource ownership in lifetime exercises. Prefer `AutoCloseable`, `try-with-resources`, and `Cleaner` only where suitable for library/native resources, obeying reachability contracts.

## 13. Resource Lifetimes Must Not Rely on Loop Variables

### 13.1. Wrong: Relying on the Closing `}`

~~~java
for (var stream : streams) {
    process(stream);
} // Does NOT guarantee stream was closed!
~~~

This logic assumes application-defined `streams` and `process`, not a standalone program. `stream` leaving lexical scope **does not invoke `stream.close()`**. File descriptors or sockets can stay open if no owner closes them.

### 13.2. Right: Define Ownership and Close Explicitly

Pattern when **each iteration creates its own resource**:

~~~java
for (var path : paths) {
    try (var input = Files.newInputStream(path)) {
        consume(input);
    }
}
~~~

This snippet sits inside a method and requires `import java.nio.file.Files`, `paths`, and `consume`. Each `input` closes **upon exiting the `try` block**, including exception paths, per `try-with-resources` semantics.

If the loop iterates over **a list of pre-existing resources**, determine whether the loop **owns closing** each resource. Never close resources shared by callers simply because they appear in a for-each loop.

### 13.3. Asynchronous Use Must Keep Resources Alive Until Task Completion

~~~java
for (var task : tasks) {
    executor.submit(() -> task.run());
}
~~~

If a task uses a resource closed by an outer loop, ensure lifecycles align. **Never** close a resource while tasks still use it, and never let tasks/resources pile up in an unbounded queue.

Better designs include:

- Let the task own and close the resource inside `try-with-resources`.
- Or manage shared resources with explicit reference counting/lifecycle management.
- Or await `Future` completion and close at the right guaranteed point.

Design from contracts, not from a `task` variable having a short scope.

## 14. Memory Retention from Large Data: Right Strategies

### 14.1. Reading All Data Before For-Each

~~~java
var records = Files.readAllLines(path);
for (var record : records) {
    consume(record);
}
~~~

This snippet sits inside a method with `path` and `consume` defined. `Files.readAllLines` loads **all lines** into a `List` before iterating. Even though `record` lives only inside the loop body, `records` retains every string until the `List` itself is released.

For large files, memory pressure comes from the **load-all structure**, not the `record` variable.

### 14.2. Streaming Line by Line with `try-with-resources`

~~~java
try (var lines = Files.lines(path)) {
    lines.forEach(this::consume);
}
~~~

This snippet sits in an instance method with valid `path` and `consume`. `Files.lines` returns an I/O-backed stream that must be closed via `try-with-resources`. However, `Stream.forEach` **is not enhanced-for syntax** and has different semantics (e.g., parallelism/ordering), so do not treat it as evidence for `for (var x : iterable)` scope rules.

To use a loop reading from a reader:

~~~java
try (var reader = Files.newBufferedReader(path)) {
    String line;
    while ((line = reader.readLine()) != null) {
        consume(line);
    }
}
~~~

This does not buffer the entire file as a `List`, though `consume` or a cache could still retain data.

### 14.3. Lazy Producers/Iterators Can Still Hold References

A custom `Iterable` can generate elements on demand rather than keeping all elements in a `List`. Still, verify:

- Does the iterator prefetch or buffer?
- Does it hold a resource/connection until iteration completes?
- Does the resource close on early exit via `break` or exception?
- Do callbacks/task queues retain elements?
- Does each iteration allocate large object graphs?

**Never** claim "`Iterable` always uses O(1) memory": `Iterable` promises only an iterator, not bounded backing storage or resource lifecycles.

### 14.4. Modifying the Source During Iteration

On a mutable `ArrayList`, doing:

~~~java
for (var item : items) {
    items.remove(item); // avoid: structural modification during Iterator traversal
}
~~~

can throw `ConcurrentModificationException` or behave unpredictably; fail-fast detection is only **best effort** per collection contract. To remove elements matching a predicate, use:

~~~java
items.removeIf(item -> shouldRemove(item));
~~~

or explicit `Iterator.remove()` when supported by the collection's iterator. `shouldRemove` is application-defined; these snippets are logic fragments, not standalone files.

For concurrent collections, iterators may offer weakly consistent or snapshot semantics; check the specific collection's contract.

## 15. How to Test and Measure "Lifetime" Without Fragile GC Tests

### 15.1. Start with What Is Certain at Compile Time

Write a `javac --release 17` program verifying:

- `for (var item : items)` is accepted.
- `for (final var item : items)` is accepted.
- `item` outside the loop body statement is rejected per JLS.
- Lambda capture works when `item` is effectively final.
- Capture + reassignment of `item` is rejected.
- Reassigning `item` does not modify the `List`/array.

These are **language properties** well suited to compiler verification.

### 15.2. Verify Identity and Data Instead of Guessing GC

Rather than predicting when an object dies, verify:

~~~java
var item = new Item("A");
var list = new ArrayList<Item>();
list.add(item);

for (var current : list) {
    assert current == item;
}
~~~

This sits in a method with matching `Item`; `==` on object references checks **same identity**. For runtime tests independent of `-ea`, use an `if` check throwing `AssertionError` or a test framework.

Even after `list.clear()`, the outer `item` variable still holds a strong reference. **Do not** guess GC from `list.size()` alone.

### 15.3. `WeakReference` Observes Reachability; It Does Not Replace Lifecycle Management

~~~java
WeakReference<Item> weak = new WeakReference<>(item);
~~~

If an object becomes only weakly reachable, the collector **may** clear the referent during GC per contract. However:

- `weak.get() != null` at a moment does not prove the object will stay alive long.
- `weak.get() == null` shows the referent was cleared, not the exact moment it "left scope."
- If a `List`/snapshot/lambda still holds a strong reference, the referent stays retained.
- `System.gc()` cannot act as a stopwatch guaranteeing weak refs clear after N milliseconds.
- `Reference` objects and queues themselves must stay reachable for the application to observe events.

In production, `WeakReference`/`ReferenceQueue` have clear uses like caches/metadata; never substitute them for bounded caches, explicit closing, or ownership design.

### 15.4. Use Heap Dumps and Profilers for Real Leaks

If memory grows after each batch, ask:

1. Which objects remain retained after the batch finishes?
2. Which dominator holds them: a `List`, static `Map`, async queue, `ThreadLocal`, listener, or stream?
3. Are references held by `List.copyOf`, closures, or `Future`s?
4. Does the source collection itself still retain data?
5. Are unclosed native resources leaking even if Java heap objects are small?

Use JFR, heap dumps/histograms, or an environment-appropriate profiler. Never put `System.gc()` on a request path to "free references after for-each."

## 16. Edge Cases Around Scope

### 16.1. Nested Loops

~~~java
for (var outer : groups) {
    for (var inner : outer) {
        use(inner);
    }
}
~~~

`inner` is scoped to the inner body, `outer` to the outer body. Liveness of groups/iterators/elements still depends on the object graph. Extra braces do not create deep-freezes or automatic GC.

### 16.2. Same Name in Sequential Loops

~~~java
for (var item : firstList) {
    use(item);
}
for (var item : secondList) {
    use(item);
}
~~~

Valid because `item` in the two contained statements has non-overlapping scopes. The compiler may reuse the bytecode slot, which does not merge object identities or ownership between the two lists.

### 16.3. `final var` Inside a Loop

~~~java
for (final var item : items) {
    use(item);
}
~~~

Each iteration receives an element value at declaration and cannot reassign that variable inside the body. `final` does not make the collection immutable. If `use(item)` mutates the object, other holders of that reference observe the change per memory-model/concurrency rules.

### 16.4. `continue`

~~~java
for (var item : items) {
    if (skip(item)) {
        continue;
    }
    use(item);
}
~~~

That iteration skips processing after `continue`, yet the source `List`/iterator can still hold the `Item`. `continue` does not grant immediate GC reclamation of that iteration's object.

### 16.5. Labeled `break`

~~~java
outer:
for (var group : groups) {
    for (var item : group) {
        if (mustStop(item)) {
            break outer;
        }
    }
}
~~~

Early exit does not automatically close a custom iterator or resource. If `groups` reads from files or databases, use explicit ownership/`try-with-resources`.

### 16.6. Null Source vs. Null Element

~~~java
List<String> values = new ArrayList<>();
values.add(null);
for (var value : values) {
    System.out.println(value == null); // true
}
~~~

Valid because `ArrayList` allows `null`. Conversely, if `values == null`, evaluating the for-each source fails when invoking `iterator()`. Neither case changes `value`'s static type from `String` to a dynamic `null` type.

## 17. "Compilation and Verification" — Combined Source, Bytecode, and Runtime Review Flow

A reviewer should verify step by step:

### 17.1. Source / JLS Layer

- Is the loop a real enhanced `for` or `Stream.forEach`?
- Which type does `var` infer: reference or primitive?
- What is the exact scope of the item variable?
- Does code reassign `item`, mutate the object, or mutate the container?
- Are there lambda/method-reference/async captures?
- Are results saved into outer variables or static fields?
- Are there resources needing deterministic closing?

### 17.2. Build / Bytecode Layer

- Compiled with the exact `--release` supported by the application.
- Inspected with `javap -c` for iterator/array translation if behavior is in doubt.
- No assumptions of fixed stack-slot or local-slot numbers across JDKs/compilers.
- Compile-negative cases kept intentionally isolated from main demos.

### 17.3. Runtime Layer

- Deterministic output confirms aliasing vs. mutation and capture/retention.
- Heap retention graphs inspected rather than guessing from lexical braces.
- Object counts and ownership audited after batches.
- If using native resources, meaningful `close()` / `reachabilityFence` points verified.
- No application logic relying on weak-ref/GC timing.

### 17.4. Concurrency Layer

- Are mutable element objects shared across threads?
- Do lambda captures feed a bounded queue?
- Is proper happens-before/visibility enforced when threads mutate fields?
- Can tasks touch resources after the loop or owner closes them?
- Are cancellation/timeout/cleanup paths defined on failure?

**A short variable scope does not create thread safety.** If multiple threads share an object, the Java Memory Model applies in full.

## 18. Common Mistakes

| Misconception | Reality |
| --- | --- |
| "`var` in for-each is a dynamic type." | Type is inferred at compile time from source element type. |
| "Variable leaving scope means object is GC'd immediately." | Scope, liveness, reachability, and reclamation are distinct. |
| "Variable still in scope guarantees object lives until `}`." | JIT can treat a local ref as dead earlier within spec rules. |
| "`for (var e : list)` deep-copies each element." | `e` receives a reference copy to the same object identity. |
| "`e = new E()` replaces the element in `List`." | Replaces only the local alias; use `List.set`/container APIs. |
| "`e = null` removes the object from the collection." | Does not clear `List`/array slots or other references. |
| "`final var` makes the object immutable." | Forbids reassigning the variable, not mutating object state. |
| "After the loop, objects in the list become unreachable." | List, iterator, and captures may still retain them. |
| "`List.copyOf` deep-copies every object." | Shallow unmodifiable list retaining element references. |
| "Lambdas cannot capture for-each variables." | Capture works whenever the local variable is effectively final. |
| "Capture + reassignment in the same iteration compiles." | No, because the variable is no longer effectively final. |
| "Callbacks running after the loop cannot use `Item`." | Callbacks can retain `Item` references outside loop-name scope. |
| "`break` auto-closes `Iterator`/resources." | There is no automatic close guarantee. |
| "Exiting a block auto-closes `InputStream`." | Needs explicit `close`, `try-with-resources`, or clear ownership. |
| "`System.gc` guarantees weak refs are cleared." | No; GC timing is never guaranteed. |
| "Bytecode local slot is a GC root retaining the object all method." | Runtime liveness can differ; JIT optimizes within semantics. |
| "Primitive arrays hold object references in the loop variable." | Primitive values are not object references. |
| "`Iterable` always uses O(1) memory." | No; backing iterables/iterators can retain many objects. |
| "Removing directly from a `List` inside for-each is always safe." | Can violate iterator semantics; use appropriate APIs. |
| "`WeakReference` closes sockets/files." | Weak refs do not manage resource lifecycles; use `AutoCloseable`. |
| "Newer JDKs removed Java 10 for-each scope rules." | JLS rules for contained statements and `var` still apply. |
| "Short scope makes multithreaded code safe." | Shared mutable objects still need synchronization/visibility. |

## 19. Exercises and Solutions

### Exercise 1 — Variable Scope

~~~java
for (var text : List.of("A")) {
    System.out.println(text);
}
System.out.println(text);
~~~

**Question:** Does it compile?

**Answer:** No. `text` is only in scope within the contained `Statement` of the enhanced `for`; the line after the loop references an out-of-scope identifier.

### Exercise 2 — `var` with `List`

**Question:** If `List<String> strings` is traversed via `for (var s : strings)`, what is the static type of `s`?

**Answer:** `String`; `var` infers from the element type without making Java dynamically typed.

### Exercise 3 — `var` with Arrays

**Question:** In `for (var n : new int[]{1,2})`, what is `n`?

**Answer:** Primitive `int`, not an `Integer` object reference.

### Exercise 4 — Reassigning a Local Alias

~~~java
for (var builder : builders) {
    builder = new StringBuilder("OTHER");
}
~~~

**Question:** Do the slots of `builders` change?

**Answer:** No. `builder` is a local variable; the array slots retain their previous references.

### Exercise 5 — Mutation

**Question:** What if the assignment in Exercise 4 is replaced with `builder.append("!")`?

**Answer:** The `StringBuilder` object referenced by the array mutates; the array still holds that same object.

### Exercise 6 — `final var`

**Question:** In `for (final var person : people)`, can you call `person.rename("X")`?

**Answer:** Yes, if `rename` is a valid method and `Person` is mutable. `final` forbids `person = anotherPerson`, not mutating the object.

### Exercise 7 — Does Leaving Scope Mean Immediate GC?

**Answer:** No. GC considers strong reachability across the whole graph, with no guarantee of immediate reclamation after a loop.

### Exercise 8 — Copying a List

**Question:** After `var snapshot = List.copyOf(items)` and `items.clear()`, does `snapshot` still retain the elements?

**Answer:** Yes, it still holds the element references in `snapshot`. `copyOf` does not deep-copy object state.

### Exercise 9 — Lambda Capture

**Question:** Why does `callbacks.add(() -> item.name())` compile inside an enhanced `for`?

**Answer:** Each iteration has a freshly initialized element variable that can be effectively final; the lambda captures that iteration's reference.

### Exercise 10 — Lambda + Reassignment

**Question:** If the same body adds `item = null` after creating a lambda capturing `item`, what happens?

**Answer:** Compile-time error per the effectively-final rule. It does not merely make the lambda see `null`; the compiler rejects it.

### Exercise 11 — Async Tasks

**Question:** 10,000 tasks hold references to large payloads in a queue after the loop ends. Are payloads GC'd right away?

**Answer:** No, if tasks/queue keep the object graph strongly reachable. Bound queues, captured data, and lifecycles.

### Exercise 12 — Source `List`

**Question:** `largeList` holds 1 million `Item`s, and a for-each processes each `Item`. Can you say each `Item` is freed right after its turn?

**Answer:** No. `largeList` keeps all references until cleared or unreachable, and other owners may exist.

### Exercise 13 — Arrays vs. `Iterable`

**Question:** If the source is `Item[]`, does for-each use `Iterator<Item>`?

**Answer:** Per JLS translation, arrays use index/length; `Iterable` uses `Iterator`.

### Exercise 14 — Does Each Iteration Re-Evaluate the Source?

**Question:** A custom `Iterable` counts `iterator()` calls; for-each iterates over two elements in one loop. How many times is `iterator()` called in a standard run?

**Answer:** Once to obtain the iterator, followed by `hasNext`/`next` per element. The demo verified `count=1`.

### Exercise 15 — Weak Refs

**Question:** Does calling `System.gc()` guarantee `weak.get()==null`?

**Answer:** No; GC timing and clearing of references are not guaranteed per GC call.

### Exercise 16 — Resources

**Question:** Why is `try-with-resources` preferred over hoping a `stream` variable vanishes after each iteration?

**Answer:** `try-with-resources` invokes `close()` deterministically upon exiting the block per contract, independent of GC.

### Exercise 17 — Reachability Fence

**Question:** What is `Reference.reachabilityFence(resource)` used for?

**Answer:** Keeping `resource` strongly reachable at least past that call, useful when native/`Cleaner` cleanup could otherwise observe early collection; it does not trigger GC or close resources.

### Exercise 18 — Iterator Removal

**Question:** To delete elements matching a predicate from a mutable `List`, should you remove directly inside for-each?

**Answer:** No. Use `removeIf` or explicit `Iterator.remove()` on supporting collections, and check semantics.

### Exercise 19 — Reusing Loop Variable Names

**Question:** Can two sequential loops `for (var item : first)` and `for (var item : second)` use the same variable name?

**Answer:** Yes, because their scopes do not overlap. Reusing the name does not share object identity or data between loops.

### Exercise 20 — Object with Multiple Owners

**Question:** An `Item` is held by a `List`, a static cache, and a lambda. Is clearing the `List` and leaving for-each scope enough for GC eligibility?

**Answer:** No; as long as the static cache or lambda remains reachable, `Item` still has strong reference paths.

### Exercise 21 — Thread Safety

**Question:** Each thread has its own for-each variable pointing to the same mutable object. Can synchronization be omitted?

**Answer:** No. Separate local scopes do not prevent data races on a shared object; immutability, thread-safe contracts, or proper synchronization are still needed.

### Exercise 22 — Bytecode Verification

**Question:** If `javap -c` shows `Iterator.next` and `arraylength`, what can you conclude?

**Answer:** There are two traversal paths corresponding to an `Iterable` source and an array source. Exact GC reclamation times cannot be deduced from bytecode local slots.

## 20. Checklist for Reading and Reviewing Modern Java Code

- [ ] Identified clearly whether the code uses **enhanced `for`** rather than `Stream.forEach`?
- [ ] Understood that `for (var item : items)` still has a statically inferred type?
- [ ] Known that `item` is scoped strictly to the contained `Statement` per JLS `6.3`?
- [ ] Distinguished lexical scope, liveness, reachability, and reclamation?
- [ ] Avoided claiming objects are GC'd immediately upon finishing an iteration?
- [ ] Checked whether the source `List`/array/`Iterable` still holds item references?
- [ ] Checked whether objects were stored into fields, static caches, or return values?
- [ ] Checked whether lambdas, method references, or async queues retain elements?
- [ ] Avoided treating `List.copyOf` as a deep copy?
- [ ] Distinguished reassigning `item` from mutating an object or container slot?
- [ ] Understood `final var` forbids rebinding but not mutating object state?
- [ ] Distinguished primitive arrays from reference arrays?
- [ ] Understood `Iterable` creates an `Iterator` while arrays iterate via length/index per JLS?
- [ ] Avoided writing logic dependent on exact GC timing or `System.gc()`?
- [ ] Used `Reference.reachabilityFence` only when there is a clear native/`Cleaner` need?
- [ ] Used `try-with-resources` to guarantee closing when the application owns the resource?
- [ ] Verified ownership before clearing/closing shared collections?
- [ ] Used `removeIf`/proper `Iterator` APIs when structurally modifying collections?
- [ ] Checked that task queues, futures, listeners, and callback stores are bounded?
- [ ] Avoided capturing whole object graphs when async work needs only an ID or DTO?
- [ ] Inspected bytecode via `javap` when needed without misinterpreting local slots as GC rules?
- [ ] Used heap dumps/profilers for memory leaks instead of guessing from `}` braces?
- [ ] Kept compile-negative examples separate from runnable demos?
- [ ] Checked code with `javac --release 17` or the target runtime release?
- [ ] Applied synchronization/memory visibility rules whenever objects are shared across threads?

## 21. Official, Currently Applicable Sources

- [JLS 25 — `6.3 Scope of a Declaration`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3): enhanced-for local variable scope is the contained `Statement`.
- [JLS 25 — `14.14.2 The Enhanced `for` Statement`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2): per-iteration element initialization, variable type, and `Iterator`/array translation.
- [JEP 286 — Local-Variable Type Inference (Java 10)](https://openjdk.org/jeps/286): using `var` in enhanced `for` and static type inference.
- [Oracle Java 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): `var` in for-each remains supported in Java 17+.
- [JLS 25 — `12.6.1 Reachability Optimizations`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.6.1): compilers may shorten object reachability when local values are no longer needed.
- [Java SE 25 — `java.lang.ref.Reference.reachabilityFence`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/Reference.html#reachabilityFence(java.lang.Object)): keeps strong reachability past a point without triggering GC.
- [Java SE 25 — `java.lang.ref` package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/package-summary.html): classification of strong/soft/weak/phantom references and reachability.
- [Java SE 25 — `WeakReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/WeakReference.html): weak references do not prevent GC when a referent is only weakly reachable.
- [Java SE 25 — `Iterator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html): `hasNext`, `next`, optional `remove`, backing collection modification conditions.
- [Java SE 25 — `Collection.removeIf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html#removeIf(java.util.function.Predicate)): removing elements via iterator per contract.
- [Java SE 17 — `List.copyOf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable list with shallow element references.
- [Java SE 25 — `AutoCloseable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html): deterministic closing via `try-with-resources`.
- [Java SE 25 — `Runtime.gc`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#gc()): calling GC does not guarantee collection of a specific object.

**Conclusion:** With `for (var item : items)` since Java 10, **the variable name `item` is scoped strictly to the loop body**; each pass obtains an element value via `Iterator` or array translation. However, **scope does not dictate when GC reclaims objects**: source collections, array slots, snapshots, lambdas, async tasks, and other owners can maintain strong references much longer, while the JIT can also determine a local value is no longer needed before `}`. Evaluate lifetime by **reference graphs, ownership, and last use**; use deterministic closing for resources and avoid tests dependent on GC timing.
