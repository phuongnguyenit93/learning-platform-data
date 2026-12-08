# Data Forwarding, Pipeline Stalls, and Branch Prediction

## Why Does a Pipeline Need Hazard Handling Mechanisms?

Pipelining splits instruction execution into stages so multiple instructions can progress concurrently. In the familiar five-stage model, an instruction passes through IF (instruction fetch), ID (instruction decode and register read), EX (execute or address calculation), MEM (memory access), and WB (write back).

An ideal pipeline schedule assumes independent instructions and all stages ready. Real programs typically have data dependencies and branches. One instruction may need a result that an earlier instruction has not yet finished producing; the CPU may not know the address of the next instruction yet; or two stages may contend for the same resource. Together, these situations are called **hazards**.

This lesson focuses on three key mechanisms that keep a pipeline operating accurately and efficiently:

- **Data forwarding (forwarding/bypassing):** delivers a newly produced result directly to the instruction that needs it, without waiting to write it to and read it back from the register file.
- **Pipeline stalling (stall) and bubble insertion:** delays a dependent instruction when data or resources are not yet ready.
- **Branch prediction:** predicts the next instruction stream so the CPU can continue fetching and executing instructions while waiting for a branch outcome.

These mechanisms relate directly to processor organization, the datapath, the register file, the control unit, caches, and program performance. They explain why a CPU can have a deep pipeline and high clock frequency yet still lose cycles when a program has many dependencies or hard-to-predict branches.

## Reviewing the Five-Stage Pipeline

The following table recalls the role of each stage in the simple model:

| Stage | Name | Main Task |
|---|---|---|
| IF | Instruction Fetch | Fetch the instruction at the address pointed to by the PC |
| ID | Instruction Decode / Register Read | Decode, identify source registers, and read operands |
| EX | Execute / Address Calculation | Perform ALU operation, compute effective address, or evaluate branch condition |
| MEM | Memory Access | Read or write data via the memory system |
| WB | Write Back | Write the result back to the destination register |

Between stages sit pipeline registers holding data and control signals. For example, the EX/MEM register holds the ALU result or computed address; the MEM/WB register holds the data to be written back to the destination register.

~~~mermaid
flowchart LR
    IF["IF<br/>Instruction fetch"] --> ID["ID<br/>Decode / register read"]
    ID --> EX["EX<br/>ALU / address"]
    EX --> MEM["MEM<br/>Read / write data"]
    MEM --> WB["WB<br/>Write register"]
    IF -.-> R1[("IF/ID")]
    ID -.-> R2[("ID/EX")]
    EX -.-> R3[("EX/MEM")]
    MEM -.-> R4[("MEM/WB")]
~~~

This is a textbook model for explaining principles. Real CPUs may have more stages, out-of-order execution, multiple execution units, or separate processing paths. The exact locations of branch comparators, forwarding paths, and hazard detection points depend on the architecture.

### Ideal Schedule Without Dependencies

Suppose three independent instructions I1, I2, and I3 go through a five-stage pipeline. Without stalls, each stage takes one cycle:

| Instruction / Cycle | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| I1 | IF | ID | EX | MEM | WB |  |  |
| I2 |  | IF | ID | EX | MEM | WB |  |
| I3 |  |  | IF | ID | EX | MEM | WB |

Once the pipeline is full, an ideal single-issue pipeline can complete one instruction per cycle. If hazards occur, some slots must wait or hold bubbles; actual completion rate will be lower.

## Data Dependencies and Data Hazards

An instruction may read a register or data produced by an earlier instruction. If the consuming instruction needs the value before it is ready, the pipeline encounters a **data hazard**.

Example:

~~~asm
ADD R1, R2, R3    ; R1 = R2 + R3
SUB R4, R1, R5    ; reads R1 just produced by ADD
~~~

SUB needs the new value of R1. In a five-stage pipeline, ADD produces its ALU result at the end of EX and writes it back to the register file in WB. SUB reads registers in ID. If it simply read the register file in ID, SUB could read the old value before ADD writes the new one.

