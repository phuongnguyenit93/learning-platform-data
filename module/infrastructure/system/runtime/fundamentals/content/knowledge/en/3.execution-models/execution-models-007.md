# Stack Machine and Register Machine Models

When a program runs, the execution engine must know **where to get operands, which operation to perform, and where to place the result**. There are two common ways to organize this: **stack machines** and **register machines**. They differ primarily in how instructions specify where the values being processed reside.

In the **RUNTIME_FUNDAMENTALS** module, this material belongs to **program and software execution models in general**, independent of programming language. The exact same computation can be expressed in either model; programs can be interpreted, compiled, or translated between representations both before and during execution.

## 1. What Questions Does an Execution Model Answer?

Consider an operation:

~~~text
result = (a + b) * (c - d)
~~~

To execute this operation, an execution engine must clarify:

1. **What is the current instruction?** The instruction pointer or program counter (PC) identifies the next execution position.
2. **Where are input values located?** They may be in memory, temporary value storage, registers, or another source.
3. **How do instructions specify operands?** They are popped implicitly from the top of a stack, or named explicitly via register names/indices.
4. **Where does the result go?** It may be pushed onto the stack, assigned to a destination register, or written to memory.
5. **How does control advance?** The system steps to the next instruction, branches, calls a function, or terminates.

From a modeling perspective, runtime state can be represented as:

~~~text
Stack machine:    State = (PC, operand_stack, memory, ...)
Register machine: State = (PC, register_file, memory, ...)
~~~

The ellipsis reminds us that real systems also track call info, exceptions, permissions, devices, and so on. **Stack machine** and **register machine** emphasize only operand handling; they do not describe all runtime services.

Here, the word *machine* may refer to an **abstract machine** defined by an instruction set, a **bytecode execution engine**, or a hardware instruction-set design style. A separate physical machine need not exist for each model.

## 2. Stack Machine

### 2.1. Principle: Operands Sit on Top of the Stack

A stack machine uses an **operand stack** to hold temporary values. Instructions typically pop values from the top of the stack and push results back onto it. The stack follows the **last in, first out** (LIFO) principle.

Basic operations:

| Operation | Meaning |
|---|---|
| **PUSH value** | Place a value onto the top of the stack. |
| **POP** | Remove and discard the value at the top of the stack. |
| **DUP** | Duplicate the top value, usually without removing the original. |
| **ADD** | Pop the top two values, add them, and push the result. |
| **SUB** | Pop the top two values, subtract in defined order, and push the result. |

For example, when the stack currently holds two values:

~~~text
         BEFORE ADD               AFTER ADD
       ┌────────────┐
Top  → │ b          │       ┌────────────┐
       ├────────────┤       │ a + b      │ ← Top
       │ a          │       └────────────┘
       └────────────┘

ADD: pop b first, then a; place a + b onto the stack.
~~~

Arithmetic instructions can **omit explicit operands** in the instruction encoding because their locations are implicitly fixed at the top of the stack. Thus this design is often called a **zero-address** instruction model for arithmetic operations. This does not mean *every* instruction lacks operands: loading a constant, reading a variable, or jumping to a target still requires parameters.

### 2.2. Executing an Expression

Let us use a hypothetical instruction set:

- **LOAD x**: read the value of variable x from memory and push onto the stack.
- **ADD**: pop right, then left; push left + right.
- **SUB**: pop right, then left; push left - right.
- **MUL**: pop right, then left; push left × right.
- **STORE x**: pop the top value from the stack and write into variable x.

This is an **illustrative instruction set**, not mandatory syntax of any specific CPU or language:

~~~text
LOAD a
LOAD b
ADD
LOAD c
LOAD d
SUB
MUL
STORE result
~~~

Representing the stack as **[bottom, ..., top]**, the execution trace is:

| Step | Instruction | Stack After Execution |
|---:|---|---|
| 0 | Start | [] |
| 1 | LOAD a | [a] |
| 2 | LOAD b | [a, b] |
| 3 | ADD | [a+b] |
| 4 | LOAD c | [a+b, c] |
| 5 | LOAD d | [a+b, c, d] |
| 6 | SUB | [a+b, c-d] |
| 7 | MUL | [(a+b)*(c-d)] |
| 8 | STORE result | []; result receives the outcome |

