# Processor Traps, Memory Access Faults, and Recovery Boundaries

> **Chapter:** Error Handling and Recovery
> **Scope:** Program and software runtimes in general, independent of programming languages. This lesson explains how processors detect abnormal conditions, how operating systems and runtimes handle memory access faults, and why some faults are recoverable while others render program state untrustworthy.

## 1. Why Understand Traps and Memory Access Faults?

During execution, a program may execute an illegal instruction, access unpermitted memory, divide by zero, overflow its stack, or touch a memory page not yet loaded into RAM. Processors and operating systems need a mechanism to pause the normal instruction stream and transfer control to a component capable of handling that condition.

These mechanisms are commonly described using concepts like **exception**, **trap**, **fault**, **abort**, **page fault**, and **access violation**. Exact names and boundaries depend on CPU architecture, OS, and runtime.

Crucially, not every exception signals a fatal error:

- A page fault can be a normal part of demand paging or copy-on-write.
- A trap can transition into the kernel or serve breakpoints/debuggers.
- An access violation typically indicates the program accessed an invalid address or lacked permissions.
- A severe hardware fault may prevent the OS from safely continuing the process.

Proper error handling therefore requires classifying the cause, determining whether state remains consistent, and choosing an appropriate recovery boundary.

After this lesson, you should be able to:

1. Conceptually distinguish exceptions, traps, faults, and aborts.
2. Understand the roles of the CPU, MMU, kernel, runtime, and process in fault handling.
3. Distinguish handleable page faults from access permission violations.
4. Identify common causes of access violations and memory errors.
5. Understand the limits of catching faults and continuing execution.
6. Choose containment, rollback, restart, or fail-fast strategies.
7. Design diagnostic and recovery workflows that do not spread corruption.

## 2. Exceptions, Traps, Faults, and Aborts

An **exception** is a special event causing the processor to leave normal execution flow and jump to a defined handler. Exceptions can be triggered by the current instruction or an execution condition detected while processing it.

In architecture documentation, these terms are commonly used:

| Term | General Meaning | Typical Continuation Point |
|---|---|---|
| **Fault** | Condition detected while executing an instruction; sometimes fixable to retry the instruction | Can return to the faulting instruction |
| **Trap** | Event reported after the relevant instruction completes or at a defined boundary | Usually continues at the next instruction |
| **Abort** | Severe condition where continuing the current flow cannot be guaranteed | Usually has no normal continuation path |
| **Exception** | Umbrella term for special handling events | Depends on exception type |

This is a broad conceptual distinction, not a uniform definition across every CPU. Specific architectures may categorize or name them differently; operating systems may also map multiple hardware exceptions into a single process-level error type.

### 2.1. Examples of Events

- Accessing a valid page not currently in RAM can raise a page fault so the OS loads the page.
- Writing to a read-only page can raise a protection fault.
- Executing a breakpoint instruction can raise a trap transferring control to a debugger.
- Executing an invalid opcode can raise an illegal-instruction exception.
- Uncorrectable hardware failures can trigger a machine-check or equivalent critical report.

### 2.2. Synchronous vs. Asynchronous Events

Synchronous exceptions tie directly to the specific instruction or operation executing, such as unpermitted memory access. Asynchronous events originate outside the current instruction stream, such as device interrupts or certain hardware notifications.

Do not lump all interrupts, exceptions, and signals into one error bucket. They differ in origin, delivery timing, and continuation rules.

## 3. How Does the CPU Transfer Control?

Upon detecting an exception, the CPU uses architectural mechanisms to jump to registered handler code. On systems separating user mode and kernel mode, exceptions can switch privilege levels into the kernel, save partial execution state, and enter the OS exception handler.

General model:

~~~mermaid
flowchart TD
    A["Instruction running in user mode"] --> B{"CPU detects exception?"}
    B -->|No| A
    B -->|Yes| C["Save necessary state"]
    C --> D["Switch to exception handler"]
    D --> E["Kernel classifies cause"]
    E --> F{"Handleable and safe to continue?"}
    F -->|Yes| G["Fix state / mapping / permissions"]
    G --> H["Resume execution flow"]
    F -->|No| I["Report error to process or terminate"]
~~~

The kernel handler performs system-level handling: inspecting page tables, paging in data, checking permissions, forwarding errors to the process, or enforcing protection policies.

### 3.1. Kernel Handlers Differ from Application Handlers

Kernel exception handlers execute in privileged context and protect the entire system. Applications generally cannot directly replace them. The OS may translate certain faults into signals, runtime exceptions, or error codes for processes to handle per platform contract.

Consequently, an application-level exception callback has no authority to arbitrarily edit page tables, restore raw CPU state, or resume any faulting instruction.

### 3.2. Why Is Precise Execution State Needed?

To resume after certain faults, the system must know which instruction faulted and what state changed. Many CPUs support precise exceptions: architectural state appears as if prior instructions completed normally, while the faulting instruction and subsequent ones have not committed results.

Not all hardware errors provide precisely recoverable state. For aborts or severe faults, the OS may have only enough information to log and terminate.

### 3.3. System Calls Do Not Equal Errors

A system call uses an intentional instruction or control-transfer mechanism to transition from user mode to kernel mode. CPUs may use a trap-like mechanism or dedicated syscall entry, yet this is a valid service request from the program, not evidence of memory misuse.

Debugger breakpoints also use traps to yield control to debuggers. The same transfer mechanism can serve legitimate purposes or signal abnormal conditions; evaluate the event's cause and semantics.

## 4. Virtual Memory and Protection Mechanisms

Programs normally operate on virtual addresses. The MMU (Memory Management Unit) and OS cooperate to map virtual addresses to physical memory or catch illegal accesses.

A page table entry typically describes:

- Whether the virtual page is present in memory.
- Which physical frame it maps to.
- Read, write, and execute permissions.
- User/supervisor attributes or other protection flags.
- Shared, copy-on-write, or backing store status.

### 4.1. Memory Access Permissions

Common permissions include:

- **Read:** permits reading data.
- **Write:** permits modifying data.
- **Execute:** permits fetching instructions from the region.
- **User/supervisor:** governs which privilege level may access it.

A page can be mapped yet disallow a specific operation. Being readable does not imply writable; data pages may be readable/writable yet non-executable when NX/DEP policies are enabled.

### 4.2. Not Every Numeric Address Is a Valid Address

Having a numeric pointer or address value does not guarantee the underlying memory is mapped, live, owned by the process, or carries needed permissions. An address may point to freed memory, unallocated space, guard regions, or another object's region.

### 4.3. Address Space Isolation

Each process typically holds its own virtual address space, isolating memory across processes. Accessing an address outside a process's valid mappings is generally blocked rather than letting it read/write another process's memory.

## 5. Page Faults Are Not Always Program Bugs

A **page fault** occurs when an access to a page cannot complete immediately under current mapping state. The kernel inspects the cause and decides whether to make the access valid and resume, or report an error.

Recoverable cases:

- Page belongs to a valid region yet is absent from RAM; the kernel loads it from backing store.
- First-touch access requires the OS to allocate or map a physical page.
- Writing to a copy-on-write page; the kernel creates a private copy and updates mappings.
- Valid stack touching a guard region under OS-supported stack expansion.

Cases usually unhandleable as normal page-ins:

- Address lies outside valid process regions.
- Write to a read-only page lacking copy-on-write semantics.
- Access to an unmapped or protected region.
- Permissions mismatching the attempted operation.

### 5.1. Demand Paging

With demand paging, the OS defers loading pages until actually accessed. The first access triggers a page fault; the kernel loads the page and updates mappings; the instruction retries. This is normal operation, though it adds latency.

### 5.2. Copy-on-Write

