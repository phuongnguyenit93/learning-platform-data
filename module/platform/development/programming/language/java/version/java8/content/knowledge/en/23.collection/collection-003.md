# List.replaceAll and In-Place Transformation in Java

**Topic:** Java 8 → Collection → List.replaceAll and in-place transformation.

When you have a list of names, scores, item codes, or business objects, sometimes you want to **replace each element's value directly in the existing list**, without creating a new result list. Since Java 8, the **java.util.List<E>** interface has provided the **replaceAll(UnaryOperator<E>)** method to accomplish this.

The most important point: **List.replaceAll mutates the very List it is called on**, by replacing the element at each position with the result of a function. It **does not create or return a new List**, is not **Stream.map(...)**, and does not mean an object sitting inside the List mutates its own internal contents.

The APIs presented remain applicable in modern Java. Standalone runnable code favors **Java 17+**. The examples use **List.of(...)** (Java 9+), **Stream.toList()** (Java 16+), and **record** (Java 16+); these are modern auxiliary syntax, not part of original Java 8.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Explain accurately the signature **List.replaceAll(UnaryOperator<E>)** and the meaning of "in-place transformation".
2. Use lambdas or method references to normalize strings, update numeric values, and replace objects with new versions.
3. Distinguish replacing an element in a **List** from mutating the state **inside an object** whose reference the List holds.
4. Understand the differences among **List.replaceAll(...)**, **Stream.map(...).toList()**, **Collections.replaceAll(...)**, **List.set(...)**, **sort(...)**, and **removeIf(...)**.
5. Know which List implementations support element replacement, especially **ArrayList**, **LinkedList**, **Arrays.asList**, **List.of**, and **subList**.
6. Avoid errors with **null**, mid-execution exceptions, unmodifiable lists, side effects in the operator, and concurrent processing.

## 2. API Signature and Core Mechanism

The method is declared on the List interface:

~~~java
default void replaceAll(UnaryOperator<E> operator)
~~~

This is an **illustrative API signature**, not a standalone Java program. **UnaryOperator<E>** belongs to **java.util.function** and is a specialized case of **Function<E, E>**: it accepts a value of type E and returns a value **also of type E**.

Logical view:

~~~text
Initial List<E>:
index:    0      1      2
value:    A      B      C

operator: E -> E

List<E> after replaceAll:
index:    0        1        2
value:    f(A)     f(B)     f(C)

Still the exact same original List object.
~~~

Characteristics:

- **Returns void**: you cannot write **List<E> result = list.replaceAll(...)**.
- **Does not add/remove elements** under the normal replacement contract: the element count and index positions do not change, while the **value at each position** is replaced by the operator result.
- **Applies to every element**, not only values equal to a specific old value.
- **Element type does not change at the generic E level**: for example, a List<String> cannot be directly turned into a List<Integer> using replaceAll.
- **Effects are visible through all references pointing to the same List** because the List is modified in place.
- **Not guaranteed to work on every List**: replacing elements is an optional operation of List; some unmodifiable/fixed-rule implementations may throw an exception.

A short example (illustrative; requires importing List and ArrayList):

~~~java
List<Integer> scores = new ArrayList<>(List.of(5, 10, 15));
scores.replaceAll(score -> score * 2);

// scores == [10, 20, 30]
~~~

**The function score -> score * 2** accepts each Integer value and returns a new Integer (via unboxing/boxing of arithmetic). The List holds three elements; after replaceAll, it still holds those three positions.

### 2.1. Default Implementation of List

According to the current API contract, the default implementation is equivalent to obtaining a **ListIterator** and calling **set** at each position:

~~~java
ListIterator<E> iterator = list.listIterator();

while (iterator.hasNext()) {
    iterator.set(operator.apply(iterator.next()));
}
~~~

This is **illustrative code using generic types**, requiring a **list** variable and type **E** to compile; it is not code meant to be copied verbatim into a regular class.

The conceptual flow is:

1. **next()** reads the current element.
2. **operator.apply(value)** computes the replacement value.
3. **iterator.set(replacement)** writes that value at the position just read.
4. Continues until all elements are processed.

If a List's ListIterator **does not support set(...)**, the default implementation may throw **UnsupportedOperationException** when it needs to replace the first element. Some classes, such as **ArrayList**, may override replaceAll for optimization; do not infer iterator management details or non-contractual effects from the default code for all implementations.

