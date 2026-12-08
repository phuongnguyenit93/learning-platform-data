# The Instruction Cycle: Fetch, Decode, Execute, and State Update

A C program might write a simple expression like adding two numbers, reading an array element, or calling a function. The CPU does not execute C syntax directly. A compiler translates the program into instructions belonging to an Instruction Set Architecture (ISA), and the CPU fetches each instruction from memory, decodes its meaning, performs the operation, and updates state so the program advances.

The basic model is typically presented through the stages **Fetch – Decode – Execute – Memory – Writeback**: fetching the instruction, decoding it, executing it, accessing memory, and writing back the result. This model helps explain what a single instruction needs to complete. Modern CPUs can overlap many instructions in a pipeline, break an instruction into multiple micro-operations, execute independent instructions out of order, and predict branches. Thus, at any given instant, many instructions may be in different stages.

It is important to distinguish **architectural state** that software is permitted to observe from **microarchitectural state** used for acceleration. General-purpose registers, the instruction pointer, flags, and memory constitute architectural state. Pipelines, caches, branch predictors, reorder buffers, and execution queues are microarchitectural components. The CPU must ensure that no matter how complex internal execution becomes, observable behavior still obeys the ISA and the platform's memory rules.

## Learning Objectives

After this lesson, you can:

1. Explain the relationship between machine programs, ISA, microarchitecture, and the instruction execution cycle.
2. Describe the roles of the program counter/instruction pointer, register file, control unit, ALU, and datapaths.
3. Explain the fetch, decode, execute, memory access, and writeback steps.
4. Trace how arithmetic, load/store, and branch instructions modify CPU state.
5. Distinguish result updates in a simple pipeline from retirement/commit on an out-of-order CPU.
6. Explain pipelining, throughput, latency, and hazard types.
7. Describe forwarding, stalls, flushes, and branch prediction at a conceptual level.
8. Distinguish synchronous exceptions from asynchronous interrupts.
9. Explain why the CPU must preserve precise state when errors or interrupts occur.
10. Use C code, assembly, and disassembly to observe executed instructions.

## 1. From Program to Machine Instructions

### 1.1. The CPU Executes an ISA

The **ISA (Instruction Set Architecture)** defines the interface software uses to control the CPU. The ISA specifies:

- Supported instructions and their semantics.
- Architectural registers and how they are used.
- Data types, operand sizes, and number representations.
- Addressing modes and memory address calculation.
- Memory access rules and architectural observation ordering.
- Exception, trap, and privilege-level mechanisms at the architectural level.

For example, an `ADD` instruction can add two operands and write the result to a destination register. A `LOAD` instruction reads data from memory into a register. A `STORE` instruction writes data from a register to memory. A branch instruction can change the next instruction address if a condition holds.

The ISA does not force the CPU to use a specific circuit layout. Two CPUs executing the same ISA can have different pipelines, caches, execution unit counts, and parallelism capabilities.

### 1.2. ISA and Microarchitecture

**Microarchitecture** is how a specific CPU implements the ISA. It describes internal components and mechanisms such as:

- Pipeline and pipeline depth.
- Number of decode/issue ports per cycle.
- ALU, FPU, and vector execution units.
- L1, L2, L3 caches and TLBs.
- Branch predictor.
- Register renaming, reorder buffer, and reservation stations.
- In-order or out-of-order execution mechanisms.

~~~text
C program
     │
     ▼
Compiler / assembler
     │
     ▼
ISA machine code
     │
     ▼
CPU microarchitecture
     │
     ├── Fetch / Decode
     ├── Execute units
     ├── Cache / TLB / Memory interface
     └── Writeback / Retire
     │
     ▼
New architectural state
~~~

The same machine program can run on multiple ISA-compatible microarchitectures. A newer CPU can execute the same instructions faster thanks to a wider pipeline, larger caches, or better branch prediction without changing instruction semantics.

### 1.3. Machine Instructions Do Not Necessarily Map One-to-One with C Lines

One C statement can be translated by the compiler into one or more machine instructions. Conversely, the compiler can optimize multiple C expressions into fewer instructions or eliminate work altogether if the result is unobserved.

Example:

~~~c
int add_one(int x) {
    return x + 1;
}
~~~

One x86-64 assembly representation could be:

~~~asm
lea eax, [rdi + 1]
ret
~~~

Or the compiler may use `ADD`. The output depends on the ISA, ABI, compiler, optimization flags, and calling context. Never assume one C statement always produces exactly one machine instruction.

## 2. Architectural State of the CPU

### 2.1. Program Counter / Instruction Pointer

The **program counter (PC)** or **instruction pointer (IP)** represents the position in the instruction stream. On x86-64, the corresponding architectural register is commonly called `RIP`; on AArch64 and RISC-V, the name `PC` commonly appears in architecture manuals.

In sequential flow, the CPU continues fetching the next instruction according to ISA rules. On a branch or jump, the next address shifts to the branch target. On a call/return, control flow transfers between caller and callee according to architectural and ABI conventions.

On a pipelined CPU, distinguish the PC of the instruction stream currently being fetched from the committed architectural PC state. The front-end may run ahead using branch prediction; if a prediction is wrong, the CPU must discard wrong-path work and restore the right execution path.

