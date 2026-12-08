# Integer Representation, Signed Numbers, and Value Range Limits

Computers store and process information using bits, each taking only the value **0** or **1**. In mathematics, the set of integers extends infinitely in both directions; in most fixed-size integer types on computers, we have only a finite number of bits. Consequently, questions like "can this value be represented?", "what number is this bit sequence?", and "will this addition overflow?" all require **knowing the bit count and the interpretation convention**.

This lesson belongs to the **Information and Representation** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It provides the foundation for designing algorithms, choosing data types, analyzing correctness, and understanding limits that appear when programs interact with memory, operating systems, networks, and databases.

## 1. Learning Objectives

After this lesson, you can:

1. Convert between non-negative integers in decimal, binary, and hexadecimal; recognize the role of **bit width**.
2. Distinguish **bit sequence**, **arithmetic value**, and **signed/unsigned interpretation**.
3. Correctly calculate the value range of unsigned integers and signed integers in **two's complement** for `n` bits.
4. Encode and decode negative numbers in two's complement; explain why the negative range and positive range are asymmetric.
5. Identify overflow, bit truncation, sign extension, and misinterpretation errors caused by choosing an unsuitable type.
6. Apply this knowledge to input validation, arithmetic, network transmission, storage, and reading data across programming languages.

## 2. Three Layers of Meaning: Value, Bit Code, and Convention

Consider the 8-bit sequence:

```text
1111 1111
```

If treated as an **unsigned 8-bit integer**, its value is `255`. If treated as a **signed 8-bit integer in two's complement**, its value is `-1`. If treated as **a byte of flags**, each bit can carry an on/off meaning without interpreting the whole byte as an integer.

**There is no natural "minus" sign embedded in a bit string.** The value humans read out depends on convention and bit width:

| Stored content | Interpretation | Value / meaning |
| --- | --- | --- |
| `1111 1111` | Unsigned, 8-bit | `255` |
| `1111 1111` | Signed two's complement, 8-bit | `-1` |
| `1111 1111` | Low part of 16-bit unsigned `0000 0000 1111 1111` | `255` |
| `1111 1111` | Flag data | All eight flags enabled, if defined by the protocol |

Key point to remember: **bits are the encoding, while value is the result of decoding under a contract**. When reading binary files, packets, or memory dumps, knowing the bit contents without knowing type/width is still insufficient.

### 2.1. Bytes and Bits

- **Bit** is the smallest binary unit, taking value 0 or 1.
- **Byte** on modern mainstream systems consists of **8 bits**; this lesson follows that convention.
- **Width `n` bits** means there are exactly `n` binary positions encoding one value, such as 8, 16, 32, or 64 bits.
- An `n`-bit sequence has `2^n` distinct configurations in total. This bounds the number of distinct values that can be encoded.

With 3 bits, the code set has eight elements: `000`, `001`, `010`, `011`, `100`, `101`, `110`, `111`. Without duplicate mappings, at most eight distinct values can exist, even though mathematical integers are infinite.

## 3. Binary and Hexadecimal Systems

In decimal, places carry weights `10^0`, `10^1`, `10^2`... In binary, positions carry weights `2^0`, `2^1`, `2^2`... from right to left.

For example, `1011 0101₂` (8 bits) has 1 bits at positions 7, 5, 4, 2, and 0:

```text
Bit position:  7 6 5 4   3 2 1 0
Weight:      128 64 32 16  8 4 2 1
Bit:           1 0 1 1   0 1 0 1

Value = 128 + 32 + 16 + 4 + 1 = 181
```

Convert a non-negative integer to binary by repeated division by 2, reading remainders from bottom to top. For instance:

```text
13 / 2 = 6 remainder 1
 6 / 2 = 3 remainder 0
 3 / 2 = 1 remainder 1
 1 / 2 = 0 remainder 1

13 (decimal) = 1101 (binary)
At 8-bit width: 0000 1101
```

**Leading zeros** do not change the value of an unsigned number, yet they can define the width of a data type: `1101` is a **4-bit** sequence, whereas `0000 1101` is an **8-bit** sequence. This width directly affects how signed numbers are decoded.