### Three Frequently Mentioned Types of Dependencies

| Type | Full Name | Meaning | True data dependency? |
|---|---|---|---|
| RAW | Read After Write | A later instruction reads a value before an earlier instruction writes the new value | Yes |
| WAR | Write After Read | A later instruction overwrites a location before an earlier instruction reads the old value | No, it is a name dependency |
| WAW | Write After Write | Two instructions write the same location, and write order could corrupt the final result | No, it is a name dependency |

**RAW** is a true data dependency: the later instruction needs the earlier instruction's result. **WAR** and **WAW** are often called *name dependencies*, because they arise from multiple instructions reusing the same register name or storage location.

In a simple pipeline that issues in order and reads/writes registers in fixed stages, WAR and WAW are generally avoided by execution order. In out-of-order CPUs, multiple instructions can finish internally in a different order; **register renaming** uses distinct physical registers to eliminate WAR and WAW name dependencies. RAW remains a true dependency and must be preserved.

## Data Forwarding (Forwarding / Bypassing)

### Idea

Instead of waiting for ADD to write R1 to the register file in WB and having SUB read it back, the CPU can take ADD's result from a pipeline register and send it directly to SUB's ALU input. This datapath is called **forwarding** or **bypassing**.

In the ADD-then-SUB example, ADD's result is available after EX. In the very next cycle, when SUB needs the operand at EX, forwarding circuitry can route the result from the EX/MEM register to SUB's ALU input.

~~~mermaid
flowchart LR
    A["ADD<br/>Produces R1 in EX"] --> X[("EX/MEM")]
    X -->|"Forwarding"| M["ALU input MUX"]
    RF[("Register file")] -->|"Normal read value"| M
    M --> B["SUB<br/>Uses R1 in EX"]
    A -.-> W[("MEM/WB")]
    W -.->|"Write result"| RF
~~~

Forwarding resolves many RAW hazards without stalling the pipeline. It shortens the data wait path by routing the value from where the result already exists to where it is needed.

### Common Forwarding Paths

In a five-stage pipeline, common paths include:

- **EX/MEM → EX:** forwards the result of the immediately preceding instruction from the EX/MEM register to the ALU input of the current instruction.
- **MEM/WB → EX:** forwards a result that has traveled further down the pipeline from MEM/WB to the ALU input.
- **To the branch comparator:** forwards a newly computed operand to comparison logic if a branch needs a freshly produced result.
- **To store data:** forwards the value to be written to memory for a store instruction, depending on how the pipeline arranges its datapaths.

Control logic selects the right source using multiplexers (*MUX*). When an operand in ID/EX matches the destination register of an instruction currently in EX/MEM or MEM/WB and that instruction actually writes a register, hazard logic can activate the corresponding forwarding path.

If both EX/MEM and MEM/WB contain results writing to the same source register, priority is typically given to the newer result from EX/MEM. This guarantees the consuming instruction receives the most recent value version in program order. Specific register-matching details and control signals depend on the ISA and design; some ISAs have a hardwired zero register that does not need writes to that zero register forwarded.

### Example: Forwarding Resolves RAW Without Stalling

Consider:

~~~asm
ADD R1, R2, R3
SUB R4, R1, R5
AND R6, R4, R7
~~~

In the schedule below, forwarding supplies ADD's result to SUB and SUB's result to AND. Assume all instructions have a one-cycle EX latency and there are no other hazards:

| Instruction / Cycle | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| ADD | IF | ID | EX | MEM | WB |  |  |
| SUB |  | IF | ID | EX | MEM | WB |  |
| AND |  |  | IF | ID | EX | MEM | WB |

In cycle 4, SUB executes EX and receives R1 via the forwarding path from ADD's result. In cycle 5, AND executes EX and receives R4 from SUB's result. The pipeline continues advancing every cycle with no bubbles needed.