### 2.2. Register File

The **register file** is the set of architectural registers that instructions can read or write. Registers typically have lower latency than RAM accesses and hold operands, addresses, intermediate results, and state.

Common register groups:

- General-purpose registers: integers, addresses, and general data.
- Floating-point/vector registers: floating-point numbers and SIMD data.
- Status/condition flags: condition results such as zero, carry, sign, or overflow on ISAs with flags.
- Control/system registers: control state, privilege levels, and memory management.

Register counts, names, and semantics depend on the ISA. Some architectures have separate integer and vector register files; some instructions may use dedicated registers per ABI conventions.

### 2.3. ALU and Execution Units

The **ALU (Arithmetic Logic Unit)** performs integer arithmetic and logic operations such as add, subtract, AND, OR, XOR, bit shifts, and comparisons. A CPU may also have:

- FPU for floating-point arithmetic.
- Vector/SIMD unit for multiple data elements.
- Address Generation Unit (AGU) to compute load/store addresses.
- Branch unit to evaluate conditions and branch targets.
- Other specialized units depending on the CPU.

An instruction does not necessarily pass through every unit. An integer addition may use the ALU; a load needs the AGU and cache/memory path; a vector instruction uses the vector unit.

### 2.4. Control Unit and Datapath

The **datapath** is the data pathway connecting registers, the ALU, memory, and execution units. The **control unit** decodes instructions and directs the datapath to perform the appropriate operation.

~~~text
                 ┌──────────────────────┐
                 │     Control Unit     │
                 │  decode / control    │
                 └──────────┬───────────┘
                            │ control signals
                            ▼
┌────────────┐   operands   ┌────────────┐   result   ┌────────────┐
│ Register   │ ───────────> │ ALU / FPU  │ ─────────> │ Register   │
│ File       │              │ / Vector   │            │ File       │
└─────┬──────┘              └────────────┘            └────────────┘
      │
      │ address / store data
      ▼
┌────────────┐
│ Cache /    │
│ Memory     │
└────────────┘
~~~

This is a simplified datapath diagram. Modern CPUs have many more read/write ports, multiple execution units, queues, and parallel pathways.

### 2.5. Architectural State and Microarchitectural State

Software observes architectural state: ISA register values, memory, instruction outcomes, and exception state. Cache lines, branch predictor contents, instruction positions in the pipeline, or data in the reorder buffer are microarchitectural state.

The CPU can modify microarchitectural state while still having to preserve architectural behavior. For instance, a speculatively executed instruction that is later discarded will not be committed as though it officially executed. Microarchitectural effects such as cache timing can create side channels—a separate security topic—but do not alter the definition of architectural state exposed by the ISA.

## 3. Stage 1: Fetch – Fetching Instructions

### 3.1. The CPU Fetches Instruction Bytes from the Current Address

Conceptually, fetch includes:

1. Determining the address of the instruction to fetch from the instruction stream.
2. Translating the virtual address to a physical address if needed.
3. Accessing the instruction cache or appropriate memory tier.
4. Placing instruction bytes into a queue for decoding.

~~~text
PC / fetch address
       │
       ▼
Instruction TLB
       │
       ▼
Instruction cache (I-cache)
       │
       ▼
Fetch buffer / instruction queue
       │
       ▼
Decode
~~~

The CPU typically fetches a group of bytes or a cache-line block, not just one instruction at a time. The front-end can stage multiple consecutive instructions to keep downstream stages busy.

### 3.2. Instruction Cache

The I-cache stores cache lines containing recent instruction bytes. If the needed instruction is already in the I-cache, the CPU avoids accessing slower memory tiers. On a miss, data may have to be fetched from lower-level caches or RAM.

Looped code typically exhibits good locality. A program with a large code footprint, frequent far jumps, or an instruction working set exceeding cache size can cause I-cache misses and starve the front-end.

### 3.3. TLB and Address Translation

The CPU typically uses an **Instruction TLB (I-TLB)** to cache virtual-to-physical address translations for code pages. If the translation is cached, the CPU can proceed to access the I-cache. On a TLB miss, hardware or the kernel may perform a page-table walk depending on the architecture.

A TLB miss does not automatically mean a page fault. If the page table has a valid mapping that is simply not cached in the TLB, the system can load the translation and continue. A page fault occurs when an access requires exception handling, such as a non-resident page, invalid permissions, or missing mapping.

### 3.4. Instruction Length and Advancing to the Next Instruction

Not all ISAs share the same instruction length:

- x86/x86-64 uses variable-length instructions.
- AArch64 uses fixed 32-bit instructions.
- Base RISC-V typically uses 32-bit instructions; the compressed extension allows 16-bit instructions.

Therefore, one cannot always assume PC increments by 4 bytes after each instruction. The CPU/decoder must determine instruction boundaries per ISA rules. For branches, the next fetch address depends on the branch target rather than advancing sequentially in bytes.

### 3.5. Fetch and Branch Prediction

If the next instruction depends on an unresolved branch, the front-end can predict the branch direction and target to continue fetching. This is speculative fetch. When predicted correctly, the CPU saves wait time; when wrong, wrong-path instructions are discarded from the pipeline before commit.

