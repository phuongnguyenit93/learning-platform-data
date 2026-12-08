# The Stored-Program Model

When you open a learning application, click the "Check Answer" button, and receive a result, the computer must perform concrete operations: fetching data from memory, computing, comparing, choosing an execution path, and outputting a result. But **how does the machine know which operations to perform and in what order?**

A foundational answer is the **stored-program computer** model: the **executable instructions** of a program are represented as numeric data and stored in a memory system that the processor can read. The processor sequentially **fetches, decodes, and executes** instructions; some instructions can change the address of the next instruction. Therefore, the program does not have to be "rewired" every time you want to solve a new problem.

That simple idea connects many areas of computer science:

- **Information representation:** both instructions and data are encoded as bits, yet interpreted differently depending on context.
- **Algorithms and logic:** sequence, branching, and loops become machine instructions and concrete state transitions.
- **Programming languages:** source code is compiled or interpreted into actions that the machine executes.
- **Operating systems:** programs are loaded, assigned an address space, protected, and scheduled.
- **Real systems:** caches, I/O, networking, processes, security, and concurrency determine how a machine runs programs beyond the simple model.

This lesson belongs to the **Computers and Execution** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, within the scope of building computer science foundations from algorithms and data structures to operating systems, networking, and databases. We begin with a **very small simulated machine** and then expand to modern computers; all conventions of the simulated machine will be stated explicitly so they are not confused with real x86, ARM, or RISC-V instructions.

After this lesson, you will be able to explain:

1. How "storing a program" differs from "storing data" and "configuring hardware to run a single task".
2. How the CPU, registers, memory, and I/O coordinate.
3. How a machine code instruction is represented, fetched, decoded, and modifies state.
4. Why the **program counter**, jump instructions, and conditions create loops.
5. The layers between source code, machine code, processes, and virtual memory.
6. The limitations of the basic model when encountering caches, pipelines, parallelism, memory protection, and distributed systems.

## 1. What does "stored program in memory" mean?

A **program** is a finite description of operations and control rules that a system can execute according to a language or instruction set. In a stored-program electronic computer, these instructions are **encoded as bits** and **placed in memory accessible by the CPU** when needed for execution.

~~~text
           Before execution

  Program file / firmware / load source
                    |
                    | load / map / prepare
                    v
  +-----------------------------------------+
  | Memory from which CPU can fetch instr.  |
  |                                         |
  |   [instr 1] [instr 2] [instr 3] ...     |
  |   [data]    [data] ...                  |
  +-----------------------------------------+
                    ^
                    |
             CPU fetches instruction
                    |
                    v
             Execute operation
~~~

The key point is that **instructions are not behaviors permanently pinned by the wiring of a single-function controller**. We can load a different program to perform a different task without redesigning the entire hardware.

### 1.1. Same hardware, many tasks

A general-purpose processor can:

- Sum quiz scores.
- Sort a list of courses.
- Decode an image file.
- Query a database through software.
- Send and receive packets through a network device.

The tasks differ because the **sequences of instructions and data** differ, even though the CPU and many hardware components remain the same.

### 1.2. Storing programs and data together does not mean they are always allowed to be used identically

In the classic von Neumann model, instructions and data can be represented in **a single main memory space**. However, in modern machines, different memory regions can have **different read, write, and execute permissions**; the instruction cache and data cache can also be separated.

Therefore:

\[
\text{both encoded as bits}
\not\Rightarrow
\text{every data region is allowed to be executed}.
\]

An image file with millions of bytes does not become a valid program simply because its bytes reside in RAM. The **semantics** of a bit sequence depend on how it is decoded and the access context.

### 1.3. A program on disk is not yet a running program

An executable file on an SSD is a **persistent storage representation**. To run it, the operating system and loader prepare the address space, code, data, and necessary execution context. Parts of the content can be **mapped/loaded on demand**, rather than necessarily copying the entire file into RAM immediately.

Distinguish between:

- **Program file:** data stored in the filesystem.
- **Process image:** code and data regions mapped so that a process can execute.
- **CPU state:** registers and control information at runtime.
- **Business state:** for example, learning progress stored in a database, which can persist across multiple runs.

## 2. Conceptual background: turning operations into readable data

In the history of computing, the idea of **controlling a machine with a sequence of encoded and stored instructions** was a crucial step toward general-purpose computers. Many people and projects contributed to its formulation and implementation, so the entire invention should not be attributed to a single individual or milestone.

The term **von Neumann architecture** is often used to refer to a stored-program organizational model featuring **memory holding instructions and data**, a CPU, and input/output mechanisms. The name is associated with early-20th-century architectural descriptions of electronic computers and related documents; in textbooks, it serves as a **conceptual model**, not a byte-for-byte description of every modern processor.

### 2.1. What gets "stored"?

Suppose an algorithm needs to:

~~~text
Receive two numbers a, b
Compute a + b
Write the result
~~~

At the hardware level, an instruction set might contain equivalent operations:

~~~text
LOAD A
ADD  B
STORE RESULT
HALT
~~~

The instruction names here are **illustrative assembly pseudocode**, not an instruction set available on every CPU. A real instruction set may require multiple registers, addresses, instruction types, and different I/O procedures.

Changing the program corresponds to **changing the loaded instructions and the starting execution address**. It does not necessarily require changing the adder circuit inside the ALU.

### 2.2. Why is this the foundation of general-purpose computers?

A machine with an instruction set expressive enough for computation, storage, and control can implement many different algorithms. **Conditional branch** instructions allow programs to depend on data; jump instructions allow **loops**; reading/writing memory allows keeping **intermediate state**.

However, "storing the program in memory" **does not by itself prove** that a system has universal computational power in the theoretical sense. Expressive power also depends on the **instruction set, control, memory model, and resource assumptions**. Real machines always have finite limits on memory and time.

## 3. Components of a stored-program computer

A classic diagram:

~~~text
                     +---------------------+
                     |  Input/Output dev.  |
                     | keyboard, disk, net |
                     +----------+----------+
                                |
                                v
  +---------------------+  interconnect   +----------------------+
  |        CPU          |<--------------->|     Main memory      |
  |                     |                 |                      |
  | Control / decode    |                 |  Encoded instructions|
  | ALU                 |                 |  Data                |
  | Registers           |                 |  Stack/heap/...      |
  +---------------------+                 +----------------------+
~~~

This diagram omits **caches, memory controllers, interconnects, MMU, DMA, and multiple processing cores**. It is sufficient to understand the basic idea, but should not be treated as the physical blueprint of a modern machine.

### 3.1. CPU — central processing unit

The CPU performs operations such as:

- Arithmetic and logic computations.
- Comparing values and setting condition flags or writing comparison results.
- Loading data from memory into registers.
- Storing data from registers into memory.
- Selecting the address of the next instruction.
- Coordinating with the system's privilege and interrupt mechanisms.

In many architectures, these operations are carried out by multiple **execution units** and multiple pipeline stages, not necessarily a "single ALU" doing everything.

### 3.2. Registers

Registers are very fast accessible state areas inside the processor. Common types include:

| Concept | Abstract role | Notes |
| --- | --- | --- |
| **Program counter (PC)** / instruction pointer | Address of the next instruction according to the ISA model | Name and update method depend on the architecture |
| **Instruction register (IR)** | Holds the instruction currently being decoded in teaching models | Real CPUs may use multiple latches/buffers rather than a single IR |
| **General-purpose registers** | Hold operands, results, and addresses | Count and bit-width depend on the ISA |
| **Stack pointer (SP)** | Tracks the stack position by convention | The stack can grow upward or downward in different directions |
| **Flags / status register** | Comparison, arithmetic, or control privilege status | Not all ISAs organize flags the same way |
| **Control / special registers** | Virtual memory configuration, privileges, interrupts, etc. | Usually subject to access permission restrictions |

Do not confuse **PC** with a variable named `pc` in a user program: the PC is part of the machine instruction execution state; a Python variable `pc` in a simulator merely **models** it.

### 3.3. ALU and control unit

The **Arithmetic Logic Unit (ALU)** performs basic arithmetic/logic operations as designed. The **control unit** coordinates fetching instructions, recognizing operations, and sending control signals along data paths.

Not all CPUs decode each instruction bit directly into a fixed sequence of micro-operations; there are multiple implementation techniques such as **microcode, hardwired control, decoding into micro-ops**, and hybrid approaches.

### 3.4. Main memory and I/O

Main memory holds the bytes/words of the program and data at runtime. I/O devices provide communication paths with **files, displays, keyboards, disks, networks, and other devices**.

I/O can occur via dedicated instructions, **memory-mapped I/O**, the operating system, or controllers. A Python program calling `print` does not travel straight from the line of code to the screen in a single hardware step.

## 4. How is memory addressed and how are bits stored?

A memory model can be viewed as a mapping:

\[
M:\mathrm{Address}\to\mathrm{StoredValue}.
\]

An address identifies a **logical location** that can be read/written according to machine conventions. The stored unit can be a byte or a word depending on the model.

