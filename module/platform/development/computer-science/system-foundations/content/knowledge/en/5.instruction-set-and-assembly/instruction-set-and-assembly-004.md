# Arithmetic, Logic, Comparison, and Type-Conversion Instructions

A CPU executes programs through instructions that manipulate bits: addition, subtraction, multiplication, division, AND, OR, XOR, bit shifts, comparisons, and data representation conversions. These instructions form the foundation of expressions in programming languages, address calculations, branching conditions, bit manipulation, and conversions between types.

This lesson belongs to the **Instruction Sets and Assembly** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. Its contents connect binary representation, registers, the ALU, the instruction set, and how a compiler turns expressions into machine instructions. By understanding bit-level operations, you can read assembly, detect overflow bugs, distinguish signed from unsigned comparisons, and explain why the same bit sequence can carry different meanings depending on the data type.

After this lesson, you will be able to:

- Identify common groups of arithmetic and logic instructions.
- Explain how integer operations work on fixed bit widths.
- Distinguish carry/borrow from signed overflow.
- Use AND, OR, XOR, and shifts to manipulate bits and create masks.
- Distinguish signed and unsigned comparisons, along with common status flags.
- Explain sign extension, zero extension, truncation, and integer/floating-point conversions.
- Read RISC-V and x86 examples while recognizing differences between ISAs.

## 1. Operands, Bit Width, and the ALU

A machine instruction has an opcode and information about its operands. An arithmetic instruction can obtain data from registers, immediate constants, or memory depending on the ISA. Many RISC architectures use a load/store model: arithmetic instructions operate on registers, while dedicated load/store instructions access memory.

Generic notation example:

```text
ADD R3, R1, R2     ; R3 = R1 + R2
SUB R4, R3, #5     ; R4 = R3 - 5
AND R5, R1, R2     ; R5 = R1 AND R2 bitwise
```

Register names, operand order, immediate notation, and comment syntax depend on the assembler. The example above uses pseudocode syntax to explain the idea, not a specific ISA.

### 1.1. Operand width determines interpretation

An 8-bit register can hold only 256 bit patterns; a 32-bit register holds 2^32 patterns. The same bit pattern can be interpreted as an unsigned number, a two's complement signed number, a character, or a bitmask.

| Width | Number of Bit Patterns | Unsigned Range | Two's Complement Signed Range |
| ---: | ---: | ---: | ---: |
| 8 bit | 256 | 0 to 255 | -128 to 127 |
| 16 bit | 65,536 | 0 to 65,535 | -32,768 to 32,767 |
| 32 bit | 2^32 | 0 to 2^32 - 1 | -2^31 to 2^31 - 1 |
| 64 bit | 2^64 | 0 to 2^64 - 1 | -2^63 to 2^63 - 1 |

The ALU performs operations on bits at the width specified by the instruction and architecture. Hardware does not inherently know whether a bit pattern is negative or positive; the interpretation depends on the opcode, status flags, and the data type used by the program.

### 1.2. Same addition, different data types

With 8 bits:

```text
  1111 1111
+ 0000 0001
-----------
1 0000 0000
```

If only the low 8 bits are kept, the result is `0000 0000`; the ninth bit is dropped from the 8-bit result. If the operands are interpreted as unsigned, the calculation 255 + 1 exceeds the range 0..255. If interpreted as two's complement signed, the input pattern `1111 1111` is -1, so the calculation is -1 + 1 = 0 and the 8-bit result is completely valid.

This shows that width and interpretation must be considered together, rather than looking solely at the result bits.

## 2. Arithmetic Instructions

Arithmetic instructions perform integer or floating-point calculations. Common groups include addition, subtraction, multiplication, division, increment/decrement, add with carry, and immediate variants.

### 2.1. Addition and subtraction

Basic instructions:

| Generic Instruction | Meaning |
| --- | --- |
| `ADD Rd, Rs1, Rs2` | Rd receives Rs1 + Rs2 |
| `ADDI Rd, Rs1, imm` | Rd receives Rs1 + immediate constant |
| `SUB Rd, Rs1, Rs2` | Rd receives Rs1 - Rs2 |
| `INC Rd` | Increments Rd by 1 on ISAs with a dedicated instruction |
| `DEC Rd` | Decrements Rd by 1 on ISAs with a dedicated instruction |