Copy-on-write lets multiple parties temporarily share a read-only page. When one writes, a page fault lets the kernel copy the page and update private mappings. Here the fault is an optimization mechanism, not a program logic bug.

### 5.3. Page Faults Can Trigger I/O and Blocking

If a page must be read from storage, the process may wait on I/O. The kernel can pause the thread and schedule another. Thus, page faults can heavily impact performance even when handled successfully.

## 6. Access Violations and Protection Faults

An **access violation** is an unpermitted memory access. Depending on the OS, it may surface as a signal, structured exception, error code, or other reporting mechanism.

Common causes:

- Dereferencing a null pointer or invalid address.
- Reading/writing past allocated buffer bounds.
- Using a pointer after the object was freed.
- Writing to read-only memory or code sections.
- Executing data in non-executable regions.
- Accessing unmapped memory.
- Miscomputing addresses via buggy offsets, sizes, or lifetimes.

Access violations usually signal broken invariants regarding addresses, lifetimes, or permissions. The kernel can block a process from corrupting memory it does not own, yet cannot infer the valid data the program intended to access.

### 6.1. Null Dereference

Null pointers signify the absence of a valid object. Dereferencing one triggers CPU/MMU detection of unmapped or unpermitted addresses. The OS typically signals an error to the process; never assume null dereferences behave identically across all platforms.

### 6.2. Out-of-Bounds Access

Reading or writing past buffer boundaries can hit unmapped pages and fault, or hit another still-mapped region. The latter is dangerous because the program can silently read wrong data or corrupt neighboring structures without an immediate exception.

### 6.3. Use-After-Free

Once memory is freed, the old address no longer represents the original object. If the allocator reuses that region for another object, accessing via the old pointer corrupts or leaks data; if unmapped, it faults. Absence of a fault does not prove an access is valid.

### 6.4. Write-to-Read-Only and Execute Protection

Writing to read-only pages or executing disallowed regions triggers protection faults. Mechanisms like NX/DEP help block certain code-execution paths from data memory, yet cannot replace program correctness checks.

### 6.5. Segmentation Fault Is an Error Name, Not Necessarily Hardware Segmentation

Some OSes use signal names or messages like segmentation fault to report invalid memory access. On paging-based systems lacking classic segmentation, the name persists for historical or API reasons. Inspect specific error codes and fault metadata rather than inferring MMU behavior from the name alone.

## 7. Other Execution and Memory Faults

Not all CPU faults are access violations. Other groups include:

| Group | Example | Typical Consequence |
|---|---|---|
| Illegal instruction | CPU encounters invalid or unsupported opcode | Exception; process may be terminated |
| Divide error | Division meeting architecture's invalid condition | Synchronous exception |
| Alignment fault | Access violating architecture/API alignment rules | May fault, run slowly, or be handled depending on platform |
| Stack overflow | Stack exceeds limit or hits unexpandable guard page | Runtime/OS reports error; continuing may be difficult |
| Machine check | CPU detects severe hardware fault | May affect a memory region, CPU, or entire system |
| ECC memory error | Memory detects correctable or uncorrectable bit errors | May be logged only, or lead to severe failure |
| Bus/interconnect error | Device or memory bus access fails | Behavior depends on hardware and OS |

### 7.1. Alignment

Some architectures require addresses for specific types or instructions to align on byte boundaries. Others allow unaligned access with performance penalties or only for certain instructions.

Never assume alignment faults always trigger or are always auto-fixed by the CPU. Adhere to ABI contracts, data layouts, DMA rules, and device APIs.

### 7.2. Stack Overflow

Stacks have bounded sizes and are often guarded by a guard page. Touching the guard region flags overflow. Yet the overflow handler itself may lack stack space to run, especially under deep recursion or oversized frames.

Some runtimes pre-allocate alternate stacks, emergency buffers, or fail-fast paths for minimal logging. Never assume you can allocate memory, run complex loggers, or keep using an overflowed stack.

### 7.3. Hardware Memory Errors

