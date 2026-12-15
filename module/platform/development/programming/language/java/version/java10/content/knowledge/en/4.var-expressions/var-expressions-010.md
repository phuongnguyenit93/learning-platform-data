# Conditional Operator `?:` and the Common Type Inferred with `var` (Java 10+)

## 1. Problem: Two Branches of Different Types—Which Type Does `var` Receive?

In Java 10 and later, `var` lets you declare a local variable without repeating the type name when the **initializer expression** supplies sufficient information. With the conditional operator `?:`, this raises a key question: **the variable's type is inferred from the entire expression, not just from the branch that actually executes**.

Syntax:

```java
var result = condition ? expressionWhenTrue : expressionWhenFalse;
```

Where:

- `condition` must have type `boolean` or `Boolean`.
- The operator checks the condition first, then evaluates **only one of the two** result-branch expressions.
- **The compile-time type** is computed from rules covering both branches, regardless of which branch runs at runtime.
- `var` is not a dynamic type: once the compiler infers the type, the variable is subject to Java's normal type checks.

Example:

```java
boolean isDiscounted = true;
var price = isDiscounted ? 10 : 12.5;
System.out.println(price); // 10.0
```

Even though the condition is `true` and the executed branch produces the integer `10`, the expression's type is `double` because the `int` and `double` branches undergo **numeric promotion**. The printed value is `10.0`. When choosing `var`, you must understand both how the **value** is computed and how the **type** is determined.

## 2. Execution Mechanism of the Ternary Operator

The form `condition ? a : b` can be thought of as selecting one value:

```java
String state;
if (isReady) {
    state = "ready";
} else {
    state = "waiting";
}
```

When using a conditional expression:

```java
String state = isReady ? "ready" : "waiting";
```

Both approaches pick a value based on a condition. However, the `?:` operator is **an expression with its own single type**, determined by the compiler per the Java Language Specification (JLS); this is especially important if `String` on the left is replaced with `var`.

Only the selected branch executes:

```java
boolean enabled = true;
var value = enabled ? 100 : 10 / 0;
System.out.println(value); // 100
```

The `10 / 0` branch is not evaluated in this example, so it does not throw `ArithmeticException`. The compiler **still analyzes both branches for types and syntax**; a branch with a compile error does not become valid simply because the condition normally chooses the other branch.

When the condition has type `Boolean` and its value is `null`, unboxing the condition to test `true/false` can throw `NullPointerException` before selecting a branch.

## 3. `var` Uses the Expression's Type, Not Runtime Value Inference

In local declarations:

```java
boolean premium = false;
var category = premium ? "PREMIUM" : "STANDARD"; // String
var amount = premium ? 1 : 2L;                  // long
var percent = premium ? 0.2 : 0.05;              // double
```

- `category` is `String` because both branches are `String`.
- `amount` is `long` because the `int` and `long` integer branches resolve to `long`.
- `percent` is `double` because decimal literals default to `double`.

The compiler does not wait for the program to run to learn the type. Case in point:

```java
var count = premium ? 1 : 2;
count = 3;         // Valid: int
// count = "three"; // Compile error: String cannot be assigned to int
```

`count` always has type `int` within its scope. If another type is desired, design the expression accordingly or declare a concrete type from the start.

In particular, `var`'s initializer expression is processed **as a standalone expression, without a target type from the left-hand side**. This is the crucial point when two branches carry different reference/generic types; Section 6 explains the difference compared to an explicit `List<String>` declaration.

## 4. Three Categories of Type Rules for `?:`

According to JLS §15.25, a conditional expression is classified as a **boolean conditional**, **numeric conditional**, or **reference conditional**. There is no simplistic rule like "always pick `Object`" or "always pick the left branch" that applies to every expression.

### 4.1. Boolean Conditional: `boolean` and `Boolean`

When both branches are boolean expressions:

```java
boolean flag = true;
var first = flag ? true : false;                 // boolean
var second = flag ? Boolean.TRUE : Boolean.FALSE; // Boolean
var third = flag ? true : Boolean.FALSE;         // boolean
```

