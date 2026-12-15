# Representing Bit Masks and Flag Combinations in Java

## 1. What Is a Bit Mask, and What Is It Used For?

An integer has multiple bit positions, each of which can hold `0` or `1`. A **bit flag** uses a single bit position to represent an independent option, while a **bit mask** is a bit pattern used to select, check, or modify one or more of those positions. A **flag combination** is the result of merging multiple flags into the same integer value.

For example, an application has four independent features:

| Flag | Bit Position | Binary Mask | Decimal Value |
| --- | ---: | --- | ---: |
| `READ` | 0 | `0b0001` | 1 |
| `WRITE` | 1 | `0b0010` | 2 |
| `EXECUTE` | 2 | `0b0100` | 4 |
| `ARCHIVE` | 3 | `0b1000` | 8 |

When a record has `READ` and `WRITE`, its value is `0b0011` (3). If `EXECUTE` is also added, the value becomes `0b0111` (7). Each bit stores the on/off state of **a separate flag**, allowing combinations to be manipulated using bitwise operators.

Since Java 7, Java allows writing binary literals directly with `0b` or `0B`. This syntax **is still valid in modern Java** and is well suited for reading short masks. For many bits, hexadecimal literals (`0x...`) or bit-shift expressions can also be clearer. These are simply ways of representing values in source code; `0b0100`, `4`, and `0x4` all represent the same number.

Typical use cases include independent on/off states, configuration option flags, event masks, bit manipulation in binary protocols, and packing several small fields into a single integer word. For actual access control, flags are only a way of storing/representing state; authorization to perform an action must be enforced by a trusted system layer.

## 2. Creating Proper Flags: Each Flag Is a Power of Two

An independent flag must have **exactly one bit set to 1**, meaning it has value `2^n` for position `n` starting from 0. It can be defined in two equivalent ways:

```java
static final int READ    = 0b0001;  // 1
static final int WRITE   = 0b0010;  // 2
static final int EXECUTE = 0b0100;  // 4
static final int ARCHIVE = 0b1000;  // 8
```

Or by expressing the bit position explicitly:

```java
static final int READ    = 1 << 0;
static final int WRITE   = 1 << 1;
static final int EXECUTE = 1 << 2;
static final int ARCHIVE = 1 << 3;
```

The `<<` operator shifts left, so `1 << 3` produces `0b1000`. This style is useful when there are many flags or when bit positions are fixed by a protocol specification. `static final` gives a meaningful name to each flag and avoids scattering cryptic integers throughout the program.

Do not use the value `3` as an **independent flag**: `3 = 0b0011` is already a **combination** of the two flags `1` and `2`. If two flags share overlapping bits, you cannot distinguish them when checking. The value `0` typically means **no flags set**, not an active flag. The combination `READ | WRITE` has value 3, but 3 itself should not be given a single-flag name like `THIRD_FLAG`.

## 3. Six Core Operations with Bit Flags

Suppose:

```java
int flags = READ | WRITE;  // 0b0011
```

| Intent | Java Expression | Meaning |
| --- | --- | --- |
| Combine flags | `READ \| WRITE` | `\|` (OR) sets bits present in at least one operand |
| Set a flag | `flags \|= EXECUTE` | Sets the `EXECUTE` bit, leaving other bits unchanged |
| Check a single flag | `(flags & READ) != 0` | `&` (AND) keeps shared bits; non-zero means the flag is set |
| Check **all** flags in a group | `(flags & required) == required` | All bits in `required` must be set |
| Check **any** flag in a group | `(flags & required) != 0` | At least one bit in `required` must be set |
| Clear a flag | `flags &= ~WRITE` | `~` inverts all bits of the mask; `&` retains the remaining bits |
| Toggle state | `flags ^= EXECUTE` | `^` (XOR) flips the specified bit: 0 becomes 1, 1 becomes 0 |

The table lists seven operations because **checking all required flags** and **checking at least one flag** are two distinct requirements and must not be confused.

