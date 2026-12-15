# Relationship Between `var`, Type Inference, and Code Readability (Java 10+)

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why `var` lets the compiler infer types while Java remains a **statically typed** language.
- Predict the actual type of a variable declared with `var`, especially with primitives, collections, and generics.
- Distinguish shorter code from **more readable and maintainable** code; choose `var` or an explicit type depending on context.
- Identify invalid declarations, target-type loss issues, and refactoring risks.

**Scope:** `var` for local variables was introduced in Java 10 and continues to be supported in modern Java. This lesson covers only rules and practices that still apply; standalone runnable examples use Java 17+.

## 2. How Are These Three Concepts Related?

**`var` is a declaration syntax**; **type inference is the compiler's job**; **readability is the human reader's experience**. The three concepts are related but not synonymous:

1. When seeing `var variableName = expression;`, the compiler determines the type of the initialization expression and uses that inferred type as the variable's static type.
2. After the declaration, type checking, method access, reassignment rules, and compile errors behave identically to writing that type explicitly.
3. The reader does not see the type directly on the left; they must infer it from **the variable name, the right-hand expression, and nearby context**. When those signals are clear, `var` removes repetition; when ambiguous, `var` increases reading effort.

For example, the two declarations below have the same static type and the same meaning:

```java
String greeting = "Hello";
var greeting2 = "Hello";   // compiler infers String
```

`var` does **not** mean "a variable that accepts any type like `var` in JavaScript," does not defer type resolution until runtime, and does not default the type to `Object`.

```java
var quantity = 10;  // int
quantity = 20;      // valid
// quantity = "20"; // COMPILE ERROR: String cannot be assigned to int
```

> The right question during code review is not "Can we use `var` here?" but "Can a reader recognize the variable's **value, type, and role** faster?"

## 3. Where Does the Compiler Infer the Type From?

For a local variable declared with `var`, the compiler computes the type of the **initialization expression** as a *standalone expression* and determines the variable's type from it. Subsequent assignments **never change the initial type**.

| Declaration | Inferred type | Reason |
| --- | --- | --- |
| `var index = 0;` | `int` | Integer literal without suffix defaults to `int`. |
| `var limit = 100L;` | `long` | Suffix `L` denotes `long`. |
| `var ratio = 0.5;` | `double` | Floating-point literal defaults to `double`. |
| `var active = true;` | `boolean` | Type is explicit from the literal. |
| `var title = "Java";` | `String` | String expression. |
| `var length = title.length();` | `int` | `String.length()` returns `int`. |
| `var names = java.util.List.of("Lan", "An");` | `List<String>` | Arguments allow inferring the generic type argument. |
| `var names = new java.util.ArrayList<String>();` | `ArrayList<String>` | The type of the `new` expression is the concrete class. |

The table contains independent declaration examples; repeated variable names appear in **separate contexts**. This is **local-variable** type inference, which differs from generic type-argument inference with `<>` or in generic method calls, although the mechanisms interact.

Two important consequences:

- **The inferred type is the actual type of the expression**, not automatically an interface you might prefer. `var list = new ArrayList<String>();` has type `ArrayList<String>`, whereas `List<String> list = new ArrayList<>();` has declared type `List<String>`.
- **There is no longer an explicit target type on the left** to assist certain generic inferences. Therefore, replacing an explicit type with `var` can sometimes **change** the inferred type rather than merely shortening the syntax.

### The Inferred Type Never Changes After Initial Assignment

```java
var message = "ready"; // String
message = "done";      // valid
// message = 42;       // wrong type, does not compile
```

Even if a method called in the initialization expression might return `null` at runtime, the declared type remains fixed: `var value = map.get("missing");` takes the **return type** of `get`, rather than inferring some "null" type.

## 4. Where Is `var` Allowed and Disallowed?

`var` is a **reserved type name** in valid declaration positions, not a keyword replacing every Java type.

**Allowed (Java 10+):**

- Local variables inside a method/block body with an initializer expression: `var userName = "Lan";`.
- Initializer variables in a basic `for` loop: `for (var i = 0; i < 3; i++)`.
- Loop variables in an enhanced `for` loop: `for (var name : names)`.
- Resource variables in `try-with-resources`: `try (var reader = Files.newBufferedReader(path)) { ... }`, when the expression produces a valid resource type.
- `final` local variables: `final var count = 3;`. `final` forbids reassigning the variable, **not** mutating an otherwise mutable object.

