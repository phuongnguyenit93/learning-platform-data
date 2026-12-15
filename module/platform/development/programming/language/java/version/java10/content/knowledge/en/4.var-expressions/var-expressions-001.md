# Java 10 – Type Inference from Integer, Floating-Point, Boolean, and String Literals

> **Scope:** Java 10 → `var and expressions` → `Type inference from integer, floating-point, boolean, and string literals`. Focuses on Java language rules that still apply on Java 17+ and modern JDKs. `var` was introduced in Java 10 (JEP 286); rules about literal types and operations are Java language rules, not data types that change automatically at runtime.

## 1. Objectives

After this lesson, you can:

1. Accurately determine the inferred type of `var x = ...` with integer, floating-point, `true`/`false`, and string literals.
2. Predict the effect of `L`, `F`, `D` suffixes, `0b`/`0x` prefixes, underscores in numbers, and multi-operand expressions.
3. Distinguish integer `1` from floating-point `1.0`, primitive `boolean` from `Boolean`, and string `"A"` from character `'A'`.
4. Spot compilation errors caused by out-of-range literals or type-incompatible assignments, as well as logic bugs from integer division.
5. Write and run a Java 17+ program to observe types **at compile time** through method overloading.

## 2. Mechanism: `var` Infers Type from the Initializer Expression

Since Java 10, local variables can be declared in two ways:

~~~java
int count = 42;  // explicit declared type: int
var size = 42;   // compiler infers: int
~~~

In the second form, the compiler examines **the entire expression on the right-hand side of `=`**, determines its type according to Java's rules, and assigns that static type to the variable `size`. `var` is not the name of a runtime type, does not default to `Object`, and does not make Java a dynamically typed language.

~~~java
var count = 42;       // count: int
count = 100;          // OK
// count = 100L;      // COMPILE ERROR: long does not implicitly narrow to int
// count = "100";     // COMPILE ERROR: String cannot be assigned to int
~~~

The `=` in subsequent assignment statements **does not trigger type re-inference**. The value can change if the variable is not `final`; the **declared type** remains the same.

Key point when reading `var`: **the inferred type depends on the expression**, not on the variable name, whether the number looks small or large in business meaning, or the type the author "intends" to use later. For example, `var taxRate = 2;` is `int` even though the name `taxRate` suggests a decimal number.

### 2.1. Summary Table to Remember

| Initializer expression | Inferred type | Reason |
| --- | --- | --- |
| `var a = 42;` | `int` | Decimal integer literal without `L` defaults to `int` |
| `var b = 42L;` | `long` | `L` suffix specifies a `long` literal |
| `var c = 3.14;` | `double` | Floating-point literal without suffix defaults to `double` |
| `var d = 3.14f;` | `float` | `f`/`F` suffix specifies `float` |
| `var e = 3.14d;` | `double` | `d`/`D` suffix specifies `double` |
| `var f = 1e3;` | `double` | Decimal exponent form without suffix is still `double` |
| `var g = true;` | `boolean` | Boolean literal has primitive type `boolean` |
| `var h = false;` | `boolean` | Same for `false` |
| `var i = "Java";` | `String` | String literal has type `java.lang.String` |
| `var j = 'J';` | `char` | A single character in single quotes is a `char` literal |
| `var k = 1 / 2;` | `int` | Two integer operands perform integer division |
| `var m = 1 / 2.0;` | `double` | Having a `double` operand makes the result `double` |
| `var n = 1 + 2L;` | `long` | Numeric promotion widens the addition to `long` |
| `var o = "Java " + 10;` | `String` | Addition with a string operand performs string concatenation |

The table lists the **static type**, rather than inferring types via the class name of an object after a primitive is autoboxed.

## 3. Integer Literals: Default `int`

A decimal literal such as `0`, `7`, `42`, or `1_000_000` has type `int` when it has no `L` suffix. The range of `int` is from `-2_147_483_648` to `2_147_483_647`.

