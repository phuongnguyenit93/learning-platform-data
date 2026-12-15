# Impact of L, F, D Suffixes and Casts When Using `var` (Java 10+)

## 1. Why Do Literal Suffixes and Casts Matter with `var`?

Since Java 10, `var` enables **local-variable type inference** from the **static type of the initializer expression**. The compiler determines the type **at compile time**; it does not re-infer based on subsequent assignments and does not turn Java into a dynamically typed language.

For example:

```java
var a = 10;      // int
var b = 10L;     // long
var c = 10F;     // float
var d = 10D;     // double
```

All four variables are initialized with a number having the same mathematical value 10, yet their **static types differ**. A suffix placed directly after a literal participates in determining the type of **the literal itself**, and `var` receives the type of that initializer expression.

Similarly, an **explicit *cast*** can change the expression's type before `var` performs inference:

```java
var x = 10;          // int
var y = (long) 10;   // long
var z = (byte) 10;   // byte
```

The goal of this lesson is to accurately distinguish **literal type**, **expression type after operations/casts**, **variable type inferred by `var`**, and **resulting value**. These four concepts are related, though not always identical.

## 2. Rules for `L`, `F`, and `D` Suffixes

### 2.1. `L` or `l`: `long` Integer Literal

```java
var count = 100;       // int
var largeCount = 100L; // long
var alsoLong = 100l;   // long, but lowercase l is discouraged
```

- Decimal integer literals **without a suffix** normally have type `int`; if the value is outside the `int` range, `L` is typically required to create a `long` literal.
- The `L` suffix also applies to integer literals in hexadecimal (`0xFFL`), binary (`0b1010L`), or octal (`077L`).
- **Use uppercase `L`** because lowercase `l` is easily confused with the digit `1`.
- `L` denotes type `long`; it **does not mean** subsequent operations automatically avoid overflow. `long` also has value limits.

Large integer example:

```java
// var big = 3_000_000_000; // Error: unsuffixed decimal literal exceeds int range
var big = 3_000_000_000L;   // long, valid
```

Underscores in a literal only aid readability; they do not automatically make a literal `long`.

### 2.2. `F` or `f`: `float` Floating-Point Literal

```java
var rate = 1.5;    // double, since there is no F
var rateF = 1.5F;  // float
var ratef = 1.5f;  // float
var scientific = 1e3F; // float, value 1000.0
```

- Floating-point literals without a suffix have type **`double`** (e.g., `0.5`, `1.5`, `1e3`).
- Adding `F` or `f` makes it a **`float`** literal; `var` accordingly infers `float` if the expression consists solely of that literal.
- `float` uses lower precision than `double`, so not every decimal number has an exact binary representation. **Do not treat the `F` suffix as rounding to a number of decimal places**; it selects a floating-point format.
- If a computation requires `double` precision, choose `double`; `F` only makes sense when `float` is intentionally desired (for instance, an API using `float` or specific memory/data format requirements).

### 2.3. `D` or `d`: `double` Floating-Point Literal

```java
var a = 2.5;     // double
var b = 2.5D;    // double
var c = 2.5d;    // double
var d = 2D;      // double; decimal point is not required
```

`D` is optional when a floating-point literal already defaults to `double`, but it can help **emphasize intent** or distinguish from the integer literal `2`. `2D` is `double`, whereas `2L` is `long` and `2` is `int`.

**You cannot attach `L` to a literal with a fractional part**: `1.5L` is invalid. Use `1.5F` or `1.5D` depending on the floating-point type needed.

### 2.4. Summary Table

| Initialization | Type inferred by `var` | Reason |
| --- | --- | --- |
| `var x = 42;` | `int` | Default integer literal |
| `var x = 42L;` | `long` | `L` suffix |
| `var x = 42F;` | `float` | `F` suffix |
| `var x = 42D;` | `double` | `D` suffix |
| `var x = 0.25;` | `double` | Default floating-point literal |
| `var x = 0.25F;` | `float` | Floating-point literal with `F` |
| `var x = 1e2;` | `double` | Exponent form without suffix |
| `var x = 0b1010L;` | `long` | Binary literal with `L` |

Each row in the table is an **independent declaration** to illustrate types; do not place multiple variables named `x` in the same code block.

## 3. Casts Change the Type That `var` Sees

