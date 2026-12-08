# The Fetch, Decode, and Execute Cycle

> **Chapter:** Computers and Execution  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs run on CPUs, operating systems, memory, networks, databases, and real-world problems.

A line of code like `total = total + 1` looks simple. However, the CPU does not directly see the variable name `total` in the source program. After appropriate compilation or interpretation, the processor executes **instructions in the machine's instruction set**: fetching an instruction, recognizing which operation it requests, reading the needed operands, computing the result, and updating state. That process is commonly introduced as the **fetch–decode–execute cycle** (also called the *instruction cycle* in an introductory model).

For instance, with an abstract machine instruction `ADD R1, R2, R3`, the processor must know where the instruction resides, which bits encode addition, which registers are source and destination, which arithmetic circuit is controlled, and when the result is written back to the register. With a `JUMP` instruction, the key state change is instead the **next instruction address**, not necessarily an arithmetic result.

**Key takeaway right away:** "fetch–decode–execute" is **a model explaining CPU behavior according to its instruction set architecture**. Modern CPUs can fetch multiple instructions at once, decode multiple instructions, execute them out of order, and commit results through complex mechanisms. The basic model remains very helpful for understanding what a program **appears** to be doing sequentially, though it does not mean a machine instruction always passes through exactly three clock ticks or three separate circuits.

After this lesson, you will be able to:

1. Distinguish **source program, machine code, ISA, and CPU microarchitecture**.
2. Identify the roles of **PC**, **IR**, **general-purpose registers**, **ALU**, **control unit**, **memory**, and data paths.
3. Fully describe the steps **fetch**, **decode**, **execute**, **memory access**, **writeback**, and **next-instruction address selection**.
4. Trace small programs with `LOAD`, `ADD`, `STORE`, `SUB`, `BRANCH`, and `HALT`.
5. Explain why **PC does not always increment sequentially** on branches, function calls, exceptions, or interrupts.
6. Distinguish **instruction cycle**, **clock cycle**, and **latency/throughput**.
7. Explain principles of **pipelining**, data dependencies, branching, and cache effects in modern CPUs.
8. Understand how the **MMU**, memory permissions, exceptions, interrupts, and context switches connect the CPU to the OS.
9. Use **before–after state** and **invariants** to verify an execution step.
10. Connect the instruction cycle to compilation, real programs, peripherals, debugging, and security.

## 1. The big picture: what is the CPU doing when "running a program"?

In the stored-program computer model, instructions are encoded as bit patterns; a CPU reads instruction codes it understands and performs corresponding state transitions. An instruction sequence can:

- Compute on numbers in registers.
- Move data between memory and registers.
- Compare values, test conditions.
- Choose a new instruction address to branch.
- Request OS services or interact with devices through permitted mechanisms.

Introductory diagram:

~~~text
          MACHINE PROGRAM IN MEMORY
               [instr 0][instr 1][instr 2] ...
                         |
                         v
                 +----------------+
                 | FETCH          |
                 | Get instruction|
                 +----------------+
                         |
                         v
                 +----------------+
                 | DECODE         |
                 | Decode instr   |
                 +----------------+
                         |
                         v
                 +----------------+
                 | EXECUTE        |
                 | Perform op     |
                 +----------------+
                         |
                         v
              Write result / update PC
                         |
                         +------> proceed to next instruction
~~~

In a simple CPU, the three stages can be organized as sequential steps. In a **pipelined** CPU, while instruction A is executing, instruction B can be decoding and instruction C can be fetching. When explaining **the semantics of an instruction**, we can still analyze "where it is fetched from, what it means, and what updates it causes".

### 1.1. "Running a program" does not mean reading source lines one by one

A Python, C, or Java file contains characters and constructs of a **programming language**. A specific processor does not inherently understand all those syntaxes. A program must pass through an appropriate mechanism:

| Program form | How it relates to the CPU |
|---|---|
| C/C++ compiled for target architecture | Compiler/linker produces machine code; CPU executes those machine instructions |
| Typical Python program | An interpreter/runtime runs on the CPU; the runtime reads and executes Python/bytecode via its mechanism |
| Java bytecode | JVM can interpret or JIT-compile into machine instructions and execute |
| WebAssembly | Runtime verifies and executes or compiles the module into appropriate machine code |
| Assembly program | Assembler encodes mnemonics into machine code per ISA and syntax rules |

**Do not conflate two layers:** a `for` loop in Python may be processed by a runtime consisting of many machine instructions; it is **not** a universal CPU instruction named `FOR`.

### 1.2. A program works with state

We can describe part of a CPU's architectural state as:

\[
S=(PC,\ R,\ M,\ F,\ Mode,\ldots)
\]

where:

- \(PC\): information identifying the next instruction to process in the chosen model.
- \(R\): the set of register values.
- \(M\): memory contents observable by the program under the rules.
- \(F\): condition flags/status, **if the ISA has such flags**.
- \(Mode\): current execution mode or privilege level if applicable.

An instruction is a transition:

\[
\boxed{S_{k+1}=\operatorname{Step}(S_k,\ Instruction_k)}
\]

assuming the instruction is valid and no event requiring exception handling occurs. Not **every** instruction modifies every component: a register addition might modify only a destination register and PC; a memory store might modify a memory location; a jump modifies the control path.

## 2. Essential components in the CPU and memory system

An overview diagram:

~~~text
                      +---------------------------+
                      |            CPU            |
                      |                           |
                      | PC → [instruction fetch]  |
                      |            |              |
                      |       [IR/decoder]        |
                      |            |              |
                      | [register file] ↔ [ALU]   |
                      |            |              |
                      | [control unit]            |
                      +-------------|-------------+
                                    |
                      Cache / bus / memory interface
                                    |
                  +-----------------v----------------+
                  | Memory holding instructions/data |
                  +----------------------------------+
~~~

This is a **functional model**, not a signal pinout diagram of a specific CPU. Real CPUs may have multiple cores, multiple cache levels, separate load/store units, parallel decoders, multiple ALUs, and multiple queues.

### 2.1. PC — Program Counter

The **PC** is an architectural register or equivalent control state used to identify **an address in the instruction stream**. In a simple CPU model, PC points to **the instruction to be fetched**. Upon completing fetch, the CPU typically determines the next sequential PC from instruction length; branches can choose another address.

PC **is not a counter of instructions executed**, nor does it always increment by **1** after each instruction. If an ISA uses fixed 4-byte instructions, the next address is typically `PC+4`; with variable-length instructions, the increment depends on the decoded instruction's length.

### 2.2. IR — Instruction Register

In textbook models, the **IR** holds the machine instruction currently being decoded/executed. The decoder reads fields in IR to identify the operation type and operands. Many modern CPUs do not expose **a single IR register** as in introductory diagrams; instructions may reside across multiple internal buffers/queues in internal formats.

### 2.3. General-purpose registers

Registers such as `R0`, `R1`, `R2` hold temporary values, operands, and results. Register access is generally fast and fundamentally different from accessing DRAM through the memory hierarchy. An ISA may also have specialized registers for the **stack pointer**, **flags**, **link register**, **vector/SIMD**, or other purposes.

When writing `ADD R1,R2,R3`, we must know the **operand convention**: in this lesson, our simulated instruction means `R1 ← R2 + R3`, whereas real architectures and assembly syntaxes may put the **destination in a different position**.

### 2.4. ALU — Arithmetic Logic Unit

The **ALU** performs many arithmetic/logic operations such as addition, subtraction, AND, OR, XOR, bit shifts, and comparisons, depending on design. Multiplication, division, floating-point, or vector operations may use **specialized units**, not necessarily the same ALU.

### 2.5. Control unit

The **control unit** receives instruction/status information and coordinates data paths, computations, memory accesses, result writes, and next-instruction address selection. Depending on the CPU, it may use **hardwired logic** or **microcode** for part of its operation.

### 2.6. Memory, addresses, and transfer paths

Memory can store **machine instructions** and **data**. Accesses typically pass through **cache** levels, the memory management unit, and the load/store interface; fetching an instruction does not mean accessing DRAM directly every time.

Some introductory diagrams use:

- **MAR** (*Memory Address Register*): register holding the requested memory address.
- **MDR/MBR** (*Memory Data/Buffer Register*): register/buffer holding data transferred between CPU and memory.

MAR/MDR are **helpful concepts when describing memory cycles**, not an assertion that every commercial CPU has exactly two hardware or programmer-visible registers with those names.

## 3. ISA and machine code: under what contract does the processor "understand" instructions?

The **ISA** (*Instruction Set Architecture*) describes the interface machine code is allowed to use: instructions, encodings, architectural registers, data types, memory model, branch conditions, exceptions, and other rules.

**Microarchitecture** is how a specific CPU implements that ISA using circuits, pipelines, caches, and internal schedulers. Two CPUs can run the exact same machine-code program under the same ISA yet have **different pipeline lengths, ALU counts, access times, and performance**.

### 3.1. Assembly is not binary machine code

Example of abstract assembly syntax:

~~~asm
ADD R1, R2, R3
~~~

A real machine instruction is **a bit pattern** defined for a specific ISA. The assembler knows how to convert mnemonic `ADD`, register codes, and control fields into corresponding bytes. There is no single "ADD R1,R2,R3" bit pattern valid for **all** architectures.

### 3.2. What can instruction fields carry?

A machine-code format might contain:

~~~text
+-------------+--------------+--------------+--------------+
| opcode      | source regs  | dest reg     | immediate    |
+-------------+--------------+--------------+--------------+
  operation      sources       destination   const/offset
~~~

Or an instruction may use **PC-relative addressing**, an addressing-mode field, operand-size bits, and other fields. Some instructions take fewer than three operands; do not treat the illustration as a mandatory format.

### 3.3. Harvard and von Neumann architectures

The **von Neumann** model is commonly introduced with a **shared memory space** for instructions and data. The **Harvard** model separates instruction and data storage/paths in some manner. Modern CPUs may use **separate instruction and data caches** while retaining a **unified program address model** at the ISA/OS level.

Thus, one should not infer from "instructions and data share memory" that fetch and load always contend for one physical bus, or from separate caches that applications have two completely distinct address spaces.

### 3.4. Instruction size and updating PC

Suppose a **hypothetical ISA created specifically for this lesson** specifies that every instruction occupies **4 bytes**. If an instruction sits at address `0x0100`, the next sequential address is `0x0104`.

In a variable-length ISA, the CPU may need to know the **length of the instruction being fetched** before determining the next sequential address; an instruction at `0x0100` does not necessarily place the next instruction at `0x0104`.

## 4. Simulated CPU conventions for accurate tracing

To avoid confusing real architectures with illustrations, we **define an abstract machine** for the remaining examples:

| Property | Simulated machine convention |
|---|---|
| Registers | `R0` through `R7`, each holding a **32-bit signed integer**; examples do not overflow |
| PC | Byte address of the instruction **about to be fetched** |
| Instruction size | Every instruction is exactly **4 bytes** long |
| Memory | Byte-addressed mapping; examples load/store a 32-bit word at valid addresses |
| Execution order | One instruction completes before the next begins |
| Supported instructions | `LI`, `LOAD`, `STORE`, `ADD`, `ADDI`, `SUBI`, `JMP`, `BNEZ`, `HALT` |
| Result notation | `Rdest ← ...` or `M[address] ← ...` |
| Jumps | Absolute target address written in illustrative notation |
| Exceptions | Omitted in basic tracing; discussed separately later |
| Halt | `HALT` puts the machine in halted state, fetching no further instructions |

**Scope warning:** `LI`, `BNEZ`, and the other mnemonics here are **simulated assembly language**. Assuming every instruction is 4 bytes and can directly hold the written addresses is a **semantic-level convention**; we do not design real binary bit encodings for every address/immediate field in these examples. If you want to build a simulated CPU running actual bytes, you must additionally define consistent **opcodes, address bit widths, encodings, and alignment rules**.

### 4.1. Instructions and meanings

| Simulated instruction | State transition |
|---|---|
| `LI R1, #7` | `R1 ← 7` |
| `LOAD R1, [0x0200]` | `R1 ← M32[0x0200]` |
| `STORE [0x0200], R1` | `M32[0x0200] ← R1` |
| `ADD R1, R2, R3` | `R1 ← R2 + R3` |
| `ADDI R1, R1, #1` | `R1 ← R1 + 1` |
| `SUBI R1, R1, #1` | `R1 ← R1 - 1` |
| `JMP 0x0100` | `PC ← 0x0100` |
| `BNEZ R1, 0x0100` | If `R1 ≠ 0`, `PC ← 0x0100`; otherwise sequential PC |
| `HALT` | Stop executing instructions in the machine model |

`M32[address]` means a **32-bit value** stored starting at the specified byte address. The examples use properly aligned addresses and avoid overflow, so misalignment and overflow do not need handling yet.

### 4.2. A PC convention in this lesson

We choose the introductory sequence:

1. **Fetch:** get the instruction from the current PC address.
2. Set **sequential PC ← old PC + 4**.
3. Decode and execute.
4. If the instruction is a **taken branch** or jump, **overwrite PC** with the jump target.

Thus, when asking "which instruction is PC pointing to?", one must state **when**: **before fetch** or **after sequential PC update**. Some textbooks/ISAs represent this differently, yet the tables in this lesson always follow this convention.

## 5. The FETCH step — getting the instruction from the current address

Suppose:

~~~text
PC = 0x0100
Instruction at 0x0100: LOAD R1, [0x0200]
~~~

In a simple model with MAR/MDR/IR, the micro-operation sequence can be pictured as:

~~~text
MAR ← PC
MDR ← InstructionMemory[MAR]   (read one instruction)
IR  ← MDR
PC  ← PC + 4
~~~

That is a **conceptual representation**, not mandatory microcode. In a real CPU, retrieving instruction bytes may involve **translating a virtual address**, checking the instruction cache, handling a TLB miss, requesting multiple data blocks, or fetching across cache-line boundaries.

### 5.1. Why is PC needed?

Without storing the position in the instruction stream, the CPU could not automatically know which instruction to fetch after performing an addition. **PC is the sequence control element**:

- Normally selects the immediately following instruction.
- With `JMP`, selects another address.
- With `BNEZ`, chooses between sequential address and branch target.
- With exceptions/interrupts, the CPU can jump to a **handler address** defined by the architecture.

### 5.2. Fetch reads instruction code, not a data LOAD

A common mistake is equating `LOAD R1,[0x0200]` itself with fetch. In fact:

1. The CPU **fetches the machine code of the LOAD instruction** from instruction storage, e.g., `0x0100`.
2. After decoding, the execute stage of **the LOAD instruction** issues a **data read** at address `0x0200`.

The two reads serve **two different purposes**: retrieving the **instruction to execute** and retrieving the **data operand**.

### 5.3. Can fetch fail?

Yes. If PC points to an unexecutable address, an unmapped address, or machine-code bytes cannot be retrieved validly, the CPU can raise an **instruction fetch exception / page fault / protection fault** per the architecture and OS. In the basic simulated machine, we **assume** all example instruction addresses are valid.

## 6. The DECODE step — understanding what operation the instruction requests

After fetch, the **decoder** uses the instruction's bit pattern and ISA rules to determine:

- **Opcode:** add, subtract, load, store, jump, or another operation?
- **Source operands:** which registers, which constant, how is the address calculated?
- **Destination:** which register or memory location is written?
- **Type/size:** how many integer bits, signed or unsigned, vector or scalar?
- **Privilege and validity checks:** is the instruction permitted in the current mode?
- **Required resources:** ALU, load/store unit, branch unit, vector unit…

### 6.1. Example of decoding ADD

~~~asm
ADD R1, R2, R3
~~~

Per our simulated machine contract:

~~~text
Operation: ADD
Source 1: R2
Source 2: R3
Destination: R1
Memory access for data: none
Next PC: sequential
~~~

This instruction does not require data memory simply because it has three operands; values R2 and R3 are already in registers. This helps explain why compilers try to **keep frequently used data in registers** when possible.

### 6.2. Example of decoding LOAD

~~~asm
LOAD R1, [0x0200]
~~~

Details:

~~~text
Operation: LOAD word
Destination: R1
Effective address: 0x0200
Memory operation: read 32-bit word
Next PC: sequential
~~~

In a real ISA, the effective address can be computed from **base register + offset**, **base + index×scale + displacement**, or another mode. Our simulated example uses absolute addresses so learners can follow easily.

### 6.3. Decoding does not compute the result automatically

Knowing the instruction is `ADD R1,R2,R3` does not mean R1 has already received the sum. Decode only **identifies the operation and execution conditions**; in execute, compute units produce the value, and then writeback puts it into architectural state.

## 7. The EXECUTE step — performing the state transformation

Execute depends on instruction type:

| Instruction type | Work performed | State that may change |
|---|---|---|
| Arithmetic/logic | ALU computes from registers/constants | Destination register, sometimes status flags |
| LOAD | Computes address, reads data | Destination register |
| STORE | Computes address, sends write data | Memory |
| Compare | Computes relation between operands | Condition flags/status or destination register |
| Branch | Evaluates condition and picks address | PC |
| Jump/call/return | Changes control flow | PC, possibly link register/stack |
| System/trap | Switches mode or requests service | Privilege state, PC, context |

### 7.1. Execute and writeback stages

A deeper diagram sometimes separates:

~~~text
Fetch → Decode → Execute → Memory access → Writeback
~~~

For `LOAD`, the address is computed in execute, data is received in the memory stage, and the destination register is updated in writeback. For `ADD`, the ALU result is written to the destination register. For `STORE`, data is written to memory or sent to a write buffer, with no destination register write as in a normal load.

**Do not treat the five-phase diagram as a physical law of every CPU.** These phases are a way of **dividing responsibilities** in many textbook architectures. An unpipelined CPU may combine steps; an out-of-order CPU has many stages and different commit mechanisms.

### 7.2. Illustrative addition

If before the instruction:

~~~text
R2 = 7
R3 = 5
R1 = 0
PC = 0x0100
~~~

and `InstructionMemory[0x0100] = ADD R1,R2,R3`, then after the instruction per the model:

~~~text
R1 = 12
R2 = 7
R3 = 5
PC = 0x0104
~~~

The instruction **is not allowed to alter R2 or R3** in our simulated machine contract. This is an example of a **frame condition**: parts of state not specified as written must stay unchanged.

### 7.3. What if an arithmetic operation overflows?

With 32-bit registers, adding two values can exceed the representable range. Real ISAs specify **modulo \(2^{32}\) results**, overflow flags, traps, or other rules depending on instruction type. **Do not assume** the CPU always computes unbounded integers like Python. In basic examples, we deliberately choose small numbers **without overflow**; a later section analyzes signed results and status flags.

## 8. Complete trace: incrementing a variable in memory

Suppose we need to increment a variable stored at memory cell `0x0200` from **41** to **42**. We have four simulated instructions:

~~~asm
; Each line is a 4-byte instruction in the lesson model.
0x0100: LOAD  R1, [0x0200]
0x0104: ADDI  R1, R1, #1
0x0108: STORE [0x0200], R1
0x010C: HALT
~~~

Before running:

~~~text
PC = 0x0100
R1 = 0
M32[0x0200] = 41
halted = false
~~~

### 8.1. First instruction: LOAD

**Fetch:** retrieve instruction code `LOAD R1,[0x0200]` from `0x0100`, update sequential PC to `0x0104`.

**Decode:** recognize **32-bit LOAD**, destination register `R1`, data address `0x0200`.

**Execute/memory:** read value **41** from data at `0x0200`.

**Writeback:** `R1 ← 41`.

State after instruction:

~~~text
PC = 0x0104
R1 = 41
M32[0x0200] = 41
~~~

Point to note: LOAD **does not modify data in memory**; it only transfers the value to a register per the contract.

### 8.2. Second instruction: ADDI

**Fetch:** instruction at `0x0104`; sequential PC becomes `0x0108`.

**Decode:** recognize adding constant `#1` to `R1`, writing back to `R1`.

**Execute:** ALU computes `41 + 1 = 42`.

**Writeback:** `R1 ← 42`.

State:

~~~text
PC = 0x0108
R1 = 42
M32[0x0200] = 41
~~~

**R1 has changed, yet the variable in memory is still 41.** If the program ended right now, the value at `0x0200` would not have been updated to 42 in the current model.

### 8.3. Third instruction: STORE

**Fetch:** instruction at `0x0108`; sequential PC becomes `0x010C`.

**Decode:** this is a **STORE**, reading value from source register `R1`, destination address `0x0200`.

**Execute/memory:** request writing word **42** into `M32[0x0200]`.

State:

~~~text
PC = 0x010C
R1 = 42
M32[0x0200] = 42
~~~

In the sequential model, STORE has **updated architectural data** when the instruction completes. Real CPUs can use a **store buffer** and only make writes visible to other components according to architectural memory consistency rules; do not equate an assignment in the model with bytes reaching DRAM instantaneously.

### 8.4. Fourth instruction: HALT

**Fetch:** get `HALT` at `0x010C`; by the sequential update rule, PC temporarily becomes `0x0110`.

**Decode/execute:** set `halted=true`.

The simulated CPU **fetches no further instructions**. `HALT` here is specific to the model machine, not synonymous with a process-exit API of a real operating system.

### 8.5. Combined trace table

| Step | PC before fetch | Instruction | PC after instruction | R1 after instruction | M32[0x0200] after instruction |
|---:|---|---|---|---:|---:|
| Initial | `0x0100` | — | `0x0100` | 0 | 41 |
| 1 | `0x0100` | LOAD | `0x0104` | 41 | 41 |
| 2 | `0x0104` | ADDI | `0x0108` | 42 | 41 |
| 3 | `0x0108` | STORE | `0x010C` | 42 | 42 |
| 4 | `0x010C` | HALT | `0x0110`, halted | 42 | 42 |

