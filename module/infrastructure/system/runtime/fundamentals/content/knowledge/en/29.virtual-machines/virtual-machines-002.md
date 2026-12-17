# Virtual Instruction Sets and Machine State to Maintain

## 1. Why Does a Virtual Machine Need Its Own Instruction Set and State?

A virtual machine (VM) creates an execution environment described by a set of rules and machine state. A guest program or operating system sees a machine with CPUs, memory, devices, or an abstract execution model. The software managing the VM must maintain that state so that every observable operation adheres to the VM's contract.

A VM can be implemented in several ways: interpreting instructions one by one, translating instructions into real machine code, combining an interpreter with a JIT compiler, or using hardware-assisted virtualization. Regardless of the implementation technique, the VM must ensure that the state observed by the guest conforms to the semantics of the virtual instruction set.

This lesson belongs to the **Virtual Machines** chapter of **RUNTIME_FUNDAMENTALS** — studying runtimes independent of any programming language. Per the module's scope, runtime here refers to the runtime of **programs and software in general**, not specific to any single programming language. Therefore, this lesson examines both system VMs that emulate/virtualize a computer and process/application VMs that provide an abstract execution machine.

**Key takeaway:** the virtual instruction set defines what the machine can do; the machine state defines where the machine is and what data it currently holds. Every instruction, control transfer, I/O operation, exception, snapshot, or migration must preserve the consistency of that state.

## 2. What Is a Virtual Machine?

A **virtual machine** is a machine environment created and managed by software. The guest uses the virtual machine interface instead of depending directly on every detail of the physical machine.

Two broad categories are commonly encountered:

| Category | What the VM Provides | Example Role |
| --- | --- | --- |
| **System VM** | A virtual computer with CPU, memory, devices, and firmware/boot environment at the platform level | Running a guest operating system or an isolated software stack |
| **Process/application VM** | An abstract execution model for a process or workload | Running bytecode, a virtual instruction set, modules, or managed programs |

This classification is based on environment scope. Practical implementations may combine multiple layers of VMs, containers, host runtimes, and hypervisors.

### Common Ground

Whether a VM models an entire computer or merely a program's execution environment, it still requires:

- A model of allowed instructions or operations.
- A current execution state.
- Rules for transitioning from one state to the next.
- Handling for errors, exceptions, interrupts, or asynchronous events.
- Resource and lifecycle management mechanisms.
- A way to map virtual execution onto host resources.

## 3. What Is a Virtual Instruction Set?

A **virtual instruction set** defines the operations that a virtual machine understands. Each instruction has a well-defined meaning: which data it reads, which data it writes, how it modifies state, what errors it can raise, and which conditions redirect the execution flow.

A virtual instruction set may describe:

- Arithmetic and logical operations.
- Reading/writing registers or an operand stack.
- Memory access.
- Jumps, function calls, and returns.
- Creating or inspecting objects/handles.
- Performing I/O or invoking VM services.
- Synchronization, atomic operations, or task state transitions.
- Raising traps, exceptions, or terminating execution.

A virtual instruction set does not have to resemble a physical CPU instruction set. It may use virtual registers, an operand stack, object references, typed instructions, or higher-level operations than real machine instructions.

## 4. Virtual Instruction Sets vs. Physical Instruction Sets

| Physical Instruction Set (ISA) | Virtual Instruction Set |
| --- | --- |
| Defined by the CPU or hardware architecture | Defined by the VM/runtime or virtual platform |
| Contract between machine code and CPU | Contract between guest/program and VM |
| Has architecture-defined registers, memory addressing, privileges, and exceptions | May have virtual registers, virtual stacks, objects, handles, or virtual devices |
| Executed directly by the CPU or via hardware mechanisms | VM may interpret, translate, JIT, or use hardware virtualization |
| Tied to a specific ISA architecture/version | Can be designed more independently of the host ISA |

A virtual ISA can be translated to many different physical ISAs. This is one way to achieve portability, provided semantics, data types, memory model, and underlying services are clearly defined.

## 5. Register Machine and Stack Machine Models

A VM can choose different instruction models:

### Register Machine

Instructions operate on named or numbered virtual registers:

~~~text
LOAD  r1, [address]
ADD   r2, r1, r3
STORE [result_address], r2
~~~

The virtual machine must maintain the value of each virtual register and related control state.

### Stack Machine

Instructions take operands from a virtual stack and push results back:

~~~text
PUSH  10
PUSH  20
ADD
STORE result
~~~

After the two PUSH instructions, the stack holds two values; ADD pops two operands, computes the sum, and places the result onto the stack according to VM rules.

### Hybrid Models

A VM can combine registers, an operand stack, local variable slots, and an object heap. The representation affects instruction size, dispatch cost, optimization potential, and how state is saved.

## 6. Semantics of an Instruction

An instruction must be defined clearly enough that all implementations produce the same observable result.

An instruction specification typically requires:

- Opcode and operand format.
- Data types and operation size.
- State read.
- State written.
- Overflow, rounding, or conversion rules if applicable.
- Trap/exception conditions.
- Rules for updating the instruction pointer/program counter.
- Impact on memory ordering or synchronization if the instruction is involved.

For example, an ADD instruction may be specified to read two operands, compute the sum according to the defined data type, write the result to the destination, and update the PC. If the operation can overflow, the VM must define whether the result wraps, traps, sets flags, or uses other semantics.

One cannot guess semantics solely from an opcode name. Different VMs may establish different rules for instructions bearing the same name.

## 7. The Fetch, Decode, and Execute Loop

A simple interpreter can operate using a loop:

~~~text
while machine_is_runnable:
    instruction = fetch(memory, program_counter)
    decoded = decode(instruction)
    result = execute(decoded, machine_state)
    machine_state = commit(result)
~~~

General steps:

1. **Fetch:** retrieve the instruction at the address/index pointed to by the PC.
2. **Decode:** determine the opcode, operands, and data types.
3. **Execute:** perform computation or request a service.
4. **Commit/update:** write changes to machine state according to instruction rules.
5. **Dispatch:** continue to the next instruction, branch to a handler, or yield control.

Actual implementations may fuse, reorder, or optimize these steps. However, observable results must remain equivalent to the virtual ISA semantics.

## 8. What Does Virtual Machine State Consist Of?

**Machine state** is the set of information sufficient to determine what state the virtual machine is in and to continue executing properly from there.

For a system VM, state may include:

- General-purpose registers.
- Floating-point/vector registers.
- Program counter/instruction pointer.
- Flags and control registers.
- Stack pointer and privilege/mode state.
- Memory map, page tables, or memory virtualization configuration.
- Pending interrupts/exceptions and CPU state.
- Virtual device state, timers, and pending I/O.

For a process/application VM, state may include:

- Virtual PC or next instruction position.
- Virtual registers or operand stack.
- Call frames and local variables.
- Heap, object references, and metadata.
- Exception state and pending events.
- Task/thread state and scheduler metadata.
- Pending I/O requests, handles, and continuations.

Not every VM stores all state in the same structure. What matters is fully identifying all state that affects execution results.

## 9. Architectural State vs. Implementation State

A distinction must be made between:

- **Architectural/guest-visible state:** state that the guest program or operating system is permitted to observe under the virtual ISA.
- **Implementation/host state:** internal data used by the VM for faster execution or host management, such as decode caches, JIT code caches, host register mappings, scheduler queues, and auxiliary metadata.

Host state can be recreated or discarded as long as observable results do not change. Guest-visible state must be preserved according to the contract.

For example, an interpreter may cache decoded instructions. If the cache is cleared, the VM can still re-decode from virtual memory without changing semantics. However, if a virtual register is lost, the guest program may produce wrong results.

## 10. Program Counter and Execution Position

The **Program Counter (PC)** or instruction pointer identifies the position of the instruction that the VM will execute next according to its rules.

The PC changes when:

- An instruction completes normally.
- A branch/jump instruction redirects execution.
- A call/return changes control flow.
- An exception/trap transfers to a handler.
- An interrupt or event causes the VM to switch to a handler.
- The VM stops, yields, or resumes.

