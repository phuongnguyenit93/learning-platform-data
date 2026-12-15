# Local-Variable Type Inference and the Purpose of `var` (Java 10+)

## 1. What is `var` and what problem does it solve?

Since Java 10, `var` can be used in **local variable declarations** so that the compiler determines the variable's type from the **initializer expression** on the right-hand side of `=`. This feature is called *local-variable type inference*.

For example, the following two declarations produce the same variable type, `ArrayList<String>`:

```java
ArrayList<String> names1 = new ArrayList<String>();
var names2 = new ArrayList<String>();
```

With `names2`, the compiler sees that the expression `new ArrayList<String>()` has type `ArrayList<String>` and uses that exact type for the variable. The goal of `var` is to **reduce unnecessary repetition and help readers focus on the variable name and initializer value**, especially when the type is already clear on the declaration line.

Key point: Java **remains a statically typed language**. `var` is not a new data type, does not turn Java into a dynamically typed language, and does not allow a variable to change its type later. The type is decided **at compile time**; the compiler still checks assignments, method calls, and type constraints just as when you write an explicit type.

`var` is a **restricted type name**, not a full *reserved keyword*. Therefore, do not think of it as an object or class named `var`: it is simply syntax requesting type inference in valid positions.

## 2. How the compiler determines the type

Practical rule: in `var variableName = expression;`, look at the **static type of the initializer expression**. The compiler infers one concrete type; it does not guess from the meaning of the variable name and does not wait to inspect values assigned later.

| Declaration | Inferred static type | Meaning |
| --- | --- | --- |
| `var count = 10;` | `int` | An integer literal defaults to `int` if it fits within `int` range. |
| `var total = 10L;` | `long` | The `L` suffix makes the literal have type `long`. |
| `var rate = 2.5;` | `double` | A floating-point literal defaults to `double`. |
| `var active = true;` | `boolean` | Type inferred from a Boolean literal. |
| `var label = "Java";` | `String` | Type inferred from a string literal. |
| `var codes = new int[] {1, 2};` | `int[]` | The array creation expression provides a clear type. |
| `var words = List.of("a", "b");` | `List<String>` | Static return type of the `List.of` call. |
| `var names = new ArrayList<String>();` | `ArrayList<String>` | Concrete type of the `new` expression. |

In the table, `List` and `ArrayList` are types in `java.util`. The table shows the static type of each independent declaration; running a program is not required.

After inference, type checking proceeds as usual:

```java
var quantity = 5;  // quantity has type int
quantity = 8;      // Valid: int -> int
// quantity = "8"; // Compile error: String cannot be assigned to int
// quantity = 8L;  // Compile error: long cannot be assigned to int without a cast
```

For reference types, the value can still be `null` **after** the type has been determined:

```java
var message = "Xin chao"; // message has type String
message = null;           // Type-valid, though NullPointerException risk must be considered
```

Conversely, `var message = null;` is invalid: the `null` literal alone provides no type to infer.

### The static type is not necessarily the runtime object's type

`var` relies on the **static declared/return type of the expression**, rather than automatically picking the concrete subclass held inside the variable:

```java
List<String> source = new ArrayList<>();
var copy = source; // copy has type List<String>, not ArrayList<String>
```

If you write `var list = new ArrayList<String>();`, then `list` is inferred as `ArrayList<String>`, not automatically "widened" to the `List<String>` interface. When you want to express a clear programming contract against an interface, declare it explicitly: `List<String> list = new ArrayList<>();`.

## 3. Where `var` can be used in local variable declarations

### 3.1. Variables in a block

It can be used inside method bodies, constructors, or initializer blocks, provided there is a valid initializer expression:

```java
var userName = "An";                   // String
var scores = List.of(8, 9, 10);        // List<Integer>
var average = 9.0;                     // double
```

Variable names should carry clear meaning. `var result = compute();` can be hard to read if you do not know what `compute()` returns; `var scores = List.of(8, 9, 10);` is much clearer thanks to the expression on the right.

### 3.2. Standard `for` loops

```java
for (var index = 0; index < 3; index++) {
    System.out.println(index);
}
```

`index` has type `int`. Here the type is already obvious, so `var` typically makes the syntax more concise.

### 3.3. `for-each` loops

```java
List<String> languages = List.of("Java", "Kotlin");
for (var language : languages) {
    System.out.println(language);
}
```