~~~java
var zero = 0;                 // int
var count = 12;               // int
var million = 1_000_000;      // int
var max = 2_147_483_647;      // int
~~~

**Small numbers do not automatically become `byte` or `short`.** For example, `var small = 12;` has type `int`. If you genuinely need a smaller primitive type, you can use an explicit type or an intentional cast:

~~~java
byte smallByte = 12;          // Java allows narrowing a constant int when the value is valid
var inferredByte = (byte) 12; // byte due to cast expression
var inferredShort = (short) 12; // short
~~~

Do not automatically cast to smaller types just to save a few bytes in business code. Choose according to the API contract, binary data, protocol, or required storage structure.

### 3.1. `long` Literals Require the `L` Suffix

~~~java
var id = 42L;                     // long even though 42 fits in int
var huge = 3_000_000_000L;        // long; value exceeds int
var upper = 9_223_372_036_854_775_807L; // largest long
~~~

If you write `var huge = 3_000_000_000;` (without `L`), it is a compile error: the decimal literal exceeds the `int` limit. Java does not try `int` and then `long` based on number size. You must specify `L` explicitly; use **uppercase `L`** to avoid confusing it with the digit `1`.

The range of `long` is from `-9_223_372_036_854_775_808` to `9_223_372_036_854_775_807`. Distinguish literal rules from negative expression syntax (the `-` operator is applied afterward): the minimum value has the special form `-2147483648` for `int` or `-9223372036854775808L` for `long`. In readable code, use `Integer.MIN_VALUE` and `Long.MIN_VALUE` when bounds are needed.

**Common mistake:** Writing `var amount = 10_000_000_000;` and expecting Java to infer `long` automatically. Write `10_000_000_000L` or use a method/API returning `long`.

### 3.2. Number Bases Do Not Change Inference Rules

Java supports multiple ways to write integers:

~~~java
var decimal = 10;          // int, decimal
var binary = 0b1010;       // int, binary: 10
var hexadecimal = 0xA;     // int, hexadecimal: 10
var binaryLong = 0b1010L;  // long, due to L suffix
~~~

Binary and hexadecimal forms are still classified as `int` or `long` according to literal rules; there is **no** `binary` or `hex` type in Java. Some large hex bit patterns with the sign bit set are interpreted as negative `int` or negative `long`, so do not use printed decimal form to deduce type or bit width when handling bit masks.

Numbers starting with `0` like `012` are **octal** literals, different from decimal `12`; in regular applications, avoid unnecessary leading zeros because they are easy to misread. Underscores only group digits, such as `1_000_000`, and do not change the value or type. Do not place `_` at the start/end of a literal, next to a decimal point, or in positions that split token structure incorrectly.

## 4. Floating-Point Literals: Default `double`

Literals with a decimal point or exponent notation, such as `1.0`, `0.5`, `3.14`, or `1e3`, default to type `double`.

~~~java
var price = 3.14;      // double
var integerLooking = 5.0; // double even though fractional part is 0
var exponent = 1e3;    // double, value 1000.0
var doubleExplicit = 2.5D; // double
~~~

To write a `float` literal, add the `f`/`F` suffix:

~~~java
var ratio = 0.75f;       // float
var velocity = 1.25F;    // float
var precision = 0.75d;  // double
~~~

In general:

| Notation | Type | Notes |
| --- | --- | --- |
| `1` | `int` | Integer, no decimal point |
| `1L` | `long` | Integer with suffix |
| `1.0` | `double` | Default floating-point number |
| `1.0d` or `1.0D` | `double` | Explicit double |
| `1.0f` or `1.0F` | `float` | Explicit float |
| `1e3` | `double` | Scientific notation, value 1000.0 |
| `1e3F` | `float` | Scientific notation with float suffix |
| `0x1.8p1` | `double` | Hex floating-point, binary exponent: value 3.0 |

Java does not infer `float` just because a number "has a small decimal part". For example, `var average = 0.5;` always has type `double`, while `var average = 0.5f;` has type `float`.