**Not allowed in the following cases** (examples are intentionally invalid and are not standalone programs):

```java
// var missing;                    // No initializer
// var nothing = null;             // null literal provides no type to infer
// var calc = x -> x * 2;          // Lambda requires a target type
// var length = String::length;    // Method reference requires a target type
// var numbers = {1, 2, 3};       // Bare array initializer requires a target type
// var a = 1, b = 2;              // Cannot declare multiple variables at once with var
// class Box { var value = 1; }   // Cannot use var for fields
// void set(var value) { }        // Cannot use var as a method parameter type
```

Correct ways to write several of these cases:

```java
int[] numbers = {1, 2, 3};
var otherNumbers = new int[] {1, 2, 3}; // inferred as int[]

java.util.function.IntUnaryOperator twice = x -> x * 2;
java.util.function.ToIntFunction<String> getLength = String::length;
String nullable = null;
```

The valid lines above are **illustrative declarations inside a block** (not a complete Java file).

**Version distinction:** Starting in **Java 11**, `var` can also be used for **parameters of implicitly typed lambdas**; all parameters in the same list must follow a consistent syntax. For example, in an appropriate context:

```java
java.util.function.BiFunction<Integer, Integer, Integer> sum =
        (var left, var right) -> left + right;
```

This is a valid extension in modern Java; do not confuse it with capabilities of the initial Java 10 release. `var` still cannot be used to replace return types or regular method parameters.

## 5. Why Can `var` Make Code Easier to Read?

A readable declaration supplies enough information to answer three questions: **what does this variable represent, where does its value come from, and what can we do with it?**

### Case 1: The Type Is Repeated Clearly on the Right

```java
java.util.ArrayList<String> names = new java.util.ArrayList<String>();

// Shorter, still immediately shows ArrayList<String>:
var names2 = new java.util.ArrayList<String>();
```

Eliminating the repetition lets the reader focus on the name `names2` and the initialization value.

### Case 2: Type Is Obvious Through API and Local Context

```java
java.util.List<String> names = java.util.List.of("Lan", "An");

for (var name : names) {           // name is String
    var upperName = name.toUpperCase(); // upperName is String
    System.out.println(upperName);
}
```

`var` makes sense because the variable names convey their roles, the source is `List<String>`, the scope is short, and the operations are straightforward. Using `var` here does not force the reader to look up an unfamiliar method.

### Case 3: Long Intermediate Types Obscure Processing Flow

