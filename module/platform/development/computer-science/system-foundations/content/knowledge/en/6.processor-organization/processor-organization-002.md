# Pipelining and the Difference Between Latency and Throughput

## Why Does a CPU Need Pipelining?

A CPU executes a program by fetching instructions, decoding them, reading operands, performing operations, and writing back results. If one instruction had to complete all steps before the CPU could start the next instruction, many parts of the CPU would sit idle waiting even though they could work independently at different times.

**Pipelining** is a technique that divides instruction execution into multiple stages. Each stage handles one part of the work; different stages can process different instructions at the same time. When an instruction moves to the next stage, the previous stage can begin processing the following instruction.

Pipelining exploits *temporal overlap*. It enables the CPU to complete more instructions over a given time interval once the pipeline is filled. However, each instruction must still pass through the required stages. Therefore, two metrics must be distinguished:

- **Latency:** the time from when a task starts until that task completes.
- **Throughput:** the number of tasks completed per unit of time.

A pipeline can increase throughput significantly without noticeably reducing the latency of an individual instruction. This is a core concept for understanding modern CPU designs and how their performance is evaluated.

In the COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS module, this topic connects processor organization to the CPU, memory, compiler, and operating system. The compiler can schedule instructions to exploit appropriate parallelism; the memory system affects the wait time of each stage; and the operating system shares the CPU among execution threads.

## What Is a Pipeline?

Imagine an assembly line. A product must go through cutting, assembly, inspection, and packaging steps. If each product had to finish the entire line before the next product started, most stations would spend time idle. If the stations work concurrently on different products, the line can finish products at a steadier rate.

A CPU pipeline works on a similar principle. An instruction is divided into processing stages; at any point in time, each stage may be working on a different instruction. Intermediate values and control signals are stored in **pipeline registers** between stages so the next stage can continue the work in the following cycle.

### Illustrative Five-Stage Pipeline

A common textbook model splits instruction execution into five stages:

| Symbol | Stage | Main Work |
|---|---|---|
| IF | Instruction Fetch | Fetch the instruction code from cache or the memory system and update the instruction address |
| ID | Instruction Decode / Register Read | Decode the instruction, identify operands, and read registers |
| EX | Execute / Address Calculation | Perform ALU operations, compute effective addresses, or evaluate branch conditions |
| MEM | Memory Access | Read or write data through the memory system if required by the instruction |
| WB | Write Back | Write the result back to the destination register if the instruction produces a result to be written |

~~~mermaid
flowchart LR
    IF["IF<br/>Instruction fetch"] --> R1[("Pipeline register")]
    R1 --> ID["ID<br/>Decode and register read"]
    ID --> R2[("Pipeline register")]
    R2 --> EX["EX<br/>ALU / Address calc"]
    EX --> R3[("Pipeline register")]
    R3 --> MEM["MEM<br/>Memory access"]
    MEM --> R4[("Pipeline register")]
    R4 --> WB["WB<br/>Write back"]
~~~

This is an illustrative model, not a mandatory structure for all CPUs. Real processors may have fewer or more stages, split one stage into multiple parts, merge some tasks, or use separate execution paths for integer, floating-point, vector, and memory operations.

Not every instruction uses all stages in the same way. For example, an instruction adding two registers may not need to read data from RAM in the MEM stage; a load instruction needs to access memory; a branch instruction may need to determine the target address and jump condition. Still, in a simple pipeline, instructions pass through the corresponding stage slots, possibly with some slots performing no useful work.

### How Do Instructions Overlap?

Suppose there are four independent instructions and a five-stage pipeline. The table below represents an ideal pipeline where each stage takes one cycle and there are no conflicts or stalls.

| Instruction / Cycle | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| I1 | IF | ID | EX | MEM | WB |  |  |  |
| I2 |  | IF | ID | EX | MEM | WB |  |  |
| I3 |  |  | IF | ID | EX | MEM | WB |  |
| I4 |  |  |  | IF | ID | EX | MEM | WB |

