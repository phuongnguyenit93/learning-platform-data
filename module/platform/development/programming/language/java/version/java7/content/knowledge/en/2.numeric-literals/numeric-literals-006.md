# Grouping Digits by Meaningful Units in Java

## 1. Why Group Digits?

When a number contains many digits, writing them consecutively makes it easy to misread, omit, or add a digit. Since **Java 7**, Java allows placing underscores (`_`) **between digits of a numeric literal** (a numeric value written directly in source code). This remains standard Java syntax and is supported on modern JDKs.

Example:

~~~java
int oneMillion = 1_000_000;
long nanosPerSecond = 1_000_000_000L;
~~~

`1_000_000` and `1000000` represent **the same value**. The compiler uses `_` for reading source code; this character **is not** a digit, operator, character stored in the number, or output formatting marker. When printing `oneMillion` normally, the result is `1000000`.

The topic of "grouping digits by meaningful units" involves two complementary choices:

1. **Group at boundaries that help readers recognize structure**: thousands in decimal, nibbles (4 bits) in binary, bytes (2 hex digits) in hexadecimal.
2. **Name variables/constants to state the actual unit**: `timeoutMillis`, `bytesPerMebibyte`, `nanosPerSecond`. Underscores make digits clear to see, but do not automatically turn a number into milliseconds, bytes, money, or colors.

## 2. Choosing a Grouping Style That Matches the Number's Meaning

| Scenario | Notation | Why It Is Clear |
| --- | --- | --- |
| Quantities in thousands | `12_345_678` | Groups three digits from right to left, matching standard decimal reading |
| Time duration in milliseconds | `30_000L` | Easy to see 30,000 ms = 30 seconds; unit is stated in the variable name |
| Number of bytes in 1 MiB | `1_048_576` | Value is 2²⁰ bytes, separated by thousands to avoid misreading |
| Nanoseconds in one second | `1_000_000_000L` | Nine zeros are much easier to verify when grouped in threes |
| Bit mask | `0b1010_0101` | Each group of four bits corresponds to one nibble |
| Three RGB color channels | `0x12_34_56` | Each hex pair corresponds to one byte: R=`0x12`, G=`0x34`, B=`0x56` |
| Decimal fraction | `3.141_592_653` | Groups the fractional digits for easy verification; remains a default `double` literal |

These examples are grouped for **comprehension**, as there is no rule requiring `_` after every three digits in every base. Grouping by three suits decimal; grouping by four bits suits binary; grouping by two hex digits suits byte boundaries. Within a project, keep grouping consistent so numbers with similar meanings can be compared quickly.

**Note on data units:** 1 MiB = 1,048,576 bytes; 1 MB (decimal) = 1,000,000 bytes. Underscores do not decide whether a number is MB or MiB; constant names and documentation must state the exact unit.

## 3. Syntax Rules to Remember

According to the Java Language Specification, underscores may appear inside the digit portion of an integer or floating-point literal, provided they are placed **between valid digits** at that position.

Valid forms:

~~~java
int total = 1_000_000;                // Decimal
long timeoutMillis = 30_000L;        // L suffix follows a digit
int statusBits = 0b1010_0101;        // Binary, 4 bits/group
int rgb = 0x12_34_56;                // Hexadecimal, 2 hex digits/byte
double fraction = 0.123_456;         // After the decimal point
double measurement = 12_345.678_9;   // Can group on both sides of the point
int sameValue = 1__000;              // Valid, though less clear than 1_000
~~~

Syntax error reference table:

| Notation | Problem | Rewrite As |
| --- | --- | --- |
| `1_000_` | `_` after the last digit | `1_000` |
| `1_.25` | `_` immediately before the decimal point | `1.25` |
| `1._25` | `_` immediately after the decimal point | `1.25` |
| `0x_FF` | `_` immediately after the `0x` prefix | `0xFF` |
| `0b_1010` | `_` immediately after the `0b` prefix | `0b1010` |
| `123_L` | `_` before the `L` type suffix | `123L` |
| `3.14_F` | `_` before the `F` type suffix | `3.14F` |
| `1e_3` | `_` immediately after the `e` exponent indicator | `1e3` |
| `_1000` | Can be parsed as an **identifier**, not a numeric literal | `1_000` |