## 4. Stage 2: Decode – Decoding Instructions

### 4.1. The Decoder Identifies What the Instruction Requests

After fetching instruction bytes, the decoder identifies:

- Opcode: operation type.
- Source and destination operands.
- Registers to read/write.
- Data type and operation width.
- Addressing mode.
- Branch condition or state-update behavior.
- Access permissions and special conditions per the ISA.

x86 instruction example:

~~~asm
add eax, ebx
~~~

The decoder recognizes this as adding two 32-bit registers and writing the result into `EAX`. On x86, `ADD` also updates several condition flags according to instruction semantics.

RISC-V example:

~~~asm
add a0, a1, a2
~~~

This adds registers `a1` and `a2` and writes the result to `a0`. RISC-V does not use shared condition flags for `ADD` the way x86 typically does.

### 4.2. Reading Operands

An instruction can obtain operands from:

- Registers.
- Immediate values encoded in the instruction.
- Memory via an effective address.
- A special source defined by the ISA.

A register-register instruction like `ADD` typically reads two values from the register file. A load instruction must compute an address and read memory. A store instruction must read source data and compute the destination address.

### 4.3. Addressing Modes

Common addressing modes:

- Register: operand resides in a register.
- Immediate: value is encoded directly in the instruction.
- Direct/absolute or PC-relative: address/offset is encoded in the instruction.
- Base plus offset: address = base register + offset.
- Indexed: address combines base, index, and optionally a scale.
- Indirect: a register or memory location holds the address to access.

x86-64 example:

~~~asm
mov eax, DWORD PTR [rdi + rsi*4 + 8]
~~~

The effective address is computed from `RDI + RSI * 4 + 8`; the CPU reads 4 bytes at that address into `EAX`. Intel syntax in this example is specific to x86; other ISAs have different encodings and addressing modes.

### 4.4. Decoding into Micro-Operations

Some modern CPUs translate an ISA instruction into one or more internal **micro-operations (µops)**. A complex instruction can be split into smaller operations for scheduling on execution units.

Simple instructions may decode into a single µop; complex ones need multiple µops. Details depend on microarchitecture and are not generally visible to software. Some CPUs support macro-fusion, combining certain consecutive instruction patterns into one internal unit to reduce front-end cost.

Do not equate micro-operations with ISA instructions. The ISA defines architectural behavior; µops are an implementation detail.

### 4.5. Checking Special Conditions

During decode or subsequent stages, the CPU can detect conditions requiring special handling: illegal opcodes, improper permissions, division by zero, or other exception conditions. Detection timing and handling depend on the instruction and architecture.

## 5. Stage 3: Execute – Performing the Operation

### 5.1. Arithmetic and Logic Operations

For instructions like `ADD`, `SUB`, `AND`, `OR`, or `XOR`, an execution unit receives operands and computes the result. Example:

~~~asm
mov eax, 7
mov ebx, 5
add eax, ebx
~~~

After `ADD`, `EAX` holds 12. On x86, relevant flags are also updated based on the result and instruction rules. On other ISAs, an add instruction might not update flags unless it is a specialized variant.

### 5.2. Comparisons and Flags

A compare instruction typically determines the relation between two values. On x86, `CMP` updates flags without writing the subtraction result to a destination register. Subsequent conditional jumps read those flags to decide control flow.

Common flags on x86:

- `ZF`: zero result.
- `CF`: carry/borrow under unsigned arithmetic rules.
- `SF`: sign bit of the result.
- `OF`: overflow under signed arithmetic rules.

Not every ISA has a shared condition-flags register. For example, RISC-V typically encodes comparisons directly within branch instructions such as `BEQ`, `BLT`, or `BGE`.

### 5.3. Memory Address Calculation

For loads/stores, the CPU must calculate the effective address. An AGU can compute the address from base register, index, scale, and displacement. Then the virtual address is translated via the TLB/page table and the access request is sent to cache/memory.

RISC-V example:

~~~asm
lw t0, 8(a0)
~~~

The CPU reads a 32-bit word at address `a0 + 8` into register `t0`, following RISC-V instruction semantics and addressing rules.

### 5.4. Branch Target Calculation

A branch instruction must evaluate its condition and determine the target address. The target can be computed from PC plus an offset or via another ISA rule. If the condition holds, architectural instruction flow jumps to the target; otherwise, the CPU continues sequentially.

In a pipelined CPU, a branch may be predicted before the actual condition result is ready. When the actual outcome differs from the prediction, the front-end must restore the right instruction path.

### 5.5. Floating-Point and Vector Operations

Floating-point instructions can be routed to the FPU; SIMD/vector instructions go to the vector execution unit. These units have their own pipelines and different latency/throughput compared to integer ALUs.

A vector operation can process multiple data lanes in one ISA instruction. However, reading data from caches, inter-instruction dependencies, and execution width still determine overall performance.

## 6. Stage 4: Memory Access

### 6.1. Not Every Instruction Accesses Data Memory

In the classical five-stage model, the MEM stage is described as accessing data memory for load/store instructions. Register-register arithmetic instructions may pass through that pipeline slot without reading/writing RAM.

Distinguish clearly:

- Fetch reads instruction bytes from the instruction side.
- Load reads data from the data side.
- Store writes data to the data side.
- Some instructions may access memory in more complex ways depending on the ISA.

### 6.2. Load

Example:

~~~asm
mov eax, DWORD PTR [rbx + 4]
~~~

The CPU must:

1. Compute effective address `RBX + 4`.
2. Translate the virtual address and check access permissions.
3. Look up data in the D-cache.
4. On a cache miss, request data from lower cache levels or RAM.
5. Once data is ready, deliver the result to the destination register along the pipeline.

A load can finish quickly on a cache hit, or wait a long time on a cache miss or a page fault requiring I/O.

### 6.3. Store

Example:

~~~asm
mov DWORD PTR [rbx + 4], eax
~~~

The CPU computes the address, checks permissions, and places data into the store path. Many CPUs use a store buffer to temporarily hold stores before data is written/observed across memory tiers per architectural rules.

A retired store instruction does not mean the data has already been written down to DRAM. It may have been accepted into a store buffer or the cache hierarchy; becoming visible to other CPUs follows the architecture's memory model and coherence/ordering mechanisms.

### 6.4. Cache Hierarchy

Data accesses typically pass through multiple tiers:

~~~text
CPU execution unit
       │
       ▼
L1 Data cache
       │ miss
       ▼
L2 cache
       │ miss
       ▼
L3 / Last-level cache
       │ miss
       ▼
RAM
       │
       ▼
Storage (if a page fault needs file/swap read)
~~~

Cache hits reduce latency compared to RAM accesses. Cache misses can make data-dependent instructions wait. Out-of-order CPUs can execute other independent instructions meanwhile, though long dependency chains can still starve the pipeline.

### 6.5. TLB and Page Faults During Data Access

The Data TLB caches virtual address translations for data accesses. A TLB miss may be resolved by a page-table walk. If the mapping is invalid, permissions are violated, or a page needs to be loaded, the CPU raises an exception for the kernel to handle.

Page faults can be resolved quickly, such as demand-zero or copy-on-write, or require I/O to load pages from a file/swap. If a fault cannot be handled validly, the process may receive a signal/exception or be terminated by the OS.

### 6.6. Memory-Mapped I/O

Some devices are controlled through memory-mapped I/O address ranges. Loads/stores to those regions can trigger device actions instead of accessing ordinary RAM. These regions have distinct cacheability, ordering, and access permission rules; driver software must follow platform guidelines.

## 7. Stage 5: Writeback – Writing Results

### 7.1. Writing Results to Destination Registers

For arithmetic or load instructions, results are typically written to the destination register upon reaching the writeback stage in the classical pipeline model.

Example:

~~~asm
add eax, ebx
~~~

Once the result is computed, the new value is written into `EAX`. Relevant flags are also updated per the ISA.

In a simple pipeline model, writeback is usually the final stage. Modern CPUs may write results to physical registers before instructions commit to architectural state; exact implementation depends on the microarchitecture.

### 7.2. Stores Differ from Register Writes

A store instruction typically has no destination register to update in the WB stage like an arithmetic instruction. It updates memory state through the store queue/buffer and cache hierarchy according to architectural rules.

Therefore, the five-stage diagram is a pedagogical model. Not every instruction uses all five stages in the same way.

### 7.3. Updating Flags and PC

An instruction can update multiple state elements:

- Destination register.
- Condition flags.
- Memory.
- PC/control flow.
- Special architectural state per the ISA.

For example, `ADD` on x86 can update the destination register and flags. A branch changes PC if the condition holds. A load updates the destination register. A store updates memory according to instruction semantics.

### 7.4. When Are Results Allowed to Be Observed?

In a simple in-order CPU, results can be pictured as written when the instruction reaches the final stage. On an out-of-order CPU, distinguish internal execution completion from **retirement/commit**. An instruction may finish computing yet wait to commit because an earlier instruction has not completed or could still raise an exception.

The CPU maintains proper commit ordering so software observes accurate architectural state. This allows handling exceptions and interrupts without leaving half-completed state that is difficult to recover.

## 8. Tracing an Instruction Through the Stages

### 8.1. Example: Adding Two Registers

Suppose the CPU executes the x86-64 instruction:

~~~asm
add eax, ebx
~~~

High-level breakdown:

| Stage | Work performed |
| --- | --- |
| Fetch | Fetch encoded `ADD` bytes from instruction address |
| Decode | Identify opcode, `EAX` as destination, and `EBX` as source |
| Read operands | Read current values of `EAX` and `EBX` |
| Execute | ALU computes sum |
| Memory | No data memory access needed for register-register addition |
| Writeback | Write result to `EAX` and update flags per ISA |
| Retire/commit | On OoO CPUs, confirm instruction completion in architectural order |

For instance, if `EAX = 7` and `EBX = 5`, the result is `EAX = 12`. If the result were zero, `ZF` is set; if carry or signed overflow occurs, the corresponding flags update according to operand width and x86 rules.

### 8.2. Example: Load Then Add

Illustrative assembly code:

~~~asm
mov eax, DWORD PTR [rdi]
add eax, esi
~~~

The first instruction reads 4 bytes from the address in `RDI` into `EAX`. The second adds `ESI` into `EAX`. The `ADD` depends on the `MOV` result, so it cannot compute the final sum before the loaded data is ready.

