# Distinguishing Fixed References from Immutable Objects in Java

## Learning Objectives

In Java, a variable may **not be allowed to be reassigned**, yet the object it points to can still **change state**. This distinction is especially important when writing lambdas: Java requires local variables used by a lambda to be **final** or **effectively final**, but that rule does not automatically make the data inside an object immutable.

After this lesson, you will accurately distinguish fixing a reference from object immutability; understand variable capture rules in lambdas; inspect cases where multiple references point to the same object; know why unmodifiable wrappers do not necessarily create independent copies; and apply these principles to write clear, testable, and safe code when sharing data.

The rules below still apply in modern Java. The primary examples use Java 8 syntax and run on JDK 8 and later.

## 1. Two Completely Different Questions

**Fixed reference** answers the question: **"Is this variable allowed to point to a different object?"**

**Immutable object** answers the question: **"After creation, can the observable state of this object be modified?"**

Consider:

~~~java
final StringBuilder text = new StringBuilder("Java");
text.append(" 8");                  // Valid: mutates the object's state.
System.out.println(text);         // Java 8

// text = new StringBuilder("JDK"); // Invalid: reassigning a final variable.
~~~

This is an **illustrative snippet** that must be placed in a suitable method/class; it is not a standalone Java program. The **final** keyword applies to the **variable text**. It prevents assigning a new reference to that variable, but does not forbid calling **append** on the mutable StringBuilder.

Conversely:

~~~java
String message = "Java";
message = "Java 8"; // Valid: non-final variable can be reassigned.
~~~

**String** is an immutable type: the second assignment makes **message** reference a different string without modifying the contents of the original string. Even **message.concat(" 8")** creates a new string value instead of mutating the old one; to keep the result, you must use the return value.

Thus there are four possibilities:

| Reference variable | Object referenced by variable | Can the variable be reassigned? | Can the object's state be modified via normal APIs? |
| --- | --- | --- | --- |
| final | Mutable, e.g., StringBuilder | No | Yes |
| Non-final | Mutable, e.g., ArrayList | Yes | Yes |
| final | Immutable, e.g., String | No | No |
| Non-final | Immutable, e.g., String | Yes | No |

The two aspects are **independent**. Do not equate "unchanging variable" with "unchanging data".

## 2. When Is a Reference Kept Fixed?

In Java, a reference-type variable holds a **reference to an object** (or null), not a copy of the entire object. Ordinary assignment copies the reference value, so two variables can point to the same object.

- **final local variable:** once assigned, cannot be reassigned; does not guarantee the object is immutable.
- **effectively final local variable:** does not have the final keyword, yet after initialization/assignment under Java rules, its value is never reassigned. Java uses this concept when checking local variables captured by a lambda.
- **final field:** the field can only be assigned according to Java's initialization rules; a final reference field can still point to a mutable object.
- **Reference to an immutable object:** whether the variable is final or not, the object does not allow modifying its state through its own API.

Example:

~~~java
final java.util.List<String> list = new java.util.ArrayList<>();
list.add("A"); // Valid.
list.add("B"); // Valid.
// list = new java.util.ArrayList<>(); // Compilation error.
~~~

This snippet illustrates a **final List**, which does not mean an "immutable list". When seeing a **final List<T>** declaration, you can only conclude that the final variable/field cannot normally be reassigned to another list. To know whether the list can be modified, you must check the actual object and how the data is protected.

**Note on primitives:** with **final int count = 5**, the variable itself holds the value 5 and cannot be reassigned. There is no "int object" pointed to by that variable to distinguish mutability; the fixed-reference interpretation applies directly only to reference-type variables.

## 3. Why Do Lambdas Allow Effectively Final Variables?

Java 8 allows a lambda to read outer local variables when they are **final** or **effectively final**. This rule applies to **local variables, method parameters, and catch-block parameters** that are captured, and does not mean every related object must be immutable.

Example:

~~~java
String prefix = "ID-";               // effectively final
java.util.function.Function<Integer, String> label =
    number -> prefix + number;
System.out.println(label.apply(7));  // ID-7
~~~

This is an illustrative snippet that must be placed in a suitable method/class. **prefix** is never reassigned, so it is valid even without the final keyword. Adding **prefix = "CODE-";** later in the same scope causes the program to fail compilation because the variable captured by the lambda is no longer effectively final.

**"Effectively final" is a constraint on variable assignment**, not recursive immutability of the value the variable references. A variable pointing to a StringBuilder can remain effectively final while the StringBuilder's contents change:

~~~java
StringBuilder builder = new StringBuilder("A");
Runnable appendB = () -> builder.append("B");
appendB.run();
System.out.println(builder); // AB
~~~

The lambda is valid because **builder** is never reassigned. Calling **append** modifies the object, so its contents change. This is a classic example of a **fixed reference pointing to a mutable object**.

### Why Does This Rule Exist?

Local variables belong to the scope of a method invocation. A lambda can be stored and invoked **after the method that created it has finished**. Java captures the value of eligible local variables rather than turning a local variable into a shared memory cell that can be arbitrarily reassigned between the outer code and the lambda.

Do not assume every lambda always holds an independent copy of the **object**. For a reference variable, the captured value is the **reference**. Consequently, the lambda and outer code can look at **the same mutable object**, like the StringBuilder above.

### The Rule Does Not Mean All State Is Final

A lambda can also read/write **object fields** in an appropriate context. The effectively final rule for local variables is not imposed on every field. However, multiple threads mutating fields concurrently still require synchronization under the Java Memory Model; compiling cleanly does not guarantee thread safety.

## 4. Runnable Example: Variable Not Reassigned, Object Still Changes

Create the file **LambdaFixedReferenceDemo.java**:

~~~java
import java.util.function.Supplier;