**Do not confuse replaceAll with a transaction:** the API does not provide automatic commit/rollback if the operator or set operation fails partway through.

## 3. Complete Example: Transforming Numbers, Normalizing Strings, and Comparing with Stream.map

Save as **ListReplaceAllDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class ListReplaceAllDemo {
    public static void main(String[] args) {
        List<Integer> numbers = new ArrayList<>(
                List.of(1, 2, 3)
        );

        List<Integer> alias = numbers;

        numbers.replaceAll(n -> Math.multiplyExact(n, 2));

        System.out.println("numbers=" + numbers);
        System.out.println("sameInstance=" + (alias == numbers));
        System.out.println("alias=" + alias);

        List<String> names = new ArrayList<>(
                List.of("  an ", "binh", " CHI ")
        );

        names.replaceAll(name ->
                name.trim().toUpperCase(Locale.ROOT)
        );

        System.out.println("names=" + names);

        List<String> source = new ArrayList<>(
                List.of("a", "b")
        );

        List<String> mapped = source.stream()
                .map(s -> s + "!")
                .toList();

        System.out.println("source=" + source);
        System.out.println("mapped=" + mapped);
    }
}
~~~

Compile and run with Java 17+:

~~~bash
javac -encoding UTF-8 ListReplaceAllDemo.java
java ListReplaceAllDemo
~~~

**Exact stdout:**

~~~text
numbers=[2, 4, 6]
sameInstance=true
alias=[2, 4, 6]
names=[AN, BINH, CHI]
source=[a, b]
mapped=[a!, b!]
~~~

Explanation:

- **numbers.replaceAll(...)** replaces the three elements at their existing positions. **alias == numbers** is true because both variables point to the same List object.
- **Math.multiplyExact** detects integer multiplication overflow instead of silently producing an incorrect value. No overflow occurs in the sample data.
- **names.replaceAll(...)** trims leading/trailing whitespace and converts to uppercase. **Locale.ROOT** makes uppercase conversion independent of the environment's default locale; the actual locale choice depends on language/business requirements.
- **source.stream().map(...).toList()** builds a separate result list. **source** is not modified by replaceAll and remains **[a, b]**.
- **Stream.toList()** returns an unmodifiable List. If you want a result List that can be updated further, use **new ArrayList<>(source.stream().map(...).toList())** or a suitable collector.

**Reminder:** the Stream approach here does not mutate source because the lambda **s -> s + "!"** has no side effects. If you write a lambda that intentionally mutates internal object state, the Stream API does not prevent those side effects; keep mappers pure when the goal is producing new result data.

## 4. In-Place Replaces Elements, Not Necessarily Mutating the Element Object Itself

Java lists store **object references** for reference types. **replaceAll** replaces the value/reference at each position in the List; if the operator **returns a new object**, the List element points to the new object. **The old object is not automatically mutated.**

Example:

~~~java
record Item(String sku, long cents) {}

List<Item> items = new ArrayList<>(
        List.of(new Item("A", 1000))
);

Item old = items.get(0);

items.replaceAll(item ->
        new Item(item.sku(), Math.multiplyExact(item.cents(), 2))
);

// items.get(0).cents() == 2000
// old.cents() == 1000
~~~

This is an **illustrative snippet**: it requires importing **List**, **ArrayList**, and declaring the **Item** record in a valid location (Java 17+). **record Item** has immutable fields, so creating a new record is a clear way to express the transformation. The **old** variable still points to the original record.

If an element is a **mutable object** and the operator mutates its state directly and then returns the same object, the side effect will also be visible elsewhere holding a reference to that object. That is **internal element mutation**, which differs from **replacing the element reference in the List**.

Conceptual example:

~~~java
// Discouraged: mixing hard-to-control side effects.
// Suppose Person is a mutable class with setName and getName.
people.replaceAll(person -> {
    person.setName(person.getName().trim());
    return person;
});
~~~

This snippet is **not standalone** because the Person type and people variable are not declared. It works by **mutating the Person object**, rather than creating a new Person. If the Person object is shared with another module, that module can also see the renamed value.

**Prefer pure operators** (taking a value and returning a new value by clear rules), especially when data is shared. For record/immutable objects, replaceAll with a constructor or copy method is clearer than side effects on the old object.

## 5. Business Example: Replacing Records at Each Position