### 4.1. Byte-addressable memory

In many common ISAs, an address points to **one byte**. Multi-byte data types occupy one or more consecutive addresses.

~~~text
Byte address   1000   1001   1002   1003   1004 ...
               +------+------+------+------+------
Content        | 12   | 34   | 56   | 78   | ... |
               +------+------+------+------+------
~~~

If the four bytes `12 34 56 78` are read as a 32-bit integer, the numeric value depends on **endianness** and type interpretation.

- **Big-endian:** the most significant byte usually has the lowest address.
- **Little-endian:** the least significant byte usually has the lowest address.

Arithmetic value, bit representation, byte order, and **the address of a variable in source code** are four things that must be distinguished.

### 4.2. Word-based addressing of the simulated machine

To make tracing easy, we will create a simulated machine with:

- Memory of **4,096 locations**, addressed from 0 to 4095.
- Each location holds **one 16-bit word**.
- Each instruction in this model **occupies exactly one word**.

Therefore, `PC = 7` points to **word number 7**, not byte address 7. This is a **convention of our toy machine** and should not be used to infer properties of ARM/x86/RISC-V.

### 4.3. A memory location does not inherently carry an "instruction tag" or "data tag"

If a word contains:

~~~text
0101 0000 0000 0011
~~~

then the bit sequence by itself does not tell the user whether to treat it as:

- The simulated instruction `LOADI 3` in the encoding we are about to define.
- An unsigned 16-bit integer with value \(0x5003\).
- Two bytes of a different format.

**How the processor uses and decodes the data determines its meaning.** In real systems, memory page permissions, data types, alignment, and instruction sets impose additional constraints.

## 5. Instruction Set Architecture (ISA): the contract between software and hardware

An **Instruction Set Architecture (ISA)** defines what machine-code programmers or low-level software can rely on: instructions, visible registers, encoding, memory access, control flow, and other execution rules.

Conceptual example:

~~~text
LOAD   R1, [address]   ; read from memory into register
ADD    R1, R2          ; add
STORE  [address], R1   ; write to memory
JUMP   label           ; change execution position
~~~

The lines above are only **hypothetical assembly**. Real ISAs may be load/store or allow operators to work directly with memory, have variable instruction widths, or use different conditional formats.

### 5.1. Opcode and operand

An instruction usually needs the following information:

- **Opcode:** which operation to perform?
- **Operand:** on which value, register, or address to operate?

Abstract instruction example:

~~~text
ADD R1, R2
    |   |
    |   +-- operand/source according to ISA rules
    +------ operand/destination according to ISA rules
~~~

Real instructions are encoded as bits. The decoder must know the **instruction format** before extracting the opcode and operand.

### 5.2. Assembly and machine code

**Assembly** is a symbolic notation for instructions close to the ISA. **Machine code** is the representation decoded by the CPU according to the ISA.

An assembler translates symbols such as `LOAD 200`, `JZ loop_end`, and labels into bit encodings/addresses according to the rules of that instruction set.

There is no rule that each line of **high-level source code** corresponds to one machine instruction. A multiplication or function call can produce many instructions, or be optimized away without producing a separate instruction.

### 5.3. Instruction encoding has limits

If an instruction has a fixed length of \(16\) bits and uses \(4\) bits for the opcode, leaving \(12\) bits for an operand field, we have:

\[
2^4=16\ \text{representable opcodes},
\]

\[
2^{12}=4096\ \text{representable operand values}.
\]

This does not mean the machine must implement all 16 opcodes; unused codes may be treated as **invalid**.

## 6. Defining a 16-bit simulated machine for tracing

To avoid the complexity of a real ISA, we use a custom **accumulator machine**, abbreviated **M16**. All the following rules apply only to our learning examples.

### 6.1. M16 state

Each execution step has state:

\[
S=(PC,A,M,O,H),
\]

where:

- \(PC\): word address of the next instruction, from 0 to 4095.
- \(A\): unsigned **16-bit** accumulator register, from 0 to 65535.
- \(M\): 4096-word memory, each word 16 bits.
- \(O\): list of values output for observation.
- \(H\): halted flag, initially False.

For simplicity, `ADD` and `SUB` arithmetic are performed **modulo \(2^{16}\)**:

\[
A\leftarrow (A\pm M[a])\bmod65536.
\]

There is no carry flag, virtual memory, interrupts, or multiple threads. The illustrative programs use small numbers so they do not wrap around.

### 6.2. Instruction format

~~~text
 16-bit Word:

  15          12 11                            0
  +-------------+-------------------------------+
  | opcode: 4 b | operand / address: 12 bits    |
  +-------------+-------------------------------+
~~~

Each instruction fits in one word. For most instructions, the operand is a **word address**; for `LOADI`, it is an **unsigned immediate value**.

### 6.3. M16 instruction table

| Opcode (hex) | Mnemonic | Effect on state |
| --- | --- | --- |
| `0` | `HALT` | Set \(H=True\), stop |
| `1` | `LOAD a` | \(A\leftarrow M[a]\) |
| `2` | `STORE a` | \(M[a]\leftarrow A\) |
| `3` | `ADD a` | \(A\leftarrow(A+M[a])\bmod65536\) |
| `4` | `SUB a` | \(A\leftarrow(A-M[a])\bmod65536\) |
| `5` | `LOADI k` | \(A\leftarrow k\), with \(0\le k<4096\) |
| `6` | `JUMP a` | \(PC\leftarrow a\) |
| `7` | `JZ a` | If \(A=0\) then \(PC\leftarrow a\) |
| `8` | `OUT` | Append value \(A\) to list \(O\) |

Opcodes from `9` to `F` are **undefined**. For `HALT` and `OUT`, the operand field is ignored in this model; by convention we write 0 for readability.

### 6.4. PC update rules

At the start of a step, the CPU uses \(PC\) to fetch exactly one instruction word. By M16 convention:

1. If the instruction is a normal operation, **PC becomes PC+1**.
2. If the instruction is `JUMP a`, PC becomes `a`.
3. If the instruction is `JZ a` and `A=0`, PC becomes `a`; otherwise, PC increments by 1.
4. If `HALT`, execution stops; PC no longer affects behavior afterward.

We assume **all accessed addresses are valid** in the constructed program and stay within 0..4095. A complete simulator must handle invalid addresses, unknown opcodes, and halt conditions explicitly.

### 6.5. Encoding an instruction into bits

`LOADI 3` has opcode `5` = `0101` and operand 3 = `000000000011`:

~~~text
  0101 0000 0000 0011
  |--| |------------|
   5          3

  In hexadecimal: 0x5003
~~~

`STORE 100` has opcode `2` and address 100 = `0x064`:

~~~text
  0010 0000 0110 0100
  => 0x2064
~~~

Both are **16-bit words**. If `0x5003` is read as numeric data and not executed, its meaning is simply the integer `20483` under unsigned interpretation. **A bit sequence only becomes an instruction when fetched and decoded as an instruction of that ISA.**

## 7. First M16 example: computing 2 + 3 and storing in memory

Suppose we want to compute \(2+3\) and write the result to memory cell 101. Program:

~~~asm
; Illustrative assembly ONLY for the M16 simulated machine
00  LOADI 2       ; A = 2
01  STORE 100     ; M[100] = 2
02  LOADI 3       ; A = 3
03  ADD 100       ; A = 3 + M[100] = 5
04  STORE 101     ; M[101] = 5
05  HALT          ; halt
~~~

This is assembly presented with numbered lines for addresses; **M16 is not a commercial CPU with a built-in assembler**. Comments are not stored in executable instruction words.

### 7.1. Memory layout before running

~~~text
  Address  Content
  ------- --------------
      0    LOADI 2      (0x5002)
      1    STORE 100    (0x2064)
      2    LOADI 3      (0x5003)
      3    ADD 100      (0x3064)
      4    STORE 101    (0x2065)
      5    HALT         (0x0000)
      ...
    100    0             (initialized data)
    101    0             (initialized data)
~~~

Initial state:

\[
PC=0,\quad A=0,\quad M[100]=0,\quad M[101]=0,\quad H=False.
\]

### 7.2. Step-by-step instruction trace

| Step | PC before | Instruction | A after | M[100] after | M[101] after | Next PC |
| ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 1 | 0 | `LOADI 2` | 2 | 0 | 0 | 1 |
| 2 | 1 | `STORE 100` | 2 | 2 | 0 | 2 |
| 3 | 2 | `LOADI 3` | 3 | 2 | 0 | 3 |
| 4 | 3 | `ADD 100` | 5 | 2 | 0 | 4 |
| 5 | 4 | `STORE 101` | 5 | 2 | 5 | 5 |
| 6 | 5 | `HALT` | 5 | 2 | 5 | Halt |

After step 5:

\[
M[101]=5.
\]

That is the **postcondition** of the illustrative program. The sequence **load value, store intermediate, add, store result** clearly shows data flow in an accumulator machine.

### 7.3. Why must 2 be stored in `M[100]`?

