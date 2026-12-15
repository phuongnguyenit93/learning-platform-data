# `var` in the Initialization Part of a `for` Loop (Java 10+)

## 1. Problem and Purpose

Starting from **Java 10**, Java allows declaring local variables using `var` when the compiler can **infer the variable's static type from its initializer expression**. This rule also applies to the **initialization part (`ForInit`)** of a standard `for` loop (*basic for loop*).

The two snippets below produce the same behavior:

```java
for (int index = 0; index < 3; index++) {
    System.out.println(index);
}
```

```java
for (var index = 0; index < 3; index++) {
    System.out.println(index);
}
```

In the second snippet, `0` is an `int` literal, so `index` **is inferred as `int` at compile time**. The compiler still performs normal type checking: `var` does not create a dynamic type, does not let `index` switch to `String` or another type later, and incurs no runtime type-inference overhead.

The **purpose** of `var` in `for` is to cut down repetitive type declarations when the counter or control variable's type is already clear from the initializer. It is an option to keep code concise and readable, not a requirement to replace every `int`, `long`, or explicit type with `var`.

## 2. Syntax: `var` Belongs Only in the Initialization Part

A standard `for` loop has the form:

```java
for (init; condition; update) {
    // Loop body
}
```

- **`init` (ForInit):** executes **once** before the first condition check. It can be a local variable declaration using `var`.
- **`condition`:** evaluated before each iteration; if `false`, the loop terminates; if `true`, the loop body executes. In Java, the condition expression must have type `boolean` or `Boolean` (unboxed when needed).
- **Loop body:** executes when the condition evaluates to `true`.
- **`update` (ForUpdate):** executes after a normal completion of the loop body, before returning to evaluate the condition. A `continue` targeting this `for` loop also goes through the update part; `break` or `return` exits the loop or method accordingly.

Example with `var`:

```java
for (var index = 0; index < 5; index++) {
    System.out.println("index = " + index);
}
```

Execution flow:

```text
index = 0 is initialized once (type int)
    ↓
Check index < 5
    ├─ false → end loop
    └─ true  → run loop body
                   ↓
               index++
                   ↓
            return to condition check
```

`index` is **one local variable of the loop**, not a fresh variable redeclared on each iteration. In the example, `var` appears only in the initialization part; the condition and update parts are **expressions**, not places to declare variable types.

## 3. How Does the Compiler Infer the Type?

The variable's type is determined from the **static type of the expression on the right-hand side of `=`**, right at the declaration point. The variable's name, its usage in the condition, and any subsequent assignments or updates **are not used to re-infer the type**.

| Declaration in Initialization Part | Inferred Type | Explanation |
| --- | --- | --- |
| `for (var i = 0; ...; ...)` | `int` | Integer literal `0` has type `int`. |
| `for (var i = 0L; ...; ...)` | `long` | Suffix `L` produces a `long` literal. |
| `for (var step = 0.5; ...; ...)` | `double` | Floating-point literals default to `double`. |
| `for (var i = Integer.valueOf(0); ...; ...)` | `Integer` | Initializer returns `Integer`; using `i++` triggers unboxing/boxing. |
| `for (var index = names.size() - 1; ...; ...)` | `int` | `List.size()` returns `int` (assuming `names` is a `List`). |

Rows containing `...` show **illustrative syntax**, not complete loops runnable verbatim.

Example using a `long` index:

```java
for (var step = 2L; step <= 6L; step += 2L) {
    System.out.println("step=" + step);
}
```

Here, `step` has type `long` throughout the loop. The output is:

```text
step=2
step=4
step=6
```

If you want `long`, write `0L` or declare `long` explicitly; `var step = 0` creates an `int` and does not automatically widen to `long` merely because the condition or update uses larger numbers.

### `var` Remains Statically Type-Checked

```java
for (var i = 0; i < 3; i++) {
    // i = "two"; // Compile-time error: i has type int
}
```

The compiler merely replaces the explicit type with the inferred type; assignment, comparison, and operator rules remain unchanged.

## 4. Variable Lifetime and Scope

A variable declared with `var` in `ForInit` has a scope covering **the initialization, condition, update, and loop body**. Once execution exits the `for` statement, that variable name is no longer in scope.

```java
for (var index = 0; index < 2; index++) {
    System.out.println(index); // Valid: used inside loop body
}
// System.out.println(index);  // Compile-time error: index is out of scope
```