**Invariants to check:** PC changes according to instruction rules; instructions that do not write memory leave `M32[0x0200]` unchanged; after STORE, the memory value equals the written source R1.

## 9. Branching: PC does not always advance to the next instruction

Real programs need `if`, loops, and function calls. All of them rely on the CPU's ability to **change control flow**.

### 9.1. Unconditional jump

~~~asm
0x0100: JMP 0x0140
0x0104: ADDI R1, R1, #1
...
0x0140: HALT
~~~

After fetching `JMP` from `0x0100`, sequential PC temporarily becomes `0x0104`. Executing `JMP` chooses **target `0x0140`**, so the instruction at `0x0104` **is not executed** in this model's sequential flow.

### 9.2. Conditional branch

~~~asm
BNEZ R1, 0x0104
~~~

By contract:

\[
PC_{\text{after}}=
\begin{cases}
0x0104,&R1\ne0,\\
PC_{\text{before}}+4,&R1=0.
\end{cases}
\]

In the example, `BNEZ` directly checks R1. Other ISAs can branch on **Z/N/C/V flags**, register values, or a comparison result, so do not assume every processor has an exact `BNEZ` instruction.

### 9.3. Jumps differ from source-language loops

A `while x > 0` loop at the source level must be translated into steps such as:

1. Check the condition.
2. If false, jump past the loop body.
3. If true, run the loop body.
4. Jump back to the condition check.

An ISA might not have a `WHILE` opcode; the compiler builds control structures from **comparisons, branches, and other instructions**.

## 10. Tracing a loop: counting down from two to zero

Initialize data `M32[0x0200]=2`, run:

~~~asm
0x0100: LOAD  R1, [0x0200]
0x0104: SUBI  R1, R1, #1
0x0108: STORE [0x0200], R1
0x010C: BNEZ  R1, 0x0104
0x0110: HALT
~~~

We analyze with a state table:

| Instruction pass | Fetch PC | Instruction | R1 after | M32[0x0200] | PC after |
|---:|---|---|---:|---:|---|
| 1 | `0x0100` | LOAD | 2 | 2 | `0x0104` |
| 2 | `0x0104` | SUBI | 1 | 2 | `0x0108` |
| 3 | `0x0108` | STORE | 1 | 1 | `0x010C` |
| 4 | `0x010C` | BNEZ | 1 | 1 | **`0x0104`** |
| 5 | `0x0104` | SUBI | 0 | 1 | `0x0108` |
| 6 | `0x0108` | STORE | 0 | 0 | `0x010C` |
| 7 | `0x010C` | BNEZ | 0 | 0 | **`0x0110`** |
| 8 | `0x0110` | HALT | 0 | 0 | Halted |

### 10.1. Why does the loop terminate?

We start with R1=2 after LOAD. Each pass through SUBI reduces R1 by **exactly 1**. While R1 remains non-zero, BNEZ returns to SUBI. When R1 equals 0, BNEZ does not take the branch, and PC moves to HALT.

A **variant (progress measure)** for this example input is the non-negative integer value of R1 at the start of each iteration. It drops from 2 to 1, then 0, so the loop stops after **2 subtractions**.

**Do not generalize unconditionally:** if starting with a negative number and still subtracting 1, or if arithmetic wraps around modulo width, behavior can differ. The sample code only illustrates a **initially positive, non-overflowing** counter.

### 10.2. Loop iterations differ from executed instruction count

Here **two decrement passes** correspond to **6 executions** of the three instructions `SUBI`–`STORE`–`BNEZ`, plus one initial LOAD and one final HALT, totaling **8 architectural instructions**.

If a real CPU runs multiple instructions in a pipeline, **retired instruction** count must still be distinguished from **clock cycles** and **micro-operations**.

### 10.3. Loop conditions are encoded via branches

In a high-level language:

~~~python
x = 2
while x != 0:
    x -= 1
~~~

There is a corresponding control idea, yet we **do not assert** that the Python compiler produces the exact five machine instructions above. Python uses its own runtime, number types, and variable semantics; the instruction table is **a control-flow analogy**, not Python's compiled output.

## 11. Program counter, function calls, and the stack

A function call needs extra work compared to an ordinary jump: the CPU or calling convention must know **where to return** after the function ends.

~~~text
MAIN:
  ... place arguments ...
  CALL function
  ... continue at return address ...

FUNCTION:
  ... compute result ...
  RET
~~~

### 11.1. Return address

Some ISAs use a **link register** to hold the return address on a call; others push the return address onto the **stack** or use related rules. `CALL` typically both saves the information needed to return and sets PC to the function's address. `RET` retrieves the return address per convention and updates PC.

### 11.2. Stack frame

Real programs can use a **stack pointer** and memory regions to hold:

- Local variables not kept in registers.
- Certain registers that must be preserved across calls.
- The return address or supporting data.
- Additional arguments and temporary space per ABI.

Exact organization depends on **ISA**, **ABI** (*Application Binary Interface*), and compiler, not a mandatory rule of every CPU. Recursive function calls can create multiple active stack frames simultaneously.

### 11.3. Distinguish three addresses

| Address | Purpose |
|---|---|
| Current PC | Where instructions are fetched |
| Function address | Where CALL transfers control |
| Return address | Where RET transfers back after the function |

If a program hits a **stack overflow**, it is usually not because PC cannot increment; it is typically due to too many call frames or exceeding stack space limits.

## 12. Condition flags, comparisons, and number representation

This lesson's simulated machine uses `BNEZ R1,target` so it needs no separate flags. In other ISAs, an instruction like `CMP` or subtraction can produce **status flags** used by a subsequent branch instruction.

Common flags in some architectures:

| Flag | Conceptual meaning | What to distinguish |
|---|---|---|
| **Z (Zero)** | Result equals 0 | Not identical to "two operands are equal" unless produced by a comparison/subtraction |
| **N/S (Negative/Sign)** | Sign bit / negative result per convention | Valid only under the ISA's signed representation |
| **C (Carry)** | Carry/borrow in unsigned arithmetic per ISA rules | Not identical to signed overflow |
| **V/O (Overflow)** | Signed arithmetic overflow | Differs from carry-out bit |

### 12.1. Signed and unsigned overflow

Using 8 bits for clear illustration:

~~~text
0111 1111 = 127 (signed 8-bit)
0000 0001 =   1
------------------
1000 0000 = -128 if interpreted as two's complement
~~~

In 8-bit **two's complement** signed representation, 127+1 mathematically equals 128, yet 128 **is not representable**; the resulting bit string `1000 0000` represents −128. This is **signed overflow**, not simple mathematical integer addition.

### 12.2. Carry does not mean signed overflow

Also with 8 bits:

~~~text
1111 1111 (unsigned 255)
0000 0001 (unsigned   1)
-------------------------
1 0000 0000   (carry-out bit)
~~~

Keeping only the low 8 bits gives 0 with carry set. Yet in **signed two's complement**, those same initial bits represent −1; \(-1+1=0\) **has no signed overflow**. Hence branch logic for "greater than / less than" must consider **signed vs. unsigned comparison** and the flags defined by the ISA.

### 12.3. Not every ISA has shared condition flags

Some architectures write comparison results to a register and branch on that register; some have flags; some support both. Do not use x86's flags model to deduce mandatory rules for another ISA.

## 13. LOAD, STORE, addresses, and data representation

LOAD/STORE instructions connect fast registers to data in addressable memory. An **address** is a value used to select a memory region, not the value stored inside that region itself.

~~~text
R1 = 0x0200               ← a value that looks like an address
M32[0x0200] = 41          ← data at that address
~~~

Executing `LOAD R2,[0x0200]` sets **R2=41**, not `0x0200`.

### 13.1. Byte addressing and word size

In many modern ISAs, addresses count **bytes**. If each word is 32 bits = 4 bytes, 32-bit loads at `0x0200` and `0x0204` select two distinct 4-byte regions. **Do not assume** an address points to a whole "integer cell" on every architecture.

### 13.2. Endianness

Suppose the 32-bit value `0x12345678` is stored starting at `0x0200`:

| Address | Little-endian | Big-endian |
|---|---|---|
| `0x0200` | `78` | `12` |
| `0x0201` | `56` | `34` |
| `0x0202` | `34` | `56` |
| `0x0203` | `12` | `78` |

This is the ordering of **bytes within a multi-byte value**, not reversing **bits inside each byte**. When loading a word under the CPU's endianness rules, the register value can still be `0x12345678`.

### 13.3. Alignment

Some ISAs require or prefer 32-bit data to start at an address divisible by 4. Address `0x0200` satisfies 4-byte alignment, while `0x0201` does not. For unaligned loads/stores, an architecture may:

- Allow them, though slower in some scenarios.
- Handle them via multiple internal accesses.
- Raise an alignment exception.

There is no single rule identical across all CPUs and instruction types.

### 13.4. Memory-mapped I/O

In some systems, certain addresses map to **device registers** instead of ordinary RAM. LOAD/STORE instructions to those addresses can **read device status or issue control commands**. This explains why **not every memory access can be treated as a pure side-effect-free computation**.

Devices may require **access ordering**, specific widths, and barriers; ordinary RAM optimizations must not be applied arbitrarily to MMIO regions.

## 14. Simulating the instruction cycle in Python: understanding state instead of guessing

We can simulate the **architectural semantics** of our hypothetical CPU in Python. The program below **is not a circuit-signal simulator**, nor does it decode real machine-code bytes. It stores pre-decoded instructions as **tuples**, then simulates `PC`, register, and data state.

### 14.1. Machine state

~~~python
from dataclasses import dataclass, field


@dataclass
class Machine:
    pc: int = 0x0100
    registers: dict[str, int] = field(
        default_factory=lambda: {f"R{i}": 0 for i in range(8)}
    )
    memory32: dict[int, int] = field(default_factory=dict)
    halted: bool = False


Instruction = tuple
Program = dict[int, Instruction]
~~~

Simulated registers here hold **Python integers**, but we state a **lesson precondition**: all operations use values within signed 32-bit range without overflow. To simulate real 32-bit hardware faithfully, one would need to add **bit-masking, sign conversion, overflow handling, and exceptions**.

### 14.2. A function executing one instruction step

