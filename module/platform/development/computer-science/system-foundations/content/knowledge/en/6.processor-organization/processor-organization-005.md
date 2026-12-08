# Multiple-Issue Execution and Out-of-Order Execution

A modern processor can start or complete multiple instructions per cycle while also executing a later instruction before an earlier instruction finishes. These two capabilities help the CPU exploit **instruction-level parallelism (ILP)** — parallelism among instructions within a single program thread. However, the CPU must still preserve the results observed by the program according to the instruction set's semantics.

This lesson belongs to the **Processor Organization** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. The content connects pipelining, hazards, registers, ALUs, caches, compilers, and operating systems to explain how CPUs increase throughput. Once you understand superscalar and out-of-order execution, you can read pipeline diagrams, distinguish true dependencies from name dependencies, explain register renaming and the reorder buffer, and see why a CPU can execute internally out of order yet still commit results accurately.

After this lesson, you will be able to:

- Distinguish scalar, superscalar, multiple issue, out-of-order execution, and SMT.
- Explain IPC, CPI, issue width, and throughput limits.
- Describe front-end, rename, dispatch, issue, execute, writeback, and retire stages.
- Analyze RAW, WAR, WAW, and how register renaming eliminates false dependencies.
- Explain reservation stations, schedulers, physical register files, and reorder buffers.
- Describe how the CPU detects memory dependencies and performs speculative execution.
- Explain why in-order retirement supports precise exceptions.
- Identify limits imposed by resources, instruction windows, caches, branches, and power.

## 1. From Pipelining to Multiple Issue

Pipelining splits executing an instruction into multiple stages. In steady-state operation, the CPU can process different parts of multiple instructions at the same time. With a scalar pipeline, each cycle typically issues at most one instruction. To increase throughput further, a CPU can have multiple processing paths and issue multiple instructions per cycle.

### 1.1. Scalar Pipeline

In a simple scalar pipeline, each cycle the front-end admits at most one new instruction into the pipeline:

```text
Cycle:   1    2    3    4    5    6    7
I1:      IF   ID   EX   MEM  WB
I2:           IF   ID   EX   MEM  WB
I3:                IF   ID   EX   MEM  WB
I4:                     IF   ID   EX   MEM
```

When the pipeline is full and stall-free, one instruction can complete each cycle. An individual instruction still takes multiple cycles; a throughput of one instruction/cycle does not mean an instruction's latency is just one cycle.

### 1.2. Superscalar and Multiple Issue

**Superscalar** is a CPU organization capable of issuing multiple instructions from a single instruction stream in the same cycle to multiple execution units. A CPU with an issue width of 2 (*2-wide*) can issue up to two instructions per cycle; a 4-wide CPU can issue up to four instructions under suitable conditions.

```text
Scalar CPU:
  each cycle -> at most 1 instruction issued

4-wide CPU:
  each cycle -> at most 4 instructions issued
                   |       |       |       |
                  ALU     ALU     Load    Branch
```

This is a design upper bound of the front-end or issue stage. The CPU does not always issue that full number of instructions: the program stream may lack independent instructions, instructions may be waiting for operands, branches may not yet be predicted correctly, or execution units may be busy.

### 1.3. Multiple Issue Does Not Mean Multiple Cores

One superscalar core issues multiple instructions from a single stream or hardware context in the same cycle. Multi-core has multiple independent cores, each able to run one or more threads. These are two different levels of parallelism:

| Way to Increase Parallelism | Unit of Parallelism | Example |
| --- | --- | --- |
| Instruction-level parallelism | Instructions within a thread | One core issues 4 instructions/cycle |
| Thread-level parallelism | Execution threads | Multiple cores run multiple threads |
| Data-level parallelism | Multiple data elements | SIMD/vector processes multiple elements in one instruction |

A processor can combine superscalar, SIMD, multiple cores, and SMT.

## 2. IPC, CPI, and Issue Width

Two quantities commonly used to describe throughput:

- **IPC (instructions per cycle):** average number of instructions completed or retired per cycle, depending on measurement convention.
- **CPI (cycles per instruction):** average number of cycles per instruction.

When using the same instruction set and measurement interval, if IPC and CPI are defined consistently, they are reciprocals:

```text
IPC = Instructions / Cycles
CPI = Cycles / Instructions
IPC = 1 / CPI
```

A scalar CPU can achieve an IPC near 1 over an ideal execution segment. A superscalar CPU can achieve IPC greater than 1 by completing multiple instructions per cycle. Average IPC does not necessarily equal issue width; a 4-wide CPU might only reach an IPC of 1.2 on a workload with many dependencies or cache misses. In practice, IPC is often measured by retired instructions; issue width, decode width, and retire width are separate limits, though many designs pick related values.