### 3.1. Why Do Engineers Often Use Base 16?

One hexadecimal digit represents exactly **4 bits**. Digits run from `0` to `9` and then `A` to `F`, corresponding to values 10–15.

| Binary | Hex | Decimal |
| --- | --- | --- |
| `0000` | `0` | 0 |
| `0101` | `5` | 5 |
| `1010` | `A` | 10 |
| `1111` | `F` | 15 |

Thus `1111 1011₂ = FB₁₆ = 251₁₀` when read as unsigned. In source code, common prefixes are `0b` for binary and `0x` for hex, such as `0b11111011` and `0xFB`. Hex is simply a **compact way to write bits**; it does not by itself decide whether a number is signed.

## 4. **Unsigned** Integer Representation

With `n` bits, the unsigned interpretation is the sum of weights at bit positions equal to 1:

```text
Value = b[0]×2^0 + b[1]×2^1 + ... + b[n-1]×2^(n-1)
Where each b[i] is in {0, 1}.
```

The minimum value occurs when all bits are 0; the maximum occurs when all bits are 1:

**`n`-bit unsigned range: from `0` to `2^n - 1`, inclusive.**

8-bit examples:

```text
0000 0000 ->   0
0000 0001 ->   1
0111 1111 -> 127
1000 0000 -> 128
1111 1111 -> 255
```

Note that **the leftmost bit is not a sign bit** in an unsigned type: `1000 0000` is 128, not a negative number.

If 8 unsigned bits store an item count, every value from 0 to 255 is representable. The value 256 requires at least 9 bits, since `256 = 2^8`. You cannot store 256 accurately in 8 bits merely by "forcing" it into the memory cell.

## 5. Why Do Signed Integers Need a Convention?

For integers, we want to represent negative numbers, zero, and positive numbers. An early idea is reserving the leftmost bit for sign and the rest for magnitude. This is **sign–magnitude**, though it is not the common way modern CPUs represent signed integers.

Three conventions are often introduced:

| 8-bit Convention | Example code for `+5` | Example code for `-5` | Key Characteristic |
| --- | --- | --- | --- |
| **Sign–magnitude** | `0000 0101` | `1000 0101` | Leading bit indicates sign; two encodings for 0 exist. |
| **One's complement** | `0000 0101` | `1111 1010` | Negative is bitwise inversion of positive; still two codes for 0. |
| **Two's complement** | `0000 0101` | `1111 1011` | Negative represented modulo `2^n`; unique encoding for 0. |

With 8 bits, sign–magnitude has `+0 = 0000 0000` and `-0 = 1000 0000`. One's complement has `+0 = 0000 0000` and `-0 = 1111 1111`. Because "two zeros" consume two codes for the same value, their signed ranges differ slightly from two's complement.

The remainder of this lesson focuses on **two's complement**, the standard convention for fixed-size signed integers. When reading a specific file format or protocol, always verify which convention that specification uses.

## 6. Two's Complement: One Bit Sequence, Two Interpretations

Suppose a sequence has **exactly `n` bits** and its **unsigned** value is `U`, with `0 ≤ U ≤ 2^n - 1`. Under signed two's complement interpretation:

```text
If U < 2^(n-1):
    S = U
If U >= 2^(n-1):
    S = U - 2^n
```

`S` is the signed integer value. Hence, for 8 bits:

- `0111 1111`: `U = 127`, so `S = 127`.
- `1000 0000`: `U = 128`, so `S = 128 - 256 = -128`.
- `1111 1011`: `U = 251`, so `S = 251 - 256 = -5`.
- `1111 1111`: `U = 255`, so `S = 255 - 256 = -1`.

The highest bit of an 8-bit two's complement value tells whether it is **non-negative** (bit 0) or **negative** (bit 1), but this rule must not be detached from **bit width and data type**.

An equivalent explanation: in two's complement, the highest bit carries weight **`-2^(n-1)`**, while the remaining bits keep positive weights. For example:

```text
1111 1011 (two's complement, 8-bit)
= -128 + 64 + 32 + 16 + 8 + 0 + 2 + 1
= -5
```