In cycle 1, instruction I1 is in the IF stage. In cycle 2, I1 moves to ID while I2 begins IF. From cycle 5 onward, the pipeline has instructions in all stages; each subsequent cycle can complete one instruction and accept a new instruction.

Note that at cycle 5, the CPU does not complete five instructions. It completes the first instruction, while four other instructions are still in different stages. Once the pipeline is full, the ideal completion rate is one instruction per cycle for a *single-issue* pipeline.

## Latency and Throughput: Two Different Metrics

### Latency

The latency of an instruction is the time interval from when the instruction starts being processed until its result is completed according to the chosen measurement point. In a five-stage pipeline, if each stage takes one cycle and there are no stalls, an instruction needs to pass through five cycles to reach WB.

If the clock period is 1 ns, the pipeline latency of the instruction in this model is approximately 5 ns. This latency does not mean the CPU must wait 5 ns before starting the next instruction: the following instruction can start in cycle 2.

Latency can be measured at several scopes:

- **Instruction latency:** from when an instruction enters the pipeline until its result is ready.
- **Operation latency:** the time from when input operands are ready until the operation's result is ready. Different operations can have different latencies.
- **Dependency latency:** the time a consuming instruction must wait for the result of a producing instruction.
- **Program or request latency:** the time from when a task starts until all work at the application level completes.

When comparing two CPUs, you must specify which latency is being discussed. The latency of an integer addition cannot substitute for RAM access latency or the completion time of a network request.

### Throughput

Throughput measures the amount of work completed per unit of time. With an ideal single-issue pipeline, after the fill phase, the CPU can complete one instruction per cycle.

If the clock period is 1 ns, the ideal throughput after the pipeline is full is:

\[
\text{Throughput} = \frac{1\ \text{instruction}}{1\ \text{ns}}
= 10^9\ \text{instructions/second}
\]

This is the instruction throughput of a hypothetical model, not an actual performance figure for a specific CPU. Real CPUs can be limited by data dependencies, cache misses, branches, execution resources, and many other factors.

Throughput can be measured at multiple levels:

- instructions completed per second;
- arithmetic operations completed per second;
- bytes transferred or processed per second;
- application requests completed per second.

Two systems can have the same throughput yet different latencies. Conversely, a system with low per-task latency can still have low throughput if it can only process a few tasks concurrently.

### Visual Comparison

~~~mermaid
flowchart TD
    subgraph LAT["Latency of one instruction"]
        A["Start I1"] --> B["IF"] --> C["ID"] --> D["EX"] --> E["MEM"] --> F["WB"] --> G["I1 completes"]
    end
    subgraph THR["Throughput after pipeline is full"]
        H["Cycle n: I1 completes"]
        I["Cycle n+1: I2 completes"]
        J["Cycle n+2: I3 completes"]
        H --> I --> J
    end
~~~

Latency looks at the journey of a single instruction. Throughput looks at the completion rate of multiple instructions over an interval. Pipelining primarily increases overlap to improve throughput.

## Calculating Pipeline Performance

To quantify this, consider a pipeline with \(k\) stages. Let \(t_i\) be the processing time of the \(i\)-th stage, and \(t_r\) be the overhead time due to pipeline registers, setup, signal propagation, and timing constraints.

The pipeline clock period must be long enough for the slowest stage to finish:

\[
T_{\text{cycle}} \geq \max(t_1,t_2,\ldots,t_k) + t_r
\]

In an ideal model assuming balanced stages, each stage taking one cycle, no stalls, and the pipeline processing one instruction per cycle once full:

- One instruction needs approximately \(k\) cycles to traverse the pipeline.
- \(N\) instructions need \(k + N - 1\) cycles to complete in total.
- Maximum steady-state throughput is one instruction per cycle.

Time to complete \(N\) instructions:

\[
T_{\text{pipeline}} = (k + N - 1)T_{\text{cycle}}
\]

Without pipelining, if one instruction must go through all \(k\) stages sequentially with the same ideal stage duration \(T_{\text{cycle}}\), the time for \(N\) instructions is:

\[
T_{\text{non-pipeline}} = N \cdot k \cdot T_{\text{cycle}}
\]

Ideal speedup factor:

\[
S = \frac{T_{\text{non-pipeline}}}{T_{\text{pipeline}}}
= \frac{Nk}{N+k-1}
\]

When \(N\) is very large, this factor approaches \(k\). This shows that a \(k\)-stage pipeline can approach a \(k\)-fold throughput increase over sequential processing in the ideal model. In practice, pipeline register overhead, stage imbalance, and stalls make the speedup lower.

### Numerical Example: Five-Stage Pipeline

Suppose a processor has five stages IF, ID, EX, MEM, and WB. Each stage takes one 1 ns cycle. Ignoring all stalls and overhead:

- Latency of one instruction: \(5 \times 1 = 5\) ns.
- Steady-state throughput: \(1 / 1 = 1\) billion instructions per second.
- For 8 instructions, the pipeline needs \(5 + 8 - 1 = 12\) cycles, equivalent to 12 ns.
- If processed sequentially, 8 instructions need \(8 \times 5 = 40\) cycles, equivalent to 40 ns.

\[
S = \frac{40}{12} \approx 3.33
\]

The pipeline completes the sequence of eight instructions about 3.33 times faster in the ideal example. However, the latency of the first instruction is still five cycles. The pipeline increases the completion rate of the entire sequence; it does not make the first instruction pass through five stages in a single cycle.

### Pipelining Does Not Necessarily Reduce Latency

If a task requires five sequential steps, the pipeline must still send that task through five stages. Splitting steps into shorter cycles may allow a higher clock frequency, but an instruction may require more cycles to finish. Pipeline register overhead and inter-stage data transfer can also increase actual latency.

The following situations can occur:

- **Throughput increases, latency stays nearly the same:** common when dividing a long processing path into balanced stages.
- **Throughput increases, latency increases:** a deeper pipeline allows a shorter cycle, but an instruction must traverse more stages and registers.
- **Throughput drops due to stalls:** the pipeline cannot admit a new instruction every cycle or cannot complete instructions at the ideal pace.
- **Latency drops without a corresponding throughput increase:** can happen when a specific operation is individually optimized, while overall resources or work intake capacity remain unchanged.

One should not conclude a CPU is faster solely because it has a higher clock frequency or a deeper pipeline. Latency, throughput, instruction set, workload, and resource utilization efficiency must all be considered.

## Pipeline Hazards: What Makes the Pipeline Wait?

In an ideal pipeline, each stage can accept new work every cycle. However, instructions in a program have dependencies and share resources. A situation that prevents the pipeline from advancing on the ideal schedule is called a **hazard**.

Three groups of hazards are commonly taught: structural, data, and control.

### 1. Structural Hazard — Hardware Resource Conflict

A structural hazard occurs when two stages need the same hardware resource at the same time, and that resource cannot serve both.

For example, if a CPU uses a single memory for both instruction fetch in IF and data read in MEM, a load instruction can contend for the access port with another instruction needing to fetch code. A design using separate instruction and data caches can reduce this kind of conflict at the cache level close to the CPU.

Common mitigations:

- duplicate or separate resources, such as using separate instruction and data access paths;
- design memory or cache with multiple access ports;
- schedule execution to avoid conflicts when possible;
- insert wait cycles (stalls) if hardware or scheduling cannot resolve it.

Duplicating resources can increase chip area, power, and complexity. Therefore, architects must balance throughput gains against hardware cost.

### 2. Data Hazard — Data Dependency

A data hazard appears when an instruction needs data produced by another instruction, and the data is not yet ready at the time it is needed.

Example:

~~~asm
ADD R1, R2, R3    ; R1 = R2 + R3
SUB R4, R1, R5    ; needs the value of R1 just produced
~~~

The SUB instruction depends on the result of ADD. If SUB reads R1 before ADD writes the result back to the register, it might use the stale value.

Several forms of dependencies:

- **RAW (Read After Write):** a later instruction reads a value before an earlier instruction writes the new value. This is a true data dependency.
- **WAR (Write After Read):** a later instruction writes to a location before an earlier instruction reads the old value.
- **WAW (Write After Write):** two instructions write to the same location, and write ordering could alter the final result.

In a simple pipeline with in-order issue and in-order write-back, RAW is typically the primary hazard observed; WAR and WAW are generally avoided by that pipeline organization. In out-of-order issue/completion CPUs, WAR and WAW can appear as register-name dependencies and are handled via register renaming.

**Forwarding / bypassing** transfers a result directly from a later stage back to the stage needing the operand, rather than waiting for the result to be written and read back from the register file. As a result, many RAW dependencies can be resolved without stalling the pipeline.

~~~mermaid
flowchart LR
    A["ADD<br/>Produces R1 result"] --> B["Forwarding path"]
    B --> C["SUB<br/>Uses R1 at ALU input"]
    A -. "write register at WB" .-> D[("Register file")]
~~~

Forwarding does not solve every dependency. A classic example is a dependency immediately following a load instruction:

~~~asm
LOAD R1, [R2]     ; value only ready after memory read
ADD  R3, R1, R4   ; needs R1 immediately at EX stage
~~~

If LOAD data is only available after the MEM stage, ADD's operand might not be ready in the needed cycle. The CPU must insert one or more bubbles (empty slots in the pipeline), or delay the dependent instruction. The exact number of stall cycles depends on the pipeline, forwarding paths, and memory latency.

### 3. Control Hazard — Control Flow Dependency

A control hazard occurs when the CPU does not yet know for sure whether the next instruction to fetch is the sequential instruction or the target address of a branch.

Example:

~~~asm
CMP R1, R2
BEQ equal_label
ADD R3, R3, #1
equal_label:
~~~

When encountering a conditional branch, the CPU needs the comparison result to determine whether to jump to equal_label or continue to the next sequential instruction. If the CPU has already fetched instructions after the branch based on a wrong prediction, those instructions do not belong to the correct execution stream and must be removed from the pipeline.

Techniques to reduce the impact of control hazards:

- **Early branch resolution:** compute the branch condition or target address at an earlier stage when the design permits.
- **Branch prediction:** predict whether the branch will be taken or not and predict the target address.
- **Speculative execution:** continue processing instructions along the predicted path before knowing the branch outcome for certain.
- **Pipeline flush:** discard instructions currently in the pipeline that are no longer valid, such as instructions fetched on a mispredicted branch or instructions following an exception.
- **Instruction scheduling:** the compiler or hardware schedules independent instructions into useful slots if program semantics allow.

Correct prediction lets the pipeline keep running with minimal disruption. Misprediction incurs a branch misprediction penalty: the CPU must discard the wrong work and refill the correct instruction stream. The deeper the pipeline, the larger the number of stages that may need to be redone, depending on where branches are resolved.

## Stall, Bubble, and Flush

These three terms frequently appear when describing hazards:

- **Stall:** pausing part or all of the pipeline to wait for a required condition. Later instructions may be held back and prevented from advancing to the next stage.
- **Bubble:** an empty slot introduced into the pipeline, equivalent to one cycle with no useful instruction in that stage. A bubble is typically the result of a stall.
- **Flush:** removing instructions currently in the pipeline that are no longer valid, such as instructions fetched along a mispredicted branch or after an exception.

Example illustrating a bubble in the pipeline:

| Cycle | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| LOAD | IF | ID | EX | MEM | WB |  |  |
| Dependent ADD |  | IF | ID | ID (stall) | EX | MEM | WB |
| Next instruction |  |  | IF | wait | IF | ID | EX |

