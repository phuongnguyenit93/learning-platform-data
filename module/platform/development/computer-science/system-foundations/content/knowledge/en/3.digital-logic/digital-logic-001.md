# Boolean Algebra, Truth Tables, and Basic Logic Gates

A computer stores and processes information using bits. At the digital circuit level, seemingly complex operations such as integer addition, address comparison, selecting data from memory, or deciding a branch instruction are all built from logical operations on binary signals. **Boolean algebra** provides the language to describe those operations; a **truth table** defines the exact output corresponding to each input combination; and a **logic gate** is the hardware block that performs the operation.

This lesson belongs to the **Digital Logic** section of the computer system foundations track. The concepts below prepare you to understand combinational circuits, adders, CPUs, memory, signal propagation timing, and how software is executed on hardware.

## 1. From Bits to Boolean Variables

A **Boolean variable** takes only one of two values:

- \(0\) — *false*, logic low level (*LOW*).
- \(1\) — *true*, logic high level (*HIGH*).

For example, a signal \(R\) can represent a memory read request: \(R=1\) means there is a request, and \(R=0\) means there is none. A signal \(E\) can indicate whether a computation unit is enabled to operate.

In real devices, wires carry **continuous voltages**, not abstract 0s and 1s. Digital circuits specify *voltage ranges* recognized as LOW or HIGH. A voltage in the unguaranteed region can lead to indeterminate results. Therefore, Boolean operations describe **ideal logical behavior**; electrical characteristics, noise, and delay must be considered when designing real hardware.

In this lesson, \(A\), \(B\), and \(C\) are input signals; \(Y\), \(S\), or \(C_{\text{out}}\) are outputs. Operations apply to **one bit** first, and can then be performed in parallel across multiple bits to process data words.

## 2. Three Fundamental Operations: NOT, AND, OR

### NOT — negation

NOT inverts the input value:

\[
Y=\neg A
\]

| \(A\) | \(\neg A\) |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

A NOT gate is also called an **inverter**. For example, if \(B=1\) means "busy", then \(\neg B=1\) means "not busy".

### AND — all true simultaneously

AND outputs 1 **only when all** inputs equal 1:

\[
Y=A\land B=A\cdot B
\]

For example, a device is allowed to write only when there is a write request \(W=1\) **and** access permission \(P=1\): \(Y=W\land P\).

### OR — at least one condition true

OR outputs 1 when **at least one** input equals 1:

\[
Y=A\lor B=A+B
\]

For example, the processor can receive an interrupt if device \(D_1\) **or** device \(D_2\) requests it: \(I=D_1\lor D_2\).

> **Notation convention:** In Boolean algebra, the \(+\) sign means **OR**, and the \(\cdot\) sign (or juxtaposition \(AB\)) means **AND**; they are not by default arithmetic addition and multiplication. For example, \(1+1=1\) in the OR operation, whereas \(1+1=10_2\) when adding two single-bit binary numbers and keeping the carry bit.

## 3. Extended Gates: XOR, NAND, NOR, XNOR

From NOT, AND, and OR, other common gates can be defined:

| Gate | Boolean Expression | When is the output equal to 1? |
|---|---|---|
| AND | \(A\land B\) | Both inputs equal 1 |
| OR | \(A\lor B\) | At least one input equals 1 |
| XOR (*exclusive OR*) | \(A\oplus B\) | The two inputs are **different** |
| NAND (*NOT AND*) | \(\neg(A\land B)\) | Not both inputs equal 1 |
| NOR (*NOT OR*) | \(\neg(A\lor B)\) | Both inputs equal 0 |
| XNOR (*NOT XOR*) | \(\neg(A\oplus B)\) | The two inputs are **the same** |

**XOR differs from OR in the case \(A=B=1\):** OR returns 1 while XOR returns 0. XOR is useful for computing sum bits and checking differences between bits; XNOR is useful for equality comparison.

A **buffer** gate has \(Y=A\), leaving the logic value unchanged. In hardware, a buffer can increase signal drive strength or isolate electrical load, though it does not add a new Boolean operation.

### Combined truth table for two inputs

With two Boolean variables \(A,B\), there are \(2^2=4\) input combinations:

| \(A\) | \(B\) | AND | OR | XOR | NAND | NOR | XNOR |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 |
| 0 | 1 | 0 | 1 | 1 | 1 | 0 | 0 |
| 1 | 0 | 0 | 1 | 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 |