Suppose a price list needs its cent prices scaled by a factor of 2. Choose a List that supports element replacement, use a **record** to avoid mutating internal state, and use **Math.multiplyExact** to detect long overflow.

Save as **PriceUpdateDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class PriceUpdateDemo {
    record Line(String sku, long cents) {}

    public static void main(String[] args) {
        List<Line> lines = new ArrayList<>(List.of(
                new Line("A", 1000),
                new Line("B", 2500)
        ));

        Line oldFirst = lines.get(0);

        lines.replaceAll(line ->
                new Line(
                        line.sku(),
                        Math.multiplyExact(line.cents(), 2L)
                )
        );

        System.out.println("lines=" + lines);
        System.out.println("oldFirst=" + oldFirst);
    }
}
~~~

~~~bash
javac -encoding UTF-8 PriceUpdateDemo.java
java PriceUpdateDemo
~~~

**Stdout:**

~~~text
lines=[Line[sku=A, cents=2000], Line[sku=B, cents=5000]]
oldFirst=Line[sku=A, cents=1000]
~~~

**Notes for real-world application:**

1. **replaceAll** updates exactly **two List elements**; it does not alter the old Line records still referenced elsewhere.
2. The currency unit chosen is **cents**, avoiding binary floating-point rounding errors of double when dealing with fixed-smallest-unit money.
3. **Math.multiplyExact** checks overflow for each calculation. If an error occurs midway, **replaceAll has no mechanism to roll back the entire List**; design a validation or precomputation step when updates must be all-or-nothing.
4. **record** only ensures component references are not reassigned after construction; it does not automatically make mutable objects inside a record immutable. In this example, components are String and long, so it is appropriate.
5. If real pricing requires taxes, exchange rates, or complex rounding rules, use a suitable data model such as BigDecimal and dedicated business rules. **replaceAll** is only an element replacement mechanism, not a complete pricing engine.

## 6. Which Lists Support replaceAll?

**replaceAll is an optional operation of List.** Whether elements can be replaced depends on the implementation, not merely the declared type **List<E>**.

| List Creation Source | Can Replace Elements with replaceAll? | Notes |
|---|---|---|
| **new ArrayList<>(...)** | Yes | Supports add/remove and element replacement; does not imply concurrency safety |
| **new LinkedList<>(...)** | Yes | ListIterator supports element replacement |
| **Arrays.asList(array)** | Yes | **Fixed-size**, backed by the array; element replacement reflects in the array |
| **List.of(...)** | No | Unmodifiable list; element replacement throws UnsupportedOperationException |
| **List.copyOf(...)** | No | Unmodifiable result; cannot replace individual elements |
| **Collections.unmodifiableList(backing)** | Not through the view | View disallows replacement through it; backing list if mutable can still be modified separately |
| **new ArrayList<>(List.of(...))** | Yes | Creates a new mutable List, copying element references |
| **parent.subList(from, to)** | Depends on backing | A view over a slice of parent; replacing via view can modify parent |

**"Fixed-size" differs from "unmodifiable":** **Arrays.asList** disallows **add/remove** that change length, yet still allows **set/replaceAll**. Conversely, **List.of** disallows replacing elements even without changing size.

### 6.1. Arrays.asList: Fixed-Size List That Allows Replacing Elements

Save as **ListImplementationDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class ListImplementationDemo {
    public static void main(String[] args) {
        Integer[] array = {1, 2, 3};

        List<Integer> fixed = Arrays.asList(array);
        fixed.replaceAll(x -> x * 10);

        System.out.println("fixed=" + fixed);
        System.out.println("array=" + Arrays.toString(array));

        try {
            fixed.add(40);
        } catch (UnsupportedOperationException ex) {
            System.out.println(
                    "fixedAdd=UnsupportedOperationException");
        }

        List<String> unmodifiable = List.of("a", "b");
        try {
            unmodifiable.replaceAll(String::toUpperCase);
        } catch (UnsupportedOperationException ex) {
            System.out.println(
                    "listOf=UnsupportedOperationException");
        }

        List<String> parent = new ArrayList<>(
                List.of("a", "b", "c", "d")
        );

        parent.subList(1, 3).replaceAll(
                s -> s.toUpperCase(Locale.ROOT)
        );

        System.out.println("parent=" + parent);
    }
}
~~~

~~~bash
javac -encoding UTF-8 ListImplementationDemo.java
java ListImplementationDemo
~~~

**Stdout:**

