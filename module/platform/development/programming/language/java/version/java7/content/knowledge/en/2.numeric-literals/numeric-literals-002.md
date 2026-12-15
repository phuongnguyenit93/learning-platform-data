# The `0b`, `0B` Prefixes and Integer Types in Java

## 1. Purpose and Scope

In Java code, we usually write numbers in decimal (`10`, `255`) or hexadecimal (`0xFF`). When working with bits, status flags, bit masks, or data structures where individual bits carry specific meaning, seeing the digits `0` and `1` directly is often easier to verify.

Java supports **binary integer literals** using the `0b` or `0B` prefix. This syntax was added in Java 7 and **continues to work normally in modern Java**. It is a way of *writing an integer value in source code*; it does not create a new binary data type and does not change how `int` or `long` is stored in memory.

For example, the following three expressions all have the numeric value 10:

```java
int decimal = 10;
int binary  = 0b1010;
int hex     = 0xA;
```

The difference is **notation**, not computation or storage type. When choosing a notation, prefer whichever representation helps the reader understand the number's meaning.

## 2. Syntax of `0b` and `0B`

General form:

```text
0b<sequence of 0 and 1 digits>
0B<sequence of 0 and 1 digits>
```

- The leading `0` is the zero digit; `b` or `B` immediately following tells the compiler this is a base-2 integer literal. The two prefixes are **completely equivalent**.
- After the prefix, there must be at least one `0` or `1` digit. Digits `2` through `9` are not allowed.
- You can insert underscores `_` **between digits** to group bits for readability. `_` does not change the value; do not place it immediately after `0b`/`0B`, at the end of the digit sequence, or right next to the `L` suffix.
- A binary integer literal **without a suffix** has type `int`; adding `L` or `l` gives it type `long`. Prefer uppercase `L` so it is not confused with the digit `1`.
- The minus sign in `-0b1010` is the unary negation operator acting on the literal 10, so the expression has the value -10.

Valid examples:

```java
int one       = 0b1;
int ten       = 0B1010;
int grouped   = 0b1010_0101;       // 165
long wide     = 0b1_0000_0000L;    // 256
long withL    = 0b1010L;           // 10L
int negative  = -0b1010;           // -10
```

The following lines *do not compile* and are shown only to recognize syntax errors:

```java
// int a = 0b;        // Missing binary digits
// int b = 0b102;     // Contains digit 2, invalid in base 2
// int c = 0b_1010;   // _ placed immediately after prefix
// int d = 0b1010_;   // _ placed at the end of the literal
// long e = 0b1_L;    // _ placed immediately before the L suffix
```

**Do not confuse `0b1010` with `010`:** an integer literal starting with `0` followed by more digits without `b`/`B`/`x`/`X` is octal (base 8), so `010` equals **8**, not 10. Unless you intentionally want octal, avoid integer literals with a leading `0`.

## 3. How Do Binary Literals Relate to Integer Types?

Java has the following primitive integral types:

| Type | Bit Width | Value Range | Key Point |
| --- | ---: | --- | --- |
| `byte` | 8 | -128 to 127 | Signed |
| `short` | 16 | -32,768 to 32,767 | Signed |
| `int` | 32 | -2,147,483,648 to 2,147,483,647 | Type of a binary literal without `L` |
| `long` | 64 | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 | Use the `L` suffix for `long` literals |
| `char` | 16 | 0 to 65,535 | Unsigned; stores **one UTF-16 code unit**, not guaranteed to represent an entire Unicode character |

`char` also belongs to the *integral types* in the Java language, even though its typical use is representing character code units. `float` and `double` are floating-point types and do not use binary literals with the `0b` prefix. `boolean` is not an integral type.

**Key point:** the `0b` notation **does not automatically create a `byte`, `short`, or `char` literal**. The compiler applies the usual integer assignment and conversion rules:

```java
byte maxByte     = 0b0111_1111;   // 127: within byte range
short shortValue = 0b1_0000_0000; // 256: within short range
char letter      = 0b0100_0001;   // 65, i.e. 'A' in UTF-16
long widened     = 0b1010;        // int literal 10 is widened to long
long big         = 0b1_0000_0000_0000_0000_0000_0000_0000_0000L; // 2^32
```