~~~python
def step(machine: Machine, program: Program) -> None:
    """One instruction step under the lesson's simulated machine contract."""
    if machine.halted:
        return

    old_pc = machine.pc
    if old_pc not in program:
        raise ValueError(f"No instruction at PC=0x{old_pc:04x}")

    # FETCH + sequential PC
    instruction = program[old_pc]
    machine.pc = old_pc + 4

    # DECODE
    op = instruction[0]
    r = machine.registers
    m = machine.memory32

    # EXECUTE
    if op == "LI":
        _, dst, immediate = instruction
        r[dst] = immediate

    elif op == "LOAD":
        _, dst, address = instruction
        r[dst] = m[address]

    elif op == "STORE":
        _, address, src = instruction
        m[address] = r[src]

    elif op == "ADD":
        _, dst, left, right = instruction
        r[dst] = r[left] + r[right]

    elif op == "ADDI":
        _, dst, src, immediate = instruction
        r[dst] = r[src] + immediate

    elif op == "SUBI":
        _, dst, src, immediate = instruction
        r[dst] = r[src] - immediate

    elif op == "JMP":
        _, target = instruction
        machine.pc = target

    elif op == "BNEZ":
        _, src, target = instruction
        if r[src] != 0:
            machine.pc = target

    elif op == "HALT":
        machine.halted = True

    else:
        raise ValueError(f"Unknown operation: {op}")
~~~

Meaning of the code sections:

- **Fetch:** use PC as key to look up instruction in `program`.
- **Sequential update:** set `machine.pc = old_pc + 4` per simulated ISA rules.
- **Decode:** read `op = instruction[0]` to select handling branch.
- **Execute:** carry out the defined state transition.
- **Branch:** overwrite PC when the condition succeeds.
- **HALT:** stop the execution loop.

To stay focused on the instruction cycle, the code does not thoroughly validate **tuple arity**, valid register names, memory permissions, alignment, load/store errors, 32-bit overflow, or I/O interfaces. On a `LOAD` from an address missing in `memory32`, Python raises `KeyError`, not a page fault as in a real ISA.

### 14.3. Running the variable-increment program

~~~python
increment_program: Program = {
    0x0100: ("LOAD", "R1", 0x0200),
    0x0104: ("ADDI", "R1", "R1", 1),
    0x0108: ("STORE", 0x0200, "R1"),
    0x010C: ("HALT",),
}

machine = Machine(memory32={0x0200: 41})

for _ in range(4):
    step(machine, increment_program)

assert machine.registers["R1"] == 42
assert machine.memory32[0x0200] == 42
assert machine.halted is True
assert machine.pc == 0x0110
~~~

These `assert`s are **illustrative expectations**, not a report of having executed the code while authoring the lesson. To verify yourself, copy the definitions of `Machine`, `step`, and the program into one Python file and run it in a suitable environment.

### 14.4. Loop with branch

~~~python
countdown_program: Program = {
    0x0100: ("LOAD", "R1", 0x0200),
    0x0104: ("SUBI", "R1", "R1", 1),
    0x0108: ("STORE", 0x0200, "R1"),
    0x010C: ("BNEZ", "R1", 0x0104),
    0x0110: ("HALT",),
}

machine = Machine(memory32={0x0200: 2})
steps = 0

while not machine.halted and steps < 20:
    step(machine, countdown_program)
    steps += 1

assert machine.halted
assert steps == 8
assert machine.memory32[0x0200] == 0
~~~

The `steps < 20` limit allows **detecting non-terminating loops in illustrative code**. Using such a step budget is a practical technique in simulation and testing untrusted input, even though it does not prove an arbitrary program halts.

### 14.5. Simulating instruction values vs. simulating a real CPU

This is an **interpreter of a hypothetical ISA**: the `tuple` structure already serves as a decoded instruction. A CPU simulator running real machine code would need to:

1. Read **instruction bytes** from instruction memory.
2. Determine **length and bit encoding** per the ISA.
3. Decode opcode/register/immediate fields.
4. Apply **operand sizes, overflow, privileges, and exceptions**.
5. Implement memory hierarchy, I/O, timers, and interrupts at a level of detail matching its goal.

If only checking program results under an ISA, a state model like the above can be useful. If checking **timing, pipelines, or caches**, a microarchitectural model must be added; the simulator above **does not predict cycle counts of a physical CPU**.

## 15. Instruction cycle differs from clock cycle

The **instruction cycle** describes the work required to process one instruction in the model. A **clock cycle** is one period of the synchronous clock signal in hardware.

The two concepts **are not identical**:

- A simple CPU may take **multiple clock cycles** to complete one instruction.
- A pipelined CPU can **complete instructions on consecutive cycles** once the pipeline is full.
- A superscalar CPU can complete **multiple instructions in the same clock cycle** under suitable conditions.
- An instruction waiting on memory can take many more cycles than a register addition.

### 15.1. Clock frequency

If a processor runs at frequency \(f\) cycles/second, the average duration of **one clock cycle** at that frequency is:

\[
T_{\text{clock}}=\frac{1}{f}.
\]

For example, if \(f=2\,\text{GHz}\), one ideal cycle lasts:

\[
\frac{1}{2\times10^9}\ \text{seconds}=0.5\ \text{ns}.
\]

Yet this **does not mean each instruction takes only 0.5 ns**: an instruction may span many cycles, multiple instructions overlap, and time also depends on memory waits.

### 15.2. CPI and the CPU time formula

**CPI** (*cycles per instruction*) is the average number of CPU cycles per completed architectural instruction in a given measurement. Simple model:

\[
\boxed{
CPU\ Time
\approx
Instruction\ Count\times CPI\times Clock\ Period
}
\]

or:

\[
CPU\ Time
\approx
\frac{Instruction\ Count\times CPI}{Clock\ Frequency}.
\]

Here one must specify measurement scope (one core, one workload thread, whether frequency varies) and note that CPI is affected by pipelines, cache waits, branches, dependencies, and many other factors.

### 15.3. Comparison example showing why not to rely on GHz alone

Suppose two machines run the same program with **100 million architectural instructions** in a comparison model:

| Machine | Frequency | Average CPI | Estimated cycles | Estimated time |
|---|---:|---:|---:|---:|
| A | 2 GHz | 1 | 100 million | 0.05 seconds |
| B | 3 GHz | 2 | 200 million | approx. 0.0667 seconds |

Although B has a **higher clock speed**, the modeled calculation shows A finishes earlier in this scenario. This is a **formula example**, not measurements of two real CPUs. Different ISAs can also have **different instruction counts** for the same high-level task.

### 15.4. Latency and throughput

**Latency** of an instruction/task is the elapsed time from when it begins until its required result is ready. **Throughput** is the amount of work completed per unit time.

A pipeline can **increase throughput** without reducing single-instruction latency; in some designs, an instruction must pass through even more stages. Therefore, do not equate "the CPU executes multiple instructions per cycle" with "each instruction takes less than one cycle end-to-end".

## 16. Pipelining: multiple instructions advancing through stages together

Picture an assembly line: when stage A finishes work on item 1, it can begin item 2 while item 1 moves to stage B.

For a CPU, a **textbook** 5-stage pipeline might be:

| Symbol | Stage | Typical work |
|---|---|---|
| **IF** | Instruction Fetch | Fetch instruction |
| **ID** | Instruction Decode/Register Read | Decode and read registers |
| **EX** | Execute | Perform ALU / address computation |
| **MEM** | Memory | Read/write data if needed |
| **WB** | Writeback | Write result to register if needed |

### 16.1. Three independent instructions on an ideal pipeline

Suppose three **data-independent** instructions, each stage taking one cycle, no pipeline stalls:

~~~asm
I1: ADD R1, R2, R3
I2: ADD R4, R5, R6
I3: ADD R7, R0, R2
~~~

Solely to illustrate the pipeline schedule, we assume R0 is an ordinary register of the simulated machine (not hardwired to 0). Schedule table:

| Cycle | IF | ID | EX | MEM | WB |
|---:|---|---|---|---|---|
| 1 | I1 | — | — | — | — |
| 2 | I2 | I1 | — | — | — |
| 3 | I3 | I2 | I1 | — | — |
| 4 | — | I3 | I2 | I1 | — |
| 5 | — | — | I3 | I2 | I1 |
| 6 | — | — | — | I3 | I2 |
| 7 | — | — | — | — | I3 |

In this ideal model, 3 instructions pass through 5 stages in **7 cycles**, i.e., \((5+3-1)\). Once the pipeline is full, it can **complete on average one instruction per cycle** as long as instructions keep arriving, even though each instruction still traverses 5 stages.

### 16.2. Ideal formula for N instructions

If a pipeline has k stages, one cycle per stage, and no stalls:

\[
\boxed{Cycles_{\text{ideal}}=k+N-1.}
\]

For large N, average CPI approaches 1. However, with hazards, cache misses, mispredicted branches, or other delays, real cycle counts are **higher** than the ideal model.

### 16.3. Pipelining does not turn one instruction into five instructions

The `ADD` instruction remains **one architectural instruction**. IF, ID, EX, MEM, WB are merely **its processing phases**. Do not add pipeline stage count to **instruction count** as if the program acquired new machine instructions.

## 17. Hazards: when a pipeline cannot advance ideally

A **hazard** is a situation preventing instructions in a pipeline from following the ideal schedule while preserving program correctness.

### 17.1. Data hazard: a later instruction needs data from an earlier one

~~~asm
ADD  R1, R2, R3
SUBI R4, R1, #1
~~~

The second instruction needs the **new value of R1** produced by the first. If it reads the **old R1** before the new result is ready, the program produces wrong behavior.

This is a **read-after-write** (**RAW**) dependency. Handling techniques:

- **Forwarding/bypassing:** route the result directly from the producing stage to the consuming stage without waiting for normal register writeback.
- **Stall/bubble:** pause the dependent instruction for one or more cycles.
- **Instruction scheduling:** compiler/CPU places independent instructions in between when permitted.

### 17.2. Load-use hazard

~~~asm
LOAD R1, [0x0200]
ADD  R4, R1, R5
~~~

The result of LOAD is typically ready only after **data memory access**, later than a regular ALU result. Even a pipeline with forwarding may need **one or more bubbles** if ADD arrives before LOAD can supply the data.

There is no fixed bubble count for every CPU; it depends on pipeline and cache design.

### 17.3. Control hazard: next PC not yet known

~~~asm
BNEZ R1, target
ADD  R2, R3, R4
~~~

When the pipeline fetches the sequential `ADD` instruction, the processor may not yet know whether `BNEZ` **takes the branch**. If the branch is taken, the subsequent `ADD` may not belong to the true execution stream.

Options:

- **Wait** for the branch condition to resolve.
- **Predict the branch** and fetch along the predicted path.
- If mispredicted, **flush wrong-path instructions** and restore appropriate state.

### 17.4. Structural hazard: resource contention

If two stages need the same hardware unit that can serve only one request per cycle, one stage must wait. For example, a textbook CPU with a **single shared memory port** for instruction fetch and data LOAD can experience conflicts.

Designs with multiple ports or separate instruction/data caches mitigate this hazard, at the cost of **microarchitectural choices** and hardware area/power.

### 17.5. WAR and WAW

On out-of-order CPUs, two other hazards must be handled:

- **WAR** (*write-after-read*): a later instruction writes to a location an earlier instruction still needs to read.
- **WAW** (*write-after-write*): two instructions write to the same destination, so architectural result order must be preserved.

