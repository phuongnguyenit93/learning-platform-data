# Multiplexers, Decoders, and Binary Adders

## 1. Three Essential Combinational Circuit Blocks

Digital circuits process information using logic levels, typically represented as bits 0 and 1. From basic logic gates such as AND, OR, NOT, and XOR, designers can assemble larger functional blocks. Three blocks that appear frequently in a processor's datapath and many digital devices are the **multiplexer (MUX)**, **decoder**, and **binary adder**.

Each block solves a different task:

- **MUX** selects one of several inputs and routes the selected value to the output.
- **Decoder** decodes a binary code into one or more output signals, typically used to select a line or enable a component.
- **Binary adder** performs addition on numbers represented as bits, producing sum bits and carry bits.

These blocks are often combined. For example, a processor uses a decoder to determine which instruction to execute, a MUX to select the appropriate operand or result, and an adder to compute addresses or perform arithmetic addition.

## 2. Multiplexers

### 2.1. Function of a MUX

A **multiplexer** is a combinational circuit with multiple data inputs, one or more select signals, and one data output. The select signals determine which input is passed to the output.

A MUX can be viewed as a bit-controlled digital switch. For a MUX with 2 inputs, 1 select bit is needed; with 4 inputs, 2 select bits are needed; in general, a MUX with (2^n) inputs typically requires (n) select bits.

Functional symbol:

    D0 ----    D1 -----\
    D2 ------> [ MUX ] ---- Y
    D3 -----/       ^
                   S1,S0

### 2.2. 2:1 MUX

A 2:1 MUX has two data inputs D0, D1, one select signal S, and an output Y.

| S | Output Y |
|---:|---|
| 0 | D0 |
| 1 | D1 |

Boolean expression:

\[
Y = \overline{S}D_0 + SD_1
\]

When S = 0, the \(\overline{S}D_0\) term lets D0 pass to the output. When S = 1, the SD1 term allows D1 to be selected. The plus sign in the Boolean expression denotes OR, while multiplication denotes AND.

A 2:1 MUX can be built from two AND gates, one OR gate, and one NOT gate. In real circuits, logic libraries or dedicated cells may implement this function more efficiently.

### 2.3. 4:1 MUX

A 4:1 MUX has four inputs D0 through D3 and two select bits S1, S0. Selection table:

| S1 | S0 | Y |
|---:|---:|---|
| 0 | 0 | D0 |
| 0 | 1 | D1 |
| 1 | 0 | D2 |
| 1 | 1 | D3 |

Sum-of-products Boolean expression:

\[
Y = \overline{S_1}\overline{S_0}D_0
+ \overline{S_1}S_0D_1
+ S_1\overline{S_0}D_2
+ S_1S_0D_3
\]

A 4:1 MUX can also be constructed from three 2:1 MUXes: two MUXes in the first stage select between D0/D1 and D2/D3 according to S0; the MUX in the second stage selects the result according to S1.

    D0 ----\
             [MUX 2:1] -- A --\
    D1 ----/       S0           \
                                  [MUX 2:1] ---> Y
    D2 ----\                    /       S1
             [MUX 2:1] -- B --/
    D3 ----/       S0

Cascading stages scales up the number of inputs. With many inputs, the number of stages and delay depend on how the MUX tree is organized and the implementation technology.

### 2.4. Multi-bit MUX

In a datapath, data typically spans multiple bits. A 32-bit MUX is not necessarily a single-bit selector; it can be viewed as 32 parallel 2:1 MUXes sharing the same select signal S. Each MUX selects the corresponding bit from the two operands.

For example, when the processor needs to choose one of two 32-bit values to feed into the ALU, the select bits are usually shared so the entire data bus is selected uniformly.

### 2.5. Applications of a MUX

- **Selecting ALU operands:** choosing data from a register, immediate constant, or intermediate result.
- **Selecting register write sources:** choosing a result from the ALU, memory, or another datapath.
- **Selecting addresses:** choosing between the sequential address and a branch target address.
- **Selecting input signals:** multiplexing multiple data sources sharing one processing block.
- **Datapath design:** connecting functional blocks without building a separate data path for every case.

