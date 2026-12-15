# Java 7 — Distinguishing Source Literals from Data Strings to Parse

## 1. Two Things That Look Similar but Are Processed at Different Times

Under the topic of **numeric syntax**, you must distinguish:

- **Numeric literals in source code**: writing a numeric value directly in a `.java` file. The Java compiler (`javac`) parses that syntax **at compile time** and emits the appropriate value into bytecode. Markers such as `0b` or digit-grouping underscores are purely part of source syntax.
- **Character strings representing numbers**: `String` objects like `"0b1010"`, `"1_000"`, or data coming from JSON, CSV, forms, or environment variables. These characters are kept literally as data; to obtain a number, the program must **parse the string at runtime** using chosen APIs and rules.

Example:

```java
int a = 1_000;            // Numeric literal: javac resolves it to int value 1000.
String b = "1_000";       // String literal: 5 characters '1', '_', '0', '0', '0'.
int c = 0b1010;           // Binary literal: int value 10.
String d = "0b1010";      // Data string, not yet a number.
```

`a` and `c` already have type `int`. For `b` and `d`, the type is still `String`; there is no automatic numeric conversion. That is why `Integer.parseInt("1_000")` does not recognize `_` like the compiler does, and `Integer.parseInt("0b1010", 2)` does not automatically strip the `0b` prefix either.

Both strings `"1_000"` and `"0b1010"` may be written verbatim in Java code or read from external sources; **where the string comes from does not change the rules of the parsing method**.

| Aspect | Numeric Literal | Data String to Parse |
| --- | --- | --- |
| Example | `0b1010_0110` | `"0b1010_0110"` |
| Initial type | Numeric type determined by the language, e.g. `int` | `String` |
| Who checks it? | Compiler based on the Java Language Specification | APIs like `Integer.parseInt`, `BigDecimal`, or an application parser |
| When do errors occur? | At compile time if literal syntax/value is invalid | At runtime if the string is malformed or out of range |
| `_` and radix prefixes | Meaningful per literal grammar | Accepted only if the **specific parser** defines them |
| Outcome | Compiled numeric value | Numeric value after a successful parser call |

## 2. Numeric Literal Syntax Remains Useful in Modern Java

Java supports integer literals in decimal, binary, hexadecimal, and octal. **Java 7 introduced binary literals (`0b`/`0B`) and digit-grouping underscores**; these syntaxes remain supported in modern JDKs.

### 2.1. Different Notations for the Same Value

```java
int decimal = 10;
int binary = 0b1010;
int hex = 0xA;
int separated = 1_0;

long count = 3_000_000_000L;
double rate = 1_234.5e2; // 123450.0
```

The first four `int` variables all hold the **numeric value 10**, even though they look different in source code. `0b` marks a binary literal and `0x` marks a hexadecimal literal; the `L` suffix makes an integer literal of type `long`. `1_234.5e2` is a floating-point literal in scientific notation; the underscores do not change its value.

When printing `System.out.println(binary)`, the default output is `10`: how Java represents a number in source **is not automatically stored as an output format**. To produce a binary string, use `Integer.toBinaryString(binary)` (yielding `"1010"`), or prepend `"0b"` yourself if a display protocol requires it.

### 2.2. Underscores Are Literal Syntax, Not Numeric Characters

The following notations are valid:

```java
int users = 1_000_000;
int mask = 0b1010_0011;
int color = 0xCA_FE;
long sequence = 12_345L;
double fraction = 3.14_15;
```

`_` is used **between digits** of a literal. For binary/hex, it must not be placed immediately after `0b`/`0x` or after the last digit. It must not be placed adjacent to the decimal point or a type suffix. The following examples **illustrate invalid code and must not be put into a program to be compiled**:

```text
0b_1010    // Invalid: immediately after binary prefix.
0x_FF      // Invalid: immediately after hex prefix.
1000_      // Invalid: after the last digit.
1_.5       // Invalid: adjacent to decimal point.
1._5       // Invalid: adjacent to decimal point.
123_L      // Invalid: before L suffix.
```

Java's grammar permits multiple consecutive underscores **as long as they remain between digits** (for example `1__000`), though using a single underscore between meaningful groups is usually easier to read and inspect. Do not infer from literal rules that string-parsing libraries also accept `_`.