Basic rule: if both branch operands have type `Boolean`, the result has type `Boolean`; otherwise, the result is the primitive type `boolean`. Where `Boolean` must be converted to `boolean`, the compiler may insert **unboxing**. A `Boolean null` value in a branch needing unboxing will cause `NullPointerException`.

Do not confuse a result inferred as `boolean` with a guarantee that all boxed operands are non-`null`.

### 4.2. Numeric Conditional: Numeric Types and Promotion Rules

When both branches are numeric expressions, the JLS applies specific rules for matching types, a primitive and its corresponding wrapper, `int` constants within `byte/short/char` range, and **binary numeric promotion** when needed.

Common examples:

| Expression | Inferred type | Explanation |
| --- | --- | --- |
| `flag ? 1 : 2` | `int` | Both branches are `int`. |
| `flag ? 1 : 2L` | `long` | Numeric promotion from `int` to `long`. |
| `flag ? 1 : 2.5` | `double` | Numeric promotion to `double`. |
| `flag ? (byte) 1 : 2` | `byte` | `int` constant value 2 fits in `byte` range (special rule). |
| `flag ? 1 : Integer.valueOf(2)` | `int` | Primitive `int` branch and corresponding wrapper `Integer`. |

The table illustrates common cases and one special case; do **not** replace the entire JLS rule set with "the `?:` operator always picks the widest numeric type". For example, `byte` paired with a fitting `int` constant can preserve type `byte`.

Either branch may undergo type conversion before the result is assigned to `var`. Therefore, never deduce the type solely from the textual form of the branch the condition currently picks.

### 4.3. Reference Conditional: Common Reference Type

When an expression does not fall into the two categories above, it is processed as a **reference conditional**.

Simple cases:

```java
var title = flag ? "Intro" : "Advanced";   // String
var defaultName = flag ? null : "Guest";    // String
```

In `defaultName`, one branch is the `null` literal and the other is `String`, so the static type can be inferred as `String`. **The runtime value can still be `null`** if `flag` is `true`; being able to infer the type does not automatically add a non-null check.

If the two branches have different reference types, the compiler may compute the **least upper bound (LUB)**—an appropriate common supertype under language rules, which may combine interfaces, generic wildcards, and in some cases an intersection type. You cannot assume the result is always `Object` or always a simple single superclass.

```java
Number value = flag ? Integer.valueOf(1) : Double.valueOf(2.5);
```

This line declares an **explicit target type** `Number`, so the assignment is checked against that type. However, in the context of the `?:` operator itself, both branches carry numeric wrapper types, so **this is a numeric conditional**, where unboxing and numeric promotion may occur before boxing for assignment to `Number`. Do not use this line as an example of reference LUB.

A clearer reference conditional example:

```java
var text = flag ? new StringBuilder("A") : new StringBuffer("B");
```

Both branches are distinct object types; `text` gets a static type determined by common reference type rules. Do not assume it is `StringBuilder` or `StringBuffer` just because the condition usually picks one branch. If the API only needs to expose a character sequence, specify explicitly:

```java
CharSequence text = flag ? new StringBuilder("A") : new StringBuffer("B");
```

`text` now has a clear `CharSequence` contract, even though each branch's runtime object retains its concrete type.

## 5. Distinguishing the "Common Type" from the Actual Object Type

Suppose two branches instantiate different implementations of the same interface:

```java
boolean chooseArray = true;
java.util.List<String> result = chooseArray
        ? new java.util.ArrayList<String>()
        : new java.util.LinkedList<String>();
```

On this line:

- **Static type of `result`:** `List<String>`, because the left-hand declaration specifies it.
- **Runtime object type:** `ArrayList` or `LinkedList` depending on the condition.
- **Callable methods:** checked by the compiler against `List<String>`, rather than switching to the runtime object's type on each run.

If written as:

```java
var result = chooseArray
        ? new java.util.ArrayList<String>()
        : new java.util.LinkedList<String>();
```