ECC or hardware checks can detect bit errors and correct some. For uncorrectable errors, the OS may isolate pages, signal processes, or halt the system depending on severity and platform capability.

Applications should not try to fix suspected memory corruption by merely re-reading the same region. Use checksums, replicas, journals, or verified backups when data recovery is needed.

## 8. From Hardware Exceptions to Runtime Errors

Applications rarely see raw exception vectors or raw CPU state. Operating systems and runtimes translate hardware events into process-appropriate interfaces.

Conceptual flow:

~~~mermaid
flowchart TD
    A["CPU/MMU detects condition"] --> B["Kernel exception handler"]
    B --> C{"Kernel can handle?"}
    C -->|Yes| D["Load page / fix mapping / continue"]
    C -->|No| E["Deliver error to process"]
    E --> F["OS signal / structured exception / status"]
    F --> G["Runtime or application receives error"]
    G --> H{"Safe state to recover?"}
    H -->|Yes| I["Cleanup / rollback / continue per contract"]
    H -->|No| J["Fail-fast / terminate / restart"]
~~~

### 8.1. Error Reporting Layers

- **CPU/architecture:** raises exceptions and supplies cause, faulting address, or instruction info depending on type.
- **Kernel:** checks mappings, permissions, process state, and system policies.
- **Process interface:** receives signals, exception records, error codes, or equivalent notifications.
- **Runtime:** translates into exceptions/objects/error codes, captures stack traces, or enforces termination policies.
- **Application:** decides to return errors, roll back, drop requests, restart components, or stop the process.

An error may be transformed or coalesced across layers. Application-level codes do not necessarily retain full details of the initial hardware exception.

### 8.2. Not Every Fault Can Be Caught

A runtime may offer mechanisms to catch certain exceptions, yet that does not mean every CPU fault becomes a safe application exception. Some faults occur before handlers exist; some corrupt stacks/heaps; some leave process state untrustworthy.

Even when a runtime permits catching access violations, catching only proves the program observed the event. It does not prove resuming at the original site is safe.

## 9. Why Catching Faults and Continuing Can Be Dangerous

When an access violation occurs, the fault may be a symptom of an invariant broken earlier:

- Pointer corrupted by an earlier offset overflow.
- Memory already freed or reused.
- Buffer overflow corrupted adjacent metadata.
- Another thread concurrently mutating shared structures.
- Stack overflow corrupted frames/return addresses.
- External input drove the program into an invalid state.

If a handler merely ignores the exception and continues, the program may repeat the fault or consume corrupted data. Risks escalate if the fault occurred inside the allocator, runtime, synchronization library, or resource manager.

### 9.1. Catchable Does Not Mean Recoverable

Distinguish three capabilities:

1. **Detect:** system recognizes an abnormal condition.
2. **Handle:** a component takes action to respond to the event.
3. **Recover:** system restores the program to a known, consistent state able to continue per contract.

An error can be detected and handled yet unrecoverable. For instance, the OS writing a dump and terminating the process is deliberate handling, not in-place process recovery.

### 9.2. When Can Continuing Be Valid?

Continuing is valid only when the platform defines clear recovery semantics and the program proves required invariants hold—such as demand paging, copy-on-write, or data-validation checks that fix conditions before retrying an instruction.

For programming bugs like dangling pointer dereferences, no general mechanism can infer the intended address or undo writes executed prior to the fault.

## 10. Recovery Boundaries: Operation, Request, Process, and Machine

Recovery should not always happen at the exact site of failure. Pick the smallest boundary whose state remains trustworthy:

| Boundary | Example | Condition |
|---|---|---|
| Operation | Retry a transient read | Known to have caused no irreversible side effects |
| Transaction | Roll back a data update | Backed by transactions or journals |
| Request/task | Abort failed request and return error to caller | Request state is isolated |
| Worker/process | Stop faulty worker and spawn new one | Supervisor can replace processes and durable data lives externally |
| Node/machine | Fail over to another host | Replicas, quorum, or distributed recovery exist |