~~~text
fixed=[10, 20, 30]
array=[10, 20, 30]
fixedAdd=UnsupportedOperationException
listOf=UnsupportedOperationException
parent=[a, B, C, d]
~~~

Explanation:

- **Arrays.asList(array)** returns a List backed by **that exact array**. Thus replaceAll updates values in the array.
- **fixed.add(40)** changes the size, so it is unsupported.
- **List.of("a", "b")** is unmodifiable, so **replaceAll** throws **UnsupportedOperationException**. Do not wrap this call in logic depending on "whether anything changed"; the operation is not permitted.
- **parent.subList(1, 3)** is a view containing only the elements at indices **1 and 2**. Calling replaceAll on the view turns **parent** into **[a, B, C, d]**. **fromIndex** is inclusive, **toIndex** is exclusive.

**Be careful with subList:** Because it is backed by the original list, do not structurally modify the original list (such as add/remove outside the view) while using the view. Per the API, if the backing list is structurally modified outside the view, the semantics of the view become undefined.

### 6.2. Want to Update a List Obtained from List.of?

Create a mutable copy first:

~~~java
List<String> source = List.of("an", "binh", "chi");

List<String> editable = new ArrayList<>(source);
editable.replaceAll(String::toUpperCase);

// editable == [AN, BINH, CHI]
// source == [an, binh, chi]
~~~

This illustrative snippet requires importing **List** and **ArrayList**. This is a **List copy** operation, not a deep copy of all element objects. With immutable Strings in the example, the outcome is straightforward; with mutable objects, the copied List initially holds references to the same objects until an element is replaced by another object.

## 7. replaceAll Compared with Stream.map, List.set, and Related APIs

| API | Main Job | Modifies Source List? | Return Value |
|---|---|---|---|
| **list.replaceAll(UnaryOperator<E>)** | Computes a new value for **every position**, replaces directly in List | **Yes**, if supported | **void** |
| **list.set(index, value)** | Replaces **one specific position** | **Yes**, if supported | Previous element E |
| **stream.map(Function<T,R>)** | Declares data transformation in a pipeline | **Not under standard semantics**, if mapper is pure | **Stream<R>** |
| **source.stream().map(...).toList()** | Creates a **new result List** from transformations | No, if mapper is pure | Unmodifiable List<R> |
| **Collections.replaceAll(list, old, new)** | Replaces **elements equal to old** with new | Yes, if List supports it | **boolean** |
| **list.sort(comparator)** | Reorders **the order** of elements | Yes, if supported | **void** |
| **list.removeIf(predicate)** | **Removes** elements matching a condition | Yes, if supported | **boolean** |

### 7.1. When to Choose replaceAll?

Choose **replaceAll** when:

- You **intentionally** want to update the existing List.
- Every position still holds an element of **the same type E**.
- The List supports element replacement; no change in element count is needed.
- Callers understand the consequence that every reference to the List sees the new contents.
- There is no requirement for automatic rollback or parallel execution of the operation itself.

Choose **Stream.map(...).toList()** or a collector when:

- You want to **keep the source List unchanged**.
- You want to change types, e.g., **String → Integer**, or build an immutable List.
- You want a multi-step **filter/map/sorted** pipeline without mutating the source.
- You want to avoid unexpected side effects when multiple places reference the original List.

### 7.2. replaceAll Is Not the Same as Collections.replaceAll

~~~java
List<String> values = new ArrayList<>(
        List.of("A", "B", "A")
);

values.replaceAll(s -> s + "!");

// values == [A!, B!, A!]
~~~

By contrast:

~~~java
List<String> values = new ArrayList<>(
        List.of("A", "B", "A")
);

boolean changed = java.util.Collections.replaceAll(
        values, "A", "X"
);

// changed == true; values == [X, B, X]
~~~

The two snippets above are **independent illustrations**; do not place them in the same scope because of duplicate variable names. **Collections.replaceAll** replaces elements equal to **oldVal** (according to appropriate equality rules); **List.replaceAll** applies an operator to **each element**, capable of producing different values based on each input.

### 7.3. List's replaceAll Differs from Map.replaceAll

**Map.replaceAll((key, value) -> newValue)** receives **key + value** and updates **values** in the Map; **List.replaceAll(value -> newValue)** receives only the **element value** and operates by **list position**. Do not swap List's **UnaryOperator<E>** signature with Map's **BiFunction<K,V,V>**.