Some ISAs do not have INC/DEC or do not use them in all cases; the compiler can use ADD/SUB with an immediate. You must consult the specific instruction set to know whether an instruction updates flags.

Example:

```text
R1 = 20
R2 = 7
ADD R3, R1, R2     ; R3 = 27
SUB R4, R1, R2     ; R4 = 13
```

### 2.2. Multi-word addition/subtraction with carry or borrow

When an integer is wider than a register, a program can split the number into multiple words. An *add with carry* instruction uses the carry flag from the previous addition to add into the next higher word. A subtract with borrow instruction similarly uses borrow state.

Example of adding two 16-bit numbers using two 8-bit words:

```text
A = 0x01FF
B = 0x0002

Low word:  0xFF + 0x02 = 0x01, carry = 1
High word: 0x01 + 0x00 + carry = 0x02

Result: 0x0201
```

Some ISAs provide instructions like ADC (add with carry) and SBB (subtract with borrow). The exact definition of the carry/borrow flag differs across some architectures, especially for subtraction; consult the ISA documentation rather than guessing from the flag name alone.

### 2.3. Multiplication

Multiplying two n-bit numbers can produce a result up to 2n bits wide. An ISA may provide:

- An instruction returning the low half of the product.
- An instruction returning the high half of the product.
- Separate signed and unsigned multiply instructions.
- Immediate multiply instructions or multiply instructions with implicit operands.

If only the low half is kept, the result is truncated to the destination width. That can be exact modulo unsigned arithmetic, or it can lose information if the program needs the full product.

Example:

```text
12 × 10 = 120
0xFF × 0x02 = 0x01FE  ; full product of two 8-bit unsigned values
```

In the second example, 0xFE is the low 8 bits and 0x01 is the high 8 bits.

### 2.4. Division and remainder

Division instructions typically have signed/unsigned variants:

| Operation | Meaning |
| --- | --- |
| RISC-V `div` / `divu` | `div` is signed division; `divu` is unsigned division (M extension) |
| x86 `idiv` / `div` | `idiv` is signed division; `div` is unsigned division |
| RISC-V `rem` / `remu` | Signed / unsigned remainder (M extension) |

Unsigned example: 17 divided by 5 gives quotient 3, remainder 2. With negative numbers, quotient rounding and remainder sign rules must be determined per the ISA or language. In modern C, integer division truncates the fractional part toward zero; the remainder satisfies `a == (a / b) * b + a % b` when division is valid.

Division by zero is not a valid operation in C; program-level behavior is undefined behavior. At the ISA level, the instruction may raise an exception, trap, or produce an architecturally defined result. The case of dividing the smallest signed integer by -1 also needs attention because the quotient cannot be represented in the same width.

### 2.5. Example on RISC-V

Base RISC-V is a load/store architecture. Basic integer operations reside in RV32I/RV64I; integer multiply/divide instructions reside in the M extension.

```asm
addi t0, zero, 20    # t0 = 20
addi t1, zero, 7     # t1 = 7
add  t2, t0, t1      # t2 = 27
sub  t3, t0, t1      # t3 = 13

# When M extension is present:
mul  t4, t0, t1      # low half of product
div  t5, t0, t1      # signed division
divu t6, t0, t1      # unsigned division
rem  a0, t0, t1      # signed remainder
remu a1, t0, t1      # unsigned remainder
```

The example above uses GNU assembler syntax for RISC-V. If the target only supports RV32I/RV64I without the M extension, the multiply/divide instructions in the example will be invalid.

## 3. Carry, Borrow, and Signed Overflow

Fixed-width integer operations can produce a mathematical result outside the representable range. The CPU may write the low part of the result to a register and update status flags so software knows what occurred.

### 3.1. Carry and borrow

For unsigned addition, **carry** indicates that a carry bit propagated past the most significant bit. 8-bit example:

```text
  255 = 1111 1111
+   1 = 0000 0001
-----------------
  256 = 1 0000 0000

8-bit result = 0000 0000
Carry out    = 1
```