Both decoding formulas give the same result. The `S = U - 2^n` formula when the highest bit is 1 is often handiest for checking with decimal arithmetic.

### 6.1. Encoding a Negative Number via "Invert Bits and Add 1"

To encode `-5` in 8-bit two's complement:

```text
 +5:     0000 0101
Invert:  1111 1010
Add 1:
         1111 1011  -> -5
```

Similarly, the code for `-13`:

```text
 +13:    0000 1101
Invert:  1111 0010
+1:      1111 0011  -> -13 (8-bit)
```

This rule operates within **exactly 8-bit width**. When a 9th bit arises after addition, the carry beyond the width is discarded. You can also encode a negative number `x` by computing `x mod 2^n` and writing the non-negative result in `n` bits, provided `x` lies within the allowed signed range.

### 6.2. Decoding Directly from Two's Complement

Example `1010 1101` (8-bit):

1. Read unsigned: `U = 128 + 32 + 8 + 4 + 1 = 173`.
2. The highest bit is 1, so the signed value is `173 - 256 = -83`.

If you already know it is a negative two's complement code, you can invert bits and add 1 to find the **magnitude**:

```text
Original code:  1010 1101
Invert bits:    0101 0010
Add 1:          0101 0011 = 83
Value:          -83
```

Do not confuse **decoding two's complement** with "putting a minus sign in front of an unsigned binary number." The code itself already embeds the value computation convention.

## 7. Value Range Limits by Bit Width

With `n` bits there are exactly `2^n` bit codes. In two's complement, half the codes go to negative numbers and the other half to non-negative numbers:

**`n`-bit signed two's complement range: from `-2^(n-1)` to `2^(n-1) - 1`, inclusive.**

| Width | Unsigned range | Signed two's complement range |
| --- | --- | --- |
| 4 bits | `0 … 15` | `-8 … 7` |
| 8 bits | `0 … 255` | `-128 … 127` |
| 16 bits | `0 … 65.535` | `-32.768 … 32.767` |
| 32 bits | `0 … 4.294.967.295` | `-2.147.483.648 … 2.147.483.647` |
| 64 bits | `0 … 18.446.744.073.709.551.615` | `-9.223.372.036.854.775.808 … 9.223.372.036.854.775.807` |

The dots in the table are **thousands separators** according to Vietnamese number notation, not decimal points.

### 7.1. Why Does the Most Negative Number Have Larger Magnitude Than the Largest Positive Number?

For 8 bits, there are 256 codes:

- 128 codes for numbers `-128` through `-1`.
- 128 codes for numbers `0` through `127`.

Zero occupies one code on the non-negative side, leaving only 127 positive values on the positive side while the negative side has 128 negative values. This is why `-128` is representable while `+128` is not in an 8-bit signed integer.

This leads to an important boundary case: **`abs(-128) = 128` cannot be represented in the same 8-bit signed type**. Likewise, negating `-2^(n-1)` has no valid result inside the same `n`-bit signed range. Overflow policies or widening to a larger type must be considered before taking absolute values.

### 7.2. Choosing Minimum Width

Suppose you need to represent all integers from `-20` to `+20`:

- 5 signed bits: `-16 … 15`, **not enough**.
- 6 signed bits: `-32 … 31`, **enough**.

If storing only non-negative numbers from 0 to 20, 5 unsigned bits (`0 … 31`) suffice. However, programming languages do not necessarily offer 5- or 6-bit built-in types; we normally choose a practical wider type (8, 16, 32, or 64 bits) and enforce business bounds separately.

### 7.3. Representation Limits Differ from Business Limits

A `uint16` variable theoretically holds `0 … 65,535`. Yet if business rules cap classroom capacity at 500, the program must still check `0 ≤ capacity ≤ 500`. Being representable **does not mean valid** in the problem domain.

Conversely, if business rules permit `capacity = 300` while the variable uses an 8-bit unsigned integer, data will exceed representation capacity even though the business domain accepts it. Choose types based on **current ranges, growth potential, and intermediate calculations**.

## 8. Fixed-Width Addition and Overflow