M16 has only **one visible accumulator register A**. When executing `LOADI 3`, A no longer holds 2. Therefore, the program must place 2 elsewhere — memory cell 100 — so `ADD 100` can retrieve and add it.

A real CPU with multiple registers can hold two operands in two registers and add them without writing an intermediate value out to memory. **ISA structure affects instruction count and how algorithms are translated**, though it does not change the mathematical addition to be achieved.

### 7.4. What does M16 illustrate?

- Instructions and data share the same **word form in memory**.
- PC determines the **next instruction**.
- An instruction can read and write data.
- The CPU holds intermediate state in registers.
- The program stops when it encounters an instruction defined to halt.

One should not use M16's speed or instruction count to infer the speed of modern machines; it is a **reasoning tool**, not a benchmark.

## 8. The fetch–decode–execute cycle

A classic model of CPU operation is:

~~~text
    +------------------+
    |  FETCH           |
    |  Get instr @ PC  |
    +--------+---------+
             |
             v
    +------------------+
    |  DECODE          |
    |  Identify opcode |
    |  and operand     |
    +--------+---------+
             |
             v
    +------------------+
    |  EXECUTE         |
    |  Perform         |
    |  instr effect    |
    +--------+---------+
             |
             v
    +------------------+
    |  UPDATE STATE    |
    |  Registers, PC,  |
    |  memory, I/O     |
    +--------+---------+
             |
             +------> Next instruction / halt / interrupt
~~~

In M16, these steps can be described in pseudocode:

~~~text
while not halted:
    instruction = memory[pc]
    opcode = instruction >> 12
    operand = instruction & 0x0FFF

    next_pc = pc + 1

    if opcode == HALT:
        halted = true
    elif opcode == LOAD:
        accumulator = memory[operand]
    elif opcode == STORE:
        memory[operand] = accumulator
    ...
    elif opcode == JUMP:
        next_pc = operand
    elif opcode == JZ and accumulator == 0:
        next_pc = operand
    else if opcode unknown:
        raise invalid_instruction

    if not halted:
        pc = next_pc
~~~

This is **pseudocode for M16 semantics**, not a complete implementation; the `...` represents defined opcodes not copied out here. A real CPU does not run a software `while` loop like this to execute each of its own machine instructions.

### 8.1. FETCH — getting the instruction

The CPU uses the address from **PC** to fetch the instruction word from its memory/cache system. In the M16 model:

\[
IR\leftarrow M[PC].
\]

A real machine may fetch multiple bytes or multiple speculative instructions ahead; variable-length instructions may require multiple steps to determine instruction boundaries.

### 8.2. DECODE — distinguishing opcode and operand

For the word `0x3064`:

~~~text
hex  3       064
     |       |
     ADD     address 100
~~~

Decoding is only valid according to **M16's instruction table**. The same word in another ISA could be a different instruction or meaningless data.

### 8.3. EXECUTE — transforming state

For `ADD 100`:

\[
A'\leftarrow (A+M[100])\bmod65536.
\]

This instruction reads A and `M[100]` to produce a new value for A; it **does not write** `M[100]`. Therefore, analyzing "which instruction reads/writes which location" is a useful way to understand data dependencies.

### 8.4. UPDATE — choosing the next instruction

Sequential instructions typically advance PC to the next instruction, whereas jump instructions can select a different address. In M16, PC increments by 1 because **each instruction is exactly one word**. On x86 or many real ISAs, the instruction pointer typically advances by the **decoded byte length**, not always plus 1.

### 8.5. Why does this model not reflect modern pipelines?

Many CPUs can simultaneously **fetch one instruction, decode another, and execute micro-operations of a third**. There can also be branch prediction, out-of-order execution, and multiple cores. Nevertheless, an ISA usually defines an **observable architectural behavior** so software can reason in an order appropriate for a single execution thread.

The fetch–decode–execute model remains a good starting point for understanding **instruction semantics**, though it does not accurately describe cycle counts or every hardware circuit stage.

## 9. Control flow: why can a machine run `if` and `while`?

A program cannot express general algorithms if the processor only executes a fixed sequence of instructions independent of data. **Jump instructions** allow selecting the next address based on computation results.

### 9.1. Unconditional jump

In M16:

~~~asm
JUMP 20
~~~

sets `PC = 20`, causing the next instruction to be fetched from word 20. A jump instruction **does not require instruction 19 to have just run**; PC can select any valid address allowed by the ISA definition.

### 9.2. Conditional jump

~~~asm
JZ 12
~~~

means: if register A equals 0, PC becomes 12; otherwise, proceed to the next sequential instruction.

This is one way to realize selection:

~~~text
if A == 0:
    go_to(12)
else:
    execute_next_instruction()
~~~

### 9.3. A loop is controlling PC to return to an earlier position

A sequence with:

~~~text
check condition
    |
    +-- false --> jump past loop
    |
    +-- true  --> execute body
                    |
                    v
                 return to check
~~~

can represent a `while` loop. High-level source code hides address/jump details, but the CPU ultimately needs corresponding control effects or an execution mechanism with equivalent semantics.

## 10. Second M16 example: counting down 3, 2, 1

Problem rule: output 3, 2, 1 in order and then stop, without outputting 0. We set:

\[
M[200]=3,\qquad M[201]=1.
\]

Program:

~~~asm
; M16 - OUT appends A to the result list, not physical I/O
00  LOAD 200     ; A = 3
01  JZ 05        ; if A == 0 then halt
02  OUT          ; output current value
03  SUB 201      ; A = A - 1
04  JUMP 01      ; return to check
05  HALT

; Data:
200  3
201  1
~~~

### 10.1. Loop trace

| Point in time | A at `PC=1` | `JZ 05`? | Value `OUT`put | A after `SUB 201` |
| --- | ---: | --- | ---: | ---: |
| Pass 1 | 3 | Not taken | 3 | 2 |
| Pass 2 | 2 | Not taken | 2 | 1 |
| Pass 3 | 1 | Not taken | 1 | 0 |
| Pass 4 | 0 | Jump to `HALT` | None | Not subtracted |

Result:

\[
O=[3,2,1].
\]

### 10.2. Invariant and termination

At the start of each `JZ` check, starting from initial value 3:

- \(A\in\{3,2,1,0\}\).
- The list `O` contains the integers visited so far in descending order from 3 down to \(A+1\).

If \(A>0\), one pass executes `OUT`, and then `SUB` performs:

\[
A'\leftarrow A-1.
\]

Since A is a non-negative integer in these states and decreases on every pass that enters the body, it eventually reaches 0; `JZ` transfers to `HALT`.

Note: M16 uses modulo \(2^{16}\) arithmetic, so **subtracting from 0** produces 65535. The program avoids that case by checking `JZ` **before** subtracting. Moving the jump instruction's position could invalidate the termination argument.

### 10.3. Instruction order and off-by-one errors

If `OUT` is placed after `SUB`, the program could output 2, 1, 0 instead of 3, 2, 1. If `JZ` is checked after `SUB`, the program could skip a final value or cause arithmetic wraparound under a different configuration.

Tracing **PC, A, and O** helps catch boundary errors before optimizing or translating to another language.

### 10.4. Data controls flow

The instruction at address 1 does not change between iterations, yet **the value of A is modified by the instruction at address 3**. Hence the exact same instruction `JZ 05` initially **does not jump**, and on the final pass **jumps**.

This is the core of a general-purpose computer: **the same sequence of instructions can produce different execution paths depending on data and state**.

## 11. CPU state-transition model and program proofs

We can write one step of M16 as a transition relation:

\[
S\xrightarrow{\text{step}}S'.
\]

Here \(S=(PC,A,M,O,H)\). When \(H=True\), there are no more normal execution steps according to the machine definition.

### 11.1. Rule for an instruction

If \(PC=p\) and \(M[p]\) decodes to `LOAD a`, then:

\[
(p,A,M,O,False)
\longrightarrow
(p+1,M[a],M,O,False).
\]

If it decodes to `STORE a`:

\[
(p,A,M,O,False)
\longrightarrow
(p+1,A,M[a\mapsto A],O,False).
\]

The notation \(M[a\mapsto A]\) means the new memory **matches M at every address other than a**, while at a it holds value A.

### 11.2. Rule for a branch

For `JZ a`:

\[
PC'=
\begin{cases}
a,& A=0,\\
PC+1,& A\ne0.
\end{cases}
\]

Other components remain unchanged, according to the M16 model.

### 11.3. Connection to state machines and algorithms

An M16 program together with initial data generates a sequence:

\[
S_0,S_1,S_2,\ldots
\]

To prove that a program returns the right result, we can:

1. Specify the **precondition** on data/memory.
2. Specify the desired **postcondition**.
3. Argue that each step preserves an appropriate **invariant**.
4. Prove the program reaches `HALT` without looping forever, if **total correctness** is required.

Thus, the stored-program model does not merely explain machine structure; it also connects directly to **program correctness proofs** and **models of computation**.

### 11.4. Finite memory and finite states