With a = 2, b = 3, c = 10, d = 4, the calculation is (2+3) × (10-4) = **30**. The SUB step must preserve order: **the first popped operand is the right-hand side**, yielding c-d rather than d-c.

Because operations target the top of the stack, expression code tends to be compact. However, to tell which values an instruction consumes, a reader typically must **track preceding instructions and stack state**.

### 2.3. Stack Depth and Common Errors

Suppose each instruction has a **stack effect** described by the count of values consumed and produced:

| Instruction | Values Popped | Values Pushed | Depth Change |
|---|---:|---:|---:|
| LOAD x | 0 | 1 | +1 |
| ADD, SUB, MUL | 2 | 1 | -1 |
| DUP | 1 | 2 | +1 |
| STORE x | 1 | 0 | -1 |

The machine must prevent **stack underflow**: for instance, executing ADD with only one value lacks operands. An engine may detect the error at runtime; a system with a code **verification** pass may also catch it before allowing execution.

When branches diverge and reconverge at the same instruction location, many stack machines require incoming paths to produce stack states **compatible in depth and value types**. This ensures the next instruction knows what kind of operands it will pop. Exact rules vary across machines.

### 2.4. An Operand Stack Is Not Every Kind of Stack

The word *stack* appears in several places:

| Concept | What Is It Used For? | Synonymous With Operand Stack? |
|---|---|---|
| **Operand stack** | Holds intermediate values for operations in the stack machine model. | This is the stack under discussion. |
| **Call stack** | Tracks calls, return points, local variables, or call frames. | No; both functions can be separate or integrated. |
| **Process/thread stack memory** | Memory region often used by an OS or runtime for call stacks and temporary data. | Not required; an operand stack can be simulated with an array or other structure. |
| **Stack data structure** | LIFO structure used in application algorithms. | Same LIFO principle, different purpose. |

A stack machine is **not forced to read/write RAM after every instruction**. An execution engine can hold part of the stack in CPU registers, use caches, or optimize entire expressions into different machine instructions. *Stack* here is the semantic model for operands.

## 3. Register Machine

### 3.1. Principle: Operands Are Explicitly Named by Register

A register machine stores temporary values in a set of named or indexed locations, typically denoted R0, R1, R2, ... Instructions specify **source registers** and usually a **destination register**. Operand order does not depend on which value was pushed last.

~~~text
Registers before instruction:

R1 = a         R2 = b         R3 = ?

Instruction: ADD R3, R1, R2
                 └dest └src1 └src2

Registers after instruction:

R1 = a         R2 = b         R3 = a + b
~~~

The instruction above has an **explicit three-operand** format. Many other machines use a two-operand form, e.g., ADD R1, R2 meaning R1 = R1 + R2. There are also single-operand instructions or implicit operands. Hence a **register machine does not require every instruction to have three addresses**.

### 3.2. Expressing the Same Computation

Using hypothetical instructions:

- **LOAD Rd, x**: read variable x from memory into register Rd.
- **ADD Rd, Ra, Rb**: assign Rd = Ra + Rb.
- **SUB Rd, Ra, Rb**: assign Rd = Ra - Rb.
- **MUL Rd, Ra, Rb**: assign Rd = Ra × Rb.
- **STORE x, Rs**: write value of Rs into variable x.

The computation result = (a+b)*(c-d) can be written:

~~~text
LOAD R1, a
LOAD R2, b
ADD R3, R1, R2

LOAD R4, c
LOAD R5, d
SUB R6, R4, R5

MUL R7, R3, R6
STORE result, R7
~~~

Intermediate values have explicit locations:

| Step | Instruction | Key Result |
|---:|---|---|
| 1–2 | LOAD R1, a; LOAD R2, b | R1 = a; R2 = b |
| 3 | ADD R3, R1, R2 | R3 = a+b |
| 4–5 | LOAD R4, c; LOAD R5, d | R4 = c; R5 = d |
| 6 | SUB R6, R4, R5 | R6 = c-d |
| 7 | MUL R7, R3, R6 | R7 = (a+b)*(c-d) |
| 8 | STORE result, R7 | result receives the outcome |

