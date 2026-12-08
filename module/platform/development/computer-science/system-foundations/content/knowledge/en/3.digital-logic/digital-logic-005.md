# ALU and How Arithmetic Operations Combine with Logic Operations

A CPU executes programs by fetching instructions, decoding instructions, reading operands, computing, and writing back results. The component that performs most operations on binary values is the **ALU (Arithmetic Logic Unit)**. An ALU can add, subtract, compare, perform AND/OR/XOR operations, shift bits, and produce status flags that the CPU uses to decide the next step.

The ALU is part of the processor's datapath. It receives data from registers or internal CPU data paths, receives control signals indicating which operation to perform, and sends the result to a destination register or another component. Arithmetic and logic operations both operate on bits, but interpret the results according to different rules.

## 1. Where Does the ALU Sit Inside a CPU?

A simple CPU typically has these core components:

- **Register file:** stores operands and intermediate results needed by instructions.
- **ALU:** performs arithmetic, logic, and certain bitwise operations.
- **Control unit:** decodes the opcode and issues control signals to the datapath.
- **Program counter (PC):** holds the address of the next instruction according to the architectural model.
- **Memory interface:** connects the CPU to instruction and data memory.
- **Status/condition register:** stores status flags if used by the architecture.

```mermaid
flowchart LR
    RF[Register file] --> A[Input A]
    RF --> B[Input B]
    CU[Control unit] -->|ALU control| ALU[ALU]
    A --> ALU
    B --> ALU
    ALU --> R[Result]
    ALU --> F[Status flags]
    R --> WB[Write-back / datapath]
    WB --> RF
    F --> CU
```

For example, with an instruction adding two registers, the control unit decodes the opcode, selects the values of the two registers as ALU inputs, and selects addition. The ALU produces the result, and the datapath then writes the result back to the destination register. For a compare instruction, the ALU may subtract two operands to update status flags without writing the arithmetic result to a register.

Not every CPU has a single ALU block. Modern processors may have multiple integer ALUs, load/store units, multipliers, dividers, vector units, and floating-point units (FPUs). In this lesson, the ALU serves as the conceptual model for the integer and logic execution path.

## 2. Bit Width and Data Interpretation

ALUs typically process operands of a fixed width, such as 8, 16, 32, or 64 bits. If an ALU is `n` bits wide, the primary arithmetic result is kept in `n` bits; any bit overflowing beyond that can go into a carry flag or be discarded from the result depending on the operation and architecture.

With `n` bits, there are exactly \(2^n\) distinct bit patterns. The same bit pattern can be interpreted in multiple ways:

- Unsigned integer, ranging from \(0\) to \(2^n-1\).
- Signed two's complement integer, ranging from \(-2^{n-1}\) to \(2^{n-1}-1\).
- A bit mask, flag field, or character data.

For example, with 8 bits, the pattern `11111111` can represent the unsigned number 255 or the signed two's complement number -1. The ALU still processes the same bits; the meaning depends on the instruction and how the program interprets the result.

## 3. Binary Addition

The ALU performs addition using binary adder circuits. At each bit position, the circuit adds two input bits along with a carry-in bit, producing a sum bit and a carry-out bit.

Single-bit addition table:

| A | B | Carry-in | Sum | Carry-out |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

A **full adder** circuit can be described by two expressions:

\[
S = A \oplus B \oplus C_{in}
\]

\[
C_{out} = (A \land B) \lor
\big(C_{in} \land (A \oplus B)\big)
\]

Where `S` is the sum bit, `Cin` is carry-in, and `Cout` is carry-out. Full adders can be chained together to form a multi-bit adder.

### Ripple-carry adder

In a **ripple-carry adder**, the carry-out of a lower bit becomes the carry-in of the next higher bit. The circuit is simple and easy to build, but the carry must propagate through many stages. For large bit widths, carry propagation delay can slow down the execution path.

### Carry-lookahead and fast adders

Faster designs precompute carry generation and propagation conditions to reduce delay. A carry-lookahead adder uses generate/propagate signals; modern designs may also use prefix adders or hybrid structures.

