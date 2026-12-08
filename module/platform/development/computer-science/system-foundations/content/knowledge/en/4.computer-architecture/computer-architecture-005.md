# Registers, Program Counter, Stack Pointer, and Machine State

## 1. What State Does the CPU Need to Store While Executing a Program?

A CPU executes instructions by reading data, computing, and writing results. To resume accurately at the current execution point, the CPU must retain a small but critical amount of state: the operands currently being processed, the address of the next instruction, the stack position, and outcome details from prior operations.

This information is stored in **registers** and internal CPU state structures. Registers are very fast storage areas with defined widths, typically accessed directly by machine instructions. Compared to RAM, there are far fewer architectural registers, yet their access time is much lower.

Four key groups of state to grasp:

- **General-purpose registers (GPRs):** hold operands, addresses, and intermediate results.
- **Program counter (PC):** identifies the instruction address the CPU will fetch or is processing per architectural convention.
- **Stack pointer (SP):** tracks the top region of the execution thread's stack.
- **Status register / flags register:** stores condition flags and certain CPU control states.

These registers coordinate during instruction fetching, decoding, execution, function calls, interrupt handling, and context switches. Within **Computer Science System Foundations**, they bridge data representation, instruction sets, the CPU, function calls, processes, and the operating system.

## 2. What Is a Register?

A register is a storage location inside the CPU or directly attached to the CPU's datapath. Each register's width, role, and access rules are defined by the Instruction Set Architecture (ISA).

For example, a 64-bit CPU typically has 64-bit-wide general-purpose registers. That does not mean every operation must process 64 bits; the ISA may support 8-, 16-, 32-, and 64-bit operations.

Registers keep data right next to execution units:

- The ALU can receive operands from registers.
- Operation results can be written back to registers.
- Load instructions bring data from memory into registers.
- Store instructions write data from registers out to memory.
- Control instructions can use register values as addresses or conditions.

~~~mermaid
flowchart LR
    MEM["Memory"] -->|"Load"| RF["Register file"]
    RF --> ALU["ALU / execution units"]
    ALU -->|"Result"| RF
    RF -->|"Store"| MEM
    PC["Program Counter"] --> FETCH["Instruction fetch unit"]
    FETCH --> DEC["Instruction decode"]
    DEC --> ALU
~~~

The diagram is a conceptual model. Modern CPUs have pipelines, multiple execution units, register renaming, and multiple cache tiers; internal data flows are more complex. Even so, the ISA still exposes a set of architectural state visible to software.

### 2.1. Register File and Architectural Registers

A **register file** is the structure storing multiple general-purpose registers inside the CPU. An instruction can specify source registers and a destination register. Meaning example:

~~~text
ADD R1, R2, R3
~~~

In a hypothetical ISA, this instruction may mean R1 = R2 + R3. Operand order and exact syntax depend on the ISA; the example merely illustrates reading two registers and writing one register.

Distinguish carefully:

- **Architectural registers:** exposed by the ISA with semantics programs can rely upon.
- **Physical registers:** actual hardware resources inside the CPU microarchitecture. A CPU can use more physical registers than architectural registers thanks to register renaming.
- **Control/status registers:** used to configure or inspect CPU and system functions, often accessible only at privileged levels.

## 3. Common Register Groups

Register names and counts vary across ISAs, but they can be categorized by function.

| Group | Role | Common example names |
|---|---|---|
| General-purpose registers | Hold operands, results, addresses | RAX, RBX; X0–X30; x1–x31 |
| PC/IP register | Tracks instruction stream | RIP, PC |
| SP register | Tracks top of stack | RSP, SP |
| FP/BP register | References stack frame when used | RBP, FP, x8 under some conventions |
| Flags register | Stores operation conditions | RFLAGS, NZCV |
| Control registers | Configure CPU mode, MMU, interrupts | CR0, CR3; system control registers |
| Vector/FPU registers | Floating-point and SIMD operations | XMM/YMM/ZMM; V0–V31; F registers |

Not every ISA has a separate dedicated register for each role. Some architectures use a general-purpose register as SP or FP by convention. Some architectures have separate status and control registers.

## 4. General-Purpose Registers (GPRs)

GPRs hold data the program is computing with or addresses it needs to access. Compilers try to keep frequently used variables in registers to reduce RAM reads and writes.

