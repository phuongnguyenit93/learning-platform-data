# Using `var` in Java's for-each Loop

## Goal

In Java 10 and above, `var` can replace the explicitly written type of the **element variable in an enhanced `for` loop** (commonly called *for-each*). After this lesson, you will know when to write `for (var item : source)`, how the compiler determines the type of `item`, how to use it with arrays and collections, and what pitfalls to avoid in modern Java code.

## 1. Syntax: `var` Replaces the Element Variable's Type

The standard syntax for a for-each loop is:

~~~java
for (var element : arrayOrIterable) {
    // Use element inside the loop body.
}
~~~

Where:

- `element` is a **local variable for each iteration**; its scope is within the loop body.
- `arrayOrIterable` must be a valid expression for enhanced `for`: an **array** or an object whose type implements `Iterable` (such as `List`, `Set`).
- The `:` symbol means taking elements sequentially from the iteration source; it is **not** a value assignment syntax.
- `var` requires Java 10+ and must appear in the element variable declaration position. Writing `for (String element : source)` remains completely valid.

Compare these two type-equivalent ways of writing it:

~~~java
List<String> names = List.of("An", "Binh");

for (String name : names) {
    System.out.println(name);
}

for (var name : names) {
    System.out.println(name);
}
~~~

In both loops, `name` has the **static type `String`**. The compiler infers that type from `List<String>`, so you still get type checking when calling methods or performing assignments. `var` does not create a dynamic data type.

**Difference from a regular local `var` declaration:** `var name = "An";` needs a right-hand expression to infer the type; in `for (var name : names)`, the variable receives an element on each iteration, so there is **no** `=` sign or separate initializer value.

## 2. The Variable's Type Is Determined at Compile Time

The compiler infers the type from the **element type of the iteration source**, rather than waiting until runtime to inspect what object an element actually holds.

| Iteration Source | Example | Type of the `var` Variable |
| --- | --- | --- |
| Primitive array | `for (var n : new int[]{1, 2})` | `int` |
| Reference array | `for (var s : new String[]{"a", "b"})` | `String` |
| Generic collection | `for (var s : List.of("a", "b"))` | `String` |
| `List<Integer>` | `for (var n : List.of(1, 2))` | `Integer` |
| `List<Number>` | `for (var n : numbers)` where `numbers` is `List<Number>` | `Number` |
| `Map<String, Integer>.entrySet()` | `for (var e : map.entrySet())` | `Map.Entry<String, Integer>` |

Two important consequences:

1. With an `int[]` array, `var n` is a **primitive `int`**. With `List<Integer>`, `var n` is a **reference `Integer`**, because the collection's generic holds `Integer`; arithmetic operations may trigger *auto-unboxing*, without changing the variable's static type.
2. If the iteration source is declared as `List<Number>` while the actual elements may be `Integer` or `Double`, `var element` still has static type `Number`. You can directly call only methods permitted by `Number`, even if a specific element is a subclass.

Using `var` **does not automatically turn** a raw-type iteration source into a type-safe generic collection. Explicitly declare generics for `List<T>`, `Set<T>`, or `Iterable<T>` so the element type is inferred accurately.

## 3. Complete Java 17+ Program

The example below iterates over a `List<String>`, an `int[]` array, and the entries of a `LinkedHashMap<String, Integer>`. `LinkedHashMap` preserves insertion order in this example so the printed output is deterministic.

Save to **VarForEachDemo.java**:

~~~java
import java.util.LinkedHashMap;
import java.util.List;

public class VarForEachDemo {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh");

        // name is inferred as String.
        for (var name : names) {
            System.out.println(name.toUpperCase());
        }

        int[] points = {3, 5, 7};
        var total = 0;

        // point is inferred as int.
        for (var point : points) {
            total += point;
        }
        System.out.println("Sum = " + total);

        var scores = new LinkedHashMap<String, Integer>();
        scores.put("An", 9);
        scores.put("Binh", 8);