M16 has a finite number of memory cells and finite data width, so **the set of possible states is finite** (though very large). If a program runs forever without halting and without encountering an error, sooner or later it will **repeat a state** in this deterministic model.

That does not mean it is easy to predict the halting time of every real program. Computability theory typically considers models with **hypothetically unboundedly expandable memory**, leading to results such as the **halting problem**, for which no general algorithm exists to decide all programs. One must not use M16's physical finiteness to deny theoretical results of other models.

## 12. ISA differs from microarchitecture and source code

Three layers are often confused:

| Layer | Question | Example |
| --- | --- | --- |
| **Source code / programming language** | How does the programmer describe the computation? | `total += item` in Python |
| **ISA** | What instructions and state does machine-level software see? | Add, load, branch on ARM/RISC-V/x86 |
| **Microarchitecture** | How does a specific CPU implement the ISA with circuits and pipelines? | Cache, decode, reorder buffer, execution units |

The same ISA can be implemented across multiple CPU generations with **different speeds, caches, and levels of parallelism**. A valid machine-code program under an ISA can run on many compatible CPUs, within the limits of feature versions and system environments.

### 12.1. One high-level statement is not necessarily one machine instruction

~~~python
total = sum(values)
~~~

This Python statement can lead to:

- Bytecode of a virtual machine/runtime semantics.
- Library function calls.
- A loop in the native code of the interpreter/library.
- Type checking, big integer incrementing, object management, etc.

Therefore, one cannot conclude **one line of Python = one CPU cycle** or **one machine instruction**.

### 12.2. "One cycle" is not "one instruction"

A pipelined CPU can complete multiple instructions per cycle under suitable conditions, or a special instruction can have multi-cycle latency. Cache misses, branch mispredictions, and memory communication can lengthen execution time.

The fetch–decode–execute model describes **the conceptual ordering of instruction semantics**, not a runtime formula \(T=\text{instruction count}\times\text{one cycle}\).

### 12.3. Instruction sets can vary by version

Within an ISA family, extensions such as vector instructions, atomic operations, or security features may exist only on certain CPUs. A binary using an extension instruction not supported by the target CPU may fail at runtime, even within the same architecture family.

Software design must distinguish **ISA semantic compatibility**, **OS/ABI environment**, and **specific hardware features**.

## 13. Von Neumann and Harvard: similarities, differences, and terminology

Two classic models:

### 13.1. Textbook von Neumann architecture

~~~text
            CPU
             |
      single access path
             |
       Shared memory
    [instructions + data]
~~~

The CPU accesses instructions and data from the same main memory model. If those accesses must share a single finite-bandwidth path, they can **compete for resources**.

### 13.2. Textbook Harvard architecture

~~~text
                 CPU
              /       \
  instruction access  data access
           |                |
      Instruction         Data
        memory           memory
~~~

The Harvard model separates the **instruction path/memory region** from the **data path/memory region**. This can allow instruction fetching and data access simultaneously, depending on the design.

### 13.3. Harvard does not mean "not reprogrammable"

A machine with a separate instruction space can still **load new firmware/programs** through an appropriate mechanism. "Separating instruction and data paths" is a memory organization property, not "instructions permanently hardwired in hardware".

### 13.4. Modified Harvard in modern machines

Many common CPUs use separate **instruction caches** and **data caches** at some levels, yet maintain a **unified address space and main memory** according to ISA/operating system rules.

~~~text
                  CPU
                /     \
           I-cache   D-cache
                \     /
             Shared lower memory
~~~

Therefore, classifying a modern machine as strictly "von Neumann" or "Harvard" with a single label is **oversimplified** unless specifying whether one means **main memory, cache, address space, or access ports**.

### 13.5. Von Neumann bottleneck

The term **von Neumann bottleneck** usually refers to the performance limitation when instructions/data must be transferred across finite interconnects and memory bandwidth. If the CPU computes very fast but does not receive data fast enough, it may have to wait.

Techniques such as caches, prefetching, vectorization, multiple memory channels, and changing data layout try to reduce access cost. They **do not eliminate all bandwidth or latency limits**; they change how those limits manifest.

## 14. Memory hierarchy: from registers to persistent storage

Modern computers do not have just a single "memory" with uniform latency. A common hierarchy:

~~~text
Faster, smaller, closer to processor
                 |
             Registers
                 |
             L1 cache
                 |
             L2 cache
                 |
           L3 / LLC cache
                 |
             Main memory
                 |
            SSD / HDD
                 |
       Remote / network storage
                 |
Slower in many cases, larger capacity
~~~

This diagram is conceptual: some CPUs do not have all cache levels, L3 may be shared across multiple cores, SSDs are not accessed by the CPU like a RAM cell, and remote services have their own I/O semantics.

### 14.1. Why are caches useful?

Two types of **locality** are commonly exploited:

- **Temporal locality:** recently used data/instructions are likely to be reused soon.
- **Spatial locality:** addresses near recently used data/instructions are likely to be accessed soon.

Sequential array scan example:

~~~python
def total(values: list[int]) -> int:
    result = 0
    for value in values:
        result += value
    return result
~~~

For data placed relatively close together in memory, sequential access can exploit **cache lines** and prefetching mechanisms. However, a Python list does not store `int`s in the same layout as a C array of type `int[]`; runtime overhead and object layout still apply.

### 14.2. Instruction cache and data cache

The instruction cache (I-cache) can store instructions frequently read by the CPU; the data cache (D-cache) can store data. A short loop typically reuses the same instructions, allowing the I-cache to perform effectively.

However, if a program modifies machine code in memory, it must follow the architecture/runtime's **synchronization rules between code writes and code execution**; one cannot assume the I-cache automatically sees all data writes immediately in the same way as the D-cache.

### 14.3. Cache misses and non-uniform cost

In a simple RAM model, `M[a]` is one read operation. In a real machine, a read may:

1. Find the data in L1.
2. Miss L1 and search L2/L3.
3. Have to fetch from RAM.
4. Encounter a page fault requiring operating system handling.

Latency depends on cache state, concurrent accesses, NUMA, memory type, and many other conditions. Hence **an ISA load instruction** does not have an invariant latency.

### 14.4. Why data structures matter

Comparing a contiguous array and a linked list:

~~~text
Array:
  [x0][x1][x2][x3][x4]
       elements adjacent

Linked list:
  [x0,next] ----> [x1,next] ----> [x2,next]
       nodes may be scattered in memory
~~~

Both can traverse \(n\) elements in \(O(n)\), yet differing locality can create significant performance gaps. This is the link between **data structures** and **memory architecture**.

## 15. Pipelining, out-of-order execution, and observable semantics

In M16, we described each step as "fetch done → decode done → execute done". A modern CPU can **overlap** multiple stages:

~~~text
Time step      1       2       3       4       5
Instr A      Fetch   Decode Execute Retire
Instr B              Fetch  Decode Execute Retire
Instr C                      Fetch  Decode Execute Retire
~~~

This is an illustration, **not a fixed cycle schedule** of a real CPU.

### 15.1. What does pipelining help with?

If each stage uses different hardware, multiple instructions can be processed **at different stages simultaneously**. That improves **throughput** under favorable conditions, though it does not necessarily reduce the **latency** of a single instruction.

Here, we must distinguish:

- **Latency:** time from start until a single operation produces its result.
- **Throughput:** number of operations completed per unit of time.

A CPU can have high throughput even when each RAM load has high latency.

### 15.2. Data dependencies (data hazards)

~~~text
Instr 1: R1 <- R2 + R3
Instr 2: R4 <- R1 * 2
~~~

Instruction 2 needs **the result from instruction 1**. Hardware must ensure instruction 2 does not use the old R1 value in violation of semantics. Some CPUs use forwarding/bypassing, scheduling, or stalling.

### 15.3. Branches and branch prediction

When encountering a conditional instruction, the CPU may not immediately know the next address. **Branch prediction** speculates to keep the pipeline busy. If the prediction is wrong, speculative work may have to be discarded and execution continues along the correct path.

This explains why performance also depends on **control-flow patterns**, not just the number of additions.

### 15.4. Out-of-order execution does not mean program semantics are reordered

A CPU may execute some micro-operations **out of machine-code order** as long as it preserves the behavior required by the ISA and memory model. Distinguish between:

- **Internal execution order** chosen by hardware.
- **Architectural order/effects** the program is allowed to observe.
- **Observed order across threads** under a memory model.

A single-threaded sequential model is the starting point for proving algorithms; multi-threaded programs require additional **atomic, ordering, and synchronization** rules.

### 15.5. Speculative execution and security

Some speculative execution techniques can create **microarchitectural side effects** on caches and internal resources even when instructions are not committed as architectural results. This forms the basis of certain **side-channel** classes. It does not mean programs are allowed to receive blatantly wrong register results under the ISA contract; the issue lies in **information unintentionally leaking through timing and hardware state**.

In this introductory lesson, simply remember that **ISA semantics and microarchitectural characteristics are two different layers**.

