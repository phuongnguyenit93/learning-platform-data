# Java 7 — Valid Underscore Placements and Syntax Errors in Numeric Literals

## Lesson Objectives

Since Java 7, Java has allowed placing underscores `_` **between digits in numeric literals** to group digits for readability. This rule continues to be supported on modern JDKs. It is a **source code** syntax, not a runtime number-formatting mechanism.

After this lesson, you will be able to:

1. Correctly identify where `_` may be placed in `int`, `long`, `float`, and `double` literals, including binary, hexadecimal, octal, and exponent parts.
2. Distinguish `_` placement errors from radix errors, numeric range errors, and identifier usage errors.
3. Construct valid/invalid examples yourself, verify them with `javac`, and accurately explain the results.
4. Write long numbers readably while preserving the exact value, data type, and arithmetic behavior.

The examples run on **JDK 17+** and use only syntax introduced in Java 7 that remains valid today. There is no need to install an old JDK to practice.

## 1. What Does `_` in a Numeric Literal Actually Do?

A numeric literal is a value written directly in source code, such as `1000000`, `0xCAFE`, or `3.1415`. When you write `1_000_000`, `_` is simply a **separator so human readers can recognize digit groups**. The compiler interprets `1_000_000` and `1000000` as the same `int` value; no underscore character is stored in the numeric value at runtime.

```java
int dailyLimit = 1_000_000;
int sameLimit = 1000000;
boolean equal = dailyLimit == sameLimit; // true
```

Similarly, `0b1010_0101`, `0xCA_FE`, and `3.14_15` simply group the digits of their respective literals.

**Core principle:** `_` must appear **inside a sequence of valid digits belonging to the same literal component**. In hexadecimal, the letters `A`–`F` are also base-16 digits. For floating-point numbers, the integer part, fractional part, and exponent part are separate components: you can group digits *within* each part, but you cannot place `_` next to the symbols separating those parts.

Do not place `_` arbitrarily between just any characters that look "part of a number". Specifically, prefixes (`0x`/`0b`), the decimal point (`.`), exponent indicators (`e`/`E`/`p`/`P`), the `+`/`-` sign after an exponent indicator, and type suffixes (`L`/`F`/`D`) are not digits of the component being grouped.

## 2. Valid Positions

| Number Form | Valid Example | How It Is Interpreted |
| --- | --- | --- |
| Decimal integer | `1_234_567` | Same value as `1234567`, type `int` if no suffix |
| `long` integer | `9_223_372_036_854_775_807L` | Digits grouped before `L`; `L` specifies type `long` |
| Binary integer | `0b1010_0101` | `_` between `0`/`1` digits after the `0b` prefix |
| Hexadecimal integer | `0xCA_FE` or `0xFF_EC_DE_5E` | `_` between hex digits, including `A`–`F` |
| Octal integer | `05_2` or `0_52` | Valid; a literal with a leading `0` is read in base 8 |
| Decimal floating-point | `3.14_15F`, `12_34.56_78` | Grouped inside the integer or fractional part |
| Scientific notation | `1.2e1_0`, `1.2e+1_0` | Grouped **between digits of the exponent** |
| Hex floating-point | `0x1.8p1_0` | Grouped in the binary exponent; `p` separates the exponent |
| Multiple consecutive underscores | `5___2` | Syntactically valid with value `52`; avoid overusing |

More valid examples:

```java
int decimal = 20_000_000;
int bits = 0b1111_0000;
int color = 0xFF_80_00;
long distance = 123_456_789L;
float ratio = 3.14_15F;
double amount = 12_34.56_78;
double scale = 1.2e+1_0;
```

On modern JDKs, `_` keeps the exact same meaning for these literals. Placing underscores in disallowed positions remains a **compile-time error**.

### 2.1. Special Note: `0_52` Is Octal, Not Decimal