Type inference relies on a standalone reference conditional, which may produce a common type more complex than a single concrete interface name. In practice, common operations like `add(String)` usually remain callable, yet **you should not rely on a specific inferred type name when it is hard to read or when changing one branch's type could affect downstream contracts**.

Note: both versions **create only one object on the chosen branch**, never two collections simultaneously.

## 6. `var` Can Alter Generic Inference Results Due to Missing Target Type

Here is an important difference between the two declarations below:

```java
boolean chooseArray = false;

// Has target type: compiler knows List<String> is required.
java.util.List<String> names = chooseArray
        ? new java.util.ArrayList<>()
        : new java.util.LinkedList<>();
names.add("JDK");

// No target type from the left-hand side.
var inferred = chooseArray
        ? new java.util.ArrayList<>()
        : new java.util.LinkedList<>();
inferred.add(10);
inferred.add("mixed");
```

In `names`, the target type `List<String>` enables the `<>` collection creations to infer element type `String`. Hence `names.add(10)` will be rejected at compile time.

In `inferred`, `var` does not supply `List<String>` as a target type; `new ArrayList<>()`/`new LinkedList<>()` in the branches may infer type argument `Object`. As a result, both `inferred.add(10)` and `inferred.add("mixed")` can compile. This is an **unintended loss of element-type constraints**.

How to handle it:

```java
var inferredNames = chooseArray
        ? new java.util.ArrayList<String>()
        : new java.util.LinkedList<String>();
inferredNames.add("JDK");
// inferredNames.add(10); // Type error: Integer is not String.
```

Or choose an explicit `List<String>` declaration when the data contract matters more than saving type names.

In JLS terminology:

- A reference conditional is a **poly expression** when in an **assignment context** or **invocation context**, where it receives a target type.
- Outside those two contexts, it is a **standalone expression** and its type is determined from the branches.
- In `var variable = initializer;`, the compiler treats the initializer as **having no assignment context to supply a target type to the initializer itself**. Therefore, one cannot assume it behaves identically to `List<String> variable = initializer;`.

Two similar-looking declarations can yield **different generic types**. That is why you should not bulk-replace explicit declarations with `var` without inspecting the initializer.

### Do Not Confuse with Generic Method Return Types

```java
var first = java.util.List.of("a", "b"); // List<String>
```

Even though `var` supplies no target type from the left, generic invocations can still infer types from **arguments passed in**, so the example above receives `List<String>`. Problems surface most clearly when type information **is absent from the constructor/call** like `new ArrayList<>()`, or when two branches have hard-to-reconcile reference types.

There is no rule that "`var` always infers `Object`". The actual type depends on the expression and Java's rules.

## 7. `null`: Being Able to Infer a Type Does Not Mean Runtime Safety

Distinguish three cases.

**Case A: one `null` branch and one reference branch**

```java
boolean useNull = false;
var message = useNull ? null : "fallback"; // String
System.out.println(message);               // fallback
```

The compiler infers `String`, yet when `useNull == true`, the value is `null`. Calling `message.length()` then will throw `NullPointerException`.

**Case B: both branches are `null`**

```java
boolean flag = true;
// var notAllowed = flag ? null : null; // Error: cannot infer type from null type.
```

`var` does not accept an initializer of type `null`. If a nullable value is genuinely required, declare an appropriate type:

```java
String allowed = flag ? null : null;
```

**Case C: one primitive branch and one wrapper branch holding `null`**

```java
boolean choosePrimitive = false;
Integer boxed = null;
// var total = choosePrimitive ? 1 : boxed; // May throw NPE when boxed is chosen.
```

Because the `int` and `Integer` branches form a numeric conditional of type `int`, the compiler can **unbox** `boxed`. Selecting the branch containing `Integer null` triggers `NullPointerException`. Declaring with `var` offers no null protection:

- If null is valid data, choose a type/interface strategy that states the null policy clearly.
- If null is invalid, check or normalize the data beforehand.
- Avoid mixing primitives with nullable wrappers in a single `?:` unless you understand the type conversions.

## 8. Complete Runnable Java 10+ Example: Numeric, Reference, Generic, and Null