### 2.3. The Leading-`0` Trap

Octal literal syntax with a leading `0` still exists in Java, and it easily causes confusion. When a data string is an order ID, area code, or number with leading zeros, **do not use octal syntax to guess its meaning**.

| Expression | Result | Why? |
| --- | --- | --- |
| `int n = 010;` | `8` | `010` is an octal literal in source code. |
| `Integer.parseInt("010")` | `10` | `parseInt` parses **decimal** by default. |
| `Integer.parseInt("010", 10)` | `10` | Radix is explicitly specified. |
| `Integer.decode("010")` | `8` | `decode` treats a `0`-prefixed string as octal. |

A source expression like `int n = 08;` is a **compile error** because `8` is not an octal digit, whereas `Integer.parseInt("08")` is a valid `8` in base 10.

In modern business data, explicitly specify **base 10** for decimal numbers and **keep `String`** for identifiers with leading zeros. Avoid defaulting to octal just because data starts with `0`.

## 3. String-Parsing APIs: Each API Has Its Own Grammar

Commonly used methods include:

| Desired Data | Common API | Notes |
| --- | --- | --- |
| 32-bit signed integer, base 10 | `Integer.parseInt(text)` | Defaults to base 10; `int` bounds. |
| Signed integer in an explicit radix | `Integer.parseInt(text, radix)` | Digits must match the radix; does not accept `0b`/`0x` prefixes like literals. |
| 64-bit signed integer | `Long.parseLong(text)` | Use when values exceed `int` range but fit in `long`. |
| Arbitrary-precision integer | `new BigInteger(text, radix)` | Use for numbers exceeding primitive ranges; input follows the constructor's grammar. |
| Decimal number requiring decimal exactness | `new BigDecimal(text)` | Useful for money and calculations needing exact decimal representation; does not support `_` in strings. |
| Binary floating-point value | `Double.parseDouble(text)` | Use when `double` rounding error is acceptable; can accept `NaN`/`Infinity`. |
| Strings with base-16/8/10 prefix conventions | `Integer.decode(text)` | Accepts certain prefixes such as `0x`, `0X`, `#`, `0`; does not accept `0b` or `_`. Unsuitable for free-form decimal data with leading zeros. |

`Integer.parseInt` accepts a leading `+` or `-` sign and uses `Character.digit` to recognize digits for the radix; therefore **do not assume the API accepts only ASCII characters**. If a protocol allows only ASCII `0–9`, validate the format separately before parsing.

### 3.1. Commonly Confused Pairs

```java
Integer.parseInt("1010", 2);  // 10: string contains base-2 digits.
Integer.parseInt("FF", 16);    // 255: string contains base-16 digits.
Integer.parseInt("010");       // 10: defaults to base 10.
Integer.decode("0xFF");        // 255: decode handles the 0x prefix.
```

The following calls **throw `NumberFormatException`**:

```java
Integer.parseInt("0b1010", 2);  // parseInt does not accept the 0b prefix.
Integer.parseInt("0xFF", 16);    // parseInt does not accept the 0x prefix.
Integer.parseInt("1_000");      // Literal underscore is invalid here.
Integer.parseInt(" 42 ");       // parseInt does not strip whitespace.
Integer.parseInt("2147483648"); // Exceeds signed int range.
```

For binary strings with a `0b` prefix, when the **data format permits that prefix**, you can validate the prefix and strip the first two characters to parse the remainder. When receiving strings from files, HTTP, or UI, do not confuse them with Java source tokens processed by `javac`.

### 3.2. What `Integer.decode` Does and Does Not Do

`Integer.decode("0xFF")` is useful when input is **explicitly documented** to use radix prefixes. However, `Integer.decode("010")` returns `8` because it treats it as octal, contrary to how many users interpret `010`. Nor is this method a universal parser for all Java literals: `Integer.decode("0b1010")`, `Integer.decode("1_000")`, and `Integer.decode("100L")` are all invalid.

For decimal numeric data from forms, CSV files, APIs, configuration properties, or databases, **choose `Integer.parseInt(text, 10)` or `Long.parseLong(text, 10)`** when the format contract specifies decimal. Choose `decode` only when the input contract intentionally accepts the prefixes defined by `decode`.