### 4.1. Approximate Values of `float` and `double`

`float` (binary32) and `double` (binary64) represent real numbers in binary floating point. Many decimal numbers have no finite binary representation, so arithmetic can expose rounding errors:

~~~java
var sum = 0.1 + 0.2; // double
System.out.println(sum); // 0.30000000000000004
~~~

`double` generally has higher precision and a larger range than `float`, but **does not** guarantee exact decimal arithmetic. For currency or decimal calculations requiring exactness and deterministic rounding rules, consider `BigDecimal` constructed from a string or integer values representing the smallest unit:

~~~java
var amount = new java.math.BigDecimal("0.1")
        .add(new java.math.BigDecimal("0.2"));
System.out.println(amount); // 0.3
~~~

Here, **inference comes from a constructor expression returning type `BigDecimal`**, not from a `double` literal. Avoid creating `BigDecimal` with `new BigDecimal(0.1)` when you want the exact decimal value `0.1`, because that constructor receives a `double` that is already an approximation.

## 5. Boolean Literals: `true` and `false` Have Type `boolean`

~~~java
var active = true;     // primitive boolean
var expired = false;   // primitive boolean
var allowed = 10 > 3;  // boolean, result type of comparison
~~~

Java does not implicitly treat integers `0`/`1` as booleans. `var condition = 1;` creates an `int`, which cannot be used directly as an `if (condition)` condition.

In particular, **`true` is a boolean literal**, whereas **`"true"` is a String**:

~~~java
var enabled = true;     // boolean
var enabledText = "true"; // String
// enabled = "false";    // compile error: String cannot be assigned to boolean
~~~

If data comes from a form, configuration, or JSON, clearly distinguish parsing from literals:

~~~java
var fromText = Boolean.parseBoolean("true"); // boolean, value true
var boxed = Boolean.valueOf(true);           // Boolean object, not primitive boolean
~~~

`Boolean.parseBoolean` returns `true` (case-insensitive) when the text equals `"true"`; other strings return `false`, so you must validate separately if business logic requires strict input validation. `Boolean.valueOf` returns an object of type `Boolean`. `var` preserves the exact type of the initializer expression: primitive or wrapper.

## 6. String Literals: Double Quotes Create `String`

~~~java
var language = "Java";     // java.lang.String
var empty = "";            // empty String
var versionName = "Java 10"; // String
var letter = 'J';          // char (single quotes), not String
var oneCharText = "J";     // String (double quotes)
~~~

`String` is an immutable class: no operation modifies the contents of the same object, though the **variable** `var language` can still be reassigned a different String reference if it is not `final`.

~~~java
var title = "Java";
title = title + " 10";          // valid: title still has type String
System.out.println(title);    // Java 10
// title = 10;                 // compile error: int cannot be assigned to String
~~~

Do not confuse length and type: `""` is a `String` of length 0; `"A"` is a `String` of length 1; only `'A'` is a `char`. Single and double quotes have different syntactic meanings. Strings with escapes like `"A\nB"` still have type `String`; Java does not automatically parse numeric strings like `"123"` into `int` just because the content looks like a number.

### 6.1. String Concatenation and Evaluation Order

The `+` operator performs string concatenation when one operand is a `String`. The expression result is also a `String`:

~~~java
var result = "Count: " + 10;    // String: "Count: 10"
var a = "Count: " + 1 + 2;      // String: "Count: 12"
var b = "Count: " + (1 + 2);    // String: "Count: 3"
~~~

Parentheses change which expression is evaluated first. For `a`, `+` associates left-to-right: `"Count: " + 1` creates a String, then concatenates `2`; for `b`, `1 + 2` is integer addition before string concatenation.

Do not use string concatenation to change the type of an `int` variable:

~~~java
var number = 10;           // int
var description = "" + number; // new String
// number = description;   // compile error
~~~