### 10.1. Containment

Containment limits blast radius. Running untrusted plugins in separate processes keeps a plugin access violation from directly crashing the host process. Workers communicate over message protocols and can be replaced by supervisors.

Containment does not fix bugs inside components; it stops errors from spreading and establishes a restart boundary.

### 10.2. Fail-Fast

If memory state or internal invariants are suspected corrupt, stopping early is often safer than continuing. Fail-fast prevents writing further bad data, committing inconsistent transactions, or spreading shared-state corruption.

Fail-fast should pair with adequate diagnostic logs and higher-level restart/recovery mechanisms if the service must remain available.

### 10.3. Restarts Do Not Recover Data Automatically

Restarting a process creates fresh execution state. It does not automatically repair partially written files, partially committed transactions, or duplicate messages. Data requires protection via transactions, journals, checkpoints, idempotency, or dedicated recovery protocols.

## 11. Recovery Requires Known State

To recover safely, systems need a point where state is well defined and invariants hold. Without knowing which operations finished, which data was written, or which locks remain held, continuing can worsen corruption.

Common techniques:

- **Rollback:** undo uncommitted changes.
- **Transaction:** group changes into atomic commit/abort units per contract.
- **Journal/write-ahead log:** record intents or ordered changes for replay or undo.
- **Checkpoint:** persist a consistent state snapshot to return to.
- **Idempotency:** design operations so repetition adds no unintended side effects.
- **Compensation:** execute compensating actions when direct rollback is impossible.

### 11.1. Not Every Operation Can Be Rolled Back

Sending emails, issuing hardware commands, or calling external systems can create irreversible side effects. In those cases, use idempotency keys, processing state tracking, confirmation protocols, or compensating actions.

### 11.2. Recovery Points Must Predate Broken Invariants

If a memory bug corrupted allocator metadata or transaction management structures, invoking rollback through the compromised runtime itself is not reliably safe. You may need to halt the process and recover from external journals.

## 12. Process-Level Memory Fault Handling

When a process receives a memory access fault, runtimes may offer exception handlers, signal handlers, crash callbacks, or dump mechanisms. Keep their scope within platform constraints.

Potentially appropriate actions:

- Record error codes, faulting addresses, and exception types if provided by the OS.
- Collect stack traces or crash dumps via runtime-supported mechanisms.
- Mark the process or worker unsafe for new work.
- Notify supervisors or monitoring from a safe context.
- Terminate the process so the supervisor spawns a fresh instance.

Actions to avoid if runtime state may be corrupted:

- Resuming at the instruction causing an access violation without a recovery protocol.
- Allocating objects, invoking complex loggers, or acquiring locks inside restricted fault handlers.
- Running extensive cleanup using potentially corrupted allocators or libraries.
- Writing further business data before verifying state.
- Masking the fault by returning an arbitrary default value.

### 12.1. Crash Dumps and Diagnostics

Crash dumps can capture registers, stacks, thread states, memory regions, or metadata depending on configuration. Dumps enable post-mortem analysis yet may hold sensitive data. Enforce access controls, retention limits, transfer rules, and sharing policies.

### 12.2. Minimal Handlers and Emergency Paths

If the runtime supports critical fault callbacks, those callbacks should follow pre-designed minimal paths. Do not assume allocators, loggers, schedulers, or exception subsystems remain functional after corruption occurs.

For stack overflows, alternate stacks or emergency buffers allow recording minimal diagnostics. These must be configured before faults happen.

## 13. Memory Protection to Reduce Fault Likelihood

Good recovery begins by reducing memory-corruption paths:

- Validate bounds and sizes before accessing buffers.
- Manage ownership and lifetimes explicitly.
- Avoid retaining pointers past object lifetimes.
- Use read-only memory for immutable data where applicable.
- Enable platform stack and heap protections.
- Use NX/DEP, ASLR, and suitable hardening measures.
- Restrict privileges and isolate untrusted components.
- Run memory-checking tools during build/test.