Explicit cast syntax is `(TypeName) expression`. In a `var` declaration, the compiler inspects **the type of the entire expression after the cast**, not just the type of the original literal.

```java
var a = (long) 7;       // long
var b = (float) 7;      // float
var c = (double) 7;     // double
var d = (int) 7.9;      // int, value 7
var e = (short) 100;    // short
var f = (byte) 100;     // byte
```

For variable `d`, converting `double` to `int` is a **narrowing primitive conversion**: for finite values within normal range such as `7.9`, the fractional part is truncated **toward zero**. Thus `(int) 7.9` gives `7` and `(int) (-7.9)` gives `-7`, rather than rounding to the nearest integer.

Narrowing casts can also **lose data or change the value**:

```java
var small = (byte) 130; // byte, value -126
```

Since `byte` has a range from `-128` to `127`, converting `130` from `int` to `byte` keeps only the low 8 bits, resulting in `-126`. `var` only infers type `byte`; it **does not prevent data loss from casting**. For untrusted input data, check the range before casting.

If you need an exact integer conversion and must detect overflow when narrowing from `long` to `int`, you can use the standard API `Math.toIntExact(long)`, which throws `ArithmeticException` when the value exceeds the `int` range. This is a safer option than silently truncating bits via casting when preserving the value is required.

### How Does Inference from `(float)` Differ from the `F` Suffix?

```java
var f1 = 2.5F;        // float: literal declared directly as float
var f2 = (float) 2.5; // float: literal is double, then cast to float
```

Both variables have type `float`. However, for values that are difficult to represent accurately, the two forms can involve different conversion/rounding steps. When writing ordinary `float` constants, `2.5F` is clearer and shorter; when converting a value that already has type `double` to `float`, use a cast and be aware of precision-loss risks.

## 4. `var` Infers the Type of the **Entire Expression**, Not the First Literal

If the right-hand side contains an operation, what determines the type of `var` is **the result type of the expression** after *numeric promotion* rules, not merely one operand's suffix.

### 4.1. Numeric Promotion in Binary Operations

For common binary arithmetic operators such as `+`, `-`, `*`, and `/`, Java performs numeric promotion essentially in this order of precedence:

1. If an operand is `double` → the result is `double`.
2. Else if an operand is `float` → the result is `float`.
3. Else if an operand is `long` → the result is `long`.
4. Otherwise, small integer operands such as `byte`, `short`, and `char` are promoted to `int` → the result is `int`.

Examples:

| Initializer expression | Inferred type | Key point to note |
| --- | --- | --- |
| `var sum = 1 + 2L;` | `long` | `int + long` yields `long` |
| `var sum = 1L + 2F;` | `float` | `float` is present so `long` is converted during evaluation; precision loss may occur |
| `var sum = 1F + 2D;` | `double` | `double` is present |
| `var sum = (byte) 1 + (byte) 2;` | `int` | Both `byte` operands are promoted to `int` before `+` |
| `var sum = 2L + 3;` | `long` | `int` operand is converted to `long` |

This is why **`var sum = (byte) 1 + (byte) 2` does not create a `byte` variable**, even though both operands were cast to `byte`. If you need a `byte` variable, you must cast **the entire result**:

```java
var result = (byte) ((byte) 1 + (byte) 2); // byte, value 3
```

Only use such a cast when you are certain the result fits within the target type's range or when narrowing behavior is acceptable.

### 4.2. Suffixes and Integer Division: Two Distinct Cases

```java
var a = 7 / 2;          // int, value 3
var b = 7F / 2;         // float, value 3.5
var c = 7D / 2;         // double, value 3.5
var d = (double) 7 / 2; // double, value 3.5
var e = (double) (7 / 2); // double, value 3.0
```

Explanation:

- `7 / 2` divides two integers, so it uses **integer division**, discarding the remainder and giving `int 3`.
- `7F / 2`: has a `float` operand, so floating-point division yields `float 3.5`.
- `7D / 2`: has a `double` operand, yielding `double 3.5`.
- `(double) 7 / 2`: casts the left operand before dividing, yielding `double 3.5`.
- `(double) (7 / 2)`: **performs integer division first**, then casts `int 3` to `double 3.0`. Casting cannot recover the lost fractional part.

Therefore, if you need a decimal division result, ensure **at least one operand is `float` or `double` before division occurs**.

