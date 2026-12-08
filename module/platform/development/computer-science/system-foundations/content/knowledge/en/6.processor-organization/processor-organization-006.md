# Register Renaming, Speculative Execution, and In-Order Retirement

Modern CPUs often must process multiple instructions at the same time to utilize execution units and reduce wait times. One instruction may have to wait for data from an earlier instruction while independent instructions behind it are already ready to run. If the CPU forced every instruction to execute strictly sequentially, many resources would sit idle.

An important technique is **out-of-order execution**: the CPU lets a ready instruction run ahead even if it sits behind a waiting instruction. To still preserve architectural behavior identical to a sequential program, the CPU combines three mechanisms:

- **Register renaming:** maps architectural registers to physical registers to eliminate false dependencies caused by reusing the same register names.
- **Speculative execution:** executes instructions based on predictions, such as branch prediction, before knowing the true path for certain.
- **In-order retirement/commit:** commits instruction results into architectural state strictly in program order, even though instructions may finish execution in a different order.

These mechanisms increase instruction-level parallelism (ILP) while maintaining consistent architectural state. They also make the processor more complex, requiring recovery handling on mispredictions, exceptions, and security risks from microarchitectural state.

## 1. Architectural State and Microarchitectural State

The **Instruction Set Architecture (ISA)** defines what software sees: the instruction set, architectural registers, addressing modes, memory rules, and exceptions. For example, an ISA might provide integer registers `R0` through `R31`.

**Microarchitecture** is how a specific CPU implements that ISA. A CPU may use pipelining, multiple execution units, branch predictors, a physical register file, a reorder buffer, and instruction queues. Two CPUs with very different microarchitectures can still execute the same ISA.

Distinguish two types of state:

- **Architectural state:** state observable by a program according to the ISA, such as architectural register values, memory, and defined control state.
- **Microarchitectural state:** internal state such as physical registers, reorder buffer, reservation stations, predictor tables, caches, and TLBs.

The CPU can modify microarchitectural state during speculative execution, but must ensure final architectural state conforms to the execution order permitted by the ISA. Microarchitectural state can still leave timing or cache traces; this is an important consideration when analyzing side-channels.

## 2. Why Does a CPU Need Out-of-Order Execution?

Consider a hypothetical instruction snippet:

```asm
I1: R1 = R2 + R3       ; needs R2 and R3
I2: R4 = R5 * R6       ; independent of I1
I3: R7 = R1 + R8       ; needs I1's result
```

`I1` and `I2` are independent, while `I3` needs the result of `I1`. If `I2`'s multiplication takes many cycles, the CPU can execute `I2` while `I1` or another instruction waits for resources, provided no dependencies are violated.

An **in-order** processor typically dispatches instructions to execute in program order. When the instruction at the head of the queue is blocked by data or resources, trailing instructions may have to wait even when ready.

An **out-of-order** processor tracks dependency status and selects instructions that have sufficient operands and resources to run. An instruction finishing earlier can write its result internally ahead of an earlier instruction. However, results are only retired in program order to preserve architectural state.

```mermaid
flowchart TD
    A[Fetch instructions] --> B[Decode]
    B --> C[Rename registers]
    C --> D[Dispatch to queues / ROB]
    D --> E[Issue ready instructions]
    E --> F[Execute out of order]
    F --> G[Write result to physical register]
    G --> H[Retire in program order]
```

## 3. True Data Dependencies vs. False Dependencies

The CPU must preserve a program's true dependencies. Three common names are RAW, WAR, and WAW:

| Type | Name | Meaning | True data dependency? |
| --- | --- | --- | --- |
| RAW | Read After Write | Later instruction reads value written by earlier instruction | Yes; also called true dependency |
| WAR | Write After Read | Later instruction writes register earlier instruction needs to read | No; anti-dependency |
| WAW | Write After Write | Two instructions write same architectural register | No; output dependency |

### RAW: True Dependency

```asm
I1: R1 = R2 + R3
I2: R4 = R1 + R5
```

`I2` needs the value of `R1` produced by `I1`. `I2` cannot compute the right result before `I1`'s result is ready. Register renaming does not eliminate RAW dependencies; the CPU must wait for data or forward the result via forwarding/bypass.