Create `ConditionalInferenceDemo.java` with the following content:

```java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;
import java.util.Locale;

public class ConditionalInferenceDemo {
    static String chooseLabel(boolean condition) {
        var label = condition ? "active" : "inactive";
        return label.toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        boolean useFirst = false;
        var score = useFirst ? 5 : 2.5;
        System.out.println("score=" + score);

        var tags = useFirst ? List.of("java", "core") : List.of("api");
        System.out.println("tags=" + tags);

        List<String> names = useFirst ? new ArrayList<>() : new LinkedList<>();
        names.add("JDK");
        System.out.println("names=" + names);

        var inferred = useFirst ? new ArrayList<>() : new LinkedList<>();
        inferred.add(10);
        inferred.add("mixed");
        System.out.println("inferred=" + inferred);
        System.out.println("label=" + chooseLabel(useFirst));

        var fallback = useFirst ? null : "default";
        System.out.println("fallback=" + fallback);

        Integer boxed = null;
        try {
            var unsafe = useFirst ? 1 : boxed;
            System.out.println("unsafe=" + unsafe);
        } catch (NullPointerException ex) {
            System.out.println("nullable branch caused unboxing");
        }
    }
}
```

Compile using Java 10 syntax/language level, then run with JDK 10+:

```bash
javac --release 10 ConditionalInferenceDemo.java
java ConditionalInferenceDemo
```

Deterministic output:

```text
score=2.5
tags=[api]
names=[JDK]
inferred=[10, mixed]
label=INACTIVE
fallback=default
nullable branch caused unboxing
```

Line-by-line analysis:

1. `score` is `double` because branches `5` (`int`) and `2.5` (`double`) undergo numeric promotion; when `useFirst` is `false`, `2.5` is printed.
2. `tags` comes from one of two `List.of(...)` calls. Data on both sides are strings, and the program selects `["api"]`.
3. `names` has explicit type `List<String>`; the diamond constructors receive that type context.
4. `inferred` comes from two diamond constructors **without a target type**; adding both an integer and a string is accepted by the compiler, producing `[10, mixed]`.
5. `chooseLabel(false)` yields `"inactive"` and uppercases it to `"INACTIVE"`; `label` has type `String` inferred from both branches.
6. `fallback` has type `String` despite one branch being `null`; the program selects `"default"`.
7. `unsafe` has type `int` per primitive/wrapper rules; the `boxed == null` branch forces unboxing and enters `catch`. This exception is caught intentionally so the demo program continues—it is **not** a recommendation to use exceptions for routine null handling.

When running on a modern JDK, depending on environment setup, `javac`/`java` must be on `PATH`. The `--release 10` flag verifies that syntax and APIs stay within Java 10 bounds; if your project uses Java 17 or 21, the example remains valid.

## 9. Common Design Mistakes

### 9.1. Thinking the Compiler Picks the Type of the Executed Branch

```java
boolean flag = true;
var result = flag ? 1 : 2.0; // double, not int
```

The compiler does not change a variable's type according to runtime conditions. The condition `true` only decides the **value**, not making the variable an `int`.

### 9.2. Assuming All Differing Reference Types Yield `Object`

`var value = flag ? objectA : objectB;` may receive a common parent type or set of interfaces from LUB computation. When that type is complex, methods callable on `value` may differ from what the author expects. If an API expects a specific interface, use that type declaration or a factory method returning a clearly defined interface.

### 9.3. Assuming the Common Numeric Type Is "The Larger Variable's Type"

Numeric rules cover `int` constants with `byte/short/char`, primitive-wrapper pairs, and numeric promotion. Instead of guessing, check JLS §15.25.2 or compile a small test. In business code, cast or declare types explicitly when exact control is needed.

### 9.4. Using `var` with Two Generic Branches Having Contextless Diamonds

```java
var result = flag
        ? new java.util.ArrayList<>()
        : new java.util.LinkedList<>();
```

This may infer the element type as `Object`. If both branches need to manage `String`, write `new ArrayList<String>()`/`new LinkedList<String>()` or declare `List<String> result`.

