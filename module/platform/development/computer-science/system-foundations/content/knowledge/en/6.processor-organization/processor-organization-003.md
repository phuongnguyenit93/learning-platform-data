# Structural, Data, and Control Hazards and How to Handle Them

Pipelining allows a processor to overlap the execution stages of multiple instructions to increase throughput. When an instruction needs a resource currently used by another instruction, needs a result from an unfinished instruction, or alters the execution flow, the pipeline may not be able to proceed at the expected pace. These situations are called **hazards** (pipeline conflicts/risks).

This lesson belongs to the **Processor Organization** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. Understanding hazards helps connect the instruction set, registers, memory, CPU, and compiler to real program performance. It is also the foundation for explaining why CPUs need forwarding, stalls, branch prediction, out-of-order execution, and why source code with fewer instructions is not necessarily faster.

After this lesson, you will be able to:

- Explain pipeline hazards and distinguish hazards from ordinary data dependencies.
- Identify **structural hazards**, **data hazards**, and **control hazards**.
- Distinguish RAW, WAR, and WAW dependencies; understand why basic in-order pipelines typically encounter RAW directly.
- Describe forwarding/bypassing, stall/bubble, scheduling, and register renaming.
- Explain branch prediction, flushes, and misprediction penalties.
- Estimate the impact of stalls and branch mispredictions on CPI.
- Read an instruction sequence and propose ways to reduce hazards while preserving program results.

## 1. Pipelining and the Meaning of Hazards

A non-pipelined processor typically completes all steps of one instruction before starting the next instruction. Pipelining splits work into multiple stages so different instructions can coexist in different stages.

Example of a 5-stage pipeline commonly used for introduction:

| Stage | Name | General Task |
| --- | --- | --- |
| IF | Instruction Fetch | Fetch instruction from instruction memory/cache |
| ID | Instruction Decode / Register Read | Decode and read source registers |
| EX | Execute | ALU computation, address, or branch condition |
| MEM | Memory Access | Read/write memory data if needed |
| WB | Write Back | Write result back to register |

In the ideal model, each cycle admits a new instruction into the pipeline, and once full, one instruction can complete every cycle. That does not mean an instruction completes in one cycle: an instruction still passes through multiple stages, and its latency may be around five cycles in this model.

```text
Cycle:    1    2    3    4    5    6    7
Inst 1:  IF   ID   EX   MEM  WB
Inst 2:       IF   ID   EX   MEM  WB
Inst 3:            IF   ID   EX   MEM  WB
Inst 4:                 IF   ID   EX   MEM  WB
```

This is an ideal schedule assuming each stage takes one cycle, with no cache misses, hazards, interrupts, or resource contention. In real CPUs, pipeline depth and the number of execution units vary; some stages may be subdivided or span multiple cycles.

A **hazard** arises when an instruction cannot advance on schedule because:

1. A required hardware resource is busy or lacks sufficient ports.
2. A needed operand is not yet ready because an earlier instruction produces it.
3. The next instruction to fetch is not yet known because control flow may branch.

The CPU can insert wait cycles (*stalls*), create empty slots (*bubbles*), forward results (*forwarding*), predict the direction, or change execution order. These measures aim to preserve program semantics while reducing wait time.

### 1.1. Latency, Throughput, and CPI

Three quantities to distinguish:

- **Latency:** time from when an instruction starts until it completes.
- **Throughput:** number of instructions completed per unit of time.
- **CPI (cycles per instruction):** average number of cycles per instruction over an execution segment.

Pipelining can increase throughput without correspondingly reducing the latency of individual instructions. If hazards insert extra wait cycles, effective CPI increases.

In a simple model:

```text
CPU time = Instruction count × CPI × Clock cycle time

Effective CPI = Ideal CPI + Stall cycles / Instruction count
```

For an ideal scalar pipeline capable of approaching 1 instruction/cycle in steady state, ideal CPI is often taken as 1. Real CPUs can have average CPI lower or higher than 1 depending on architecture, instructions completed per cycle, caches, vectors, and how instruction count is defined. The formula above is an analytical model, not a law stating every CPU has ideal CPI = 1.