### 3.3. Empty Strings, Whitespace, Bad Values, and Overflow

`Integer.parseInt` can throw `NumberFormatException` when the string is not a valid integer representation, is out of range, or has invalid input. Before parsing external data, decide:

1. Are `null`/empty strings allowed? If not, report a clear data error.
2. Is leading/trailing whitespace accepted? If so, explicitly call `strip()` (Java 11+ API, available on JDK 17+) and check if the result is empty. **Do not automatically strip internal whitespace by default.**
3. Are `+`/`-` signs, leading zeros, radixes other than 10, or very large numbers allowed?
4. When parsing fails, should you report a user error, log with context, or return an input validation error? Avoid silently defaulting invalid numbers to `0`, which can corrupt data meaning.
5. Must leading zeros be preserved? For identifiers (such as `"000123"`), **do not convert to a number if no arithmetic is performed**.

**Overflow is a parse error, not rounding:** `Integer.parseInt("2147483648")` fails because it exceeds `Integer.MAX_VALUE`. If the data legitimately contains larger integers, use `Long` or `BigInteger` and validate business bounds.

## 4. Complete Java 17+ Program: Comparing Literals with Text

Create `NumericLiteralVsTextDemo.java`:

```java
import java.math.BigDecimal;

public class NumericLiteralVsTextDemo {
    public static void main(String[] args) {
        int binaryLiteral = 0b1010_0110;
        int decimalLiteral = 1_000_000;
        int hexadecimalLiteral = 0xFF;

        System.out.println("binary literal = " + binaryLiteral);
        System.out.println("decimal literal = " + decimalLiteral);
        System.out.println("hex literal = " + hexadecimalLiteral);
        System.out.println("decimal text 010 = " + Integer.parseInt("010"));
        System.out.println("binary text 1010 = " + Integer.parseInt("1010", 2));
        System.out.println("hex text FF = " + Integer.parseInt("FF", 16));
        System.out.println("prefixed hex text = " + Integer.decode("0xFF"));
        System.out.println("trimmed decimal text = " + Integer.parseInt(" 42 ".strip()));
        System.out.println("exact amount = " + new BigDecimal("1000.25").toPlainString());

        printRejected("1_000", 10);
        printRejected("0b1010", 2);
    }

    private static void printRejected(String text, int radix) {
        try {
            Integer.parseInt(text, radix);
            System.out.println(text + " -> accepted");
        } catch (NumberFormatException e) {
            System.out.println(text + " -> NumberFormatException");
        }
    }
}
```

Compile and run on JDK 17 or later:

```bash
javac --release 17 NumericLiteralVsTextDemo.java
java NumericLiteralVsTextDemo
```

**Exact stdout:**

```text
binary literal = 166
decimal literal = 1000000
hex literal = 255
decimal text 010 = 10
binary text 1010 = 10
hex text FF = 255
prefixed hex text = 255
trimmed decimal text = 42
exact amount = 1000.25
1_000 -> NumberFormatException
0b1010 -> NumberFormatException
```

Explanation: `javac` already converted `0b1010_0110` to the value `166` before execution. `Integer.parseInt`, on the other hand, accepts **digits of the requested radix** at runtime rather than decoding full `.java` literal syntax. Specifically, `"1010"` with radix 2 is valid, whereas `"0b1010"` with radix 2 is invalid. `BigDecimal("1000.25")` represents the exact decimal value as a `BigDecimal`.

The example intentionally catches two parsing errors to demonstrate the program still finishes; do not rely on exceptions as an ad-hoc way to guess radixes when data already has a clear format contract.

## 5. If You Need to Accept Literal-Like Strings, Define an Explicit Input Contract

Suppose your API **specifies** that binary strings must start with `0b` or `0B`, followed by at least one `0`/`1` digit. Then you can write a dedicated parser with input validation; do not expect `Integer.parseInt` to accept the prefix directly:

```java
static int parseBinaryWithPrefix(String text) {
    if (text == null || !text.matches("0[bB][01]+")) {
        throw new IllegalArgumentException("Expected 0b followed by binary digits");
    }
    return Integer.parseInt(text.substring(2), 2);
}
```