C code example:

~~~c
int sum(int a, int b) {
    int result = a + b;
    return result;
}
~~~

The compiler may place `a`, `b`, and `result` in registers. On a specific ISA, the add instruction reads two source registers and writes the result to the destination register. If more variables are live than available registers, the compiler may **spill** some values to the stack or other memory.

### 4.1. Register Names Depend on the ISA

A few examples:

- **x86-64:** has GPRs such as RAX, RBX, RCX, RDX, RSI, RDI, RBP, RSP, and R8–R15. Names like EAX, AX, and AL refer to narrower sub-widths of certain registers.
- **AArch64:** has 64-bit registers X0–X30; W0–W30 access their lower 32 bits. XZR/WZR represent the zero register in specified contexts.
- **RISC-V:** has integer registers x0–x31. x0 always reads as 0 and ignores writes; ABI names such as ra, sp, a0, and s0 are conventional aliases.

These names are not interchangeable across architectures. When reading assembly or debugging, know which ISA and ABI are in use.

### 4.2. Register Pressure

Register pressure is the degree of competition for register usage. When many values must stay live simultaneously, the compiler may have to spill and reload them.

This can increase:

- Load/store instruction count.
- Cache and memory traffic.
- Machine code size.
- Latency of a code segment if loads depend on one another.

However, writing fewer variables does not automatically make a program faster. The compiler can optimize, eliminate variables, or allocate registers differently. Measure and inspect machine code when performance truly matters.

## 5. Program Counter (PC)

The **Program Counter (PC)**, also called instruction pointer in some architectures, holds an address related to the next instruction in the execution stream.

In the simple model:

1. The CPU uses PC to locate the instruction to fetch.
2. The instruction is read from instruction memory or instruction cache.
3. The decoder determines the operation and operands.
4. The CPU executes the instruction.
5. PC is updated to continue the instruction stream.

If execution proceeds sequentially, PC typically advances to the next instruction. When encountering a jump, branch, function call, or return, PC is updated to the target address.

~~~mermaid
flowchart TD
    A["PC holds instruction address"] --> B["Fetch: read instruction"]
    B --> C["Decode: decode instruction"]
    C --> D["Execute: run operation"]
    D --> E{"Jump / branch?"}
    E -->|"No"| F["PC advances to next instruction"]
    E -->|"Yes"| G["PC receives target address"]
    F --> A
    G --> A
~~~

### 5.1. PC Does Not Necessarily Display Identically Across ISAs

PC naming and semantics depend on the architecture. On some architectures, the observable PC value in a given context may be the current instruction's address; on others, conventions or presentation may reflect the next instruction's address. Pipelining also makes internal fetch state more complex than a single simple counter.

The key point at the programming level is that control-flow instructions alter the next execution address according to ISA rules. Do not infer one architecture's PC rules from another architecture's register name.

### 5.2. Branching and Updating PC

Pseudocode example:

~~~text
CMP R1, R2
BEQ equal_label
ADD R3, R3, 1
equal_label:
~~~

If the equality condition holds, the CPU redirects PC to `equal_label`; the `ADD` instruction may be skipped. If the condition is false, the CPU continues sequentially. In a pipelined CPU, a branch predictor may predict the path ahead of time; when mispredicted, the CPU discards wrong-path operations and resumes from the correct PC.

### 5.3. PC in Debugging and Exceptions

When an exception or interrupt occurs, the architecture typically saves an address related to where execution should resume or be handled. The kernel and debugger use this information to identify the executing instruction or fault location. The exact meaning of the saved PC depends on the exception type and ISA.

## 6. Stack Pointer (SP)

The **Stack Pointer (SP)** is the register that tracks the top of the execution thread's stack. The stack is commonly used to store:

- Return addresses during function calls.
- Temporarily saved registers.
- Local variables.
- Parameters or intermediate data per ABI.
- State to restore after a function call or exception.

The stack is a region of memory, while SP is a register holding an address related to that region. Each thread typically has its own stack, even though threads in the same process share an address space.

### 6.1. Does the Stack Grow Up or Down?

Many common architectures and ABIs use a stack that grows toward lower addresses when pushing data; other architectures or conventions may use the opposite direction. Therefore, growth direction must not be treated as a universal rule for all CPUs.