## 2. Three Groups of Pipeline Hazards

| Group | Cause | Identifying Question | Example |
| --- | --- | --- | --- |
| **Structural hazard** | Multiple operations need the same hardware resource at the same time | Do two stages demand the same unit or port? | IF and MEM both need a single RAM port |
| **Data hazard** | An instruction needs a value produced by another instruction or writes to the same state | Is the source result ready when the consuming instruction needs it? | A later instruction uses a register just updated by an earlier instruction |
| **Control hazard** | The next instruction depends on an unresolved branch/jump outcome | Does the CPU know the next instruction address yet? | Conditional branch not yet evaluated |

These groups can occur together. For example, a load may be delayed by a cache miss (extending the time the memory resource is busy), increasing the data hazard for a subsequent dependent instruction. A branch depending on a just-completed load result can simultaneously cause a data hazard and a control hazard.

## 3. Structural Hazard — Resource Conflict

A **structural hazard** occurs when two or more operations in the pipeline need the same hardware resource and that resource cannot serve them all simultaneously.

### 3.1. Example: A Shared Memory for Instructions and Data

Suppose a CPU uses a single-ported memory for both instruction fetch and data access. In the same cycle:

- The third instruction is in IF and needs to fetch the next instruction.
- An earlier instruction is in MEM and needs to read data from the same memory.

If the memory can only service one request per cycle, the two operations contend for the same port. The pipeline must delay one operation.

```text
  Cycle:       1    2    3    4    5    6    7    8
  Load inst:  IF   ID   EX   MEM  WB
  Inst 2:          IF   ID   EX   MEM  WB
  Inst 3:               IF   ID   EX   MEM  WB
  Inst 4:                    IF   ID   EX   MEM  WB

At cycle 4:
  Load instruction needs data memory access (MEM)
  Next instruction needs instruction fetch (IF)
  -> conflict if there is only one shared memory port
```

In this illustrative diagram, the IF/ID/EX schedule might need shifting when stalling; the goal is to show two requests colliding in time, not an exact pipeline schedule for every processor.

### 3.2. Other Examples of Shared Resources

- A single multiply/divide unit with multi-cycle latency; one multiply has not finished while another instruction also wants to use that unit.
- A register read port insufficient for the number of source operands required by instructions in the same cycle.
- A register write port insufficient to write two results simultaneously in a multiple-issue CPU.
- A memory access unit or cache port contended by multiple requests.

A structural hazard is not necessarily a design flaw. Designers may accept some conflicts because adding hardware increases area, power, and complexity. The question is whether the contention significantly affects the workload.

### 3.3. How to Handle Structural Hazards

**Duplicate or separate resources.** Using separate instruction cache and data cache (Harvard or modified Harvard architecture at the cache level) allows IF and data access to proceed concurrently. Superscalar CPUs may have multiple register read/write ports, multiple ALUs, or multiple execution ports.

**Use multi-ported or pipelined resources.** Multi-ported memories, multi-ported register files, or execution units capable of accepting a new instruction before the previous one finishes increase concurrent service capacity, though they make design more complex.

**Schedule or wait.** The compiler can arrange independent instructions to avoid clustering requests at the same time if ISA and dependency rules allow. If unavoidable, the CPU inserts stalls or queues the operation.

| Measure | Benefit | Cost/Limitation |
| --- | --- | --- |
| Separate I-cache and D-cache | Reduces contention between fetch and load/store | Uses area, requires coherence handling for shared memory regions |
| Multiple resource ports | Serves multiple requests concurrently | Increases area, wiring, and power |
| Multiple execution units | Increases parallelism capability | Can increase scheduling and forwarding complexity |
| Stall / queue | Preserves correct results when resource is busy | Reduces throughput, increases CPI |
| Compiler scheduling | Avoids some contention ahead of runtime | Depends on workload and target architecture |

## 4. Data Hazard — Data Conflict