Both remain current APIs in modern Java, but they differ in data structure and semantics.

### 7.4. String.replaceAll Is Not List.replaceAll

**"abc".replaceAll(regex, replacement)** is a method on **String** using regular expressions to create a replacement string, not an operation to replace each element in a List. Sharing the name **replaceAll** does not make their signatures or effects the same.

## 8. Correctness When the Operator Involves null

### 8.1. Null Input Values

A mutable List like ArrayList can contain **null**. If you use a method reference or lambda that invokes a method on the element without handling null, a **NullPointerException** can occur:

~~~java
// Risky if values contains null:
values.replaceAll(String::trim);
~~~

This is an illustrative snippet assuming **List<String> values** was created elsewhere. **String::trim** needs an actual string to invoke the method.

Establish a business policy:

- **Reject null:** validate the source before transforming and fail explicitly.
- **Allow missing data:** replace with a meaningful default value.
- **Drop null values:** this changes the element count, so use an appropriate approach such as **removeIf(Objects::isNull)** if the List supports removal, or build a new List via filter; **replaceAll** is not a removal operation.

Example handling null with a placeholder value:

~~~java
List<String> nullable = new ArrayList<>(
        Arrays.asList("A", null, "C")
);

nullable.replaceAll(s ->
        s == null ? "(missing)" : s.toLowerCase(Locale.ROOT)
);

// nullable == [a, (missing), c]
~~~

This illustrative snippet requires importing **java.util.List**, **ArrayList**, **Arrays**, and **Locale**.

### 8.2. Operator Returning null

An operator may return **null** if the List **allows null elements**:

~~~java
List<Integer> values = new ArrayList<>(
        List.of(1, 2, 3)
);

values.replaceAll(x -> x == 2 ? null : x);

// values == [1, null, 3]
~~~

However, a List whose rules forbid null can throw **NullPointerException** if the operator returns null. Do not assume **List.replaceAll** always forbids null or always accepts null; it depends on the List implementation.

**Passing a null operator itself** is also invalid: calling **replaceAll(null)** throws **NullPointerException** per the API contract.

### 8.3. Numeric Limits Inside the Operator

Example:

~~~java
scores.replaceAll(n -> n * 1_000_000);
~~~

Even if the list operation is valid, **int** multiplication inside can overflow if values are too large. When overflow must be detected, use **Math.multiplyExact(...)**; if the data domain can exceed the current type, design elements as **Long/BigInteger/BigDecimal** as required rather than casting after arithmetic has already gone wrong.

**replaceAll does not verify arithmetic semantics for you.** It simply calls the operator and stores the returned result.

## 9. If the Operator Throws an Exception: No Default Rollback

A false assumption is that if transformation fails on the third element, the List automatically reverts to its initial state. **List.replaceAll is not an atomic transaction.**

Save as **ReplaceAllEdgeCasesDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class ReplaceAllEdgeCasesDemo {
    public static void main(String[] args) {
        List<Integer> values = new ArrayList<>(
                List.of(1, 2, 3, 4)
        );

        try {
            values.replaceAll(x -> {
                if (x == 3) {
                    throw new IllegalArgumentException("bad3");
                }
                return x * 10;
            });
        } catch (IllegalArgumentException ex) {
            System.out.println("error=" + ex.getMessage());
        }

        System.out.println("partial=" + values);

        List<String> nullable = new ArrayList<>(
                Arrays.asList("A", null, "C")
        );

        nullable.replaceAll(s ->
                s == null
                        ? "(missing)"
                        : s.toLowerCase(Locale.ROOT)
        );

        System.out.println("nullable=" + nullable);

        List<Integer> allowNull = new ArrayList<>(
                List.of(1, 2, 3)
        );

        allowNull.replaceAll(x -> x == 2 ? null : x);
        System.out.println("allowNull=" + allowNull);
    }
}
~~~

~~~bash
javac -encoding UTF-8 ReplaceAllEdgeCasesDemo.java
java ReplaceAllEdgeCasesDemo
~~~

**Stdout on modern JDK for the ArrayList in the example:**

~~~text
error=bad3
partial=[10, 20, 3, 4]
nullable=[a, (missing), c]
allowNull=[1, null, 3]
~~~