In mathematics, `127 + 1 = 128`. Yet an 8-bit signed two's complement type only represents up to `127`. If addition is performed by an 8-bit adder and **only the low 8 bits are kept**, we get:

```text
  0111 1111   (127)
+ 0000 0001   (1)
------------
  1000 0000   (8-bit pattern)

Signed decode: -128
Mathematical result: 128 (outside [-128, 127])
```

This is **signed integer overflow**. If the system uses a "keep low `n` bits" (*wrapping*) rule, the result decodes to `-128`. However, **not all languages define overflow behavior identically**; never automatically assume an overflowing expression in any program will return the wrapped value.

Similarly, in 8-bit unsigned:

```text
  1111 1111   (255)
+ 0000 0001   (1)
------------
1 0000 0000   (mathematical sum is 256)

Keep low 8 bits -> 0000 0000 -> 0 (modulo 256)
```

### 8.1. Arithmetic Modulo `2^n`

When intentionally using wrapping arithmetic with `n` bits, the resulting code is:

```text
Result code = (mathematical value) mod 2^n
```

Examples:

- 8-bit unsigned: `250 + 10 = 260`, remaining code `260 mod 256 = 4`.
- 8-bit unsigned: `0 - 1 = -1`, remaining code `(-1) mod 256 = 255`.
- 8-bit two's complement: `100 + 60 = 160`, code `160 mod 256 = 160 = 1010 0000₂`, decoded as `-96` if wrapped.
- 8-bit two's complement: `-128 + (-1) = -129`, low 8-bit code corresponds to `127`, if wrapped.

**Never confuse modulo results with exact mathematical results.** In some applications, modulo arithmetic is desired (e.g., cyclic counters, hash algorithms). In account balances, inventory counts, or security checks, unintended wrap-around can cause severe bugs.

### 8.2. Signed Overflow Differs from Outermost Carry-Out

Unsigned addition can produce a **carry-out** bit beyond the width. Signed two's complement addition checks **whether the result stays within the signed range**. The two concepts are not equivalent.

When adding two `n`-bit signed numbers:

- If **both numbers are positive** yet the `n`-bit result is interpreted as negative, signed overflow occurred.
- If **both numbers are negative** yet the result is interpreted as non-negative, signed overflow occurred.
- If the two numbers have **opposite signs**, the mathematical sum stays inside the signed representable range of the same width, so addition cannot cause signed overflow.

For example, `127 + 1` overflows even though the 8-bit addition does not necessarily have a carry-out; whereas `-1 + 1 = 0` generates a bit-level carry-out without signed overflow.

### 8.3. Three Out-of-Range Handling Policies

| Policy | Idea | Example with `127 + 1` on 8-bit signed |
| --- | --- | --- |
| **Checked** | Raise an error or signal that the operation exceeded the range. | Report overflow; do not treat `-128` as a valid sum. |
| **Wrapping** | Keep exact low `n` bits and decode under the chosen type. | Bit result `1000 0000`, read as `-128`. |
| **Saturating** | Clamp the result to the nearest boundary. | `127`. |

**Saturating** differs from "dropping extra bits"; saturation checks the range and picks the boundary. When designing functions, state explicitly which policy is used. The chosen rule may be a property of the type, library, or data standard, not a universal default across all computers.

## 9. Sign Extension, Zero Extension, and Truncation

When converting a value from a narrower type to a wider type, the usual goal is **preserving the arithmetic value**. That requires adding bits appropriately.

### 9.1. Zero Extension

For 8-bit unsigned `1111 1011`, widen to 16 bits by prepending 0s:

```text
8-bit unsigned:   1111 1011           = 251
16-bit unsigned:  0000 0000 1111 1011 = 251
```

### 9.2. Sign Extension

For 8-bit two's complement signed `1111 1011 = -5`, **1** bits must be prepended to preserve the negative value:

```text
8-bit signed:     1111 1011           = -5
16-bit signed:    1111 1111 1111 1011 = -5
```

If 0s were prepended as in the unsigned case, we would get `0000 0000 1111 1011 = 251`, **changing the value**. When extending a two's complement signed number, replicate the highest bit: if the sign bit is 0, prepend 0s; if it is 1, prepend 1s.

