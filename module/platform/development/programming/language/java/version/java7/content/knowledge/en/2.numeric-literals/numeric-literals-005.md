# Underscores in Java Numeric Literals

## 1. Concept and Purpose

A **numeric literal** is a way of writing a numeric value directly in Java source code, such as `1000000`, `0b10100101`, or `3.14159`. Since **Java 7**, you can place underscore characters `_` **between digits of a numeric literal** to group them, making long sequences of digits easier to read and verify. This syntax continues to be supported in modern Java, including Java 17+.

```java
int population = 1_250_000;       // same value as 1250000
long amount = 9_876_543_210L;     // same value as 9876543210L
int flags = 0b1010_0101;         // grouped by bits: 165
int color = 0xFF_A0_12;          // grouped by hex digits
double measurement = 12_345.6_25; // same value as 12345.625
```

Here, `_` is a **grouping separator in source code syntax**. The compiler does not treat it as an operator or part of the numeric value. Therefore:

- `1_000_000 == 1000000` is `true`;
- `0b1010_0101` and `0b10100101` have the same value;
- `System.out.println(1_250_000)` prints `1250000`, without re-printing `_`;
- data types, precision, overflow limits, and arithmetic rules **do not change** simply because `_` was added.

This is a feature of **Java source code**; do not assume that string-parsing functions, files, or external data formats automatically accept underscores.

## 2. Which Kinds of Numeric Literals Can Use `_`

`_` is allowed between digits within the same digit sequence of a literal. This applies across bases as well as the integer part, fractional part, and exponent part of floating-point literals.

| Literal Kind | Valid Example | Value / How to Read |
| --- | --- | --- |
| Decimal integer (base 10) | `1_234_567` | `1234567` |
| Binary integer (base 2) | `0b1010_0101` | `165` |
| Hexadecimal integer (base 16) | `0xCA_FE` | `51966` |
| Octal integer (base 8) | `0_52` | `42` |
| `long` with type suffix | `9_876_543_210L` | `9876543210L` |
| `float` with type suffix | `12_345.6_25F` | `float` value near `12345.625` |
| Decimal `double` | `12_345.6_25` | `12345.625` |
| Floating-point with base-10 exponent | `1.25e1_0` | `1.25 × 10^10` |
| Hex floating-point with base-2 exponent | `0x1.8p1_0` | `1.5 × 2^10 = 1536.0` |

**Note on octal:** `0_52` is valid in current Java syntax because `0` is the first digit of an octal literal. However, an integer literal starting with `0` (other than `0x`/`0b`) can be confused with decimal; use it only when you genuinely need base 8, and clearly document its meaning. For example, `052` equals 42, not 52.

**Note on hex floating-point:** The letter `p` or `P` marks the base-2 exponent, unlike `e`/`E` in decimal literals. `_` may appear **between digits** of the exponent (for example `p1_0`), not adjacent to `p`.

## 3. Rules for Placing Underscores

### 3.1. Place Between Digits

Valid:

```java
int total = 1_000_000;
int grouped = 5_______2;     // 52: multiple consecutive underscores are still valid
int bits = 0b1101_0010;
int rgb = 0x12_34_AB;
double pi = 3.14_15_92;
double speed = 1_2.3_4e5_6;
double scaled = 1.25e+1_0;
double hexFraction = 0x1.8p1_0;
```

There can be more than one `_` between two digits; `5_______2` still compiles to 52. In real code, however, group digits **consistently and meaningfully**, and avoid overusing consecutive underscores.

### 3.2. Do Not Place at the Start or End of a Digit Sequence

The examples below are **not valid numeric literals**; they are commented out to illustrate errors and should not be put into runnable programs:

```java
// int a = _123;      // _123 is not recognized as numeric literal 123
// int b = 123_;      // invalid: _ after the last digit
// int c = 0x_FF;     // invalid: _ immediately after 0x prefix
// int d = 0b_1010;   // invalid: _ immediately after 0b prefix
// int e = 0xFF_;     // invalid: _ at the end of hex digits
// int f = 0b1010_;   // invalid: _ at the end of binary digits
// int g = 0_xFF;     // invalid: _ inserted inside 0x prefix
// int h = 0_b1010;   // invalid: _ inserted inside 0b prefix
```

A case like `_123` can even be parsed by the compiler as an **identifier**, so the exact error message will not necessarily say "invalid literal". The key point is that it is **not a way to write the number `123`**.

### 3.3. Do Not Place Adjacent to the Decimal Point

```java
double valid = 12_34.5_6; // valid

// double a = 12_.34;     // invalid: _ immediately before .
// double b = 12._34;     // invalid: _ immediately after .
// double c = 12.34_;     // invalid: _ at the end of the fractional part
```