Choosing an adder topology is a trade-off among speed, circuit area, power, and complexity. High-performance CPUs typically use structures faster than ripple-carry on critical data paths.

## 4. Subtraction Using Two's Complement

Most integer ALUs can reuse the same adder for both addition and subtraction. In two's complement representation, the negation of `B` is formed by inverting every bit and adding 1:

\[
-B = \overline{B} + 1
\]

Therefore:

\[
A - B = A + \overline{B} + 1
\]

The ALU can use a `SUB` control signal to select between addition and subtraction. When `SUB = 0`, `B` is passed unchanged and carry-in is 0. When `SUB = 1`, `B` is inverted by XORing with `SUB` and carry-in is set to 1.

```text
SUB = 0: B' = B XOR 000...000 = B
        Result = A + B' + 0

SUB = 1: B' = B XOR 111...111 = NOT B
        Result = A + B' + 1
```

This is how addition hardware is shared for subtraction. A small control signal modifies input B and carry-in, while most of the adder circuitry remains shared.

### 8-bit subtraction example

Compute `0x35 - 0x12`:

```text
 A = 0x35 = 0011 0101
 B = 0x12 = 0001 0010
NOT B     = 1110 1101
Carry-in  = 0000 0001
-------------------
Result    = 1 0010 0011
```

Discarding the carry out beyond 8 bits, the result is `0010 0011` = `0x23`, matching \(53 - 18 = 35\). How carry/borrow is interpreted in the status flag for subtraction depends on the architecture's convention; do not infer it solely from two's complement addition without checking the ISA documentation.

## 5. Bitwise Logic Operations

The ALU also performs Boolean operations independently on each pair of bits. These operations do not propagate carries between bit positions.

### AND

`A AND B` yields 1 at a position when both corresponding bits equal 1.

| A | B | A AND B |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

AND is commonly used to **mask** bits: keeping positions where the mask is 1 and clearing positions where the mask is 0.

Example:

```text
  A     = 1011 0110
  Mask  = 0000 1111
  AND   = 0000 0110
```

This operation preserves the lower 4 bits of A.

### OR

`A OR B` yields 1 if at least one of the two bits equals 1. OR is commonly used to set one or more bits without altering the other bits:

```text
  A     = 1010 0000
  Mask  = 0000 0101
  OR    = 1010 0101
```

### XOR

`A XOR B` yields 1 when the two bits differ. XOR is commonly used to selectively toggle bits according to a mask, compare differences between two bit patterns, or assist adder circuits.

```text
  A     = 1010 1100
  Mask  = 0000 1111
  XOR   = 1010 0011
```

### NOT

NOT inverts each bit: 0 becomes 1 and 1 becomes 0. For an 8-bit operand:

```text
 A      = 0011 0101
 NOT A  = 1100 1010
```

NOT depends on operand width. When writing expressions in a programming language, data types and integer promotion rules can make the result differ from inverting just 8 bits; mask or cast appropriately if you want to preserve a specific width.

## 6. Shift and Rotate Operations

Many ALUs support bit-shift operations:

- **Logical shift left (SHL):** shifts left, inserting 0 into the lower bits; upper bits are shifted out.
- **Logical shift right (SHR):** shifts right, inserting 0 into the upper bits.
- **Arithmetic shift right (SAR/ASR):** shifts right and copies the sign bit into the vacated positions in two's complement signed representation.
- **Rotate (ROL/ROR):** rotates bits circularly; bits shifted out of one end wrap around to the other end.

Example with 8 bits:

```text
Initial:          1001 0110
Logical shift L:  0010 1100
Logical shift R:  0100 1011
Arithmetic R:     1100 1011
Rotate right:     0100 1011
```

In the example above, arithmetic shift right preserves the sign bit 1 on the left; rotate right moves the original least significant bit to the most significant bit. Logical shift and rotate produce different results even though both move bit positions.