**Register renaming** can eliminate many **false** WAR/WAW dependencies across instructions sharing the same architectural register name, while true RAW data dependencies must still be respected. Analogous relationships on memory require tracking addresses and access ordering separately.

## 18. Modern CPUs: out-of-order execution and in-order retirement

High-performance CPUs may have **multiple decoders, multiple execution units, instruction queues, and schedulers**. Independent instructions can start or finish computation in **an order different from program order**, provided the processor preserves **observable ISA semantics** under the specified memory model and exceptions.

### 18.1. Why is this beneficial?

Suppose:

~~~asm
I1: LOAD R1, [slow_address]
I2: ADD  R4, R5, R6
I3: ADD  R7, R1, R4
~~~

If I1 must wait for data from a lower cache or DRAM, I2 — **independent of I1** — can execute before LOAD finishes. I3 depends on both R1 from I1 and R4 from I2, so it must wait for those operands.

A strictly in-order CPU might leave ALUs idle while I1 waits on memory. An **out-of-order execution** CPU finds independent work to utilize resources.

### 18.2. Executing and "retiring" are not the same

Many out-of-order CPUs hold computed results in internal buffers, then **retire/commit** instructions in a controlled order to preserve architectural state and exceptions properly.

~~~text
Program order: I1, I2, I3

Internal computation:
    I2 may finish early
    I1 finishes when data arrives
    I3 finishes once dependencies are ready

Architectural commit:
    follows the CPU's commit/retirement mechanism
~~~

One cannot conclude "I2 finished early" means the program observes all effects of I2 **before** I1 in every context. Distinguish **speculative/internal state** from **committed architectural state**.

### 18.3. Branch prediction and speculative execution

To avoid halting fetch while waiting for branch conditions, CPUs can **predict** the target and begin processing instructions along the predicted path.

- If the prediction is right, the CPU saves wait cycles.
- If wrong, the CPU must **discard architectural effects** of wrong-path instructions and resume on the correct path.

However, speculative work can affect **microarchitectural state** such as caches or predictors, even without committing architectural results. This is the conceptual source of some **microarchitectural leakage channels**; do not assume "flushing speculative instructions" means **every physical trace disappears**.

### 18.4. Precise exceptions

A goal of many CPU designs is supporting **precise exceptions**: when an architectural exception is reported, state can be understood as if instructions before the exception point completed in order, while instructions after it have no architectural effects.

Mechanisms such as a **reorder buffer** help implement this behavior. Yet exact exception, interrupt, and commit details vary across CPUs; there is no single reorder buffer design mandated for all architectures.

### 18.5. Why is the three-step model still valuable?

Even when hardware decodes in parallel and executes out of order, programmers still need to understand:

1. **Which architectural instruction** is being discussed?
2. What are its **operands**?
3. What **architectural result** must it produce?
4. **Under what conditions** does it alter PC or raise an exception?

Fetch–decode–execute describes **instruction meaning**, whereas pipelining/out-of-order explains **how hardware optimizes executing multiple instructions**.

## 19. Caches and the MMU: why addresses in instructions are not DRAM locations

A program might use a virtual address like `0x0200`, yet a modern CPU under an OS with virtual memory must typically:

1. Verify the address belongs to the process's valid virtual space.
2. **Translate virtual address to physical address** via the MMU and page tables.
3. Check appropriate access permissions.
4. Locate data via **caches** or underlying memory.

Diagram:

~~~text
LOAD instruction from virtual address
          |
          v
      Address generation
          |
          v
   MMU / TLB / page tables
          |
          v
  Physical address + permission checks
          |
          v
    Cache L1 → L2 → L3 (if present) → RAM
          |
          v
       Value read
          |
          v
     Destination register
~~~

The exact order of **address translation, TLB lookup, and cache lookup** differs across microarchitectures; some steps can occur in parallel. The diagram above illustrates **responsibilities**, not a fixed signal timeline.

### 19.1. What is a cache?

A cache holds **copies of data** closer to the CPU to lower average latency compared to accessing DRAM every time. Depending on design, there may be:

- **L1 instruction cache** for instruction fetch.
- **L1 data cache** for data loads/stores.
- **L2/L3** levels, shared or per-core.

Fetching an instruction from cache **is still fetch**, because the operation's purpose is unchanged. The processor need not re-read DRAM when the same loop executes repeatedly.

### 19.2. Cache hit and cache miss

- **Hit:** needed data/instruction is present in the queried cache level.
- **Miss:** must search another level, potentially causing significant delay.

A LOAD's latency can exceed many ALU additions because **the address is not in cache**. Thus, counting additions alone cannot predict the runtime of memory-heavy programs.

### 19.3. TLB and page tables

The **TLB** (*Translation Lookaside Buffer*) caches frequently used virtual-to-physical translations. On a TLB miss, hardware or software depending on the architecture performs a **page-table walk** or other lookup to find the mapping.

**A TLB miss does not mean a page fault.** A TLB miss can occur while the page table holds a valid mapping, merely needing to reload the translation. A page fault occurs when accessing an unmapped address, non-resident page, or encountering another protection condition per the system.

### 19.4. Execute permission differs from read/write permissions

Memory mappings can specify permissions such as **read**, **write**, **execute**, combined with user/kernel mode. A page whose data is readable is not necessarily **allowed to execute as instruction code**. This supports protection mechanisms such as **NX/XD** on appropriate platforms.

**Do not assume** every CPU has the exact same page/permission format; that is an ISA/OS property.

### 19.5. Code and data may require separate synchronization

If a program modifies instruction code bytes itself and then wants to execute the new bytes, some architectures require **explicit synchronization steps for the instruction cache, data cache, and instruction pipeline** per architectural rules. Storing to memory does not automatically make an already-fetched pipeline see the new instruction immediately on every CPU.

That is why JIT compilers or code-generating runtimes must follow proper **code-publishing protocols**, rather than just writing bytes and jumping to them.

## 20. Exceptions, interrupts, and system calls: when the instruction cycle is redirected

The model "PC increments uniformly or branches" is insufficient for a machine with an OS and devices. The CPU can jump to a **handler** due to exceptions or interrupts.

### 20.1. Synchronous exceptions

**Synchronous exceptions** are typically tied directly to **the instruction being executed** or the address it accesses:

- Illegal instruction.
- Invalid or unauthorized memory access.
- Division by zero on ISAs/instructions that trap.
- Alignment violations per architectural rules.
- Intentional `syscall/trap` instructions to enter privileged mode.

For example, the CPU detects a LOAD accessing a non-resident page. Depending on the system, it raises a **page fault**; the kernel checks conditions and can **load the page and retry the instruction**, or deliver a signal/error to the process if the access is invalid.

### 20.2. Asynchronous interrupts

**Hardware interrupts** usually originate from an event external to the instruction stream, such as:

- A timer signaling a time interval elapsed.
- A storage device completing a request.
- A network controller having new data.

The CPU transfers to a handler address via its **interrupt mechanism**, saves required state, and can later return to the running program.

**Useful distinction:** exceptions caused by an instruction and interrupts from events unrelated to the current instruction may require different handling/reporting points. Some architectures use different terminology and groupings, so do not apply one label to every system.

### 20.3. Event handling diagram

~~~text
User program executing
              |
              | exception/interrupt/syscall
              v
      Save necessary state
              |
              v
       Jump to handler
       (typically in kernel)
              |
              +--> handle page fault
              +--> complete I/O
              +--> schedule
              +--> handle syscall
              |
              v
      Restore appropriate state
              |
              v
       Return to program or
       switch to another process
~~~

This is a responsibility diagram. In practice, the CPU may save **some state automatically**, while the kernel saves additional registers per the ABI/architectural contract; hardware does not necessarily push all state onto a stack at once.

### 20.4. Syscalls and privileged instructions

A user-mode program should not freely manipulate arbitrary devices or page tables. It requests OS services via **system calls**, typically triggered by a designated ISA instruction or trap mechanism.

Example file read request:

~~~text
Application: read(file_descriptor, buffer, size)
        |
        v
Library/runtime prepares arguments per ABI
        |
        v
Syscall/trap instruction enters kernel
        |
        v
Kernel checks permissions, performs I/O
        |
        v
Returns to application with result or error
~~~

C's `read(...)` is not **a single machine instruction named READ**. It may call a standard library wrapper and ultimately use the OS/ISA's syscall mechanism.

### 20.5. Is a faulting instruction counted as completed?

When an instruction causes a **precise exception**, systems typically define whether the instruction should be **retried**, **skipped**, or **terminate the process**. One must not advance PC first and assume every exception resumes at `PC+4`; the saved/restored PC may point to **the faulting instruction or the next address**, depending on exception type and architecture.

Hence our basic trace table intentionally **omits exceptions**; analyzing real CPUs/OSes requires consulting the **ISA's exception rules**.

## 21. Processes, threads, and context switches: sharing the CPU across programs

A CPU can switch among multiple **execution threads**, each having state:

- Current or resumption instruction location (**PC / instruction pointer**).
- Register values preserved across scheduling.
- Stack pointer and other context data.
- Associated privilege / address-space state.

### 21.1. Context switch

A **context switch** is the process of saving the state of the current thread/process and restoring the state of another thread/process so the CPU continues executing the new thread.

~~~text
Thread A: PC_A, registers_A, stack_A
                |
                | timer interrupt / blocking / scheduling
                v
          Scheduler decides
                |
                v
Thread B: PC_B, registers_B, stack_B
~~~

When the CPU returns to A, it must restore sufficient state so A's instructions continue **as if executed under the OS contract**, aside from permitted interactions with the environment and other threads.

### 21.2. The CPU does not "read two programs with one PC"

Each execution thread has its **own logical PC context**, even though a physical CPU core at a given instant uses specific hardware registers to run one thread. After a context switch, the hardware PC is loaded from the **new thread's context**.

Some CPUs support **simultaneous multithreading** with multiple hardware contexts coexisting; this differs from the OS swapping threads on a single hardware context. Do not assume one form for all machines.

### 21.3. Context-switch cost

Context switches take time due to saving/restoring registers, switching address-space state, cache/TLB effects, and scheduler work. That is why real performance cannot be computed solely by "counting additions and jumps" of one process in a multitasking environment.

### 21.4. From processor to concurrency

Two threads both executing:

~~~text
LOAD counter
ADDI counter, 1
STORE counter
~~~

do not automatically turn three operations into **one atomic increment**. If both threads read the same old value before STORE, one increment can be lost. **Synchronization / atomic operations / transactions** appropriate to the environment are required.

This is a key link between the **instruction cycle** and concurrency bugs: each instruction can be individually correct, yet a **read–modify–write sequence** is not automatically atomic.

## 22. Memory ordering and atomic instructions: limits of sequential reasoning

With multiple cores, LOAD/STORE operations from different threads may be observed in orders influenced by the **memory consistency model**, compiler, cache coherence, and synchronization mechanisms.