### Combining and Setting Flags with OR (`|`)

```text
READ      0001
WRITE     0010
---------------- OR
          0011
EXECUTE   0100
---------------- OR
          0111
```

`flags |= EXECUTE` is equivalent to `flags = flags | EXECUTE`. Setting the same flag twice has no side effect: the bit remains 1. Thus OR is appropriate when you want to ensure a flag is **on**.

### Checking Flags with AND (`&`)

```java
boolean hasRead = (flags & READ) != 0;
boolean hasBoth = (flags & (READ | WRITE)) == (READ | WRITE);
boolean hasEither = (flags & (WRITE | EXECUTE)) != 0;
boolean hasNone = (flags & (WRITE | EXECUTE)) == 0;
```

Note: `hasBoth` requires both bits to be set, whereas `hasEither` only requires at least one bit. With `flags = 0b0001`, `hasBoth` is `false` and `hasEither` is also `false`.

**For a group of multiple flags, `(flags & required) != 0` does not mean all of them are set.** If you want to require both `READ` and `WRITE`, you must compare against `required` itself. When `required == 0`, the check-all expression `(flags & required) == required` is always true by empty-set semantics; if the application does not allow an empty requirement, check for that separately.

### Clearing Flags with AND and NOT (`& ~`)

```text
flags         0111  (READ | WRITE | EXECUTE)
WRITE         0010
~WRITE       ...1101  (inverts all 32 bits of the int)
AND           0101  (READ | EXECUTE)
```

`flags &= ~WRITE` **clears only the WRITE bit** while preserving all remaining flags. The `~` operator can produce a negative `int` because it inverts all 32 bits; that is normal behavior, not a flaw in the bit-clearing technique. Clearing a bit that is already off leaves the result unchanged.

### Toggling Bits with XOR (`^`)

`flags ^= EXECUTE` flips the current state of `EXECUTE`; executing it again restores the previous state. XOR is suitable when you intentionally want to **toggle**, such as toggling visibility in a single switch action. When you need to guarantee a flag is on or guaranteed off, use `|=` or `&= ~` so the outcome does not depend on the initial state.

`^` is bitwise XOR in Java, **not exponentiation**. To compute powers of two bitwise for valid positions, use `1 << n`; do not write `2 ^ n` intending `2^n`.

## 4. Standalone Java 17+ Program

The example below combines flag operations with a separate two-bit field, while printing binary output padded to eight places for easy inspection. The low four bits are used for flags; bits 4 and 5 are used for the `mode` field. These two bit regions must be kept clearly separate so they do not overwrite each other.

Create **`BitMaskDemo.java`**:

```java
public class BitMaskDemo {
    private static final int READ = 1 << 0;
    private static final int WRITE = 1 << 1;
    private static final int EXECUTE = 1 << 2;
    private static final int ARCHIVE = 1 << 3;

    private static final int MODE_SHIFT = 4;
    private static final int MODE_MASK = 0b0011_0000;

    private static String bits8(int value) {
        return String.format("%8s", Integer.toBinaryString(value & 0xFF))
                .replace(' ', '0');
    }

    private static boolean hasAll(int flags, int required) {
        return (flags & required) == required;
    }

    public static void main(String[] args) {
        int flags = READ | WRITE;

        System.out.println("ban dau: " + bits8(flags));
        System.out.println("co READ: " + hasAll(flags, READ));
        System.out.println("co ca READ va WRITE: "
                + hasAll(flags, READ | WRITE));
        System.out.println("co EXECUTE: " + hasAll(flags, EXECUTE));

        flags |= EXECUTE;
        System.out.println("them EXECUTE: " + bits8(flags));

        flags &= ~WRITE;
        System.out.println("bo WRITE: " + bits8(flags));

        flags ^= EXECUTE;
        System.out.println("dao EXECUTE: " + bits8(flags));
        System.out.println("co WRITE hoac EXECUTE: "
                + ((flags & (WRITE | EXECUTE)) != 0));
        System.out.println("so bit bat: " + Integer.bitCount(flags));

        int mode = 2;
        int packed = flags | (mode << MODE_SHIFT);
        System.out.println("packed: " + bits8(packed));
        System.out.println("mode: "
                + ((packed & MODE_MASK) >>> MODE_SHIFT));

        packed = (packed & ~MODE_MASK) | (1 << MODE_SHIFT);
        System.out.println("mode sau cap nhat: "
                + ((packed & MODE_MASK) >>> MODE_SHIFT));
        System.out.println("packed sau cap nhat: " + bits8(packed));
    }
}
```