### 4.3. The Type of `var` Is Fixed Once Inferred

```java
var size = 1;    // int
// size = 2L;    // Compile error: long cannot be implicitly assigned to int

var total = 1L;  // long
total = 2;       // Valid: int -> long conversion

var ratio = 1F;  // float
// ratio = 2D;   // Error: double cannot be implicitly assigned to float

var precise = 1D; // double
precise = 2F;     // Valid: float -> double conversion
```

Note: Java has special rules for **compile-time integer constants** when assigning to `byte`/`short`/`char` if the value is within range. That **does not change the already-inferred type of `var`**. For example, `var b = (byte) 10;` remains `byte` even though `b = 11;` is valid because `11` is an `int` constant within range.

## 5. Suffix Rules and Common Mistakes

### 5.1. Confusing `int` with `long`

```java
// var millis = 3_000_000_000; // Invalid as a decimal int literal
var millis = 3_000_000_000L;   // long
```

Even when the number fits within `int` range, you still need `L` if the **intended** type is `long`:

```java
var attempts = 3;   // int
var capacity = 3L;  // long
```

### 5.2. Confusing Default `double` with `float`

```java
var speed = 1.25;     // double
var speedF = 1.25F;   // float
```

There is no mechanism for `var speed = 1.25;` to deduce that you want `float` from the variable name or later usages.

### 5.3. Using `L` on Decimals or Omitting Suffixes When `float` Is Required

```java
// var wrong = 1.5L;        // Error: L suffix cannot be used on a literal with a decimal point
var goodFloat = 1.5F;       // float
var goodDouble = 1.5D;     // double
```

If you need to represent a large integer, use an integer literal with `L`, such as `1_500_000_000L`.

### 5.4. Assuming Casting at the End Fixes Earlier Arithmetic

```java
var wrongAverage = (double) (5 / 2); // 2.0
var correctAverage = (double) 5 / 2; // 2.5
```

Order of operations matters. Casting after integer division only changes **the representation type of the already-truncated result**.

### 5.5. Confusing Casting with Data Safety

```java
var value = (byte) 130; // byte, -126
```

The program compiles, yet the value has changed. Do not cast merely to make an assignment compile, especially with user input, external system data, or calculations that might exceed the target type's range.

### 5.6. Using `F` When `float` Precision Is Unsuitable

`float` has lower finite precision than `double`; many values like `0.1F` are not represented exactly in binary. For monetary calculations requiring decimal exactness, **do not default to `float` or `double`**; `BigDecimal` with explicitly defined rounding rules is typically needed. For decimal literals passed to `BigDecimal`, prefer **strings** such as `new BigDecimal("0.10")` over constructing from `double` if you want to preserve the exact decimal value. This is a consideration for choosing numeric types in a problem, not a rule specific to `var`.

## 6. Complete Java 17+ Example and Exact Output

Save the code below in a file named **`VarNumberDemo.java`**:

```java
public class VarNumberDemo {
    public static void main(String[] args) {
        var amount = 10L;                    // long
        var factor = 1.5F;                   // float
        var precise = 1.5D;                  // double
        var implicitDouble = 1.5;            // double

        var noSuffix = 7 / 2;                // int
        var floatResult = 7F / 2;            // float
        var castBefore = (double) 7 / 2;     // double
        var castAfter = (double) (7 / 2);    // double

        var narrowed = (byte) 130;           // byte
        var intPromoted = (byte) 100 + (byte) 20; // int
        var mixed = 2 + 3L;                  // long

        System.out.println("amount=" + amount);
        System.out.println("factor=" + factor);
        System.out.println("precise=" + precise);
        System.out.println("implicitDouble=" + implicitDouble);
        System.out.println("noSuffix=" + noSuffix);
        System.out.println("floatResult=" + floatResult);
        System.out.println("castBefore=" + castBefore);
        System.out.println("castAfter=" + castAfter);
        System.out.println("narrowed=" + narrowed);
        System.out.println("intPromoted=" + intPromoted);
        System.out.println("mixed=" + mixed);
    }
}
```

Run on JDK 17 or later:

```bash
javac -encoding UTF-8 VarNumberDemo.java
java VarNumberDemo
```

Output:

```text
amount=10
factor=1.5
precise=1.5
implicitDouble=1.5
noSuffix=3
floatResult=3.5
castBefore=3.5
castAfter=3.0
narrowed=-126
intPromoted=120
mixed=5
```

Reading each group of results:

1. `amount` is inferred as `long` thanks to `L`; `factor` is `float` thanks to `F`; `precise` and `implicitDouble` are both `double`.
2. `noSuffix` is integer division: `7 / 2` gives `3`. `floatResult` and `castBefore` perform floating-point division and give `3.5`, while `castAfter` casts after division and gives `3.0`.
3. `narrowed` has type `byte` with value `-126` due to narrowing `130`; `intPromoted` has type `int` due to numeric promotion rules for `byte + byte`.
4. `mixed` is `long` because `int + long` yields `long`.

This snippet uses stable Java syntax from Java 10 onward and standard APIs, requiring no preview features.

## 7. Guidelines for Writing Clear Code

- **Want `int`:** use a normal integer literal such as `var count = 0;`.
- **Want `long`:** use an explicit `L` suffix, e.g., `var timeoutMillis = 5_000L;`; avoid lowercase `l`.
- **Want `float`:** use `F` when the API/problem genuinely requires `float`, e.g., `var gain = 0.5F;`.
- **Want `double`:** an unsuffixed decimal literal already yields `double`; `D` helps emphasize intent, e.g., `var ratio = 0.5D;`.
- **Want to cast to another type:** place the cast in the right spot in the expression, such as `var average = (double) total / count;`, while checking for value-loss risks.
- **When type and intent could be misunderstood:** you can use an explicit declaration like `long timeout = 5_000;` or `double ratio = 0.5;`. `var` is a stylistic choice, not mandatory.

Remember that **suffixes select the literal type**, **operators can promote the expression type**, **casts change the expression type at the cast site**, and **`var` takes the final type of the initializer expression**. Understanding this exact sequence helps prevent data-type bugs and value discrepancies.

## 8. Self-Check Exercises

**Question 1.** What are the types of the following variables?

```java
var a = 5;
var b = 5L;
var c = 5F;
var d = 5D;
```

**Answer:** `int`, `long`, `float`, and `double`, respectively.

**Question 2.** How does `var a = 9 / 4;` differ from `var b = 9D / 4;`?

**Answer:** `a` has type `int` and value `2` due to integer division; `b` has type `double` and value `2.25` because it has a `double` operand.

**Question 3.** Does `var value = (short) 20 + 1;` infer `short` or `int`?

**Answer:** `int`. The `short` operand is promoted to `int` when performing `+`. If a `short` type is desired after addition, the entire result must be cast, considering potential data loss.

**Question 4.** Can an integer division bug be fixed by writing `var average = (double) (9 / 4);`?

**Answer:** No. `9 / 4` already produces `int 2`, which is then cast to `double 2.0`. Write `(double) 9 / 4` or `9D / 4` to get `2.25`.

**Question 5.** Why does `var result = (byte) 130;` compile yet not hold the value `130`?

**Answer:** Casting to `byte` is a narrowing conversion that keeps only the low bits, turning `130` into `-126`. `var` correctly infers type `byte` from the cast result and does not check whether the value changed.

## 9. Key Takeaways

1. `var` infers the **static type of the entire initializer expression** at compile time; that type is fixed.
2. `L` → `long` integer literal; `F` → `float` floating-point literal; `D` → `double` literal. Plain integer literals are `int` and floating-point literals default to `double`.
3. A cast `(type) expression` can change the type inferred by `var` and can cause data loss.
4. Arithmetic operations apply numeric promotion rules; `byte + byte` yields `int`, `int + long` yields `long`, and `float + double` yields `double`.
5. **Casting before vs. after division** determines whether the fractional part is lost due to integer division.
6. Prefer expressions with clear types, use suffixes/casts intentionally, and validate data ranges before narrowing.

## Official References

- OpenJDK JEP 286 — Local-Variable Type Inference (Java 10): https://openjdk.org/jeps/286
- Java Language Specification — Integer Literals (§3.10.1): https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.1
- Java Language Specification — Floating-Point Literals (§3.10.2): https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.2
- Java Language Specification — Numeric Promotions (§5.6), Casting Contexts (§5.5): https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html
- Dev.java — Using the Var Type Identifier: https://dev.java/learn/language-basics/using-var/