Forwarding does not alter the logical order of the program and does not skip producing results. It simply delivers an already-ready result to where it is needed earlier than the register-file write-back point.

## When Forwarding Is Not Enough: Load-Use Hazard

### Why Are Load Instructions Special?

An ALU instruction like ADD usually produces its result at the end of EX. A LOAD instruction must compute the address in EX and then fetch data in MEM. Thus, loaded data is usually ready later than ALU results.

Consider:

~~~asm
LOAD R1, 0(R2)    ; read data from address R2
ADD  R3, R1, R4   ; immediately uses loaded R1
SUB  R5, R3, R6
~~~

ADD needs R1 at the EX input. However, LOAD only receives the data after completing MEM. If LOAD is in MEM during cycle 4, ADD cannot use that data in EX in that same cycle via the ordinary EX/MEM forwarding path, because EX/MEM at that moment holds LOAD's address or metadata rather than the loaded data at the start of the needed cycle.

This is a **load-use hazard**. The CPU must delay the consuming instruction by at least one cycle in a simple five-stage pipeline, after which it can forward the data from MEM/WB to EX.

### Schedule with One Stall Cycle

| Instruction / Cycle | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| LOAD | IF | ID | EX | MEM | WB |  |  |  |
| Dependent ADD |  | IF | ID | ID (stall) | EX | MEM | WB |  |
| SUB |  |  | IF | IF (stall) | ID | EX | MEM | WB |

In cycle 4, LOAD is accessing memory. ADD is held in ID and prevented from advancing to EX; fetching of the following instruction is also held back. The control unit inserts a bubble into the EX position. In cycle 5, ADD can perform EX and receive LOAD's data via forwarding from MEM/WB.

~~~mermaid
flowchart TD
    A["LOAD computes address in EX"] --> B["LOAD reads data in MEM"]
    B --> C["Data ready"]
    C --> D["Forward to EX of ADD"]
    E["ADD needs operand R1"] --> F["Interlock holds ADD for one cycle"]
    F --> D
~~~

The number of stall cycles is not a universal constant across all CPUs. It depends on pipeline stage count, when load data becomes ready, forwarding points, cache latency, and memory design. A cache miss can make a load take many cycles; modern CPUs can continue executing other independent instructions while waiting.

### Hazard Detection Unit and Interlock

The **hazard detection unit** is the logic that detects situations where a subsequent instruction cannot yet use an operand. In the five-stage model, this logic can check:

- whether the instruction in ID needs a source register;
- whether the LOAD instruction in EX writes to that same source register;
- whether the LOAD data can already be forwarded to the consuming stage in the next cycle.

When a load-use hazard is detected, the control unit can:

1. hold the PC so no new instruction is fetched;
2. hold the IF/ID register so the instruction being decoded is not overwritten;
3. insert a bubble into ID/EX by setting the EX-stage control signals to a state that performs no effective write operations;
4. continue checking in the next cycle.

A mechanism that automatically holds the pipeline to wait for data conditions is called an **interlock**. Interlocks ensure programs run correctly without requiring programmers to manually insert wait instructions for every dependency.

### Compiler Scheduling Can Reduce Stalls

The compiler can reorder independent instructions to fill the gap between a LOAD and the instruction using the data, provided the reordering does not change program semantics.

Original example:

~~~asm
LOAD R1, 0(R2)
ADD  R3, R1, R4
MUL  R8, R9, R10
~~~

If MUL is independent of LOAD and ADD, the compiler can schedule:

~~~asm
LOAD R1, 0(R2)
MUL  R8, R9, R10
ADD  R3, R1, R4
~~~

In a suitable pipeline, the MUL instruction can use the cycle during which ADD would have waited for data. This is **instruction scheduling**. Scheduling must preserve data dependencies, memory dependencies, exceptions, and observable program order. Read/write operations that may interact cannot be arbitrarily swapped.