## 16. From source code to instructions in memory

Programmers do not usually write instruction words like `0x5003` directly. A typical compilation workflow:

~~~text
High-level source code
      |
      v
Compiler / front-end
  parse, type-check, analyze
      |
      v
Intermediate Representation (IR)
  optimize, transform
      |
      v
Machine code / assembly generation
      |
      v
Assembler / object file
      |
      v
Linker
  combine code and library references
      |
      v
Executable / shared library
      |
      v
OS loader / runtime
  map memory, set up state
      |
      v
CPU executes instructions
~~~

This path is **one common case**, not a mandatory law. JIT compilers, interpreters, firmware, ahead-of-time compilation, and dynamic linking may split steps differently.

### 16.1. What does a compiler do?

A compiler translates code in a source language into another representation according to **semantic rules**. It can:

- Parse syntax and name scopes.
- Perform type checking.
- Optimize computations without changing observable results under the contract.
- Select ISA instructions and register usage.
- Emit code to call libraries/runtime.

One cannot deduce **one line of C = one machine instruction**. Given the same source code, two compilers or two optimization modes may emit different machine code while still satisfying valid program semantics.

### 16.2. Assembler and linker

An assembler turns instruction mnemonics and labels into **machine code along with linking information**. A linker combines sections from multiple object files, resolves references, and creates a loadable form according to the system format.

Simple example:

~~~c
int add(int a, int b) {
    return a + b;
}
~~~

On an ISA with suitable registers, the compiler may emit a few instructions to take arguments, add, and return the result. The **calling convention/ABI** governs conventions for passing parameters, receiving results, and preserving certain registers.

### 16.3. Relocation and unknown-ahead-of-time addresses

While compiling a single module separately, the compiler typically does not yet know the **final address** of every function or data item. The linker/loader can handle **relocations** or relative addressing mechanisms so the program runs when mapped at suitable addresses.

That explains why addresses in source code or object files are not necessarily the final virtual addresses in a process.

### 16.4. A program is not just code

An executable file may contain or reference:

- Executable code.
- Read-only data.
- Initialized data.
- Size metadata for uninitialized data.
- Symbol/relocation tables.
- Metadata for the loader, debugger, or runtime.

How these components are organized depends on the **binary format and operating system**.

### 16.5. A "loaded" program does not necessarily reside in one contiguous block

The operating system can map segments of an executable into **different virtual address regions** with corresponding access permissions. Pages can be loaded on demand.

One should not imagine the loader always reads the whole file and copies bytes from address 0 to a fixed RAM location.

## 17. The operating system creates an environment for the program to run

When a user starts an application, the operating system (OS) may:

1. Identify the program format and execution requirements.
2. Create or prepare a **process / address space**.
3. Map code, data, and required libraries.
4. Set up the stack, startup arguments, environment, and runtime context.
5. Configure memory permissions, protection mechanisms, and resources.
6. Set the context so the CPU starts at the appropriate **entry point**.

This is a high-level model; exact ordering and mechanisms differ across Windows, Linux, macOS, embedded OSes, and runtimes.

### 17.1. Process and thread

- A **process** is typically a unit of resources and address space in the OS model.
- A **thread** is an execution stream within a process context; threads of the same process usually share many memory regions, yet have **separate register state and control stacks**.

Two ordinary processes have separate virtual address spaces. Two threads in the same process can access shared data objects concurrently. This is crucial when explaining **concurrency and memory**.

### 17.2. Each thread's program counter

If a process has three threads running different parts of code, it cannot be accurately described by **a single PC** for the entire process. Each execution context has its own next-instruction position and register state according to the OS/ISA model.

M16 has one PC because it intentionally models **a single simple sequential thread**.

### 17.3. Context switch

The OS can pause one thread and switch the CPU to another thread. To resume correctly, the system must preserve or restore the **necessary architectural state**, such as registers and the resumption location.

A scheduler step does not mean "restarting the program from scratch"; it is usually **switching context to resume a thread that already has state**.

### 17.4. Virtual addresses and physical addresses

An address used by a process is usually a **virtual address**. The memory management unit (MMU) and OS cooperate to map it to a physical memory region or appropriate storage mechanism:

~~~text
Process A: VA 0x1000 ---> physical page P
Process B: VA 0x1000 ---> physical page Q
~~~

Two processes can have the **same virtual address value** yet **not access the same physical page**. Conversely, the OS can also set up shared mappings.

### 17.5. Page fault

An address access can trigger a **page fault** so the OS can:

- Load or allocate a page on demand.
- Handle copy-on-write.
- Detect an invalid address region or permission violation.

Not every page fault is a programming bug: many page faults are handled normally. However, invalid accesses can lead to signals/errors such as a segmentation fault depending on the system.

### 17.6. ASLR and non-fixed addresses

**Address Space Layout Randomization (ASLR)** can vary the mapped locations of code and data regions across runs, making certain bug-exploitation techniques harder.

Therefore, **runtime address values** are not durable business IDs and must not be written into configuration files as "function addresses that never change".

## 18. Process memory layout: text, data, heap, and stack

A model describing a process image:

~~~text
Virtual address space (not to scale, order not fixed)

    +--------------------------------------+
    | Stack of one or more threads         |
    +--------------------------------------+
    | Memory mappings / shared libraries   |
    +--------------------------------------+
    | Heap / dynamic allocation region     |
    +--------------------------------------+
    | Data / BSS / static data             |
    +--------------------------------------+
    | Read-only data                       |
    +--------------------------------------+
    | Text / executable code               |
    +--------------------------------------+
~~~

Region placement, stack/heap growth directions, and access permissions depend on the platform. A multi-threaded process can have **multiple stacks**.

### 18.1. Text segment

The **text** region usually contains machine code and is mapped with appropriate permissions so the CPU can **fetch and execute instructions**. Under common protection policies, user programs are not allowed to modify it directly at will.

### 18.2. Read-only data

String constants or data tables may reside in a read-only region. Not every constant in source code necessarily gets its own memory cell: the compiler may embed it directly into instructions or optimize it away.

### 18.3. Data/BSS

In common executable formats, initialized static data and static data without explicit non-zero initialization in source code can be represented in different regions/sections. `BSS` typically describes **zero-initialized data capacity** that does not require storing a full sequence of zero bytes in the executable file.

These section names should not be viewed as **mandatory structures of every language**.

### 18.4. Heap

The heap is a concept for dynamically allocated regions whose lifetimes are not always tied to a single function call. In many garbage-collected runtimes, objects are allocated and reclaimed according to runtime mechanisms.

~~~python
def build_courses():
    courses = [{"id": "CS-101"}, {"id": "CS-102"}]
    return courses


catalog = build_courses()
assert len(catalog) == 2
~~~

The list and dicts can still be accessed after the function call finishes. **The scope of the name `courses`** is not the same as **the lifetime of the object it references**.

### 18.5. Stack and function calls

A stack frame can hold the return address, temporary state, and data to be restored. Example:

~~~text
main()
  -> handle_request()
       -> calculate_score()
            -> validate_answers()
~~~

The return order generally follows **last in, first out (LIFO)**. However, compilers can use registers, inline functions, or perform optimizations such that **no physical stack frame exists** for every source function.

### 18.6. Stack overflow and heap exhaustion

Too-deep recursion can exceed stack or runtime limits. Allocating too many objects can exhaust memory or configured limits. These two failure types differ in mechanism and symptoms, even though both relate to resources.

In Python, a `RecursionError` can be raised when exceeding the runtime-controlled recursion depth. That does not prove all recursion is safely guarded in every environment and C extension.

## 19. Peripheral devices, interrupts, and system calls

In M16, `OUT` merely appends A to the result list \(O\). A real machine must interact with devices, the operating system, or system software to output content to a screen, file, or network.

### 19.1. Memory-mapped I/O

Some designs map **device control registers** into an address range, so the CPU uses read/write operations that look similar to memory access. However, those addresses have **special side effects** and do not necessarily behave like ordinary RAM cells.

For example, writing a value to a device register might request data transmission or trigger I/O. One must not assume every address is RAM or can be cached like ordinary data.

### 19.2. Interrupts and exceptions/traps

When an event requires handling, the CPU/OS can transfer control to a **handler**:

- A device signals I/O completion.
- A timer signals scheduling is needed.
- An instruction raises an exception due to an invalid access.
- A program invokes a mechanism to transition to OS mode.

The concepts **hardware interrupt**, **synchronous exception/trap**, and **software signal** are related but not identical. Names and handling order depend on the ISA/OS.

### 19.3. System call

Applications usually do not directly have permission to manipulate every device or page table. They request OS services via **system calls** with defined interfaces.

For example, `open`, `read`, `write` in a program can be translated by libraries/runtimes into appropriate OS calls. A line:

~~~python
print("Xin chào")
~~~

may involve runtime buffers, character encoding, stream write operations, and many other layers, rather than a single machine instruction called "PRINT".

### 19.4. DMA and I/O without the CPU copying every byte