### WAR: False Dependency from Overwriting Before Reading

```asm
I1: R4 = R1 + R2
I2: R1 = R5 + R6
```

In program order, `I1` must read the old value of `R1` before `I2` writes the new value. If `I2` runs first and overwrites the same physical register, `I1` could read the wrong value. This is WAR, also called an anti-dependency.

### WAW: False Dependency Between Two Writes

```asm
I1: R1 = R2 + R3
I2: R1 = R4 + R5
```

In program order, `I2`'s result is the final value of `R1`. If both instructions write to the same physical location and finish out of order, `I1`'s older result could overwrite `I2`'s newer result. This is WAW, also called an output dependency.

RAW reflects actual data flow; WAR and WAW arise because multiple instructions reuse the same architectural register name. Register renaming removes WAR and WAW from register dependency paths by allocating distinct physical registers.

## 4. Register Renaming: Architectural Registers and Physical Registers

The ISA defines a finite number of **architectural registers**. If the CPU had only that exact number of physical storage locations, many independent instructions could be blocked by register name reuse.

Out-of-order CPUs typically have more **physical registers** than architectural registers. A mapping table, often called a **rename map** or register alias table (RAT), maps each architectural register to the physical register currently holding the latest value version in renamed program order.

For example, suppose the ISA has `R1`, `R2`, `R3`, while the CPU has physical registers `P0` through `P63`. At a given point, the mapping might be:

| Architectural Register | Current Physical Register |
| --- | --- |
| R1 | P8 |
| R2 | P3 |
| R3 | P12 |

When an instruction writes `R1`, the CPU allocates a new physical register, say `P20`, and updates the rename map so `R1` maps to `P20`. Subsequent instructions reading `R1` will get `P20`; earlier already-renamed instructions keep references to the old version `P8`.

```mermaid
flowchart LR
    A[Architectural R1] --> M[Rename map]
    M --> P[Physical register P20]
    P --> V[Current version value]
```

Consequently, multiple versions of the same architectural register can coexist in the physical register file. Older instructions read older versions; newer instructions write newer versions.

## 5. Steps to Rename an Instruction

For an instruction with two source operands and one destination operand, the general process is:

1. Read the rename map to find the physical registers holding the source operands.
2. If the instruction writes a destination register, take a free physical register from the free list.
3. Record the old mapping of the destination register so it can be restored or reclaimed at the right time.
4. Update the rename map: the destination architectural register maps to the new physical register.
5. Create an entry in the reorder buffer (ROB) and send instruction info to the appropriate execution queue.

An instruction that only reads registers does not need a destination physical register allocated. Instructions writing multiple destinations or special operations have specific rename rules per ISA/microarchitecture.

### Example Eliminating WAR and WAW

Suppose initially:

```text
R1 -> P1
R2 -> P2
R3 -> P3
R4 -> P4
R5 -> P5
R6 -> P6
```

Program:

```asm
I1: R1 = R2 + R3
I2: R2 = R4 + R5
I3: R1 = R1 + R6
```

The CPU renames in program order:

| Instruction | Sources After Rename | New Physical Destination | Mapping After Instruction |
| --- | --- | --- | --- |
| I1 | P2, P3 | P7 | R1 → P7 |
| I2 | P4, P5 | P8 | R2 → P8 |
| I3 | P7, P6 | P9 | R1 → P9 |

Points to note:

- `I1` still reads the old version of `R2` at `P2`, even though `I2` subsequently writes `R2` into `P8`. WAR between I1 and I2 no longer impedes execution.
- `I1` writes `P7`, while `I3` writes `P9`; WAW on the name `R1` is no longer a conflict over writing the same physical register.
- `I3` reads `P7`, which is `I1`'s result; RAW still exists and `I3` must wait for `P7` to be ready.

Register renaming does not make all dependencies disappear. It eliminates false dependencies from register name reuse, while true data flow is preserved.

## 6. Physical Register File, Free List, and Old Mappings

The **physical register file (PRF)** stores the actual value versions. The **free list** tracks physical registers available for allocation to new write instructions.

When an instruction writes an architectural register, the CPU needs to know both the new mapping and the old mapping:

- The new mapping is the physical register allocated to receive the instruction's result.
- The old mapping is the physical register holding the architectural value before that instruction.

