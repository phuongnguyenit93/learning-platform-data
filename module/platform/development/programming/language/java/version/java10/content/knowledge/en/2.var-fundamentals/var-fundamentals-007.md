# `var` and `final` in Java: Type Inference and Assignment Control

`var` lets Java **infer a local variable's type from its initializer expression**; `final` enforces that **a variable can be assigned only once**. Combining them as `final var` makes the declaration concise while clearly signaling the intent not to reassign the variable. Both mechanisms remain supported in modern Java versions.

This lesson covers Java 10 fundamentals: local-variable type inference with `var` appeared in **Java 10**; `var` syntax for lambda parameters was added in **Java 11**. The main examples are compatible with Java 17 and later and also work in Java 10, except where the lambda version is explicitly noted.

## 1. `var` infers the type at compile time

The two declarations below give the variable the same type:

~~~java
String message = "Xin chào";
var greeting = "Xin chào"; // Compiler infers String
~~~

At compile time, Java determines the static type of `greeting` as `String`. Afterward, the variable is subject to the same type-checking rules as an explicitly declared variable. `var` does **not** create dynamic typing, does not turn Java into JavaScript, and does not mean the variable can switch to another type at runtime.

~~~java
var count = 10;       // int
count = 12;           // Valid: still int
// count = "mười";    // Compile error: String cannot be assigned to int

var price = 10.5;     // double
var title = "Java";   // String
var enabled = true;   // boolean
~~~

`var` is a restricted type name used in certain syntactic positions, not a data type named `Var`, and there is **no** re-inference of the type after the variable has been declared.

### Where can `var` be used?

| Location | Valid? | Example/explanation |
| --- | --- | --- |
| Local variable with an initializer expression | Yes, Java 10+ | `var age = 20;` |
| `for` loop initializer variable | Yes, Java 10+ | `for (var i = 0; i < 3; i++)` |
| `for-each` loop variable | Yes, Java 10+ | `for (var item : items)` |
| Resource in `try-with-resources` | Yes, Java 10+ | `try (var reader = Files.newBufferedReader(path))` |
| Lambda parameter | Yes, **Java 11+**, under its own rules | `(var a, var b) -> a + b` when a suitable target type exists |
| Class field, including `static` | No | Must write an explicit type |
| Method/constructor parameter, method return type | No | Must write an explicit type |
| Local variable without an initializer expression | No | No basis to infer a type |

Loop example:

~~~java
for (var i = 0; i < 3; i++) {
    System.out.println(i);
}
// Printed lines: 0, 1, 2
~~~

`var` syntax in a local declaration applies to **one variable and one initializer expression**. For instance, `var a = 1, b = 2;` is invalid; declare two separate variables.

## 2. What does `final` restrict?

For a variable, the `final` keyword means **the variable cannot be reassigned after it has been assigned a valid value**. `final` does not determine the variable's type; the type can still be declared explicitly or inferred with `var`.

~~~java
final int maxRetries = 3;
// maxRetries = 4; // Compile error: cannot reassign a final variable

final var port = 8080; // Java infers int and also forbids reassigning port
// port = 9090;        // Compile error
~~~

The valid order is `final var name = expression;`, where `final` is a modifier and `var` enables type inference. You cannot write `var final name = ...`. Because `var` requires an initializer expression to infer the type, `final var` must also be initialized right at declaration.

A local variable with an **explicit type** can be declared `final` first and then assigned exactly once along valid control-flow branches:

~~~java
final int result;
if (args.length > 0) {
    result = 1;
} else {
    result = 0;
}
// result = 2; // Invalid: result has already been assigned
~~~

The snippet above is **illustrative code placed inside a method with a `String[] args` parameter**; it is not a standalone program. You cannot replace `final int result;` with `final var result;` because it lacks an initializer expression.

### `final` with object references: not synonymous with immutability

When `final` is attached to a reference variable, Java locks **reassignment of the reference**, not the state of the object itself.

~~~java
final var names = new java.util.ArrayList<String>();
names.add("An");                  // Valid: mutates object contents
names.add("Bình");                // Valid
// names = new java.util.ArrayList<>(); // Error: reassigning a final variable
~~~

The same holds for arrays: `final var numbers = new int[] {1, 2};` still allows `numbers[0] = 9;`. If you need a collection that does not permit adding/removing/replacing elements through its API, choose an appropriate structure such as `List.of("An", "Bình")`; the list's unmodifiability comes from the `List.of` API, **not** from `final`. Nor does `final` alone guarantee deep immutability or thread safety.

`final` can also be used with fields, method parameters, methods, and classes, though its meaning depends on context: a `final` field can only be assigned according to field initialization rules; a `final` method cannot be overridden; a `final` class cannot be subclassed. The focus of `final var` in this lesson is **local variables**.

## 3. Complete program: combining `var`, `final var`, and `for-each`