**Direct Memory Access (DMA)** allows capable devices/controllers to exchange data with memory under system coordination without requiring the CPU to execute a separate copy instruction for **every byte**.

That does not mean the CPU is uninvolved in I/O: it may still configure the operation, prepare buffers, handle permissions, synchronize caches, and receive completion notifications.

### 19.5. From an instruction to a network request

~~~text
Application
   |
   v
Networking library / socket API
   |
   v
OS networking stack
   |
   v
Driver / NIC
   |
   v
Packets over the network
~~~

A request can suffer timeouts, packet loss, duplication, or uncertain outcomes at the remote end. **An instruction sequence on one CPU** does not by itself guarantee a network operation completes successfully.

## 20. Instructions and data are both bits: security implications

The ability to encode instructions as bits makes computers flexible, but also forces systems to distinguish **untrusted data** from **executable code**.

### 20.1. An important protection principle

Modern operating systems and hardware typically support memory permissions such as:

- **R**: read.
- **W**: write.
- **X**: execute.

A common policy is **W^X** — avoiding having the same region simultaneously **writable and executable**. Features such as **NX/execute-disable** can mark data pages as non-executable.

This does not contradict stored-program computing: instructions **are still stored as bytes/words in memory**, but **access permissions** restrict who can modify or execute them.

### 20.2. Data must not become trusted instructions on its own

If an application directly takes a user string and **concatenates it into an expression to execute** in shell, SQL, or a dynamic language, it can turn data into unintended **control syntax**.

Example of a safety principle, not an exploitation guide:

~~~python
# Do not construct executable commands by arbitrarily concatenating user data.
# Use parameterized APIs and escaping/validation mechanisms
# appropriate to the exact context (SQL, shell, template, ...).
~~~

**Injection** in SQL or shell does not require data to become direct CPU instructions; the problem is that **data is interpreted as code/syntax in another language layer**.

### 20.3. Code files and origin verification

The fact that a file can be loaded as an executable does not prove it is trustworthy. Systems need appropriate mechanisms to check **permissions, integrity, provenance, signatures, or update processes** depending on risk level.

A software update is **changing the instructions the machine will execute**, so it must be treated as a change capable of affecting all data and resources the program has permission to access.

### 20.4. Self-modifying code and JIT

In some environments, software can generate machine code at runtime, such as a **JIT compiler**, or have mechanisms to update code. Doing so must obey rules:

- Allocate/map an appropriate region.
- Write code content with appropriate permissions.
- Perform instruction cache synchronization steps if required by the architecture.
- Transition to necessary permissions/protection states before execution.

One cannot assume "just writing bytes into RAM and pointing PC there" is valid on every system. That is **a difference between the abstract stored-program model and real-machine protection**.

## 21. Multi-core CPUs and correctness of shared state

M16 has only one accumulator and one PC. Modern machines can have multiple cores, multiple threads, and multiple cache levels; two threads can operate on the same shared object.

### 21.1. A lost-update bug

Suppose a completion counter starts at 0. Both threads want to increment it:

~~~text
Thread A               Thread B
--------               --------
read counter = 0
                       read counter = 0
compute 1
                       compute 1
write counter = 1
                       write counter = 1
~~~

The final result is 1 rather than 2. **A single line `counter += 1` does not automatically carry a multi-threaded atomicity guarantee across all languages/runtimes**.

### 21.2. Atomicity, visibility, and ordering

Three factors must be distinguished:

- **Atomicity:** an operation is observed as an atomic unit under the contract.
- **Visibility:** when one thread sees another thread's updates.
- **Ordering:** the observable ordering relationship between operations.

CPUs have caches and can execute out of order; programming languages/ISAs define a **memory model** to build synchronization guarantees.

### 21.3. A synchronization example in Python

~~~python
import threading


class CompletedCounter:
    def __init__(self):
        self._value = 0
        self._lock = threading.Lock()

    def add_one(self) -> None:
        with self._lock:
            self._value += 1

    def get(self) -> int:
        with self._lock:
            return self._value


counter = CompletedCounter()
counter.add_one()
assert counter.get() == 1
~~~

If all threads access **the same instance** through this lock interface, incrementing and reading are protected within the process boundary. `threading.Lock` **does not automatically synchronize** data across separate processes or different machines.

### 21.4. Databases and persistent data

If learning progress is stored in a database, two requests may go through **two different web processes**. Invariants must be protected at the storage source, for example:

- Unique constraint on the learner–lesson pair.
- Transactions.
- Conditional updates.
- Conflict control and appropriate retries.

One cannot use a local mutex inside a single process to ensure consistency for an entire distributed system.

### 21.5. Sequential models remain useful

When checking a single isolated thread, we still use the idea:

\[
\text{instruction}+\text{state}\longrightarrow\text{new state}.
\]

With multiple threads, add **interleavings of state transitions and synchronization rules**. In distributed systems, add **messages, latency, failures, and uncertain states**.

## 22. Performance: counting instructions is not enough, yet it is a starting point

On M16, we can count executed instructions. For example, the \(2+3\) program in section 7 executes **6 instructions**, including `HALT`.

The countdown program in section 10 has:

- 1 initial `LOAD` instruction.
- 3 full passes of the 4 instructions `JZ, OUT, SUB, JUMP`.
- 1 final `JZ` jumping to `HALT`.
- 1 `HALT` instruction.

Therefore, the total executed instructions in the model:

\[
1+3\cdot4+1+1=15.
\]

Instruction count differs from **source line count**, and two programs with the same output can require different numbers of instructions.

### 22.1. Commonly used CPU time estimation formula

In a simple performance model:

\[
T_{\mathrm{CPU}}
\approx
\frac{N_{\mathrm{instructions}}\cdot CPI}
{f_{\mathrm{clock}}},
\]

where:

- \(N_{\mathrm{instructions}}\): number of ISA instructions executed under the specified counting rule.
- \(CPI\): average CPU cycles per instruction under the considered conditions.
- \(f_{\mathrm{clock}}\): clock frequency, if it can be treated as roughly stable over the measurement interval.

CPI is not necessarily a constant for every program: branches, cache misses, parallelism, and data patterns all affect it. The formula also does not directly account for **I/O wait time outside the CPU** or frequency-scaling effects.

### 22.2. Algorithmic complexity and real machines

Scanning \(n\) elements can have time complexity \(\Theta(n)\) under a constant-operation model. Yet if every element triggers a network query, real latency grows with **I/O cost**.

A hash lookup may have expected \(O(1)\), yet one must still consider **hashing, caches, key size, and collisions**.

Big-O answers "**how does cost grow with input size** in a model?", not "**how many milliseconds does this snippet run on this CPU?**".

### 22.3. Memory bandwidth and latency

Suppose an algorithm must read \(B\) bytes sequentially from RAM, with effective sustained bandwidth \(R\) bytes/second. In a data-transfer-bound situation, an ideal lower bound is:

\[
T\gtrsim \frac{B}{R}.
\]

This is not an exact prediction for every program due to caches, compression, parallelism, overhead, and other factors; it simply emphasizes that **you cannot process data faster than the rate at which data arrives at the processing unit**.

### 22.4. Optimize by data, not just by instructions

For a learning platform, instead of reading each lesson via a separate request:

~~~python
for lesson_id in lesson_ids:
    lesson = repository.find_one(lesson_id)
    ...
~~~

one can use an interface that queries **many lessons at once** if appropriate:

~~~python
lessons = repository.find_many(lesson_ids)
~~~

Reducing round-trips can help far more than optimizing a CPU addition. However, one must define **result ordering, missing IDs, duplicate IDs, batch limits, and access permissions** to preserve correctness.

## 23. Interpreters, bytecode, and virtual machines: still stored programs

Not all Python, Java, or JavaScript code is loaded as **direct CPU instructions** of the application.

### 23.1. A virtual machine layer

~~~text
Python source code
       |
       v
Bytecode / runtime structures (implementation-dependent)
       |
       v
Interpreter / runtime
       |
       v
Machine code of the runtime itself
       |
       v
Physical CPU
~~~

In an implementation like CPython, the runtime may compile source code into **bytecode**, then execute it using a virtual machine and native code of the runtime/libraries. That bytecode is not automatically the x86 or ARM instruction set.

### 23.2. Is an "interpreter" a non-stored-program machine?

No. An interpreter is itself **a program** with machine instructions running on the CPU. It reads the representation of the target program and performs the corresponding behavior.

There are two layers here:

1. **The physical machine** executing instructions of the interpreter/runtime.
2. **The abstract machine** that the interpreter simulates or implements for the bytecode/language.

Having an interpreter layer **does not change the principle** that the physical CPU is executing stored instructions.

### 23.3. JIT compilation

A **Just-In-Time compiler** can translate part of bytecode or intermediate representation into **machine code while the program is running**, so the CPU executes that code directly under chosen conditions.

A JIT must obey memory permissions, lifetime of code regions, and proper synchronization mechanisms. It may also need to fall back to a general execution path if optimization assumptions no longer hold.

### 23.4. Containers and system virtual machines

