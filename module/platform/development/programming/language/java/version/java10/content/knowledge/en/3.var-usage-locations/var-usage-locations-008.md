# Requiring an Initializer Expression When Using `var` (Java 10+)

## 1. Goal and Main Rule

When declaring a **local variable** with `var` in Java, you must provide an **initializer expression right at the declaration statement** so the compiler has enough information to determine the variable's type.

```java
var count = 10;       // Valid: infers int from 10
var title = "Java";   // Valid: infers String
// var total;         // Compile-time error: missing initializer expression
```

Even though `var` was introduced in Java 10, this rule **still applies in modern Java**. `var` does not mean "declare now, assign later" or "the type will be discovered at the first assignment."

After this lesson, you will be able to:

- Identify which `var` declarations have valid initializer expressions and which are rejected.
- Explain why having `=` is not enough: the right-hand side must be an expression whose type the compiler can suitably determine.
- Distinguish raw `null` from a **typed expression** whose value may be `null`.
- Fix invalid `var` cases involving lambdas, method references, array initializers, and generics.
- Understand why enhanced `for` and lambda parameters (Java 11+) do not require `= expression` right after the variable name.
- Choose an appropriate declaration style when a program must assign variables across conditional branches.

**Scope:** `var` applies to local variables, `for` variables, and `try-with-resources` resources; distinctions for lambdas follow the corresponding Java versions. Complete program examples are written to compile on JDK 17 or higher.

## 2. Why Must It Be Initialized Immediately?

A declaration with an explicit type tells the compiler the data type even before a value is assigned:

```java
String message;   // Valid for a local variable, no value yet
message = "ready"; // Assigned later; must satisfy definite assignment before reading
```

When using `var`, the type name is omitted. The compiler needs the **initializer expression directly on the right-hand side** to infer the type:

```java
var message = "ready"; // Compiler infers String
```

The following form is **invalid**:

```java
var message;       // ERROR right at the declaration statement
message = "ready"; // This line cannot fix the error on the line above
```

This difference has nothing to do with Java "assigning a default value automatically" for `var`. **Local variables** in Java in general do not receive default values for arbitrary reading either. With an explicit type, you can defer assignment as long as you obey **definite assignment** rules before use.

### Type Inference Happens at Compile Time

With the syntax:

```java
var variableName = initializerExpression;
```

the compiler determines the type of `initializerExpression` and uses it as the **static type** of `variableName`. Inference is neither deferred to runtime nor repeated on later variable assignments.

```java
var number = 1;  // int
number = 2;      // Valid, number remains int
// number = "3"; // Error: cannot assign String to int
```

## 3. What Counts as a Valid Initializer Expression?

An initializer expression can be a literal, a computational expression, a method call with a return type, a constructor call, a cast expression, a conditional expression, or another appropriately typed expression.

| Declaration | Inferred Type | Explanation |
| --- | --- | --- |
| `var age = 18;` | `int` | Integer literal is `int`. |
| `var length = 18L;` | `long` | Suffix `L` specifies `long`. |
| `var ratio = 0.75;` | `double` | Floating-point literals default to `double`. |
| `var enabled = true;` | `boolean` | Boolean literal has a definite type. |
| `var text = "Java";` | `String` | String literal has type `String`. |
| `var size = text.length();` | `int` | Method `length()` returns `int`. |
| `var doubled = age * 2;` | `int` | Numeric expression has a definite type. |
| `var names = java.util.List.of("An", "Lan");` | `List<String>` | Generic type is inferred from the arguments. |
| `var points = new int[] {2, 4};` | `int[]` | Array creation expression has type `int[]`. |
| `var state = enabled ? "on" : "off";` | `String` | Conditional expression has type `String`. |
| `var list = new java.util.ArrayList<String>();` | `ArrayList<String>` | Constructor and type argument are explicit. |

Rows in the table are **illustrative within the same block**, ordered so `age`, `text`, and `enabled` are already declared before use.

**Distinguishing syntax and types:** Having `= expression` is a necessary condition for ordinary local declarations with `var`. However, not everything placed on the right-hand side of `=` produces an inferable type for `var`.