        // entry is inferred as Map.Entry<String, Integer>.
        for (var entry : scores.entrySet()) {
            System.out.println(entry.getKey() + " -> " + entry.getValue());
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac VarForEachDemo.java
java VarForEachDemo
~~~

Expected output:

~~~text
AN
BINH
Sum = 15
An -> 9
Binh -> 8
~~~

**Why does this code work?** `names` has type `List<String>`, so the elements `name` are `String` and `toUpperCase()` is valid. `points` is `int[]`, so each `point` is `int` and can be added to `total`. `scores.entrySet()` has type `Set<Map.Entry<String, Integer>>`, allowing `entry.getKey()` to return `String` and `entry.getValue()` to return `Integer` per the generic declaration.

Note: you **cannot** iterate directly over a `Map` using `for (var entry : scores)`, because `Map` does not implement `Iterable`. With a `Map`, choose `entrySet()`, `keySet()`, or `values()` depending on your needs.

## 4. `var` Still Obeys Static Type Checking

The snippet below is an **intentional compile-time error example**, not part of the complete program in section 3:

~~~java
for (var point : new int[]{1, 2, 3}) {
    // point = "three"; // Error: cannot assign String to int.
    System.out.println(point + 1);
}

for (var text : List.of("java", "kotlin")) {
    // text = 123; // Error: cannot assign int to String.
    System.out.println(text.length());
}
~~~

`var` only eliminates typing the type name repeatedly; it **does not eliminate type checking**. If you need to make design intent explicit, writing `for (Number number : numbers)` or `for (String name : names)` remains a good choice.

For a variable declared as `final var`, Java also enforces no reassignment within the loop body:

~~~java
for (final var name : List.of("An", "Binh")) {
    System.out.println(name);
    // name = "Other"; // Error: name is a final variable.
}
~~~

The `final` keyword prevents **reassigning the variable**; it does not automatically make a referenced object immutable.

## 5. Reassigning a for-each Variable Does Not Change Collection Elements

In a loop, `var` creates a **local variable to receive each value/element in turn**. If the variable is a reference, it points to the same object as the element fetched from the collection at that moment; **reassigning the variable** only changes the local reference, not the element inside the collection.

The following example snippet can be placed inside `main` with imports `java.util.ArrayList` and `java.util.List`:

~~~java
var words = new ArrayList<>(List.of("an", "binh"));

for (var word : words) {
    word = word.toUpperCase();
}

System.out.println(words); // [an, binh]

words.replaceAll(String::toUpperCase);
System.out.println(words); // [AN, BINH]
~~~

Because `String` is immutable, `word.toUpperCase()` returns a new string. The assignment `word = ...` does not call `set` on the `List`, so the list retains its original values. When you want to transform each element in a **mutable** `List`, `replaceAll` is a clear approach.

If elements are **mutable** objects, calling a mutating method on the object itself can alter the object referenced by the collection; this is different from reassigning the `word` variable. Also avoid removing/adding elements in many collections directly during an enhanced `for`: depending on the collection, doing so may throw `ConcurrentModificationException`. When you need to filter elements, a method such as `removeIf` is usually more appropriate.

## 6. Distinguishing `var` in for-each from Other Syntaxes

**for-each loop:**

~~~java
for (var name : List.of("An", "Binh")) {
    System.out.println(name);
}
~~~

On each iteration, Java fetches the next element from the iteration source. You do not directly manipulate an index in this syntax.

**Traditional `for` loop:**

~~~java
for (var index = 0; index < 3; index++) {
    System.out.println(index);
}
~~~

Here `index` is `int`, inferred from the initializer expression `0`; this is a different use case of `var` from for-each. Choose a traditional `for` loop when you actually need an index, a custom step, or a loop condition that does not depend on visiting every element.

**A `Stream` is not directly an `Iterable`:**

~~~java
// Invalid: Stream does not implement Iterable.
// for (var s : java.util.stream.Stream.of("An", "Binh")) { ... }

// Valid on Java 17+: convert Stream to List, then iterate.
for (var s : java.util.stream.Stream.of("An", "Binh").toList()) {
    System.out.println(s);
}
~~~

The for-each syntax requires an array or an `Iterable`; it does not turn a `Stream` or an `Iterator` into an enhanced `for` source simply because you used `var`.

## 7. Common Errors

| Written Like This | Problem | How to Fix |
| --- | --- | --- |
| `for (var e = 0 : items)` | For-each does not allow a `var` declaration with `=` assignment. | `for (var e : items)` |
| `for (var e : map)` | `Map` is not an `Iterable`. | `for (var e : map.entrySet())` |
| `for (var e : stream)` | `Stream` is not an `Iterable`. | Use the `Stream` API or convert to a collection to iterate. |
| Assigning `e = newValue` to modify a list | Only reassigns the local variable. | Use an appropriate collection-modifying API, such as `List.replaceAll`. |
| Assuming `var n` over `List<Integer>` is `int` | The inferred type is `Integer`. | Remember to distinguish generic reference types from primitive arrays. |
| Using a raw `Iterable` and expecting `e` to be `String` | Raw types lose element information; the variable is typically `Object`. | Declare `Iterable<String>` or `List<String>`. |

Additionally, if a collection contains `null` references, a `var element` declaration still has its static type from the collection's generic. Calling a method on `element` when it is `null` can still cause a `NullPointerException` at runtime. `var` does not add any `null` checks automatically.

## 8. When Should You Use It?

Use `var` in for-each when the **element type is clear from the iteration source's name or declaration**, such as `List<String>`, an `int[]` array, or `map.entrySet()`. It is especially concise with lengthy types like `Map.Entry<String, Integer>`.

Prefer writing the explicit type name if the iteration source has complex generics, the inferred type is non-obvious, or seeing the type directly is important for maintainers. Code clarity matters more than syntactic brevity.

`var` does not make a loop faster or slower just by omitting the type name; type inference happens at compile time, and array or `Iterable` traversal follows standard Java rules.

## 9. Self-Check

Determine the type of the loop variable and predict the output:

~~~java
List<Integer> numbers = List.of(2, 4, 6);
var sum = 0;

for (var n : numbers) {
    sum += n;
}

System.out.println(sum);
~~~

**Answer:** `n` has static type `Integer` because the source is `List<Integer>`. The expression `sum += n` uses auto-unboxing to add integers. The printed output is `12`; `sum` remains `int`. If the source is changed to `int[]`, `n` will be inferred as `int`.

**Remember:** With `for (var element : source)`, the compiler determines the **element type from the array or `Iterable` at compile time**. The loop variable remains statically type-checked, is scoped strictly to the loop, and reassigning that variable does not modify the source element.