A typical **container** shares the host operating system's kernel; it does not add a new physical CPU. A **system virtual machine** can emulate/virtualize hardware and run a guest OS.

Whether running natively, in a container, or in a VM, computations are ultimately implemented by **hardware or an emulation layer** under an execution model. One must not equate a **language virtual machine** like the JVM with a **system virtual machine** running a guest OS.

## 24. Case study: grading a quiz on a learning platform

Let us connect the layers with a practical scenario: a learner submits answers, the server computes the score, and saves the result.

### 24.1. Algorithm at the business level

Illustrative rules:

- There are \(n\) questions.
- Each correct answer gets 1 point.
- Incorrect or blank answers get 0 points.
- The system returns the number of correct answers and stores the result according to defined policy.

A pure scoring function:

~~~python
def count_correct(
    submitted: list[str | None],
    expected: list[str],
) -> int:
    if len(submitted) != len(expected):
        raise ValueError("Answer count does not match")

    total = 0
    for answer, correct_answer in zip(submitted, expected):
        if answer == correct_answer:
            total += 1
    return total


assert count_correct(
    ["A", None, "C"],
    ["A", "B", "C"],
) == 2
~~~

The function clearly presents the steps **read elements, compare, and update counter**. With \(n\) questions and assuming string length/comparison is appropriately bounded, time is \(\Theta(n)\) and auxiliary memory is \(O(1)\) in the simple model.

### 24.2. From function to executable instructions

Depending on language and runtime, `for` can turn into:

1. Preparing an iterator or index.
2. Fetching a pair of values.
3. Comparing.
4. Branching if unequal.
5. Incrementing the counter if equal.
6. Jumping back to fetch the next element, or exiting when finished.

At the CPU level, corresponding steps are realized by **machine instructions** or by a runtime using those machine instructions. A CPU does not directly understand Python's `for` keyword as source syntax.

### 24.3. From HTTP request to data in RAM

~~~text
Learner submits answers
        |
        v
Network device / OS
        |
        v
Web server / framework
        |
        v
Parse JSON / validate data
        |
        v
Application calls count_correct(...)
        |
        v
Create result and prepare to write data
        |
        v
Database transaction
        |
        v
HTTP response
~~~

At each layer, data can be **copied, transcoded, wrapped in new objects, or shared by reference**. One cannot assume a variable named `answers` is **a single RAM region** spanning browser, server, and database.

### 24.4. Protecting trust boundaries

`expected` — the answer key — must be fetched from a **trusted server-side source** with proper access control. Never trust `expected` sent by the learner as a way to self-define the correct answers.

Correct scoring in a pure function **does not prove** the whole workflow is secure. Also needed are:

- Session authentication.
- Attempt limits.
- Deadline checks.
- Duplicate-submission prevention rules.
- Read/write authorization.
- Transaction and concurrency handling.

### 24.5. Result state has multiple milestones

~~~text
Score computed in RAM
          |
          v
Write command sent
          |
          v
Committed in DB
          |
          v
Response sent
          |
          v
Client received response
~~~

These milestones are not equivalent. If the client times out after commit, **the score may already be saved** even though the learner did not see a success message.

A design can use an **attempt ID**, unique constraint, and result-lookup API to avoid unintentionally grading/saving twice when a request is retried.

### 24.6. Connection to stored-program computing

The server does not need separate hardware for each quiz: **the same grading program** reads different question/answer data, executes branches/loops, and saves results. Machine code sits in executable regions of the process; business data sits in RAM, cache, or the database across different layers.

Understanding the stored-program model helps separate **algorithm**, **CPU instructions**, **state management**, and **business guarantees** instead of lumping everything into a "grading function".

## 25. How to observe and test a running program

### 25.1. Tracing PC and registers

For M16, a **single-step simulator** only needs to display:

~~~text
Step #:
  PC before
  Encoded instruction word
  Decoded opcode / operand
  Accumulator before / after
  Memory cells changed
  Output appended
  PC after / halted
~~~

Such a log helps find:

- Jumps to the wrong address.
- Data read before initialization.
- `STORE` writing to the wrong memory cell.
- `JZ` condition placed in the wrong spot.
- Loops failing to decrement a counter variable.

### 25.2. Breakpoints and single stepping

A debugger for real programs typically allows setting **breakpoints**, stepping instruction by instruction, and inspecting the stack, variables, registers, or disassembly depending on the tool and permissions.

However, when the compiler optimizes aggressively:

- A source variable may reside in a register or be optimized away.
- Source lines may not map one-to-one to instruction addresses.
- A function call may be inlined.

If a debugger reports a variable as `optimized out`, one should not immediately conclude the **source code is wrong**; one must understand how the compiler organizes machine code.

### 25.3. Disassembler

A disassembler interprets machine-code bytes into instruction symbols according to an ISA and address layout. However, it **does not automatically reconstruct original source code**, variable names, or initial business intent.

A byte sequence may not be executable code, and decoding from a **misaligned address mid-instruction** (for variable-length ISAs) can yield different output. Context about binary format and entry point is required.

### 25.4. Profilers and performance

If you want to know which part is slow:

1. Measure actual elapsed time using an appropriate method.
2. Identify the CPU, I/O, database, or network portion.
3. Use a profiler to find time-consuming operations or allocations.
4. Propose a change.
5. Verify correctness and re-measure.

ISA instruction count and CPU time are useful in some cases, yet **insufficient** when the main cause is thousands of database or network queries.

### 25.5. Error testing and limits of observation

An M16 program running correctly with input `3` does not prove its loop is correct for all values from 0 to 65535. You must test:

- Value 0.
- Value 1.
- Maximum threshold of the immediate field.
- Valid start/end addresses.
- Modulo wraparound behavior on overflow.
- Invalid opcodes and inaccessible memory regions if the simulator defines errors.

In real applications, you must also test **access permissions, concurrency, transactions, timeouts, and edge-case data**.

## 26. Misconceptions to avoid

| Misconception | Why it is inaccurate | More useful understanding |
| --- | --- | --- |
| "Programs exist only on disk." | The CPU needs instructions fetchable via the memory system at runtime. | Distinguish binary file from loaded/mapped process image or firmware. |
| "Data and instructions are both bits so all data is executable." | ISA and memory permissions decide how bytes are accessed/decoded. | Bits only have meaning in context. |
| "The CPU directly understands Python `for`." | Python usually uses bytecode/interpreter or compiled forms. | Source code goes through translation/runtime layers. |
| "Every machine instruction always takes one cycle." | Pipelines, caches, latency, and throughput vary. | Use performance models and measure in practice. |
| "PC always increments by 1." | Instructions can vary in length, and branches change the address. | PC advances by ISA rules and control flow. |
| "Every CPU has one IR and one ALU." | Microarchitectures may have multiple units/pipelines. | Single IR/ALU is a teaching model. |
| "Von Neumann means modern machines lack separate I-caches." | Many CPUs have separate instruction and data caches. | Distinguish main memory, caches, and access paths. |
| "Harvard means programs cannot be updated." | Firmware can be reloaded via appropriate mechanisms. | Separate instruction/data spaces do not mean permanently fixed code. |
| "Every variable name must have a RAM slot." | Compilers may use registers, eliminate variables, or use object references. | Separate name/value from implementation. |
| "Virtual address is the physical address." | MMU and OS provide mapping and protection. | Distinguish process address space from RAM. |
| "Memory is one uniform-latency region." | There are registers, caches, RAM, paging, and I/O. | Consider the memory hierarchy and locality. |
| "A page fault is always a program bug." | Some page faults are handled normally by the OS. | Check the cause and mapping permissions. |
| "Executing a `LOAD` instruction is always equally fast." | Cache hit/miss, contention, and paging affect speed. | Distinguish ISA semantics from latency. |
| "Two processes with the same virtual address share data." | Mappings are normally separate. | Sharing happens only when the system sets up shared mappings. |
| "One Python mutex protects all machines." | An in-process mutex does not replace DB transactions. | Synchronize at the true boundary of shared data. |
| "A timeout means the write did not execute." | The server may have committed while the response was lost. | Use idempotency/reconciliation. |
| "Multiple microservices mean multiple CPUs executing everything simultaneously." | Schedulers, hosts, containers, and resources interact complexly. | Distinguish software decomposition from physical hardware. |
| "One successful debugger run proves the program." | A single trace proves only one path on specific inputs. | Combine invariants, tests, and assumptions. |

## 27. Practice exercises with guided solutions

### Exercise 1 — Where do programs differ from data?

**Prompt:** M16 has word `0x5003`. When is it a `LOADI 3` instruction, and when is it simply the number 20483?

**Solution hint:** When PC points to that word and the M16 decoder treats it as an instruction, it is interpreted as opcode `5`, operand 3. When the program reads that word as unsigned numeric data, it is the value \(0x5003=20483\). **A bit sequence does not decide its own role.**

### Exercise 2 — Encoding an instruction

**Prompt:** In M16, encode `LOADI 7` into binary and hex.