### 9.3. Narrowing Width (*Truncation*)

Keeping the low 8 bits of 16-bit unsigned `0000 0001 0010 1100` (value 300) produces `0010 1100` (value 44). The value changed because `300` exceeds the 8-bit unsigned range. Likewise, keeping only the low 8 bits of a wider signed number can produce a negative number unrelated to the original value.

In programs requiring correctness, **check the range before casting to a narrower type**. Never assume a cast preserves value merely from language syntax.

### 9.4. Byte Order (*Endianness*) Is a Separate Issue

A 16-bit integer consists of two bytes. In the 16-bit two's complement representation of `-2`, the bit pattern is `1111 1111 1111 1110`, or hex `0xFFFE`.

| Byte ordering rule | Bytes in transmission/storage order |
| --- | --- |
| **Big-endian** | `FF FE` |
| **Little-endian** | `FE FF` |

**Endianness describes byte order**, whereas two's complement describes reading bits as signed numbers. The two concepts are independent: the same `-2` can be sent in two different byte orders and still decode to `-2` if the receiver uses both conventions properly.

For packets or binary files, the data contract must specify **width, signedness, byte order, and valid bounds**. Missing any factor can cause two systems to interpret data differently.

## 10. Algorithmic Model: Encoding, Decoding, Range Checking

Python's `int` type has arbitrary precision within memory limits, so ordinary Python integer operations **do not automatically wrap at 8/16/32-bit widths**. We can use Python to simulate fixed-width representation rules without relying on language-native overflow behavior.

### 10.1. Range-Checking and Encoding Functions

```python
def check_width(bits: int) -> None:
    if isinstance(bits, bool) or not isinstance(bits, int) or bits < 1:
        raise ValueError("Bit width must be an integer >= 1")


def unsigned_range(bits: int) -> tuple[int, int]:
    check_width(bits)
    return 0, (1 << bits) - 1


def signed_range(bits: int) -> tuple[int, int]:
    check_width(bits)
    return -(1 << (bits - 1)), (1 << (bits - 1)) - 1


def encode_unsigned(value: int, bits: int) -> int:
    low, high = unsigned_range(bits)
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("Value must be an integer")
    if not low <= value <= high:
        raise OverflowError("Value exceeds unsigned range")
    return value


def encode_signed(value: int, bits: int) -> int:
    """Return bit pattern as a non-negative integer from 0 to 2^bits - 1."""
    low, high = signed_range(bits)
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("Value must be an integer")
    if not low <= value <= high:
        raise OverflowError("Value exceeds signed range")
    return value % (1 << bits)


def decode_signed(raw: int, bits: int) -> int:
    """Read an exact-width non-negative bit pattern as two's complement signed."""
    encode_unsigned(raw, bits)  # Verify raw fits in n bits.
    sign_threshold = 1 << (bits - 1)
    return raw if raw < sign_threshold else raw - (1 << bits)
```

Examples:

```python
print(f"{encode_signed(-5, 8):08b}")    # 11111011
print(decode_signed(0b11111011, 8))    # -5
print(decode_signed(0x80, 8))          # -128
print(unsigned_range(8))              # (0, 255)
print(signed_range(8))                # (-128, 127)

assert encode_signed(-128, 8) == 0x80
assert encode_signed(127, 8) == 0x7F
assert decode_signed(0xFF, 8) == -1
assert decode_signed(0xFF, 16) == 255  # 0000 0000 1111 1111

try:
    encode_signed(128, 8)
except OverflowError:
    print("128 is outside the 8-bit signed range")
```

`encode_signed` returns the **bit code** as a non-negative Python integer. This does not mean the negative number became positive: the value `251` merely represents the bit string `1111 1011`, which is read back as `-5` when calling `decode_signed` with `bits=8`.

### 10.2. Distinguishing Checked Addition from Wrapping Addition