In the example, both stack code and register code have **8 illustrative instructions**. That count **says nothing about performance**: real instruction sets differ in instruction counts, instruction size, memory accesses, interpreter dispatch, and processing cost.

Importantly, in **MUL R7, R3, R6**, the multiplication sources appear right on the instruction. To know which operands are used, a reader does not have to reconstruct an entire stack state. Still, one needs to know **which instructions produced the values in R3 and R6**.

### 3.3. Value Reuse and Live Ranges

If a value is needed multiple times, a register machine can reference the same register repeatedly while its value remains intact:

~~~text
ADD R3, R1, R2    ; R3 = a+b
MUL R4, R3, R3    ; R4 = (a+b)*(a+b)
~~~

A stack machine also has reuse mechanisms, such as DUP:

~~~text
LOAD a
LOAD b
ADD
DUP
MUL
~~~

This shows **neither model monopolizes intermediate value reuse**; the difference lies in how reuse is expressed.

In a register machine, each value has a **live range**: from when it is produced to the last use needing it. If available registers are limited, the compiler or engine may have to **reuse registers** or **spill temporary values to memory** and reload them later.

For example:

~~~text
LOAD R1, a
LOAD R2, b
ADD R1, R1, R2    ; Overwrites R1: no longer need to keep value a
~~~

Overwriting is valid only if the old value of R1 is no longer needed. Overwriting too early produces wrong results.

### 3.4. Virtual Registers vs. Hardware Registers

One easy point of confusion is the term *register*:

- **Registers in a virtual machine model** are value-storage slots defined by the virtual instruction set. They may be implemented as an array, memory inside an execution frame, or optimized CPU registers.
- **Hardware registers** are storage locations inside a processor, with counts and usage rules dictated by hardware architecture.
- **Registers in a compiler's intermediate representation** can be logical names for temporaries, sometimes outnumbering physical registers.

Never assume R1 of an abstract register machine necessarily maps to a CPU register named R1. Mapping depends on the interpreter, compiler, and execution platform.

## 4. Direct Comparison by State and Instructions

| Aspect | Stack Machine | Register Machine |
|---|---|---|
| **Where temporaries live** | Operand stack in LIFO order. | Set of named or indexed registers. |
| **Operand specification** | Most operations take implicitly from top of stack. | Operations usually name source registers explicitly. |
| **Where results go** | Usually pushed onto top of stack. | Usually written to a destination register. |
| **Arithmetic instruction form** | Usually compact, may omit operand indices. | Usually carries more indices/identifiers. |
| **Value tracking** | Must track stack depth and contents. | Must track values and live ranges per register. |
| **Value reuse** | Uses DUP, swaps, reloads, or local saves depending on ISA. | Often just references the same register again. |
| **Correctness constraints** | Avoid underflow; match stack state at control-flow merge points. | Avoid reading uninitialized values, overwriting live values, or invalid register indices. |
| **Code representation** | Can have short instructions, yet may need extra stack-shuffling ops. | Can avoid some intermediate moves, yet instructions may be wider due to register indices. |
| **Optimization** | Engine can infer and transform stack operation streams. | Data dependencies are often explicit via register references. |
| **Usage environments** | Abstract machines, bytecode, some hardware instruction designs. | Abstract machines, bytecode, many hardware instruction architectures. |

**One cannot deduce which model always has fewer instructions, runs faster, or uses less memory** from this table alone. Real outcomes depend on program shape, instruction encoding, memory organization, translator/interpreter, and optimization level.

## 5. Why Do the Two Models Lead to Different Engine Designs?

### 5.1. Single-Instruction Execution Loop

A **stack-machine interpreter** might implement the SUB concept as:

~~~text
when encountering SUB:
    right = operand_stack.pop()
    left  = operand_stack.pop()
    operand_stack.push(left - right)
    advance_to_next_instruction()
~~~

For a **register-machine interpreter**, the instruction carries indices of value storage slots:

~~~text
when encountering SUB dest, src1, src2:
    registers[dest] = registers[src1] - registers[src2]
    advance_to_next_instruction()
~~~

This is **semantic pseudocode**, not implying a real engine must call `pop()` functions or index a `registers[]` array literally. In optimized implementations, operations can be fused, substituted, compiled to machine code, or executed directly on the CPU.