The table depicts only an illustrative layout. Actual pipelines may hold the PC, freeze certain pipeline registers, and insert bubbles at different locations depending on the design.

## Metrics Related to CPU Performance

Latency and throughput are not the only two metrics. When evaluating a CPU, multiple quantities must be combined:

| Metric | Meaning | How to Interpret |
|---|---|---|
| Clock frequency | Number of cycles per second | High frequency shortens the cycle period, but does not by itself guarantee higher performance |
| Clock period | Duration of one cycle | Usually the reciprocal of frequency |
| CPI (Cycles Per Instruction) | Average number of cycles per instruction | Depends on workload, pipeline, cache, and hazards |
| IPC (Instructions Per Cycle) | Average instructions completed per cycle | Instruction throughput measured per cycle |
| Latency | Time for one task to complete | Start and end points must be clearly defined |
| Throughput | Number of tasks completed per second | Reflects sustained or concurrent processing capability |

For a given processor and workload, CPU execution time is commonly modeled as:

\[
T_{\text{CPU}} = I \times CPI \times T_{\text{cycle}}
\]

Where:

- \(I\) is the number of instructions executed;
- \(CPI\) is the average cycles per instruction;
- \(T_{\text{cycle}}\) is the duration of one cycle.

Since \(f = 1/T_{\text{cycle}}\), average instruction throughput can be written as:

\[
\text{Instruction throughput} = \frac{f}{CPI}
= IPC \times f
\]

With an ideal single-issue pipeline, CPI approaches 1 when there are enough independent instructions and no stalls. With a multiple-issue (superscalar) CPU, IPC can be greater than 1 because the CPU can complete multiple instructions in one cycle. However, actual IPC depends on program parallelism and hardware limits.

A way to estimate CPI in a simple model:

\[
CPI_{\text{actual}} = CPI_{\text{base}} + CPI_{\text{stall}}
\]

Here, \(CPI_{\text{base}}\) is the base cost without stalls; \(CPI_{\text{stall}}\) is the average wait cycles normalized per instruction. This model is useful for analyzing the impact of cache misses, data dependencies, and branch mispredictions, though it cannot fully describe every out-of-order or superscalar CPU.

## Deep Pipelines, Superscalar, and Out-of-Order Execution

Pipelining is a way to split work into stages and overlap instructions. It must be distinguished from several other techniques that often appear alongside it in modern CPUs.

### Deep Pipeline

A deep pipeline divides execution into many smaller stages. Shorter stages can allow a shorter clock period and higher frequency. However:

- each instruction must pass through more stages;
- pipeline registers increase die area and power consumption;
- synchronization and inter-stage signal propagation overhead increases;
- mispredicted branches can waste more work;
- data dependencies and cache misses can still cause stalls.

Therefore, increasing the number of stages does not mean actual throughput increases linearly. Appropriate depth depends on manufacturing technology, circuit design, workload, and power targets.

### Superscalar — Multiple Issue

A superscalar CPU can issue or complete multiple instructions in one cycle using multiple execution units. For example, in one cycle, a CPU might perform an integer addition and a data load if the instructions are independent and appropriate resources are ready.

An ideal single-issue pipeline can reach one instruction per cycle once full. A superscalar CPU can achieve more than one instruction per cycle. However, that depends on the number of independent instructions, instruction fetch/decode bandwidth, number of execution units, and data dependencies.

### Out-of-Order Execution

An out-of-order CPU can execute a ready instruction ahead of an earlier instruction waiting for data, provided the final architectural result still follows program semantics. This mechanism helps utilize execution units while waiting on caches or dependent data.

To preserve correct results, CPUs commonly use structures such as instruction queues, register alias/renaming tables, schedulers, and a reorder buffer. Many designs perform architectural retirement/commit in order to handle exceptions and maintain consistent program state.