### 2.1. IPC Calculation Example

Suppose a program segment completes 600 million instructions in 300 million cycles:

```text
IPC = 600 / 300 = 2 instructions/cycle
CPI = 300 / 600 = 0.5 cycles/instruction
```

This result indicates that on average two instructions completed per cycle during the measured segment. It does not mean every cycle completed exactly two instructions; some cycles may complete zero instructions and others three or four.

### 2.2. Issue Width Is Only One Limit

For a CPU with issue width W, the front-end cannot issue more than W instructions in one cycle by that definition. Retired instruction throughput also depends on retire width and the ability to keep enough completed instructions in the ROB. In a simple model sharing the same issue/retire limit W, average IPC cannot exceed W. Many other constraints can push IPC lower:

- The front-end fails to fetch/decode enough instructions.
- Branch mispredictions waste speculative work.
- Instructions with RAW dependencies lack operands yet.
- Suitable execution units are busy.
- Loads wait for cache or memory.
- The instruction window and reorder buffer are full.
- Limits on physical registers, register file ports, or internal bandwidth.

Therefore, widening issue width without addressing remaining bottlenecks may yield little benefit.

### 2.3. Latency and Throughput

**Latency** is the time an operation takes to produce a result; **throughput** is the rate at which a hardware unit can accept or complete consecutive operations. For example, a multiplier unit with a 4-cycle latency but a 1-cycle initiation interval can start a new multiplication every cycle even though each multiplication takes four cycles to produce its result.

A superscalar CPU exploits parallelism by having multiple operations in different stages simultaneously while dispatching them to appropriate execution units.

## 3. Two Design Dimensions: In-Order vs. Out-of-Order Issue

**Multiple issue** answers how many instructions the CPU can issue per cycle. **Out-of-order execution (OoO)** answers whether the CPU can choose to execute a later instruction ahead of an earlier waiting instruction. These are related properties, not identical ones.

| Design | Instruction Issue | Instruction Execution | Characteristics |
| --- | --- | --- | --- |
| Scalar in-order | In order, at most one instruction | In order | Simple, minimal scheduling hardware |
| Superscalar in-order | Multiple instructions in program order | Does not schedule later instructions past an earlier blocked instruction | Exploits parallelism but can suffer head-of-line blocking |
| Superscalar out-of-order | Multiple instructions renamed/dispatched in program order | Picks ready instructions, can bypass waiting instructions | Increases ILP exploitation, more complex hardware |

An OoO core does not have to be 4-wide; it can be scalar or multiple-issue. In modern high-performance CPUs, superscalar and OoO are typically combined.

### 3.1. The Head-of-Line Blocking Problem

Consider the instruction sequence:

```text
I1: LOAD R1, [R2]       ; waiting for data from cache/memory
I2: ADD  R3, R4, R5     ; independent of I1
I3: XOR  R6, R7, R8     ; independent of I1 and I2
```

If I1 suffers a cache miss, a simple in-order pipeline may have to stall subsequent instructions even though I2 and I3 already have all their operands. This is a form of **head-of-line blocking**: the instruction at the head of the queue blocks progress of independent instructions behind it.

An OoO CPU can let I1 wait for data while selecting I2 and I3 to execute when suitable resources are free. The results of I2/I3 are held in internal structures until they are allowed to commit in program order.

## 4. Stages of an Out-of-Order CPU

Stage names and boundaries vary across microarchitectures. A general model typically includes:

1. **Fetch:** fetches instructions from the instruction cache or instruction memory, typically guided by branch prediction.
2. **Decode:** decodes opcodes, operand types, and required resources.
3. **Rename:** maps architectural registers to physical registers to eliminate name dependencies.
4. **Dispatch:** places micro-ops/instructions into queues, reservation stations, or schedulers, and allocates entries in the reorder buffer.
5. **Issue / Select:** selects instructions that have all operands and execution resources ready.
6. **Execute:** performs arithmetic, address calculation, load/store, or branch evaluation.
7. **Writeback / Complete:** writes results into physical registers or result structures, waking up dependent instructions.
8. **Retire / Commit:** updates architectural state in program order once instructions are complete and safe to commit.

```mermaid
flowchart LR
    A["Fetch"] --> B["Decode"]
    B --> C["Rename"]
    C --> D["Dispatch<br/>ROB + queues"]
    D --> E["Issue / Select<br/>operands ready"]
    E --> F["Execute"]
    F --> G["Writeback / Complete"]
    G --> H["Retire / Commit<br/>in program order"]
    G -. "wake dependents" .-> E
    F -. "branch/memory speculation" .-> D
```

