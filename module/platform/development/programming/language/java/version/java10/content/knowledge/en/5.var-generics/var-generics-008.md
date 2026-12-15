# Element Type in For-Each Over Arrays and Iterable with `var` (Java 10+)

In Java, the **enhanced `for`** loop (commonly called **for-each**) iterates sequentially over the elements of an **array** or an object whose type supports **`Iterable`**. Since Java 10, you can write `for (var element : source)` so that the compiler **infers the static type of `element` from the type of `source`**. This rule continues to hold in modern Java.

The core point of this lesson: **an array provides its component type; `Iterable<T>` provides its element type `T`**. `var` does not mean `Object` in all cases, does not lose generics when the source is fully typed, and does not infer types based on the concrete object in each iteration.

## 1. Syntax and Conditions for For-Each

~~~java
for (var element : source) {
    // Use element with the type inferred from source.
}
~~~

`source` must be **an expression of an array type** or **a subtype of `Iterable`**. Java determines the type of `element` at compile time, before the loop actually executes.

Compare with explicit-type syntax:

~~~java
int[] numbers = {2, 4, 6};

for (int number : numbers) {
    System.out.println(number);
}

for (var number : numbers) { // Equivalent type for number: int
    System.out.println(number);
}
~~~

Each loop snippet prints three lines: `2`, `4`, `6`. Here `var` saves writing the `int` type declaration; it **does not** change iteration order, iteration count, or value types.

In a `for-each` header, the loop variable **does not have an initializer expression**: the valid syntax is `for (var number : numbers)`, not `for (var number = 0 : numbers)`. This is a specific rule of the enhanced `for`, distinct from `var number = 0;` in an ordinary local variable declaration. Each for-each header declares **one variable**.

## 2. With Arrays: `var` Infers the Component Type

If `source` has type `T[]`, the loop variable declared with `var` has type `T`. `T` can be a primitive type, a reference type, or another array type.

| Source Type | Loop Variable in `for (var x : source)` | Notes |
| --- | --- | --- |
| `int[]` | `int` | Does not automatically become `Integer` |
| `long[]` | `long` | Preserves primitive type |
| `double[]` | `double` | Supports `double` operations |
| `boolean[]` | `boolean` | Primitive boolean values |
| `String[]` | `String` | Can call `String` API |
| `Integer[]` | `Integer` | Wrapper object type, elements may be `null` |
| `String[][]` | `String[]` | Receives one subarray per iteration |
| `Object[]` | `Object` | Does not automatically turn into each element's runtime type |

Primitive array example:

~~~java
int[] scores = {10, 20, 30};
var total = 0;

for (var score : scores) { // score has type int
    total += score;
}

System.out.println(total); // 60
~~~

Reference array example:

~~~java
String[] names = {"An", "Binh"};

for (var name : names) { // name has type String
    System.out.println(name.length());
}
~~~

The `String[]` array declares type `String` for all elements, so `name.length()` is valid. If the source is `Object[]` holding strings, `var name` still has type `Object`: calling `name.length()` will not compile because `Object` has no `length()`.

### Multidimensional arrays: inference reduces one dimension level

~~~java
String[][] groups = {{"An", "Binh"}, {"Mai"}};

for (var group : groups) { // group has type String[]
    System.out.println(group.length);
}
~~~

Output:

~~~text
2
1
~~~

`group.length` is **the number of elements in the subarray**, not the length of a string. To iterate over each string:

~~~java
for (var group : groups) {         // String[]
    for (var name : group) {        // String
        System.out.println(name);
    }
}
~~~

Any number of dimensions follows the same principle: `int[][][]` gives the outermost loop variable the type `int[][]`.

## 3. With `Iterable<T>`: `var` Infers from the Type Parameter `T`

`Iterable<T>` is the interface describing the ability to supply an `Iterator<T>` via the `iterator()` method. Many common structures such as `List<String>` and `Set<Integer>` implement `Iterable<T>`.

~~~java
java.util.List<String> labels = java.util.List.of("Java", "10");

for (var label : labels) { // label has type String
    System.out.println(label.toLowerCase(java.util.Locale.ROOT));
}
~~~

Output:

~~~text
java
10
~~~