`language` has type `String` because the elements of `languages` have type `String`. In `for-each`, the element type is inferred from the array/`Iterable`, without needing a separate `= ...` initializer expression for the loop variable.

### 3.4. Resource variables in `try-with-resources`

```java
try (var reader = new java.io.StringReader("OK")) {
    System.out.println((char) reader.read());
}
```

`reader` has type `StringReader`; the resource must still satisfy the `AutoCloseable` requirement of `try-with-resources` and is still closed automatically upon leaving the block.

### 3.5. Combining with `final`

```java
final var maxRetries = 3;  // int, maxRetries cannot be reassigned
```

`final` with `var` carries **the exact usual meaning of `final`**: the variable cannot be reassigned. If the variable holds a reference to a mutable object, `final` does not automatically make the object's internal state immutable.

## 4. Invalid cases and how to fix them

The examples below **intentionally do not compile** and serve to identify syntax/type errors:

```java
// var a;                          // Missing initializer expression
// var n = null;                   // Cannot infer a type from null
// var x = 1, y = 2;               // A single var declaration cannot declare multiple variables
// var items = {1, 2, 3};          // Array initializer needs a target type
// var numbers[] = new int[3];     // Cannot place [] after the variable name in a var declaration
// var self = self + 1;            // Cannot self-reference the variable in its own initializer
// var operation = s -> s.trim();  // Lambda requires a target type
// var length = String::length;    // Method reference also requires a target type
```

Corresponding valid ways to write them:

```java
int a;                            // Explicit declaration, assigned before use
String n = null;                  // Has an explicitly declared type
var x = 1;
var y = 2;
var items = new int[] {1, 2, 3};
var numbers = new int[3];
var self = 1;                     // Initialized from a defined value
java.util.function.Function<String, String> operation = s -> s.trim();
java.util.function.Function<String, Integer> length = String::length;
```

**Do not use `var` as the type of a field, a method/constructor parameter, or a method return type:**

```java
class InvalidExamples {
    // var age = 20;                    // Invalid: field
    // void update(var value) {}         // Invalid: method parameter
    // var getAge() { return 20; }       // Invalid: return type
}
```

In places that describe the contract of a class or method, Java requires an explicitly declared type. **Lambda parameters**, specifically, gained a `var` syntax added in **Java 11** that remains valid in modern Java, for example:

```java
java.util.function.BiFunction<Integer, Integer, Integer> add =
        (var left, var right) -> left + right;
```

Within a lambda parameter list, you cannot mix `var` with untyped parameters or explicitly typed parameters: `(var a, b) -> ...` and `(var a, int b) -> ...` are both invalid. This is an extension to lambda syntax and is **distinct** from the local-variable `var` feature introduced in Java 10.

## 5. Common type-inference pitfalls

### 5.1. Diamond `<>` lacking type context

```java
var values = new ArrayList<>(); // ArrayList<Object>, NOT ArrayList<String>
values.add("Java");
values.add(42);                 // Also valid because elements have type Object
```

When you need a list of strings, provide enough element type information:

```java
var values = new ArrayList<String>(); // ArrayList<String>
// Or prefer expressing the interface contract:
List<String> strings = new ArrayList<>();
```

Variable names like `values` or `strings` do not participate in the type inference algorithm. Nor does `var` infer generic type arguments from `add` calls appearing **after** the declaration.

### 5.2. Numeric literals determine the type up front

```java
var timeout = 1000;    // int
var largeTimeout = 1000L; // long
var ratio = 1.0;       // double
```

If you need `long`, use the `L` suffix or declare `long` from the start. Do not expect a later assignment to change the variable's type.

### 5.3. Concrete types can obscure design intent

```java
var items = new ArrayList<String>(); // Static type is ArrayList<String>
List<String> itemsByContract = new ArrayList<>(); // Static type is List<String>
```

Both create an `ArrayList`, but the second line makes it clear that consumers of the variable only need the `List` contract. This is useful when you want code to depend on an interface rather than an implementation class.

### 5.4. `var` does not make a value "any type"

```java
var name = "An";  // String
// name = 123;    // Compile error: int cannot be assigned to String
```

The type remains fixed; `var` also adds neither automatic type conversion nor runtime dynamic-typing overhead.

### 5.5. `var` can reduce readability

Compare these two declarations:

```java
var customer = repository.findById(id);
Customer customer = repository.findById(id);
```