When building complex messages, you can use `String.format`, `formatted`, or `StringBuilder` as needed; type inference still relies on the return type of the expression.

## 7. The Expression Is What Gets Inferred – Avoid Confusing It with Individual Literals

`var` does not look only at the "last literal" or "first literal". It looks at **the type of the entire initializer expression** after operators and type conversion rules are applied.

### 7.1. Integer Division vs. Floating-Point Division

~~~java
var q1 = 1 / 2;           // int: value 0
var q2 = 1 / 2.0;         // double: value 0.5
var q3 = 1.0f / 2;        // float: value 0.5f
var q4 = (double) 1 / 2;  // double: value 0.5
var q5 = (double) (1 / 2); // double: value 0.0
~~~

Because both operands `1` and `2` are `int`, the expression `1 / 2` performs **integer division** before `var` infers `int`. If you cast after division, the fractional part is already lost. To get a floating-point result, make at least one operand a floating-point type **before dividing**, such as `1.0 / 2`.

### 7.2. Numeric Promotion in Arithmetic Operations

~~~java
var a = 1 + 2;        // int: 3
var b = 1 + 2L;       // long: 3
var c = 1 + 2.0f;     // float: 3.0
var d = 1 + 2.0;      // double: 3.0
var e = 1.0f + 2.0;   // double: 3.0 (double dominates float)
~~~

In standard binary arithmetic operators, Java applies **binary numeric promotion**: if either operand is `double`, the result is `double`; otherwise if either is `float`, `float`; next `long`; otherwise `int` (`byte`, `short`, and `char` are normally promoted to `int`). `var` infers this **result type**.

~~~java
var character = 'A';     // char
var nextCode = 'A' + 1;  // int due to numeric promotion, value 66
~~~

Distinguish "literal typing" from "expression typing". A literal `'A'` has type `char`, whereas the expression `'A' + 1` yields `int`.

### 7.3. Conditions and the Ternary Operator

~~~java
var safe = 10 > 0;         // boolean
var amount = true ? 1 : 2; // int
var label = safe ? "yes" : "no"; // String
~~~

The `?:` operator has its own type resolution rules based on its two branches and context; in the examples above, the type is `int` or `String`. For branches of different types—especially integers, wrappers, null, or generics—check the Java Language Specification rules or declare an explicit type to avoid unexpected inference.

## 8. Literal Cases That Commonly Cause Wrong Inference

| Written like this | Result / note | Correct approach when needed |
| --- | --- | --- |
| `var n = 127;` thinking it is `byte` | Infers `int` | `byte n = 127;` or `var n = (byte) 127;` |
| `var n = 3_000_000_000;` | Error: decimal literal exceeds `int` | `var n = 3_000_000_000L;` |
| `var rate = 5;` expecting a float/double | `rate` is `int` | `var rate = 5.0;` |
| `var ratio = 1 / 2;` | Infers `int`, value `0` | `var ratio = 1.0 / 2;` |
| `var precision = 0.1;` thinking it is `float` | Infers `double` | `var precision = 0.1f;` if `float` is genuinely needed |
| `var ok = "true";` | `String`, not `boolean` | `var ok = true;` or parse text |
| `var c = "A";` thinking it is `char` | `String` | `var c = 'A';` |
| `var s = 1 + "2";` | `String` containing `"12"` | Perform math first if numeric addition is intended |
| `var n = null;` | Cannot infer type; compile error | Declare `String n = null;` or `var n = (String) null;` |
| `var n;` | Missing initializer; compile error | `var n = 0;` or use an explicit type |
| `var n = 1; n = 1L;` | Error assigning `long` to `int` | Initialize `var n = 1L;` if `long` is needed |
| `var n = Integer.valueOf(7);` | Infers `Integer`, not `int` | Use literal `7` if `int` is needed |

Note: `var n = (String) null;` is syntactically valid because the expression has type `String`, but using `n` without null checks still risks `NullPointerException`. Do not use casts just to "bypass" inference rules if the code can declare the type clearly and handle null better.