### 5.2. Instruction Decoding, Operand Access, and Dispatch

In an interpreter, each instruction generally must be **fetched and decoded**, after which the engine **selects the matching action** (*dispatch*). If a stack representation uses more stack-manipulation instructions, dispatch count may rise. If a register representation encodes multiple operand indices, each instruction may require more bytes or decoding work.

This is a **conditional trade-off**:

- Shorter instructions can help code density and instruction-cache efficiency, without guaranteeing fewer executed instructions.
- Direct register references can eliminate stack-reordering ops in some programs, yet require encoding names/indices and managing temporaries.
- Stack bytecode can be compiled to register-based machine code; register bytecode can be interpreted using data structures in RAM.
- Measured performance also depends on caches, branches, branch prediction, interpreter implementation, AOT/JIT compilation, and workload characteristics.

Therefore, when comparing performance, **measure the entire execution path on the same workload**: program size, startup time, execution time, peak memory, throughput, or latency depending on goals.

### 5.3. Suitability for Verification and Optimization

A stack machine allows describing **each instruction's effect on stack depth**. A verifier can track state across branches to catch instructions consuming too many values or merges with incompatible stack states.

A register machine makes **definition–use** (*def-use*) value relationships explicit. Optimization tools can analyze which registers are live, which instructions produce dead values, and where registers can be reused.

**Both can be analyzed and optimized.** Compilers routinely convert code through various intermediate representations, so the input instruction style does not dictate the final machine-code structure.

## 6. Control Flow, Calls, and Program State

### 6.1. Branching

Consider the rule: if temperature exceeds limit, turn fan on.

Hypothetical stack code might execute:

~~~text
LOAD temperature
LOAD limit
GT
JUMP_IF_FALSE end_if
TURN_FAN_ON
end_if:
~~~

Here, GT pops two values and pushes a condition value; JUMP_IF_FALSE pops the condition from the top of the stack to decide whether to jump.

A register machine can express the condition via a destination register:

~~~text
LOAD R1, temperature
LOAD R2, limit
GT R3, R1, R2
JUMP_IF_FALSE R3, end_if
TURN_FAN_ON
end_if:
~~~

Both snippets share the same goal. Real systems may also offer combined **compare-and-branch** instructions, condition flags, or jump instructions consuming operands differently. The examples above illustrate only operand selection.

In the stack model, a verifier or code generator ensures the stack at label `end_if` has a valid state when reached from any branch. In the register model, it ensures which registers are initialized and hold valid values along every path.

### 6.2. Function Calls Do Not Turn a Stack Machine Into a Call Stack

When a program calls a function, the system must store a **return address** and potentially parameters, local variables, and error-handling info. This mechanism typically involves **call frames** and a **call stack**.

In a stack VM, each call frame may hold its own operand stack; in a register VM, each call frame may hold its own set of virtual registers. Both can use a call stack to track nested calls. How calls are organized is an **orthogonal design dimension** from using an operand stack or registers for arithmetic.

### 6.3. Saved and Restored State

When an execution engine pauses, switches tasks, or handles an error, relevant state may include:

- The instruction position currently executing or next to execute.
- The operand stack or registers holding live needed values.
- Call frame information, memory regions, and active resources.
- Exception-handling, synchronization, or other runtime state if present.

How much and how state is saved depends on the engine. Not every instruction has to back up all of those components; many values are modified in place or saved only when actually needed.

## 7. Where Do These Models Appear in Practice?

**In virtual machines and bytecode:** an intermediate instruction set can be designed around a stack model so operations take implicit operands, or around a register model so each instruction names source/destination slots. For instance, JVM bytecode and WebAssembly instruction semantics are described around an *operand stack*; the Dalvik bytecode format is an example organized around *virtual registers*. These are examples of **execution-engine and instruction-set design**, not implying programs written in a given language can use only one model.

**In hardware architecture:** many common CPUs have architectural registers and instructions operating on them. Still, a register-oriented architecture can support memory or stack instructions; a CPU also uses a stack for calls without becoming a *stack machine* in the sense of arithmetic instructions primarily taking operands from an operand stack.