A MUX can increase delay along a data path. A multi-level MUX tree can become a critical path, so CPU designers weigh the number of selection levels, bus width, and MUX placement.

## 3. Decoders

### 3.1. Function of a decoder

A **decoder** receives a binary code at its inputs and activates the output corresponding to that code. An n-to-(2^n) decoder has n input bits and up to (2^n) output lines.

A 2-to-4 decoder takes two bits A1, A0 and has four outputs Y0, Y1, Y2, Y3. In a typical active-high decoder, exactly one output is at level 1 for each input combination when enabled.

| A1 | A0 | Y0 | Y1 | Y2 | Y3 |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 0 | 0 |
| 1 | 0 | 0 | 0 | 1 | 0 |
| 1 | 1 | 0 | 0 | 0 | 1 |

Equations:

\[
Y_0 = \overline{A_1}\overline{A_0}
\]

\[
Y_1 = \overline{A_1}A_0
\]

\[
Y_2 = A_1\overline{A_0}
\]

\[
Y_3 = A_1A_0
\]

Each output corresponds to a minterm of the input bits. AND and NOT gates can produce these conditions.

### 3.2. Enable signals and active-low outputs

Many decoders have an **Enable (EN)** pin to enable or disable operation. When EN is inactive, all outputs can return to their inactive state. The polarity of enable and outputs depends on the component.

Some decoders have **active-low** outputs: the selected output is at level 0, while the other outputs are at level 1. When reading schematics or datasheets, look for an overbar on the signal name, a small bubble symbol on the pin, or notations like /Y0, Y0_n. You cannot assume every decoder uses level 1 to indicate selection.

### 3.3. Expanding decoders

Smaller decoders can be combined into larger decoders. For example, to build a 3-to-8 decoder from two 2-to-4 decoders:

- The two lower bits A1, A0 go to both decoders.
- The upper bit A2 controls enable so that only one decoder is active at a time.
- The first decoder generates the outputs corresponding to the A2 = 0 group.
- The second decoder generates the outputs corresponding to the A2 = 1 group.

Thus, three input bits select one of eight outputs. This expansion method illustrates using one signal to partition selection groups.

### 3.4. Applications of a decoder

- **Address decoding:** selecting memory chips, registers, or peripheral devices based on address bits.
- **Register control:** identifying the destination register to be written.
- **Instruction decoding:** decoding the opcode or instruction fields to generate control signals.
- **Device selection:** activating a control line in a digital system.
- **Displays:** converting numeric codes into signals driving display segments, such as a BCD-to-7-segment decoder.

Decoders can generate many output lines, but the line count grows exponentially with the number of input bits. With n bits, there can be (2^n) combinations; when n is large, designs often use hierarchical or partial decoding to manage complexity.

## 4. Distinguishing a MUX and a Decoder

Both blocks use control or encoded bits, but their tasks are different.

| Criterion | Multiplexer | Decoder |
|---|---|---|
| Primary input | Multiple data lines and select bits | Binary code |
| Output | One selected data line (or bus) | One of many output lines activated |
| Purpose | Select data from multiple sources | Decode an input code into control signals |
| Example | Select an operand for the ALU | Select a register or memory chip |
| Select/address bits | n bits select among (2^n) sources | n input bits specify up to (2^n) outputs |

A decoder can help generate select signals for multiple components; a MUX uses select signals to decide which data passes through. The two blocks frequently cooperate in a digital system, but cannot directly substitute for each other.

## 5. Binary Adders

A binary adder is a combinational circuit that performs addition on numbers represented by bits. Because digital systems typically store data in binary, adders are essential components in ALUs, counter incrementers, address calculation, and many control circuits.

When adding each binary column, the result at one position can generate a **carry bit** passed to the next higher position. Therefore, an adder must generate both a sum bit and a carry bit.

### 5.1. Half Adder

A Half Adder adds two bits A and B, with no carry-in. It produces:

- S: Sum bit.
- C: Carry-out bit.

Truth table:

| A | B | S | C |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

Boolean equations:

\[
S = A \oplus B
\]

\[
C = A B
\]

XOR outputs 1 when the two inputs differ; AND outputs 1 when both inputs equal 1.