The `byte`, `short`, and `char` cases above are allowed because the right-hand side is a **constant expression of type `int` whose value fits within the target type's range**. This constant narrowing rule does not apply arbitrarily to an `int` variable:

```java
int value = 100;
// byte b = value;   // Compile error: does not automatically narrow an int variable to byte
byte b = (byte) value; // Explicit cast; here b equals 100
```

A 33-bit binary literal must be written as a `long` literal, even when the receiving variable is already `long`. Assigning to a `long` variable cannot rescue an **already invalid `int` literal**:

```java
// long bad = 0b1_0000_0000_0000_0000_0000_0000_0000_0000; // 33 bits, missing L
long good = 0b1_0000_0000_0000_0000_0000_0000_0000_0000L;  // 4294967296
```

## 4. Sign Bit, Width, and Two's Complement

`int` is a **32-bit signed** integer type and `long` is 64-bit signed; negative values are represented using **two's complement**. For a binary literal without `L`, up to 32 significant binary digits can form an `int` literal, even when the highest bit is 1. For `long` with `L`, the corresponding limit is 64 bits.

This explains outcomes that easily cause confusion:

```java
int eightOnes = 0b1111_1111; // 255: only eight 1 bits written
int allOnes   = 0b1111_1111_1111_1111_1111_1111_1111_1111; // -1
int minInt    = 0b1000_0000_0000_0000_0000_0000_0000_0000; // Integer.MIN_VALUE
```

Do not assume that `0b1111_1111` is always -1 just because all eight bits are 1: **the target type and representation width determine the interpretation**. The `int` literal here is 255; if cast down to `byte`, the low eight bits are retained and interpreted as a signed number:

```java
int bits = 0b1111_1111;             // 255
byte signedByte = (byte) bits;      // -1
int unsignedView = Byte.toUnsignedInt(signedByte); // 255
```

The line `byte signedByte = 0b1111_1111;` will fail to compile because **255 exceeds the `byte` range**. Java does not have separate primitive `unsigned byte` or `unsigned int` types, though it provides helper methods for working with unsigned views such as `Byte.toUnsignedInt` and `Integer.toUnsignedString`.

When working with bit masks, be clear about whether you care about the **signed numeric value**, the **bit pattern**, or the **unsigned display**. These three are related but not identical.

## 5. Standalone Java Example: Value Conversion and Bit-Based Permissions

Each bit in a mask can represent a permission. The example below uses the low three bits: bit 0 for read permission, bit 1 for write permission, and bit 2 for execute permission. The `|`, `&`, and `~` operators combine flags, check flags, and support clearing flags respectively.

Create **`BinaryLiteralDemo.java`**:

```java
public class BinaryLiteralDemo {
    private static final int READ = 0b0001;
    private static final int WRITE = 0B0010;
    private static final int EXECUTE = 0b0100;

    public static void main(String[] args) {
        int ten = 0b1010;
        int sameTen = 0B1010;
        long large = 0b1_0000_0000_0000_0000_0000_0000_0000_0000L;

        byte maxByte = 0b0111_1111;
        short shortValue = 0b1_0000_0000;
        char letter = 0b0100_0001;
        int allOnes = 0b1111_1111_1111_1111_1111_1111_1111_1111;

        int permissions = READ | WRITE;

        System.out.println("ten = " + ten);
        System.out.println("samePrefix = " + (ten == sameTen));
        System.out.println("large = " + large);
        System.out.println("maxByte = " + maxByte);
        System.out.println("shortValue = " + shortValue);
        System.out.println("letter = " + letter);
        System.out.println("allOnes = " + allOnes);
        System.out.println("hasRead = " + ((permissions & READ) != 0));
        System.out.println("hasExecute = " + ((permissions & EXECUTE) != 0));

        permissions &= ~WRITE;
        System.out.println("hasWriteAfterRemove = " + ((permissions & WRITE) != 0));
    }
}
```

Compile and run with a modern JDK, such as Java 17 or later:

```bash
javac BinaryLiteralDemo.java
java BinaryLiteralDemo
```

Expected output:

```text
ten = 10
samePrefix = true
large = 4294967296
maxByte = 127
shortValue = 256
letter = A
allOnes = -1
hasRead = true
hasExecute = false
hasWriteAfterRemove = false
```

**Why does it produce this output?**

- `0b1010` and `0B1010` both equal 10; uppercase or lowercase `b` makes no difference.
- `large` has bit 32 (counting from bit 0) set to 1, giving the value `2^32 = 4294967296`; the `L` suffix makes the literal of type `long`.
- `maxByte` is 127 and `shortValue` is 256; `letter` has code unit 65 so printing it as a `char` displays `A`.
- `allOnes` consists of 32 `1` bits, representing `-1` of type `int` in two's complement.
- Initially `permissions = READ | WRITE = 0b0011`. Thus checking `READ` is non-zero, while checking `EXECUTE` is 0. `permissions &= ~WRITE` clears the write bit; checking `WRITE` afterward returns `false`.

In real programs, name flags such as `READ` and `WRITE` to avoid unexplained binary numbers scattered in many places. If the number of bits/permissions is very large or permissions should be expressed as domain objects, consider using `EnumSet` instead of manually managed bitmasks.

## 6. Binary Literals Differ from Strings Containing Binary Digits

`0b1010` is a **literal in source code**, understood by the compiler at compile time. By contrast, `"1010"` or `"0b1010"` is a **`String`** received at runtime; Java does not automatically convert a prefixed string into a number.

```java
int parsed = Integer.parseInt("1010", 2); // 10
String binaryText = Integer.toBinaryString(10); // "1010"
```

`Integer.parseInt("0b1010", 2)` **throws `NumberFormatException`**: when given radix 2, the method accepts binary digits, not the `0b` prefix. If an input string is verified to have a `0b` or `0B` prefix, you must remove the prefix before parsing, for example:

```java
String input = "0B1010";
int value = Integer.parseInt(input.substring(2), 2); // 10
```

For external input, validate the format and handle errors so you do not blindly call `substring(2)` on a string that is too short or has the wrong prefix. `Integer.toBinaryString` also does not automatically pad leading zeros to 32 bits; it returns a compact binary representation of a non-negative value.

## 7. Common Mistakes and Choosing a Representation

| Situation | Cause and How to Handle |
| --- | --- |
| `0b102`, `0b_1010`, `0b1010_` | Invalid digit or `_` placement; use only `0`/`1` and group `_` between digits |
| `byte b = 0b1000_0000;` | 128 exceeds `byte`'s limit of 127; use a wider type or cast intentionally knowing the result is -128 |
| Binary literal longer than 32 bits missing `L` | A literal without a suffix remains `int`; add `L` and ensure it does not exceed 64 bits |
| Seeing eight `1` bits and assuming the value is -1 | `0b1111_1111` as `int` has value 255; only casting to `byte` yields -1 |
| Writing `0b...` for every number in business logic | Hard to read when you only care about counts/money/totals; prefer decimal for ordinary quantities |
| Confusing `0b...` with strings read from JSON/config/API | The prefix is Java syntax, which does not mean other string parsers or data formats accept it |

**Which notation should you choose?** Use **decimal** for ordinary numeric quantities (`42`, `1000`); use **binary** when you need to observe bit positions (`0b0001_0000`); use **hexadecimal** when many bits need a compact representation in 4-bit groups (`0xFF`, `0xA0`). This is a choice about source code clarity, not about performance or storage type.

## 8. Self-Check

1. What is the decimal value of `0B1011_0100`? Is `(value & 0b0000_0100) != 0` true or false?
2. Why does `byte b = 0b1000_0000;` fail to compile, whereas `byte b = (byte) 0b1000_0000;` is valid?
3. What is the value of the literal `0b1_0000_0000_0000_0000_0000_0000_0000_0000L`? What happens if `L` is omitted?

**Answers:** (1) 180, and true because bit 2 is 1. (2) 128 is outside the `byte` range; the explicit cast retains the low eight bits and produces -128. (3) 4,294,967,296 (`2^32`); without `L`, a 33-bit literal is invalid for type `int`.

**Key Takeaway:** `0b`/`0B` remains valid Java syntax; **the `int`/`long` type, bit width, sign bit, and type conversion rules** are what govern how Java understands and uses the value.