This is an **illustrative snippet** (assuming `repository`, `id`, and type `Customer` exist). If the reader does not know the return type of `findById`, the second line is easier to understand. Prioritize clarity over forcing `var` everywhere.

## 6. Complete, runnable example for Java 17+

Save the following entire program to a file named **`VarBasicsDemo.java`**. The program uses `var` for strings, numbers, lists, loop variables, resources, and `final`.

```java
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;

public class VarBasicsDemo {
    public static void main(String[] args) throws Exception {
        var title = "Java";                  // String
        var count = 2;                       // int
        var score = 4.5;                     // double
        var tags = List.of("var", "typing");  // List<String>

        var names = new ArrayList<String>(); // ArrayList<String>
        names.add("An");
        names.add("Binh");

        System.out.println(title + " " + count);
        System.out.println(score);
        System.out.println(tags.get(0));

        for (var name : names) {             // String
            System.out.println(name);
        }

        for (var index = 0; index < count; index++) { // int
            System.out.println("index=" + index);
        }

        try (var reader = new StringReader("OK")) {    // StringReader
            System.out.println((char) reader.read());
        }

        final var limit = 3;                 // int and final
        System.out.println(limit);
    }
}
```

Compile and run (JDK 17 or newer):

```bash
javac -encoding UTF-8 VarBasicsDemo.java
java VarBasicsDemo
```

Exact output:

```text
Java 2
4.5
var
An
Binh
index=0
index=1
O
3
```

Explanation: `title` has type `String`, so concatenating with `count` yields `Java 2`; `tags.get(0)` is `"var"`; the `for-each` loop prints the two names; the standard `for` loop prints two indices; `reader.read()` reads the first character `'O'`, cast from its character code value to `char`; `limit` is a `final int` variable.

## 7. When should you use `var`, and when should you write the type?

Use `var` when the **initializer expression makes the type obvious** and the variable has a short scope—for example `var index = 0;`, `var path = Path.of("input.txt");`, or `var names = new ArrayList<String>();`. In these cases, repeating the type name adds little information.

Prefer an explicit type when it is hard for a reader to recognize the type from the expression, when the type is an important part of the design (especially `interface` vs. implementation class), when numeric literals can cause confusion (`int`/`long`/`double`), or when the value might be `null`. For example, `List<String> names = new ArrayList<>();` clearly expresses the `List` contract, whereas `var names = new ArrayList<>();` infers `ArrayList<Object>`.

You can do a quick check with three questions:

1. **Can I immediately determine the static type of the right-hand side?** If not, write the explicit type.
2. **Does the inferred type match my intent?** Pay attention to numeric literals, generics, and inferring implementation classes.
3. **Does using `var` make the code easier to read?** If it only saves a few characters while hiding important information, do not use it.

## 8. Self-check questions

**Question 1.** What variable type does `var price = 19.5;` create? Can you assign `price = "19.5";`?  
**Answer:** `double`; no, because `String` cannot be assigned to `double`.

**Question 2.** Why does `var names = new ArrayList<>();` easily cause a design bug?  
**Answer:** Without element type context, `<>` here infers `Object`, so the variable has type `ArrayList<Object>`. Specify `new ArrayList<String>()` or declare `List<String> names = new ArrayList<>();` if you need a list of strings.

**Question 3.** How do `var text = null;` and `var text = "Hi"; text = null;` differ?  
**Answer:** The first case has no initializer type to infer, causing a compile error; the second infers `String` first, and assigning `null` afterward is valid for the `String` reference type.

## 9. Key takeaways

- `var` infers the **static type from the initializer expression**, right at compile time.
- Its main benefit is eliminating redundant type information and keeping local code readable.
- Within local-variable scope, `var` can be used in statement blocks, loop variables, and `try-with-resources` resource variables; it does not replace the type of fields, method parameters, or return types.
- Do not initialize `var` directly with `null`, a lambda, a method reference, or a bare array initializer; do not declare multiple variables in a single `var` declaration.
- Choose between `var` and an explicit type based on the **clarity of the inferred type and your design intent**.

## Official references

- OpenJDK, JEP 286 — Local-Variable Type Inference: https://openjdk.org/jeps/286
- Java Language Specification, `14.4 — Local Variable Declarations: https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4
- Dev.java — Using the Var Type Identifier: https://dev.java/learn/language-basics/using-var/
- OpenJDK, JEP 323 — Local-Variable Syntax for Lambda Parameters (Java 11): https://openjdk.org/jeps/323