If the load hits L1 cache, the result may be ready quickly. If the load misses, `ADD` must wait for its operand, though the CPU can execute other independent instructions in the meantime.

### 8.3. Example: Branch

~~~asm
cmp eax, 0
jle .Ldone
add ebx, 1
.Ldone:
~~~

`CMP` updates flags. `JLE` checks the less-than-or-equal condition using signed comparison. If the condition holds, control jumps to `.Ldone`; otherwise, the CPU executes `ADD` before continuing.

The branch predictor may predict the path ahead of time. The actual outcome of `CMP`/`JLE` either confirms the prediction or requires flushing the wrong path.

## 9. Pipelining: Overlapping Multiple Instructions

### 9.1. From Sequential Processing to Pipelining

If every instruction had to finish fetch, decode, execute, memory, and writeback completely before the next instruction began, much hardware would sit idle during each stage. Pipelining splits work into stages and allows another instruction to begin as the previous one moves to the next step.

~~~text
Cycle:   1      2       3       4       5       6       7
I1:     IF     ID      EX      MEM     WB
I2:            IF      ID      EX      MEM     WB
I3:                    IF      ID      EX      MEM     WB
I4:                            IF      ID      EX      MEM
~~~

IF = Fetch, ID = Decode, EX = Execute, MEM = Memory, WB = Writeback. This is a simplified five-stage pipeline model; real CPUs can have more stages, multiple instructions per cycle, and varied execution paths.

### 9.2. Latency and Throughput

- **Latency:** time for one instruction to travel from start to completion.
- **Throughput:** number of instructions completed per unit time.

Pipelining does not necessarily reduce single-instruction latency. Its main benefit is increasing throughput by overlapping stages across multiple instructions.

In an ideal five-stage pipeline, once full, one instruction can complete per cycle. In practice, hazards, cache misses, branches, issue width, and execution unit limits lower throughput.

### 9.3. Pipelines Do Not Always Have Five Stages

IF/ID/EX/MEM/WB is a common teaching model. Real CPUs can have multiple stages for fetch, decode, rename, dispatch, issue, execute, writeback, and retire. Loads can take many cycles in the memory hierarchy; division has higher latency than addition; vector units have separate pipelines.

Consequently, never use a five-stage diagram to deduce exact cycle counts of a specific CPU.

## 10. Pipeline Hazards and How They Are Handled

### 10.1. Structural Hazard

A structural hazard occurs when two concurrent operations need the same hardware resource, but the resource lacks enough ports or cannot serve both simultaneously.

For example, if a design shared one memory port for fetch and load/store, two requests could conflict. CPUs can split I-cache and D-cache, add ports, or stall to resolve this.

### 10.2. Data Hazard

A data hazard occurs when an instruction needs the result of a previous instruction that is not yet ready.

~~~asm
add eax, ebx
sub ecx, eax
~~~

`SUB` needs `EAX` just updated by `ADD`. This is a RAW (Read After Write) dependency.

Handling approaches:

- **Forwarding/bypassing:** pass the result directly from a pipeline stage or execution unit to the dependent instruction without waiting to write and re-read the register file.
- **Stall:** pause the dependent instruction until data is ready.
- **Scheduling:** the compiler or CPU inserts independent instructions in between if semantics allow.

### 10.3. Control Hazard

A control hazard arises when the CPU does not yet know the next control flow due to a branch or jump. Waiting for the branch to resolve before fetching could drain the pipeline.

Branch prediction predicts branch direction and target. On a misprediction, the CPU flushes wrong-path instructions and re-fetches the right path. The penalty depends on pipeline depth and when the branch resolves.

### 10.4. Forwarding Does Not Solve Every Dependency

Forwarding can resolve many dependencies between consecutive arithmetic instructions, but cannot supply loaded data before it actually arrives. A load miss can still cause a long stall. A serial dependency chain also limits parallel execution even if the CPU has many execution units.

## 11. Modern CPUs: Out-of-Order Execution

### 11.1. Why Is Out-of-Order Execution Needed?

If an instruction waits on data from RAM, the CPU does not want other execution units sitting idle if independent instructions are ready to run. **Out-of-order execution (OoO)** lets the CPU execute ready instructions early, even if they appear later in program order.

Example:

~~~asm
load r1, [address_a]   ; cache miss, must wait
add  r2, r3, r4        ; independent
mul  r5, r6, r7        ; independent
add  r8, r1, r9        ; depends on load
~~~

While the load waits, the CPU can execute `ADD` and `MUL`. The last instruction must wait for `r1`. Results still must commit in proper architectural order.

### 11.2. Register Renaming

OoO CPUs typically use **register renaming** to map architectural registers onto physical registers. This eliminates false name dependencies such as WAR and WAW, allowing more independent instructions to progress in parallel.

True RAW dependencies remain because the later instruction needs the value produced by the earlier one.

### 11.3. Reorder Buffer and Retirement

A high-level model of an OoO CPU:

~~~text
Fetch
  │
  ▼
Decode / µop generation
  │
  ▼
Register rename
  │
  ▼
Dispatch / issue queues
  │
  ▼
Out-of-order execution
  │
  ▼