### 9.5. Confusing Type Inference with `null` Checking

`var text = flag ? null : "ok";` is well-typed yet `text` can still be `null`. Conversely, `var number = flag ? 1 : nullableInteger;` risks an NPE from unboxing. Address each branch's nullability as a separate data concern.

### 9.6. Nesting `?:` Too Deeply

```java
var level = score >= 90 ? "excellent"
        : score >= 70 ? "good"
        : score >= 50 ? "pass"
        : "retry";
```

The conditional operator is **right-associative**, yet deep nesting hurts readability. When there are multiple classification rules, logging, exceptions, or side effects, an `if/else` chain or a meaningfully named business method is usually clearer.

### 9.7. Using Expressions That Produce No Value

Both branches of `?:` must conform to conditional expression rules; you cannot use a `void`-returning call as a value branch. The following example **intentionally does not compile**:

```java
// var x = flag ? System.out.println("A") : System.out.println("B");
```

If the goal is simply conditional execution, use `if/else`:

```java
if (flag) {
    System.out.println("A");
} else {
    System.out.println("B");
}
```

## 10. Choose `var` or Explicit Type Declarations?

| Situation | Approach to consider | Why |
| --- | --- | --- |
| Both branches are strings with the same meaning | `var label = flag ? "on" : "off";` | Type `String` is obvious from the expression. |
| Two branches are numbers of different types | `var value = flag ? 1 : 2.5;`, after checking if `double` is intended | Avoid surprises from numeric promotion. |
| Two implementations of the same API | `List<String> list = flag ? new ArrayList<>() : new LinkedList<>();` | Explicitly locks in the interface and generic contract. |
| One `null` branch | Declare an explicit reference type or handle null intentionally | Makes null policy visible at the usage site. |
| Two branches are distantly related object types | Consider a common interface/DTO or refactor logic | Keeps the API clearer than a complex LUB type. |
| Only want to run one of two `void` actions | `if/else` | `?:` must produce an appropriate value. |

Practical rule: **use `var` when both branches and the result type are obvious; keep explicit types when the common type, generics, or numeric conversion is important information for the reader.** There is no need to banish `var` from modern Java code; what matters is accurately understanding the type inferred from the expression.

## 11. Self-Check Questions

**1.** What is the type of `var x = flag ? 3 : 4L;` if `flag == true`?

**Answer:** `long`. The type is determined from both branches and numeric promotion, not based on the executed branch.

**2.** Does `var name = flag ? null : "Guest";` cause a compile error? Is it always non-`null`?

**Answer:** No error; inferred type is `String`. However, when `flag == true`, the result is `null`.

**3.** Why is `List<String> chosen = flag ? new ArrayList<>() : new LinkedList<>();` safer than `var chosen = flag ? new ArrayList<>() : new LinkedList<>();` if the list only accepts strings?

**Answer:** Declaring `List<String>` supplies inference context for the diamond constructors and guarantees the element type. With `var`, the initializer lacks a left-hand target type and may infer element type `Object`.

**4.** With `Integer boxed = null; var x = flag ? 1 : boxed;`, why can an NPE occur?

**Answer:** The numeric conditional result has type `int`; if the `boxed` branch is chosen, the `Integer null` value must be unboxed.

**5.** Can `var x = flag ? null : null;` be used to create a nullable variable without choosing a type yet?

**Answer:** No. Both branches belong to the `null type` and provide no usable type for `var`; an explicit reference type is needed.

**6.** When the condition is `true`, does Java ignore type errors in the other branch because that branch does not execute?

**Answer:** No. The unchosen branch is not evaluated at runtime, yet the compiler still checks syntax and type rules for both branches.

## Official References Still Applicable

- [Java Language Specification, §15.25 — Conditional Operator `?:`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.25): boolean/numeric/reference conditional classification, result types, poly expressions, and standalone expressions.
- [Java Language Specification, §14.4.1 — Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4.1): how the type of a variable declared with `var` is determined.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): design of the `var` feature introduced in Java 10.
- [OpenJDK Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): guidelines for readable `var` usage without obscuring type information.