Compile and run:

```bash
javac BitMaskDemo.java
java BitMaskDemo
```

Expected output:

```text
ban dau: 00000011
co READ: true
co ca READ va WRITE: true
co EXECUTE: false
them EXECUTE: 00000111
bo WRITE: 00000101
dao EXECUTE: 00000001
co WRITE hoac EXECUTE: false
so bit bat: 1
packed: 00100001
mode: 2
mode sau cap nhat: 1
packed sau cap nhat: 00010001
```

Step-by-step walkthrough:

1. `READ | WRITE` produces `00000011`; bit 0 and bit 1 are both set.
2. `|= EXECUTE` sets bit 2, becoming `00000111`.
3. `&= ~WRITE` clears bit 1, becoming `00000101`.
4. `^= EXECUTE` flips bit 2 from 1 to 0, leaving only `READ`: `00000001`. Since neither `WRITE` nor `EXECUTE` is set, the `!= 0` check returns `false` and `Integer.bitCount` returns 1.
5. `mode = 2` is placed into bits 4–5, so the combined value is `00100001`. The `MODE_MASK` isolates those two bits and `>>> 4` shifts them to the lowest positions, returning 2.
6. Updating `mode` from 2 to 1 clears the old bits 4–5 and writes the new value, producing `00010001`; the `READ` flag remains preserved.

The `bits8` helper is only for **formatting illustrative output**: `Integer.toBinaryString` does not pad leading zeros on its own. `value & 0xFF` extracts the low eight bits, so do not use this helper to inspect all 32 bits of a large `int`.

## 5. Packing Multiple Bit Fields into a Single Integer

Packing bit fields differs from independent flags in that **a group of multiple bits together represents a single value**. For example:

```text
Bit:        7 6 | 5 4 | 3 2 1 0
Meaning:  reserved | mode | flags
                   (2 bits) (4 bits)
```

With `mode` occupying two bits at positions 4–5, valid values are 0–3. Define:

```java
int modeShift = 4;
int modeMask  = 0b0011_0000;
int flagsMask = 0b0000_1111;
```

Core operations:

```java
// Assume READ = 0b0001, WRITE = 0b0010 are already defined.
int flags = READ | WRITE;               // 00000011
int mode = 2;                            // 10 (two bits)
int packed = flags | (mode << 4);        // 00100011

int decodedFlags = packed & flagsMask;   // 00000011
int decodedMode = (packed & modeMask) >>> modeShift; // 2

int newMode = 1;
packed = (packed & ~modeMask)
        | ((newMode << modeShift) & modeMask); // 00010011
```

**Correct workflow:** (1) determine which bit positions each field occupies, (2) create masks of the exact width, (3) before writing a field, clear the field's old bits, (4) shift and mask the new value to the field's mask, and (5) when reading, apply AND + right shift. Field masks **must not overlap**.

When receiving `newMode` from external input, **validate the value range before writing**:

```java
if (newMode < 0 || newMode > 3) {
    throw new IllegalArgumentException("mode must be 0..3");
}
```

The expression `(newMode << 4) & modeMask` truncates bits outside `mode`'s region; without range checking, invalid data could silently turn into a different value without the program detecting it. Packing operations require a clear contract on bit positions, widths, valid values, and format version when exchanging data.