A data hazard occurs when overlapped execution causes an instruction to read or write state that has a dependency relationship with another instruction. To analyze it, examine which instruction produces the data, which instruction consumes the data, and when the value is read/written.

### 4.1. RAW — Read After Write (True Dependency)

**RAW** occurs when a later instruction needs to read a value that an earlier instruction must write first:

```text
I1: ADD R1, R2, R3    ; R1 = R2 + R3
I2: SUB R4, R1, R5    ; R4 = R1 - R5
```

I2 depends on I1's result. If I2 reads R1 before I1 produces the new value, it will use stale data. This is a **true data dependency**, which cannot be eliminated by register renaming because the later instruction genuinely needs the earlier instruction's result.

In a simple 5-stage pipeline, arithmetic instructions usually produce a result at the end of EX and write it back to the register file at WB. If I2 reads the register in ID before the value is written, it might have to wait. **Forwarding** allows taking the result from an internal pipeline path and passing it directly to the EX input of the dependent instruction without waiting to write and re-read the register file.

### 4.2. Forwarding / Bypassing

Example:

```text
I1: ADD R1, R2, R3
I2: SUB R4, R1, R5
```

Instead of waiting for I1 to write R1 in WB, the CPU can forward the newly computed result from EX/MEM or MEM/WB to I2's ALU input when I2 reaches EX.

```text
Normal datapath:
  I1: ALU produces result -> pipeline register -> WB -> Register file
                                                        |
                                                        v
  I2: read R1 --------------------------------------> ALU

Forwarding path:
  I1: ALU produces result -----------------------+
                                                 v
  I2: ALU input <-------------------------- Forward mux
```

Forwarding reduces or eliminates some RAW stalls, but does not resolve all dependencies. The result must be ready before the consuming instruction needs it; the result type and bypass path must be supported by hardware.

### 4.3. Load-Use Hazard

A special case is when the next instruction immediately uses data just loaded from memory:

```text
I1: LW  R1, 0(R2)     ; R1 = MEM[R2 + 0]
I2: ADD R3, R1, R4   ; needs R1 immediately at EX
```

In the classic 5-stage pipeline, the load address is computed in EX, and data is typically only available after MEM. I2 needs R1 at EX in the very next cycle, before the loaded data is available on the normal forwarding path. The CPU usually has to insert one bubble (one cycle in the standard model), then forward the loaded data to I2.

```text
Cycle:   1    2    3    4      5    6    7
LW:      IF   ID   EX   MEM    WB
ADD:          IF   ID   STALL  EX   MEM  WB
                         ^
                    one bubble
```

This is a 5-stage pipeline model with forwarding and a one-cycle load latency. Cache misses, deeper pipelines, or other architectures may require a different number of wait cycles.

### 4.4. WAR — Write After Read (Anti-Dependency)

**WAR** occurs when a later instruction writes to a location before an earlier instruction has read the old value from that location:

```text
I1: SUB R4, R1, R5    ; needs to read old value of R1
I2: ADD R1, R2, R3    ; writes new value to R1
```

If I2 writes R1 before I1 reads R1, I1's result is wrong. WAR is an **anti-dependency**: a relationship caused by two instructions using the same register name, not because I2 needs I1's result.

In a simple in-order pipeline where the register-read stage precedes the write stage, the earlier instruction typically finishes reading before the later instruction writes, so WAR does not normally create a hazard. However, in an out-of-order CPU, the later instruction could finish writing before the earlier instruction reads unless controlled.

### 4.5. WAW — Write After Write (Output Dependency)

**WAW** occurs when two instructions write to the same register/destination; the final result must reflect program order:

```text
I1: MUL R1, R2, R3    ; writes R1, may take multiple cycles
I2: ADD R1, R4, R5    ; writes R1 after I1 in program order
```

If I2 finishes and writes first, and then I1 finishes later and overwrites it, the final result will be wrong. WAW is an **output dependency**. In a simple in-order pipeline with guaranteed write order, WAW typically does not appear; it matters more when instructions with different latencies complete out of order.

### 4.6. Comparing RAW, WAR, and WAW