## 4. Missing Expression Case: Declaring First, Assigning Later

### 4.1. `var` Cannot Be Declared Empty

```java
// Wrong:
var status;
status = "READY";
```

Fix when you can determine the value immediately:

```java
var status = "READY";
```

If the value must be determined across branches that cannot or should not be combined into one expression, use an explicit type:

```java
String status;
if (isReady) {
    status = "READY";
} else {
    status = "PENDING";
}
System.out.println(status);
```

This is an **illustrative snippet inside a method**, assuming `isReady` is an existing `boolean` variable. The compiler accepts it because both branches assign `status` before it is read.

You can also use a conditional expression when simple and readable:

```java
var status = isReady ? "READY" : "PENDING"; // String
```

Choose whichever expresses intent clearly; do not insert dummy values merely to "work around" the initializer requirement.

### 4.2. `final var` Must Also Have an Initializer Expression

```java
final var threshold = 10; // Valid, type int
// final var threshold2;   // Invalid with var
```

`final` forbids reassignment after initialization. It does not replace type inference or waive `var`'s initializer requirement.

## 5. Has `=` Yet Still Invalid: Cases to Recognize

### 5.1. Initializing Directly with the `null` Literal

```java
// var name = null; // Error: null literal does not give var an inferable type
```

The rule is that **a type cannot be inferred from an expression that has only the null type**. That does not mean a variable declared with `var` can never hold `null`.

Two valid examples:

```java
var name = (String) null; // Valid: cast expression has type String
var maybeName = java.util.Optional.of("Lan").orElse(null); // Type String
```

Both can hold the value `null`, while the compiler determines the **static type `String`** from the expression.

A simpler, clearer approach if you intend to initialize directly to `null`:

```java
String name = null;
```

In real applications, if an API can return `null`, you still need to handle that possibility; `var` does not prevent `NullPointerException`.

### 5.2. Expressions Returning `void`

```java
// var result = System.out.println("Hello"); // Error: println returns void
```

Calling `println` is valid as a **statement**, yet it produces no typed value to assign to a variable:

```java
System.out.println("Hello"); // Valid
```

If you need a return value, call a method with a non-`void` return type.

### 5.3. Lambdas Without a Target Type

```java
// var action = () -> System.out.println("Running"); // Error
```

A lambda does not carry an independent type for `var` to infer in this context; it requires a **functional interface as a target type**. The clear fix:

```java
Runnable action = () -> System.out.println("Running");
action.run();
```

If desired, you can cast the lambda to create a typed expression:

```java
var action = (Runnable) () -> System.out.println("Running");
```

This form is valid, though declaring `Runnable action = ...` explicitly usually communicates the contract better.

### 5.4. Method References Also Need a Target Type

```java
// var lengthOf = String::length; // Error: no target type
```

Replace with:

```java
java.util.function.ToIntFunction<String> lengthOf = String::length;
System.out.println(lengthOf.applyAsInt("Java")); // Prints 4
```

Again, the issue is the **type of the initializer expression**, not that `var` forbids initializing from a method.

### 5.5. Direct Array Initializers Are Invalid

```java
// var numbers = {1, 2, 3}; // Error: direct array initializer
```

Fix:

```java
int[] numbers = {1, 2, 3};            // Explicit array type
var otherNumbers = new int[] {1, 2, 3}; // Array creation expression with type int[]
```

`{1, 2, 3}` is an **array initializer** requiring an array type context; `new int[] {1, 2, 3}` is an **array creation expression** with a definite type.

### 5.6. Cannot Self-Reference Inside Its Own Initializer

```java
// var next = next + 1; // Error: references the variable currently being declared
```

Fix by initializing independently and then updating:

```java
var next = 1;
next = next + 1; // next remains int, value becomes 2
```

This is not merely an "unassigned" error in a specific run: Java prohibits a `var` declaration's initializer from referencing the variable itself.

### 5.7. Cannot Declare Multiple Variables or Place `[]` After the Name in One `var` Declaration

```java
// var a = 1, b = 2;      // Error: var does not support multiple declarators at once
// var numbers[] = new int[2]; // Error: [] placed after the variable name
```