### 13.1. Guard Pages

A guard page is a protected page placed adjacent to regions like stacks or buffers. Accessing the guard triggers a fault to catch boundary overruns. Guard pages aid detection yet do not replace bounds checks; bugs can write elsewhere without touching the guard.

### 13.2. ASLR and NX/DEP

ASLR randomizes memory layouts across runs to hinder address guessing. NX/DEP blocks executing instructions from data regions. They mitigate exploitation rather than eliminating memory-safety bugs.

### 13.3. Memory-Safe Design and Instrumentation

Runtimes or platforms can provide bounds checks, ownership enforcement, reference validation, quarantine allocators, canaries, sanitizers, or memory tagging. These tools catch bugs earlier and yield stronger evidence, though coverage depends on configuration and executed paths.

### 13.4. Bounds Checks and Size Arithmetic

Before accessing a buffer, validate both offset and requested length. Avoid additive checks that can overflow; comparing offset against total length and subtracting remaining space is less error-prone.

~~~text
if offset > buffer_length:
    return INVALID_RANGE
if requested_length > buffer_length - offset:
    return INVALID_RANGE

access(buffer, offset, requested_length)
~~~

This is pseudocode. Actual numeric types and operations must be chosen to prevent overflow, underflow, or unintended type conversions.

## 14. Distinguishing Memory Faults from Resource and Business Errors

Systems encounter many error classes; do not apply one strategy to all:

| Error Type | Examples | Typically Appropriate Strategy |
|---|---|---|
| Input/business errors | Malformed data, insufficient business privileges | Reject request and return clear error |
| Transient resource errors | Quota hit, I/O timeout, dropped connection | Bounded retry, backoff, circuit breaker |
| Isolatable programming faults | Plugin accesses invalid memory in separate process | Stop worker, capture dump, restart |
| Main-process memory faults | Suspected heap/stack or runtime invariant corruption | Fail-fast is usually safer than continuing |
| Severe hardware errors | Uncorrectable memory error | Follow OS/hardware policy; consider isolating node |
| Durable data faults | Partial records or bad checksums | Journals, restores, replicas, or verified repairs |

### 14.1. Retries Do Not Fix Programming Errors

Retries help transient errors when operations are safely repeatable. Re-executing an instruction dereferencing a bad pointer simply repeats the fault. Fix the cause or restart from a trusted boundary.

### 14.2. Timeouts Do Not Mean Operations Stopped

An operation may time out at the caller while still running in a worker or device. Before freeing buffers or reassigning resources, verify the old operation has genuinely canceled or completed.

## 15. Analyzing a Memory Access Fault

When facing an access violation or memory exception, gather evidence before deciding recovery:

1. **Exception type:** page fault, protection fault, illegal instruction, stack overflow, or machine-check?
2. **Faulting instruction:** what were the instruction address, thread, and call stack?
3. **Accessed address:** which virtual address was read, written, or executed?
4. **Operation type:** read, write, execute, or privileged access?
5. **Mappings and permissions:** was the region mapped, and with what permissions?
6. **Region lifecycle:** was it allocated, freed, unmapped, or reused?
7. **Data provenance:** did the address or size come from external input?
8. **Other threads:** was there a race, use-after-free, or concurrent mutation?
9. **Runtime state:** could the allocator, stack, locks, or exception subsystem be corrupted?
10. **Prior side effects:** which data/files/requests were already modified or sent externally?
11. **Recovery boundary:** do the operation, request, worker, or whole process retain trustworthy state?
12. **Evidence to preserve:** which dumps, minimal logs, build IDs, symbols, and runtime configs must be kept?

### 15.1. Reading Crash Dumps

When inspecting dumps, match instruction addresses and stacks against symbols from the exact build. A single numeric address rarely suffices. Inspect relevant registers, call stacks, access types, memory regions, and allocation history if tooling provides it.