For unsigned subtraction, a **borrow** may be needed when the minuend is smaller than the subtrahend. Some architectures represent this state via the carry flag according to their own convention; for example, x86 sets CF when subtraction requires a borrow.

### 3.2. Signed overflow

For two's complement signed numbers, **overflow** occurs when the mathematical result lies outside the signed range of the width being used.

8-bit example:

```text
  127 = 0111 1111
+   1 = 0000 0001
-----------------
 -128 = 1000 0000  (bit pattern after keeping 8 bits)
```

The true mathematical result is 128, but 128 is not in the range -128..127. The resulting bit pattern is interpreted as -128, so the signed overflow flag is set on architectures that have this flag.

Carry and signed overflow are two different concepts:

| 8-bit Calculation | Carry out | Signed overflow |
| --- | --- | --- |
| 255 + 1 (unsigned) | Yes | No, if the two patterns are interpreted as -1 + 1 |
| 127 + 1 (signed) | No | Yes |
| 1 + 1 | No | No |

You cannot use the carry flag in place of the overflow flag or vice versa. A calculation can set one flag, both flags, or neither flag.

### 3.3. Common status flags

On architectures with status flags, some common flags are:

| Flag | General Meaning |
| --- | --- |
| ZF (Zero) | Result equals 0 |
| CF (Carry) | Carry in addition or carry/borrow state per ISA convention |
| OF (Overflow) | Overflow under signed number interpretation |
| SF (Sign) | Copies the sign bit of the result |
| PF (Parity) | Even/odd count of 1 bits in part of the result on some ISAs |

Not every ISA has a flags register. x86 uses EFLAGS/RFLAGS; RISC-V does not have such a general-purpose arithmetic flags register. RISC-V typically writes a 0/1 comparison result into a register or uses direct branches.

### 3.4. Software handling of overflow

Depending on requirements, a program can:

- Check flags or use conditional instructions to detect overflow.
- Use a wider numeric type if needed to hold the result.
- Use unsigned modulo arithmetic when wraparound is the intended behavior.
- Check bounds before performing the operation.
- Use a big-integer library when precision beyond machine width is needed.

In C, **unsigned** integer overflow is defined modulo 2^N. By contrast, **signed** integer overflow is undefined behavior under the C standard; the compiler can optimize under the assumption that a program never produces signed overflow. One should not rely on the fact that a particular CPU normally retains the low bits to conclude that a C program has valid wraparound results.

## 4. Logic and Bit-Manipulation Instructions

Logic instructions operate independently on each bit of the operands. They are commonly used to set, clear, toggle, or test bits in flags, control registers, bitmaps, access permissions, and packed data fields.

### 4.1. AND, OR, XOR, and NOT

Truth table for each bit pair:

| A | B | A AND B | A OR B | A XOR B |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

- **AND:** result is 1 when both bits are 1.
- **OR:** result is 1 when at least one bit is 1.
- **XOR:** result is 1 when the two bits differ.
- **NOT:** flips each bit from 0 to 1 and 1 to 0 across the operand width.

8-bit example:

```text
A = 1100 1010
B = 1010 0110

A AND B = 1000 0010
A OR  B = 1110 1110
A XOR B = 0110 1100
NOT A  = 0011 0101
```

NOT depends on width. If only 8 bits are considered, NOT of 1100 1010 is 0011 0101; if the operation is performed on 32 bits after integer promotion, the result is 32 bits wide and requires masking if you only want to keep the low 8 bits.

### 4.2. Using masks to set, clear, and toggle bits

Suppose a configuration byte has the following flags:

```text
bit 0: enabled
bit 1: verbose
bit 2: encrypted
bit 3: reserved
```

Common operations:

| Goal | Expression | Meaning |
| --- | --- | --- |
| Set bit k | `x = x OR (1 << k)` | Bit k becomes 1, other bits remain unchanged |
| Clear bit k | `x = x AND NOT (1 << k)` | Bit k becomes 0 |
| Toggle bit k | `x = x XOR (1 << k)` | 0 becomes 1, 1 becomes 0 |
| Test bit k | `(x AND (1 << k)) != 0` | Checks whether bit k equals 1 |