Proper way:

```java
var a = 1;
var b = 2;
var numbers = new int[2];
```

This rule prevents ambiguity around inferred types. It does not mean Java forbids array declarations or multi-variable declarations when using **explicit types**.

## 6. Initializing with Generics: Has an Expression, Yet Needs Checking the Actual Type

Having an initializer guarantees the compiler **can attempt type inference**; it does not guarantee the inferred type **matches what you intended**.

```java
var names = new java.util.ArrayList<>(); // ArrayList<Object>
names.add("Lan");
names.add(42);                           // Valid because elements are Object
```

With `var`, there is no `List<String>` target type on the left to guide type parameter inference for the diamond operator `<>`. Write:

```java
var names = new java.util.ArrayList<String>(); // ArrayList<String>
```

or declare the interface:

```java
java.util.List<String> names = new java.util.ArrayList<>();
```

Similarly:

```java
var empty = java.util.List.of();       // List<Object>
var emptyStrings = java.util.List.<String>of(); // List<String>
```

This is a classic example of a **valid initializer whose inferred type may differ from expectations**. During review, check both **validity** and **type intent**.

## 7. Distinguishing `var` Locations: With vs. Without `= initializer`

The "must have an initializer" rule applies to **local variable declarations using `var`** in the form `var name = expression`, including allowed declaration spots inside blocks and in the initialization part of a basic `for` loop.

Other constructs use the `var` notation where **the value/type is supplied by the enclosing syntax**, so they do not require writing `=`.

| Location | Example | Data Source Used to Determine Type |
| --- | --- | --- |
| Local variable in a block | `var count = 0;` | Expression `0`, infers `int`. |
| Basic `for` initialization part | `for (var i = 0; i < 3; i++)` | Expression `0`, infers `int`. |
| Resource declared in `try-with-resources` | `try (var reader = new StringReader("Hi")) { ... }` | Expression `new StringReader(...)`; resource has a type compatible with `AutoCloseable`. |
| Enhanced `for` loop variable | `for (var word : words)` | Element type of the iterated array or `Iterable`; do not write `=` on the loop variable. |
| Lambda parameter since Java 11 | `Function<String,Integer> f = (var s) -> s.length();` | Functional interface target type determines the type of parameter `s`. |

### 7.1. Basic `for` Still Requires an Initializer

```java
for (var i = 0; i < 3; i++) {
    System.out.println(i);
}
```

`var i = 0` is a variable declaration in the `for` initialization part. Omitting the initializer in the declaration (e.g., `for (var i; i < 3; i++)`) is a compile-time error.

### 7.2. Enhanced `for` Is a Different Syntax

```java
java.util.List<String> words = java.util.List.of("Java", "VM");
for (var word : words) {
    System.out.println(word);
}
```

`word` receives one element of `words` per iteration and has type `String`. You must not add `= ...` after `word` in this syntax. Therefore, the claim "everywhere `var` appears must have `=`" is **inaccurate**.

### 7.3. Lambda Parameters Using `var` Are a Java 11+ Feature

```java
java.util.function.Function<String, Integer> length =
        (var text) -> text.length();
```

`text` is a **lambda parameter**, not a local declaration with a right-hand initializer. Its type comes from the target type `Function<String, Integer>`. This form has been supported since **Java 11**, not original Java 10.

For multi-parameter lambdas, when choosing `var`, use it consistently across the parameter list, for example:

```java
java.util.function.BiFunction<Integer, Integer, Integer> sum =
        (var left, var right) -> left + right;
```

Do not confuse `var` in **lambda parameters** with writing `var lambda = (x) -> x;`: the latter still lacks a target type on the variable declaration and is invalid.

### 7.4. `var` Does Not Replace Types Everywhere

`var` is not used as the declared type of **fields, regular method parameters, or method return types**. These positions have their own declaration rules and do not switch to type inference simply by adding an initializer.

```java
// class Person { var age = 18; } // Error: var is not used for fields
// void setAge(var age) { }        // Error: var is not used as a method parameter type
// var getAge() { return 18; }    // Error: var is not used as a return type
```