Arithmetically, shifting left by one bit typically corresponds to multiplying by 2 if there is no overflow and within the appropriate number range. Shifting an unsigned number right typically corresponds to integer division by 2. For negative signed numbers, right-shift behavior and rounding rules depend on the ISA/language; do not equate every shift with arithmetic division.

## 7. How the ALU Combines Arithmetic and Logic Using Control Signals

The ALU performs many operations but typically shares input and output data paths. **ALU control** selects the operation to execute based on the opcode and control bits decoded by the control unit.

An illustrative control table:

| ALU control | Operation | Result |
| --- | --- | --- |
| `0000` | AND | `A AND B` |
| `0001` | OR | `A OR B` |
| `0010` | ADD | `A + B` |
| `0110` | SUB | `A - B` |
| `0111` | SLT | `1` if `A < B`, otherwise `0` |
| `1100` | NOR | `NOT (A OR B)` |
| `1101` | XOR | `A XOR B` |

These are only example control codes following a common datapath style; actual ALU control codes and operation sets depend on the CPU design. An ISA may encode operations in the opcode in a completely different way.

At the circuit level, blocks implementing operations can compute in parallel from A and B, and then a **multiplexer (MUX)** selects the result based on the control signal. Other designs may share certain hardware, such as using the same adder for ADD and SUB.

```mermaid
flowchart TD
    A[Operand A] --> AR[Arithmetic unit]
    B[Operand B] --> AR
    A --> LG[Logic unit AND/OR/XOR/NOT]
    B --> LG
    A --> SH[Shift/rotate unit]
    B --> SH
    AR --> M[Result-select MUX]
    LG --> M
    SH --> M
    C[ALU control] --> M
    M --> R[ALU result]
```

The control unit decodes the instruction and generates control codes. The MUX selects the right result; the datapath then decides whether to write the result to a register, send it to an address unit, or only update flags.

## 8. Status Flags

After an operation, the ALU can produce status flags. The CPU uses these flags for conditional branches, comparisons, and certain control operations.

Common flags in CPU architectures:

| Flag | Common Name | General Meaning |
| --- | --- | --- |
| Z | Zero | Result equals 0. |
| N or S | Negative/Sign | Most significant bit of result equals 1; in two's complement typically indicates a negative result. |
| C | Carry | Carry out of the most significant bit in addition; meaning for subtraction depends on the ISA. |
| V or OF | Overflow | Signed arithmetic result exceeds the representable range. |
| P | Parity | A rule counting 1 bits, present on some architectures such as x86. |

Not every CPU has all of these flags or stores them in the same register. Some architectures have a condition code register; some use dedicated flags, a status register, or compare instructions that return a result directly.

### Zero flag

The Zero flag is set when all result bits equal 0:

\[
Z = 1 \quad \text{if } R = 0
\]

For example, `5 - 5 = 0`, so Z is set. A branch-if-equal instruction can check Z to decide whether to jump to a label.

### Negative/sign flag

In two's complement, the most significant bit (MSB) is the sign bit. If the MSB is 1, the bit pattern is interpreted as negative. Many architectures set N or S equal to the MSB of the result. This flag by itself does not indicate whether the operation overflowed.

### Carry flag and overflow flag are different

These are two concepts that are very easy to confuse:

- **Carry (C):** reflects a carry out beyond the operand width in addition, typically useful for unsigned numbers and multi-word arithmetic.
- **Overflow (V/OF):** reflects that the result cannot be represented within the signed range of that bit width.

Example with 8 bits:

```text
  250 = 1111 1010  (unsigned 250, signed -6)
 + 10 = 0000 1010  (unsigned 10, signed 10)
-----------------------------------------
  260 = 1 0000 0100
 8-bit result = 0000 0100 = 4
```

There is a carry out, so C = 1 under the addition carry convention. However, if the two operands are interpreted as signed numbers, `-6 + 10 = 4`, and the result stays within -128 to 127, so V = 0.

An example of signed overflow:

```text
  100 = 0110 0100
 + 60 = 0011 1100
-----------------
  160 = 1010 0000  (8-bit result)
```