## 6. Type Width, Sign Bit, and Shifts: Limits to Know

The operators `&`, `|`, `^`, `~`, `<<`, `>>`, and `>>>` operate on integer types. For `byte`, `short`, and `char`, operands are normally **promoted to `int`** during computation. A mask written as `int` has 32 bits; a `long` mask has 64 bits.

### When You Need More Than 32 Flags

```java
int lowFlag = 1 << 5;
long highFlag = 1L << 40;
```

With `long`, you must start from `1L`. Writing `1 << 40` does **not** create bit 40, because an `int` shift uses only the low five bits of the shift count: `40` is treated identically to `8`. With `long`, the shift uses the low six bits; `1L << 40` creates the intended bit 40.

You can also use the highest bit of `int` (`1 << 31`) or `long` (`1L << 63`) as a flag, though the arithmetic value will be negative because these are **signed** types. That does not stop them from serving as masks; just avoid checking with `> 0` and prefer `(flags & mask) != 0`. For user-supplied bit positions, validate the range `0..31` for `int` or `0..63` for `long` before shifting.

### Why Must You Distinguish `>>` from `>>>`?

- `>>` shifts right **preserving the sign bit**: when the number is negative, new bits on the left are filled with 1.
- `>>>` shifts right **filling with 0 on the left**: suitable when you want to extract an unsigned bit value, especially if the field sits near the sign bit.

For example:

```java
int high = 1 << 31;            // Integer.MIN_VALUE, bit 31 is 1
int arithmetic = high >> 31;  // -1
int logical = high >>> 31;    // 1
```

Before extracting a field, it is best to apply the mask and then shift right according to the bit layout.

### With `byte`, Watch Out for Sign Extension

```java
byte b = (byte) 0b1111_0000;    // -16 as a signed byte
int promoted = b;               // -16, sign-extended when converted to int
int eightBits = b & 0xFF;       // 240, takes the low eight bits as an unsigned view
```

You cannot directly assign `byte b = 0b1111_0000;` because the `int` literal has value 240, outside the `byte` range (-128 to 127). If you want to keep and inspect those eight bits as a value 0–255, use `b & 0xFF` or `Byte.toUnsignedInt(b)`. Both approaches remain in use in modern Java.

## 7. Choosing a Bit Mask vs. Other Data Structures

`int`/`long` masks are well suited when you must maintain compatibility with a **defined integer format**, store configuration compactly, or work with protocols and fixed bit positions. However, not every set of options should be turned into integer flags.

**`EnumSet`** is usually easier to maintain when states are **a set of named enum values**:

```java
import java.util.EnumSet;

enum Permission { READ, WRITE, EXECUTE, ARCHIVE }

// This snippet sits inside a method, after the enum is declared.
EnumSet<Permission> enabled = EnumSet.of(Permission.READ, Permission.WRITE);
enabled.add(Permission.EXECUTE);
boolean hasWrite = enabled.contains(Permission.WRITE); // true
enabled.remove(Permission.WRITE);
```

Benefits: the compiler checks types, IDEs assist with enum names, and there is no need to assign bit numbers manually or write AND/OR operations. When persisting to a protocol with a specific bit format, you still need to define the mapping between enum values and bit positions; do not rely on enum ordinals as a stable storage contract.

**`BitSet`** is appropriate when the number of bit positions varies or may exceed 64:

```java
import java.util.BitSet;

BitSet enabled = new BitSet();
enabled.set(2);               // Set bit 2
enabled.set(100);             // Set bit 100
boolean bit100 = enabled.get(100); // true
enabled.clear(2);             // Clear bit 2
enabled.flip(100);            // Toggle bit 100
```

`BitSet` provides `and`, `or`, `xor` set operations and `cardinality` queries, but it is a **mutable** object; if multiple threads mutate it concurrently, proper synchronization is required. `EnumSet` is also mutable; do not treat either collection as safe for concurrent modification without coordination.