The lines above **illustrate syntax errors**, not a runnable program.

## 8. Standalone Runnable Java 17+ Example

Create a file named **`VarInitializerDemo.java`**:

```java
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

public class VarInitializerDemo {
    static String findName(boolean found) {
        return found ? "Lan" : null;
    }

    public static void main(String[] args) throws Exception {
        var age = 20;                       // int
        var language = "Java";              // String
        var names = List.of("Lan", "An");    // List<String>
        var mutable = new ArrayList<String>(names);
        var maybeName = findName(false);    // String, even though it receives null
        var typedNull = (String) null;      // String
        var numbers = new int[] {2, 4};     // int[]
        var status = age >= 18 ? "adult" : "minor"; // String

        var sum = 0;                        // int
        for (var i = 0; i < numbers.length; i++) {
            sum += numbers[i];
        }

        for (var name : names) {
            System.out.println("name=" + name);
        }

        try (var reader = new StringReader("OK")) {
            System.out.println("firstChar=" + (char) reader.read());
        }

        // Lambda parameter syntax with var is supported since Java 11.
        Function<String, Integer> length = (var text) -> text.length();

        System.out.println("age=" + age);
        System.out.println("language=" + language);
        System.out.println("mutable=" + mutable);
        System.out.println("maybeNull=" + (maybeName == null));
        System.out.println("typedNull=" + (typedNull == null));
        System.out.println("status=" + status);
        System.out.println("sum=" + sum);
        System.out.println("length=" + length.apply("Java"));
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 VarInitializerDemo.java
java VarInitializerDemo
```

**Stdout result:**

```text
name=Lan
name=An
firstChar=O
age=20
language=Java
mutable=[Lan, An]
maybeNull=true
typedNull=true
status=adult
sum=6
length=4
```

**Points to observe:**

1. `age`, `language`, `names`, `mutable`, `numbers`, `status`, and `sum` all have initializer expressions directly at declaration.
2. `findName(false)` has return type `String`, so declaring `maybeName` is valid even when the runtime result is `null`.
3. `(String) null` is an expression **of type String**, unlike a bare `null` literal.
4. `i` in the basic `for` loop is initialized with `0`, while `name` in the enhanced `for` loop gets its element type from `names`.
5. `reader` is initialized by creating a `StringReader` and closes automatically via `try-with-resources`.
6. `text` in the lambda gets its type from the functional interface `Function<String, Integer>`, requiring no `= initializer`.
7. The element order of `List.of("Lan", "An")` is deterministic per argument order, so stdout in this example is deterministic.

## 9. When Delayed Initialization Is Needed, How Should You Handle It?

Do not try to force `var` using a meaningless initial placeholder, especially for data whose state is not yet ready.

### Option A: Use an Explicit Type When Multiple Branches Assign Later

```java
String result;
if (score >= 50) {
    result = "PASS";
} else {
    result = "RETRY";
}
```

This snippet assumes `score` is already declared. If an assignment branch were missing and `result` were read later, the compiler would report a **definite assignment** error. The rule still protects you against reading uninitialized variables.

### Option B: Use a Clear Initializer Expression

```java
var result = score >= 50 ? "PASS" : "RETRY";
```

This approach works well when there are only two simple branches with the same result type, initializing the variable right away.

### Option C: Move Logic into a Method with a Clear Return Type

```java
String result = computeResult(score);
// or, when the method is clearly named and the type is easy to understand:
var result = computeResult(score);
```

`computeResult` here is an **illustrative method, not yet defined**; this snippet shows method organization, not a standalone runnable program. Real methods must have a non-`void` return type and be defined or imported properly.

**Do not use dummy values just to declare with `var`**, such as initializing to `0` and overwriting in every branch when `0` has no domain meaning. Dummy values can hide logic bugs if one branch is forgotten.

## 10. Common Misconceptions and Quick Checks