Underscores can appear between two digits before `.` or between two digits after `.`. **Do not use it in place of a decimal point**: `1_5` is 15, whereas `1.5` is 1.5 in decimal notation.

### 3.4. Do Not Place Adjacent to the Exponent Indicator or Exponent Sign

```java
double dec = 1.25e1_0;       // 1.25 × 10^10
double signedExp = 1.25e+1_0; // still valid
double hex = 0x1.8p1_0;      // 1.5 × 2^10

// double a = 1.25_e10;      // invalid: _ immediately before e
// double b = 1.25e_10;      // invalid: _ immediately after e
// double c = 1.25e+_10;     // invalid: _ immediately after + sign
// double d = 0x1.8_p10;     // invalid: _ immediately before p
// double e = 0x1.8p_10;     // invalid: _ immediately after p
```

An exponent can have a `+` or `-` sign; `_` is only allowed **between the exponent's digits**, such as `1e+1_0` or `1e-1_0`.

### 3.5. Do Not Place Adjacent to Type Suffixes

Suffixes `L`/`l` denote `long`; `F`/`f` denote `float`; `D`/`d` denote `double`. Prefer uppercase `L` so lowercase `l` is not confused with the digit `1`.

```java
long id = 123_456L;        // valid
float ratio = 1.2_5F;      // valid
double fraction = 3.1_4D; // valid

// long wrongId = 123_456_L;       // invalid: _ before L
// float wrongRatio = 1.25_F;      // invalid: _ before F
// double wrongFraction = 3.14_D;  // invalid: _ before D
```

In short: **radix prefixes, the decimal point, `e`/`p` indicators, exponent signs, and type suffixes are not digits between which `_` can be inserted**.

## 4. Does Not Change Type or Value Range

For integer literals, Java defaults to `int` if there is no `L` suffix. `_` **does not expand a type's limits** and **does not replace the suffix**.

```java
int oneMillion = 1_000_000;
long large = 9_876_543_210L;

// int tooLarge = 9_876_543_210; // invalid: exceeds int literal range
// long stillWrong = 9_876_543_210; // invalid: a long target type does not make an oversized int literal valid
```

In the two commented lines, the right fix is to add `L` directly to the literal: `9_876_543_210L`. For `double` or `float`, adding underscores does not alter floating-point rounding rules; precision is still determined by the data type.

For instance, `0xFF_A0_12` is grouped neatly but is still an `int` value; digit grouping **does not determine 8/16/32/64-bit width**. If you need to ensure sufficient width or unsigned handling in bit manipulation, design the corresponding types and masks independently of `_`.

## 5. Runnable Java 17+ Sample Program

Save the exact filename **`NumericUnderscoreDemo.java`** with the following content:

```java
public final class NumericUnderscoreDemo {
    public static void main(String[] args) {
        int users = 1_250_000;
        long bytes = 9_876_543_210L;
        int flags = 0b1010_0101;
        int color = 0xFF_A0_12;
        double rate = 12_345.6_25;
        double scientific = 1.25e1_0;
        double hexFloat = 0x1.8p1_0;

        System.out.println(users == 1250000);
        System.out.println(bytes);
        System.out.println(flags);
        System.out.println(Integer.toHexString(color));
        System.out.println(rate);
        System.out.println(scientific);
        System.out.println(hexFloat);
    }
}
```

From a terminal with Java 17 or later:

```bash
javac NumericUnderscoreDemo.java
java NumericUnderscoreDemo
```

Exact stdout:

```text
true
9876543210
165
ffa012
12345.625
1.25E10
1536.0
```

Line-by-line explanation:

1. `users == 1250000` is `true` because underscores do not change the value.
2. `long` prints as the decimal digit sequence `9876543210`, without keeping the source grouping separators.
3. `0b1010_0101` has value 165.
4. `Integer.toHexString` outputs the lowercase hex string `ffa012`, without keeping `_`.
5. `12_345.6_25` holds the value `12345.625`.
6. `1.25e1_0` equals `1.25 × 10^10`, which Java displays as `1.25E10`.
7. `0x1.8p1_0` has hex significand `1 + 8/16 = 1.5`; multiplying by `2^10` yields `1536.0`.

The program runs on modern Java; no external libraries or special compiler flags are required.

## 6. Distinguishing Source Literals from String Data

This is the easiest place to get tripped up when receiving data from APIs, JSON, CSV files, databases, or users.