Example:

```c
uint32_t flags = 0;
const uint32_t ENCRYPTED = 1u << 2;
const uint32_t VERBOSE   = 1u << 1;

flags |= ENCRYPTED;        // set bit 2
flags &= ~VERBOSE;         // clear bit 1
if ((flags & ENCRYPTED) != 0) {
    /* encryption mode is enabled */
}
```

In C, use fixed-width unsigned types for bit manipulation and check the bit width of the type before shifting. The expression `1u << k` is valid only when k is within the shift range of the integer-promoted type.

### 4.3. Extracting and updating bit fields

Suppose a byte has a 3-bit field starting at bit 4. To extract it:

```text
field = (value >> 4) AND 0b111
```

To update the field without altering other bits:

```text
mask  = 0b111 << 4
value = (value AND NOT mask) OR ((new_field AND 0b111) << 4)
```

The mask restricts `new_field` to 3 bits before shifting. This technique often appears when reading/writing device registers, parsing protocol headers, or packing data.

### 4.4. Logic instructions on RISC-V

```asm
and  t0, t1, t2
or   t3, t1, t2
xor  t4, t1, t2
andi t5, t1, 15
ori  t6, t1, 8
xori a0, t1, 1
```

These instructions perform bitwise operations on registers; immediate variants use a constant encoded in the instruction according to the ISA's bit width and sign-extension rules.

## 5. Bit Shifts and Rotates

Bit shifts move bits left or right. Bits shifted out are discarded; vacated positions are filled according to the shift type.

### 5.1. Logical shift left/right

- **Logical shift left (SLL/SHL):** shifts left, filling 0s into the low bits.
- **Logical shift right (SRL/SHR):** shifts right, filling 0s into the high bits.

8-bit example:

```text
0010 1101 << 2 = 1011 0100
1010 1101 >> 2 = 0010 1011   (logical right)
```

A 1-bit left shift is equivalent to multiplying by 2 in unsigned arithmetic if no high bits are lost and the width is not exceeded. A logical right shift on an unsigned number is equivalent to integer division by a power of 2, rounded down.

### 5.2. Arithmetic shift right

**Arithmetic shift right (SRA/SAR)** preserves the sign bit by copying the most significant bit into the vacated positions. It is typically used to right-shift two's complement signed numbers:

```text
8-bit -44 = 1101 0100
Arithmetic shift right 2:
             1111 0101
```

The result is -11 under 8-bit two's complement interpretation in this example. A logical right shift on the same bit pattern would fill 0s and yield a different result.

### 5.3. Shifts are not always equivalent to multiplication/division

Left shifting can discard high bits; when that happens, the result no longer equals mathematical multiplication in a wider domain. Right shifting negative numbers can have different rules across languages and ISAs. In C, right shifting a negative number under C17 is implementation-defined; the specific behavior depends on the language standard and target compiler. A negative shift count or one greater than or equal to the width of the integer-promoted operand results in undefined behavior in C.

### 5.4. Rotate

Some ISAs provide **rotate** operations: bits shifted out at one end wrap around to the other end instead of being discarded. Rotate is useful in cryptography, checksums, and low-level bit manipulation. Rotate differs from shift because it does not introduce new 0 bits; not every ISA has dedicated rotate instructions.

## 6. Comparison Instructions

Comparison instructions determine the relationship between two operands: equal, not equal, less than, greater than, or inclusive relations. The result is typically used to branch, set a boolean register, or select data.

### 6.1. Compare as subtraction without saving the result

On x86, `CMP A, B` updates flags as if computing A - B without writing the subtraction result into an operand. Conditional jump instructions read those flags:

```asm
cmp eax, ebx
je  equal_label
jl  signed_less
jb  unsigned_below
```

`JE` tests equality (ZF = 1). `JL` tests signed less-than (based on SF and OF). `JB` tests unsigned less-than (based on CF). These conditions differ because the same bit pattern can be interpreted as signed or unsigned.

### 6.2. Signed and unsigned comparison

With 8 bits:

```text
1111 1111 = 255 if unsigned
1111 1111 = -1  if signed
0000 0001 = 1
```

Therefore:

- Unsigned: 255 > 1.
- Signed: -1 < 1.

If a signed branch instruction is mistakenly used instead of an unsigned one, the program can branch incorrectly even though the input bits are unchanged.

| Meaning | x86 Example | Notes |
| --- | --- | --- |
| Equal | `JE` / `JZ` | ZF = 1 |
| Not equal | `JNE` / `JNZ` | ZF = 0 |
| Signed less than | `JL` | SF differs from OF |
| Signed greater than or equal | `JGE` | SF equals OF |
| Unsigned less than | `JB` / `JC` | CF = 1 |
| Unsigned greater than or equal | `JAE` / `JNC` | CF = 0 |

### 6.3. Comparison on RISC-V

RISC-V does not rely on a general flags register for comparison results. The `slt` (set less than) and `sltu` instructions write 1 or 0 into a destination register:

```asm
slt  t0, t1, t2     # t0 = 1 if t1 < t2 (signed)
sltu t3, t1, t2     # t3 = 1 if t1 < t2 (unsigned)
beq  t0, zero, not_less
bne  t0, zero, is_less
```

RISC-V also has direct branches such as `beq`, `bne`, `blt`, `bge`, `bltu`, `bgeu`. The `blt/bge` variants perform signed comparison; `bltu/bgeu` perform unsigned comparison.

### 6.4. Floating-point comparison

Floating-point comparisons include the NaN (Not a Number) case. Under IEEE 754, ordered comparisons like <, <=, >, >= with NaN generally evaluate to false; != evaluates to true. A comparison can have an unordered state. Therefore, integer comparison rules cannot be applied directly to floating-point numbers.

## 7. Type Conversion and Width Conversion

A type conversion changes how a value is interpreted or represented. At the machine level, this may simply mean reusing the same bits differently, extending the width, truncating bits, or converting between integer and floating-point formats.

### 7.1. Sign extension

When widening a signed two's complement number, the CPU copies the sign bit into the new upper bits to preserve the value:

```text
8-bit:  1111 0100  = -12
16-bit: 1111 1111 1111 0100 = -12
```

This is **sign extension**. It is commonly used when loading a signed byte/halfword into a wider register or when widening a signed immediate.

### 7.2. Zero extension

For unsigned numbers, widening fills 0s into the upper bits:

```text
8-bit:  1111 0100 = 244 unsigned
16-bit: 0000 0000 1111 0100 = 244
```

This is **zero extension**. Choosing sign extension or zero extension depends on the source operand type and instruction semantics.

### 7.3. Narrowing and truncation

When converting from a wider type to a narrower type, upper bits may be discarded:

```text
16-bit: 0000 0001 0010 1101 = 301
8-bit:                 0010 1101 = 45
```

The result keeps the low 8 bits, which is 45. Truncating bits can change the value substantially. Some ISAs provide instructions to read a byte/halfword or write a sub-register; some operations are performed using a mask instruction.

### 7.4. Converting between signed and unsigned

Converting signed to unsigned of the same width typically preserves the bit pattern while changing interpretation. For example, 8-bit `1111 1111` is -1 signed and 255 unsigned.

When changing width, extension rules must be specified:

| Source | Destination | Common Method |
| --- | --- | --- |
| Signed 8-bit | Signed 32-bit | Sign extension |
| Unsigned 8-bit | Unsigned 32-bit | Zero extension |
| Signed 8-bit | Unsigned 32-bit | Value conversion modulo 2^32 in C |
| 32-bit | 8-bit | Narrowing, keeping/truncating per ISA or language rules |

Specifically in C, when converting an integer to an N-bit unsigned type, the value is converted modulo 2^N. When converting to a signed type whose value is not representable, the rule depends on the C standard and implementation; you should not assume all compilers wrap identically.

### 7.5. Converting integer to floating-point

Converting an integer to a float must encode the value into a floating-point format (such as IEEE 754 binary32/binary64). Large integers may not be represented exactly because floats have a finite number of significand bits.

For example, binary32 has 24 bits of significand precision (including the implicit bit for normalized numbers), so all consecutive integers can be represented exactly only up to 2^24; larger integers may be rounded.

### 7.6. Converting floating-point to integer