| Misconception | Reality | How to Fix or Check |
| --- | --- | --- |
| "I can write `var x;` and assign later." | Invalid for local variable declarations using `var`. | Assign at declaration or write an explicit type. |
| "Having `=` is enough." | The expression must yield an inferable type; bare `null`, `void`, and targetless lambdas do not qualify. | Verify the right-hand side's type before using `var`. |
| "`var x = null;` creates a nullable variable." | A standalone `null` literal provides no type. | `String x = null;` or a typed expression. |
| "`var arr = {1, 2};` is a valid array." | A direct array initializer needs an array type. | `var arr = new int[] {1, 2};`. |
| "`var xs = new ArrayList<>();` has String elements because String is added later." | The generic type inferred at declaration may be `Object`. | Write `new ArrayList<String>()` or an explicit left-hand type. |
| "`var` in enhanced `for` also needs `=`." | `for (var x : values)` takes the element type from the source. | Distinguish enhanced `for` syntax from local declarations. |
| "I can use `var` for fields with an initializer." | `var` is invalid on fields. | Write an explicit field type. |
| "Java 10 already had `(var x) -> ...`." | Using `var` for lambda parameters is a Java 11+ feature. | Note the example's Java version accurately. |

**Checklist for reviewing a `var` declaration line:**

1. Is this actually a location where `var` is permitted?
2. If it is a regular local declaration, is there an **initializer expression on the declaration line**?
3. Does that expression have a **valid inferable type** (neither `null` nor `void`, and not a lambda/method reference lacking a target type)?
4. Does the expression self-reference the variable being declared?
5. Did you accidentally write multiple declarators, place `[]` after the variable name, or use a bare array initializer?
6. Does the actually inferred type (especially generics and primitives) match the program's intent?
7. Can readers tell the type and meaning from the initializer, or would an explicit type be clearer?

## 11. Practice Questions

Evaluate **valid / invalid**, explain briefly, and state the type when valid. Each item is an independent code snippet inside a statement block:

1. `var x; x = 1;`
2. `var x = 1L;`
3. `var x = null;`
4. `var x = (String) null;`
5. `var x = new int[] {1, 2};`
6. `var x = {1, 2};`
7. `var x = java.util.List.of("An", "Lan");`
8. `var x = new java.util.ArrayList<>();`
9. `var r = () -> System.out.println("run");`
10. `Runnable r = () -> System.out.println("run");`
11. `for (var word : java.util.List.of("A", "B")) { System.out.println(word); }`
12. `var a = 1, b = 2;`

**Answers:**

1. **Invalid**: `var` declaration lacks an initializer, even though an assignment follows.
2. **Valid**, type `long`.
3. **Invalid**: `null` literal provides no inferable type.
4. **Valid**, type `String`, current value is `null`.
5. **Valid**, type `int[]`.
6. **Invalid**: bare array initializer requires a target type.
7. **Valid**, type `List<String>`.
8. **Valid**, inferred type is `ArrayList<Object>` (check whether that matches the desired element type).
9. **Invalid**: lambda lacks a target type.
10. **Valid**, variable has type `Runnable`; the body prints only when `r.run()` is called.
11. **Valid**, loop variable `word` has type `String`; this is enhanced `for`, requiring no `=` with the variable name.
12. **Invalid**: only one declarator per `var` declaration; split into two statements.

## 12. Key Takeaways and Official Documentation

- **Local variable declarations with `var` must have an immediate initializer expression**, because the compiler derives the type from that expression.
- **Having an initializer does not guarantee inference succeeds**: bare `null` literals, `void` expressions, lambdas/method references lacking target types, and direct array initializers are common traps.
- **Enhanced `for` and lambda parameters follow different syntax:** they obtain their types/values from surrounding context rather than writing `= initializer` like ordinary local declarations.
- **Once inferred, the type is a fixed static type**; later assignments do not trigger re-inference.
- **Verify type clarity**, especially with `<>` generics and numeric literals; do not choose `var` solely to shorten code.

Current reference sources:
- [Java Language Specification (Java SE 26), §14.4 – Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.4): syntactic restrictions on `var`, initializers, and inference errors.
- [Java Language Specification (Java SE 26), §14.14.2 – Enhanced `for`](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.14.2): loop variables in `for-each` statements.
- [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): design of `var` since Java 10.
- [JEP 323 – Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): lambda parameter syntax extension since Java 11.