Save the following code to a file named **`VarFinalDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class VarFinalDemo {
    public static void main(String[] args) {
        var total = 10;                      // int
        total += 5;                          // var does not prevent reassignment
        final var limit = 20;                // int, cannot be reassigned

        final var names = new ArrayList<String>();
        names.add("An");
        names.add("Bình");                   // final does not lock List contents

        var numbers = List.of(1, 2, 3);      // List<Integer>
        var sum = 0;
        for (final var number : numbers) {   // number cannot be reassigned per iteration
            sum += number;
        }

        System.out.println("total=" + total);
        System.out.println("limit=" + limit);
        System.out.println("names=" + names);
        System.out.println("sum=" + sum);
    }
}
~~~

Compile and run from the directory containing the file using JDK 17+:

~~~bash
javac VarFinalDemo.java
java VarFinalDemo
~~~

Exact output:

~~~text
total=15
limit=20
names=[An, Bình]
sum=6
~~~

Explanation: `total` is inferred as `int`, so it increases from 10 to 15; `limit` is also `int`, but `final` forbids reassignment. `names` has inferred type `ArrayList<String>` and its reference is `final`, yet calling `add` still mutates the list. `numbers` is inferred as `List<Integer>`; each `number` is a separate `final` variable for each iteration, while `sum` is a regular variable so it accumulates values.

## 4. Type inference cases to watch out for

### The type comes from the right-hand expression, not the author's intent

~~~java
var index = 1;          // int, not automatically converted to long
var ratio = 1.0;        // double
var text = "hello";     // String

// index = 2L;          // Compile error: long cannot be assigned to int without conversion
~~~

The right-hand expression can be a method call. In that case, the compiler relies on the **declared return type of the method** and generic inference rules; it does not wait until runtime to guess the object's type.

### Use the diamond operator `<>` carefully

~~~java
var items = new java.util.ArrayList<String>();
// Type of items: ArrayList<String>

var unknown = new java.util.ArrayList<>();
// Type of unknown: ArrayList<Object> in this context

java.util.List<String> names = new java.util.ArrayList<>();
// Type of variable names: List<String>, per explicit left-hand type
~~~

When writing `var unknown = new ArrayList<>();`, there is no element type information on the left to infer `String`. If `String` is intended, write `new ArrayList<String>()` explicitly or use an explicit type declaration. Also distinguish the implementation type from the interface type: `var items = new ArrayList<String>()` yields a variable of type `ArrayList<String>`; if the programming contract expects `List<String>`, declaring `List<String> items = new ArrayList<>();` makes the intent clearer.

### Invalid declarations

The lines below are **intentional compile-error examples**; do not merge them into a runnable program:

~~~java
// var missing;                 // Missing initializer expression
// var unknown = null;          // Cannot infer type from null alone
// var data = {1, 2, 3};        // Requires new int[] {1, 2, 3}
// var a = 1, b = 2;            // Cannot declare multiple variables with one var
// final var late;              // final var must still be initialized immediately
// var action = () -> 42;       // Lambda needs a target type (functional interface)
~~~

For arrays, the correct form is `var data = new int[] {1, 2, 3};`. For lambdas, you can write `java.util.function.Supplier<Integer> action = () -> 42;` to provide a target type. These restrictions remain relevant in modern Java.

## 5. `var` in lambdas and the `effectively final` rule

Since **Java 11**, lambda parameters can be declared with `var` if the lambda has an appropriate target type. When writing explicit `var` types for parameters, `var` must be used consistently for **all** parameters of the lambda; do not mix `(var a, b)`.

~~~java
// Java 11+ illustrative snippet; place in a method and import BiFunction.
java.util.function.BiFunction<String, String, String> join =
        (var first, var second) -> first + " " + second;

System.out.println(join.apply("Xin", "chào")); // Xin chào
~~~

`final` also relates to lambdas through an important rule: a local variable captured by a lambda from an enclosing scope must be **final or effectively final**. *Effectively final* means the variable does not carry the `final` keyword, yet in practice is never reassigned after initialization.

~~~java
// Illustrative snippet; place in a method.
var prefix = "Chào ";
java.util.List.of("An", "Bình")
        .forEach(name -> System.out.println(prefix + name));

// prefix = "Xin chào "; // Adding this assignment causes the lambda to fail compilation
~~~

If you want to express that guarantee directly in code, write `final var prefix = "Chào ";`. Whether `var` or `final var`, the lambda does not alter the type of `prefix`.

## 6. When to use an explicit type, `var`, or `final var`?

| Situation | Suggested choice | Reason |
| --- | --- | --- |
| Initializer clearly states the type, meaningful variable name | `var service = new PaymentService();` | Avoids repeating the type name when the purpose is clear |
| Local variable that does not need reassignment | `final var timeout = Duration.ofSeconds(5);` | Concise and enforces the assignment constraint |
| Wanting to program to an abstract interface | `List<String> users = new ArrayList<>();` | Preserves a clear `List<String>` contract |
| Complex return expression, hard-to-guess inferred type | Explicit type | Readers see the intent without tracing the API |
| Field, method signature, regular parameter | Explicit type | `var` is invalid in these positions |
| Value may change across computation steps | `var total = 0;` or `int total = 0;` | Do not use `final` if reassignment is needed |

Do not choose `var` merely to shorten code: **readability of the variable's type and meaning matters more than characters saved**. `final var` is helpful when you genuinely want to lock reassignment; do not use it as a promise that the entire object is immutable.

## 7. Quick self-check

Consider the following declarations and determine each variable's type and reassignability:

~~~java
var a = 100L;
final var b = "Java";
var c = new java.util.ArrayList<Integer>();
final var d = new int[] {2, 4};
~~~

Answers:

1. `a` has type `long`, and can be reassigned a `long`-compatible value.
2. `b` has type `String`, and cannot be reassigned. `String` itself is also an immutable object type.
3. `c` has type `ArrayList<Integer>`; the reference can be reassigned and elements can be added/removed if the API allows.
4. `d` has type `int[]`; the reference cannot be reassigned, yet elements can be modified such as `d[0] = 8;`.

Takeaway: **`var` governs how the static type is declared; `final` governs whether the variable can be reassigned.** Combining these two words does not alter Java's typing rules and does not automatically make an object immutable.