This is an **illustrative method** to place inside a Java class; it is not a standalone runnable program. Under this contract, `parseBinaryWithPrefix("0b1010")` returns `10`, while `"1010"`, `"0b10_10"`, or `"0b102"` are rejected. A string too long to fit in `int` can still throw `NumberFormatException`; to support arbitrary-size integers, consider `BigInteger`.

If business rules permit underscores in decimal strings, **specify and validate underscore placement before removing them**. For example, a simple contract allowing **only single underscores (or none)** between ASCII digit groups can use the regex `[+-]?[0-9]+(?:_[0-9]+)*` and then call `Long.parseLong(text.replace("_", ""))`. This regex is **intentionally narrower** than Java literal grammar (it rejects consecutive underscores), because data parsers are entitled to their own contracts.

Do not use `text.replace("_", "")` alone without validation: strings like `"_1000"`, `"1000_"`, or `"1__000"` would turn into valid numbers even though the caller violated your published format.

Also distinguish **input strings representing numeric values** from **identifiers**. `"00123"` as a decimal number has value `123`, but as a customer ID or postal code, the two leading zeros may carry crucial information: keep it as a `String`.

## 6. Decimal Strings, Separators, and Precision

### 6.1. Exact Decimal Data Differs from Binary Floating-Point

```java
double approximation = Double.parseDouble("0.1");
BigDecimal exact = new BigDecimal("0.1");
```

`double` is binary floating-point; many decimal fractions such as `0.1` cannot be represented with complete exactness in binary. `BigDecimal(String)` preserves the exact decimal value given by the string. For money or units requiring deterministic rounding rules, it is usually best to use `BigDecimal` and explicitly define scale, `RoundingMode`, and currency/unit. Avoid `new BigDecimal(0.1)` when the goal is to get the exact decimal value `0.1` you wrote.

Do not infer that because `double amount = 1_000.25;` compiles, `Double.parseDouble("1_000.25")` is allowed: `_` remains **source** syntax, not a grouping separator understood by default parsers. `Double.parseDouble("1e3")` is valid and yields `1000.0`; the rules it accepts are defined by **`Double`'s API**, not because the string is parsed as a Java expression.

If only finite numbers (no `NaN`/`Infinity`) are allowed, check `Double.isFinite(value)` after parsing to `double`.

### 6.2. Commas and Locale-Specific Formatting

In user-facing data, `"1,234.50"` (US convention) or `"1.234,50"` (some other locales) may carry equivalent meaning. However, `Integer.parseInt` and `BigDecimal(String)` **do not understand UI grouping separators by default**. For locale-formatted text input, you can use `NumberFormat` or `DecimalFormat` with a specific `Locale`, while checking that the **entire string was consumed** and that digit grouping is valid. Some locale parsers may accept partial strings or loose grouping if you simply call `parse` and trust the result immediately.

Distinguish two design directions:

- **APIs, JSON, and technical configs with fixed standards:** use a neutral numeric format, explicitly validate digits/decimal point/radix; for exact decimal values, use `BigDecimal(String)`.
- **User-facing input fields:** separate locale-aware validation and conversion from numeric processing; do not transform grouping separators via character replacement without knowing the locale rules.

Whichever approach you take, store and exchange **typed numeric values** or protocol-standardized strings rather than treating Java literal notation as a data exchange standard.

## 7. Comparing Compile-Time Errors vs. Runtime Errors

| Code or String | When Checked? | What Happens? |
| --- | --- | --- |
| `int n = 0b1010;` | Compile-time | Valid, `n = 10`. |
| `int n = 0b_1010;` | Compile-time | Literal syntax error. |
| `int n = 1_000;` | Compile-time | Valid, `n = 1000`. |
| `String s = "1_000";` | Compile-time | Valid, `s` is a five-character string; no number parsed. |
| `Integer.parseInt("1_000")` | Runtime | `NumberFormatException`. |
| `Integer.parseInt("1010", 2)` | Runtime | Value `10`. |
| `Integer.parseInt("0b1010", 2)` | Runtime | `NumberFormatException`. |
| `Integer.parseInt("010")` | Runtime | Value `10` in decimal. |
| `Integer.decode("010")` | Runtime | Value `8` in octal. |
| `Long.parseLong("3000000000")` | Runtime | `long` value 3 billion, within valid range. |
| `Long.parseLong("3_000_000_000L")` | Runtime | `NumberFormatException`: `_` and `L` suffix are invalid for this parser. |