With a downward-growing stack, a conceptual push may be:

1. Decrement SP by the data size.
2. Write the data at the new address pointed to by SP.

Pop does the reverse: read data at the top of the stack, then increment SP. Exact update order and how push/pop instructions behave depend on the ISA.

### 6.2. Stack Frame

Each function call can create a **stack frame** to hold data needed for that invocation.

~~~text
High addresses
+---------------------------+
| Caller args / data        |
+---------------------------+
| Return address            |
+---------------------------+
| Old frame pointer         |
+---------------------------+
| Saved registers           |
+---------------------------+
| Local variables           |
+---------------------------+
| Spill / alignment area    |
+---------------------------+ <- SP
Low addresses
~~~

This is a conceptual diagram, not a fixed layout. An ABI may pass some parameters in registers, place the rest on the stack, require 16-byte alignment, or specify register-saving locations in its own way. Compilers may omit the frame pointer when unnecessary.

### 6.3. Stack Pointer and Frame Pointer

SP changes when stack space is allocated or freed. The **Frame Pointer (FP)** or **Base Pointer (BP)** can maintain a stable reference point to access variables and arguments within the stack frame.

FP is useful when:

- A function has a complex stack frame.
- Debugging or stack unwinding is needed.
- SP changes frequently within the function body.
- An ABI or tooling requires a frame chain.

Compilers can use another GPR in place of FP or omit FP to free an extra register for computation. Consequently, not every function has a dedicated physical frame pointer.

## 7. Calling and Returning: PC, SP, and Registers Working Together

When one function calls another, the program must know where to return after the callee finishes. The return address may be saved in a link register, on the stack, or via another mechanism specified by the ISA.

A high-level sequence:

1. Caller prepares arguments in registers or on the stack per ABI.
2. A call/branch-and-link instruction redirects PC to the callee and saves the return address.
3. Callee creates a stack frame if needed.
4. Callee saves registers that the ABI requires it to preserve.
5. Callee performs its work and places the result per the return convention.
6. Callee restores SP and any preserved registers.
7. A return instruction restores execution flow to the return address.

### 7.1. RISC-V Example

The RISC-V ABI commonly uses:

- `sp` (`x2`): stack pointer.
- `ra` (`x1`): return address.
- `a0–a7`: argument registers; `a0`/`a1` are commonly used for return values.
- `s0–s11`: callee-saved registers per ABI.
- `t0–t6`: temporary registers; callers must not assume they remain preserved across calls.

For example, a function that calls another function should save `ra` if it needs to return afterward:

~~~asm
# RISC-V RV64 example illustrating a 16-byte stack frame
function:
    addi sp, sp, -16
    sd   ra, 8(sp)
    sd   s0, 0(sp)

    # Function body; may call other functions here

    ld   s0, 0(sp)
    ld   ra, 8(sp)
    addi sp, sp, 16
    ret
~~~

The example assumes `s0` is used by the function and must be restored. The stack pointer is adjusted by 16 bytes to preserve alignment under common RISC-V ABI rules. A leaf function that calls no other functions might not need to save `ra`, depending on register usage.

### 7.2. Caller-Saved and Callee-Saved

ABIs typically classify registers as:

- **Caller-saved:** if the caller needs a value preserved across a call, the caller must save it before calling.
- **Callee-saved:** the called function must restore the original value before returning if it uses those registers.

This convention lets functions interoperate without clobbering each other's data. Specific register lists depend on the ABI, not only the ISA.

## 8. Machine Status Register and Condition Flags

After an operation, the CPU may update several status bits describing the result. These bits typically reside in a **flags register**, **status register**, or part of an architectural status register.

Common condition flags:

| Conceptual flag | Common meaning |
|---|---|
| Z (Zero) | Result equals 0 |
| N or S (Negative/Sign) | Sign bit or negative result per convention |
| C (Carry) | Carry or borrow per operation convention |
| V or O (Overflow) | Signed arithmetic overflow |

For example, subtracting two values can set the Z flag if the result is 0. A branch-if-equal instruction can inspect the Z flag to decide whether to redirect PC.

Note that flag meanings and names depend on the ISA. On x86, common flags include CF, ZF, SF, and OF in RFLAGS. On ARM, condition flags are typically called N, Z, C, V in PSTATE/CPSR depending on architecture version. Subtraction carry/borrow flags do not share the same polarity/display convention across every ISA.