### 8.1. `var` and Casting

A cast is part of the **initializer expression**, so it can intentionally change the inferred type:

~~~java
var a = 10;               // int
var b = (long) 10;        // long
var c = (float) 10;       // float
var d = (double) (1 + 2); // double, value 3.0
var e = (byte) 10;        // byte
~~~

However, casting does not fix logic bugs: `(double) (1 / 2)` still yields `0.0` because integer division has already occurred.

### 8.2. Primitives and Boxed Wrappers

~~~java
var primitive = 7;               // int
var wrapper = Integer.valueOf(7); // Integer
var logical = true;              // boolean
var logicalWrapper = Boolean.TRUE; // Boolean
~~~

The type of `var` comes from the **static type of the initializer**. Autoboxing may occur when calling an API or assigning in another context, but do not use `variable.getClass()` to inspect primitive types: primitives cannot invoke methods directly, and passing them as `Object` causes boxing.

If a wrapper type can hold `null`, automatic unboxing in operations can throw `NullPointerException`. Use primitives when nullable state is unnecessary and fits the API.

## 9. Complete Verification Program on Java 17+

The following program uses **method overloading** to demonstrate the static type determined by the compiler. Each overload accepts a single exact type; Java selects an overload based on the variable's type at **compile time**, making this check clearer than forcing primitives into `Object` and calling `getClass()`.

Save the file with the exact name **`LiteralInferenceDemo.java`**:

~~~java
public class LiteralInferenceDemo {
    private static void show(String label, int value) {
        System.out.println(label + " -> int: " + value);
    }
    private static void show(String label, long value) {
        System.out.println(label + " -> long: " + value);
    }
    private static void show(String label, float value) {
        System.out.println(label + " -> float: " + value);
    }
    private static void show(String label, double value) {
        System.out.println(label + " -> double: " + value);
    }
    private static void show(String label, boolean value) {
        System.out.println(label + " -> boolean: " + value);
    }
    private static void show(String label, String value) {
        System.out.println(label + " -> String: " + value);
    }
    private static void show(String label, char value) {
        System.out.println(label + " -> char: " + value);
    }
    private static void show(String label, Integer value) {
        System.out.println(label + " -> Integer: " + value);
    }
    public static void main(String[] args) {
        var integer = 42;
        var large = 3_000_000_000L;
        var binary = 0b1010;
        var hex = 0xFF;
        var decimal = 3.5;
        var singlePrecision = 3.5f;
        var exponent = 1e3;
        var truth = true;
        var comparison = 10 > 3;
        var text = "Java";
        var sentence = "Java " + 10;
        var letter = 'J';
        var intDivision = 1 / 2;
        var doubleDivision = 1 / 2.0;
        var promoted = 1 + 2L;
        var sum = 0.1 + 0.2;
        var boxed = Integer.valueOf(7);
        integer = 43;

        show("integer", integer);
        show("large", large);
        show("binary", binary);
        show("hex", hex);
        show("decimal", decimal);
        show("singlePrecision", singlePrecision);
        show("exponent", exponent);
        show("truth", truth);
        show("comparison", comparison);
        show("text", text);
        show("sentence", sentence);
        show("letter", letter);
        show("intDivision", intDivision);
        show("doubleDivision", doubleDivision);
        show("promoted", promoted);
        show("sum", sum);
        show("boxed", boxed);
    }
}
~~~

Use JDK 17+ and run in the directory containing the file:

~~~bash
javac --release 17 LiteralInferenceDemo.java
java LiteralInferenceDemo
~~~

**Exact stdout** of the code above (compiled and tested):

~~~text
integer -> int: 43
large -> long: 3000000000
binary -> int: 10
hex -> int: 255
decimal -> double: 3.5
singlePrecision -> float: 3.5
exponent -> double: 1000.0
truth -> boolean: true
comparison -> boolean: true
text -> String: Java
sentence -> String: Java 10
letter -> char: J
intDivision -> int: 0
doubleDivision -> double: 0.5
promoted -> long: 3
sum -> double: 0.30000000000000004
boxed -> Integer: 7
~~~