## How Do Stall, Bubble, and Flush Differ?

These three concepts frequently appear together but have distinct meanings:

- **Stall:** holding one or more pipeline stages/units back to wait for a required condition. Instructions are not yet allowed to advance.
- **Bubble:** an empty slot in the pipeline, equivalent to one cycle where a stage performs no useful instruction. A bubble can be inserted due to a stall.
- **Flush:** discarding instructions already admitted into the pipeline that are no longer valid, typically because a mispredicted branch or an exception altered execution flow.

For example, a load-use hazard typically requires stalling the front-end and inserting a bubble at EX. A branch misprediction typically requires flushing wrong-path instructions, then refilling from the correct address.

| Mechanism | Purpose | What Happens to Instructions |
|---|---|---|
| Stall | Wait for data or resources | Holds instruction in place, not yet advancing |
| Bubble | Represents an idle cycle in the pipeline | No useful work at that position |
| Flush | Discards work that is no longer valid | Cancels wrong-path or disallowed instructions |

Stalls and bubbles are not program bugs. They are how hardware guarantees correct results when the pipeline cannot progress on the ideal schedule.

## Control Hazards: When the CPU Does Not Know the Next Instruction

### Branches Alter Execution Flow

A branch instruction can change the PC. Example:

~~~asm
CMP R1, R2
BEQ equal_label
ADD R3, R3, #1
equal_label:
SUB R4, R4, #1
~~~

If the equality condition holds, the CPU jumps to equal_label. If not, the CPU continues with the sequential instruction immediately after BEQ. While the outcome is unknown, the CPU is uncertain about the next instruction's address.

This is a **control hazard**. If the CPU waits for the branch to resolve before fetching the next instruction, IF and possibly other stages will sit idle. In deep pipelines, the wait cost can be large. Therefore, CPUs typically predict branch direction and/or target address to keep fetching instructions.

### Branch Resolution and Branch Penalty

**Branch resolution** is the point when the CPU determines whether the branch is taken and its exact target address. Where branches resolve depends on the design:

- resolving in ID can reduce the number of wrong-path instructions fetched, but requires placing comparison/address logic in an early stage;
- resolving in EX usually provides more time for comparison and target calculation, but allows more trailing instructions into the pipeline;
- modern CPUs can predict early and use dedicated structures to reduce wait time.

**Branch penalty** is the performance cost when mispredicting or waiting on a branch outcome. The CPU must discard wrong-path instructions, restore the correct fetch stream, and refill the pipeline. The penalty depends on pipeline depth, where misprediction is detected, fetch latency, and front-end architecture.

For example, in a simple five-stage pipeline resolving branches in EX, if the CPU keeps fetching sequentially without prediction, by the time a branch is determined in EX there may already be younger instructions in ID and IF. If the branch is taken, those wrong-path instructions must be flushed. The exact number of penalty cycles depends on branch handling and when the PC is updated; no single fixed number should be treated as true for every CPU.

## Branch Prediction

### Predicting Direction and Target Address

Branch prediction attempts to predict in advance:

1. **Direction:** will the branch be *taken* or *not taken*?
2. **Target:** if taken, which address will the PC jump to?

Predicting direction right without the right target address can still stall the front-end. Thus, CPUs commonly combine a direction predictor with a **Branch Target Buffer (BTB)** to store target addresses of previously encountered branches.

When fetching an instruction, the front-end looks up the PC in the prediction structures. If a branch is recognized and predicted taken, it can fetch the instruction at the target address before the branch executes. If predicted not taken, it continues fetching sequential instructions.

### Static Prediction

Static prediction uses fixed rules or compiler-supplied hints without updating prediction state from runtime branch history.

Simple strategies:

- **Always not taken:** defaults to continuing with the sequential PC. Easy to implement, effective when branches are rarely taken.
- **Always taken:** defaults to jumping to the target address. Useful for loop branches that are usually taken.
- **Backward taken, forward not taken (BTFNT):** predicts backward branches (typically loop-closing branches) as taken, and forward branches as not taken.
- **Compiler hint/profile:** the compiler uses program structure or profile data to provide branch direction hints.