The old mapping cannot be reused immediately upon rename, because an earlier instruction or a speculative branch might still need the old version. In designs using an ROB, old mapping info is typically stored in the corresponding entry, and the old physical register is only reclaimed once the new write instruction has safely retired and no live checkpoints or references still need it.

When branch prediction fails, the CPU may need to restore the rename map to a pre-branch checkpoint and reclaim physical registers allocated solely to instructions on the mispredicted path. Specific management depends on the microarchitecture; some designs store checkpoint maps, while others use a history buffer or equivalent mechanism.

## 7. Out-of-Order Execution: Executing When Operands Are Ready

After renaming, instructions can be placed into an **issue queue**, **reservation stations**, or similar structures. These structures track which operands are ready and which execution units can accept instructions.

An instruction can issue when:

- All source operands are ready or can be forwarded.
- A suitable execution unit is able to accept an instruction.
- No dependency constraints or architectural conditions prevent the instruction from running.

The CPU selects one or more ready instructions each cycle depending on issue width and resources. A later instruction in the program can execute ahead of an earlier instruction if it is independent and ready.

```mermaid
flowchart TD
    A[Rename in program order] --> B[Issue queue / reservation stations]
    B --> C{Operands and execution unit ready?}
    C -->|No| B
    C -->|Yes| D[Issue instruction]
    D --> E[ALU / multiplier / load-store unit]
    E --> F[Write-back result]
    F --> G[Mark ROB entry complete]
```

Execution units have different latencies. Addition can finish quickly, while multiplication or a load suffering a cache miss may take many cycles. While a slow instruction waits, the CPU can execute other independent instructions.

### Execution Schedule Example

```asm
I1: R1 = LOAD [A]       ; cache miss, waiting for data
I2: R2 = R3 + R4        ; independent addition
I3: R5 = R6 * R7        ; independent multiplication
I4: R8 = R1 + R9        ; depends on I1
```

Suppose I1 takes many cycles due to a cache miss:

| Instruction | When can it issue? | Reason |
| --- | --- | --- |
| I1 | When load unit and address are ready | Requires memory access |
| I2 | Can issue early | Independent of I1 |
| I3 | Can issue early if multiplier is free | Independent of I1 and I2 |
| I4 | After I1 provides `R1` | Has RAW dependency on I1 |

Completion order might be I2, I3, I1, I4 even though program order is I1, I2, I3, I4. The ROB still maintains program order for proper retirement.

## 8. Reorder Buffer (ROB)

The **Reorder Buffer (ROB)** is a queue storing instruction state in program order. When an instruction is renamed/dispatched, an entry is allocated in the ROB. An entry typically contains information such as:

- The instruction or identifying metadata.
- Execution/completion status.
- The result or physical destination information.
- Old mapping needed for retirement/rollback.
- Exception or error status if the instruction raised an exception.
- Branch info and recovery state as designed.

The ROB has two logical ends:

- **Head:** the oldest instruction not yet retired.
- **Tail:** where new entries are allocated for younger instructions.

Instructions can complete out of order, but the ROB only retires from the head. If the entry at the head is not finished yet, younger entries that have already finished must still wait to commit in order.

```mermaid
flowchart LR
    A[Head: oldest instruction] --> B[ROB entry 1]
    B --> C[ROB entry 2]
    C --> D[ROB entry 3]
    D --> E[Newer ROB entry]
    E --> F[Tail: allocate new entry]
```

The ROB allows the CPU to decouple execution order from architectural state update order. It is also the foundation for handling precise exceptions and discarding mis-speculated instructions.

## 9. In-Order Retirement / Commit

**Retirement** or **commit** is the stage where the CPU accepts an instruction's result into architectural state in program order. An instruction is only retired when:

- It is the oldest instruction waiting at the ROB head.
- Its execution has completed.
- There are no unhandled exceptions or commit-blocking conditions.
- Conditions related to stores, memory ordering, and side effects satisfy architectural rules.

The CPU can retire multiple instructions in one cycle if the microarchitecture supports it and the instructions at the head of the queue are all eligible. Even so, retirement order remains program order.