In real CPUs, stages can be subdivided, repeated, or run in parallel. An instruction may be decoded into multiple micro-ops; micro-ops are scheduled and executed, and architectural state is updated according to the microarchitecture's mechanisms.

### 4.1. Front-End and Back-End

The **front-end** supplies the instruction stream: fetching, branch prediction, decoding, and potentially delivering micro-ops from a decoded instruction cache. If the front-end cannot supply enough instructions, downstream execution units suffer *starvation*.

The **back-end** manages dependencies, resources, and execution: renaming, dispatch, issue, execution, writeback, and retirement. The back-end needs enough independent instructions in the window to keep execution units busy.

### 4.2. Difference Between Dispatch and Issue

Dispatch is typically the step of placing decoded/renamed instructions into scheduling structures and allocating required resources. Issue is the moment the scheduler selects ready instructions to send to execution units. Some texts or architectures use these terms differently; when reading a CPU diagram, check the specific definitions.

A dispatched instruction may sit in a queue for multiple cycles before issue because it is still waiting for operands or an execution unit.

## 5. Data Dependencies and Register Renaming

To execute multiple instructions concurrently or out of order, the CPU must distinguish true dependencies from dependencies that arise solely because instructions reuse the same register names.

### 5.1. RAW — Read After Write

RAW is a true data dependency: a later instruction reads a value produced by an earlier instruction.

```text
I1: ADD R1, R2, R3
I2: SUB R4, R1, R5
```

I2 needs the R1 result from I1. Even if the CPU renames registers, I2 must wait for that result. This dependency cannot be eliminated if correct semantics are to be preserved.

### 5.2. WAR — Write After Read

WAR is a name dependency (*anti-dependency*): an earlier instruction needs to read the old value of a register before a later instruction writes a new value to the same register name.

```text
I1: ADD R4, R1, R5    ; reads old R1
I2: MUL R1, R2, R3    ; writes new R1
```

If I2 executes and writes before I1 reads the old value, I1's result can be wrong. This is not a true data dependency; it arises because two value versions share the name R1.

### 5.3. WAW — Write After Write

WAW is a name dependency (*output dependency*): two instructions write to the same register, and the write order must match program order.

```text
I1: MUL R1, R2, R3    ; has long latency
I2: ADD R1, R4, R5    ; newer result in program order
```

If I2 writes R1 first and then I1 finishes late and overwrites it, the final state will be wrong. Register renaming gives each write its own physical destination, so there is no contention over the same architectural name.

### 5.4. Renaming Architectural Registers to Physical Registers

A CPU has a set of architectural registers exposed to programs by the ISA, such as R1, R2. Internally, the CPU can have many more **physical registers**. The renamer maintains a mapping table from architectural names to their current physical version.

Example:

```text
I1: ADD R1, R2, R3
I2: MUL R1, R4, R5
I3: SUB R6, R1, R7

After rename:
I1 writes R1 -> P10
I2 writes R1 -> P11
I3 reads  R1 -> P11
```

I1 and I2 write to two different physical registers, eliminating WAW. I3 reads the latest version of R1 at its program point, namely P11. The RAW relationship between I2 and I3 still exists.

### 5.5. Why Does Renaming Eliminate WAR/WAW?

Each write instruction allocates a new physical version. Read instructions bind to the version active at rename time. Therefore:

- An instruction reading the old value retains a reference to the old physical register, even if a later instruction creates a new version.
- Two instructions writing the same architectural name do not overwrite the same physical register.
- Truly dependent instructions still reference the exact version they need.

Register renaming eliminates WAR/WAW name dependencies; it does not remove RAW data dependencies and does not by itself resolve dependencies across memory addresses.

## 6. Scheduler, Reservation Stations, and Tomasulo

An OoO CPU needs to track which instructions are ready, which are waiting for results, and which execution units can accept work. Scheduling hardware performs this using queues, reservation stations, or equivalent scheduler structures.

### 6.1. Reservation Stations

A **reservation station** holds information about instructions awaiting issue, including the operation type, ready operands, and tags identifying unready sources. When an earlier instruction's result is broadcast, waiting entries can recognize it and update their operand status.

Example:

```text
I1: ADD R1, R2, R3      ; waiting for R2
I2: XOR R4, R5, R6      ; operands ready
I3: MUL R7, R1, R8      ; waiting for R1 result from I1

The scheduler can issue I2 first,
while I1 and I3 still wait for data.
```