```java
java.util.Map<String, Integer> scores =
        java.util.Map.of("Lan", 10, "An", 8);

for (var entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

`entry` has type `Map.Entry<String, Integer>`. Avoiding repeating the long type lets the loop highlight its intent to process each key–value pair.

## 6. When Are Explicit Types Easier to Read?

### Case 1: The Initializer Expression Hides the Type

Compare two illustrative styles (assuming `service` and its methods are defined):

```java
var result = service.fetch();                 // Type and role are hard to see
java.util.List<String> names = service.fetchNames(); // Type contract is clearer
```

You do not need to avoid `var` for every method call. For instance, `var count = names.size();` remains easy to understand if `names` already has clear context. Prioritize clarity of **method name, variable name, and type contract**.

### Case 2: The Type Is Part of the Design Intent

```java
java.util.List<String> pending = new java.util.ArrayList<>();
```

This declaration intentionally signals that the rest of the code depends only on the **`List<String>` interface**. If you write:

```java
var pending = new java.util.ArrayList<String>();
```

then `pending` has type `ArrayList<String>`. That is completely valid for a small local variable, but readers no longer see the abstraction boundary directly in the declaration. When you want to express that boundary clearly, keep `List<String>`.

Another type-checking difference:

```java
{
    java.util.List<String> items = new java.util.ArrayList<>();
    items = new java.util.LinkedList<>(); // Valid: both are List<String>
}
{
    var items = new java.util.ArrayList<String>();
    // items = new java.util.LinkedList<String>(); // ERROR: items has type ArrayList<String>
}
```

Two independent blocks reuse the same variable name to illustrate the difference. There is no rule that **every** local variable must be declared by interface: choose based on maintainability needs and coupling to a concrete class.

### Case 3: Numeric Types or Conversions Carry Meaning

```java
long timeoutMillis = 1000; // intended to store as long
var timeout = 1000;        // inferred as int
var timeoutLong = 1000L;   // inferred as long
```

When bit width is part of the data contract, `long`, `double`, or a specific type can communicate intent better. Do not mechanically convert `long x = 1;` to `var x = 1;` because that changes the type from `long` to `int`.

## 7. The Two Most Important Traps: `var` + Generics and `var` + Literals

### 7.1. `var` Combined with Diamond `<>`

```java
java.util.List<String> a = new java.util.ArrayList<>();
var b = new java.util.ArrayList<String>();
var c = new java.util.ArrayList<>();
```

- `a`: declared type `List<String>`, and diamond infers `String` from the left-hand side.
- `b`: inferred type `ArrayList<String>` because the element type is written on the constructor.
- `c`: inferred type `ArrayList<Object>` because nothing specifies the elements are `String`. Both `c.add("x")` and `c.add(123)` may compile; that may violate your intent.

Similarly, `var empty = java.util.List.of();` does not automatically know your desired element type and is typically inferred as `List<Object>`. If you need an empty `String` list, write:

```java
java.util.List<String> emptyA = java.util.List.of();
var emptyB = java.util.List.<String>of();
```

Use one of these forms to preserve type information; **never assume generics always infer what you intend**.

### 7.2. `var` and Primitive Literals

```java
var a = 1;       // int
var b = 1L;      // long
var c = 1.0;     // double
var d = 1.0f;    // float
var flag = true; // boolean
```

The literal `1` is `int` even if you intend to use that number as a `long`. When the initial value comes from a variable or method call, `var` also depends on **the declared type of the source**, not the type you hoped for. When the exact numeric type matters, write it explicitly or use the appropriate suffix/conversion.

## 8. `var` Does Not Determine Immutability, Null Safety, or Speed

- **Not dynamic typing:** the type is locked in at compile time. Assigning an incompatible type still produces an error.
- **Does not forbid `null`:** `var result = map.get(key);` is valid if `get` has a known return type, even when the runtime result is `null`. Only `var result = null;` is forbidden because no type can be inferred from the `null` literal.
- **Not implicitly `final`:** `var n = 1; n = 2;` is valid. `final var n = 1;` forbids reassigning `n`.
- **`final var` does not freeze object state:** a mutable object can still be modified through its methods.
- **Not a performance trick:** `var` changes only how types are written in source code; runtime performance is governed by the program, data structures, and JVM, and is not guaranteed to change simply by using `var`.

Illustrative example of `final var` inside a block:

```java
final var labels = new java.util.ArrayList<String>();
labels.add("Java"); // Allowed: modifies the object's contents
// labels = new java.util.ArrayList<String>(); // Error: reassigning a final variable
```

## 9. Standalone Java 17+ Example: Balancing `var` and Explicit Types

Create **`VarReadabilityDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class VarReadabilityDemo {
    public static void main(String[] args) {
        // Explicit type states the data source's contract.
        List<String> rawNames = List.of(" Lan ", "Minh", "  An");

        // Constructor type is clear; var avoids repeating ArrayList<String>.
        var cleanNames = new ArrayList<String>();

        // Loop variable has a small scope and an easily inferred type.
        for (var rawName : rawNames) {
            var cleanName = rawName.trim();
            cleanNames.add(cleanName);
        }

        // Explicit int makes the meaning of the count obvious.
        int numberOfNames = cleanNames.size();

        System.out.println(cleanNames);
        System.out.println("First: " + cleanNames.get(0));
        System.out.println("Count: " + numberOfNames);

        // entry has type Map.Entry<String, Integer>.
        Map<String, Integer> points = Map.of("Lan", 3, "Minh", 5);
        for (var entry : points.entrySet()) {
            if (entry.getKey().equals("Lan")) {
                System.out.println("Lan points: " + entry.getValue());
            }
        }
    }
}
```

Compile and run in the directory containing the file with JDK 17 or later:

```bash
javac -encoding UTF-8 VarReadabilityDemo.java
java VarReadabilityDemo
```

Standard output:

```text
[Lan, Minh, An]
First: Lan
Count: 3
Lan points: 3
```

**Explanation of each decision:**

1. `rawNames` has type `List<String>`: the collection contract is visible right at the data boundary.
2. `cleanNames` has inferred type `ArrayList<String>`: the constructor provides full information, and the scope is a single method.
3. `rawName` and `cleanName` are both `String`: the value type is clear from the elements of `rawNames` and `String.trim()`.
4. `numberOfNames` uses explicit `int`: helps the reader immediately recognize the role of the count result; `var` would compile here too, though it is not necessarily better.
5. `entry` has type `Map.Entry<String, Integer>`: `var` keeps the loop free of noisy long generic types.

Note: `Map.of` iteration order should not be assumed; the example prints only the entry with key `"Lan"`, so the output remains deterministic.

## 10. Checklist for Choosing `var` When Writing or Reviewing Code

Check in order:

1. **Is it valid?** Is it a local variable with a suitable initializer, and does the project use a Java version supporting `var`?
2. **What is the actual inferred type?** Check constructors, method return types, generic type arguments, literals, and whether a target type was lost.
3. **Can readers tell quickly?** Do the variable name and right-hand side communicate role/type without jumping to a distant definition?
4. **Is the scope small?** Is the variable used only across a few nearby lines, or does it span a long method?
5. **Is there a type intent worth clarifying?** Are interfaces, generics, numeric types, reassignment compatibility, or data contracts worth showing on the left?
6. **Is it still clear outside an IDE?** Do not rely entirely on hover-over type hints when reviewing diffs, documentation, or logs.

Practical rule: **use `var` when the type facts are already clear and removing repetition genuinely aids readability; use an explicit type when the type itself conveys intent**. A single method can happily mix both, as in the example above.

### Common Review Pitfalls

| Symptom | Risk | Improvement |
| --- | --- | --- |
| `var x = service.get();` with generic name `x` | Readers must look up the method to learn role and type. | Use a descriptive name; when the type matters, write it explicitly. |
| `var values = new ArrayList<>();` | Elements may be inferred as `Object`. | `new ArrayList<String>()` or `List<String> values = new ArrayList<>();`. |
| Changing `long duration = 1;` to `var duration = 1;` | Type changes from `long` to `int`. | Keep `long` or use `1L` if appropriate. |
| `var` for variables spanning a long method | Hard to trace types and refactoring impact. | Narrow scope, extract methods, or declare types explicitly. |
| Converting every declaration to `var` just to reduce character count | Can obscure contracts without improving comprehension. | Evaluate each declaration in context. |

## 11. Self-Check

**Question 1.** Inside a block, what element type does `var values = new ArrayList<>();` (with `ArrayList` imported) get? How do you create an explicit `ArrayList<String>`?

**Question 2.** Does `var total = 0;` automatically become `double` when later assigned `total = 2.5;`?

**Question 3.** Why does `var f = (String s) -> s.length();` fail to compile, whereas `ToIntFunction<String> f = s -> s.length();` is valid (with the interface imported)?

**Question 4.** When does `List<String> items = new ArrayList<>();` communicate intent better than `var items = new ArrayList<String>();`?

**Question 5.** Is `final var list = new ArrayList<String>(); list.add("x");` valid?

**Answers and explanations:**

1. `ArrayList<Object>`. Explicit forms: `var values = new ArrayList<String>();` or `ArrayList<String> values = new ArrayList<>();`.
2. No. `total` is permanently `int`; assigning a `double` causes a compile error. Use `double total = 0;` or `var total = 0.0;` if you want `double`.
3. Lambdas require a functional-interface target type for inference; `var` provides no such target type. `ToIntFunction<String>` establishes a signature accepting `String` and returning `int`.
4. When you want to state an interface-based contract clearly, avoid coupling to `ArrayList`, or allow swapping implementations while keeping the variable type as `List<String>`.
5. Valid. `final` prevents reassigning the `list` reference; the `ArrayList` object remains mutable.

## 12. Takeaways and Official Documentation

- `var` **hides the type name at the declaration site; it does not remove types from Java's type system**.
- **The compiler** cares about the initialization expression and inference rules; **human readers** care about names, meaning, scope, and type contracts.
- Brevity only has value when essential information is preserved; **within the same project, use `var` and explicit types intentionally**.
- Watch out for diamond `<>`, numeric literals, and interface boundaries, because changing syntax there can change types.

Still-applicable rules and guidelines references:
- [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286).
- [OpenJDK Project Amber – FAQ on local-variable type inference](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md).
- [OpenJDK Project Amber – Style Guidelines](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-style-guide.md).
- [Java Language Specification, §14.4 – Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.4).