Note: the table includes several **deliberately invalid** lines to illustrate errors; do not copy lines like `int n = 0b_1010;` into a runnable program. For `NumberFormatException`, the error occurs at the **API call**; if the string comes from external input, its value is only known during runtime execution.

## 8. Process for Choosing How to Parse Numeric Data in Projects

1. **Identify the kind of data.** Is it a value for calculation (quantity, size, money) or merely an identifier? For identifiers with leading zeros, prefer `String`.
2. **Write an explicit input contract.** Which radix (usually 10), are negative numbers allowed, prefixes, grouping separators, whitespace, and min/max limits?
3. **Choose the right API.** `Integer/Long.parseXxx` for bounded integers; `BigInteger` when large integers are truly needed; `BigDecimal(String)` for decimals requiring exact arithmetic; use `decode` only when you intentionally accept its prefix rules.
4. **Validate and normalize per the contract, then parse.** Strip `0b`, `_`, or whitespace only when permitted by the contract, and verify they appear in valid positions before stripping.
5. **Handle errors and value ranges.** Catch `NumberFormatException` at the input boundary, indicate which field is invalid, and check business bounds; never silently convert errors to `0`.
6. **Separate parsing, computation, and display formatting.** Locale separators, adding `0x`/`0b`, and leading zeros belong to the presentation layer. They are not inherently attached to `int`/`long` in memory.

### Common Misconceptions

- **"Java accepts `1_000`, so `parseInt("1_000")` accepts it too."** False: the compiler and string parsers have separate grammars.
- **"Passing radix 2 makes `parseInt("0b1010", 2)` understand `0b`."** False: strip the prefix according to the contract before parsing.
- **"`Integer.decode` is a safer way to parse integers for all inputs."** False: it performs unexpected octal interpretation on strings starting with `0`.
- **"Simply deleting all `_` in data matches Java literal syntax."** False: it can accidentally accept malformed text.
- **"The string is in Java source code, so the compiler already checked it is a number."** False: the compiler only checks that it is a **valid `String` literal**.
- **"Printed values must preserve the source prefix and digit grouping."** False: numeric values and digit formatting are two separate things.
- **"Using `double` to parse money is always exact."** False: consider `BigDecimal(String)` and scale/rounding rules.

## 9. Self-Check

**Question 1.** Do `int a = 0b1111;` and `Integer.parseInt("1111", 2)` have the same value? — **Yes, both are 15**, though checked at two different times.

**Question 2.** Can `"1_000"` be parsed directly with `Integer.parseInt`? — **No**. If the contract allows `_` grouping, validate placement first and then normalize.

**Question 3.** Why is `Integer.parseInt("010")` 10 while `Integer.decode("010")` is 8? — Because `parseInt` defaults to **base 10**, whereas `decode` treats a `0` prefix as **octal**.

**Question 4.** A CSV has column `postalCode="00123"`; should it be parsed into an `int`? — If it is an identifier, **no**; keep it as a `String` to preserve leading zeros.

**Question 5.** For an API price such as `"1000.25"` requiring decimal exactness, what should be used? — A suitable choice is `new BigDecimal("1000.25")` combined with validation and business rounding rules.

**Question 6.** Do `int n = 0b_1010;` and `Integer.parseInt("0b1010", 2)` fail at the same stage? — **No**. The first fails **at compile time**, while the second throws an exception **at runtime**.

## Official Reference Documentation

- [Java Language Specification 17, §3.10 — Literals](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10): literal grammar in source code, radixes, and underscore rules.
- [Java SE 17 — Integer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Integer.html): contracts of `parseInt`, `decode`, and string/number conversion methods.
- [Java SE 17 — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html): constructing decimal values from `String` and decimal arithmetic rules.

**Key Takeaway:** `0b1010` and `1_000` are **value syntax in Java source code**; `"0b1010"` and `"1_000"` are **`String` data**. When data comes from external sources, define an input contract, choose a parser, and validate ranges instead of treating strings as compiler-processed literals.