Once I1 receives R2 and finishes executing, the R1 result is written to the physical destination and readiness information is propagated to dependent instructions such as I3.

### 6.2. Tomasulo's Algorithm

Tomasulo's algorithm is a classic design for exploiting OoO execution:

- Uses reservation stations to hold instructions waiting for resources/operands.
- Tracks unready sources via tags rather than forcing instructions to wait to read registers immediately.
- Broadcasts results so dependent instructions receive values when ready.
- Uses register renaming to avoid certain name dependencies.

The textbook description uses a **Common Data Bus (CDB)** to broadcast results and tags to reservation stations. Modern CPUs typically use bypass networks, wakeup/select logic, and physical register files rather than a single shared bus; the core idea remains notifying waiting instructions of results.

### 6.3. Wakeup and Select

A scheduler typically performs two tasks:

1. **Wakeup:** marks operands as ready when the source result is broadcast.
2. **Select:** chooses one or more instructions that have all operands ready and a suitable execution unit available.

If multiple instructions become ready simultaneously while execution ports are limited, the scheduler must choose based on priority policy, instruction age, or resource type. Hence, having "operands ready" does not guarantee an instruction issues in that exact cycle.

## 7. Reorder Buffer and In-Order Retirement

Out-of-order execution can cause later instructions to finish before earlier ones. If results were written directly to architectural state upon completion, a mispredicted instruction or a faulting instruction could leave unrecoverable state. CPUs use **in-order retirement/commit** to make results visible in program order.

### 7.1. Reorder Buffer (ROB)

The **reorder buffer** stores the state of instructions that have been dispatched but not yet retired. Each entry typically tracks information such as:

- The corresponding instruction or micro-op.
- Destination and completion status.
- The result or a reference to a physical register.
- Exception status or branch misprediction status.
- Information needed to commit or squash the instruction.

Instructions can complete in any permitted order, but the ROB retires from the head of the queue in program order. The instruction at the ROB head only retires once it has finished and has no condition requiring cancellation.

### 7.2. Example: Out-of-Order Completion, In-Order Commit

```text
Program order:
I1: LOAD R1, [address]   ; cache miss
I2: ADD  R2, R3, R4      ; fast
I3: XOR  R5, R6, R7      ; fast

Completion order:
I2 complete
I3 complete
I1 complete

Retirement order:
I1 -> I2 -> I3
```

I2 and I3 can execute while I1 waits for data. Their results are kept in physical registers/ROB. However, architectural state is only updated in the order I1, I2, I3. If I1 raises an exception, the CPU can stop at I1 and avoid exposing the results of I2/I3.

### 7.3. Commit and Resource Reclamation

When an instruction retires:

- Its result becomes committed architectural state according to ISA rules.
- The rename map is updated or the old version is marked eligible for reclamation depending on the design.
- The ROB entry is reclaimed.
- A store can transition from speculative state to a store buffer to await writing to cache/memory in an order allowed by the ISA.

Exact details of updating the rename map and freeing physical registers vary by microarchitecture; do not assume all CPUs use the same ROB/physical register scheme.

Retiring a store does not necessarily mean all other cores see the new data immediately. A store buffer may hold the store after the instruction retires; when the store becomes visible to other cores also follows the architecture's memory model, coherence protocol, and ordering constraints.

### 7.4. Precise Exceptions

**Precise exceptions** mean that when the CPU reports an exception, architectural state can be observed as if all instructions before the faulting instruction had completed, while the faulting instruction and all subsequent ones had not committed. The ROB supports this because the CPU holds temporary results until instructions reach the head of the queue and retire.

If a load instruction causes a page fault, the CPU can discard subsequent speculative results, save necessary state, and transfer control to the handler. After the OS handles the fault, execution can resume according to architectural rules.

## 8. Memory Dependencies and Load/Store Queues

Register renaming resolves name dependencies among architectural registers, but does not by itself resolve dependencies among memory accesses. Two instructions may use different address registers yet ultimately access the same memory location. An OoO CPU must preserve the observable order of load/store operations according to the ISA's memory model.

### 8.1. Dependencies Between Stores and Loads

Consider:

```text
I1: STORE [R2], R1    ; write value R1 to address R2
I2: LOAD  R3, [R4]    ; read data from address R4
```

If R2 and R4 point to the same address, I2 must receive the value written by I1 if program memory order places I1 before I2. If the addresses are not yet computed, the CPU cannot yet know for sure whether the two operations depend on each other.

Common relationships:

- **Store-to-load dependency:** a later load reads the same address written by an earlier store.
- **Load-to-store dependency:** a later store writes an address read by an earlier load; reordering could change the data the load observes.
- **Store-to-store dependency:** two stores to the same address must maintain write order per memory rules.

Addresses may cover a single byte, a word, or a multi-byte region; two operations may partially overlap. The processor must check access sizes and byte ranges, not merely compare starting addresses.

### 8.2. Load Queue and Store Queue

OoO CPUs commonly use structures such as a **load queue** and a **store queue** to track outstanding memory operations:

- The load queue holds info on pending loads, such as computed address, size, execution status, and program order.
- The store queue holds addresses and data of stores; a store may wait until allowed to write to cache/memory under commit rules.
- Dependency-checking logic compares known addresses to detect potentially conflicting loads/stores.

Names and organizations vary across microarchitectures. Some CPUs merge these structures or use a memory order buffer and equivalent mechanisms.

### 8.3. Store-to-Load Forwarding

If a load needs to read the exact address written by an earlier store whose data is still sitting in the store queue, the CPU can forward the data directly from the store queue to the load. This mechanism is called **store-to-load forwarding**.

```text
I1: STORE [A], value
I2: LOAD  R1, [A]

Store queue:
  address = A
  data    = value

I2 can receive value from the store queue
instead of waiting for data to be written down to cache.
```

Forwarding only applies when the address, size, and accessed bytes match under the CPU's conditions. If a store and load partially overlap or data is incomplete, the CPU may have to wait or handle it via another mechanism.

### 8.4. Memory Disambiguation and Replay

**Memory disambiguation** is the process of predicting or determining whether loads/stores access overlapping memory regions. A CPU can allow a load to execute before knowing all earlier store addresses for certain in order to boost parallelism.

If it is later discovered that the load read out of order relative to an earlier store, the CPU must roll back the affected speculative state and re-execute the load or dependent instructions. This mechanism is often called **memory-order violation recovery** or replay.

Early execution improves performance when addresses do not overlap; replay preserves correctness when the initial prediction is wrong. Specific implementations depend on the microarchitecture and memory model.

### 8.5. Memory Ordering and Memory Fences

CPUs and compilers may reorder execution or issuance of certain memory operations when the new order is still permitted by the ISA and language memory models. This improves performance but prevents multithreaded programs from always inferring observed order solely from source-code line order.

A **memory fence/barrier** places ordering constraints between memory operations. A fence does not necessarily force all caches to flush all data to DRAM; it requires relevant operations to be ordered or observed according to rules defined by the ISA.

Conceptual example of publishing data:

```text
Thread A                         Thread B
data = 42                        wait until ready == 1
memory fence                     memory fence
ready = 1                        read data
```

The idea is that data must be published before the ready flag, and the thread reading the flag must observe the data in the order required by the synchronization protocol. This is only a conceptual sketch; real code must use appropriate atomic operations and language memory orders (such as C/C++ acquire/release), rather than relying on an arbitrary fence or unsynchronized plain variables.

C++ example with one writer and one reader:

```cpp
#include <atomic>

int data = 0;
std::atomic<bool> ready{false};

// Writer thread
data = 42;
ready.store(true, std::memory_order_release);

// Reader thread
while (!ready.load(std::memory_order_acquire)) {
}
int observed = data;  // sees 42 after acquire reads true
```

The store-release and load-acquire operations establish a synchronization relationship when the load reads the value stored by the release store. Thus, writing `data` before the release happens-before reading `data` after the acquire. The example assumes `data` is not concurrently written in other ways; if there are multiple writers/readers or complex data lifetimes, a complete synchronization design is needed.

Different ISAs have different memory models. RISC-V allows relatively relaxed access orders and provides the FENCE instruction; x86 has a relatively stronger model for many ordinary accesses yet still has rules that must be clearly understood. Compiler memory barriers and hardware fences are also two related concepts that do not completely substitute for each other.

## 9. Speculative Execution and Branch Prediction

Out-of-order execution is commonly combined with **speculative execution**. The CPU performs work before knowing for certain whether it belongs to the final execution path, holding temporary results until the speculative condition is confirmed.

### 9.1. Why Is Speculation Needed?

A branch instruction may not yet have its outcome when the front-end needs an address to fetch the next instruction. If the CPU stopped completely at every branch, the pipeline and execution units would frequently sit idle. The branch predictor predicts branch direction and target so the front-end can keep fetching instructions.

```text
                 branch
                    |
             branch predictor
               /         \
          taken           not taken
            |                 |
       fetch target       fetch next
               \         /
             branch resolves
                    |
       prediction right or wrong?
```