In an integer literal, a leading `0` digit activates octal syntax when followed by octal digits. Because `0` is itself a digit of the octal literal, `0_52` is permitted and has decimal value `42`: `5 × 8 + 2`. `05_2` also equals `42`.

However, `0_8` is **invalid** because `8` is not an octal digit; the error is not caused by `_` following `0`. If you want **decimal 52**, write `52`; if you want bit configurations with an explicit base, usually prefer `0b...` or `0x...` depending on the problem. Never use a leading `0` just for decoration.

### 2.2. In Floating-Point Literals, Each Digit Sequence Has Its Own Boundary

```java
double a = 12_34.56_78; // 1234.5678
double b = 1.2e1_0;     // 1.2 × 10^10
double c = 0x1.8p1_0;   // 1.5 × 2^10 = 1536.0
```

- `_` may appear between `1` and `2`, between `5` and `6`, or between `1` and `0` of the exponent.
- It must not be placed immediately before/after `.` or immediately after `e`, `p`, or the `+`/`-` of an exponent.
- In a hex float literal, `1.8` is base 16 and `p10` denotes a power of 2; do not confuse `p` with `e` in decimal floating-point literals.
- `F`/`f` specifies `float`, while `D`/`d` is the optional suffix for `double`. You may not place `_` immediately before those suffixes.

## 3. Common Underscore Placement Errors

The following table shows **deliberately invalid lines** for reading and compiling individually. Do not paste them all into one Java class expecting it to run.

| Invalid Source Code | Why It Is Invalid | Appropriate Fix |
| --- | --- | --- |
| `int a = 123_;` | `_` after the last digit | `int a = 123;` or `1_23` |
| `long b = 1_000_L;` | `_` adjacent to the `L` suffix | `long b = 1_000L;` |
| `float c = 3.14_F;` | `_` adjacent to the `F` suffix | `float c = 3.14F;` |
| `double d = 3_.14;` | `_` immediately before `.` | `double d = 3.14;` |
| `double e = 3._14;` | `_` immediately after `.` | `double e = 3.14;` |
| `int f = 0x_FF;` | `_` immediately after the `0x` prefix | `int f = 0xFF;` |
| `int g = 0_xFF;` | `_` inserted inside the `0x` prefix | `int g = 0xFF;` |
| `int h = 0b_1010;` | `_` immediately after the `0b` prefix | `int h = 0b1010;` |
| `int i = 0b1010_;` | `_` after the last binary digit | `int i = 0b1010;` |
| `double j = 1e_10;` | `_` immediately after `e` | `double j = 1e10;` |
| `double k = 1e+_10;` | `_` immediately after `+` in the exponent | `double k = 1e+10;` |
| `double m = 0x1.8p_10;` | `_` immediately after `p` | `double m = 0x1.8p10;` |
| `double n = 0x1.8p+_10;` | `_` immediately after `+` in the hex exponent | `double n = 0x1.8p+10;` |

Common thread: `_` can only separate **actual digits** and cannot stand at the edge of a digit run or next to separators or prefixes/suffixes.

### 3.1. Three Types of Errors Easily Misdiagnosed

**Case 1 — A leading underscore can be an identifier, not a numeric literal**

```java
int value = _52; // _52 is parsed as a variable name, not the literal 52
```

If no variable named `_52` is declared, `javac` reports that it cannot find the symbol. Do not describe this error as a numeric literal with a leading `_`: `_52` is parsed as an **identifier**. If you want the numeric value `52`, write `52` or `5_2`.

**Case 2 — Wrong radix, while the `_` placement is not necessarily wrong**

```java
int octal = 0_8; // invalid: 8 is not an octal digit
```

By contrast, `0_52` is valid and has octal value `42`. Always check the **radix and digit set** before concluding whether `_` placement is valid.

**Case 3 — Value exceeds the numeric type's range**

```java
int tooLarge = 2_147_483_648;     // error: decimal literal exceeds int
long correct = 2_147_483_648L;    // valid: literal has L suffix
```