A common bug is updating the PC at the wrong time when an instruction raises an exception. The VM must define whether the observable PC is the faulting instruction, the next instruction, or another location per the virtual ISA. This rule affects retries, debuggers, and exception handlers.

## 11. Registers, Flags, and Control State

For register-based VMs, register state must be maintained accurately across instructions and task switches.

A register may hold:

- Integers, floating-point numbers, or vectors.
- Addresses or references.
- Temporary computation values.
- Stack pointer, frame pointer, or control values.

Flags/control state may represent zero, carry, overflow, interrupt enable, execution mode, or other special states depending on the VM.

If the VM uses host registers to hold virtual registers, it must track which virtual value resides in which host register. On context switches, host function calls, or traps, this mapping must be saved/restored or reconstructed accurately.

## 12. Virtual Memory and Address Spaces

A VM typically provides an address space used by the guest. That space can be mapped to host memory:

- Guest virtual address.
- Guest physical address in a system VM.
- Host virtual address.
- Host physical memory/page backing.

Translation tiers vary by architecture and implementation. A system VM may have multiple translation layers; a process VM may map an object heap or virtual memory region into the host process's address space.

### What Must Be Maintained

- Access permissions and protection.
- Mapping between guest addresses and backing memory.
- Page permissions and dirty/accessed state if applicable.
- Alignment rules and access sizes.
- Consistency when pages are moved, copy-on-write, or snapshotted.

The guest must not be permitted to arbitrarily read/write host memory outside regions authorized by the VM.

## 13. Call Stack, Frames, and Function State

A VM may maintain separate stacks/frames for each thread or task. A frame may contain:

- Return location.
- Local variables or register slots.
- Operand stack base/top.
- Arguments.
- Exception handler metadata.
- Reference to the parent frame or caller.
- Debug/unwind information.

When calling a function, the VM creates or sets up a frame according to virtual ISA semantics. On return, it restores the previous frame and sets the PC to the saved location.

If the VM supports coroutines, fibers, or task suspension, frames may exist even while a task does not occupy a host thread. The runtime must retain enough state to resume the task later.

## 14. Heap, Object References, and Metadata

For object-managing VMs, machine state also involves the heap:

- Memory regions holding objects.
- Object headers and metadata.
- References between objects.
- Allocation/reclamation state.
- GC roots or reference handles if a collector exists.
- Finalization/cleanup state depending on the model.

A virtual reference is not necessarily a raw host pointer. A VM may use handle tables, compressed references, object IDs, or other representations to support relocation, isolation, and garbage collection.

If a collector moves objects, references held in registers, stacks, or the heap must be updated or mapped according to the mechanism defined by the VM.

## 15. Machine State Must Be Updated Consistently

Each instruction modifies part of the machine state. The VM must ensure changes follow semantics and never leave state in an invalid form observable by the guest.

Example of an add instruction:

~~~text
before:
    PC = 100
    r1 = 12
    r2 = 30
    r3 = 0

execute ADD r3, r1, r2

after:
    PC = next_instruction
    r1 = 12
    r2 = 30
    r3 = 42
~~~

If an instruction fails before commit, the VM needs clear rules on which parts of state changed and which did not. This is especially important for instructions with multiple effects or those that access memory/I/O.

## 16. Atomicity and Precise Exceptions

A VM may need to ensure an instruction is observed as an atomic step under the architectural model, or determine exact state when an exception occurs.

**Precise exceptions** generally mean:

- Instructions preceding the faulting instruction have taken effect in architectural order.
- The faulting instruction is accurately identified.
- Subsequent instructions have not produced architectural effects that must not be observed.
- PC/register/memory state can be restored or handled per the contract.

This is the foundation for debuggers, exception handlers, restarts, and accurate virtual CPU emulation.

Not every VM requires all instructions to have the same level of atomicity. One must read the virtual ISA semantics, especially for I/O, atomic operations, and instructions with multiple effects.

## 17. How Does an Interpreter Maintain State?

An interpreter typically keeps machine state in host process data structures:

- PC stored in a variable or field of the VM context.
- Virtual registers in an array/structure.
- Operand stack in a dedicated memory region.
- Call frames managed in a frame stack.
- Heap and object metadata managed by the VM/runtime.

On each dispatch, the interpreter reads the current state, executes the instruction, and writes the next state.

### Trade-offs

- Easy to control semantics and inspect state.
- Easy to support debuggers, tracing, and instruction verification.
- Can incur fetch/decode/dispatch overhead per instruction.
- Requires careful state management when calling helpers or host APIs.

An interpreter is an implementation approach for a VM, not the definition of a VM.

## 18. JIT Compilers and Mapping Virtual State to Real CPUs

A JIT compiler translates a portion of virtual instructions into host machine code while the program runs. To do so, a JIT may:

- Map virtual registers onto host registers.
- Keep certain values in host registers across multiple virtual instructions.
- Eliminate operations that do not affect results.
- Combine multiple virtual instructions into a single machine-code sequence.
- Emit conditional checks and fall back to the runtime when needed.

Optimizations are only valid if observable results and state remain equivalent to the virtual ISA.

### Virtual State May Not Reside in Memory at All Times

A JIT can hold virtual registers in real CPU registers for speed. When an exception, safepoint, debugger pause, deoptimization, or context switch occurs, it must know how to write/restore virtual state values from wherever they are currently held.

## 19. Deoptimization and State Reconstruction

A JIT may optimize based on assumptions, such as a commonly observed data type or a rarely taken branch. If an assumption no longer holds, the VM may have to **deoptimize**: exit optimized code and return to the interpreter or less-optimized code.

To do this, the runtime requires metadata mapping:

- Which host register/stack slot holds which virtual value.
- Which virtual PC corresponds to which machine code location.
- Which virtual frames must be reconstructed.
- Which objects/references must be materialized.
- Which optimized-away values must be recomputed.

If state reconstruction is wrong, bugs may appear only when a rare branch, exception, or GC occurs.

## 20. Saving and Restoring Machine State

A VM needs to save/restore state when:

- A guest vCPU is switched out by the scheduler.
- A process VM task yields or waits for I/O.
- A VM exit occurs for hypervisor handling.
- A debugger pauses the VM.
- Taking a snapshot or checkpoint.
- Live migrating to another host.
- Suspending/resuming per platform lifecycle.

A context may include registers, PC, flags, stack state, control state, memory mappings, and related device state. The exact set of fields to save depends on VM type and suspension point.

### Save/Restore Must Have Matching Semantics

Saving one set of state and restoring without a field that affects execution can cause the guest to resume incorrectly. For instance, saving registers while omitting pending interrupts, timer deadlines, or I/O completions can alter behavior after resume.

## 21. Context Switching Between Virtual CPUs or Tasks

When the host scheduler switches a real CPU from one VM/task to another, the old task's VM state must be preserved and the new task's state loaded or reconstructed.

~~~text
VM/task A running
       |
       v
save A's required state
       |
       v
scheduler selects B
       |
       v
restore B's required state
       |
       v
VM/task B resumes
~~~

For a system VM, each virtual CPU has its own CPU state. For a process VM, each thread/task may have its own PC, stack/frames, and state.

Not every task switch requires saving the entire heap or all VM memory; most memory can remain in the address space while only the necessary context is switched.

## 22. Interrupts, Exceptions, and Traps

A VM must model events that alter execution flow:

- **Exception:** raised by an instruction or execution condition, such as division by zero or invalid memory access.
- **Interrupt:** an asynchronous event, such as a timer or a device signaling service needed.
- **Trap/hypercall:** an intentional control transfer to the VM monitor, hypervisor, or handler.

When an event occurs, the VM may need to:

1. Identify the event type and source.
2. Save necessary state.
3. Update PC/mode/privilege according to rules.
4. Transfer to a handler or host monitor.
5. Restore state and resume if permitted.

The virtual ISA must define which events are visible to the guest, which are handled by the hypervisor, and which are converted into errors in a process VM.

## 23. Virtual Devices and I/O State

A system VM typically emulates or virtualizes devices such as disks, network interfaces, timers, consoles, or interrupt controllers. Virtual devices have their own state:

- Registers or command queues.
- Buffers and descriptor rings.
- Pending requests.
- Completions not yet consumed by the guest.
- Pending interrupts.
- Device configuration and reset state.

If a VM snapshots CPU/memory while omitting device state, after restore the guest might see a submitted request whose completion vanished, or the device might repeat an operation.

### I/O Has Side Effects

An operation sending a packet or writing to storage may have already reached the device/remote peer prior to the snapshot. Restoring an older state could cause the guest to re-submit the operation. Device models, storage semantics, and protocols must be coordinated to avoid inconsistent results.

## 24. Timers and Clocks in a Virtual Machine

A VM can provide virtual clocks/timers to the guest. The hypervisor/runtime must define:

- Whether the guest observes time advancing according to wall clock or specific monotonic semantics.
- Whether timers count time during VM pause/suspend.
- How pending timers are saved/restored.
- How the virtual clock is adjusted upon host migration or resume.
- Whether multiple vCPUs observe the clock consistently enough.

If a VM is paused for 30 seconds, virtual timers may be configured to count or not count that pause interval depending on semantics. Guest applications need to know what clock/timer guarantees the platform provides.

## 25. Snapshots and Checkpoints

A **snapshot** typically saves VM state at a point in time to allow rolling back or creating a copy. A **checkpoint** typically emphasizes saving enough state to resume execution after stopping or recovery.

A consistent snapshot may require:

- CPU/vCPU state.
- RAM and memory mappings.
- Virtual devices and pending requests.
- Timer/interrupt state.
- Storage state or relationship with disk snapshots.
- Network/device connection state as supported by the platform.
- VM metadata and virtual hardware configuration.

### Crash-Consistent vs. Application-Consistent

- **Crash-consistent snapshot:** equivalent to an abrupt power-off; the OS/applications need recovery as after a crash.
- **Application-consistent snapshot:** applications coordinate or freeze at a safe point so related data reaches a more consistent state.

Snapshotting RAM and disk at incompatible times can produce a state the guest could never observe during normal execution.

## 26. Restore and Fork from Snapshot

Restore can resume a VM from a checkpoint or create a new VM from a snapshot. Both approaches have different implications:

- **Resume original:** continues the same execution lineage under the platform's contract.
- **Clone/fork:** creates one or more VMs starting with identical state that subsequently run independently.

If a cloned snapshot contains identities, keys, hostnames, machine IDs, network addresses, or transaction tokens, multiple VMs might accidentally share identities. Processes to regenerate identity or clone-aware handling in the guest are needed.

### State Outside VM Memory

Not all state resides inside a snapshot:

- Remote database sessions.
- Leases on coordination services.
- Distributed locks.
- Expired credentials or tokens.
- Network connections across NAT/load balancers.
- External side effects already executed.

After restore, external state may have changed. Applications need to reconnect, renew leases, re-authenticate, or reconcile business state.

## 27. Live Migration

**Live migration** moves a running VM from one host to another with minimized disruption.

A general workflow might be:

1. Prepare the destination host and verify compatibility.
2. Copy most memory while the guest continues running.
3. Track and resend modified pages (dirty pages).
4. Pause the guest at a synchronization point.
5. Transfer remaining CPU state, memory, and device state.
6. Restore the VM on the destination host.
7. Shift traffic or resource ownership per design.
8. Release the VM on the source host after confirming success.

This is a common model, not a mandatory algorithm for every hypervisor. Some platforms use post-copy, storage migration, or other techniques.

## 28. Host Compatibility and Virtual CPUs

To migrate or restore onto another host, the destination host must support the CPU/device features used by the VM or provide equivalent emulation mechanisms.

Differences may include:

- ISA extensions and feature bits.
- Additional register state.
- Control registers and virtualization features.
- Memory page sizes or capabilities.
- Interrupt controller and timer models.
- Virtual devices and device model versions.

A VM configured to expose a stable baseline set of CPU features may migrate more easily than a VM exposing every proprietary characteristic of the source host. In exchange, the guest might not utilize all newest hardware capabilities.