**Analysis:** In this ArrayList example, the first two elements were already multiplied by 10 before the operator threw an exception at value 3. The List remains in a **partially transformed** state. The API contract states that exceptions thrown by the operator are propagated to the caller, but **does not promise to undo** prior changes. Do not deduce that every List implementation exhibits the exact same intermediate state for every kind of failure.

### 9.1. When Business Logic Requires "All or Nothing"

A simple approach is to **compute results first in a separate List**, replace the original data only after all transformations succeed, and control when the result is published. For example, if the system allows swapping a **reference**:

~~~java
List<Integer> source = new ArrayList<>(
        List.of(1, 2, 3, 4)
);

List<Integer> calculated = source.stream()
        .map(Math::incrementExact)
        .toList();

// Only after all computations succeed do we choose to publish calculated.
// Not replaceAll, and does not mutate source's contents.
~~~

This is an illustrative snippet. This approach **does not automatically turn mutating a shared List into a transaction**: if you subsequently call **clear/addAll** to copy results into a shared List, that update step itself can be partially observed or fail. Strict atomicity requirements need synchronization/transactional mechanisms at the appropriate data-structure and ownership level.

If callers can use a **new List reference** rather than requiring mutation of the exact original instance, precomputing and **publishing the new reference** at a safe boundary is usually easier to control.

### 9.2. Avoid Operators with External Side Effects

Do not send emails, write to a database, update external services, or increment global counters inside an operator just because you are transforming List elements. If an error occurs midway, side effects may have already happened even though the list transformation did not complete. Separate **computation**, **validation**, and **persistence** into steps with clear rules.

## 10. Side Effects and Structural List Modification During replaceAll

**Do not structurally modify the same List from inside the operator**, such as adding/removing elements while it is being traversed:

~~~java
// WRONG illustrative snippet: operator interferes with the same List.
values.replaceAll(x -> {
    values.add(x + 100);
    return x;
});
~~~

The example assumes **values** is a mutable List. Behavior can trigger **ConcurrentModificationException**, unpredictable results, or implementation-dependent failures. Fail-fast is not a safety mechanism to rely upon; the right approach is **not interfering with the structure of the List being traversed**.

If you need to add/remove elements by criteria, use a different operation:

- **removeIf(predicate)** if the goal is removing elements.
- **filter/flatMap** in a Stream and then build a new List if the element count may change.
- Collect new elements into a separate List and manage replacing the source per application requirements.

Do not use **replaceAll** as a workaround to create/delete positions: the operator contract only returns **one replacement E for one current E**.

## 11. Thread Safety and Parallel Processing

**List.replaceAll is not a parallel mechanism.** Its signature has no **parallel** option, does not split work across threads by default, and does not itself guarantee thread safety for the List. If multiple threads update an **ArrayList** concurrently or read the List while a thread calls replaceAll, synchronization must be organized according to the data's contract.

Example to avoid:

~~~java
// Do not use a shared mutable List inside parallelStream.forEach:
items.parallelStream().forEach(item -> {
    sharedList.add(transform(item));
});
~~~

This is an illustrative example depending on **items**, **sharedList**, and **transform(...)** from the application. If **sharedList** is an ArrayList, concurrent add calls from multiple threads are unsafe.

Similarly, do not use **parallelStream().forEach(...)** to manually replace indices of a shared List hoping to go faster. Mixing side effects with the traversed source makes code hard to maintain and can violate non-interference constraints.

For transformations that do not need to be in-place, a Stream using a stateless mapper and collecting a new result expresses intent better:

~~~java
List<String> upper = source.parallelStream()
        .map(s -> s.toUpperCase(Locale.ROOT))
        .toList();
~~~

This illustrative snippet assumes **source** is a List<String> with no nulls and imports **List** and **Locale**. This approach does not guarantee faster execution; benchmark if performance is the reason for using parallel.

### 11.1. Should You Use Collections.synchronizedList?

**Collections.synchronizedList** provides a wrapper for synchronized access per its contract, but it does not provide an atomic across-all-observers transformation when combined with other operations without holding the lock properly. In particular, if the application has multi-step related read/write operations or iteration, you must follow the synchronization rules specified by the wrapper's documentation.

Do not deduce that merely calling synchronizedList turns every List update workflow into a transaction. Concurrency design should consider data sharing scope, critical section length, and consistency requirements.

### 11.2. What About CopyOnWriteArrayList?