An important point: a computation's result may have already been written to a physical register before retirement so dependent instructions can use it. That does not mean architectural state has committed. The rename map and ROB manage which result is considered the valid architectural version, while side effects like stores must be held in buffer structures until a safe point.

### Example: Out-of-Order Completion Yet In-Order Retirement

Suppose:

```asm
I1: LOAD R1, [A]       ; completes at cycle 8
I2: ADD  R2, R3, R4    ; completes at cycle 3
I3: XOR  R5, R6, R7    ; completes at cycle 4
```

| Cycle | Execution Event | ROB/Retirement |
| ---: | --- | --- |
| 1 | I1, I2, I3 enter pipeline in order | ROB: I1 → I2 → I3 |
| 3 | I2 completes | I1 not done, so no retirement yet |
| 4 | I3 completes | I1 not done, so I2 and I3 still wait |
| 8 | I1 completes | Can retire I1, then I2, then I3 in order |

The CPU uses the load wait time to execute ADD and XOR, yet the program only observes results retired in the order I1, I2, I3.

## 10. Precise Exceptions

A program needs a consistent way to observe exceptions. For example, if a divide instruction faults or a load causes a page fault, the operating system needs to receive CPU state reflecting the exact point of failure in the instruction stream.

**Precise exception** means that at the moment the CPU reports an exception:

- All instructions preceding the faulting instruction in program order have completed and their architectural state has been updated.
- The faulting instruction has not produced irreversible architectural effects.
- All instructions following the faulting instruction have not retired and can be canceled.

The ROB supports this because exceptions are recorded in the corresponding entry, yet the CPU only handles them when that entry reaches the ROB head. At that point, older instructions have retired; the CPU halts the current stream, cancels younger instructions, saves necessary state, and transfers to the exception handler according to the ISA.

### Page Fault Example

```asm
I1: R1 = R2 + R3
I2: R4 = LOAD [R5]     ; causes page fault
I3: R6 = R1 + R7
```

If I3 already executed speculatively before I2 detected a page fault, I3's result has not retired because I2 precedes it in the ROB. When I2 reaches the head and the exception is handled, the CPU can cancel I3. Observable architectural state corresponds to I1 having completed and I2 faulting.

Precise exceptions do not mean every microarchitectural activity of younger instructions is erased. Caches, predictors, or TLBs may have changed; this is one reason speculative execution relates to security.

## 11. Speculative Execution and Branch Prediction

A conditional branch creates uncertainty about the next instruction. The CPU could wait for the branch condition to be computed before fetching the next instruction, but the pipeline might drain empty. To keep the pipeline busy, the CPU uses a **branch predictor** to predict whether the branch is taken or not-taken and can also predict the target.

The CPU fetches, decodes, renames, and executes instructions along the predicted path before knowing for sure the branch is right. This is **speculative execution**.

```mermaid
flowchart TD
    A[Encounter conditional branch] --> B[Branch predictor predicts]
    B --> C[Fetch and execute predicted path]
    C --> D[Branch condition resolved]
    D --> E{Prediction correct?}
    E -->|Correct| F[Continue pipeline]
    E -->|Wrong| G[Squash younger instructions on wrong path]
    G --> H[Restore rename state/checkpoint]
    H --> I[Fetch from correct address]
```

### When Prediction Is Correct

Instructions on the predicted path can proceed to retirement when eligible. The CPU avoids discarding work done and avoids most branch wait penalties.

### When Prediction Is Wrong

The CPU detects a misprediction when the actual condition or target is determined. It squashes younger instructions belonging to the mispredicted path, restores appropriate rename state, and fetches from the correct address. Instructions older than the branch can still continue retiring in order.

Misprediction cost depends on pipeline depth, when the branch resolves, the amount of wrong work performed, and the microarchitecture's recovery capability.

## 12. Checkpoints and Recovery After Mis-Speculation

When encountering a branch, the CPU needs to save enough state to roll back to the point before speculative instructions. Recovery state may include:

- The rename map or info to restore mappings.
- The ROB position at the branch.
- Free list or history buffer state.
- Prediction info and the correct instruction address after the branch.

If the prediction is right, the checkpoint can be freed when no longer needed. If wrong, instructions younger than the branch are removed from the pipeline and resources used solely by them are reclaimed.