The error on the first line is not caused by the underscores; the same value `2147483648` without `_` also exceeds the limit of a decimal `int` literal. Choose the proper type and suffix rather than trying to move underscores around.

## 4. Runnable Program: Verifying Valid Positions

Create `NumericUnderscoreDemo.java` with **all** of the following content:

```java
public final class NumericUnderscoreDemo {
    public static void main(String[] args) {
        int decimal = 1_200_000;
        long maxLong = 9_223_372_036_854_775_807L;
        int binary = 0b1010_0101;
        int hexadecimal = 0xCA_FE;
        int octal = 0_52;
        double fraction = 3.14_15;
        double exponent = 1.2e1_0;
        double hexFloat = 0x1.8p1_0;
        int consecutive = 5___2;

        System.out.println("decimal=" + decimal);
        System.out.println("long=" + maxLong);
        System.out.println("binary=" + binary);
        System.out.println("hexadecimal=" + hexadecimal);
        System.out.println("octal=" + octal);
        System.out.println("fraction=" + fraction);
        System.out.println("exponent=" + exponent);
        System.out.println("hexFloat=" + hexFloat);
        System.out.println("consecutive=" + consecutive);
        System.out.println("sameValue=" + (1_000_000 == 1000000));
    }
}
```

From a terminal in the folder containing the file, using JDK 17+:

```bash
javac -encoding UTF-8 NumericUnderscoreDemo.java
java NumericUnderscoreDemo
```

**Exact output:**

```text
decimal=1200000
long=9223372036854775807
binary=165
hexadecimal=51966
octal=42
fraction=3.1415
exponent=1.2E10
hexFloat=1536.0
consecutive=52
sameValue=true
```

Key points to understand:

- `decimal=1200000`: `_` does not appear when printing the value; `1_200_000` equals `1200000`.
- `long=9223372036854775807`: the `L` suffix follows the **last digit**, with no `_` immediately before `L`.
- `binary=165`: `0b1010_0101` = `128 + 32 + 4 + 1`.
- `hexadecimal=51966`: `0xCA_FE` has the same value as `0xCAFE`.
- `octal=42`: `0_52` demonstrates the valid exception of a leading `0` digit in octal syntax.
- `fraction=3.1415`: digits grouped to the right of the decimal point, without placing `_` next to the point.
- `exponent=1.2E10`: `1.2e1_0` has exponent `10`. Printed `double` string representation uses scientific notation.
- `hexFloat=1536.0`: `0x1.8` equals `1.5` in decimal, multiplied by `2^10` to become `1536`.
- `consecutive=52`: the language allows multiple consecutive `_` *between digits*, but that style hurts readability.
- `sameValue=true`: `_` does not change comparison results or literal types.

To verify further on your own, remove `_` one by one from **valid positions** and re-run. Output must stay identical. Next, intentionally insert `_` into a forbidden position and observe the compile-time error before the program runs.

## 5. Syntax Error Testing: Isolating Each Case and Compiling

Error experiments must be in **a separate file**, because deliberately invalid source code cannot be executed with `java`. For example, create `InvalidPlacement.java`:

```java
public final class InvalidPlacement {
    public static void main(String[] args) {
        int bits = 0b_1010; // INTENTIONALLY INVALID: _ immediately after 0b
        System.out.println(bits);
    }
}
```

Run:

```bash
javac -encoding UTF-8 InvalidPlacement.java
```

**Expected result:** `javac` fails, returns a non-zero exit code, and reports an error related to the literal or `_`. There is no `System.out.println` output because the program does not compile. **Compiler diagnostic wording may vary across JDK versions**; what you should verify is the compilation failure status and error location.

Fix it to `int bits = 0b1010;` or `int bits = 0b10_10;`, recompile, and run:

```bash
javac -encoding UTF-8 InvalidPlacement.java
java InvalidPlacement
```