**CopyOnWriteArrayList** has its own concurrency characteristics and implements **replaceAll(...)** according to the class contract. However, that does **not** mean calling it on any List offers the same guarantees, cost, or snapshot semantics. Choosing a data structure should depend on read/write frequency characteristics and class documentation; do not convert every ArrayList to CopyOnWriteArrayList just to use replaceAll.

## 12. Performance, Design Implications, and Testing

For typical Lists, **replaceAll** performs one transformation per element. Typically, for **n** elements, total work is around **O(n)** plus the operator's cost per element. However, there is no absolute time guarantee for every custom List or every operator (an operator may be very expensive or throw errors).

**Common benefits:**

- Concise statement, clear intent: update each element of the **existing List**.
- No need to write manual index loops.
- No need to allocate a new result list solely to replace elements.
- Preserves element order and count under normal usage (when the operator does not disrupt the source).
- Supports lambdas, method references, and domain validation logic.

**Costs/risks:**

- May allocate a new object for each element; in-place at the List level **does not mean zero allocations**.
- Mutations are observable through aliases; unsuitable when the old List must remain immutable.
- Can fail partway through, leaving partial state.
- Unmodifiable Lists do not support it.
- Does not automatically handle race conditions, rollback, or parallel computation.
- If the operator contains I/O or side effects, timing and correctness depend on factors outside List replacement.

### 12.1. Tests You Should Have

When using replaceAll in production, test:

1. **Empty list** and single-element List.
2. Normal values, duplicate values, empty strings, whitespace, and Unicode characters.
3. Sources containing **null** or operators returning null, according to business policy.
4. **ArrayList**, **Arrays.asList**, **List.of**, and **subList** views if the application accepts multiple List types.
5. **ArithmeticException** from calculations, or data validation exceptions.
6. **Mutable** objects shared across multiple references.
7. Outcomes when one transformation step fails, especially if business logic requires atomicity.
8. Concurrent reads/writes if the List is genuinely shared across threads.

**Do not check only list.size()**: replaceAll typically preserves element count even when every value has changed. Tests must inspect the value at each position and list invariants.

### 12.2. Quick Decision Matrix

| Question | Prefer |
|---|---|
| Need to replace **all elements** directly inside a mutable List? | **list.replaceAll(operator)** |
| Only replacing **one position** given an index? | **list.set(index, value)** |
| Only replacing elements **equal to an old value**? | **Collections.replaceAll(list, old, new)** |
| Need a new result List, source unchanged? | **stream().map(...).toList()** |
| Need to change type **E → R**? | **Stream.map(Function<E,R>)** and collect |
| Need to **remove** elements? | **removeIf** or Stream.filter + collect |
| Need to **sort** positions? | **List.sort(comparator)** or Stream.sorted + collect |
| Need to replace a **slice** of a mutable List? | **subList(from, to).replaceAll(...)** (understanding backing views) |
| Source List does not permit replacement? | **new ArrayList<>(source)** then replaceAll, or create a new List via Stream |
| Need all-or-nothing updates? | Compute/validate separately and design a commit step, without relying on replaceAll |

## 13. Common Mistakes

**Mistake 1 — Assuming replaceAll returns a new list.**

~~~java
// WRONG: replaceAll returns void.
List<String> result = names.replaceAll(String::toUpperCase);
~~~

Call **names.replaceAll(...)** and then read **names**. If you want a new List, use Stream or create a mutable copy first.

**Mistake 2 — Calling it on List.of.**

~~~java
List<String> names = List.of("a", "b");
names.replaceAll(String::toUpperCase); // UnsupportedOperationException
~~~

Use **new ArrayList<>(names)** when intentionally modifying a copy.

**Mistake 3 — Thinking Arrays.asList disallows all modification.**

~~~java
Integer[] source = {1, 2};
List<Integer> values = Arrays.asList(source);
values.replaceAll(x -> x + 1); // Valid on an array-backed list
~~~

Only operations that change **size**, such as add/remove, are unsupported on that list. Remember that modifying the List reflects back into the array.

**Mistake 4 — Using an operator that returns the wrong type.**

~~~java
// WRONG for List<String>:
names.replaceAll(String::length);
~~~

**String::length** returns Integer, not String. To transform to Integer, use **names.stream().map(String::length).toList()**.

**Mistake 5 — Not handling null.**

~~~java
names.replaceAll(String::trim); // NPE if null elements exist
~~~

Only use when input is confirmed not to contain null or a missing-data handling policy is in place.

**Mistake 6 — Creating overflow risk in the lambda.**