Some designs have multiple checkpoints to track multiple in-flight speculative branches. Checkpoint count, how mappings are stored, and how physical registers are reclaimed are microarchitectural decisions, not mandated as a single structure by the ISA.

## 13. Speculation Applies Beyond Branches

CPUs can also speculate on memory dependencies. For example, a load may execute before the addresses of all older stores have been fully determined. If it is later detected that the load read erroneously because an older store wrote to the same address, the CPU must replay the load or squash dependent instructions and re-execute them in proper order.

Related techniques:

- **Store queue/buffer:** holds stores not yet allowed to become architectural/global before retirement.
- **Load queue:** tracks in-flight loads and checks dependencies against older stores.
- **Store-to-load forwarding:** if a load needs data from an older store at the same address, the CPU can forward data from the store buffer instead of waiting for it to write to cache.
- **Memory dependence prediction:** predicts whether a load can run ahead of older stores.
- **Replay:** re-executes the load or affected instructions when dependency prediction is wrong.

Not every instruction is allowed to execute speculatively at will. I/O operations, memory-mapped devices, privileged instructions, or operations with irreversible side effects need special handling rules to avoid causing wrong effects before retirement.

## 14. What Does In-Order Retirement Protect and Not Protect?

In-order retirement ensures architectural state is updated in program order and supports precise exceptions. It does not mean every physical operation inside the CPU happens in that order.

| Activity | Can Be Out of Order? | Notes |
| --- | --- | --- |
| Fetch/decode/rename | Usually follows program stream, can follow speculative path | Fetch may follow predicted branch |
| Issue/execute | Yes | Ready instructions can run ahead of waiting older ones |
| Write-back to physical register | Yes | Internal results can be ready before retirement |
| Retirement/commit | No; in program order | Preserves architectural state and precise exceptions |
| Store becoming architecturally observable | Constrained by retirement and memory model | Stores often wait in store buffer/queue before suitable release |

Different CPUs and ISAs have different memory models. In-order retirement does not automatically make all loads/stores globally observable in strict program order; store buffers, cache coherence, and memory ordering can permit different observations within ISA bounds. Fence/barrier instructions and synchronization primitives are used when software needs memory ordering constraints.

## 15. Speculative Execution and Security Risks

When a CPU executes a wrong branch path, the wrong instructions are squashed before retirement. However, they may have already affected microarchitectural state such as caches, TLBs, or predictors. A malicious program can try to measure access timing to infer data touched by the speculative path.

Attacks in the **Spectre** family exploit speculative behavior and side-channels to leak information through microarchitectural state. The core idea is that an instruction may never commit architecturally yet still alter the cache in a measurable way.

Mitigations depend on the CPU, OS, compiler, and threat model, and may include:

- Updating microcode, firmware, OS, and libraries per vendor guidance.
- Using compiler mitigations or speculative load hardening where appropriate.
- Using speculation barriers or fences when needed and where the ISA defines suitable semantics.
- Checking bounds and permissions before performing sensitive data accesses.
- Isolating security domains, avoiding secret-dependent cache/predictor state observable from another domain.

No single fence solves all Spectre variants across all CPUs. Architecture- and platform-specific guidance must be used.

## 16. Performance: Benefits and Costs

Register renaming, out-of-order execution, and speculation help the CPU exploit ILP:

- Reduce stalls from false WAR/WAW dependencies.
- Run independent instructions while another waits for cache or execution units.
- Use branch prediction to keep the pipeline busy.
- Allow multiple execution units to operate in parallel.

In return, the CPU requires additional hardware and power:

- Large physical register file with many read/write ports.
- Rename map, free list, checkpoints, and recovery logic.
- ROB, issue queue, load/store queue, and wakeup/select logic.
- Branch predictors and speculation-tracking structures.
- Increased dynamic power, chip area, and verification complexity.

Key limits:

- **True data dependency:** RAW still limits parallelism.
- **Branch misprediction:** discards speculative work and wastes pipeline cycles.
- **Memory latency/bandwidth:** cache misses or RAM bandwidth can limit progress.
- **Finite window:** ROB/issue queue have finite capacity; when full, the front-end must stop dispatching instructions.
- **Execution resources:** multiple instructions needing the same execution unit may have to wait.
- **Power/thermal limits:** exploiting more parallelism can raise power and heat.