```python
def add_signed_checked(a: int, b: int, bits: int) -> int:
    low, high = signed_range(bits)
    if any(isinstance(x, bool) or not isinstance(x, int) for x in (a, b)):
        raise TypeError("Operands must be integers")
    if not (low <= a <= high and low <= b <= high):
        raise OverflowError("Operand out of range")
    result = a + b
    if not low <= result <= high:
        raise OverflowError("Sum exceeds signed range")
    return result


def add_signed_wrapping(a: int, b: int, bits: int) -> int:
    encode_signed(a, bits)
    encode_signed(b, bits)
    raw = (a + b) % (1 << bits)
    return decode_signed(raw, bits)


assert add_signed_checked(100, 20, 8) == 120
assert add_signed_wrapping(127, 1, 8) == -128
assert add_signed_wrapping(-128, -1, 8) == 127

try:
    add_signed_checked(127, 1, 8)
except OverflowError:
    print("8-bit signed addition overflowed")
```

From these examples, we can verify the exact relationship between **mathematical value**, **representation range**, and **out-of-range policy**. Simulation code helps build intuition; in real systems, always read the rules of the language and data types in use.

### 10.3. Converting Between Bytes and Integers

Python provides APIs that explicitly specify signedness and byte order:

```python
payload = (-2).to_bytes(2, byteorder="big", signed=True)
assert payload.hex() == "fffe"

value = int.from_bytes(payload, byteorder="big", signed=True)
assert value == -2

unsigned_value = int.from_bytes(payload, byteorder="big", signed=False)
assert unsigned_value == 65534

little_endian_payload = (-2).to_bytes(2, byteorder="little", signed=True)
assert little_endian_payload.hex() == "feff"
```

Attempting to encode `128` into one signed byte via `(128).to_bytes(1, "big", signed=True)` raises `OverflowError` because the allowed range stops at `127`. Enforcing range checks right at data boundaries helps catch bugs early.

## 11. Moving from Bit Knowledge to Programming Languages

A machine-level rule is not necessarily the rule of every integer type in source code. Points to distinguish:

| Environment / type | What to note |
| --- | --- |
| **Python `int`** | Arbitrary precision; does not automatically overflow at 8, 32, or 64 bits in normal addition. |
| **Java `int`** | 32-bit signed type; standard `int` addition wraps in two's complement unless using overflow-checking APIs like `Math.addExact`. |
| **C/C++ unsigned** | Unsigned arithmetic follows modulo rules according to type width. |
| **C/C++ signed** | Signed integer overflow in standard arithmetic is **undefined behavior**; never rely on wrapping results. |
| **JavaScript `Number`** | Uses binary floating-point; represents every integer accurately only in `-(2^53 - 1)` to `2^53 - 1`; for larger integers consider `BigInt`. |
| **Database integer types** | Value ranges, cast conditions, and out-of-range errors depend on the DBMS, column type, and configuration; consult the target system's docs. |

To see the difference, `255 + 1` can evaluate to **256** in a sufficiently wide type, **0** in wrapping 8-bit unsigned arithmetic, or **be rejected** when using an overflow-checking API. Thus, "what does addition return?" has no definitive answer without type and execution-rule context.

Another note: **bit shifting** and **negative integer division** can also differ by language, type, and operator. For instance, Python uses `-5 // 2 == -3` (floor division), whereas some languages truncate integer division toward 0 (giving `-2`). Never equate these operations or assume behavior mechanically from bit encoding alone.

## 12. Real-World Scenarios: Counter Limits and Network Data

### 12.1. Wrong Type Chosen for a Quantity Counter

A system tracks devices in stock using an 8-bit unsigned integer. Current stock is `250`; a shipment arrives with `10` devices.

Mathematically: `250 + 10 = 260`. If the program lets 8-bit addition wrap: `260 mod 256 = 4`. The inventory report shows "4 devices" even though 260 exist. The 8-bit type **does not fit the business domain**, even though it worked smoothly before stock exceeded 255.

Remediation:

1. Determine the maximum business level, including intermediate additions/subtractions.
2. Choose a sufficiently wide type and business bound rules.
3. Check for overflow or use checked arithmetic before writing.
4. Write tests around boundaries: `254`, `255`, `256`, and additions crossing the boundary.