```java
int fromSource = 1_000; // valid: Java compiler processes the literal

// The following line throws NumberFormatException if executed:
// int fromText = Integer.parseInt("1_000");

int fromPlainText = Integer.parseInt("1000"); // 1000
String printed = Integer.toString(fromSource); // "1000"
```

Methods such as `Integer.parseInt`, `Long.parseLong`, `Double.parseDouble`, and `new java.math.BigDecimal(String)` **do not accept `_` as a grouping separator by default**. They accept **data strings** according to each API's own contract and do not apply the Java compiler's full lexical rules.

If an application-defined input format **allows grouping with underscores**, explicitly validate that syntax before removing underscores and parsing. **Do not blindly** call `replace("_", "")` on user-supplied strings: for instance, `"_123"` or `"12__"` are not valid Java numeric literals, yet removing `_` could cause an invalid string to be accepted as a number.

A JSON number value cannot be written `1_000` either; when outputting data from Java to JSON, a valid numeric value must be `1000`. Underscores serve **readers of source code** and do not define data interchange contracts.

## 7. When Should You Use Them?

- **Large decimal numbers:** `1_000_000`, `12_500_000L`; 3-digit grouping makes magnitude easy to verify at a glance.
- **Bit flags and bitmasks:** `0b1111_0000`; 4-bit grouping makes bit structure and nibble comparisons clear.
- **Colors, hex values, binary formats:** `0xFF_12_34_56`; group by byte when the system structures data by bytes.
- **Long identifiers with meaningful groups:** `1234_5678_9012_3456L`; use `long` only when it **truly is a numeric value**. For identifiers with leading zeros, or ones not used in arithmetic, `String` is usually better.
- **Scientific constants with many digits:** `6.022_140_76e23` helps read constants in source; however, grouping does not make `double` representation more precise.

Group according to **data semantics**, not arbitrarily: `0b1101_0010` is easier to read than `0b11_01_0010` if the intent is 4-bit nibbles; `100_000` is usually more natural than `10_0000` in decimal. For short numbers, `42` is easier to read than `4_2`.

Avoid underscores in numbers where grouping obscures meaning. This is a code style convention, **not a mandatory Java constraint**.

## 8. Common Errors and Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| `1_000` has a different value from `1000` | No; the compiler receives the exact same value. |
| Only `long` allows underscores | No; `int`, `long`, `float`, `double`, and literals in various bases can all use them when valid. |
| `0x_FF` is valid because `_` is just for grouping | False; `_` may not be placed immediately after the `0x` prefix. |
| `3_.14` is valid | False; `_` may not be placed adjacent to the decimal point. |
| `1e_10` is valid | False; `_` may not be placed immediately after `e`/`E` or `p`/`P`. |
| `1_000_L` is valid | False; `_` may not be placed immediately before the `L` suffix. |
| `1____2` is always invalid because it has multiple `_` | It is valid; however, writing it like that is usually discouraged. |
| Adding `_` prevents overflow or increases precision | False; numeric types and representation limits remain unchanged. |
| `parseInt("1_000")` parses like a source literal | False; it will throw `NumberFormatException`. |
| Printing a number preserves the `_` | False; grouping characters do not exist in the runtime value. |

## 9. Self-Practice

**Exercise 1.** Given `int a = 12_345;` and `int b = 12345;`, what is the value of `a == b`?  
**Answer:** `true`; `_` does not participate in the value.

**Exercise 2.** Identify the valid literals among `0b10_10`, `0b_1010`, `3.1_4`, `3._14`, and `123_L`.  
**Answer:** `0b10_10` and `3.1_4` are valid; the other three place `_` next to a prefix, decimal point, or suffix.

**Exercise 3.** What is the value of `double x = 1.25e1_0;`?  
**Answer:** `12_500_000_000.0`; the exponent `1_0` is 10.

**Exercise 4.** Why does `long n = 10_000_000_000;` fail to compile even though `long` is large enough?  
**Answer:** a decimal literal without `L` is treated as `int`; you must write `10_000_000_000L`.

**Exercise 5.** Is the JSON `{"count":1_000}` valid?  
**Answer:** No. JSON numbers do not allow underscore grouping; use `{"count":1000}`.

## 10. Conclusion and Official Reference

- Use `_` to **group digits in Java numeric literals**, supported since Java 7 and still current syntax.
- Place it only in positions permitted by the grammar **between digits of the same numeric component**; never place it next to radix prefixes, decimal points, exponent indicators/signs, or type suffixes.
- `_` only aids **source code readability**; it does not change value, type, range, precision, printed output, or string parsing.

Refer to the official syntax rules: [Java Language Specification — `3.10.1 Integer Literals` and `3.10.2 Floating-Point Literals`](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-3.html#jls-3.10).