| Type | Relationship | Meaning | Eliminable by register renaming? |
| --- | --- | --- | --- |
| RAW | Later instruction reads value written by earlier instruction | True data dependency | No |
| WAR | Later instruction writes location earlier instruction needs to read | Name dependency / anti-dependency | Yes |
| WAW | Two instructions write the same location | Name dependency / output dependency | Yes |

The names are determined by the order of operations: Read After Write, Write After Read, Write After Write. Do not conclude RAW just because two instructions share a register; check what the earlier instruction reads/writes and what the later instruction reads/writes.

### 4.7. Register Renaming

An out-of-order CPU can rename architectural registers to separate **physical registers**. Thus, two instructions using the same register name in machine code but representing different value versions can be stored in different physical locations.

Example:

```text
I1: ADD R1, R2, R3    ; first version of R1
I2: MUL R1, R4, R5    ; new version of R1
I3: SUB R6, R1, R7    ; needs version of R1 produced by I2
```

A renamer can map:

```text
I1 writes R1 -> P10
I2 writes R1 -> P11
I3 reads  R1 -> P11
```

I1 and I2 no longer contend for the same physical register, so false WAR/WAW dependencies can be eliminated. I3 must still wait for I2's result P11; true RAW remains. Register renaming lets independent instructions execute in parallel and supports precise state / in-order retirement on suitable designs.

### 4.8. Memory Dependence Hazard

Data dependencies do not happen only between registers. Two load/store instructions can access the same address:

```text
I1: STORE [R2], R1    ; write data to address in R2
I2: LOAD  R3, [R4]    ; read data at address in R4
```

If R2 and R4 are equal, I2 must see the value written by I1 according to program memory order. If addresses are not yet known, the CPU may have to wait, predict dependencies, or execute the load speculatively and then detect a conflict and replay. Specific mechanisms depend on the microarchitecture and memory model.

This is why load/store optimization in modern CPUs needs **memory disambiguation**: predicting whether two accesses overlap in memory while still ensuring the observable result is correct.

## 5. How to Handle Data Hazards

### 5.1. Stall and Bubble

A **stall** holds one or more pipeline stages in the same state for one or more cycles to wait for data or resources. A **bubble** is an empty slot in the pipeline, equivalent to no useful instruction executing in that stage during that cycle.

Stalling is a simple and correct way to handle cases where data cannot be available in time, though it reduces throughput. A bubble can be created by not issuing a new instruction into the next stage or by inserting an internal NOP operation.

### 5.2. Forwarding

Forwarding transfers a result from where it was just produced or is stored in the pipeline to where it is consumed, bypassing the step of writing back to the register file and reading it again. This is a common way to reduce RAW hazards.

The CPU needs to detect dependencies, choose the right bypass source, and prioritize the most recent result if multiple instructions write the same register. If no suitable forwarding path exists, it must stall.

### 5.3. Compiler Scheduling

The compiler can reorder independent instructions to fill wait slots. Example:

```text
Before:
I1: LW  R1, 0(R2)
I2: ADD R3, R1, R4
I3: XOR R7, R8, R9

After scheduling (if no dependencies with I3):
I1: LW  R1, 0(R2)
I3: XOR R7, R8, R9
I2: ADD R3, R1, R4
```

The independent XOR instruction is placed between the load and the instruction using the load result, potentially filling a stall cycle in a suitable pipeline. The compiler must preserve data dependencies, memory dependencies, exceptions, and program semantics; it cannot arbitrarily reorder every instruction.

### 5.4. Optimizing Source Code Is Not Equated to Reducing Line Count

An algorithm or expression may be written concisely yet create a long dependency chain. Conversely, adding independent operations can help the CPU exploit parallelism. However, only measuring on real workloads and target compilers/CPUs tells whether an optimization helps.

Techniques such as loop unrolling, software pipelining, and data layout can increase independent operations, reduce control overhead, or improve locality. They can also increase code size, raise register pressure, increase cache misses, or force the compiler to spill data to the stack.

## 6. Control Hazard — Control Conflict