Even though the runtime object class of `labels` may be an internal implementation of `List`, the element type still comes from **the type of the source expression at compile time**: `List<String>` is an `Iterable<String>`, so `label` is `String`.

When using a variable of type `Iterable<T>` directly, the rule is the same:

~~~java
Iterable<String> tags = java.util.List.of("spring", "java");

for (var tag : tags) {   // String, not Object
    System.out.println(tag.toUpperCase(java.util.Locale.ROOT));
}
~~~

Code using `Iterable<String>` still retains the `String` generic information. Declaring `Iterable<T>` can be useful when code only needs element traversal and does not need specific methods like `List.get(int)`.

### Custom `Iterable` implementations

A class does not need to inherit from `List` to work with for-each: it only needs to implement an appropriate `Iterable<T>`.

~~~java
Iterable<String> codes =
        () -> java.util.List.of("A", "B").iterator();

for (var code : codes) { // String
    System.out.println(code);
}
~~~

This is an **illustrative snippet placed inside a method**. The lambda is valid because `Iterable<String>` has a single abstract method `iterator()`. Using `var code` does not depend on whether `codes` was created via a lambda, a custom class, or a `List`; it depends on the `Iterable<String>` contract.

## 4. Generics Determine Which Element APIs Can Be Used

When a loop uses `var` over `Iterable<T>`, it **does not erase generic type information**.

~~~java
Iterable<String> names = java.util.List.of("An", "Mai");

for (var name : names) { // String
    System.out.println(name.length()); // Valid: String has length()
}
~~~

Change the source to `Iterable<Integer>`, and `name` correspondingly has type `Integer`, not `String`:

~~~java
Iterable<Integer> ages = java.util.List.of(18, 20);

for (var age : ages) { // Integer
    System.out.println(age.intValue());
    // age.length();    // Compile error: Integer does not have length()
}
~~~

`Iterable<Integer>` also differs from `int[]`: in `for (var age : ages)`, `age` has reference type `Integer`, whereas in `for (var age : intArray)`, `age` has primitive type `int`. Java can **auto-unbox** `Integer` to `int` when performing compatible operations, yet that does not make the initially inferred type `int`.

### When elements may be `null`

~~~java
java.util.List<Integer> maybeNull =
        java.util.Arrays.asList(1, null, 3);

for (var value : maybeNull) { // Integer, may be null
    if (value != null) {
        System.out.println(value + 1); // Unboxing when adding
    }
}
~~~

If you omit the `null` check and evaluate `value + 1` when `value` is `null`, a `NullPointerException` will occur due to unboxing. This is a property of `Integer` and the data, not a flaw of `var`.

## 5. Wildcards: What Can Be Read from `? extends` and `? super`?

Generic bounds still apply when using `var` in for-each.

### Source `Iterable<? extends Number>`

~~~java
Iterable<? extends Number> values =
        java.util.List.of(2, 3.5);

for (var value : values) {
    System.out.println(value.doubleValue());
}
~~~

Output:

~~~text
2.0
3.5
~~~

The element type is inferred from the wildcard argument with **upper bound `Number`**. You can call methods guaranteed on `Number`, such as `doubleValue()`, yet **you cannot assume every element is an `Integer`**: in the example there are both `Integer` and `Double`.

According to the specification, the inferred type is also processed via *upward projection* for synthetic type variables produced by wildcard capture. For this practical example, what matters is: **code handles elements safely under the `Number` contract** and does not depend on a specific subclass.

### Source `Iterable<? super Integer>`

~~~java
Iterable<? super Integer> values =
        java.util.List.<Number>of(3, 4);

for (var value : values) {
    Object object = value; // Always valid
    System.out.println(object);
}
~~~

Output:

~~~text
3
4
~~~

With lower bound `? super Integer`, the source type could be `Iterable<Integer>`, `Iterable<Number>`, or `Iterable<Object>`. When **reading** elements, you cannot assume it is `Integer`: the common safe level is `Object`. You cannot call `value.intValue()` directly as if the variable were guaranteed to be `Integer`.

With `Iterable<?>`, elements also have no more specific guaranteed type for calling specialized APIs; the common safe way to read is via `Object`.