A truth table does not describe the physical shape of a gate or circuit speed; it describes the **steady-state logic output** when the input values are known.

## 4. How to Construct and Read Truth Tables

With \(n\) independent Boolean inputs, there are \(2^n\) combinations. How to build a table:

1. List every input combination, typically from \(00\ldots0\) to \(11\ldots1\).
2. Write out the expression to evaluate clearly, using parentheses for compound operations.
3. Evaluate intermediate subexpressions such as NOT and AND before the final OR.
4. Record the output for **every** row; verify no combination is missed.

Consider a circuit with three signals \(A,B,C\):

\[
F=(A\land\neg B)\lor C.
\]

Interpretation: \(F=1\) if \(C=1\), or if \(A=1\) while \(B=0\). Because there are three inputs, the table has \(2^3=8\) rows:

| \(A\) | \(B\) | \(C\) | \(\neg B\) | \(A\land\neg B\) | \(F\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 | 1 |
| 0 | 1 | 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 | 0 | 1 |
| 1 | 0 | 0 | 1 | 1 | 1 |
| 1 | 0 | 1 | 1 | 1 | 1 |
| 1 | 1 | 0 | 0 | 0 | 0 |
| 1 | 1 | 1 | 0 | 0 | 1 |

For example, in row \(A=1,B=0,C=0\): \(\neg B=1\), \(A\land\neg B=1\), so \(F=1\). In row \(A=1,B=1,C=0\), both OR branches equal 0, so \(F=0\).

Two expressions that have the **same output on every row** of the truth table are *logically equivalent*. One expression can replace the other when designing a combinational circuit, even though the gate count or wiring topology may differ.

### Code for verifying truth tables

Python can be used to enumerate combinations and verify the computation. The snippet below is only a **simulation of logical behavior**, not an electrical circuit:

~~~python
from itertools import product

print("A B C | F")
for a, b, c in product((0, 1), repeat=3):
    f = (a and not b) or c
    print(a, b, c, "|", int(f))
~~~

The resulting \(F\) values in order are \(0,1,0,1,1,1,0,1\), matching the table above.

## 5. Key Laws of Boolean Algebra

Boolean laws allow transforming, proving, and simplifying expressions **without changing the truth table**. Below, \(+\) is OR, and multiplication or juxtaposition is AND:

| Law | AND Form | OR Form |
|---|---|---|
| Commutative | \(AB=BA\) | \(A+B=B+A\) |
| Associative | \((AB)C=A(BC)\) | \((A+B)+C=A+(B+C)\) |
| Identity | \(A\cdot1=A\) | \(A+0=A\) |
| Null (Annulment) | \(A\cdot0=0\) | \(A+1=1\) |
| Idempotent | \(AA=A\) | \(A+A=A\) |
| Complement | \(A\neg A=0\) | \(A+\neg A=1\) |
| Absorption | \(A(A+B)=A\) | \(A+AB=A\) |

In addition:

- **Double negation:** \(\neg(\neg A)=A\).
- **Distributivity of AND over OR:** \(A(B+C)=AB+AC\).
- **Distributivity of OR over AND:** \(A+BC=(A+B)(A+C)\).
- **De Morgan's laws:**

\[
\neg(AB)=\neg A+\neg B
\qquad\text{and}\qquad
\neg(A+B)=(\neg A)(\neg B).
\]

De Morgan's two identities are very useful when converting AND/OR/NOT diagrams into NAND/NOR gates. For example, the table below confirms \(\neg(AB)=\neg A+\neg B\):

| \(A\) | \(B\) | \(AB\) | \(\neg(AB)\) | \(\neg A+\neg B\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 | 1 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 0 | 0 |

### Expression simplification example

Suppose we need to implement:

\[
Y=AB+A\neg B+BC.
\]

The first two terms share \(A\); apply distributivity and then the complement law:

\[
\begin{aligned}
Y&=A(B+\neg B)+BC\\
 &=A\cdot1+BC\\
 &=A+BC.
\end{aligned}
\]

The original expression and the simplified expression produce the same truth table. The simplified form may use fewer operations, but **actual transistor count, area, speed, and power** also depend on the gate library, fabrication technology, and circuit optimization strategy.

### XOR can also be written using AND, OR, and NOT

\[
A\oplus B=(A\neg B)+(\neg A B).
\]

This expression states that two inputs differ when **only \(A\) is true** or **only \(B\) is true**. It also proves that XOR is not a required primitive operation: basic gates can be combined to build XOR.

## 6. From Functional Requirements to a Gate Schematic

Consider a **2-input selector (2:1 multiplexer)**. The circuit has:

- Data inputs \(A\) and \(B\).
- Select signal \(S\).
- Output \(Y\): selects \(A\) when \(S=0\), and selects \(B\) when \(S=1\).

This specification is equivalent to:

\[
Y=(\neg S\land A)\lor(S\land B).
\]

| \(S\) | \(A\) | \(B\) | \(Y\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 1 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |

We can implement the circuit using one NOT gate to produce \(\neg S\), two AND gates for the two branches, and one OR gate to combine the results:

~~~mermaid
flowchart LR
    S(["S: select"]) --> NOT["NOT"]
    NOT --> AND_A["AND"]
    A(["A: data 0"]) --> AND_A
    S --> AND_B["AND"]
    B(["B: data 1"]) --> AND_B
    AND_A --> OR["OR"]
    AND_B --> OR
    OR --> Y(["Y: output"])
~~~

This is an example of **combinational logic**: at steady state, the output depends only on the current input values. In a CPU, similar selectors decide which operand enters the ALU, which data will be written to a register, or which address will be used for the next step.

### Why are NAND and NOR used so widely?

NAND and NOR are **universal gates**: using only one of these gate types, any Boolean function can be constructed.

For example, let \(A\uparrow B=\neg(AB)\) denote the NAND operation. Then:

\[
\begin{aligned}
\neg A &= A\uparrow A,\\
AB &= (A\uparrow B)\uparrow(A\uparrow B),\\
A+B &= (A\uparrow A)\uparrow(B\uparrow B).
\end{aligned}
\]

The third identity relies on De Morgan's law. This matters when mapping Boolean expressions onto the gate types actually available in a hardware library.

## 7. CPU-Connected Example: Binary Adder Circuit

Logic gates do not merely test conditions: they also form the core of arithmetic computation.

### Half adder — two-bit adder with no carry-in

The circuit takes two bits \(A,B\) and produces:

- \(S\) (*sum*) — the sum bit at the current bit position.
- \(C_{\text{out}}\) (*carry*) — the carry bit passed to the next higher bit position.

| \(A\) | \(B\) | Binary Sum | \(S\) | \(C_{\text{out}}\) |
|---:|---:|---|---:|---:|
| 0 | 0 | \(0_2\) | 0 | 0 |
| 0 | 1 | \(1_2\) | 1 | 0 |
| 1 | 0 | \(1_2\) | 1 | 0 |
| 1 | 1 | \(10_2\) | 0 | 1 |

From the truth table we can derive:

\[
S=A\oplus B,\qquad C_{\text{out}}=A\land B.
\]

Therefore, a **half adder** can be implemented with one XOR gate for the sum bit and one AND gate for the carry bit:

~~~mermaid
flowchart LR
    A(["A"]) --> XOR["XOR"]
    B(["B"]) --> XOR
    A --> AND["AND"]
    B --> AND
    XOR --> SUM(["S: sum bit"])
    AND --> CARRY(["Cout: carry bit"])
~~~

Common point of confusion: in row \(A=B=1\), the sum bit **equals 0** and the carry bit **equals 1**. Binary addition must retain both outputs to represent \(1+1=10_2\) correctly.

### Full adder — adding a carry bit from the previous position

When chaining multiple bit positions to add integers, each position (except for the special case of the lowest bit) must also accept \(C_{\text{in}}\) from the lower position. A **full adder** has three inputs and two outputs:

\[
\begin{aligned}
S &= A\oplus B\oplus C_{\text{in}},\\
C_{\text{out}} &= AB+C_{\text{in}}(A\oplus B).
\end{aligned}
\]

| \(A\) | \(B\) | \(C_{\text{in}}\) | \(S\) | \(C_{\text{out}}\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

A quick way to view this: the sum bit equals 1 when the number of input bits equal to 1 is **odd**; the carry bit equals 1 when **at least two of the three** inputs equal 1. Chaining full adders builds a multi-bit adder; how the carry propagates affects computation delay and therefore ALU design.

## 8. Describing the Same Operation in a Hardware Description Language

SystemVerilog allows describing circuits at the logic signal level. The following example implements the exact truth table of a half adder:

~~~systemverilog
module half_adder (
    input  logic a,
    input  logic b,
    output logic sum,
    output logic carry
);
    assign sum   = a ^ b;  // XOR: sum bit
    assign carry = a & b;  // AND: carry bit
endmodule
~~~

Here, \(a,b,sum,carry\) are all **single-bit** signals. The operations \(a\ ^\ b\) and \(a\ \&\ b\) correspond to bitwise XOR and AND. The two continuous assignments describe two logical relationships operating concurrently; they are not sequential steps as in a program executing two ordinary computation statements.

Some symbols across programming and hardware description can easily cause confusion:

| Meaning | Boolean Algebra | Python on Boolean Values | SystemVerilog |
|---|---|---|---|
| NOT | \(\neg A\) | \(\text{not }a\) | \(\sim a\) (bitwise invert), \(!a\) (logical negation) |
| AND | \(A\land B\) | \(\text{a and b}\) | \(\text{a \& b}\) (bitwise), \(\text{a \&\& b}\) (logical) |
| OR | \(A\lor B\) | \(\text{a or b}\) | \(\text{a | b}\) (bitwise), \(\text{a || b}\) (logical) |
| XOR | \(A\oplus B\) | \(\text{a ^ b}\) with \(\text{bool}\) | \(\text{a ^ b}\) |

**Note:** For multi-bit signals, bitwise operators act on each bit position, whereas logical operators typically treat the entire vector as a single true/false condition. SystemVerilog also has \(\text{X}\) (unknown) and \(\text{Z}\) (high impedance) values in simulation; the binary truth tables in this lesson consider only 0 and 1. When applying these in a specific language, always check width rules, operator precedence, and special values.

## 9. Limits of the Boolean Model Against Real Hardware

A Boolean function specifies the **logically correct output**, but does not yet tell us all operating properties of the circuit:

- **Propagation delay:** When an input changes, the output signal needs time to stabilize; different paths may have different delays.
- **Glitches:** When multiple inputs change close together, logic branches may arrive at the final gate at different times, causing the output to flicker momentarily even though the truth table at the initial and final states is correct.
- **Resources and power:** Logically equivalent expressions can differ in gate count, electrical load, power consumption, and speed.
- **Stored state:** Combinational circuits do not remember previous values on their own. Registers, flip-flops, and sequential circuits require the additional concept of state and typically involve a clock signal.

When analyzing CPU performance or system reliability, a truth table is the **starting point** for verifying functionality; timing analysis, synchronization, and hardware architecture are the next steps.

## 10. Common Misconceptions

1. **Confusing OR with XOR:** \(1\lor1=1\), whereas \(1\oplus1=0\).
2. **Using arithmetic addition instead of OR:** \(A+B\) in a Boolean expression does not automatically generate a carry bit. An adder must have separate expressions for \(S\) and \(C_{\text{out}}\).
3. **Omitting input combinations:** Three independent signals require an 8-row truth table, even if some rows rarely occur in practice.
4. **Omitting parentheses in complex expressions:** Notation and operator precedence can differ between math textbooks, Python, and HDLs. Writing \((A\land\neg B)\lor C\) is clearer than relying on the reader to guess.
5. **Assuming a truth table guarantees an instantaneous circuit:** The logic can be right while the output still arrives late, exhibits glitches, or encounters sampling issues.
6. **Assuming physical signal inversion always equals an ideal NOT operation:** One must distinguish logical 0/1 meaning from voltage levels, active-low signaling conventions, and real signal integrity.

## 11. Method for Solving Logic Circuit Problems

When given a scenario such as "select data", "enable an output when a condition holds", or "add bits", you can follow this process:

1. **Name the inputs/outputs** and clearly define the 0 and 1 values for each signal.
2. **State the requirements in words** for each case; pay attention to "and", "or", "only one", and "not".
3. **Build a complete truth table** to turn the requirement into a verifiable specification.
4. **Derive the Boolean expression**, then apply Boolean laws to simplify it if beneficial.
5. **Choose gates and wire the circuit**, or express it in HDL; re-verify all combinations against the truth table.
6. If deploying on real hardware, **also consider delay, load, and sampling timing**.

**Key takeaways:** NOT inverts a condition; AND requires all simultaneously; OR accepts at least one; XOR detects difference; NAND/NOR can build any other function. Truth tables answer "what output must the circuit produce", Boolean algebra helps prove and simplify, and logic gates turn that description into electronic computation. These are the foundational building blocks for moving from bits to adders, the ALU, and the core components of a computer system.