### 8.1. Flags Are Not the Result

Flags do not replace the result value. An addition still writes the sum to the destination register; flags merely supply supplemental information that subsequent instructions can inspect.

Pseudocode example:

~~~text
SUB R1, R2
BRANCH_IF_ZERO done
~~~

The `SUB` instruction produces a result and may update the Z flag. The branch instruction checks that flag. If another instruction intervenes and overwrites flags, the subsequent branch may no longer test the original subtraction's result. The compiler and ISA must ensure instruction sequences match program semantics.

## 9. Control Registers and Privileged State

Beyond GPRs and flags, CPUs also have registers used to control system operation. They may hold:

- Memory Management Unit (MMU) configuration.
- Page table base address or address-translation structures.
- Privilege level and execution state.
- Interrupt masks.
- Exception/interrupt vector addresses.
- Cause and auxiliary information when an exception occurs.
- Protection or architectural extension configuration.

Accessing these registers typically requires privileged mode. User programs cannot arbitrarily alter page tables or disable system interrupts; the kernel or hypervisor performs those operations per ISA rules.

Examples of architecture-specific control register names:

- x86 has control registers such as CR0, CR2, CR3, and CR4.
- ARM has system registers across exception levels, such as address-translation control and exception status registers.
- RISC-V has CSRs (Control and Status Registers), such as `mstatus`, `mtvec`, and `mepc` in machine mode.

Names and access permissions are architecture-specific. Ordinary application code should not attempt to access control registers directly.

## 10. PC, SP, and State During Interrupts or Exceptions

An interrupt typically signals an asynchronous event such as a timer or I/O device. An exception typically arises from the currently executing instruction, such as architectural division by zero, an invalid memory access, or a system call. Detailed classification depends on the ISA.

Upon receiving an event, the CPU transfers to an architecturally defined handler entry point. To resume or handle it properly, relevant state must be saved:

- The instruction address to resume at or the faulting instruction's address.
- Prior flag state and privilege level.
- Some or all GPRs depending on hardware mechanism and handler code.
- Cause details, faulting address, or exception code if applicable.

~~~mermaid
sequenceDiagram
    participant P as Running program
    participant CPU as CPU
    participant H as Interrupt / exception handler
    P->>CPU: Execute instructions
    CPU->>CPU: Receive event
    CPU->>H: Jump to handler, save state per ISA
    H->>H: Save additional needed registers and handle
    H->>CPU: Restore state / return from exception
    CPU->>P: Resume or transition per exception rules
~~~

Not every architecture automatically pushes all GPRs onto the stack. Some architectures save a minimal set of state in special registers; handler software must save any additional registers it might modify. Some exceptions do not return to the next instruction, instead requiring fault repair or process termination.

## 11. Saving State During a Context Switch

The operating system can pause one thread and let another use the CPU. For the first thread to resume accurately later, the kernel must save the required execution state and restore the next thread's state.

A thread context typically includes:

- PC or continuation address.
- SP and stack information.
- Preserved GPRs.
- Relevant flags or control state.
- FPU/vector state if used by the thread and required by the system.
- Other management information maintained by the kernel.

~~~mermaid
flowchart TD
    A["Thread A running"]
    SAVE["Kernel saves context A"]
    LOAD["Kernel restores context B"]
    B["Thread B resumes"]
    A -->|"Timer interrupt / trap"| SAVE --> LOAD --> B
~~~

In practice, the kernel may save some registers on the kernel stack and others in a thread management structure. The exact state saved depends on the ABI, kernel, switch type, and hardware mechanisms.

A **context switch** has overhead because the CPU must save/restore state and may disturb working sets in caches, TLBs, or predictors. Switching between two threads of the same process may not require switching address spaces; switching between two processes often requires changing memory-management structures. Details depend on the OS and architecture.

### 11.1. Each Thread Has Its Own CPU State

Threads in the same process share code, heap, and many process resources, yet each thread has:

- Its own PC.
- Its own SP and stack.
- Its own register set while scheduled.
- Its own execution state.

This is why multiple threads can run different functions within the same address space. When switching the CPU from one thread to another, the kernel must preserve state so each thread resumes from its own position.

## 12. Relationship Between Registers and Memory