**Important clarifications:**

- In `0x...` literals, letters `A` through `F` are **hex digits**; therefore `0xAB_CD` is valid. `0x_ABCD` is not: `_` must not be adjacent to the `0x` prefix.
- `_` may appear **multiple times consecutively** between two digits, but `1__000` adds visual noise and is rarely worth using.
- The integer and fractional parts can be grouped independently; **do not** place `_` adjacent to `.` or an exponent indicator.
- Do not write `1,000,000` intending a single Java literal: commas are not numeric literal separators in Java source code.
- Do not add a leading `0` to a decimal integer for "alignment": an integer literal starting with `0` can carry a different radix meaning. Write `10_000` directly, or explicitly use `0b`/`0x` when binary/hex is intended.

The **invalid** expressions in the table are examples for spotting errors, not snippets to compile as a standalone program.

## 4. Complete Java Example Running on a Modern JDK

Use JDK 21 or newer capable of compiling with `--release 21`. Create one file:

~~~text
grouped-numbers/
└── src/
    └── main/
        └── java/
            └── demo/
                └── GroupedNumberExample.java
~~~

Contents of `src/main/java/demo/GroupedNumberExample.java`:

~~~java
package demo;

public final class GroupedNumberExample {
    private GroupedNumberExample() {
    }

    public static void main(String[] args) {
        long nanosPerSecond = 1_000_000_000L;
        int bytesPerMebibyte = 1_048_576;
        int rgb = 0x12_34_56;
        int statusBits = 0b1010_0101;

        System.out.println("nanosPerSecond=" + nanosPerSecond);
        System.out.println("bytesPerMebibyte=" + bytesPerMebibyte);
        System.out.println("rgb=" + ((rgb >>> 16) & 0xFF)
                + "," + ((rgb >>> 8) & 0xFF)
                + "," + (rgb & 0xFF));
        System.out.println("statusBits=" + statusBits);
        System.out.println("equal=" + (1_000_000 == 1000000));
    }
}
~~~

From inside the `grouped-numbers/` directory, run:

~~~sh
javac --release 21 -encoding UTF-8 -d out src/main/java/demo/GroupedNumberExample.java
java -cp out demo.GroupedNumberExample
~~~

Exact stdout:

~~~text
nanosPerSecond=1000000000
bytesPerMebibyte=1048576
rgb=18,52,86
statusBits=165
equal=true
~~~

**Why does it produce those values?**

1. `1_000_000_000L` equals 1,000,000,000 nanoseconds; `L` specifies a `long` literal, while `_` only improves readability.
2. `1_048_576` is the number of bytes in 1 MiB. The value fits in `int`; grouping does not alter the type.
3. `0x12_34_56` divides the value into three bytes in hex. The unsigned right-shift operator `>>>` and mask `0xFF` extract R, G, and B; `0x12` = 18, `0x34` = 52, `0x56` = 86.
4. `0b1010_0101` contains eight bits; converting to decimal gives `128 + 32 + 4 + 1` = 165. The underscore separates two nibbles for easy inspection.
5. `1_000_000 == 1000000` is `true` because the two literals have the same value. When concatenating a number into a string for printing, separators do not appear in the output.

The example focuses on literal syntax; bit-shift operators are used solely to verify the meaning of the color code grouping, and it does not require Java 7 settings or legacy tooling.

## 5. Three Things Underscores Do **Not** Do

### 5.1. They Do Not Change Data Types or Prevent Overflow

~~~java
long count = 3_000_000_000L;         // Valid: long literal
long product = 100_000L * 100_000;   // Valid: multiplication runs in long
~~~

`3_000_000_000` does not automatically become `long` just because it contains `_`. Without `L`, a decimal integer literal exceeding `int`'s range causes a compile error. Similarly, `100_000 * 100_000` multiplies as `int` and can overflow before being assigned to a `long` variable. You must choose the right type and operand types; digit grouping provides no overflow protection.