Result after fixing:

```text
10
```

### Verification Matrix

Replace **one** declaration line in the test file with a row from the table below; compile after each replacement:

| Declaration Line Under Test | Expected | Reason |
| --- | --- | --- |
| `int n = 10_00;` | PASS | `_` between two decimal digits |
| `int n = 1___2;` | PASS | Multiple consecutive `_` still between `1` and `2` |
| `int n = 0xA_B;` | PASS | `A` and `B` are hex digits |
| `int n = 0b10_10;` | PASS | `_` between bits |
| `int n = 0_52;` | PASS | Valid octal, decimal value `42` |
| `double n = 12_34.56_78;` | PASS | `_` in both integer and fractional parts |
| `double n = 1.2e+1_0;` | PASS | `_` between two exponent digits |
| `double n = 0x1.8p+1_0;` | PASS | `_` between two digits of the binary exponent |
| `int n = 10_;` | FAIL | `_` at the end of a digit sequence |
| `long n = 100_L;` | FAIL | `_` right before the suffix |
| `int n = 0x_FF;` | FAIL | `_` immediately after `0x` |
| `int n = 0b_10;` | FAIL | `_` immediately after `0b` |
| `double n = 1_.0;` | FAIL | `_` immediately before `.` |
| `double n = 1._0;` | FAIL | `_` immediately after `.` |
| `double n = 1e_10;` | FAIL | `_` immediately after `e` |
| `double n = 1e+_10;` | FAIL | `_` immediately after `+` of the exponent |
| `int n = 0_8;` | FAIL | `8` does not belong to base 8 |
| `int n = 2_147_483_648;` | FAIL | Exceeds decimal `int` literal range, not a `_` placement error |

Isolating each test helps distinguish **lexer/parser errors**, **wrong data types**, **out-of-range values**, and **undeclared variable names**. Do not just note "there is an error" without identifying the root cause.

## 6. Distinguishing Source-Code Literals from Runtime Data Strings

Many developers see `1_000` in Java and expect `Integer.parseInt("1_000")` to succeed as well. These are two different things:

- `1_000` is a **source-code literal**; the compiler understands the `_` syntax.
- `"1_000"` is a **character string** containing an actual `_` character.
- `Integer.parseInt` does not accept `_` as a digit grouping character in a string; it throws `NumberFormatException`.

Create `LiteralAndText.java`:

```java
public final class LiteralAndText {
    public static void main(String[] args) {
        int literal = 1_000;
        System.out.println("literal=" + literal);

        try {
            Integer.parseInt("1_000");
            System.out.println("parsed");
        } catch (NumberFormatException e) {
            System.out.println("textRejected=true");
        }

        System.out.println("plainParsed=" + Integer.parseInt("1000"));
    }
}
```

Run:

```bash
javac -encoding UTF-8 LiteralAndText.java
java LiteralAndText
```

Output:

```text
literal=1000
textRejected=true
plainParsed=1000
```

`parsed` is not printed because the string-parsing call throws an exception. In applications accepting user data, **define the accepted input format and validate explicitly** before converting strings to numbers. Do not arbitrarily strip all `_` characters from input data, because mutating input can mask data that violates your input contract.

## 7. Choosing Digit Grouping for Maintainable Code

Grammar rules allow `5___2`, but "valid" is different from "readable". Some practical conventions:

- **Decimal:** group by threes from right to left, such as `1_000_000`, `35_000`, `9_223_372_036_854_775_807L`.
- **Binary:** group by 4 or 8 bits when data represents bit fields, such as `0b1010_0101`. The goal is easy comparison of bits and masks.
- **Hex:** group by byte or word, such as `0xFF_80_00` or `0xDEAD_BEEF`; use grouping that matches the meaning of the data.
- **Floating-point:** group when it genuinely improves visual scanning; `3.14_15` can help in examples, though adding separators does not make arithmetic more accurate.
- **Suffixes:** use uppercase `L` for `long` to avoid mistaking lowercase `l` for `1`. Keep `_` separated from the suffix by at least one digit, e.g., `1_000L`.