A control hazard arises when the CPU does not yet know for sure the next instruction address because execution flow may change due to a branch, jump, call, return, or exception.

### 6.1. Why Do Branches Make It Hard for the Pipeline to Continue?

Example:

```text
I1: BEQ R1, R2, TARGET
I2: ADD R3, R4, R5
I3: SUB R6, R7, R8
TARGET:
I4: AND R9, R10, R11
```

When the CPU fetches I1, it might not yet know whether R1 = R2 holds or what the TARGET address is. If it keeps fetching sequentially I2, I3 and the branch is later taken, the fetched instructions may not belong to the true execution path.

### 6.2. Stall or Flush

A simple approach is to stop fetching until the branch is resolved. This avoids wrong-path fetches but leaves the pipeline empty and lowers throughput.

Another approach is to continue fetching along a predicted direction. If the prediction is right, the pipeline avoids most wait penalties. If wrong, the CPU must **flush** the wrong-path instructions already admitted into the pipeline and start fetching from the correct address.

```text
Predicted path:
  Fetch branch -> Fetch next instruction as predicted
                       |
                       v
                Resolve condition
                 /             \
         correct pred.     wrong pred.
                |                 |
          keep running      flush wrong insts
                                  |
                                  v
                           fetch right address
```

Flushing does not mean wrong-path instructions committed architectural results. The CPU must prevent invalid state changes from becoming program results. Modern designs often execute speculatively (*speculative execution*) but only retire/commit according to rules that ensure precise state.

### 6.3. Branch Prediction Approaches

| Prediction Method | Idea | Characteristics |
| --- | --- | --- |
| Predict not taken | Default to continuing sequential instructions | Simple; effectiveness depends on branch structure |
| Static prediction | Based on fixed rules or compiler hints | Low hardware cost |
| Dynamic prediction | Learns behavior of branches that have occurred | Adapts based on runtime history |
| Branch Target Buffer (BTB) | Stores targets of previously seen branches | Helps fetch target instructions early |
| Return Address Stack | Predicts return addresses of call/return | Useful for nested function calls |

Dynamic predictors can use branch history, saturating counters, prediction tables, and correlation across branches. Specific designs vary by CPU. Predicting direction (taken/not taken) and predicting target are two related but distinct problems.

### 6.4. Misprediction Cost and CPI Example

A mispredicted branch wastes the cycles spent fetching/decoding/executing speculatively and refilling the pipeline from the correct address. The penalty depends on pipeline depth, when the branch resolves, caches, and CPU design.

A simple estimate:

```text
Branch penalty CPI
= Branch frequency × Misprediction rate × Misprediction penalty
```

Suppose:

- 20% of instructions are branches.
- The predictor mispredicts 5% of branches.
- Each misprediction costs 3 cycles.

Then:

```text
Extra CPI = 0.20 × 0.05 × 3 = 0.03
If base CPI = 1, total CPI is approximately 1.03
```

This is an estimate for average penalty, assuming other factors remain constant and the branch penalty is counted independently. Cache misses, data dependencies, or back-to-back branches can make actual results differ.

### 6.5. Delayed Branch in Some Older ISAs

Some earlier ISAs used a **branch delay slot**: the instruction immediately following a branch is still executed regardless of whether the branch is taken. The compiler or programmer had to place a safe instruction in that slot or use a NOP. This exposed part of the pipeline in the ISA.

Many modern ISAs do not use delay slots; CPUs hide control latency using branch prediction and speculative execution. When reading assembly, one needs to know the ISA and architecture version to understand precisely whether the instruction after a branch executes.

## 7. Combining Hazards in a Pipeline

An instruction sequence can have both data dependencies and branches simultaneously:

```text
I1: LW   R1, 0(R2)
I2: ADD  R3, R1, R4
I3: BEQ  R3, R0, TARGET
I4: XOR  R5, R6, R7
TARGET:
I5: OR   R8, R9, R10
```

- I2 uses R1 loaded by I1: one load-use bubble under the assumed model.
- I3 has a RAW dependency with I2 because it tests R3 just computed.
- I3 creates a control hazard because flow may jump to TARGET.
- If the load misses the cache or the branch predictor is wrong, wait time increases further.