Reorder buffer
  │
  ▼
Retire / commit in program order
~~~

The reorder buffer (ROB) tracks in-flight instructions inside the CPU. Instructions can finish executing out of order, yet retirement typically occurs in program order to maintain precise architectural state.

Exact structure names and details vary by microarchitecture; the diagram depicts one common model.

### 11.4. Precise State

**Precise state** means that at the point an exception is handled, architectural state appears as if every instruction prior to that point completed and no instruction after that point committed.

This is vital when an instruction triggers a page fault or exception. The CPU must ensure software/OS can handle the fault and then resume or terminate the process without seeing mixed architectural state from future instructions.

## 12. Speculation and Branch Prediction

### 12.1. Speculative Execution

The CPU can predict a branch, fetch, and execute instructions along the predicted path before knowing the condition for certain. This is **speculative execution**.

If the prediction is right, results proceed to retirement. If wrong, the CPU discards uncommitted wrong-path instructions and restores front-end state appropriately.

### 12.2. Misprediction

Example:

~~~c
if (data[i] > threshold) {
    total += data[i];
}
~~~

If the condition follows a predictable pattern, predictors usually predict well. If data makes branch outcomes hard to predict, mispredictions can rise. The CPU then loses cycles discarding wrong-path work and fetching the correct path.

### 12.3. Speculation and Architectural State

A speculative instruction can use execution units and affect microarchitectural state such as caches. However, its architectural results are not committed if the predicted path is later squashed.

The distinction between architectural and microarchitectural state is fundamental to understanding both CPU correctness and certain security side channels. Wrong-path instructions must not leave architectural updates as if they had officially completed.

## 13. Exceptions, Traps, and Interrupts

### 13.1. Synchronous Exceptions

Exceptions are typically tied to a specific executing instruction. Examples:

- Architectural division by zero.
- Illegal opcode.
- Memory access permission violation.
- Page fault.
- Debug or breakpoint condition.

Exceptions are synchronous because they arise from executing an instruction or an access caused by it. The CPU transfers control to the appropriate handler per the architecture.

### 13.2. Asynchronous Interrupts

Interrupts typically arrive from events external to the current instruction stream, for example:

- A network device signaling incoming data.
- A timer firing.
- A storage controller reporting I/O completion.
- A peripheral requiring CPU attention.

Interrupts are asynchronous relative to the application instruction stream. The CPU can accept them at an appropriate architectural boundary, save necessary state, and jump to an interrupt handler.

### 13.3. Comparing Exceptions and Interrupts

| Characteristic | Exception | Interrupt |
| --- | --- | --- |
| Source | Current instruction or an operation caused by it | Asynchronous event from a device/timer or external source |
| Timing | Tied to a specific execution point | Can occur independently of the currently running instruction |
| Examples | Page fault, invalid opcode, divide error | Timer, network device, I/O completion |
| Handling | Trap/exception handler per architecture and OS | Interrupt handler or deferred-work mechanism |
| Resumability | May retry, skip, or terminate depending on type | Typically handles the event and resumes the interrupted thread |

Terms like trap, fault, abort, and interrupt have different detailed semantics across ISAs. Do not assume every exception saves PC the same way or has the same retry behavior.

### 13.4. Transitioning to the Kernel

When an exception or interrupt is accepted, the CPU transitions to a handler per architectural mechanism:

1. Determine the handler vector/address.
2. Switch to privileged mode if needed.
3. Save minimal architectural state per the ISA.
4. Run kernel/handler code.
5. Handle the event, update state, or resolve the condition.
6. Return to the appropriate execution flow.

The kernel may save additional registers onto the stack or process data structures. Saving and restoring details vary across x86-64, AArch64, RISC-V, and operating systems.

### 13.5. Interrupts Do Not Necessarily Cause a Context Switch

An interrupt can be handled and the CPU can return directly to the interrupted thread. Only if the kernel decides another thread should run does the scheduler perform a context switch. Therefore, interrupts, kernel traps, and context switches are related but distinct concepts.

## 14. A C Example Tracing the Full Cycle

### 14.1. Program

~~~c
int update_value(const int *values, int index, int limit) {
    int value = values[index];

    if (value < limit) {
        return value + 1;
    }

    return value - 1;
}
~~~

The program performs:

1. Compute the address of `values[index]`.
2. Load the value from memory.
3. Compare `value` with `limit`.
4. Choose either addition or subtraction.
5. Return the result to the caller per ABI.

### 14.2. Illustrative x86-64 Assembly

A compiler might generate code similar to:

~~~asm
; assume RDI = values, ESI = index, EDX = limit
movsxd rsi, esi
mov    eax, DWORD PTR [rdi + rsi*4]
cmp    eax, edx
jge    .Lelse
add    eax, 1
ret
.Lelse:
sub    eax, 1
ret
~~~

This is merely an illustration of one code-generation pattern. Real compilers may choose different registers, instructions, or branch layouts.

### 14.3. State Trace