### 5.2. They Are Not Text Input Syntax

An underscore `_` inside **source code** differs from `_` inside a `String`. For example:

~~~java
int amount = 1_000;                      // Valid: numeric literal
// Integer.parseInt("1_000");           // Would throw NumberFormatException if called
int parsed = Integer.parseInt("1000");    // Valid: decimal digit text
~~~

This snippet illustrates the syntax comparison and is not a standalone program with `main`. When reading data from JSON, forms, configuration files, or APIs, you must follow **each input format's syntax**; do not assume every number parser accepts `_` the way the Java compiler does.

Likewise, if you want to **display** grouping separators to users, use a formatter suited to the `Locale` and UI requirements. Source-code underscores are not number-printing rules.

### 5.3. They Do Not Automatically Attach Business Semantics

`30_000` is not inherently 30 seconds; it is just the number thirty thousand. The name `timeoutMillis` is what communicates the unit. Similarly, `2026_11_04` is merely a decimal literal with value `20261104`, **not a date type**; when storing dates, use a date type such as `LocalDate` or a well-defined date format.

If digit grouping is purely decorative or creates a false impression of units, remove the grouping or rename the constant for clarity.

## 6. Conventions for Real Projects

1. **Decimal:** default to grouping three digits from right to left for long numbers, unless the domain has a clearer grouping and the whole project agrees on it.
2. **Binary:** prefer grouping 4 or 8 bits when representing flags or bit fields; if mapping a protocol structure, group along field boundaries and document each field.
3. **Hex:** prefer grouping two digits to represent bytes; for RGB, addresses, masks, or other formats, state the meaning of each group clearly.
4. **Units:** put them in variable names, constant names, or data types, such as `timeoutMillis` and `bufferSizeBytes`; do not force readers to guess from the number of zeros.
5. **Numeric limits:** use `L` when `long` is needed; watch value ranges and overflow during arithmetic. For floating-point numbers, `_` only aids code reading and does not improve `float`/`double` precision. If handling money where decimal accuracy is needed, choose an appropriate representation such as `BigDecimal` or an integer of the smallest unit.
6. **Readability over "syntactically valid":** although `1__000` compiles, `1_000` is normally much more consistent and clearer.

## 7. Self-Check

**Exercise 1.** Rewrite these literals so meaningful groups are easy to see:

~~~text
5000000           (decimal)
1048576           (bytes, equal to 1 MiB)
0b11001100        (bit mask)
0x112233          (RGB)
~~~

**Suggested answer:** `5_000_000`, `1_048_576`, `0b1100_1100`, `0x11_22_33`.

**Exercise 2.** Predict the result of `1_000 == 1000` and explain. **Answer:** `true`; `_` does not change the literal's value.

**Exercise 3.** Why do `0x_FF` and `1_000_` fail to compile as numeric literals? **Answer:** one `_` sits immediately after the radix prefix, and the other sits after the last digit; neither is between digits.

**Exercise 4.** Should you replace `1000000` with `1_000_000` inside `Integer.parseInt(...)`? **Answer:** only replace it in Java source code when it is a **literal**; `String` parsing methods do not accept `_` inside decimal strings.

## 8. Checklist and References

- [ ] `_` appears only between valid digits, never adjacent to `0x`/`0b` prefixes, decimal points, exponent indicators, or type suffixes.
- [ ] Groups clarify thousands, bytes, nibbles, or real domain boundaries without causing confusion.
- [ ] Variable/constant names state units, especially for time, capacity, or measured quantities.
- [ ] `int`/`long`/`float`/`double` types and corresponding operations are chosen for the required range and precision.
- [ ] Code compiles on a supported JDK; printed output and input parsing are not confused with source literal syntax.

Official documentation: [Java Language Specification — Numeric Literals](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-3.html#jls-3.10) and [Dev.java — Using Underscore Characters in Numeric Literals](https://dev.java/learn/language/constructs/basics/primitive-types/).