### 5.2. Full Adder

A Full Adder adds three bits: A, B, and Cin (carry-in). It produces the sum bit S and carry-out bit Cout.

| A | B | Cin | S | Cout |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Equations:

\[
S = A \oplus B \oplus C_{in}
\]

\[
C_{out} = AB + AC_{in} + BC_{in}
\]

An equivalent formulation:

\[
P = A \oplus B, \quad G = AB
\]

\[
S = P \oplus C_{in}
\]

\[
C_{out} = G + P C_{in}
\]

Here P is commonly called the propagate signal and G is generate:

- G = 1 when A and B generate a carry on their own, regardless of Cin.
- P = 1 when the incoming carry will be propagated to the output under the XOR-based propagate definition.

A Full Adder can be assembled from two Half Adders and an OR gate to combine the two carry signals.

    A ----+------[Half Adder]---- P ----[Half Adder]---- S
          |             ^                 ^
    B ----+-------------|                 |
                        |                 |
    Cin ----------------------------------+
          Carry 1                  Carry 2
                 \                  /
                  +------ OR -------+
                           |
                          Cout

## 6. Multi-Bit Adders

### 6.1. Ripple-carry adder

To add two n-bit numbers, n Full Adders can be chained in series. The carry-out of a lower bit becomes the carry-in of the next bit. This structure is called a **ripple-carry adder**.

Example adding two 4-bit binary numbers:

\[
A = 0101_2 = 5_{10}
\]

\[
B = 0011_2 = 3_{10}
\]

Result:

\[
0101_2 + 0011_2 = 1000_2
\]

Computing from the least significant bit:

| Bit position | A | B | Carry in | Sum | Carry out |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 1 | 0 | 0 | 1 |
| 1 | 0 | 1 | 1 | 0 | 1 |
| 2 | 1 | 0 | 1 | 0 | 1 |
| 3 | 0 | 0 | 1 | 1 | 0 |

The carry ripples from lower bits to higher bits. In a ripple-carry adder, higher bits must wait for carries from lower bits, so delay grows with the number of adder stages in the worst case.

### 6.2. Carry propagation and delay

The carry signal strongly affects addition time. If each Full Adder stage requires a delay to produce Cout, an n-bit ripple adder has a carry propagation path through up to n stages. This keeps the adder simple and small in area, but can make it slow when data width is large.

Designers must balance area, power, and speed. In small circuits, ripple-carry can be a suitable choice due to its simple structure. In high-performance datapaths, designers may choose faster carry-generation structures.

### 6.3. Carry-lookahead adder

A carry-lookahead adder reduces waiting time by computing carries from generate and propagate signals. For bit i:

\[
G_i = A_i B_i
\]

\[
P_i = A_i \oplus B_i
\]

\[
C_{i+1} = G_i + P_i C_i
\]

Instead of waiting for the carry to pass sequentially through each Full Adder, the circuit expands the expression to precompute multiple carries. For example:

\[
C_2 = G_1 + P_1G_0 + P_1P_0C_0
\]

Precomputation reduces logic depth at the cost of extra gates and wiring. For large bit widths, designs may use hierarchical structures such as group propagate/generate to balance delay and area.

### 6.4. Adders and subtractors

Binary subtraction can be implemented using two's complement representation. For n-bit numbers:

\[
A - B = A + (\overline{B} + 1)
\]

Therefore, an ALU can share the same adder for both addition and subtraction. A control signal SUB can choose to pass B unchanged or invert B's bits, while also feeding SUB as the initial carry-in. When SUB = 0, the circuit computes A + B; when SUB = 1, the circuit computes A + NOT(B) + 1.

Conceptual structure:

    B bus ----[XOR with SUB]----+
                                |
    A bus ----------------------+----[Adder]---- Result
                                |
    SUB ------------------------+---- Initial Carry-in

The exact implementation depends on the ISA and ALU design, but the two's complement principle enables reusing the addition hardware.

## 7. Carry, Overflow, and Signed Number Representation

Carry-out and overflow are two distinct concepts.