Registers and RAM serve different roles:

| Feature | CPU Registers | RAM |
|---|---|---|
| Location | Inside or directly attached to CPU core | Main memory outside the core |
| Capacity | Very small | Much larger |
| Access latency | Very low | Higher than registers |
| Access method | Specified directly in instructions | Typically via addresses and load/store instructions |
| Role | Active operands and state | Code, stack, heap, and program data |

Registers do not replace RAM. A program can have millions of variables and objects, while architectural register counts are only on the order of dozens or hundreds depending on the ISA. The compiler decides which values belong in registers and which reside in memory at each point.

The CPU also has L1/L2/L3 caches between the core and RAM. Caches hold copies of cache lines from RAM, while registers hold values used directly by instructions. These two mechanisms complement each other.

## 13. Example: Tracing State Across a Function Call

Suppose a program calls `sum(a, b)`. A compiler might generate a high-level sequence of operations:

1. Caller places `a` and `b` in argument registers per ABI.
2. Call instruction saves the return address and updates PC to the callee.
3. Callee uses GPRs to add the two arguments.
4. Result is placed in the return register.
5. If the callee needs a stack frame, SP is adjusted and preserved registers are saved.
6. Return instruction restores PC from the return address.
7. Caller continues at the instruction after the call and reads the result in the return register.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant CPU as CPU state
    participant F as Function sum
    C->>CPU: Place arguments in GPRs
    C->>CPU: Call: save return address, update PC
    CPU->>F: Start executing function
    F->>CPU: Use GPRs and adjust SP if needed
    F->>CPU: Place result in return register
    F->>CPU: Return: restore PC
    CPU->>C: Continue after call instruction
~~~

This example does not prescribe a specific ABI. On x86-64 System V, Windows x64, AArch64, or RISC-V, argument registers, return registers, and preservation rules differ.

## 14. Inspecting Registers While Debugging

Debuggers can display the register state of a stopped thread. For example, with GDB:

~~~sh
gdb ./program
~~~

Inside GDB:

~~~text
break main
run
info registers
x/i $pc
x/16gx $sp
stepi
continue
~~~

High-level meanings:

- `info registers`: view registers supported by GDB for the current architecture.
- `x/i $pc`: inspect the instruction at the PC address in GDB syntax.
- `x/16gx $sp`: inspect a memory region starting at SP; formatting depends on architecture and debugger syntax.
- `stepi`: execute a single machine instruction.
- `continue`: resume execution until a breakpoint or program stop.

Register names and expression syntax depend on architecture, target, and debugger. When debugging multithreaded programs, select the right thread because each thread has its own PC, SP, and context.

## 15. Common Errors and Misconceptions

- **"PC always holds the next instruction's address by the same rule."** Observable PC semantics depend on the ISA and pipeline state.
- **"SP is the stack itself."** SP is only a register holding an address related to the top of the stack; the stack is a memory region.
- **"Every stack grows toward lower addresses."** Stack growth direction depends on architecture and ABI.
- **"Every function always has a frame pointer."** Compilers can omit FP and use SP or another GPR to access the stack.
- **"All registers are automatically saved on an interrupt."** Hardware typically saves only state defined by architectural rules; handlers may need to save more.
- **"Threads in the same process share PC and SP."** Each thread has its own CPU state and stack.
- **"CPU registers and cache are the same thing."** Registers hold operands directly for instructions; caches hold copies of data from memory tiers.
- **"Register names are the same on every ISA."** Names, widths, and usage conventions depend on the ISA and ABI.

## 16. Key Takeaways

- Registers are very fast storage areas holding operands, results, and CPU execution state.
- GPRs hold data and addresses; their count, names, and widths depend on the ISA.
- PC defines the instruction stream; jumps, branches, function calls, and exceptions can change the execution address.
- SP tracks the top of the stack; stack frames can store return addresses, registers, local variables, and temporary data.
- FP/BP is a stack-frame reference point depending on the ABI and may be omitted by compilers.
- Flags/status registers store condition results such as zero, sign, carry, and overflow; exact semantics depend on the ISA.
- Control registers hold privileged state such as MMU configuration, interrupts, and exceptions.
- During interrupts or context switches, required state is saved and restored so threads can resume accurately.
- Each thread has its own PC, SP, and context even though threads in the same process share an address space.