## 29. Concurrency and Multiple Virtual CPUs

A system VM can have multiple vCPUs. These vCPUs can be scheduled across multiple host CPUs and concurrently access guest memory.

The VM must maintain:

- Individual register/PC state for each vCPU.
- Shared memory and memory ordering per virtual architecture.
- Atomic operations and synchronization.
- Interrupt delivery and affinity if applicable.
- Observable ordering of I/O and shared devices.
- Consistent pause/resume state across vCPUs.

For a process VM, multiple threads/tasks can also share a heap or objects. The runtime must guarantee the synchronization semantics published by the VM.

### Snapshotting Multiple vCPUs

If only one vCPU is stopped while another continues updating memory or device state, the snapshot may not represent a consistent state. Hypervisors typically need coordinated pauses/barriers or equivalent mechanisms to capture state.

## 30. Memory Ordering and Atomic Operations

A virtual ISA or memory model may specify the order in which loads/stores are observed across vCPUs/threads. The host CPU may have a different memory model; the VM implementation must ensure the guest observes the published semantics.

For example:

- The guest requires an atomic compare-and-swap.
- The guest uses a memory barrier before publishing data.
- Two vCPUs update a shared structure.

The VM may use hardware atomic instructions, locks, emulation, or translation. However, it must not weaken semantics required by the guest simply because the host has a different mechanism.

## 31. Isolation and Security Boundaries

VMs are frequently used to isolate guests from the host or from other VMs. Isolation depends on:

- Memory isolation and mapping control.
- Privilege boundaries and virtualization modes.
- Device, DMA, and IOMMU controls where present.
- Allowed hypercalls/APIs.
- File, network, and shared folder controls.
- How untrusted guest inputs and images are handled.
- Hypervisor, emulator, and device model patches.

A virtual machine is not automatically secure just because it is called a "virtual machine." Bugs in the hypervisor, emulator, or virtual devices can weaken isolation. Resource-sharing configurations can also open unintended access paths.

## 32. Saving State and Format Compatibility

State snapshots/checkpoints typically require a versioned storage format:

- VM configuration and virtual hardware version.
- CPU/device state schema.
- Memory metadata.
- Pending events/interrupts/timers.
- Disk snapshot references.
- Runtime/hypervisor metadata.

When formats change, restore software needs to know how to read older versions, convert state, or reject if incompatible.

Do not serialize raw host pointers or process-dependent addresses into snapshots that may be restored on another host. Use identifiers, offsets, managed handles, or representations with reproducible rules.

## 33. Debugging and Inspecting Virtual Machine State

To investigate a hung or misbehaving VM, both guest-visible state and management state must be inspected:

- PC and recent instructions.
- Registers/operand stack.
- Call stack/frames and task state.
- Pending exceptions/interrupts.
- vCPU scheduling and descheduled duration.
- Memory mappings and page faults.
- Device queues, I/O completions, and interrupts.
- Virtual clocks/timers and deadlines.
- VM exit/hypercall reasons.

### Tracing Instructions and State Transitions

Tracing can record instructions, PC, register changes, and related events. However, full tracing can incur high overhead and generate vast amounts of data. Use sampling, ring buffers, or selective tracing.

With a JIT, the debugger needs mappings from host machine code back to virtual PCs and corresponding frames. Without metadata, stack traces or breakpoints might not match guest-observed locations.

## 34. Performance and Cost of Maintaining State

A VM can incur overhead from:

- Instruction decode and dispatch.
- Translation/JIT compilation.
- Saving/restoring registers and control state.
- VM exits/entries and hypercalls.
- Memory address translation.
- Device emulation and I/O interception.
- Synchronization between vCPUs.
- Snapshot dirty-page tracking and migration.

Hardware virtualization can reduce the cost of some operations but does not eliminate all overhead. I/O, page faults, interrupts, nested virtualization, or device emulation can still be significant.

### Optimizations Must Not Corrupt Guest State

A VM can cache, batch, reorder internally, or JIT code as long as observable semantics are preserved. A valid optimization must preserve results, exception behavior, memory ordering, and state at points observable by the guest/debugger/runtime.