Static prediction is simple but does not adapt well to behavior that changes with data or execution phases.

### Dynamic Prediction

Dynamic prediction remembers a branch's history and updates predictions once the true outcome is known. A common structure is the **Branch History Table (BHT)**, which may use saturating counters to predict branch direction.

#### 1-Bit Predictor

Each branch or predictor entry stores one bit recording the most recent outcome:

- 1: last time the branch was taken, predict taken;
- 0: last time the branch was not taken, predict not taken.

After each branch resolves, the bit is updated with the actual outcome.

A 1-bit predictor is simple but can mispredict twice around loop boundaries. For instance, a loop is usually taken many times and not taken once upon exit. The exit outcome flips the bit to not taken; when the loop runs again, the first taken iteration can be mispredicted.

#### 2-Bit Saturating Counter Predictor

A 2-bit predictor uses four states to avoid flipping the prediction on a single anomalous outcome:

| State | Prediction |
|---|---|
| Strongly not taken (00) | Not taken |
| Weakly not taken (01) | Not taken |
| Weakly taken (10) | Taken |
| Strongly taken (11) | Taken |

When the branch is actually taken, the counter increments by one step without exceeding 11. When actually not taken, the counter decrements by one step without going below 00. The prediction switches direction when the counter crosses the boundary between the two state groups.

~~~mermaid
stateDiagram-v2
    state "Strongly NT (00)" as SNT
    state "Weakly NT (01)" as WNT
    state "Weakly T (10)" as WT
    state "Strongly T (11)" as ST
    [*] --> SNT
    SNT --> SNT: not taken
    SNT --> WNT: taken
    WNT --> SNT: not taken
    WNT --> WT: taken
    WT --> WNT: not taken
    WT --> ST: taken
    ST --> WT: not taken
    ST --> ST: taken
~~~

For example, if the counter is at Strongly Taken and a branch is unexpectedly not taken once, the counter only moves back to Weakly Taken. The next prediction is still taken. Thus, a single deviation does not immediately invert the prediction.

A 2-bit counter generally fits loops with many taken iterations and one not-taken exit. However, it does not predict every branch pattern perfectly. Alternating patterns or branches correlated with multiple prior branches may require more sophisticated predictors.

### Local History and Global History

Modern predictors can exploit multiple kinds of history:

- **Local history:** records the recent outcome sequence of a specific branch. Useful when each branch has its own pattern, such as a periodic branch.
- **Global history:** records the outcomes of recent branches across the whole program. Useful when one branch's outcome correlates with preceding branches.
- **Hybrid/tournament predictor:** combines multiple predictors and selects whichever predictor is more likely to fit the current branch.

Structures commonly used together include the BHT, branch history tables, BTB, and return address buffer. They may share or hash indices from the PC and history; aliasing/collisions between branches can reduce accuracy.

### Branch Target Buffer (BTB)

The BTB stores information about previously seen branches, typically including a tag/identifying branch address, target address, and partial prediction state. When the current PC matches an entry in the BTB, the front-end can fetch instructions at the target address immediately.

The BTB reduces waiting time to compute branch targets. If the predicted direction is not taken, the CPU can continue at the sequential address. If the direction is taken and the BTB has a matching target, the CPU can redirect the PC to the predicted target.

The BTB has finite capacity. If a branch has no entry in the BTB, the CPU may have to wait for decode/target calculation or use another mechanism. A stale target or an evicted entry can also cause a misprediction.

### Return Address Stack (RAS)

Function calls typically involve call and return instructions. A return's return address usually depends on the location after the most recent unmatched call. The **Return Address Stack (RAS)** records expected return addresses for nested call/return behavior.