~~~java
prices.replaceAll(x -> x * 1_000_000);
~~~

Operations on int/long can overflow. Use Math.*Exact methods or sufficiently wide numeric types when exactness is required.

**Mistake 7 — Thinking replaceAll rolls back.** If an operator throws an exception on a later element, earlier elements may already have been replaced.

**Mistake 8 — Treating mutable objects as immutable.** When an operator directly updates properties of an object, changes can be observed through aliases outside the List even if the same object is returned.

**Mistake 9 — Structurally modifying the List inside the operator.** Can break traversal correctness; do not rely on fail-fast as a protective layer.

**Mistake 10 — Using a List view and forgetting the backing list.** **subList.replaceAll** modifies elements in the original list; clarify the impact before calling.

**Mistake 11 — Confusing List.replaceAll with Map.replaceAll or String.replaceAll.** Their signatures and semantics are completely different.

**Mistake 12 — Equating "in-place" with "zero memory allocation".** An operator creating a new object or String each time still allocates even though **no new result List is created**.

## 14. Self-Check Questions

**Question 1.** What does **List.replaceAll(...)** return, and does it create a new List?

**Question 2.** Given **List<Integer> a = new ArrayList<>(List.of(1, 2, 3))**; after **a.replaceAll(x -> x * 3)**, what is the value of a?

**Question 3.** If **List<String> a = List.of("an", "binh")**, is calling **a.replaceAll(String::toUpperCase)** valid at runtime? What should you do if you want a new mutable copy?

**Question 4.** **Arrays.asList(array)** does not support **add**, so does it support **replaceAll**? What happens to the source array?

**Question 5.** Which List does **list.subList(1, 3).replaceAll(...)** affect?

**Question 6.** Can **List<String>** use **replaceAll(String::length)** to become **List<Integer>**?

**Question 7.** If the operator throws an exception on the third element, does the List automatically roll back to its original state?

**Question 8.** If you want to **preserve the source List**, should you use replaceAll or **stream().map(...).toList()**?

**Question 9.** Why can a lambda that mutates a property of a mutable object affect references outside the List?

**Question 10.** How do **Collections.replaceAll(list, old, new)** and **List.replaceAll(operator)** differ in purpose?

**Answers:**

1. **Returns void** and **replaces elements directly inside the List it is called on**, without creating a new result List.
2. **[3, 6, 9]**, size remains 3.
3. **No**; List.of is unmodifiable and throws UnsupportedOperationException. Create **new ArrayList<>(a)** before calling replaceAll, or use Stream to obtain a new result List.
4. **Yes** for array-backed Arrays.asList; replacing List elements updates the corresponding positions in the source array.
5. It affects **both the subList view and the original backing List** at indices in the range [1, 3).
6. **No**, because UnaryOperator<String> must return String. Use Stream.map to change types.
7. **No**; earlier elements may already have been replaced. A precompute/commit mechanism is needed if business logic requires atomicity.
8. Use **stream().map(...).toList()** with a side-effect-free mapper.
9. Because the List and other parts of the application can hold **references to the same object**; mutating the object's state is observable through all those references.
10. **Collections.replaceAll** replaces elements matching **old** with **new**; **List.replaceAll** recomputes **every element** using a function.

## 15. Takeaways and References

- **List.replaceAll(UnaryOperator<E>)** is an **in-place element replacement** operation; same List instance, same number of positions in valid usage, **does not return a List**.
- **UnaryOperator<E> takes E and returns E**; cannot be used to change the generic element type.
- **ArrayList** and **LinkedList** allow element replacement; **Arrays.asList** is fixed-size but allows replacement; **List.of/List.copyOf** disallow replaceAll.
- **subList** is a view, so it can modify the backing List.
- **No automatic rollback** when the operator throws an exception. Avoid side effects and structural source modifications inside the operator.
- **Stream.map(...).toList()** is appropriate when you want a new result List and keep the source unchanged, whereas **replaceAll** is used when you **intentionally** want to mutate the existing list.

Current Oracle Java API documentation:

- [List — replaceAll, set, subList, and unmodifiable lists (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html)
- [UnaryOperator — Function<E,E> (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/UnaryOperator.html)
- [Arrays.asList — fixed-size list backed by array (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html)
- [ArrayList (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayList.html)
- [Stream — map and toList (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Collections — replaceAll and List wrappers (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html)