## 35. Common Bugs in Maintaining Machine State

| Bug | Possible Consequence |
| --- | --- |
| Incorrect PC update on branch/exception | Repeating instructions, skipping instructions, or resuming at wrong position |
| Virtual registers not saved/restored | Incorrect computation results after context switch |
| Inconsistent stack/frame metadata | Wrong returns, broken exception/unwind handling |
| Stale memory mapping | Reading/writing wrong pages or violating isolation |
| Lost pending interrupt | Guest misses events or timers |
| Device queue not snapshotted | Lost I/O, duplicate I/O, or wrong completions |
| Virtual clock shifts outside contract | Broken timeouts and schedules |
| Wrong JIT state map | Deoptimization/GC/debugger restores wrong values |
| Unsynchronized CPU and memory snapshot | Guest restores into an impossible state |
| Unchanged identity restored on clone | Duplicate machine IDs, keys, or network identities |
| Incompatible host features | VM fails to start or executes wrongly after migration |
| Weakened memory ordering | Race conditions and inconsistent data |

## 36. Comprehensive Example: An Instruction Causing a Page Fault

Suppose a virtual CPU executes an instruction reading data from a guest address:

~~~text
LOAD r1, [guest_address]
~~~

General sequence:

1. The VM fetches the instruction at PC.
2. Decodes opcode LOAD, destination register, and target address to read.
3. Checks access permissions and translates the guest address.
4. If mapping is valid, reads data, updates r1, and advances PC.
5. If a page fault occurs, does not commit the LOAD result as if it succeeded.
6. Saves required state and transfers to the handler per virtual architecture.
7. Guest OS handles the fault, possibly creating a mapping or denying access.
8. Upon continuation, the VM resumes according to defined PC and state semantics.

If the hypervisor uses nested translation, faults may need to be distinguished between guest page faults and mapping errors at the host/hypervisor tier. Details depend on the architecture and virtualization mode.

This example illustrates that a VM does not merely "run instructions"; it must also maintain consistent PC, registers, memory translation, privileges, and exception state.

## 37. VM Design and Operations Checklist

- [ ] Clearly define the virtual ISA and semantics of each instruction.
- [ ] Identify guest-visible state and implementation-only state.
- [ ] Preserve PC, registers, flags, stack, and control state.
- [ ] Specify exact exception, trap, and interrupt behavior.
- [ ] Maintain memory mappings, permissions, and isolation.
- [ ] Manage object/reference/GC state if the VM has a managed heap.
- [ ] Save/restore complete context on yield, switch, or pause.
- [ ] Coordinate CPU, memory, timer, and device state during snapshots.
- [ ] Define virtual clock and suspend/resume behavior.
- [ ] Preserve memory ordering and atomic semantics.
- [ ] Verify CPU/device compatibility during restore or migration.
- [ ] Version snapshot/state formats and have a migration strategy.
- [ ] Protect the hypervisor, emulator, device models, and VM boundaries.
- [ ] Provide trace/debug metadata to inspect virtual PC and state.
- [ ] Test exceptions, page faults, pending I/O, pause/resume, and migration.

## 38. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "A virtual machine is just an ordinary process." | A system VM models a machine with CPU, memory, and devices; a process VM can provide its own execution model. |
| "A virtual instruction set is always a language's bytecode." | A virtual ISA can also describe a virtual CPU/computer at the system level. |
| "A VM only needs to save registers." | There are also PC, memory mappings, control state, interrupts, timers, devices, and I/O state. |
| "Host registers are the virtual registers." | Host registers are merely implementation resources; the VM must maintain mappings to guest-visible state. |
| "An interpreter is the only way to execute a VM." | A VM can interpret, JIT, translate, emulate, or use hardware virtualization. |
| "A JIT can optimize arbitrarily because the guest doesn't see machine code." | A JIT must preserve results, exceptions, memory ordering, and state semantics of the virtual ISA. |
| "A RAM snapshot is a complete VM snapshot." | CPU, devices, timers, storage, and pending I/O must be considered. |
| "Restoring a snapshot always resumes the same external world." | Remote sessions, leases, tokens, networks, and side effects may have changed. |
| "Live migration only needs to copy RAM." | There are also CPU state, dirty pages, device state, timers, and resources outside the VM. |
| "All hosts with the same CPU architecture can live-migrate." | CPU features, device models, control state, and hypervisor compatibility may still differ. |
| "A virtual clock is always identical to the host wall clock." | A VM has its own clock/timer semantics and may handle pause/suspend differently from the host. |
| "A VM automatically guarantees absolute isolation." | Isolation depends on the hypervisor, device models, mappings, configuration, and patches. |