Both operands are positive, yet the sign bit of the result is 1, corresponding to -96 in two's complement. The signed result exceeded the representable range, so V = 1. In this addition there is no carry out of the most significant bit, so C = 0.

For subtraction, the carry/borrow convention differs across ISAs. For instance, x86 sets CF when an unsigned subtraction requires a borrow; some architectures use the carry flag to represent "no borrow". Always verify flag definitions in the specific ISA.

## 9. Comparison Is Commonly Implemented Using Subtraction

A compare instruction does not necessarily need a separate comparator circuit. The ALU can compute `A - B`, discard the arithmetic result, and only update flags. The control unit or branch instruction then reads the flags to determine the relationship.

Pseudocode example:

```text
CMP R1, R2       ; compute R1 - R2 and update flags
BEQ equal_label  ; branch if equal, typically checks Z = 1
BLT less_label   ; branch if less than per the ISA's signed rule
```

The condition `A == B` can be deduced from a subtraction result of 0. Less-than or greater-than relationships require checking the right combination of flags and signed/unsigned interpretation.

### Signed and unsigned comparison

The same bit pattern can yield different comparison results depending on whether it is interpreted as signed or unsigned. 8-bit example:

```text
A = 1111 0000 = 240 unsigned = -16 signed
B = 0000 0010 =   2 unsigned =   2 signed
```

Under unsigned interpretation, A is greater than B. Under signed interpretation, A is less than B. Therefore, ISAs typically have separate branch conditions or flag rules for signed and unsigned comparisons.

On some CPUs, flags Z, C, N, and V are combined to evaluate relationships. For instance, signed less-than may be based on `N != V`, while unsigned less-than may be based on carry/borrow. The exact formula depends on the architecture.

## 10. Combined Example: Same Two Inputs, Multiple Operations

Given two 8-bit operands:

```text
A = 0x35 = 0011 0101
B = 0x12 = 0001 0010
```

The ALU can produce the following results depending on the control code:

| Operation | Binary Result | Hex | Interpretation |
| --- | --- | ---: | --- |
| ADD | `0100 0111` | `0x47` | 53 + 18 = 71 |
| SUB | `0010 0011` | `0x23` | 53 - 18 = 35 |
| AND | `0001 0000` | `0x10` | Keep only bits that are 1 in both A and B |
| OR | `0011 0111` | `0x37` | Set bit if A or B has a 1 bit |
| XOR | `0010 0111` | `0x27` | Set bit if A and B differ |
| NOT A | `1100 1010` | `0xCA` | Invert the 8 bits of A |
| SHL A, 1 | `0110 1010` | `0x6A` | Shift left by one bit, dropping the shifted-out high bit |
| SHR A, 1 | `0001 1010` | `0x1A` | Logical shift right by one bit |

The inputs remain constant; only the ALU control signal changes. The result is selected from the arithmetic, logic, or shift unit. Flags are computed according to the operation and the architecture's rules.

## 11. An Example of the Datapath During Instruction Execution

Suppose a CPU executes a hypothetical instruction:

```text
ADD R3, R1, R2
```

This means adding the contents of R1 and R2 and writing the result into R3. A simple datapath might operate as follows:

1. **Fetch:** PC supplies the address to fetch the instruction code from memory or instruction cache.
2. **Decode:** the control unit identifies the ADD opcode and the source/destination registers.
3. **Register read:** the register file outputs the values of R1 and R2.
4. **Execute:** ALU control selects the ADD operation; the ALU adds the two values.
5. **Write-back:** the result is written into R3.
6. **PC update:** the CPU moves to the next instruction or a branch target according to control flow.

For a logic instruction such as `AND R3, R1, R2`, the steps are similar except ALU control selects AND. For a compare instruction, the result may only update flags. By sharing the register file, data paths, and control mechanism, the CPU executes many types of operations without needing a completely separate datapath for each instruction.

## 12. How Do the ALU, MUX, and Control Unit Cooperate?