Explanation by group:

- `integer` prints `43` because after inferring `int`, **reassignment** from `42` to `43` is still allowed.
- `large` has the `L` suffix and belongs to `long`; `binary`/`hex` only change the literal notation and remain `int`.
- `decimal` and `exponent` have type `double`; `singlePrecision` has the `f` suffix so it is `float`.
- `truth` and `comparison` are both `boolean`; in one case the source is a literal, in the other a comparison expression.
- `text` and `sentence` are `String`; `letter` is `char` due to single quotes.
- `intDivision` performs integer division and gives `0`; `doubleDivision` yields `0.5`.
- `promoted` is `long` due to the `2L` operand; `sum` is `double` but does not represent the decimal addition `0.1 + 0.2` exactly.
- `boxed` is inferred as the `Integer` class due to `Integer.valueOf`; the `show(String, Integer)` overload is selected rather than the `int` overload.

In this lesson, `show` has multiple overloads to demonstrate types; production code does not need custom overloads just to print variable types.

## 10. Snippets That Do Not Compile and How to Fix Them

The snippets below **demonstrate errors**, not standalone Java programs. Do not copy lines marked as errors directly into a runnable file.

### 10.1. Cannot Infer Type from `null`

~~~java
// var value = null;       // compile error: cannot infer type
String value = null;       // valid syntax, but null must be handled when used
~~~

### 10.2. Missing Initializer Expression

~~~java
// var count;              // compile error: var requires an initializer
int count;                 // local variable can be declared ahead of time
count = 10;                // must be assigned before reading
~~~

### 10.3. Literal Exceeds `int` Range

~~~java
// var count = 3_000_000_000; // error: decimal literal exceeds int
var count = 3_000_000_000L;   // correct: long
~~~

### 10.4. Variable Type Does Not Change After Assignment

~~~java
var count = 1;     // int
// count = 2L;     // error: long cannot be implicitly assigned to int
count = 2;         // correct
~~~

### 10.5. String Does Not Automatically Become boolean or int

~~~java
var text = "true";               // String
// if (text) { }                 // error: if condition requires boolean/Boolean
var flag = Boolean.parseBoolean(text); // boolean

var numberText = "123";          // String
var number = Integer.parseInt(numberText); // int
~~~

`Integer.parseInt` can throw `NumberFormatException` if the text is not a valid integer format; validate input data before parsing. Parsing is a **runtime** operation, not literal inference.

### 10.6. `var` Cannot Be Used in Every Declaration Position

~~~java
class Example {
    // var field = 1;             // error: cannot use var as a field type
    int field = 1;

    // var answer() { return 1; } // error: cannot use var as a return type
    int answer() { return 1; }
}
~~~

For a lambda without a target type, `var fn = x -> x + 1;` also fails to compile; use a functional interface, such as `IntUnaryOperator fn = x -> x + 1;`. This is a limitation of local-variable type inference, not an error with integer literals.

## 11. Guidelines for Real-World Code

- **Use `var` when the right-hand expression's type is clear**, e.g., `var maxRetries = 3;` or `var enabled = true;`. For critical configuration where integer/floating-point confusion is likely, use a suffix or explicit type: `var timeoutMillis = 5_000L;` if the API expects `long`.
- **Write literals in the desired type rather than waiting for automatic inference:** `3.0` for `double`; `3.0f` for `float`; `3L` for `long`.
- **Check operations before assigning to `var`:** `var average = total / count;` may be integer division if both variables are `int`, even though `average` sounds like a floating-point number.
- **Name variables to convey units and meaning:** `timeoutMillis`, `taxRate`, `userCount` aid readability, though names do **not** control the type of `var`.
- **Do not use `float`/`double` when exact decimal arithmetic is needed** for currency or certain business rules; choose a representation and controlled rounding.
- **Do not use strings in place of typed data** when you can parse and validate at the input boundary. `"false"` and `false` have different types and are not interchangeable at will.
- **Know when to declare types explicitly:** if reading the initializer leaves the type unclear or an API contract should be explicit, `long count = ...`, `double rate = ...`, or `String label = ...` may be clearer than `var`.
- **Do not evaluate primitive types using `getClass()`:** that reflects object and autoboxing behavior rather than directly proving the compile-time primitive type. The compiler, IDE, and overloads are better tools.