The CPU can forward load and ALU results, stall when data is not ready, and simultaneously predict the branch direction. Exact ordering and cycle counts depend on the pipeline. One should not mechanically add independent penalties if one stall already hides part of another penalty.

### 7.1. In-Order vs. Out-of-Order Pipelines

An **in-order pipeline** issues/executes instructions in program order at the architecturally specified boundary. It is simpler, but an instruction stalled at the head of the queue can block subsequent instructions even if they are independent.

**Out-of-order execution** allows independent instructions to execute when operands and resources are ready, even while an earlier instruction is waiting. Results are typically held in internal structures and **retired/committed in order** to maintain accurate architectural state. Register renaming eliminates false WAR/WAW dependencies; true RAW and memory dependencies must still be respected.

### 7.2. Precise Exceptions and Architectural State

When instructions are executed speculatively, the CPU must prevent a wrong-path instruction or a later faulting instruction from leaving architectural state unrecoverable. Designs with **precise exceptions** ensure the observable state matches what would occur if instructions before the faulting instruction had completed in order and instructions after it had not committed.

A reorder buffer or equivalent retirement mechanism holds temporary results and handles branch mispredictions and exceptions. This is one reason a CPU can execute internally out of order while still providing deterministic in-order program semantics.

## 8. Hazard Analysis Exercise

Consider a 5-stage IF-ID-EX-MEM-WB pipeline with forwarding for ALU and load results, where load-use requires one bubble. Assume branches resolve in EX, are predicted not taken, and the misprediction penalty is two cycles. Consider the sequence:

```text
I1: LW   R1, 0(R2)
I2: ADD  R3, R1, R4
I3: SUB  R5, R6, R7
I4: BEQ  R3, R0, TARGET
I5: AND  R8, R9, R10
TARGET:
I6: OR   R11, R12, R13
```

Analysis:

1. I2 uses R1 loaded by I1: one load-use bubble under the problem's assumptions.
2. I3 is independent of I1/I2 and could execute during wait periods if scheduling and resources permit; in a simple scalar pipeline, it still follows issue order.
3. I4 uses R3 produced by I2. ALU forwarding can pass the result to the branch comparison logic if the datapath supports it; otherwise, it must wait.
4. If the branch is taken while predicted not taken, wrong-path instructions such as I5 can be flushed; the assumed penalty is two cycles.
5. If the branch is not taken, the sequential path continues and no flush is needed for this branch.

Total cycles cannot be computed from the instruction list alone without specifying the exact timing of bypasses, branches, resources, caches, and issue policy. The exercise asks you to identify causes and explain handling, not force a single timing diagram onto every CPU.

### 8.1. Self-Check: Classifying Dependencies

For each pair below, identify whether there is RAW, WAR, or WAW by register name:

| Instruction Pair | Classification |
| --- | --- |
| I1: ADD R1, R2, R3; I2: SUB R4, R1, R5 | RAW: I2 reads R1 written by I1 |
| I1: ADD R4, R1, R5; I2: MUL R1, R2, R3 | WAR: I1 needs to read R1 before I2 writes it |
| I1: MUL R1, R2, R3; I2: ADD R1, R4, R5 | WAW: both write R1 |
| I1: ADD R1, R2, R3; I2: XOR R4, R5, R6 | No register dependency in this example |

This classification does not yet account for memory aliasing, flags, vector state, or shared resources. When reading a real ISA, examine the full set of architectural state read and written by instructions.

## 9. Quantifying the Impact of Stalls

Suppose a program has 1,000 instructions, ideal CPI is 1, and clock cycle time is 0.5 ns. If the pipeline incurs:

- 80 wait cycles due to data hazards.
- 40 wait cycles due to structural hazards.
- 30 penalty cycles due to branch mispredictions.

Total cycles:

```text
Ideal cycles = 1,000 × 1 = 1,000
Stall/penalty cycles = 80 + 40 + 30 = 150
Total cycles = 1,150
Effective CPI = 1,150 / 1,000 = 1.15
CPU time = 1,150 × 0.5 ns = 575 ns
```

Whereas without stalls, the ideal time is 500 ns. Under these simple assumptions, hazards increase execution time by about 15%. In real CPUs, stalls can overlap; if counting each cause separately and summing them, avoid double-counting cycles.

Another view:

```text
Effective CPI
= Base CPI
 + Structural stall cycles / instruction
 + Data stall cycles / instruction
 + Control penalty cycles / instruction
```

This is a decomposition model for performance analysis. Base CPI and each stall category must be measured/defined consistently, especially on superscalar or out-of-order CPUs.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Having pipeline hazards means the CPU computes wrong results." | Hazards are conflicts over resources, data, or control flow; the CPU handles them via stalls, forwarding, prediction, or other mechanisms to keep results right. |
| "RAW, WAR, and WAW are all true data dependencies." | RAW is a true dependency; WAR/WAW are usually name dependencies eliminable by register renaming. |
| "Forwarding solves all data hazards." | Forwarding only helps when the result is ready and a suitable bypass path exists; load-use still typically needs a bubble in classic pipelines. |
| "A branch always stalls the pipeline." | The CPU can predict and continue fetching; it only stalls or flushes when needed. |
| "Wrong branch prediction makes the program result wrong." | Wrong-path instructions must be discarded before committing architectural state; misprediction mainly incurs a performance penalty. |
| "An out-of-order CPU is allowed to return out-of-order results to the program." | Internal execution can be out of order, but retirement/commit guarantees architectural state follows precise rules. |
| "Adding hardware units always makes programs faster." | Extra resources have area/power costs and only help if the workload has matching parallelism or contention. |
| "CPI is always 1 with a pipeline." | Ideal CPI of a scalar pipeline can be near 1 in steady state; hazards, cache misses, branches, and ISA traits change actual CPI. |

## 11. Self-Check Questions

**Question 1.** Both IF and MEM stages need a single-ported memory in the same cycle. Which hazard is this?

**Answer:** Structural hazard, because two operations contend for the same hardware resource.

**Question 2.** A later instruction uses the result just produced by an earlier instruction. What type of dependency is this?

**Answer:** RAW (Read After Write), a true data dependency.

**Question 3.** What does forwarding help with in the example of ADD followed by SUB using ADD's result?

**Answer:** Transfers ADD's result directly to SUB's execution input, avoiding waiting to write to the register file and read it back.

**Question 4.** Why can load-use require a bubble even when the CPU has forwarding?

**Answer:** Load data is typically only available after the memory access stage, later than when the next instruction needs the operand in EX in a classic 5-stage pipeline.

**Question 5.** Which dependency types does register renaming eliminate?

**Answer:** It can eliminate WAR and WAW caused by register name reuse; true RAW still remains because the later instruction needs the earlier instruction's result.

**Question 6.** If the branch predictor guesses wrong, what must the CPU do?

**Answer:** Flush uncommitted wrong-path instructions, restore necessary speculative state, and fetch from the correct address. The cost is the number of penalty cycles.

**Question 7.** A program has 25% branches, the predictor is wrong on 4% of branches, and the penalty is 5 cycles. What is the extra CPI from branches under the simple model?

**Answer:** 0.25 × 0.04 × 5 = 0.05 cycles/instruction.

## Takeaways

A **structural hazard** is resource shortage or contention; a **data hazard** is an instruction needing data that is not ready or having read/write ordering conflicts; a **control hazard** is not yet knowing the next instruction stream. RAW is a true dependency, whereas WAR and WAW are usually name dependencies that can be handled by register renaming on suitable CPUs.

Key techniques include **stall/bubble** for waiting, **forwarding** for early result delivery, **compiler scheduling** for filling gaps, **register renaming** for removing false dependencies, and **branch prediction/flush** for reducing branch costs. When analyzing performance, identify the cause of stalls, the cycles lost, and the effect on CPI; when optimizing, always preserve semantics and measure on the target architecture.