Wildcards do not make `var` "dynamic". The compiler still enforces type bounds at compile time.

## 6. Generic Methods and Type Variable `T`

In generic code, if the source has type `Iterable<T>`, the loop variable is also inferred as `T` (along with the type bounds of `T`):

~~~java
static <T> void printItems(Iterable<T> items) {
    for (var item : items) { // Type T
        System.out.println(item);
    }
}
~~~

This is an **illustrative method** and must be placed inside a class. With an unbounded `T`, you cannot assume you can call `item.length()` or `item.intValue()`. If properties of `Number` are needed, use a type bound:

~~~java
static <T extends Number> double sumValues(Iterable<T> values) {
    double sum = 0;
    for (var value : values) { // T extends Number
        sum += value.doubleValue();
    }
    return sum;
}
~~~

Type `T` is preserved inside the method body; `var` does not erase the `extends Number` bound.

## 7. Complete, Runnable Program

Save the following content into **`VarForEachTypesDemo.java`**:

~~~java
import java.util.List;

public class VarForEachTypesDemo {
    public static void main(String[] args) {
        int[] scores = {2, 4, 6};
        int sum = 0;

        for (var score : scores) { // int
            sum += score;
        }
        System.out.println("sum=" + sum);

        String[][] groups = {{"An", "Binh"}, {"Mai"}};
        for (var group : groups) { // String[]
            System.out.println("group=" + group.length);
        }

        Iterable<String> tags = List.of("Java", "10");
        for (var tag : tags) { // String
            System.out.println("tag=" + tag);
        }

        Iterable<? extends Number> stats = List.of(2, 3.5);
        for (var stat : stats) {
            System.out.println("num=" + stat.doubleValue());
        }

        Iterable<? super Integer> general = List.<Number>of(3, 4);
        for (var element : general) {
            Object object = element;
            System.out.println("super=" + object);
        }

        // A developer-created Iterable.
        Iterable<String> generated =
                () -> List.of("X", "Y").iterator();
        for (var code : generated) { // String
            System.out.println("generated=" + code);
        }
    }
}
~~~

Compile and run with **JDK 17 or later**; the features in the program are compatible from **Java 10**:

~~~bash
javac VarForEachTypesDemo.java
java VarForEachTypesDemo
~~~

`stdout`:

~~~text
sum=12
group=2
group=1
tag=Java
tag=10
num=2.0
num=3.5
super=3
super=4
generated=X
generated=Y
~~~

Explanation: the `int[]` array loop sums the `int`s; the `String[][]` array is iterated as individual `String[]`s; the `Iterable<String>` source gives type `String`; the upper-bounded wildcard allows calling `Number.doubleValue()`; the lower-bounded wildcard only guarantees reading as `Object`. The custom `Iterable<String>` also works like a list source because it supplies an `Iterator<String>`.

## 8. Limitations and Common Errors

### Not every object can be used directly with for-each

~~~java
var names = java.util.List.of("An", "Mai"); // Iterable<String>
for (var name : names) {
    System.out.println(name);
}
~~~

However, `Map<K, V>` **is not** itself an `Iterable`. To iterate over key/value pairs:

~~~java
var counts = java.util.Map.of("An", 2, "Mai", 3);