When the front-end recognizes a call, it pushes the address after the call onto the RAS; when encountering a return, it predicts the target address using the element on top of the stack. The RAS improves return prediction, especially when programs have deeply nested function calls. Deep recursion, unusual control flow, or RAS capacity limits can reduce prediction accuracy.

## Speculative Execution and Misprediction Handling

### Speculative Execution

When predicting a branch, the CPU can continue fetching, decoding, and executing instructions along the predicted path before knowing for sure which way the branch will go. This is **speculative execution**.

The goal is to keep execution units busy and hide branch resolution latency. If the prediction is right, work on that path can proceed to completion. If the prediction is wrong, wrong-path instructions must be canceled before creating invalid architectural state.

Modern CPUs typically use structures like a reorder buffer to hold temporary results. Instructions are committed/retired under rules that preserve architectural order; results on mispredicted paths are discarded. This allows flexible internal hardware execution while programs still observe results conforming to ISA semantics.

Not committing wrong-path results does not mean all microarchitectural effects are completely erased. Caches, TLBs, or predictors may have been altered. Some side-channel attacks exploit microarchitectural traces of speculative execution; therefore, CPUs and operating systems may require dedicated mitigations. This is a security topic related to speculation.

### Misprediction and Pipeline Flush

When the actual branch outcome differs from the prediction:

1. The CPU identifies that the branch was mispredicted and knows the correct direction/target address.
2. Younger instructions on the wrong path are marked invalid.
3. Temporary results of those instructions are not committed to architectural state.
4. The front-end updates the PC and begins fetching instructions from the correct stream.
5. The pipeline gradually refills.

The process of discarding wrong-path instructions is called a **flush**. It wastes work that consumed resources without being used. The cycles lost constitute the branch misprediction penalty.

~~~mermaid
flowchart TD
    A["Encounter branch instruction"] --> B["Predictor predicts direction and target"]
    B --> C["Fetch / execute speculatively"]
    C --> D{"Actual outcome matches prediction?"}
    D -->|"Yes"| E["Continue and commit in order"]
    D -->|"No"| F["Flush wrong-path instructions"]
    F --> G["Restore correct PC"]
    G --> H["Refill pipeline"]
~~~

### Estimating the Impact of Branch Mispredictions

An approximate model for the CPI cost from branches:

\[
CPI \approx CPI_{\text{base}} +
f_{\text{branch}} \times p_{\text{mispredict}} \times P_{\text{penalty}}
\]

Where:

- \(CPI_{\text{base}}\) is the base CPI without branch penalties;
- \(f_{\text{branch}}\) is the fraction of branch instructions out of total instructions;
- \(p_{\text{mispredict}}\) is the fraction of branches mispredicted;
- \(P_{\text{penalty}}\) is the average penalty cycles per misprediction.

For example, suppose 20% of instructions are branches, the predictor mispredicts 5% of branches, and each miss costs 10 cycles. The CPI increase is approximately:

\[
0.20 \times 0.05 \times 10 = 0.10
\]

If base CPI is 1, estimated CPI is 1.10 under the simple model. This is only an estimate: real CPUs can overlap stalls, process multiple branches concurrently, and exhibit other penalty types and constraints.

## Combined Example: Loops and Branch Prediction

Consider the loop:

~~~c
for (int i = 0; i < 100; i++) {
    total += values[i];
}
~~~

At the machine-code level, the loop usually has a branch checking the loop condition. In a representation using a branch jumping back to the loop header, this branch is taken on every continuing iteration and not taken on the final check to exit. If the compiler uses a conditional branch in the opposite direction, taken/not taken flips; the key point is that one direction repeats many times, while the other occurs on exit.

A simple predictor can learn that the branch is usually taken. With a 2-bit counter, a single loop exit usually decrements the counter by only one step; when the loop runs again, the predictor can still predict taken. If iteration counts vary frequently, history still helps predict better than an always-not-taken rule.