You can also redeclare the same name in a **subsequent independent loop**, because the previous loop's scope has ended:

```java
for (var i = 0; i < 2; i++) {
    System.out.println("A" + i);
}
for (var i = 0; i < 2; i++) {
    System.out.println("B" + i);
}
```

Output:

```text
A0
A1
B0
B1
```

Conversely, you cannot declare a new local variable **with the same name `i` inside the loop body** while `i` from the initialization part is still in scope:

```java
// Intentionally invalid example:
// for (var i = 0; i < 2; i++) {
//     var i = 10; // Error: redeclaring a local variable name still in scope
// }
```

Distinguish between **variable name scope** and **each iteration**: the value of `i` updates across iterations; the declaration in `ForInit` does not re-run on each iteration.

## 5. Key Rules and Common Compile-Time Errors

### 5.1. An Initializer Expression Is Mandatory

`var` requires an expression that provides a type. Therefore, this example is invalid:

```java
// for (var i; i < 3; i++) { } // Wrong: missing initializer
```

Fix:

```java
for (var i = 0; i < 3; i++) {
    System.out.println(i);
}
```

If you genuinely need to declare first and initialize later, you must use an explicit type and satisfy definite assignment rules before reading. However, for a `for` loop counter, placing the initialization right in `ForInit` is usually clearest.

### 5.2. Cannot Infer a Type from `null`

```java
// for (var value = null; value != null; ) { } // Wrong: null provides no type
```

If you need a reference that may start as `null`, declare an explicit type:

```java
for (String value = null; value != null; ) {
    // Syntax illustration: this loop does not run because the condition is false
}
```

The snippet above is syntactically valid, though not useful for iteration; in real code, choose an appropriate initializer, condition, and update.

### 5.3. A `var` Declaration May Only Have **One Variable**

You cannot use commas to declare multiple local variables at once with `var`:

```java
// for (var left = 0, right = 4; left < right; left++, right--) {
//     // Wrong: var declaration with multiple variable declarators
// }
```

There are three valid alternatives, depending on your intent:

**Option 1 — Write an explicit type for multiple variables of the same type:**

```java
for (int left = 0, right = 4; left < right; left++, right--) {
    System.out.println(left + ":" + right);
}
```

Output:

```text
0:4
1:3
```

**Option 2 — Place two separate declarations before the loop** (if you need `var` for both and accept a wider variable scope):

```java
var left = 0;
var right = 4;
for (; left < right; left++, right--) {
    System.out.println(left + ":" + right);
}
```

**Option 3 — If only one counter is needed, keep a single `var` declaration in `ForInit`:**

```java
for (var index = 0; index < 4; index++) {
    System.out.println(index);
}
```

Note: Java allows **multiple update expressions** like `left++, right--` in `ForUpdate`. The "one variable" restriction applies to **a local declaration using `var`**, not to the number of expressions in the update clause.

### 5.4. Cannot Declare an Array Using a Bare Array Initializer

```java
// for (var values = {1, 2, 3}; ...; ...) { } // Wrong: missing target type for { ... }
```

Write an explicit array creation expression:

```java
for (var values = new int[] {1, 2, 3}; values.length > 0; ) {
    System.out.println(values[0]);
    break; // Explicit stop: example only illustrates how int[] is inferred
}
```

The inferred type for `values` is `int[]`. This snippet mainly illustrates valid initialization syntax; when you only want to iterate over array elements, a `for-each` loop or an index-based loop is usually more natural.

### 5.5. `final var` and Update Operators

`final var` is a type-valid declaration, yet a `final` variable **cannot be reassigned**. Thus, a loop applying `i++` to a `final` variable will fail:

```java
// for (final var i = 0; i < 3; i++) { } // Wrong: i++ modifies a final variable
```

Only use `final` when the loop does not need to modify that variable; for ordinary counters, use `var i = 0`.

### 5.6. Do Not Confuse with `for-each`

Both forms can use `var`, yet they operate by **different mechanisms**:

```java
var names = java.util.List.of("An", "Binh");

// Basic for: var index in ForInit; condition and update use index.
for (var index = 0; index < names.size(); index++) {
    System.out.println(names.get(index));
}

// Enhanced for (for-each): var name is the element variable, with no ForInit/ForUpdate.
for (var name : names) {
    System.out.println(name);
}
```

In `basic for`, `index` is inferred as `int` from `0`. In `for-each`, `name` is inferred as `String` from the element type of `List<String>`. The topic of this lesson is **`var` in the initialization part of `basic for`**.