for (var entry : counts.entrySet()) { // Map.Entry<String, Integer>
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

Similarly, `Stream<T>` is not itself an `Iterable<T>`, so you cannot directly write `for (var x : stream)`. For a finite `Stream` that needs for-each traversal, you can convert it to a `List` with `stream.toList()` (Java 16+) and iterate over the list; or use stream operations appropriate to the task. For example:

~~~java
var stream = java.util.stream.Stream.of("An", "Mai");
for (var name : stream.toList()) { // Java 16+
    System.out.println(name);
}
~~~

Arrays are a special case directly supported by the language in for-each; Java arrays themselves **do not implement `Iterable`**.

### Do not guess types from runtime contents

~~~java
Object[] values = {"An", "Mai"};
for (var value : values) { // Object, even though actual elements are String
    System.out.println(value);
    // value.length();      // Does not compile
}
~~~

The solution is to declare the source with the appropriate type (`String[]`, `Iterable<String>`, etc.) if the data contract allows, or perform explicit type checks when handling mixed data.

### `var` in for-each is not initialized with an equals sign

The following examples are **invalid** and not included in the runnable program:

~~~java
// for (var x = 0 : scores) { }   // Invalid: for-each header has no = 0
// for (var x, y : scores) { }    // Invalid: multiple variables in one declaration
// for (var x : 42) { }           // Invalid: int is not an array/Iterable
~~~

`var` does not change scoping rules either: the loop variable exists only inside the loop body. If you want to retain a value after the loop, declare the result variable outside, like `sum` in the complete program.

### Reassigning the loop variable does not modify the source element

~~~java
int[] values = {1, 2};

for (var value : values) {
    value += 10; // Only modifies the local variable value.
}

System.out.println(values[0]); // Still 1
~~~

Enhanced `for` receives the element value (for reference types, **the reference value**). To replace an array element at an index, use an indexed `for` loop and assign `values[i]`. When elements are objects with mutable state, you can call methods that mutate the object's state through the reference; that is different from reassigning the loop variable.

If you want to **forbid reassigning the loop variable itself**, you can write `for (final var value : values)`. `final` does not change the type of `value` and does not make the referenced object immutable.

### `null` source and `null` elements

If the source expression evaluates to `null`, for-each cannot retrieve elements and raises a `NullPointerException`. If an **element** itself is `null`, a reference-typed loop variable can receive `null`, yet calling methods on it or auto-unboxing it can fail. Validate data per the API contract rather than assuming `var` handles `null` automatically.

## 9. Quick Decision Table

| Source Expression | Type of Loop Variable `var item` | What to Check |
| --- | --- | --- |
| `new int[] {1, 2}` | `int` | Primitive type |
| `new String[] {"A"}` | `String` | `String` methods |
| `new String[][] {{"A"}}` | `String[]` | Nest loop if inner elements are needed |
| `List.of("A", "B")` | `String` | `List<String>` implements `Iterable<String>` |
| Variable `Iterable<Integer>` | `Integer` | Boxing/unboxing, possibility of `null` from source |
| Variable `Iterable<? extends Number>` | Per upper bound `Number` | Use `Number` methods |
| Variable `Iterable<? super Integer>` | Safe only as `Object` | Do not assume elements are `Integer` |
| Variable `Iterable<T>` in generic method | `T` | Consider `T`'s bounds |
| Variable `Object[]` holding strings | `Object` | Static type of source, not runtime class |

## 10. Self-Check

Determine the static type of each loop variable and state which calls are valid:

~~~java
int[] a = {1, 2};
Integer[] b = {1, 2};
String[][] c = {{"A"}, {"B", "C"}};
Iterable<String> d = java.util.List.of("X", "Y");
Iterable<? extends Number> e = java.util.List.of(1, 2.5);

for (var x : a) {
    System.out.println(x + 1);
}
for (var x : b) {
    System.out.println(x.intValue());
}
for (var x : c) {
    System.out.println(x.length);
}
for (var x : d) {
    System.out.println(x.toLowerCase(java.util.Locale.ROOT));
}
for (var x : e) {
    System.out.println(x.doubleValue());
}
~~~

**Answers:** `a` gives `int`; `b` gives `Integer`; `c` gives `String[]`; `d` gives `String`; `e` gives a type safely usable as `Number`. All calls in the example are valid. You cannot change `x.length` on `String[]` to `x.length()` because arrays have a `length` field, whereas strings have a `length()` method.

## 11. Takeaways and References

- For **arrays `T[]`**, `var` in for-each infers the component type **`T`**; for multidimensional arrays, `T` itself can be an array.
- For **`Iterable<T>`**, the element type is inferred from the generic parameter **`T`** and its associated bounds.
- The inferred type is a **static type** and does not change per object on each iteration.
- `Integer[]` and `Iterable<Integer>` yield type `Integer`, whereas `int[]` yields `int`; watch out for `null`/unboxing.
- For-each only accepts arrays or `Iterable`-compatible sources; `var` does not change this rule.

Official references: [Java Language Specification, §14.14.2 — The enhanced for statement (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.14.2) and [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286).