## 12. Self-Check Exercises with Answers

Predict the **inferred type**, **value**, or **compile error**, then compare with the answers.

**Exercise 1.** What are the types of `var a = 7; var b = 7L; var c = 7.0; var d = 7.0f;`?

**Answer:** `a: int`; `b: long`; `c: double`; `d: float`. Suffixes and literal notation determine the types.

**Exercise 2.** How do `var x = 5 / 2;` and `var y = 5 / 2.0;` differ?

**Answer:** `x` is `int`, value `2`; `y` is `double`, value `2.5`. Integer division discards the remainder.

**Exercise 3.** Is `var n = 100; n = 100L;` valid?

**Answer:** No; `n` already has type `int`. If `long` is needed, initialize `var n = 100L;` or declare `long n = 100;`.

**Exercise 4.** Why does `var score = 5;` not have type `byte` even though 5 fits within `byte`?

**Answer:** The unsuffixed decimal literal `5` is `int`. `var` does not apply value-range narrowing rules as explicit `byte`/`short` constant assignment does in certain cases.

**Exercise 5.** What are the types and values of `var a = "5" + 2;` and `var b = 5 + 2;`?

**Answer:** `a` is `String` containing `"52"`, due to string concatenation; `b` is `int` with value `7`.

**Exercise 6.** Can `var flag = "true";` be used directly in `if (flag)`?

**Answer:** No. `flag` is `String`; use the `true` literal or parse and validate input to obtain a `boolean` value.

**Exercise 7.** What is the type and decimal value of `var n = 0x10;`?

**Answer:** `int`, value `16`. The `0x` prefix changes the number base, not the data type.

**Exercise 8.** What type is `var sum = 0.1 + 0.2;` and why does it not print `0.3` exactly?

**Answer:** `double`; this is binary floating-point addition, so the decimal literals are not represented with exact precision in binary. `Double.toString` formats the resulting value as `0.30000000000000004`.

**Exercise 9.** Between `var x = null;` and `var y = (String) null;`, which line is valid?

**Answer:** The first line cannot infer a type and does not compile; the second compiles because the expression has type `String`. However, `y` is still null at runtime.

**Exercise 10.** What is the type of `var answer = true ? 1 : 2.0;`?

**Answer:** `double`, value `1.0`; conditional operator rules for numeric `int` and `double` branches yield `double`.

**Exercise 11.** Do `var s = 'A'; var t = "A";` have the same type?

**Answer:** No. `s: char`; `t: String`. The two literals differ by single vs. double quotes.

**Exercise 12.** What is the type of `var a = 1.0f + 2.0;`?

**Answer:** `double` because mixing `float` and `double` in addition promotes to `double`.

## 13. Official References

1. [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): meaning of `var`, applicability scope, and limitations.
2. [Java Language Specification – Lexical Structure, Literals](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10): integer, floating-point, boolean, character, string, and null literals.
3. [Java Language Specification – Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): local variable declarations and type inference.
4. [Java Language Specification – Numeric Promotion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.6): result type when mixing numeric operands.
5. [Java Language Specification – Additive Operators](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.18): numeric addition and string concatenation.

**Takeaway:** Literals have **specific default types**. `var` simply lets the compiler take that type from the initializer; `var` does not pick a type based on future intent and does not convert integers to floating-point numbers automatically. When the initializer is an **expression** (division, addition, comparison, string concatenation), the operator result is determined first, and `var` then infers the variable's type.