### 12.2. A Length Field in a Network Packet

Suppose a protocol specifies **2 unsigned big-endian bytes** for message length. Bytes `FF FF` mean `65,535` bytes. If the receiver decodes it as a **16-bit two's complement signed integer**, the same code becomes `-1`. This can cause falsely rejected messages, miscalculated lengths, or broken size checks.

A binary field specification should explicitly state:

```text
Field name: payload_length
Size: 16 bits (2 bytes)
Signedness: unsigned
Byte order: big-endian
Representable range: 0 .. 65535
Valid protocol range: 0 .. 4096
Unit: byte
Error rule: reject values outside 0 .. 4096
```

The range `0..4096` is an **example rule** of a hypothetical protocol, distinct from the representation range `0..65535`. Even when 65,535 is decoded accurately, the receiver must reject it if business rules allow at most 4,096. This illustrates the link between bit representation and **input specification/validation**.

### 12.3. Persistent Storage and Schema Upgrades

A `count` field may start out as 16-bit and require larger values a few years later. Moving to 32 or 64 bits is not just changing a type in one function: it may require updating data schemas, legacy file readers, network protocols, and dependent calculations. If the data is signed, conversions must use **sign extension**, not blindly prepending zeros.

For IDs, timestamps, file sizes, transaction totals, and counters, bit width is part of the **system contract**. Therefore, from initial design, anticipate data lifespan and growth.

## 13. Decision Flowchart for Integer Types

```mermaid
flowchart TD
    A["Have an integer value to store or transmit"] --> B{"Can it be negative?"}
    B -->|No| C["Consider unsigned type"]
    B -->|Yes| D["Consider signed type"]
    C --> E["Determine min/max values"]
    D --> E
    E --> F["Choose n large enough to hold the range"]
    F --> G["Check intermediate operations and overflow"]
    G --> H{"Transmit/store as bytes?"}
    H -->|Yes| I["Fix width, signedness, endianness"]
    H -->|No| J["Keep explicit type contract in code"]
    I --> K["Test boundary values"]
    J --> K
```

This diagram is a thinking method, not a claim that every language supplies both signed and unsigned types at every bit width. Good design considers the actual available types, runtime specifications, and data safety goals.

## 14. Common Thinking Traps

| Misleading Statement | Why It Is Wrong or Incomplete | Accurate Understanding |
| --- | --- | --- |
| "Leftmost bit 1 always means negative." | True only in certain signed interpretations like two's complement; false for unsigned. | Must know bit width, encoding, and data type. |
| "8 bits can represent -255 to +255." | 8 bits have only 256 combinations, while that range has 511 values. | 8-bit two's complement: `-128..127`; 8-bit unsigned: `0..255`. |
| "Negative numbers are stored with a minus character before the bits." | Machines use bit codes by convention; there is no "minus character" in fixed two's complement integers. | Decode per two's complement, e.g., `1111 1111` is `-1` in 8 bits. |
| "Prepending 0s always preserves value." | Zero-extending a negative signed number changes its value. | Use sign extension to preserve signed numbers. |
| "Signed overflow just means checking carry-out." | Carry-out is a different signal from signed range overflow. | Use signed overflow conditions or range checks. |
| "Casting to a smaller type only saves memory." | Can drop high bits and alter the value. | Validate range before narrowing. |
| "Python addition doesn't overflow so external programs won't either." | Languages and numeric types have different rules. | Check limits at every boundary: API, driver, DB, file, protocol. |
| "Any number storable in the type is valid." | Representable range is wider than business range. | Enforce business constraints independently of storage capacity. |

## 15. Worked Practice Exercises

### Exercise 1 — One Code, Two Values

**Problem:** Decode `1100 1000` as 8-bit unsigned and 8-bit signed two's complement.

**Solution:** unsigned value is `128 + 64 + 8 = 200`. Highest bit is 1, so signed value is `200 - 256 = -56`. Same bit code, different interpretation.

### Exercise 2 — Representing `-13` and `+13`

**Problem:** Write the 8-bit two's complement bit patterns for `+13` and `-13`.

**Solution:**