public class LambdaFixedReferenceDemo {
    public static void main(String[] args) {
        StringBuilder builder = new StringBuilder("Java");

        Supplier<String> currentText = () -> builder.toString();
        Runnable addVersion = () -> builder.append(" 8");

        System.out.println("Trước: " + currentText.get());
        addVersion.run();
        System.out.println("Sau: " + currentText.get());

        final StringBuilder fixed = new StringBuilder("Hello");
        fixed.append(" World");
        System.out.println("final: " + fixed);

        final String immutable = "Hi";
        String next = immutable.concat(" Java");
        System.out.println("String cũ: " + immutable);
        System.out.println("String mới: " + next);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 LambdaFixedReferenceDemo.java
java LambdaFixedReferenceDemo
~~~

Exact output:

~~~text
Trước: Java
Sau: Java 8
final: Hello World
String cũ: Hi
String mới: Hi Java
~~~

**Point-by-point explanation:**

1. **builder** is an effectively final local variable because it is never reassigned. Both lambdas share a reference to the same StringBuilder.
2. **currentText** reads the current state when **get()** is called; it does not take a snapshot of the StringBuilder's contents when the lambda was created.
3. **addVersion.run()** mutates the object; therefore the subsequent **get()** returns "Java 8".
4. **fixed** has the final keyword yet still allows **append**.
5. **immutable** points to an immutable String object; **concat** returns a different string without modifying the original string.

In this program all calls execute sequentially on the main thread. The example only demonstrates **differences in object state**, without assuming parallel execution.

## 5. Multiple Variables Can Reference the Same Object

Consider a list:

~~~java
java.util.List<String> first = new java.util.ArrayList<>();
java.util.List<String> second = first;

second.add("A");
System.out.println(first); // [A]
~~~

This is an illustrative snippet, not a standalone Java file. The assignment **second = first** does not copy the ArrayList: both variables point to the same list.

Even if **first** is declared final, **second** can still modify the list's contents. Fixing a reference does not eliminate **aliasing** (multiple references pointing to the same object).

Practical consequences:

- A method taking a List argument can modify the caller's list if its API permits.
- A getter returning an internal list directly can expose mutable state.
- A lambda capturing a reference to a list does not receive a copy of the list merely because the local variable is final.
- If multiple threads access a mutable list, distinguish safe publication for read-only access from concurrent modification.

**Java passes parameters by value:** for reference-type arguments, the value copied and passed is the **reference**, not the object. A method can mutate the object's state through the received reference, while reassigning the parameter variable inside the method does not make the caller's variable point to another object.

## 6. Unmodifiable Lists, Copies, and Truly Immutable Objects

A common source of confusion is **Collections.unmodifiableList(...)**.

In Java 8, this method creates an **unmodifiable wrapper view over the returned reference**. It does not copy the data on its own. If the original list is modified through another reference, the list seen through the wrapper reflects those changes.

Create the file **UnmodifiableVersusSnapshotDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class UnmodifiableVersusSnapshotDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(Arrays.asList("A"));

        List<String> readOnlyView =
            Collections.unmodifiableList(source);

        List<String> snapshot =
            Collections.unmodifiableList(new ArrayList<>(source));

        System.out.println("Ban đầu - view: " + readOnlyView);
        System.out.println("Ban đầu - copy: " + snapshot);

        source.add("B");

        System.out.println("Sau sửa nguồn - view: " + readOnlyView);
        System.out.println("Sau sửa nguồn - copy: " + snapshot);

        try {
            readOnlyView.add("C");
        } catch (UnsupportedOperationException ex) {
            System.out.println("Không sửa được qua view");
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 UnmodifiableVersusSnapshotDemo.java
java UnmodifiableVersusSnapshotDemo
~~~

Exact output:

~~~text
Ban đầu - view: [A]
Ban đầu - copy: [A]
Sau sửa nguồn - view: [A, B]
Sau sửa nguồn - copy: [A]
Không sửa được qua view
~~~

**Analysis:**

- **readOnlyView** rejects calling add() directly, yet reflects changes made directly to **source**. It is an **unmodifiable view**, not an immutable snapshot of the source data.
- **snapshot** owns a separate ArrayList, so **source.add("B")** does not alter the copy's structure. The wrapper prevents callers from modifying the list through the snapshot reference itself.
- However, copying an ArrayList is a **shallow copy**. If elements are mutable objects (such as a Person class with setters), the source list and copied list can still hold references to the same element. Deep immutability requires considering element state as well.
- Declaring **readOnlyView** and **snapshot** as final only prevents reassigning those variables; the behavior of the lists does not change.

On JDK 10+, **List.copyOf(source)** creates an unmodifiable list retaining element references; it is not a deep copy. **List.of(...)**, available since JDK 9+, also creates unmodifiable lists. These APIs are useful in modern code, though **not available in Java 8**. For Java 8-focused content, a defensive copy wrapped in Collections.unmodifiableList remains the appropriate pattern.

Do not call **Collections.unmodifiableList(source)** an "immutable copy". And do not assume that an object containing a **final List** automatically makes all elements in the list immutable.

## 7. What Conditions Does an Immutable Data Type Need?

There is no universal **immutable** keyword automatically applied to any Java class. Immutability is a **data type design**: observable state must remain stable after object creation.

Useful principles:

1. Provide no operations that mutate observable state after initialization.
2. For fields storing internal state, use **private final** where appropriate to prevent reassignment and limit state exposure.
3. When accepting mutable external data, make a **defensive copy** before storing it if independent ownership is required.
4. When returning mutable data externally, avoid returning direct references that allow mutating internal state; return a copy or an appropriate unmodifiable form.
5. If the class holds mutable elements or nested objects, decide whether deep copying or immutable element types are necessary.
6. Consider inheritance: if a class allows subclasses to alter observable behavior/state, the immutable design may no longer hold.

**Using final on fields alone is not enough.** For example, **private final List<String> items** prevents reassigning the field but does not prevent **items.add("X")** when the underlying object is an ArrayList.

### Example Immutable Class with Defensive Copying

Create the file **ImmutableConfigDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.function.Supplier;

public class ImmutableConfigDemo {

    public static final class Config {
        private final String name;
        private final List<String> features;

        public Config(String name, List<String> features) {
            if (name == null || features == null ||
                    features.contains(null)) {
                throw new IllegalArgumentException("Dữ liệu không hợp lệ");
            }
            this.name = name;
            this.features = Collections.unmodifiableList(
                new ArrayList<>(features));
        }

        public String getName() {
            return name;
        }

        public List<String> getFeatures() {
            return features;
        }
    }

    public static void main(String[] args) {
        List<String> input = new ArrayList<>(
            Arrays.asList("logging"));

        Config config = new Config("Service", input);
        Supplier<String> description =
            () -> config.getName() + " -> " + config.getFeatures();

        input.add("metrics");

        System.out.println("Nguồn: " + input);
        System.out.println("Cấu hình: " + description.get());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ImmutableConfigDemo.java
java ImmutableConfigDemo
~~~

Output:

~~~text
Nguồn: [logging, metrics]
Cấu hình: Service -> [logging]
~~~

In this specific design, **String** is immutable, the elements of **features** are immutable Strings, and the list structure is copied and exposed only through an unmodifiable wrapper. **Config** is a final class with no setters and does not expose internal mutable references. Therefore, for those two fields, observable state is unaffected when the caller modifies the input list after constructing Config.

The **description** lambda captures the effectively final variable **config**. The immutability of **Config** comes from class design and defensive copying; it is **not created** by the lambda's effectively final rule.

On modern JDKs, **record** makes data-carrier classes concise by generating final components and basic methods, yet a record is **not deeply immutable by default**: a List component can still reference a mutable list unless defensive copying is designed appropriately. Record is a standard feature since Java 16, not Java 8 syntax.

## 8. Immutability and Safety When Using Lambdas with Multiple Threads

From **a captured variable being effectively final**, you cannot conclude that a lambda is always safe to run in parallel.

For example, a lambda can capture a **final ArrayList** and call **add** from multiple workers. The reference does not change, yet ArrayList remains mutable and is not designed for concurrent modification without coordination. Results may be wrong, exceptions may occur, or consistency may break. What matters is **shared state** and how threads access it.

For safe counting, **AtomicInteger** can be used; this object is **mutable**, yet provides atomic operations designed for concurrent access.

Create the file **CapturedCounterDemo.java**:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class CapturedCounterDemo {
    public static void main(String[] args) throws Exception {
        final AtomicInteger counter = new AtomicInteger(0);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        Runnable increment = () -> {
            for (int i = 0; i < 1_000; i++) {
                counter.incrementAndGet();
            }
        };

        try {
            Future<?> first = workers.submit(increment);
            Future<?> second = workers.submit(increment);

            first.get();
            second.get();

            System.out.println("Kết quả: " + counter.get());
        } finally {
            workers.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 CapturedCounterDemo.java
java CapturedCounterDemo
~~~

Output:

~~~text
Kết quả: 2000
~~~

**counter** is a final reference pointing to a mutable object. Each incrementAndGet() updates the internal value atomically; two threads can perform increments concurrently without losing updates. After both Future.get() calls complete normally, the program prints the exact total.

Do not infer that **final AtomicInteger** is an immutable number. Correctness here comes from the **atomic API** and awaiting task completion, not from the final keyword.

When work does not require shared state, the easiest approach to verify is often having each task compute its own result and combining results at a well-defined point. Immutability helps eliminate many shared-data bugs; nevertheless, safe publication across threads, I/O operations, other resources, and overall system design must still be evaluated.

**Do not use a single-element array or mutable wrapper just to "bypass" the effectively final requirement** for local counters. That hides mutable state and still risks race conditions when introduced into multithreaded execution. Use captured mutable state only when it genuinely fits the problem and has clear synchronization controls.

## 9. Common Misleading Claims

| Claim | Verdict | Reason |
| --- | --- | --- |
| "final StringBuilder is immutable." | False | final prevents reassigning the variable; StringBuilder still has append/delete. |
| "A variable captured by a lambda must be declared final." | False | Effectively final is sufficient; writing the keyword is optional. |
| "If a variable is effectively final, the object it points to cannot change." | False | The object's state can still be modified via methods like add/append. |
| "If a String is not final, the String can be edited." | False | The variable can be reassigned; the String object itself remains immutable. |
| "If two variables point to an ArrayList, each has its own copy." | False | Reference-variable assignment copies the reference, not the object. |
| "Collections.unmodifiableList(source) snapshots the source data." | False | It is a view; mutating the source via another reference still shows up in the view. |
| "A copied list is always deeply immutable." | False | Ordinary copying only copies references to elements. |
| "All final fields mean the whole object is deeply immutable." | False | Objects referenced by fields can still be mutable. |
| "record is always deeply immutable." | False | A reference component can point to a mutable object. |
| "final guarantees safety when multiple threads modify an object." | False | Shared data and corresponding synchronization mechanisms must be evaluated. |

### An Additional Note on null

A **final** reference-type variable can be assigned **null** at initialization and never reassigned afterward. This says nothing about an object's immutability, because that variable currently points to no object.

### An Additional Note on Returning References

Even when a class has **no setter**, if a getter returns an internal ArrayList directly, callers can still modify the list. **Having no setter** is not enough to conclude an object is immutable. All paths that allow observing or mutating state must be inspected.

## 10. Exercises and Self-Check Questions

**Exercise 1 — Classification.** Examine the declarations below and distinguish *whether the reference variable can be reassigned* from *whether the object can be mutated*:

~~~java
final StringBuilder a = new StringBuilder("A");
String b = "B";
final java.util.List<Integer> c = new java.util.ArrayList<>();
~~~

Answer: **a** cannot be reassigned to another StringBuilder yet can append; **b** can be reassigned to another String yet the String object cannot be modified; **c** cannot be reassigned to another List yet the ArrayList can add/remove. These are illustrative declarations and must be placed in a valid Java context.

**Exercise 2 — Lambda and assignment.** Given:

~~~java
StringBuilder text = new StringBuilder("X");
Runnable task = () -> text.append("Y");
task.run();
~~~

What is **text.toString()**? Is there an effectively final error? Answer: **"XY"**, no error because **text** is never reassigned. Adding **text = new StringBuilder("Z")** in the same method makes referencing text inside the lambda invalid at compile time.

**Exercise 3 — View or copy?** With **source** as an ArrayList<String>, compare:

~~~java
java.util.List<String> view =
    java.util.Collections.unmodifiableList(source);

java.util.List<String> copy =
    java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(source));
~~~

If **source.add("new")** is called, **view** reflects the new element; **copy** does not change structure because it was built from a prior copied list. If elements are mutable types, both can still hold references to the same specific element.

**Exercise 4 — Class design.** A class stores **private final List<MutableItem> items** and returns **items** directly from a getter. Identify two possible mutation paths: callers can modify the list structure (if the list allows it), and can mutate the state of each MutableItem via element references. Propose controls appropriate for immutability requirements, including copying or transforming elements.

**Exercise 5 — Multithreaded use.** Two workers concurrently run **counter.incrementAndGet()** on an AtomicInteger captured by a lambda. What guarantees no updates are lost? Answer: **incrementAndGet() is atomic**; final/effectively final only ensures the captured local reference is not reassigned within its local scope.

## Summary

**Fixed reference** is a property of a **variable**: final or effectively final restricts reassignment. **Immutable object** is a property of **object design**: observable state does not change after creation.

With lambdas, a captured local variable must be final or effectively final, yet the object it points to may still be mutable. When stable data is required, examine type immutability, aliasing across references, defensive copying, and element types. When sharing state across multiple threads, evaluate concurrency safety independently of the final keyword.