### 22.1. Sequential correctness vs. concurrent correctness

In a single-threaded simulated machine:

~~~text
R1 ← M[0x0200]
R1 ← R1 + 1
M[0x0200] ← R1
~~~

we can prove that starting from 41, the final value is 42. With **two threads** running the same sequence, we cannot conclude the final value is 43 from local reasoning alone; we must examine **interleavings** and synchronization rules.

### 22.2. Atomic read-modify-write

ISAs and runtimes may provide mechanisms such as:

- **Atomic fetch-and-add** or other read–modify–write instructions.
- **Compare-and-swap** per the architectural contract.
- **Load-linked/store-conditional** on some architectures.
- Software mutex locks or transactions.

These allow building correct concurrent update protocols, provided the right **memory ordering, synchronization scope, and access rules** are used. Seeing that an `ADD` instruction is atomic at the register level **does not prove** incrementing a RAM variable across multiple cores is atomic.

### 22.3. Compilers can also reorder operations

Compilers optimize based on **language semantics** and its memory model. Where no valid observable dependency exists, the compiler may reorder computations/loads/stores. The CPU can also execute out of order. Languages and ISAs define **which observable behaviors must be preserved**.

In C/C++ or languages with formal memory models, use **atomic types** or standard synchronization primitives to communicate safely across threads. Mentally mapping "CPU runs instructions line by line" onto source code is insufficient.

## 23. Hardwired control, microcode, and micro-operations

An ISA may contain relatively simple or complex instructions. The CPU's control unit turns decoded instruction info into **control signals / micro-operations** (*µops*) driving data paths.

### 23.1. Hardwired control

With **hardwired control**, combinational logic and sequential state machines generate the needed control signals directly. For example, ADD might trigger:

~~~text
Select R2 as ALU input A
Select R3 as ALU input B
Select ADD operation on ALU
Enable writeback to R1
~~~

This is a logical description, not a standard signal list for all chips.

### 23.2. Microcode

Some CPUs use **microcode** to sequence micro-operations for certain instructions/conditions. This helps implement complex instructions or update certain behaviors within design limits.

**Do not confuse microcode with application machine code:** applications send **ISA instructions**; microcode, when present, is an **internal CPU mechanism** implementing those instructions, not the assembly lines normally compiled from a C program.

### 23.3. One machine instruction can become multiple µops

Some microarchitectures translate one complex ISA instruction into **multiple internal µops**; other instructions may take fewer or be fused. Hence:

\[
\text{ISA instruction count}\ne\text{µop count}\ne\text{clock cycles}.
\]

Counting `Instruction Count` requires specifying whether you count **retired architectural instructions**, **internal µops**, or **source statements**. Those quantities serve different analyses.

### 23.4. CISC/RISC does not mechanically decide performance

Terms like **CISC** and **RISC** describe historical ISA design philosophies, yet modern CPUs share many techniques: pipelines, caches, µops, branch prediction, out-of-order execution. One cannot simply conclude "fewer instructions always runs faster" or "every RISC instruction always takes one cycle".

## 24. From source code to a process executed by the CPU

A line of a program can pass through many steps before the CPU fetches the corresponding machine instruction:

~~~text
Source code
    |
    v
Compiler / assembler (if used)
    |
    v
Object code, encoded instructions and data
    |
    v
Linker / loader / appropriate runtime
    |
    v
Process address space
    +-- executable code region
    +-- data region
    +-- stack
    +-- heap (if any)
    |
    v
OS initializes execution state
    (entry point, stack, arguments, ...)
    |
    v
Scheduler grants CPU turn
    |
    v
CPU starts fetching from initial PC
~~~

Specific steps and responsibilities vary by **OS, executable format, ABI, and language**. For interpreted programs, the CPU runs the **runtime** and the runtime processes source-language representations, rather than the loader feeding source text directly into PC as machine instructions.

### 24.1. What do compilers, assemblers, and linkers do?

- **Compiler:** translates high-level source code into a lower representation, possibly machine code or intermediate representation.
- **Assembler:** converts assembly statements into machine code and appropriate object metadata.
- **Linker:** combines code/data segments and resolves linkable references according to the platform model.
- **Loader:** sets up mappings, data, and execution entry point in coordination with the OS/runtime.

Not every program goes through **an identical toolchain**. A JIT compiler can emit machine code while running; an interpreter can evaluate bytecode directly.

### 24.2. Entry point is not necessarily `main`

In many C/C++ environments, `main` is the starting point from the **source program's perspective**. Yet the CPU may execute **runtime startup code** at another entry point before calling `main`. The runtime sets up libraries, environment, memory, and other mechanisms.

The same occurs in VM-based languages: the **OS process entry point** differs from the **application entry point** inside the runtime.

### 24.3. Does the CPU know where the file is located?

Once the loader sets up valid mappings, the CPU fetches **instruction bytes from the address space** via ISA/MMU mechanisms. The CPU does not necessarily know file paths like `C:\app.exe` or `/usr/bin/app`; managing files, permissions, and mappings is the responsibility of the OS/loader.

### 24.4. Ending a program

On our lesson's simulated machine, `HALT` stops the whole machine. In a user-mode application on a multitasking OS, a program usually **returns from its entry point** or **requests a process-exit service** rather than executing a CPU instruction privileged to halt the entire hardware system.

Saying "the HALT instruction is how every program ends" is wrong when moving from a **textbook machine** to a **real multitasking OS**.

## 25. Observing execution with a debugger and instruction traces

A debugger can support:

- Inspecting the **instruction pointer / PC** when paused.
- Reading **registers** and displaying their values.
- Viewing **disassembly**: machine instructions shown as mnemonics.
- Setting **breakpoints** to pause at an instruction address or source line.
- **Stepping** per instruction or per source line depending on tool capabilities.
- Inspecting the **stack** and call frames.
- Monitoring memory regions and branch conditions.

### 25.1. Instruction stepping vs. source stepping

**Stepping one machine instruction** typically advances one architectural instruction in the appropriate debug mode. **Stepping one source line** may execute **many machine instructions** or fewer than expected, because a source line can compile to multiple instructions, be optimized, inlined, or eliminated.

Example:

~~~c
int x = a + b;
~~~

The compiler may keep all three values in registers, optimize away unused results, or require multiple operations if data resides in memory. Do not expect exactly one `ADD` and one `STORE` for that line.

### 25.2. Performing manual traces using a template

When reading a short assembly snippet, construct a table:

| PC before | Instruction | Registers read | Data address read/written | Branch condition | Change | PC after |
|---|---|---|---|---|---|---|
| `0x0100` | LOAD R1,[addr] | — | Read `addr` | — | R1 gets value | `0x0104` |
| `0x0104` | ADDI R1,R1,#1 | R1 | — | — | R1 increases by 1 | `0x0108` |
| `0x0108` | BNEZ R1,target | R1 | — | R1 != 0? | Choose PC | `target` or `0x010C` |

**Golden rule:** on each row, evaluate using **the input state of that instruction** before writing the post-state; never use **an R1 value from an instruction that has not executed yet** to decide the current branch.

### 25.3. Breakpoints can affect observation

Real debuggers often use techniques such as **temporarily replacing an instruction with a trap**, hardware breakpoints, or OS control. Debugging can alter timing, thread schedules, and behavior of timing-sensitive bugs. **Tracing is helpful yet does not guarantee reproducing every race condition**.

### 25.4. When compiler optimizations are enabled

Do not assume every source variable has a **fixed memory location**. The compiler can keep variables in registers, split live ranges, remove unused variables, or merge computations. Debuggers attempt to map machine code back to source using debug info, yet that mapping may not be straightforward.

## 26. Verifying the instruction cycle as a state-transition system

We can describe a small CPU using **mathematical rules** rather than just drawing boxes.

Let state be:

\[
S=(pc,\ regs,\ mem,\ halted)
\]

and \(\operatorname{instr}(pc)\) be the instruction at address pc. In an overflow-free, exception-free model:

### 26.1. ADDI rule

If:

\[
\operatorname{instr}(pc)=ADDI(dst,src,k),
\]

then:

\[
\begin{aligned}
regs'[dst]&=regs[src]+k,\\
pc'&=pc+4,\\
mem'&=mem,\\
halted'&=halted.
\end{aligned}
\]

Registers other than `dst` remain unchanged. If `dst=src`, the right-hand side uses the **old value** `regs[src]`, then writes the new result; this avoids ordering confusion within a single update.

### 26.2. LOAD rule

If:

\[
\operatorname{instr}(pc)=LOAD(dst,address),
\]

then:

\[
regs'[dst]=mem32[address],\qquad
pc'=pc+4.
\]

Memory remains unchanged. On a real machine, validity conditions on **valid address**, access permissions, and data-read rules must be added.

### 26.3. STORE rule

If:

\[
\operatorname{instr}(pc)=STORE(address,src),
\]

then:

\[
mem32'[address]=regs[src],\qquad pc'=pc+4,
\]

while registers do not change. The comma here merely combines two postconditions; it does not mean the target address holds a machine instruction.

### 26.4. BNEZ rule

\[
pc'=
\begin{cases}
target,&regs[src]\neq0,\\
pc+4,&regs[src]=0.
\end{cases}
\]

Registers and data memory do not change during our simulated machine's BNEZ instruction.

### 26.5. Frame invariants

When proving a program correct, computing **new values** is not enough; we must specify which parts of state **do not change**.

Example:

~~~text
LOAD:     changes Rdest; does not write data memory
ADDI:     changes Rdest; does not write data memory
STORE:    changes one data word in memory; does not change registers
BNEZ:     changes PC conditionally; does not change R or data memory
~~~

These are **frame invariants** that prevent simulation bugs, such as accidentally having `STORE` modify a destination register or `ADDI` corrupt an unrelated data address.

### 26.6. Termination conditions and loops

In the positive counter example of section 10, if at the start of the loop \(R1=k>0\), after SUBI we have \(R1=k-1\). When k reaches 0, BNEZ does not take the branch.

A **termination proof** requires:

1. A non-negative quantity within the considered domain.
2. Strict decrease on every repeating loop iteration.
3. No overflow, exceptions, or external operations breaking the assumptions.
4. A stopping condition when the quantity reaches its base value.

Observing **a single completed trace** proves termination only for that trace; proving termination for all inputs in a domain requires a general argument.

## 27. A cross-layer scenario: an HTTP service counting requests

Suppose a web service receives HTTP requests and increments a counter `requests_total`. The programmer writes:

~~~python
requests_total += 1
~~~

A cross-layer view:

| Layer | What happens? |
|---|---|
| **Source language** | Incrementing a variable per Python rules |
| **Runtime/bytecode** | Interpreter or JIT code executes corresponding operations |
| **Machine instructions** | CPU executes loads, arithmetic, checks, stores, or specialized ops |
| **Memory** | Cache/MMU and memory hierarchy determine where data is found |
| **Operating system** | Schedules threads, provides network I/O, handles interrupts/events |
| **Network** | Request data traverses network device/stack to the application |
| **Concurrency** | Multiple requests can cause racing updates to the counter |
| **Persistent data** | Surviving restarts requires storage/DB |