| Step | Active components | What happens |
| --- | --- | --- |
| Fetch | PC, I-cache, I-TLB | Fetch bytes of `MOVSXD` instruction |
| Decode | Decoder, register file | Identify source `ESI` and destination `RSI` |
| Execute | ALU | Sign-extend 32-bit index to 64 bits |
| Next fetch/decode | Front-end | Prepare the subsequent load instruction |
| Execute/address | AGU | Compute `RDI + RSI * 4` |
| Memory | D-TLB, D-cache | Read element `values[index]` |
| Writeback | Register file | Place loaded value into `EAX` |
| Decode/execute | CMP/ALU | Compare `EAX` with `EDX` and update flags |
| Branch | Branch unit | `JGE` picks branch based on flags |
| Execute | ALU | Add or subtract 1 |
| Writeback/retire | Register/ROB | Write result per semantics and complete instruction |
| Return | PC/control flow | Return to caller |

On pipelined/OoO CPUs, these steps do not happen strictly sequentially per instruction. Many instructions overlap across fetch/decode/execute; the table merely traces component responsibilities.

## 15. Observing Machine Code with Compilers and Disassemblers

### 15.1. Compiling to Assembly

Save the program as `cpu_cycle.c`, then run GCC on an x86-64 machine:

~~~sh
gcc -O0 -S -masm=intel cpu_cycle.c -o cpu_cycle_O0.s
gcc -O2 -S -masm=intel cpu_cycle.c -o cpu_cycle_O2.s
~~~

- `-O0` helps observe unoptimized code, often with more stack operations.
- `-O2` allows the compiler to optimize register allocation, branches, and arithmetic.
- `-S` tells the compiler to emit assembly instead of a final executable.
- `-masm=intel` selects Intel syntax for x86 assembly in GCC.

### 15.2. Disassembling an Object File

~~~sh
gcc -O2 -c cpu_cycle.c -o cpu_cycle.o
objdump -drwC -Mintel cpu_cycle.o
~~~

`objdump` displays assembled machine instructions, potentially with relocation entries. Object-file code may still contain relocations for calls or addresses not yet resolved by the linker.

### 15.3. Observing at Runtime

On Linux, `gdb` can set breakpoints and inspect registers:

~~~sh
gdb ./program
~~~

Useful GDB commands:

~~~text
break update_value
run
disassemble /m update_value
info registers
stepi
nexti
x/i $rip
~~~

Register names like `RIP` apply to x86-64. On other architectures, instruction pointer names and command syntax vary. When using GDB, ensure an appropriate executable and symbols are present; optimization can prevent one-to-one mapping between source lines and instructions.

### 15.4. Why Does Assembly Change?

Assembly depends on:

- Compiler version.
- Optimization flags.
- Target ISA and enabled extensions.
- ABI and operating system.
- Data types and language rules.
- Call context and inlining eligibility.
- PGO profiles and training data.

Learning to recognize instruction semantics matters more than memorizing one fixed assembly sequence.

## 16. Factors Affecting Execution Time

### 16.1. Instruction Throughput

The CPU can issue or complete multiple instructions per cycle depending on front-end width, execution unit counts, and available independent instructions. A serial dependency chain often fails to utilize internal parallelism.

### 16.2. Cache Hits/Misses

Cache hits are typically faster than RAM accesses. Cache misses stall dependent loads and downstream dependent instructions. Temporal and spatial locality improve hit rates.

### 16.3. Branch Prediction

Mispredictions waste work performed along speculative paths. Loops with predictable branches generally perform better than workloads with hard-to-predict branches, though outcomes depend on microarchitecture and data.

### 16.4. Dependency Chains

If instruction B needs A's result, B must wait for A. A sequential chain of operations can limit throughput even when the CPU has many ALUs. Creating multiple independent accumulators or vectorizing can increase ILP if semantics allow.

### 16.5. Pipeline Stalls and Resource Contention

Pipelines can stall due to load misses, unresolved branches, busy execution units, full queues, or resource synchronization. When multiple threads run concurrently, they also contend for caches, memory bandwidth, and shared resources.

### 16.6. Clock Frequency Is Not All of Performance

A CPU with a higher clock rate does not necessarily finish a program faster. IPC, caches, predictors, vector units, memory bandwidth, and workload characteristics all matter. Performance must be measured on real workloads rather than judging by GHz alone.

## 17. Common Pitfalls When Learning the Instruction Cycle

| Misconception | Accurate understanding |
| --- | --- |
| The CPU finishes one instruction completely before starting the next | Pipelining lets multiple instructions occupy different stages simultaneously |
| Every instruction accesses RAM | Many instructions use only registers and execution units |
| PC always increments by 4 bytes | Instruction length depends on ISA; x86 has variable lengths, RISC-V may have compressed instructions |
| Fetch always reads exactly one instruction | Front-ends typically fetch a group of bytes or a cache line |
| Decode only reads the opcode | It must identify operands, registers, addressing modes, and control |
| Execute always means the ALU | Load/store, branch, FPU, and vector use different units/datapaths |
| Writeback means data has reached DRAM | Stores can pass through store buffers and cache hierarchy |
| OoO CPUs let programs observe out-of-order results | CPUs preserve architectural rules, typically via in-order retirement/commit |
| Every page fault is a fatal error | Many page faults are normal mechanisms; fault type and handling determine impact |
| Interrupts always trigger a context switch | A handler can finish and return to the same thread |
| Branch prediction changes program semantics | Prediction is microarchitectural; wrong-path results are never committed |
| IF/ID/EX/MEM/WB describes every CPU accurately | It is a teaching model; real CPUs have more complex pipelines and execution engines |