## 6. Complete Java 17+ Program

Save the program below into **`ForVarDemo.java`**.

```java
public class ForVarDemo {
    public static void main(String[] args) {
        int sum = 0;

        // index has type int, declared once before the loop.
        for (var index = 0; index < 4; index++) {
            sum += index;
            System.out.println("index=" + index);
        }
        System.out.println("sum=" + sum);

        var names = java.util.List.of("An", "Binh");

        // The previous loop's index is out of scope: the name can be reused.
        for (var index = 0; index < names.size(); index++) {
            System.out.println(index + ": " + names.get(index));
        }

        // Other types can be used; 2L causes step to be inferred as long.
        for (var step = 2L; step <= 6L; step += 2L) {
            System.out.println("step=" + step);
        }
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac -encoding UTF-8 ForVarDemo.java
java ForVarDemo
```

Expected output:

```text
index=0
index=1
index=2
index=3
sum=6
0: An
1: Binh
step=2
step=4
step=6
```

Why does this output occur?

1. The first `index` runs from `0` to `3`; when it reaches `4`, `index < 4` becomes `false`. The sum `0 + 1 + 2 + 3` equals `6`.
2. `names` is a `List<String>`; the second loop uses a new counter variable with the same name `index` to access the two elements.
3. `step` is `long` because it is initialized with `2L`; it increments by `2` after each iteration and stops when exceeding `6L`.

No preview flags are required: local variable declarations with `var` have been an official feature since Java 10 and continue to be supported in current Java releases.

## 7. When Should You Choose `var` for Loop Control Variables?

**Use it** when the inferred type is obvious, such as `for (var i = 0; i < n; i++)` or `for (var step = 0L; step < limit; step++)`. Both keep the statement concise and let the variable name and condition stand out. However, using `var` is not the only way to write good code: `for (int i = 0; ...)` remains completely valid and often easy to read.

**Consider writing an explicit type** when the initializer expression is complex, when the type conveys crucial information for understanding the loop, or when inference produces a different type than intended. For example, `for (var cursor = openCursor(); ...; ...)` is easy to follow only if readers know what `openCursor()` returns. If the type helps explain the API, writing `Cursor cursor = openCursor()` may be clearer (this is illustrative code assuming a `Cursor` type and `openCursor` method exist).

For numeric expressions in particular, remember that `var i = 0` is `int` and `var i = 0L` is `long`. `var` does not read intent from the name `i`, does not take its type from the condition, and does not adjust its type via update expressions.

## 8. Self-Check Questions

**Question 1.** In `for (var i = 1; i <= 3; i++)`, what is the type of `i`, and how many times does the initialization part run?  
**Answer:** `int`, and the initialization part runs **once** before the loop.

**Question 2.** Why does `for (var i = 0, j = 2; i < j; i++, j--)` fail to compile?  
**Answer:** A local declaration with `var` does not allow multiple variable declarators. If both variables share the same type, use `for (int i = 0, j = 2; ...; ...)`.

**Question 3.** After exiting `for (var i = 0; i < 2; i++)`, can you call `System.out.println(i)` in the very next statement?  
**Answer:** No. `i` is only in scope within that `for` statement.

**Question 4.** Does `for (var i = 0L; i < 3; i++)` create an `int` variable because the condition compares against `3`?  
**Answer:** No. `i` has type `long` from `0L`; the comparison expression performs the appropriate numeric conversion.

## 9. Key Takeaways

- `var` in `ForInit` enables **local variable type inference from the initializer expression**, supported from Java 10 onward.
- The initialization part runs once; the inferred type is **fixed at compile time**.
- The variable is accessible in the condition, update, and `for` body; it **cannot be accessed outside the loop**.
- Each local `var` declaration can declare only **one variable**, and that variable **must have a valid initializer** (not a standalone `null` literal).
- Choose `var` when the inferred type is clear; use an explicit type when it makes the loop's intent easier to understand.

## Official Documentation

- OpenJDK JEP 286 — Local-Variable Type Inference: https://openjdk.org/jeps/286
- Dev.java — Using the Var Type Identifier: https://dev.java/learn/language-basics/using-var/
- Java Language Specification (Java SE 26), §14.4 — Local Variable Declarations: https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.4
- Java Language Specification (Java SE 26), §14.14.1 — The Basic `for` Statement: https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.14.1