```text
 +13 = 0000 1101
 Invert 1111 0010, add 1 -> 1111 0011 = -13
```

Check: `1111 0011₂` has unsigned value `243`, and `243 - 256 = -13`.

### Exercise 3 — Minimum Bit Count

**Problem:** Need to represent all integers from `-40` to `+40` in two's complement. What is the minimum number of bits?

**Solution:** 6 signed bits give `-32..31`, not enough. 7 signed bits give `-64..63`, enough. **Answer: 7 bits**, in terms of theoretical minimum bit count; built-in language integer types may be wider.

### Exercise 4 — Signed and Unsigned Overflow

**Problem:** Consider two 8-bit additions: `200 + 100` (unsigned) and `100 + 60` (signed two's complement). Compute the mathematical results and the wrapping results if only 8 bits are kept.

**Solution:** `200 + 100 = 300`; `300 mod 256 = 44`. For the second, `100 + 60 = 160` exceeds `127`, 8-bit pattern is `1010 0000`, decoded as signed gives `160 - 256 = -96`. Both exceed their respective type's range, under different interpretations.

### Exercise 5 — Sign Extension

**Problem:** Code `1111 1011` is an 8-bit signed two's complement number. Extend it to 16 bits preserving value, and state what happens if zero extension is mistakenly used.

**Solution:**

```text
Sign extension: 1111 1111 1111 1011 = -5 (signed 16-bit)
Zero extension: 0000 0000 1111 1011 = 251 (signed 16-bit)
```

The first 16-bit code preserves `-5`; the second represents `251`.

### Exercise 6 — Distinguishing "Representable" from "Valid"

**Problem:** An API uses a 16-bit unsigned field `quantity` but only accepts quantities from 1 to 1,000. Classify `0`, `500`, `1000`, `1001`, `65535`, and `65536`.

**Reference answer:**

| Value | Representable in unsigned 16-bit? | Valid per API? |
| --- | --- | --- |
| `0` | Yes | No |
| `500` | Yes | Yes |
| `1000` | Yes | Yes |
| `1001` | Yes | No |
| `65535` | Yes | No |
| `65536` | No | No |

Programmers must validate **both layers** when data comes from untrusted sources: decode safely per width/type and enforce business constraints.

## 16. Quick Reference and Self-Check

### Formulas to Remember

| Case | Formula |
| --- | --- |
| Number of codes in `n` bits | `2^n` |
| `n`-bit unsigned | `0 … 2^n - 1` |
| `n`-bit signed two's complement | `-2^(n-1) … 2^(n-1) - 1` |
| `n`-bit code of integer `x` with wrapping | `x mod 2^n` |
| Signed decode from unsigned pattern `U` | `U` if `U < 2^(n-1)`; otherwise `U - 2^n` |
| Signed two's complement extension | Replicate highest bit to preserve value |
| Unsigned extension | Prepend 0 bits on the left |

Before working with a fixed integer type, ask yourself:

1. Is this a **mathematical value**, a **bit pattern**, or a **decoded number**?
2. How many bits wide is it, is it signed or unsigned, and does it use two's complement or another convention?
3. What is the **representable** range, and what is the **business-valid** range?
4. Can intermediate operations exceed the range; if so, should the program **raise an error, saturate, or wrap**?
5. When reading/writing bytes, do sender and receiver agree on **byte order, signedness, and width**?
6. When changing width, am I **preserving value**, or merely keeping the low bits?

## 17. Conclusion

Mathematical integers are unbounded, yet with `n` bits a computer has only `2^n` code patterns. How those codes are allocated determines the value range: unsigned numbers use all codes for `0..2^n-1`, while signed two's complement uses `-2^(n-1)..2^(n-1)-1`. **The same bit sequence can carry different values if width or interpretation changes.**

Understanding two's complement explains negative numbers, asymmetric bounds, modulo arithmetic, overflow, sign extension, and data loss during narrowing. In practical programming, add one more layer of thinking: **how does the language handle overflow, by what conventions is data stored and transmitted, and are business bounds stricter than type bounds?** That is how knowledge of information representation translates into verifiable, safer engineering decisions.