## 18. Self-Check Exercises

### Exercise 1: ISA and Microarchitecture

Two CPUs implement the same ISA but have different pipelines and caches. Must they execute each instruction in the same number of cycles?

**Hint:** No. The ISA defines architectural behavior; microarchitecture determines implementation and performance.

### Exercise 2: Role of PC

When a conditional branch is executed, which state component determines the next instruction address?

**Hint:** PC/IP is updated to the branch target if the condition holds; otherwise, flow continues sequentially per the ISA.

### Exercise 3: Fetch and TLB

Is an I-TLB miss always a page fault?

**Hint:** No. A translation may be valid in the page table yet not cached in the TLB; hardware can perform a page-table walk and continue.

### Exercise 4: Decode

For the x86 instruction `MOV EAX, [RDI + RSI*4 + 8]`, what components must the decoder identify?

**Hint:** Load opcode, destination register `EAX`, base `RDI`, index `RSI`, scale 4, displacement 8, data width, and access permissions.

### Exercise 5: Execute and Memory

Does `ADD EAX, EBX` necessarily need to access data memory?

**Hint:** No. Both operands are in registers; the ALU computes the sum and writes the result to the destination register.

### Exercise 6: Store Buffer

Does a retired store mean its data has already been written directly to DRAM?

**Hint:** No. The store may sit in a store buffer/cache hierarchy; visibility and writeback to lower memory tiers follow the architecture and memory model.

### Exercise 7: Data Hazard

What dependency relationship exists between `ADD EAX, EBX` and `SUB ECX, EAX`?

**Hint:** `SUB` reads `EAX` written by `ADD`, creating a RAW dependency. Forwarding can supply the result directly when ready.

### Exercise 8: Branch Misprediction

The CPU mispredicts a branch. Are instructions on the wrong path committed as official architectural state?

**Hint:** No. The CPU discards uncommitted wrong-path instructions and restores the correct execution flow.

### Exercise 9: Exception and Interrupt

Is a page fault triggered by a load instruction an asynchronous interrupt or a synchronous exception?

**Hint:** A synchronous exception, because it is tied directly to the memory access operation of that specific load instruction.

### Exercise 10: Pipeline Throughput

How many instructions per cycle can a full, ideal five-stage pipeline complete in a single-issue-per-cycle model?

**Hint:** One instruction per cycle after warm-up, even though a single instruction's latency still spans multiple stages.

## 19. Core Terminology

| Term | Meaning |
| --- | --- |
| **ISA** | Instruction Set Architecture and software-visible architectural state |
| **Microarchitecture** | How a specific CPU implements the ISA |
| **Program counter / instruction pointer** | State indicating instruction position in the execution stream |
| **Register file** | Set of architectural registers holding operands and results |
| **ALU** | Arithmetic Logic Unit |
| **FPU** | Floating-Point Unit |
| **AGU** | Address Generation Unit for memory accesses |
| **Control unit** | Decodes instructions and controls datapath operations |
| **Datapath** | Data pathways among registers, execution units, and memory |
| **Fetch** | Reading instruction bytes from the instruction stream |
| **Decode** | Decoding opcode, operands, and execution requirements |
| **Execute** | Performing operations or computing addresses/conditions |
| **Memory access** | Accessing data through caches and memory |
| **Writeback** | Writing results to destination registers in the pipeline model |
| **Retirement / commit** | Confirming instruction results into architectural state in proper order |
| **I-cache / D-cache** | Instruction cache / data cache |
| **TLB** | Cache of virtual-to-physical address translations |
| **Pipeline** | Splitting execution into stages to overlap multiple instructions |
| **Latency / throughput** | Time to complete one instruction / instructions completed per unit time |
| **Hazard** | Condition preventing the pipeline from advancing as desired |
| **Forwarding** | Passing results directly between stages to reduce stalls |
| **Branch prediction** | Predicting branch direction and/or target |
| **Misprediction** | Incorrect prediction causing wrong-path work to be discarded |
| **Out-of-order execution** | Executing ready instructions out of program order |
| **Register renaming** | Mapping architectural registers onto physical registers |
| **Reorder buffer** | Structure tracking in-flight instructions to support in-order retirement |
| **Precise state** | Consistent architectural state at exception boundaries |
| **Exception** | Synchronous event arising from an instruction or its operation |
| **Interrupt** | Asynchronous event typically from a device or timer |
| **Speculative execution** | Executing along a predicted path before branch outcomes are confirmed |

The fetch, decode, execute, and state-update cycle is foundational for understanding how software becomes CPU activity. Fetch brings instruction bytes into the front-end; decode identifies operations and operands; execute computes results, addresses, or conditions; memory access handles loads/stores; writeback and retirement turn results into observable architectural state. Modern CPUs overlap, speculate, and execute out of order to increase throughput, while preserving ISA semantics and precise state across branches, exceptions, and interrupts. When reading an instruction, trace **instruction address, operands, execution unit, datapath, and state-update point**; that systematically connects assembly to hardware.