The ALU does not decide on its own whether the current instruction is ADD or XOR. The control unit decodes the opcode, function field (funct), and control bits to generate signals for the datapath.

A simple design may:

- Read two operands from the register file.
- Select the second operand from the register file or an immediate using a MUX.
- Send both operands to the ALU.
- Issue the ALU control code to select the operation.
- Select either the ALU result or data loaded from memory using a write-back MUX.
- Control whether to write a register or update status flags.

MUXes are essential because a datapath needs to choose among multiple data sources. The ALU performs the operation, while the control unit and MUXes coordinate so data travels along the right path.

## 13. Are Multiplication, Division, and Floating Point Always Inside the ALU?

The name ALU suggests one block performing arithmetic and logic operations, yet actual hardware partitioning is not fixed:

- A simple ALU may support only addition, subtraction, logic, comparison, and bit shifts.
- Multiplication may use a dedicated multiplier or be implemented via multiple add/shift steps.
- Division is typically more complex and may use a dedicated divider or multi-cycle algorithm.
- Floating-point operations are usually handled by an FPU or floating-point execution unit.
- Vector/SIMD CPUs have execution units processing multiple data lanes in parallel.

Some processors group these functions within an execution unit cluster, and documentation may refer to it broadly as the ALU. When studying architecture, distinguish the functional model from how a manufacturer lays out physical circuits.

## 14. From Combinational Logic to Clock Cycles

Most basic ALU operations are built from combinational logic circuits: outputs depend on current inputs and do not store state themselves. The register file and status registers are what store data across cycles.

In a synchronous datapath, the ALU result must stabilize before the clock edge at which the destination register latches data. The path from source register through the ALU and MUX to the destination register forms part of the **critical path**. If this path is too long relative to the clock period, the CPU must lower its frequency, split into pipeline stages, or redesign the circuit to meet timing.

Factors affecting ALU delay:

- Operand width and depth of the carry circuit.
- Number of logic levels in the operation and result-select MUX.
- Fan-out of control signals.
- Semiconductor process, voltage, and thermal conditions.
- How the ALU is placed within the pipeline or execution cluster.

Not all operations have the same delay. Integer addition may complete in one pipeline path, whereas multiplication or division may take multiple cycles or use a separate execution unit.

## 15. Common Misconceptions

- **Confusing carry with signed overflow:** carry reflects a carry out beyond the bit width; overflow reflects a signed result exceeding the representable range.
- **Assuming a 1 in the MSB always means a negative number:** this is true only when interpreting the bit pattern as signed two's complement; for unsigned, it is simply the most significant bit.
- **Assuming AND/OR/XOR have carries:** standard bitwise logic operations handle each bit position independently and do not propagate carries.
- **Assuming NOT always inverts the exact desired number of bits:** operand width and data type rules affect the result.
- **Assuming all CPUs use the same ALU control codes or flags:** instruction sets and encodings depend on the ISA and microarchitecture.
- **Assuming all multiplication/division/floating-point operations reside inside a single ALU:** a CPU may use specialized execution units.
- **Assuming a compare instruction must write the subtraction result to a register:** many ISAs only update flags or return a condition result.

## Key Takeaways

- The ALU is the unit that performs arithmetic and logic operations in the datapath; the control unit selects the operation via ALU control signals.
- Addition uses multi-bit adder circuits; carry propagates across bit positions and can become the delay-limiting path.
- Subtraction commonly uses two's complement: \(A-B=A+\overline{B}+1\), allowing the adder to be shared.
- AND, OR, XOR, and NOT process bits position by position; shift and rotate move or wrap bit positions.
- Status flags such as Z, N, C, and V support comparisons and conditional branches; exact definitions depend on the ISA.
- Carry and signed overflow are distinct concepts; signed and unsigned comparisons can also yield different results on the same bit pattern.
- MUXes, the register file, and the control unit coordinate with the ALU to execute instructions and write results to the right place.
- Multipliers, dividers, FPUs, and vector units may be separate units; exact layout depends on the CPU architecture.