**In compilers:** input may be expressions or syntax trees; tooling can emit stack bytecode, an intermediate representation with temporaries, or machine code using registers. An optimizing compiler is not forced to preserve the operand structure of the initial representation.

**In programs running on an OS vs. bare hardware:** both environments can employ whichever execution model fits. Bare-hardware programs can run on register-oriented CPUs; OS-hosted programs can be executed by a stack-based VM. The **stack/register** and **bare-metal/OS-hosted** classification axes are not the same question.

## 8. Choosing a Model and Evaluating Designs

If designing an execution engine, start from practical needs:

| Requirement | Considerations |
|---|---|
| Compact intermediate instructions, easy generation from expressions? | Stack model is often natural for expression evaluation; account for extra stack-shuffling ops. |
| Clear representation of data dependencies? | Register model explicitly shows sources and destinations per instruction; requires managing live registers and overwrites. |
| Want to verify instructions before running? | Both support verification; stack checks depth/types across control flow, registers check validity/initialization/value references. |
| Want low-overhead interpretation? | Measure dispatch, decoding, state read/write costs, and instruction counts on target programs. |
| Want optimizing translation to machine code? | Data-flow analysis, control structures, and compiler-pipeline quality usually matter more than the model label. |
| Tight memory and resource budgets? | Balance bytecode size, runtime state layout, max stack depth, virtual register count, and real hardware resources. |

For learners or debuggers, instead of asking "which model is better?", ask:

1. **Where does this instruction get its operands?** Top of stack or named registers?
2. **After the instruction, what state changes?** Stack depth, register contents, memory, or PC?
3. **Where else is the value used?** Does it need duplicating, keeping, or reloading?
4. **Are there branches or function calls?** State must remain valid along all paths.
5. **At what level is the instruction?** Pseudocode, bytecode, intermediate representation, or real CPU instruction?

These five questions help read execution traces without depending on a specific language or runtime product.

## 9. Trace-Following Exercises

### Exercise 1 — Predict the Stack

Assume an initially empty stack. Execute:

~~~text
PUSH 7
PUSH 2
SUB
PUSH 3
MUL
~~~

**Answer:** [7] → [7,2] → [5] → [5,3] → [15]. The final top value is **15**, not -15, because SUB pops right = 2 then left = 7.

### Exercise 2 — Predict the Registers

Initially R1 = 7, R2 = 2; then run:

~~~text
SUB R3, R1, R2
ADD R1, R3, R3
MUL R4, R1, R3
~~~

**Answer:** R3 = 5, R1 = 10, R4 = 50. The second instruction overwrites R1. If a later instruction still needed the original value R1 = 7, the program would fail; this is why value live-range analysis matters.

### Exercise 3 — Identify the Faulting Instruction

A stack machine requires ADD to have two values, yet the program runs PUSH 10; ADD.

**Answer:** Triggers **stack underflow** if ADD is executed with only one operand. A verifier can reject the instruction sequence before execution if it proves this condition.

### Exercise 4 — Distinguish Layers

An application runs on an operating system; inside it, a bytecode engine uses an operand stack; the engine optimizes by keeping top-of-stack values in CPU registers.

**Answer:** The program still has **stack-machine semantics at the bytecode level**. Using CPU registers is merely an implementation choice, while the operating system is a separate resource-management layer.

### Exercise 5 — Explain Performance

Two engines—a stack VM and a register VM—produce the same result; one has fewer bytecode bytes, the other executes fewer decode steps. Can we conclude which one is faster?

**Answer:** **Not yet.** One must measure on equivalent workloads and environments, including decoding, dispatch, data access, caches, code optimization, and other system costs.

## 10. Concept Summary

A **stack machine** expresses computation by placing values on an *operand stack*, letting operations implicitly consume operands at the top of the stack and push results back. A **register machine** expresses computation by explicitly naming source and destination storage slots in instructions. The same computation and program behavior can be implemented with either model.

The boundary to keep clear is that **abstract machine model**, **bytecode encoding and execution**, **hardware registers/stack**, and **environment runtime services** are related but distinct facets. Distinguishing them lets us read, analyze, and compare execution engines for software in general without tying runtime concepts to a single programming language.