If the prediction is right, the CPU can keep using the work already done. If the prediction is wrong, the CPU discards uncommitted wrong-path instructions, restores appropriate rename/scheduling state, and fetches from the correct address.

### 9.2. Speculative Results Are Not Yet Architectural State

Speculative instructions can produce results in physical registers or internal structures, but they are not yet retired. When the branch is confirmed, instructions on the right path continue toward commit; instructions on the wrong path are canceled.

The ROB and rename checkpoints help the CPU restore architectural/register-mapping state when needed. Not every microarchitectural action is completely undone: caches, predictors, or internal state may have been affected. This is part of why speculative execution relates to security side-channel issues.

### 9.3. Speculation Also Applies to Loads

A CPU may execute a load before knowing for certain whether earlier stores share the same address, or execute certain operations before a branch condition resolves. If a misprediction is detected, the CPU cancels uncommitted architectural results and may replay operations.

Speculation increases performance when predictions are right, but consumes energy and incurs recovery costs when wrong. It also demands careful design to prevent unauthorized data from becoming observable architectural state.

### 9.4. Precise State Does Not Mean Zero Microarchitectural Impact

In-order retirement guarantees program architectural state conforms to ISA rules. However, a wrong-path instruction may have already altered caches or branch predictors before being canceled. Side channels such as Spectre exploit cache access timing differences to infer information via microarchitectural effects.

Mitigations depend on the specific platform and vulnerability, and may include speculation barriers, prediction restrictions, security domain isolation, microcode updates, or software changes. No single barrier instruction solves all variants.

## 10. Instruction Window and Resource Limits

An OoO CPU can only choose instructions from those already fetched, decoded, and dispatched into internal structures. The set of pending instructions eligible to be scheduled is often called the **instruction window**.

### 10.1. Why Is a Larger Window Helpful?

If an instruction waits on a cache miss, a larger window can hold more trailing instructions so the scheduler can find independent work. This increases the chance of keeping execution units busy.

However, a large window requires:

- More ROB entries, reservation stations, and load/store queues.
- More physical registers and renaming logic.
- More complex wakeup/select circuitry and dependency comparisons.
- More power and silicon area.
- More state to recover upon branch mispredictions or exceptions.

Increasing window size does not speed up every workload. If a program has a long RAW dependency chain or stalls for data without independent instructions, the scheduler cannot invent parallelism from nonexistent work.

### 10.2. Common Bottlenecks

| Bottleneck | Impact | Example |
| --- | --- | --- |
| Front-end bandwidth | Cannot supply enough instructions to back-end | I-cache miss, narrow decode width, branch misprediction |
| Dependency chain | Later instruction must wait for earlier result | A serial chain of additions on the same register |
| Execution port | Multiple instructions contend for the same unit type | Many multiplications with few multipliers |
| Register pressure | Shortage of physical registers or spills needed | Too many simultaneously live values |
| Memory latency/bandwidth | Loads wait on cache/DRAM or bandwidth saturates | Random accesses over a large working set |
| ROB/queue capacity | Cannot dispatch more instructions | ROB fills because oldest instruction has not retired |
| Branch behavior | Flushes and refills instruction stream | Hard-to-predict branches inside a loop |

### 10.3. Dependency Chains and ILP Limits

Not every part of a program can run in parallel. A data dependency chain sets a lower bound on latency; branches and memory accesses reduce opportunities to find independent instructions. This is one manifestation of parallelism limits within a single instruction stream.

Example:

```text
R1 = R1 + 1
R1 = R1 + 1
R1 = R1 + 1
R1 = R1 + 1
```

Each addition needs the value of R1 produced by the previous addition. The CPU cannot execute all four additions concurrently while preserving dependencies. If computations are independent on different registers, the CPU can issue more operations simultaneously.

## 11. Superscalar, SMT, and VLIW

All of these techniques seek to exploit parallelism, but they divide the work of finding independent instructions differently between hardware and software.

### 11.1. Superscalar

A superscalar CPU dynamically analyzes the instruction stream, detects dependencies, and selects multiple suitable instructions to issue in the same cycle. Hardware decides at runtime which instructions are independent and which resources are ready.

The advantage is running general-purpose binaries without requiring the compiler to pack static issue schedules for every cycle. In return, hardware for schedulers, renaming, ROB, and dependency checking is complex.

### 11.2. SMT — Simultaneous Multithreading