### 27.1. Executing one instruction correctly does not guarantee business correctness

If two requests arrive simultaneously, incrementing the variable may:

1. Read the old value.
2. Compute the new value.
3. Write it back.

Two processes/threads can **read the same old value**, and the second write **overwrites** the first. Depending on Python/runtime environment and data access, one cannot assume source `+=` yields an **atomic increment across all environments**.

Solutions depend on scope:

- If **single-threaded**, the sequential model may suffice.
- If **multi-threaded**, use synchronization or runtime atomics.
- If **multi-process**, a lock inside one process is insufficient.
- If **multi-machine**, use proper atomic/transactional updates in a distributed datastore or counting service.

### 27.2. CPU and distributed data

A `STORE` to RAM on machine A **does not mean** data has reached machine B's RAM or the database. Network communication, disk writes, replication, transaction commits, and recovery live at other layers.

Knowing the CPU cycle helps understand basic physical operations; proving **a system-wide counter is accurate** requires concurrency, transaction, and distributed models.

### 27.3. One request does not correspond to one instruction cycle

An HTTP request can pass through many functions, many syscalls, many kernel tasks, and millions of CPU instructions. "One request" is an **application work unit**, not **one machine instruction**. Thus request performance must measure CPU, I/O, network latency, DB, and concurrent load.

## 28. Common pitfalls when learning the CPU cycle

| Confusion | Why it is wrong/incomplete | Accurate mindset |
|---|---|---|
| "CPU runs Python code line by line." | CPU runs machine code; runtime executes Python semantics | Separate source code / VM / ISA |
| "An instruction cycle always takes three clock ticks." | Fetch/decode/execute are **conceptual stages** | Separate clock ticks and instructions |
| "PC counts instructions executed." | PC usually stores an address in the instruction stream | Track PC before/after fetch |
| "After each instruction PC increases by 1." | Addressing is byte-based and instruction lengths vary | Know ISA instruction sizes and branches |
| "FETCHing LOAD reads the variable." | Fetch retrieves the **instruction code**; LOAD execute reads **data** | Separate I-fetch and data load |
| "IR is one explicit visible register on every CPU." | Textbook IR may be implemented by multiple structures | Separate functional model and hardware |
| "Decode already computes the result." | Decode identifies operation/operands | Execute and writeback update results |
| "ADD always accesses RAM." | Register addition can use register operands | Check addressing mode |
| "STORE modifies the destination register." | STORE writes source data out to memory | Distinguish LOAD and STORE |
| "HALT is how every user-mode app exits." | Apps normally ask the OS to exit the process | Distinguish simulated machine and OS |
| "Every architecture has Z/N/C/V flags." | Flag and branch designs differ | Check the specific ISA |
| "Carry always means signed overflow." | Signed overflow and unsigned carry differ | Identify signedness and width |
| "PC increments sequentially so loops are impossible." | Branches/jumps overwrite PC | Trace conditions and targets |
| "Once an instruction finishes, data is in DRAM." | Store buffers and caches can hold data | Distinguish commit, visibility, persistence |
| "Higher clock speed always runs faster." | Instruction count, CPI, and memory stalls differ | Analyze all three factors |
| "Pipelining makes one instruction take one cycle." | Pipelining mainly increases throughput | Separate latency and throughput |
| "CPU automatically uses new R1 before ready." | Hazards require forwarding/stalls/scheduling | Track RAW / load-use |
| "Out-of-order breaks program ordering." | CPU must preserve architectural semantics | Separate internal execute and retire |
| "Cache miss is a page fault." | Cache miss, TLB miss, and page fault are distinct events | Examine each memory layer |
| "Program addresses are always real RAM addresses." | OS typically uses virtual memory / MMU | Separate virtual and physical |
| "Every faulting instruction increments PC and continues." | Exception handlers and restart rules vary | Check exception semantics |
| "An increment in code is atomic across threads." | May be a read–modify–write sequence | Use synchronization/atomics |
| "Count machine instructions by source line count." | Compilers and runtimes do not map 1–1 | Use disassembly/profilers at the right layer |
| "If CPU works right, the whole app is right." | Data, OS, network, and transactions still cause bugs | Verify cross-layer |

### 28.1. Edge cases and errors to test when simulating a CPU

**PC missing from instruction table:** the simulator should raise a controlled error, not execute arbitrary data.

**Unsupported instruction:** must have a rule reporting an invalid instruction.

**Destination register equals source:** `ADDI R1,R1,#1` uses old R1 to compute, then updates.

**LOAD from invalid address:** must specify a memory error, not silently return 0 unless part of the contract.

**PC branches to unaligned address:** must define ISA/simulator rules for valid instruction addresses.

**Infinite loop:** simulator uses a step budget to avoid hanging in tests.

**Overflow:** to simulate real 32-bit registers, mask results and handle signed/unsigned rules accurately.

**Interrupts/exceptions:** do not force every event into sequential PC increments.

**Concurrent behavior:** a sequential simulator cannot verify all interleavings of two threads by itself.

## 29. Practice exercises: trace like a CPU

Try solving before checking answers. From Exercise 4 to Exercise 13, assume by default the **lesson's simulated CPU**: 4-byte instructions, PC starts at the instruction about to be fetched, 32-bit LOAD/STORE, `BNEZ` tests the register, no exceptions, and no overflow. Exercises outside this scope state their own conditions.

**Exercise 1 — Identify three stages.** Briefly explain the purpose of FETCH, DECODE, and EXECUTE. In the five-stage model, what are the two additional stages usually called?

**Exercise 2 — Source code and machine code.** Why can't the CPU directly treat the Python line `total += 1` as an instruction of a universal ISA? Trace one path from Python to CPU instructions.

**Exercise 3 — Components.** State the distinct roles of `PC`, `IR`, register `R1`, `ALU`, `MAR`, and `MDR`. Which components are textbook concepts that might not exist under those exact names on a real CPU?

**Exercise 4 — Sequential address.** A 4-byte instruction sits at address `0x010C`. After fetch and assuming no branch is taken, what is the next instruction's PC?

**Exercise 5 — Two different reads.** For `0x0100: LOAD R1,[0x0200]`, why does fetching at `0x0100` not mean the CPU has already obtained the variable's value at `0x0200`?

**Exercise 6 — Decode.** For `ADD R5,R2,R4`, identify opcode, source 1, source 2, and destination per the lesson's convention. Assuming R2=6, R4=9, what is R5 afterward?

**Exercise 7 — State table.** Before `ADDI R1,R1,#3`: R1=5, R2=8, PC=`0x0100`. Compute R1, R2, and PC after the instruction. What happens to data memory?

**Exercise 8 — Increment variable.** Initially R1=0, `M32[0x0200]=17`. Run sequentially:

~~~asm
0x0100: LOAD  R1, [0x0200]
0x0104: ADDI  R1, R1, #2
0x0108: STORE [0x0200], R1
0x010C: HALT
~~~

Give R1 and `M32[0x0200]` after each instruction, plus PC when halted.

**Exercise 9 — Unconditional jump.** Code:

~~~asm
0x0100: LI   R1, #1
0x0104: JMP  0x0110
0x0108: ADDI R1, R1, #100
0x010C: ADDI R1, R1, #1000
0x0110: ADDI R1, R1, #2
0x0114: HALT
~~~

After halting, what is R1? Which instructions do not execute?

**Exercise 10 — Conditional branch.** For `0x010C: BNEZ R3,0x0100`, if R3=0 what is PC after the instruction? If R3=7 what is PC?

**Exercise 11 — Countdown three times.** Use the exact `LOAD→SUBI→STORE→BNEZ→HALT` program from section 10, but with `M32[0x0200]=3` initially. What is the final memory value? How many times does SUBI execute? How many total **architectural instructions** execute including HALT?

**Exercise 12 — Proving termination.** For Exercise 11's program, state a progress measure and the conditions required to conclude the loop terminates.

**Exercise 13 — Frame invariant.** For `STORE [0x0200],R1`, besides updating data at the target address and sequential PC, is the simulated machine allowed to change R1? Why?

**Exercise 14 — Cycles and time.** A task is measured at **20 million architectural instructions**, average CPI **1.5**, on a CPU running steadily at **1.5 GHz** in the simple model. Estimate cycle count and CPU time.

**Exercise 15 — Ideal pipeline.** With a 5-stage pipeline and 8 independent instructions, no stalls, 1 cycle per stage, what is the minimum number of cycles for the eighth instruction to finish per the lesson's formula?

**Exercise 16 — Latency/throughput.** A pipeline can complete on average one instruction per cycle once full. Does that prove each instruction takes only one cycle from fetch start to writeback?

**Exercise 17 — RAW hazard.** Consider:

~~~asm
ADD R1, R2, R3
ADD R4, R1, R5
~~~

What data dependency exists? Name two ways a pipeline can handle it.

**Exercise 18 — Load-use.** Why do `LOAD R1,[addr]` followed by `ADD R2,R1,R3` typically create a wait condition compared to two independent additions?

**Exercise 19 — Branch hazard.** A CPU is fetching `ADD` immediately after `BNEZ` without yet knowing if the branch is taken. When mispredicted, what must it do with instructions on the wrong predicted path?

**Exercise 20 — Signed overflow.** Compute the 8-bit sum `0x7F+0x01` keeping the low 8 bits. Explain why the result reads as negative in two's complement even though the mathematical sum is 128.

**Exercise 21 — Carry and overflow.** With 8 bits, does `0xFF+0x01` produce a carry-out bit? If the two operands are interpreted as signed \(-1\) and \(1\), does the addition have signed overflow?

**Exercise 22 — Endianness.** Store the 32-bit word `0x12345678` at address `0x0200`. List the four bytes at increasing addresses in little-endian and big-endian.

**Exercise 23 — Alignment.** Why on some ISAs can a 32-bit LOAD at `0x0201` differ markedly in cost or validity from a LOAD at `0x0200`?

**Exercise 24 — Cache and TLB.** Distinguish **cache miss**, **TLB miss**, and **page fault**. Does a TLB miss necessarily cause a page fault?

**Exercise 25 — Memory permissions.** A memory page is readable but not executable. When the CPU uses PC to fetch an instruction from that page, what can happen on a system supporting execute permissions?

**Exercise 26 — Interrupts and exceptions.** Give one example of an exception tied to the running instruction and one interrupt tied to a device event. Why can't PC always default to returning to `PC+4`?

**Exercise 27 — System calls.** In an ordinary application, why does `read(fd,buffer,n)` need to communicate with the kernel instead of reading any memory/device arbitrarily?

**Exercise 28 — Context switch.** If the OS switches from thread A to B and back to A, what minimal architectural state must be preserved so A resumes correctly under contract?