## 39. Self-Check

**Question 1.** How does a virtual instruction set differ from a physical CPU instruction set?

**Question 2.** How do a system VM and a process/application VM differ in the scope of the machine they provide?

**Question 3.** Why is the PC an important part of machine state?

**Question 4.** How does guest-visible state differ from implementation/host state?

**Question 5.** Why must an interpreter and a JIT produce results equivalent to the virtual ISA?

**Question 6.** When a JIT deoptimizes, what metadata does the VM need to reconstruct state?

**Question 7.** Why must a snapshot coordinate CPU, memory, and device state?

**Question 8.** Depending on which semantics might a timer expire differently after a VM pause?

**Question 9.** Why can restoring or cloning a snapshot cause duplicate identities or side effects?

**Question 10.** Why does sharing the same CPU architecture not guarantee live migration compatibility across all hosts?

### Suggested Answers

1. A physical ISA is the machine code contract with the CPU; a virtual ISA is the contract between guest/program and VM, which can be higher-level and interpreted/translated/JIT-compiled.
2. A system VM provides a virtual computer including CPU, memory, and devices; a process VM provides an abstract execution environment for a single process/workload.
3. The PC determines the next instruction; if saved/restored incorrectly, the VM may skip instructions, repeat instructions, or resume wrongly after an exception/context switch.
4. Guest-visible state is what the guest can observe per contract; host state consists of internal details that can be recreated without altering semantics.
5. Because the guest relies on virtual ISA semantics, not the implementation method; interpreters/JITs must yield equivalent results and observable behavior.
6. Mappings of host registers/stack slots to virtual values, virtual PC, frames, objects to materialize, and optimized-away values.
7. Because the CPU may be waiting on I/O, devices have pending completions, and memory holds related state; capturing at mismatched times can produce an inconsistent state.
8. Timers may use a clock that includes suspend/pause duration or a clock that excludes it; the virtual clock contract decides.
9. External state such as machine IDs, keys, leases, connections, and transactions may not be snapshotted or may have changed; cloning can duplicate identities/operations.
10. Hosts may differ in CPU features, control state, device models, timers, and hypervisor versions; guest-visible virtual CPU compatibility must be verified.

## 40. Key Takeaways

When analyzing a virtual machine, ask:

1. **What model does the VM provide?** A system-level virtual computer or a process execution model?
2. **What does the instruction set specify?** Are operands, data types, side effects, PC updates, and exception semantics clear?
3. **What state must be preserved?** PC, registers, stack, memory, control, timers, interrupts, devices, and I/O?
4. **How does the host execute virtual instructions?** Interpreter, JIT, emulation, or hardware virtualization?
5. **Are stop/resume points consistent?** Do save/restore, context switches, snapshots, and migration preserve sufficient state?
6. **What can the guest observe?** Do memory ordering, clocks, device completions, exceptions, and isolation adhere to the contract?

The virtual instruction set defines what operations the machine can perform; machine state defines the execution position, registers, stack, memory, control state, and pending events. A VM can use an interpreter, JIT, emulation, or hardware virtualization, yet every implementation must preserve the semantics observed by the guest. During context switches, exception/I/O handling, snapshots, restores, or live migrations, CPU state must be coordinated with memory, timer, and device state to avoid losing, duplicating, or corrupting operations.

For **runtimes of programs and software in general**, understanding virtual ISAs and machine state helps explain how a VM executes programs, optimizes without changing semantics, recovers accurately after interruptions, and maintains consistency between the guest and host resources.