### SMT — Simultaneous Multithreading

SMT (Simultaneous Multithreading) allows a CPU core to draw instructions from multiple software threads to utilize idle resources. SMT can improve overall throughput when one thread does not fully utilize the core's resources. However, threads can contend for caches, issue ports, and execution units. SMT does not automatically reduce the latency of individual instructions.

## Pipelining and Memory Locality

A pipeline can stall when a stage needs data from memory and the data is not ready. Because CPU speed and RAM latency differ substantially, caches play a critical role in sustaining pipeline flow.

When data is in the cache, load operations can finish faster and cause fewer stalls. On a cache miss, the CPU must wait for data from a lower memory level, unless it can execute other independent instructions to hide the latency.

Two forms of locality are commonly exploited:

- **Temporal locality:** data or instructions recently used are likely to be used again soon.
- **Spatial locality:** data or instructions near a recently accessed location are likely to be used soon.

For example, sequential array traversal usually exploits spatial locality better than accessing scattered elements. Compilers can optimize access order and CPUs can prefetch data to reduce wait times. Even so, these techniques do not completely eliminate memory latency.

## Optimizing Programs for Latency and Throughput

Optimization goals depend on the type of application:

- For interactive applications, the response time of a single request is often critical. Low latency makes the interface responsive.
- For batch processing, overall throughput can be more important than the completion time of each individual item.
- For real-time systems, average latency, tail latency, and completion deadlines all matter.
- For systems serving many connections, request/second throughput and latency under high load are both important.

Several ways to improve pipeline efficiency at the program level:

1. **Reduce unnecessary data dependencies:** arrange computations so independent instructions can execute with overlap.
2. **Make good use of registers:** keep frequently used data in registers to reduce memory accesses.
3. **Organize sequential memory accesses:** improve cache hits and prefetching.
4. **Reduce hard-to-predict branches:** use control structures suited to the data and workload, but only when program results are unchanged.
5. **Measure on real workloads:** use profilers and performance counters to find bottlenecks rather than inferring solely from pipeline depth or CPU frequency.

Optimizing for throughput can increase resource utilization or the latency of an individual task. Conversely, prioritizing latency for a single request can reduce batching or concurrency opportunities. Measurement targets should be chosen based on system requirements.

## Common Misconceptions

- **"Pipelining makes a single instruction finish faster by the number of stages."** An instruction still has to pass through the stages. The main benefit is overlapping multiple instructions to increase throughput.
- **"A five-stage pipeline completes five instructions per cycle."** In a single-issue pipeline, the ideal target is one instruction per cycle after the pipeline is full.
- **"Latency and throughput are the same quantity."** Latency measures the time to complete one task; throughput measures the number of tasks completed over a period of time.
- **"Increasing frequency always makes programs faster."** CPI, stalls, cache misses, branches, and power limits also affect execution time.
- **"Forwarding eliminates all data hazards."** Forwarding only handles dependencies where the result is ready at a point that can be bypassed; load-use dependencies or long-latency operations may still require stalls.
- **"Out-of-order CPUs change program results."** The CPU must preserve architectural semantics, even though internal execution order may differ from program order.
- **"High throughput always means low latency."** A system can process many requests per second while each individual request still waits a long time, especially under high load or long queues.

## Takeaways

Pipelining splits instruction execution into multiple stages and allows different stages to process different instructions simultaneously. In an ideal single-issue pipeline with \(k\) stages, one instruction takes roughly \(k\) cycles to traverse the pipeline, yet once full, the CPU can complete one instruction per cycle.

**Latency** measures the time a task takes to complete; **throughput** measures the number of tasks completed per unit time. Pipelining primarily improves throughput by overlapping work. Structural hazards, data hazards, control hazards, cache misses, and stalls make real performance lower than the ideal model. When evaluating a CPU, combine latency, throughput, CPI, IPC, clock frequency, and actual workloads to understand in what aspect a system is fast.