**Selection guideline:** use integer flags when you need bitwise operations and bit positions carry meaning; use `EnumSet` when states are business enum constants; use `BitSet` when you need many bit indices and flexible set operations. For mutually exclusive states like `DRAFT`/`PUBLISHED`/`ARCHIVED`, consider **a single enum**, rather than three independent flags that allow nonsensical combinations.

## 8. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Giving two flags the same value `0b0010` | Cannot distinguish the two flags | Each single flag is a distinct bit: `1 << n` |
| Using `flags + mask` to set a flag | Setting repeatedly can carry into other bits | Use `flags \| mask` |
| Checking a group with `(flags & mask) != 0` when **all** flags are required | Mistakenly accepts cases where only one flag is set | Compare `(flags & mask) == mask` |
| Writing `flags & mask == mask` without parentheses | Wrong type/syntax due to operator precedence | Write `(flags & mask) == mask` |
| Using XOR to ensure a flag is set | An already-set flag gets cleared | Use OR `\|=` |
| Using `1 << 40` to create a flag at bit 40 | `int` uses only the low five bits of the shift count | Use `1L << 40`, and validate position |
| Using `> 0` to detect a flag at the sign bit | The mask can be negative | Use `(flags & mask) != 0` |
| Writing a multi-bit field with OR without clearing the old value | Old bits can remain set and corrupt the result | Clear the field with `& ~mask` before ORing the new value |
| Using `Integer.toBinaryString` to inspect exact digit count without padding | Output often omits leading zeros | Pad manually when displaying or use fixed formatting |
| Multiple threads running `flags \|= MASK` on a shared variable | Read-modify-write can lose updates | Synchronize or use `AtomicInteger.getAndUpdate(current -> current \| MASK)` |

In the last row, the bitwise operator itself is correct, but `flags |= MASK` **is not an atomic operation** when multiple threads modify the variable concurrently. Using `volatile` alone also does not make read-modify-write atomic.

For data from networks or files, you also need to specify **byte order**, **bit positions**, and **numeric width**. Java masks describe how to process a numeric value; how bytes are transmitted or stored must be agreed upon separately between parties.

## 9. Practice Exercises and Answers

**Exercise 1.** Given `READ=0b0001`, `WRITE=0b0010`, and `EXECUTE=0b0100`, what is `READ | EXECUTE`? Is `(flags & (READ | WRITE)) == (READ | WRITE)` true or false for that `flags` value?

**Exercise 2.** Initially `flags = 0b1110`. Write expressions to **set** `READ` and **clear** `EXECUTE`, then compute the result.

**Exercise 3.** A two-bit `priority` field sits at bits 6–7 of an integer. Write the mask, how to write the value 3 after clearing the old value, and how to read it back.

**Exercise 4.** Why does `1 << 32` fail to create a new flag at bit 32? Which expression must be used?

**Answers and explanations:**

1. `READ | EXECUTE = 0b0101 = 5`. Checking *both READ and WRITE* returns `false` because `WRITE` (bit 1) is 0.
2. `flags |= READ;` yields `0b1111`; next, `flags &= ~EXECUTE;` yields `0b1011` (11). All other bits remain unchanged.
3. `int mask = 0b1100_0000;`, `int shift = 6;`, `word = (word & ~mask) | ((3 << shift) & mask);`, `int priority = (word & mask) >>> shift;`, yielding `priority = 3`. Validate the value is 0–3 before writing.
4. An `int` shift uses only the low five bits of the shift amount, so `1 << 32` equals `1 << 0`. To represent bit 32, use `1L << 32`.

**Key Points to Remember:** An independent flag corresponds to a distinct bit; `|` is used to combine/set, `&` to select/check, `& ~` to clear, `^` to toggle, and `<<`/`>>>` to place and extract bit positions. When creating multiple bit fields, define non-overlapping masks and validate type widths and value ranges; use only syntax and APIs still supported in modern Java.