Inside the loop body, the CPU also needs to handle data dependencies. If each iteration needs the previous iteration's result, forwarding can pass results between iterations; if there is a load-use hazard, interlocks or instruction scheduling may require additional cycles. Branch prediction addresses control flow, whereas forwarding addresses operand delivery. The two mechanisms cooperate while handling two different causes.

## Performance Impact and Optimization Approaches

### Why Are Deep Pipelines Sensitive to Branches?

A deep pipeline has many stages between when a branch is fetched and when its true outcome is determined. If mispredicted, many instructions may have already been fetched or speculatively executed and must be discarded. Hence, branch penalties tend to increase when the branch resolution point is far from the front-end, though real designs employ many techniques to reduce the impact.

### Why Does Forwarding Have Limits?

Forwarding only helps when a result is ready before the operand must be consumed. It cannot forward a value that has not been produced yet. LOAD needs time to fetch data; division or multi-cycle operations may take longer; cache misses can make data arrive late. In such cases, the CPU must stall, execute other independent instructions, or use out-of-order scheduling.

### How Can the Compiler Help?

The compiler can:

- schedule independent instructions to reduce load-use gaps;
- keep frequently used values in registers;
- reduce hard-to-predict branches when equivalent, efficient alternatives exist;
- use profile information to lay out frequently taken paths more favorably;
- vectorize or unroll loops when hardware and semantics permit.

Optimizations must be measured on real workloads. Writing fewer branches does not automatically run faster: a conditional select operation might increase work, vectorization can alter register pressure, and reordering memory operations must preserve semantics.

### Measurement

When analyzing performance, one can observe hardware counters such as instruction count, cycles, branch instructions, branch misses, cache misses, and stall cycles if provided by the CPU/OS. Tools such as perf on Linux or CPU vendor profilers can help determine whether a program loses time to mispredicted branches, data dependencies, or memory.

Measurements must use the same workload and comparable conditions. A low branch miss rate does not guarantee a fast program if branch count is very high or each miss carries a steep penalty. Conversely, a high miss rate in rarely executed code may have negligible impact on total runtime.

## Common Misconceptions

- **"Forwarding makes results get produced earlier."** Forwarding only transfers an already-ready result to where it is consumed; it does not shorten the latency of generating the result.
- **"With forwarding, there are no data hazards."** Load-use and long-latency operations can still require stalls.
- **"Stall and bubble are the same."** A stall is the action of holding the pipeline; a bubble is an empty slot introduced into the pipeline due to waiting or control.
- **"Flush is the same as stall."** Flushing discards wrong-path instructions; stalling holds valid instructions to wait.
- **"Branch prediction is always right."** Predictors rely on historical patterns or rules; changing data and behavior can cause mispredictions.
- **"Predicting direction right is enough."** The CPU also needs the target address; BTB and RAS help supply targets early.
- **"Misprediction changes program results."** Wrong-path instructions are removed from architectural state; they waste resources and cycles, but are not committed as valid results.
- **"A deeper CPU is always faster."** A deep pipeline can raise clock frequency but increases stage count, control overhead, and misprediction penalties.
- **"The compiler can reorder any instructions arbitrarily."** All reorderings must preserve data dependencies, memory dependencies, exceptions, and observable behavior.

## Takeaways

Forwarding transfers ready results from pipeline registers to the stage needing the operands, resolving many RAW hazards without waiting to write back and re-read the register file. When data is not yet ready, such as a dependency immediately after LOAD, hazard detection and interlocks hold the instruction and insert bubbles to ensure correct results.

Branches create control hazards because the CPU does not yet know the next instruction address for certain. Branch prediction predicts direction and target so the front-end can keep working; a BHT can use 1-bit or 2-bit counters, a BTB stores targets, and an RAS predicts return addresses. If a prediction is wrong, the CPU flushes wrong-path instructions, restores the correct PC, and pays a branch penalty. Understanding how forwarding, stalls, and branch prediction coordinate helps explain CPI, throughput, and real pipeline performance.