**SMT** allows one physical core to maintain the state of multiple hardware threads and select instructions from multiple threads to issue in the same cycle. If one thread is waiting on a cache miss or lacks ready instructions, another thread can use a portion of idle resources.

SMT differs from multi-core:

- Multi-core has multiple physical cores with separate pipelines.
- SMT has multiple thread contexts sharing certain resources within the same core.

```text
Physical core with shared execution units
       /                  \
Thread 0 front-end     Thread 1 front-end
       \                  /
        scheduler / issue
               |
        ALU / Load-Store / SIMD
```

SMT can increase overall throughput, but does not guarantee each individual thread runs faster. Threads compete for caches, execution ports, bandwidth, and buffers; one workload may benefit while another suffers contention.

The diagram merely illustrates two threads feeding work into a shared set of execution units. Depending on the design, the front-end, caches, scheduler, ROB, register file, and queues may be shared, partitioned, or partially duplicated; not every SMT CPU has a completely separate front-end for each thread.

### 11.3. VLIW — Very Long Instruction Word

VLIW packs multiple independent operations into one long instruction word or bundle. The compiler is responsible for analyzing dependencies and scheduling operations into execution slots before the program runs.

Unlike dynamic superscalar:

- VLIW relies heavily on static schedules generated by the compiler.
- Hardware can be simpler in dynamic dependency detection.
- The compiler needs to know resource characteristics and latencies of the target architecture.
- Binaries may depend strongly on microarchitectural configuration; changing resources or latencies may require recompilation.

VLIW does not mean a bundle always holds multiple independent instructions regardless of data. The compiler must still ensure dependencies and resource constraints are not violated.

### 11.4. Comparison Table

| Technique | Primary Place Parallelism Is Found | Instruction Source | Key Point to Remember |
| --- | --- | --- | --- |
| Superscalar | Hardware at runtime | Single instruction stream | Dynamic ILP detection |
| Out-of-order | Hardware at runtime | Single renamed/dispatched stream | Runs ready instructions early, commits in order |
| SMT | Hardware at runtime across threads | Multiple hardware threads | Shares resources within one core |
| VLIW | Compiler ahead of runtime | Bundles containing multiple operations | Issue schedule statically encoded |
| SIMD/vector | Hardware across multiple data elements | Vector instructions | Data parallelism, not multiple independent scalar instructions |

A CPU can combine superscalar, OoO, SMT, and SIMD. VLIW is a different ISA/microarchitectural design choice where the compiler takes on greater scheduling responsibility.

## 12. The Compiler and How Software Exposes ILP

The compiler can schedule independent instructions, unroll loops, vectorize, or keep values in registers to create more parallelism opportunities. An OoO CPU can still schedule dynamically, but machine-code quality affects how many independent instructions the hardware sees.

### 12.1. Dependency Chains vs. Independent Computations

```text
Dependency chain:
  r1 = r1 + 1
  r1 = r1 + 1
  r1 = r1 + 1

Independent work:
  r1 = r1 + 1
  r2 = r2 + 1
  r3 = r3 + 1
```

In the second example, the computations can execute in parallel if resources and architecture permit. This is why a compiler can use multiple accumulators in a loop to shorten dependency chain length and then combine results.

### 12.2. Loop Unrolling

Loop unrolling expands a loop body to reduce loop branches and expose more independent operations. Example:

```c
for (int i = 0; i < n; ++i) {
    sum += a[i];
}
```

It can be transformed by the compiler into multiple accumulators:

```c
for (int i = 0; i + 3 < n; i += 4) {
    s0 += a[i];
    s1 += a[i + 1];
    s2 += a[i + 2];
    s3 += a[i + 3];
}
sum += s0 + s1 + s2 + s3;
```

The example illustrates the idea; the compiler must handle remainder elements, type overflow semantics, aliasing, and vectorization conditions. For floating-point numbers, changing addition order can alter results because floating-point arithmetic is not associative.

### 12.3. Optimizations Must Be Measured on Workloads

Code with more independent instructions can exploit OoO better, but excessive unrolling can increase instruction footprint, register pressure, and cache misses. An optimization that works well on one CPU may perform worse on another due to different issue widths, execution ports, caches, and branch predictors.

When measuring, use representative workloads, appropriate compiler flags, sufficient repetitions, and inspect time, IPC, cache misses, branch misses, and power consumption if tooling supports it.

## 13. Comprehensive Example: A Slow Load and Independent Instructions

Consider the sequence:

```text
I1: LOAD R1, [R2]       ; long cache miss
I2: ADD  R3, R4, R5     ; independent
I3: XOR  R6, R7, R8     ; independent
I4: MUL  R9, R10, R11   ; independent
I5: ADD  R12, R1, R13   ; depends on I1
```