### 15.2. Proximate Cause vs. Root Cause

The faulting instruction is where the system caught the error, yet the bug may predate it. For instance, an earlier buffer overflow may corrupt a pointer, crashing only operations later upon dereference.

Fixing the crashing line alone may miss the root cause. Find where the invariant first broke.

## 16. Testing and Tools for Detecting Memory Faults

Tools can help detect or narrow down causes:

- **Address/memory sanitizers:** detect certain out-of-bounds, use-after-free, or invalid accesses in supported builds.
- **Undefined-behavior instrumentation:** catches operations or behaviors violating compiler/runtime contracts.
- **Guard allocators/pages:** insert protected regions to catch boundary overruns.
- **Heap verifiers:** inspect allocator metadata for corruption.
- **Crash dumps/debuggers:** inspect CPU, stack, and memory state at failure time.
- **Fuzzing:** generate diverse inputs to expose crashing paths.
- **Stress/concurrency tests:** vary scheduling and load to uncover rare races.
- **Hardware error reporting:** track ECC, machine-check, and hardware events if supported by the platform.

### 16.1. Tools Do Not Prove Complete Safety

Sanitizers catch only bugs triggered within their monitored scopes and executed paths. Fuzzing does not cover all inputs; stress tests do not hit every interleaving; crash dumps capture only a single instant.

Robust outcomes combine testing, lifetime/ownership reviews, boundary design, and production monitoring.

### 16.2. Production Diagnostics

Production systems should record enough diagnostics without spreading failures. Capture error codes, build IDs, process/thread IDs, timestamps, exception types, faulting addresses, and correlation IDs. Avoid dumping full memory or sensitive data into logs without proper data-protection policies.

## 17. Real-World Scenario: Plugin Causing an Access Violation

A server application loads plugins to format data. A plugin receives a buffer from the host yet writes past its allocated size. If the plugin runs in-process, the bug can corrupt host heap or data.

### 17.1. Running In-Process

- The OS may block an access crossing into an unpermitted page and raise an access violation.
- Yet if the overflow remains inside mapped pages, adjacent data can be destroyed silently without faulting.
- The host can no longer trust its allocator, object graph, or runtime state.
- Catching the exception and continuing the host can spread corruption.

Here, fail-fast is often safer unless state integrity can be proven.

### 17.2. Running the Plugin in a Separate Process

- The host passes data via a size-bounded message protocol.
- The worker runs the plugin inside an isolated address space.
- If the worker faults, the supervisor logs exit status/dumps and removes the worker from the pool.
- The host spawns a new worker and resends the request if idempotent.
- Shared data must be validated and committed through explicit protocols.

Containment protects the main process. Still, worker restarts do not undo external side effects already triggered prior to the crash.

## 18. Real-World Scenario: Page Fault or Access Violation?

A program accesses a virtual address and encounters a page fault. Analyze the cause before concluding it is a bug:

| Observation | Possible Interpretation | Handling Direction |
|---|---|---|
| Valid page, not yet resident | Demand paging | Kernel loads page and retries instruction |
| Shared page, first write | Copy-on-write | Kernel copies page and updates mapping |
| Stack page with expansion enabled | Stack growth | Kernel/runtime expands stack if valid |
| Address outside process regions | Invalid mapping | Report access error |
| Write to read-only page without COW | Protection violation | Report access violation |
| Execute on NX page | Execute protection | Report memory execution fault |