- **Carry-out** is the carry bit exiting the most significant bit position in unsigned addition.
- **Overflow** occurs when the mathematical result falls outside the representable range of the signed number type in use.

For n-bit unsigned numbers, the value range is 0 to (2^n - 1). For signed two's complement numbers, the value range is (-2^{n-1}) to (2^{n-1}-1).

Example with 4 bits:

\[
0111_2 + 0001_2 = 1000_2
\]

If interpreted as unsigned, 7 + 1 = 8, the representation 1000 is valid and there is no carry-out. If interpreted as signed two's complement, 0111 is +7 and 1000 is -8; adding +7 + 1 exceeds the -8 to +7 range, so signed overflow occurs.

One way to detect overflow in two's complement addition is when the carry into the sign bit differs from the carry out of the sign bit:

\[
V = C_{in,MSB} \oplus C_{out,MSB}
\]

Carry-out should not be used as the overflow flag for signed numbers. ALUs typically generate separate status flags such as zero, negative, carry, and overflow so conditional instructions use the right semantics.

## 8. Combining MUX, Decoder, and Adder in a Datapath

These three blocks often appear together in a CPU:

- The decoder decodes the opcode and instruction fields to generate control signals.
- MUXes select operands from registers, immediate constants, or other data paths.
- Adders perform addition, subtraction, or address calculation.

For example, when a CPU executes an instruction adding two registers:

1. The decoder receives the opcode and generates control signals enabling reads from two source registers.
2. MUXes select data from the register read ports or appropriate operand sources.
3. The ALU uses the adder to compute the sum.
4. A MUX on the write-back path selects the ALU output.
5. A write-enable signal permits writing the result to the destination register.

For a conditional branch instruction, an adder can compute the sequential address or target address, a decoder evaluates the condition, and a MUX selects which address is fed into the program counter (PC).

Conceptual diagram:

    Instruction word
       |
       v
    [Decoder] ------ control signals
       |                       |
       v                       v
    [Register file]       [Source-select MUX]
       |                       |
       +-----------------------+
                   |
                   v
                 [ALU]
              (Adder logic)
                   |
                   v
              [Result MUX]
                   |
                   v
          Destination register

This is a simplified model. Real CPUs can have multiple read ports, multiple MUXes, multiple execution units, and pipelining mechanisms.

## 9. Common Misconceptions

**"Both MUX and decoder are just selector circuits."** A MUX selects one data path from many inputs; a decoder turns a binary code into output control lines.

**"A 4:1 MUX needs four select bits."** A 4:1 MUX needs two select bits because two bits have four combinations. In general, (2^n) choices require n select bits.

**"A decoder always has exactly one output at level 1."** This holds for an enabled active-high decoder without undefined states; many decoders use active-low outputs or enable pins with different polarities.

**"A Half Adder can add three bits."** A Half Adder only adds two bits and has no carry-in. A Full Adder accepts an additional carry-in to chain into multi-bit adders.

**"Carry-out is overflow."** Carry-out describes the carry bit in unsigned addition; overflow describes a result exceeding the representable signed range.

**"Ripple-carry and carry-lookahead have the same delay."** Ripple-carry propagates the carry through every stage; carry-lookahead precomputes carries to reduce logic depth at the cost of increased hardware complexity.

## 10. Connections to Computer System Foundations

These circuit blocks bridge Boolean logic and CPU operation:

- **Binary representation:** data bits, addresses, and instruction encodings serve as inputs to MUXes, decoders, and adders.
- **Digital logic:** AND, OR, XOR, and NOT gates form the foundation for building the Boolean equations of each block.
- **CPU and ISA:** decoders assist instruction execution control; MUXes route the datapath; adders serve the ALU and address calculation.
- **Memory:** decoders can select chips or memory regions; adders compute effective addresses; MUXes select read or write data.
- **Compilation:** compilers emit machine instructions; the CPU's control unit and datapath decode and execute those instructions.
- **Performance:** MUX delay and adder carry paths help determine the circuit's critical path.

When analyzing a datapath, ask which signal selects the data source, which binary code is decoded into control signals, and which adder structure performs arithmetic. From these three questions, you can trace how bits move and transform inside a CPU at the digital circuit level.