In a simple in-order CPU, I1 can block the pipeline until load data returns. An OoO CPU can:

1. Dispatch the instructions in program order.
2. Mark I1 as waiting for data.
3. Issue I2, I3, and I4 once operands and execution units are ready.
4. Hold the results of I2–I4 in physical registers/ROB.
5. Once I1 completes, wake up I5 and execute it.
6. Retire I1, I2, I3, I4, I5 in program order.

```text
Execution might be:
  I2 -> I3 -> I4 -> I1 -> I5

Retirement:
  I1 -> I2 -> I3 -> I4 -> I5
```

This illustrative completion order is not fixed; latencies and resources might let I1 finish earlier or cause instructions to issue in another order. What matters is that independent instructions can bypass waiting instructions in the back-end while architectural results are committed in proper order.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Superscalar and out-of-order are the same concept." | Superscalar refers to issuing multiple instructions; OoO refers to executing ready instructions past earlier waiting ones. |
| "A 4-wide CPU always completes four instructions per cycle." | Four is the design upper bound; dependencies, branches, caches, and resources can keep IPC lower. |
| "IPC greater than 1 means multiple cores." | A single superscalar core can also complete multiple instructions per cycle. |
| "Register renaming eliminates all dependencies." | It removes WAR/WAW caused by register name reuse; true RAW and memory dependencies remain. |
| "Instruction completion means program state is updated." | Instructions can complete out of order but only retire/commit in order. |
| "The ROB makes all effects of wrong-path instructions disappear." | The ROB protects architectural state; caches and some microarchitectural state may still be affected. |
| "OoO automatically resolves all load/store dependencies." | The CPU needs load/store queues, disambiguation, forwarding, stalls, or replay to preserve memory ordering. |
| "SMT is equivalent to two cores." | SMT shares many resources inside one core; multi-core has multiple physical cores. |
| "VLIW is dynamic superscalar." | VLIW relies heavily on static compiler-encoded schedules in bundles; superscalar discovers ILP at runtime. |
| "Widening the instruction window always makes the CPU faster." | Large windows cost area/power and help little when programs lack ILP or stall on data. |

## 15. Self-Check Questions

**Question 1.** At most how many instructions per cycle can a 4-wide superscalar CPU issue?

**Answer:** Up to four instructions by issue width in that model; actual counts depend on ready instructions and resources.

**Question 2.** How do multiple issue and out-of-order differ?

**Answer:** Multiple issue is issuing multiple instructions in one cycle; OoO is selecting a later instruction to execute while an earlier one is waiting, if dependencies and resources permit.

**Question 3.** Which dependencies does register renaming eliminate?

**Answer:** WAR and WAW due to register name reuse. True RAW must still be preserved.

**Question 4.** Why does a CPU need a reorder buffer?

**Answer:** To hold results of instructions executed out of order and retire/commit them in program order, supporting precise exceptions and recovery from mis-speculation.

**Question 5.** What is the purpose of store-to-load forwarding?

**Answer:** Passes data from an earlier store still in the store queue to a later load at the matching address, avoiding waiting for data to be written down to cache.

**Question 6.** If the branch predictor mispredicts, what must the CPU do?

**Answer:** Cancel uncommitted wrong-path instructions, restore appropriate speculative state, and fetch from the correct address. Microarchitectural effects such as cache contents may not be fully erased.

**Question 7.** How does SMT differ from multi-core?

**Answer:** SMT lets multiple hardware threads share one core's resources; multi-core has multiple physical cores.

**Question 8.** Does VLIW rely on hardware or the compiler to find independent instructions?

**Answer:** The compiler performs static scheduling and packs independent operations into bundles; hardware executes the slots according to the architecture.

## Takeaways

**Superscalar** allows issuing multiple instructions per cycle; **out-of-order execution** allows ready instructions to execute while earlier instructions wait. Register renaming eliminates WAR/WAW from register name reuse, while true RAW and memory dependencies must be preserved. Reservation stations/schedulers track operands and resources; load/store queues track memory accesses; the reorder buffer holds results for in-order retirement and supports precise exceptions.

Branch prediction and memory speculation let the CPU keep working before all conditions are determined, though mispredictions require flushes or replays. The instruction window, front-end, execution ports, physical registers, caches, and bandwidth limit practical ILP. SMT shares one core's resources across multiple threads; VLIW shifts more scheduling responsibility to the compiler. When optimizing, find real dependencies and bottlenecks, then measure on the target workload and architecture.