Do not confuse readability with precision or type limits. `0xFF_FF_FF_FF` obeys Java's integer value and type rules; adding or removing `_` does not change its bit representation or signedness. `double` values are represented in binary floating-point; `3.14_15` is no more "decimally exact" than `3.1415`.

## 8. How to Inspect an Unfamiliar Literal During Code Review

Instead of mentally ignoring `_` right away, inspect in order:

1. **Determine whether it is a numeric literal:** `_52` may be an identifier, and `"1_000"` is a string literal.
2. **Identify the radix:** numbers starting with `0b` are binary, `0x` are hexadecimal, a leading `0` in an integer can make it octal, and plain literals without a prefix are decimal.
3. **Break it into components:** prefix, digit runs, decimal point, exponent, exponent sign, type suffix.
4. **Verify digits match the radix:** e.g., octal has no `8`/`9`, binary has no `2`.
5. **Check each `_`:** is it genuinely between digits of the same component?
6. **Check type/range:** `int`/`long`, `float`/`double` have their own range and suffix contracts; range errors cannot be fixed by moving `_`.
7. **Compile a minimal example:** when unsure, run `javac` on a minimal class rather than guessing from IDE syntax highlighting.

### Self-Practice Questions

**Question 1.** Is `0xA_B` valid? — **Yes**. `A` and `B` are hex digits, and `_` sits between them.

**Question 2.** Is `0x_AB` valid? — **No**. `_` stands immediately after the `0x` prefix.

**Question 3.** Are `0_52` and `52` equal? — **No**. They represent decimal `42` and `52`, respectively.

**Question 4.** Are `1.2e1_0` and `1.2e10` equal? — **Yes**. `_` between two exponent digits does not change the exponent.

**Question 5.** Is `1e+_10` valid? — **No**. `_` is next to `+` instead of between exponent digits.

**Question 6.** Is `5___2` valid? — **Yes**, with value `52`; however, this grouping is usually hard to read.

**Question 7.** Can `Integer.parseInt("2_000")` read `2000`? — **No**. That is runtime string parsing, not source-code numeric literal syntax.

## 9. Pre-Commit Checklist

- [ ] Every `_` is placed between valid digits of the appropriate literal component.
- [ ] No `_` sits adjacent to `0b`/`0x`, `.`, `e`/`E`/`p`/`P`, an exponent sign, or `L`/`F`/`D` suffixes.
- [ ] Radix and numeric type are verified; an intended decimal number was not accidentally made octal.
- [ ] Range is verified: `int`/`long` overflow errors are not mistaken for underscore errors.
- [ ] Separators follow a readable convention, avoiding `___` chains just because syntax allows them.
- [ ] Ran `javac` on at least one valid case, one invalid case, and one edge case (such as `0_52`).
- [ ] Source-code `_` rules are not assumed for `Integer.parseInt` or user input without an explicit parsing contract.

## Official Reference Sources

- [Java Language Specification — `3.10.1 Integer Literals` and `3.10.2 Floating-Point Literals` (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-3.html#jls-3.10): literal syntax, `_` between digits, bases, and floating-point components on current JDKs.
- [Dev.java — Primitive Types, Using Underscore Characters in Numeric Literals](https://dev.java/learn/language/constructs/basics/primitive-types/): explains usage rules and valid/invalid examples.
- [Oracle — Underscores in Numeric Literals](https://docs.oracle.com/javase/8/docs/technotes/guides/language/underscores-literals.html): describes the feature added in Java 7 and syntax cases.

**Conclusion:** `_` makes literals **more readable** at the source-code level without changing values. The rule to remember is **between digits within the same literal component**, followed by checking radix, type suffix, type range, and `javac` output to avoid misdiagnosing errors.