Application-visible exception names may lack detail to distinguish these cases. Use OS telemetry, debuggers, or dumps for precise diagnosis.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Every page fault is a bug." | Demand paging and copy-on-write generate normal page faults. |
| "Page faults and access violations are the same." | Kernels handle valid page faults; access violations breach address/permission contracts. |
| "Catching an access violation lets you continue safely." | Catching only observes the event; heap, stack, or invariants may be corrupted. |
| "No fault means no memory bug." | Out-of-bounds accesses can hit mapped regions and cause silent corruption. |
| "Thread-safe functions can be called from signal handlers." | Async handlers have strict constraints; thread-safe functions can deadlock if re-entered while holding internal locks. |
| "Retrying is always good recovery." | Retries suit transient repeatable errors; bad pointers repeat the fault. |
| "Process restarts automatically recover data." | Restarts do not roll back files, transactions, or external side effects. |
| "Guard pages stop all buffer overflows." | Guard pages catch boundary violations only when the protected page is touched. |
| "ASLR/NX eliminate memory bugs." | They raise exploitation difficulty without fixing logic or lifetime bugs. |
| "Every exception preserves exact CPU state to resume." | Certain aborts or hardware faults cannot be safely resumed. |
| "Faults always occur where the bug was introduced." | Bugs may surface long after state was initially corrupted. |

## 20. Resilience Design Checklist

When designing fault-tolerant runtimes or applications, ask:

1. Which exceptions are handled by the kernel, runtime, and application?
2. Are handleable page faults distinguished from access violations?
3. Do memory regions have clear mappings, permissions, and lifetimes?
4. Are guard pages or stack/heap corruption detectors in place?
5. Do fault handlers run in restricted contexts using safe APIs?
6. Are detect, handle, and recover clearly separated?
7. After a fault, which invariants remain trustworthy and what is the evidence?
8. Should the process fail-fast rather than continue in place?
9. Are untrusted components isolated in separate processes?
10. Does durable data have journals, transactions, checkpoints, or replicas?
11. Are retries bounded and idempotent?
12. Can cleanup safely run after this type of fault?
13. Can supervisors restart workers and verify health?
14. Do crash dumps/logs give sufficient diagnostics while protecting sensitive data?
15. Have sanitizers, fuzzing, stress tests, and fault injection been run?

## 21. Applied Exercises

### Exercise 1 — Classify the Exception

A CPU detects that a target page is not yet loaded into RAM. Explain why this may be a valid page fault and describe the path allowing the instruction to resume.

### Exercise 2 — Page Fault or Access Violation

A thread writes to a read-only memory region. Explain what metadata the kernel must inspect to decide whether this is copy-on-write or a protection violation.

### Exercise 3 — Catch and Continue

A runtime allows catching access violations. List invariants that may already be broken and explain why continuing execution can be unsafe.

### Exercise 4 — Silent Out-of-Bounds Access

A buffer is overwritten past its end, yet the target address remains inside mapped pages. Explain why the CPU might not fault and which tools help detect it.

### Exercise 5 — Stack Overflow

A program overflows its stack due to deep recursion. State why the handler may lack stack space to run and what emergency mechanisms the runtime can prepare ahead of time.

### Exercise 6 — Choose Recovery Boundaries

An untrusted data-processing plugin frequently triggers access violations. Compare running it in the main process vs. a separate process, covering containment, restarts, and external side effects.

### Exercise 7 — Restarts and Partial Data

A worker crashes after writing half a record to a file. Propose how journals, checksums, atomic replacement, or transactions can detect and recover state.

### Exercise 8 — Retry or Fail-Fast

Given: I/O timeout, invalid pointer, uncorrectable memory error, and checksum mismatch. Select retry, rollback, restart, or fail-fast, explaining prerequisites for each.

## 22. Conclusion

Processors and operating systems provide mechanisms to detect, isolate, and report abnormal execution conditions. Yet detectability does not equal recoverability. Page faults can be normal virtual memory operations; access violations typically point to broken addresses, permissions, or lifetimes; and severe hardware faults can render process state untrustworthy.

Recovery design must identify the cause, intact invariants, completed side effects, and safe rollback boundaries. When memory state is suspected corrupt, fail-fast paired with restarting from durable data is usually safer than forcing continuation in the same process. Containment, transactions, journals, checkpoints, idempotency, crash dumps, and memory testing enable fault-tolerant systems without assuming every fault can simply be caught and ignored.