Converting float to integer requires handling the fractional part and values outside the destination range. Many common conversion instructions truncate the fractional part toward zero, though some instructions or environments may use other rounding modes.

Example:

```text
int( 3.9) -> 3
int(-3.9) -> -3
```

If the value is NaN, infinity, or exceeds the destination integer range, the result depends on the language, ISA, and conversion rules; some instructions may raise an invalid exception or produce a designated sentinel value. Programs should check value bounds before converting if inputs are not guaranteed.

### 7.7. Type conversion examples in RISC-V and x86

On RISC-V, load instructions have signed/unsigned variants:

```asm
lb  t0, 0(a0)     # load signed byte, sign-extend
lbu t1, 0(a0)     # load unsigned byte, zero-extend
lh  t2, 0(a0)     # load signed halfword
lhu t3, 0(a0)     # load unsigned halfword
```

On x86, instructions like `MOVSX` and `MOVZX` perform signed/unsigned extension; instruction families like `CVT...` convert between integer and floating-point:

```asm
movsx eax, byte ptr [rdi]   ; sign-extend byte to 32 bits
movzx ecx, byte ptr [rdi]   ; zero-extend byte to 32 bits
cvtsi2ss xmm0, eax          ; signed integer -> scalar float
cvttss2si edx, xmm0         ; float -> integer, truncate toward zero
```

Syntax and valid conditions depend on mode, operand size, and assembler. The instruction names are concrete examples to connect concepts; not all CPUs support the same instruction families.

## 8. C Language and Machine-Level Operations

A compiler maps C expressions onto ISA instructions, yet C language semantics may differ from observed hardware behavior. You must distinguish what the language guarantees from what a specific CPU typically does.

### 8.1. Integer promotions and usual arithmetic conversions

In C, narrow integer types such as char and short are usually promoted to int or unsigned int before many operations. Next, **usual arithmetic conversions** determine a common type for two operands.

Example:

```c
unsigned int u = 1;
int s = -2;

if (s < u) {
    /* may not run: s is converted to unsigned */
}
```

In this example, the comparison uses the common unsigned type under the usual arithmetic conversion rules, so s is converted to a large unsigned value. The result can be counterintuitive if you only read the signs of the source variables.

### 8.2. Bitwise operations should use unsigned types

Performing bit manipulations on unsigned types avoids many issues related to signed bit shifts and sign representations. Example:

```c
#include <stdint.h>

uint32_t set_bit(uint32_t value, unsigned bit) {
    if (bit >= 32) {
        return value;
    }
    return value | (UINT32_C(1) << bit);
}
```

The function checks `bit` before shifting, avoiding a shift count equal to or exceeding the type's width. With untrusted data, you must clearly decide the behavior when the bit index is out of range: return an error, keep unchanged, or report a separate status.

### 8.3. Comparisons and casts must be intentional

When mixing signed and unsigned, check the type after integer promotion. When converting float to integer, check for finite values and destination range. When adding signed integers, ensure the result stays in range or use a wider type/unsigned type as appropriate.

Compilers can optimize aggressively based on language rules. If a program relies on signed overflow, negative shifts, or out-of-range casts left undefined by the standard, optimized results may differ from what is observed in a debug build.

## 9. Combined Example: Checking Flags and Branching

Suppose a status register contains the bits:

```text
bit 0: READY
bit 1: ERROR
bit 2: BUSY
```

Pseudocode logic:

```text
if (READY is set) and (ERROR is clear):
    process()
else:
    wait_or_report()
```

Can be tested using masks:

```text
READY_MASK = 0000 0001
ERROR_MASK = 0000 0010

ready = (status AND READY_MASK) != 0
error = (status AND ERROR_MASK) != 0
```

If the ISA has test/compare and branch instructions, the compiler may emit ANDI/BEQ/BNE or TEST/Jcc depending on the architecture. You must inspect the actual assembly to know whether the compiler keeps intermediate results in registers or uses flags.

## 10. Performance and Considerations When Reading Assembly

Arithmetic, logic, and comparison instructions generally have low latency, but performance depends on microarchitecture:

- Simple integer addition can have low latency and high throughput.
- Multiplication/division can have varying latencies; division is usually more expensive than addition/subtraction.
- Data dependencies between instructions can force the pipeline to stall or use forwarding.
- Comparisons combined with branches can incur branch misprediction penalties.
- Conversion instructions between integer and floating-point may go through separate execution units.
- Accessing memory to fetch operands can take longer than register operations, especially on a cache miss.

When reading assembly, identify:

1. Operand width and destination register.
2. Whether operands are interpreted as signed or unsigned.
3. Whether the instruction updates flags or a status register.
4. Whether the full result is kept or truncated to the width.
5. Whether any sign/zero extension or conversion occurs.
6. How subsequent instructions use the result or flags.

You should not conclude that an instruction always takes one cycle from its opcode name alone. Consult the target CPU documentation and measure on real workloads if performance optimization is the goal.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Carry and signed overflow are the same thing." | Carry relates to carry/borrow of unsigned arithmetic; overflow reflects a signed result exceeding the representable range. |
| "With the same bit pattern, comparison always gives the same result." | Signed and unsigned comparisons can give different orderings for the same bit pattern. |
| "AND/OR/XOR are logical operations returning only true/false." | Bitwise instructions apply to each bit of the operands; the result can be a multi-bit word. |
| "Left shift is always equivalent to multiplying by 2." | Only equivalent when no bits are lost and no range/type-semantics rules are violated. |
| "NOT on a byte always returns a byte." | The actual width of the operation depends on operand type and integer promotion; a mask may be needed. |
| "Narrowing casts always preserve the value." | Narrowing can truncate bits or depend on language conversion rules. |
| "CPUs have flags, so every ISA has flags." | x86 has EFLAGS/RFLAGS; RISC-V uses comparison results in registers or direct branches. |
| "Every ISA has the same DIV or MUL instructions." | The instruction set depends on the ISA and extensions; e.g., RISC-V places integer multiply/divide in the M extension. |
| "A compare instruction already guarantees the business condition." | Compare instructions only produce a machine-level condition result; program logic must define business semantics. |

## 12. Self-Check Questions

**Question 1.** For 8-bit unsigned integers, what 8-bit result and carry does 255 + 1 produce?

**Answer:** The 8-bit result is 0 and carry out equals 1.

**Question 2.** For 8-bit two's complement numbers, what bit pattern does 127 + 1 produce, and does signed overflow occur?

**Answer:** The bit pattern is 1000 0000, interpreted as -128; signed overflow occurs because 128 is outside -128..127.

**Question 3.** To set bit 3 (0-indexed) of an unsigned variable, which operation do you use?

**Answer:** OR with mask `1u << 3`, after ensuring the shift count is valid.

**Question 4.** Comparing the same 8-bit pattern 1111 1111 against 0000 0001 as unsigned and signed yields what ordering results?

**Answer:** Unsigned: 255 is greater than 1. Signed two's complement: -1 is less than 1.

**Question 5.** How do sign extension and zero extension differ?

**Answer:** Sign extension replicates the sign bit into upper bits to preserve a signed value; zero extension fills 0s into upper bits to preserve an unsigned value.

**Question 6.** Why should you not rely on wraparound when adding two signed integers in C?

**Answer:** Signed overflow is undefined behavior under the C standard; the compiler may optimize assuming overflow never occurs. For explicit modulo behavior, use an appropriate unsigned type.

**Question 7.** When converting the float -3.9 to an integer by truncating the fractional part toward zero, what is the result?

**Answer:** -3. The fractional part is dropped toward zero, not rounded down to -4.

## Key Takeaways

**Arithmetic** instructions add, subtract, multiply, divide, and handle carries; **logic** instructions manipulate individual bits; **comparison** instructions determine relationships to produce results or control branches; **type-conversion** instructions change width or value representation. Every operation must be understood alongside operand width, signedness, and ISA rules.

When analyzing an expression, trace the input bit patterns, operation, flags/result, and destination type. Distinguish carry from signed overflow, signed compare from unsigned compare, sign extension from zero extension, and integer conversions from floating-point conversions. This is the foundation for reading machine code accurately and avoiding subtle arithmetic bugs in systems programs.