**Exercise 29 — Concurrent read–modify–write.** A counter in RAM starts at 41. Two threads both run `LOAD; ADDI #1; STORE` without synchronization. Give an interleaving where the counter ends at **42** instead of 43.

**Exercise 30 — Out-of-order.** Among three instructions, I1 is a slow LOAD, I2 is an independent ADD, and I3 uses results of I1 and I2. Why can the CPU execute I2 early? Does this mean I2 is always observed as committed before I1?

**Exercise 31 — Simulation.** In section 14's Python code, if PC points to an address absent from `program`, what does `step` do? Why is that check useful?

**Exercise 32 — Model structure.** Why is simulating with a `tuple` like `("ADDI","R1","R1",1)` not yet simulating real machine-code byte fetch/decode?

**Exercise 33 — Debugging.** Why does "step one source line" not always correspond to one "step instruction"? Name two compiler optimizations that complicate the mapping.

**Exercise 34 — From CPU to application.** An HTTP service handles requests slowly. Why is counting `ADD` instructions in the service's code insufficient to diagnose the cause? Name at least four other layers or factors.

**Exercise 35 — Tracing faults.** A LOAD causes a page fault because the data page is not yet in RAM, though the mapping can be completed. If the kernel handles it successfully, what can it do so the program continues? Can we assume the LOAD completed before the fault?

### Answers and solutions

1. **FETCH** retrieves the instruction to process from PC; **DECODE** determines opcode, operands, and mode; **EXECUTE** applies the effect per the ISA. The 5-stage model typically adds **Memory access (MEM)** and **Writeback (WB)**.
2. Python is a source/runtime language, not a universal CPU ISA. One path: Python code → bytecode/runtime structures → interpreter or JIT → runtime machine instructions executed by the CPU. Details depend on implementation.
3. **PC** locates the next instruction, **IR** holds the instruction in the model, **R1** holds register data, **ALU** does arithmetic/logic, **MAR** holds access address in the model, **MDR** holds data transferred with memory. Single-register IR/MAR/MDR are **functional models**, not required to appear with those exact names in every CPU.
4. `0x010C + 4 = 0x0110`. Instruction size is **4 bytes**, so it does not increment by 1.
5. Fetch retrieves **the machine code of LOAD at `0x0100`**; after decode, LOAD itself performs **data access at `0x0200`**. These are two read operations with different purposes.
6. Opcode **ADD**; sources **R2**, **R4**; destination **R5**. By convention `R5 ← 6+9 = 15`.
7. New R1 **8**, R2 stays **8**, new PC **`0x0104`**. ADDI does not write data memory under the contract. R1 and R2 both equaling 8 does not mean R2 was written.
8. After LOAD: **R1=17, M=17, PC=0x0104**. After ADDI: **R1=19, M=17, PC=0x0108**. After STORE: **R1=19, M=19, PC=0x010C**. After HALT: preserves R1/M and **halts with PC=0x0110** per the model.
9. R1 receives 1 from LI, jumps to `0x0110`, then increments by 2 so finally **R1=3**. The two instructions at `0x0108` and `0x010C` **do not execute** along this path.
10. If R3=0, branch not taken, PC **`0x0110`**. If R3=7, branch taken, PC **`0x0100`**.
11. Final memory is **0**. SUBI executes **3 times**. Total instructions: **1 LOAD + 3×(SUBI,STORE,BNEZ) + 1 HALT = 11 architectural instructions**.
12. After LOAD, R1=3 is a positive integer. Each iteration decreases it by **1**; when R1=0, BNEZ does not jump. Conditions: initial data is a **non-negative/positive** integer, no overflow, no other thread modifies data or registers, and instructions/addresses are valid.
13. **No.** STORE reads R1 as a source operand to write memory; R1 stays unchanged per **frame invariant**. PC advances sequentially unless another event occurs.
14. Cycles \(20\text{ million}\times1.5=30\text{ million}\). Time \(30\times10^6/(1.5\times10^9)=0.02\) seconds, i.e. **20 ms**, assuming fixed frequency/CPI in the model.
15. With k=5 and N=8, minimum cycles **\(5+8-1=12\)**, assuming zero stalls and one cycle per stage.
16. **No.** One instruction still passes through the stages, potentially taking 5 cycles from IF to WB; **throughput** of one instruction/cycle only means multiple instructions **overlap**.
17. RAW on **R1**: the second ADD must read the value of R1 produced by the first ADD. Can use **forwarding/bypassing**, **stall**, or reorder independent instructions if valid.
18. LOAD data is ready only after memory access, which can be later than ALU values. The dependent ADD on R1 must wait for valid data; a **load-use hazard** may require a bubble.
19. The CPU must **squash or nullify architectural effects** of wrong-path instructions, restore the proper fetch/PC stream, and continue. Microarchitectural traces such as caches may still have separate effects.
20. Low 8-bit sum is **`0x80` = `1000 0000`**. In 8-bit two's complement, it represents **−128**, while 127+1=128 exceeds the signed 8-bit range. This is **signed overflow**.
21. **Carry is produced** out of bit 8, with low 8 bits equal to 0. For signed numbers, \(-1+1=0\) has **no signed overflow**.
22. Little-endian: **`78 56 34 12`** at `0x0200..0x0203`. Big-endian: **`12 34 56 78`**.
23. `0x0200` is divisible by 4, whereas `0x0201` is not. An ISA/microarchitecture may allow unaligned LOAD at extra cost or raise an **alignment fault**.
24. **Cache miss:** data/instruction missing in queried cache. **TLB miss:** translation missing in TLB. **Page fault:** page mapping/permission/residency triggers an exception condition per OS/ISA. **A TLB miss does not necessitate a page fault.**
25. The CPU may raise an **execution protection exception**, such as an instruction fetch fault / NX violation, depending on ISA/OS. Read permission does not imply execute permission.
26. Exception: **LOAD accessing an unmapped or unauthorized page**. Interrupt: **timer or I/O device**. Return address depends on the event; it may need to **retry the faulting instruction**, resume at the next instruction, or switch threads, rather than always `PC+4`.
27. User mode has restricted access to devices and privileged memory. Calling `read` via libraries/ABI and syscall lets the kernel **verify permissions, manage file descriptors, and execute I/O**.
28. Preserve **PC/instruction pointer**, required **architectural registers**, **stack pointer**, necessary condition/privilege state, and address-space context per contract. Exact saving duties are split across hardware/kernel/ABI.
29. Both A and B **LOAD 41**, A computes 42, B also computes 42, A STOREs 42, B STOREs 42. Final result **42**, even though both threads performed a local increment. Atomics/synchronization are required to protect the logical increment.
30. I2 does not depend on I1's LOAD result, so execution units can process I2 while I1 waits on data. **No**: early internal computation does not mean all architectural effects committed early, because CPUs use retirement/precise exceptions.
31. `step` checks `old_pc not in program` and raises **`ValueError`**. This prevents silently fetching non-existent "instructions" and provides a test hook for control-flow bugs.
32. The `tuple` already contains opcode and operands in Python form, i.e., **structurally pre-decoded**. It omits machine-code bytes, opcode bits, bit lengths/formats, field decoding, memory permissions, and timing.
33. One source line can generate **many machine instructions**; compilers can **inline functions**, **eliminate unused computations/variables**, **keep values in registers**, and **reorder code**. Hence source steps and instruction steps do not map 1–1.
34. Consider **cache misses/DRAM**, **CPU pipeline/branch prediction**, **OS scheduling**, **network I/O**, **DB queries**, **concurrency locks**, **GC/runtime**, and **device speeds**. ADD count reflects only a small fraction of the work.
35. The kernel can **load the page or complete the mapping**, update memory state, and **retry the LOAD** per exception rules. One must not treat LOAD as completed before the fault; know which architectural effects are permitted prior to retry.

## 30. Self-assessment checklist

- [ ] I can describe **fetch, decode, execute** and know when to split memory/writeback.
- [ ] I distinguish **source language**, **assembly**, **machine code**, **ISA**, and **microarchitecture**.
- [ ] I can state the roles of **PC, IR, ALU, register file, control unit, and memory**.
- [ ] I know `MAR/MDR` are **memory-model concepts**, not required to have those exact names on every CPU.
- [ ] I understand PC stores an **instruction address**, not a count of executed instructions.
- [ ] I can compute sequential PC from **instruction size** and point out when branches overwrite PC.
- [ ] I distinguish **fetching a LOAD instruction** from **LOADing its data**.
- [ ] I understand which state components register ADD, LOAD, STORE, BNEZ, and HALT modify.
- [ ] I can build a trace table of **PC before, instruction, registers read, data read/written, PC after**.
- [ ] I can trace the **variable increment** and **countdown loop** examples by hand.
- [ ] I understand branch conditions are represented via **state/flags/registers** per ISA.
- [ ] I distinguish **carry** from **signed overflow**, and signed from unsigned numbers.
- [ ] I understand **byte addressing**, **endianness**, and **alignment**.
- [ ] I know `CALL/RET` must manage the **return address** and call context.
- [ ] I distinguish **instruction cycle**, **clock cycle**, **latency**, **throughput**, and **CPI**.
- [ ] I can estimate approximate CPU time from **instruction count, CPI, and clock frequency**.
- [ ] I understand why **pipelining** increases instruction overlap.
- [ ] I recognize **RAW, load-use, control, and structural hazards**.
- [ ] I know forwarding, stalls, branch prediction, or register renaming handle certain hazards.
- [ ] I distinguish **out-of-order internal execution** from **architectural state commit**.
- [ ] I know cache misses, TLB misses, and page faults **are not the same event**.
- [ ] I understand the roles of **MMU, page tables, and read/write/execute permissions**.
- [ ] I distinguish **synchronous exceptions**, **hardware interrupts**, and **system calls**.
- [ ] I understand the OS saves/restores state during a **context switch**.
- [ ] I know a multi-instruction read–modify–write sequence **is not automatically atomic** across threads.
- [ ] I can describe a simulated CPU as a **state-transition system** and state frame invariants.
- [ ] I know how to use traces/debuggers to inspect **PC and registers** instruction by instruction.
- [ ] I distinguish user-mode process exit from **CPU HALT** in a simulated machine.
- [ ] I can connect CPU activity to **compilers, runtimes, OS, networks, and databases**.
- [ ] I understand the three-step diagram is a **conceptual foundation**, not a complete description of every modern CPU detail.

**Core takeaway:** when executing a machine program, the CPU uses **PC to identify the instruction to fetch**, decodes instruction bits per the **ISA**, and executes the corresponding state transition — computing, loading/storing data, branching, or entering special handling. The **fetch–decode–execute** model enables precise step-by-step tracing and explains why programs do what they do. To understand real computers, combine this model with **pipelines, caches, virtual memory, exceptions, interrupts, scheduling, and concurrency**, while always distinguishing **architectural instruction behavior** from **how microarchitecture implements and optimizes that behavior**.