## 17. End-to-End Example from Rename to Commit

Consider the hypothetical program:

```asm
I1: R1 = LOAD [A]
I2: R2 = R3 + R4
I3: R1 = R5 + R6
I4: R7 = R1 + R8
I5: if (R2 == 0) goto L
I6: R9 = R10 * R11
L:  R12 = R7 + R9
```

The CPU can process this as follows:

1. Fetch and decode instructions along the current control path.
2. Rename instructions: I1 allocates a new physical register for R1; I2 writes R2 to another physical register; I3 allocates a new R1 version distinct from I1; I4 reads the latest R1 version in rename order.
3. I1 performs the load but suffers a cache miss.
4. I2 can run and complete because it is independent of I1.
5. I3 can run independently of I1 if operands R5/R6 are ready; it creates a new version of R1.
6. I4 depends on I3 because it reads the version of R1 created by I3, so it must wait for I3.
7. I5 needs R2 from I2; once available, the branch can resolve or an earlier prediction created a speculative path.
8. I6 can be executed speculatively if the branch was predicted to fall through to it and operands are ready.
9. As instructions finish, results are written to physical registers and ROB entries are marked complete.
10. The ROB retires starting from I1 in program order. If I1 triggers a page fault, younger uncommitted instructions are squashed.
11. If branch I5 mispredicted, younger instructions on the wrong path are canceled, rename state is restored, and fetching restarts from the true target.

This example shows the three mechanisms working together: renaming manages register versions, the scheduler chooses ready instructions, and the ROB preserves commit order and supports recovery.

## 18. Common Misconceptions

- **"Out-of-order execution means the program commits out of order."** Instructions can execute and complete out of order; retirement remains in program order.
- **"Register renaming eliminates every dependency."** It removes WAR and WAW from register names; RAW remains.
- **"Architectural register and physical register are the same thing."** The ISA defines architectural register names; the microarchitecture maps them to physical locations.
- **"A completed instruction has already committed."** Results can sit in physical registers and ROB entries before retirement.
- **"Instructions on a mispredicted path never ran."** They may have executed and modified microarchitectural state before being squashed.
- **"Precise exceptions erase all traces of younger instructions."** They protect architectural state; caches and predictors may still retain traces.
- **"Stores can write to memory immediately upon execute."** Stores are typically held in queues/buffers until safe to release under architectural rules and the memory model.
- **"Every CPU uses the same ROB or rename map."** These are microarchitectural choices; the ISA does not mandate a single internal structure.
- **"One speculation barrier fixes every side-channel."** Mitigations must match the attack variant and CPU architecture.

## 19. Procedure for Tracing an Instruction in an Out-of-Order CPU

When analyzing an instruction sequence, you can follow this sequence:

1. Write out program order and source/destination architectural registers clearly.
2. Identify RAW, WAR, and WAW among instructions.
3. Track the rename map before and after each instruction; record source/destination physical registers.
4. Mark which instructions have all operands and a suitable execution unit ready.
5. Determine how issue, execute, and write-back orders may differ.
6. Track ROB entries and retire strictly from the head.
7. If there is a branch or exception, determine which younger instructions are squashed and what state must be restored.
8. Distinguish internal results in physical registers from committed architectural state.

## Takeaways

- Register renaming maps architectural registers to physical registers so multiple versions can coexist.
- Renaming eliminates WAR and WAW from register name reuse; RAW is a true data dependency and still requires waiting for results.
- Out-of-order execution lets ready instructions run ahead of waiting older instructions, exploiting instruction-level parallelism.
- The ROB holds instructions in program order; instructions can finish out of order but only retire in order.
- In-order retirement keeps architectural state consistent and supports precise exceptions.
- Branch prediction enables speculative execution; mispredictions cause younger instructions to be squashed and rename state to be restored.
- Load/store speculation requires tracking memory dependencies, store queues, load queues, and replaying when necessary.
- Precise exceptions do not erase all microarchitectural changes; cache/predictor side-channels are a security risk.
- These mechanisms increase ILP but consume area, power, and ROB/issue queue resources; effectiveness depends on workload and prediction accuracy.