**Solution hint:** Opcode `5` is `0101`, operand 7 is `000000000111`. Concatenated: `0101 0000 0000 0111`, which is `0x5007`.

### Exercise 3 — Encoding an address

**Prompt:** M16 has `STORE 100`. Opcode 2, operand 100. What is the hex word?

**Solution hint:** \(100=0x064\), so the instruction word is `0x2064`.

### Exercise 4 — Decoding a word

**Prompt:** M16 encounters word `0x3065` at PC. What instruction does it execute?

**Solution hint:** Opcode 3 = `ADD`, operand `0x065=101`. Thus the instruction is `ADD 101`, meaning \(A\leftarrow(A+M[101])\bmod65536\).

### Exercise 5 — PC after a regular instruction

**Prompt:** PC=10, instruction at address 10 is `LOADI 2`. What is the next PC?

**Solution hint:** 11, because M16 specifies one word per instruction and non-jump instructions increment PC by 1.

### Exercise 6 — PC after a jump instruction

**Prompt:** PC=10, A=0, instruction `JZ 20`. What is the next PC? What if A=1?

**Solution hint:** If A=0 then PC=20; if A=1 then PC=11. The branch condition depends on **the runtime value of A**, not the textual position of the instruction in the program.

### Exercise 7 — Tracing addition

**Prompt:** For the program in section 7, after executing `ADD 100`, what are A and `M[100]`?

**Solution hint:** A=5; `M[100]=2`. `ADD` reads cell 100 to add, without writing back to cell 100.

### Exercise 8 — Wraparound

**Prompt:** In M16, A=65535, `M[50]=1`, and `ADD 50` executes. What is the new A?

**Solution hint:** \((65535+1)\bmod65536=0\). This is **the modulo rule we defined for M16** and must not be blindly applied to every numeric type in every language.

### Exercise 9 — Iteration count

**Prompt:** If the data `M[200]=2` is modified in the countdown program of section 10, what is the list O?

**Solution hint:** `[2,1]`. `JZ` checks while A is 2 and 1 and does not jump; after two subtractions, A=0 and it halts before `OUT`.

### Exercise 10 — Condition before subtraction

**Prompt:** Why should the countdown program check A=0 before `SUB 201`?

**Solution hint:** To avoid subtracting 1 from 0 and wrapping around to 65535 under 16-bit modulo arithmetic, and to avoid outputting 0 when the specification only asks for 3, 2, 1.

### Exercise 11 — Separating instruction/data

**Prompt:** A Harvard machine has instruction memory separate from data memory. Can it still be a firmware-reprogrammable machine?

**Solution hint:** Yes, if the design provides an appropriate mechanism to update or load instruction memory. Separating access channels does not mean instructions are permanently hardwired.

### Exercise 12 — Stored-program and interpreters

**Prompt:** Python usually runs via bytecode/runtime. Is the CPU still executing a stored program?

**Solution hint:** Yes. The CPU executes the machine instructions of the interpreter/runtime; the runtime reads bytecode or program structures and implements their semantics.

### Exercise 13 — Caches and Big-O

**Prompt:** Two algorithms both scan \(n\) elements in \(O(n)\). Why can their speeds differ dramatically?

**Solution hint:** Data locality, cache miss count, object layout, vectorization, and overhead differ. Big-O describes growth with \(n\), not every hardware factor.

### Exercise 14 — Process addresses

**Prompt:** Processes A and B both read virtual address `0x1000`. Are they guaranteed to receive the same byte?

**Solution hint:** No. They normally have separate virtual-to-physical mappings. Only when an appropriate sharing mechanism exists can they access the same physical page.

### Exercise 15 — Page fault

**Prompt:** A valid access encounters a page fault. Does that prove the program has a bug?

**Solution hint:** No. The OS may need to load or allocate the page on demand. Only some page faults reflect invalid accesses or permission violations.

### Exercise 16 — Lost update bug

**Prompt:** Two threads both increment a counter from 0 yet the final value is 1. Why?

**Solution hint:** Both read 0, both compute 1, and then both write 1. Synchronization or atomic updates are needed at the shared boundary.

### Exercise 17 — Safety checks for code and data

**Prompt:** Why does the operating system mark a data region as **non-executable** even though programs are stored in memory?

**Solution hint:** Stored-program only requires that instructions be represented and fetchable/executable in permitted regions; **there is no requirement that every data byte be allowed to execute**. NX/W^X permissions help reduce security risks.

### Exercise 18 — Compiler and source code

**Prompt:** A C function has three local variables. Is machine code guaranteed to allocate three stack slots?

**Solution hint:** No. The compiler may use registers, inline, optimize away, or merge storage when semantics allow. Source code does not dictate a mandatory physical layout.

### Exercise 19 — Counting instructions

**Prompt:** How many instructions, including `HALT`, does the M16 program counting down from 3 in section 10 execute?

**Solution hint:** 15 instructions: 1 `LOAD` + 3 passes × 4 instructions + 1 final `JZ` + 1 `HALT`.

### Exercise 20 — From RAM data to persistent result

**Prompt:** The server computed the score in variable `score=8`. Can we already say "the score has been saved"?

**Solution hint:** Not yet. A value in RAM does not mean the score-writing transaction has committed; DB persistence, conflict handling, and contract responses may still be required.

### Exercise 21 — Timeout after commit

**Prompt:** The client receives no response after a score-saving request. Can it unconditionally resend and auto-increment the attempt count?

**Solution hint:** No. The server may have already committed. Use an attempt ID, idempotency, or a lookup/reconciliation API to avoid creating two unintended submissions.

### Exercise 22 — ISA and microarchitecture

**Prompt:** Two CPUs run the same machine code of an ISA, yet their runtimes differ. Does that contradict the ISA contract?

**Solution hint:** No. The ISA defines the **architectural behavior of instructions**, not that CPUs must have the same speed, caches, pipelines, or number of execution units.

### Exercise 23 — State-based testing

**Prompt:** An M16 simulator runs a looping program. What information should be logged to diagnose a bad jump?

**Solution hint:** PC before/after, instruction word, opcode/operand, accumulator before/after, modified memory cells, output, and halted flag.

### Exercise 24 — Real machines and the simple model

**Prompt:** Why is the statement "a CPU always performs fetch → decode → execute sequentially, finishing one instruction before fetching the next" inaccurate for many modern CPUs?

**Solution hint:** Pipelining, prefetching, branch prediction, and out-of-order execution allow **overlapping multiple stages**. However, software still relies on ISA semantics and the memory model to reason about behavior.

## 28. Checklist for understanding the stored-program model

~~~text
[ ] I can explain what stored-program means and its benefits.
[ ] I distinguish an executable file from running program state.
[ ] I know where the CPU, registers, memory, and I/O participate.
[ ] I understand PC selects the next instruction per the ISA.
[ ] I distinguish opcode from operand and address from value.
[ ] I know instructions and data can both be encoded as bits.
[ ] I do not equate "data is bits" with "all data is executable".
[ ] I know the LOAD, STORE, ADD, JUMP, and JZ instructions of the toy machine.
[ ] I can trace PC, accumulator, and modified memory cells.
[ ] I understand a loop is formed via jumps and data state.
[ ] I can state an invariant and termination condition for a small loop.
[ ] I remember M16 is word-addressed and do not generalize it to real ISAs.
[ ] I distinguish source code, bytecode, ISA, and microarchitecture.
[ ] I do not assume one source line equals one machine instruction or one cycle.
[ ] I understand the basic differences between von Neumann and Harvard.
[ ] I know caches and bandwidth can dominate performance.
[ ] I understand loaders, processes, threads, and virtual address spaces.
[ ] I do not confuse virtual addresses with physical addresses.
[ ] I understand code, data, stack, and heap are distinct regions/concepts.
[ ] I know programs interact with I/O through runtime/OS/devices.
[ ] I know read/write/execute permissions affect memory protection.
[ ] I do not treat a shared increment as atomic without guarantees.
[ ] I distinguish a result computed in RAM from a result committed in a DB.
[ ] I consider timeouts, retries, and idempotency for network operations.
[ ] I use traces/debuggers/profilers matched to the question being answered.
[ ] I verify both correctness and cost under an appropriate model.
~~~

**Conclusion:** The **stored-program** model enables a general-purpose computer to perform many tasks by storing **encoded instructions** and **data**, then using CPU state — especially the **program counter** — to choose which instructions to execute. The **fetch, decode, execute, and state-update** cycle is the foundational picture that helps explain assignment, branching, loops, and how algorithms turn into computer behavior.

However, the textbook model is not a complete replica of a modern machine: **compilers, runtimes, caches, pipelines, operating systems, virtual addresses, memory protection, and multithreading** introduce additional layers and constraints. A stored-program computer may compute accurately at the CPU level while the business process still fails if shared data is unsynchronized, a transaction has not committed, or a network response is lost. Understanding clearly **which instruction runs, which state changes, and which layer guarantees the result** is the bridge from computer architecture to reliable software design.
