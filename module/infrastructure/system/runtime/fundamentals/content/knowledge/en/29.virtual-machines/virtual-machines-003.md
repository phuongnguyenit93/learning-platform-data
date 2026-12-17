# Loading, Verifying, and Executing Code in a Managed Environment

A program can be executed directly from machine code targeting a processor, or through a managed execution environment. In the second model, the program is typically transformed into an intermediate representation or bytecode. A component called a **managed execution virtual machine** loads the code, verifies its structure and validity rules, links necessary components, initializes runtime state, and then executes instructions using an interpreter, JIT compiler, or ahead-of-time compiled code.

This pipeline creates an abstraction layer between the program and the hardware. The same intermediate code format can run across multiple platforms if each platform has a compatible VM and provides the required runtime services. In return, the program must conform to the code format, verification rules, internal ABI, and constraints specified by the execution environment.

Within the **RUNTIME_FUNDAMENTALS** module, this lesson addresses the runtime of programs and software in general, independent of any specific programming language. It is necessary to distinguish a managed execution VM from a system virtual machine: the former executes code or modules inside a process/runtime; the latter virtualizes a computer to run a guest operating system. Both use the concept of a virtual machine, yet have different goals, boundaries, and management mechanisms.

## 1. What Is a Virtual Machine in a Runtime?

### 1.1. Abstract Execution Environment

A **Virtual Machine (VM)** is an environment that emulates or provides an abstract execution interface. In the context of this lesson, a managed execution VM defines an instruction set, data model, and operational rules that a program can use without directly depending on every detail of the physical CPU.

A VM may provide:

- An intermediate instruction set or virtual instruction set.
- A stack, virtual register, or frame model for execution.
- Rules for function calls and control transfer.
- A data type model and validity verification.
- Memory and object lifetime management.
- Exception, thread, and synchronization mechanisms.
- A bridge to native libraries or host services.
- A module loader, linker, and versioning mechanism.

A VM is not necessarily a separate process. It is usually a runtime component running inside the application process, although some architectures may use separate processes to isolate or manage multiple VMs.

### 1.2. Managed Execution VM vs. System VM

| VM Type | Unit Executed | Primary Boundary | Example Purpose |
|---|---|---|---|
| Managed execution VM | Bytecode, modules, or intermediate code | Runtime and program | Code verification, memory management, executing portable code |
| System VM | A virtual computer with virtual CPU, memory, and devices | Hypervisor and guest OS | Running a separate OS or workload |
| Process/container isolation | Processes or process groups in namespaces/cgroups/sandboxes | Kernel and OS isolation mechanisms | Limiting process resources and privileges |

A managed execution VM can manage instructions and objects at the runtime level. A system VM emulates or virtualizes hardware so a guest operating system can run as if on a separate machine. Containers typically share the host kernel and are not system VMs in the hypervisor sense.

### 1.3. VM Is Not Synonymous with Interpreter

A VM is an environment and execution model. An interpreter is merely one way to execute VM instructions. A VM may:

- Interpret instructions one by one.
- Compile certain regions to machine code via JIT.
- Use pre-compiled machine code (AOT).
- Combine multiple strategies depending on timing or module type.

Therefore, a VM should not be defined solely as a program that reads bytecode and executes it instruction by instruction.

### 1.4. Why Use a VM?

A managed execution environment can offer:

- Portability across platforms with compatible VMs.
- Bytecode verification before running.
- Centralized memory and object lifetime management.
- Controlled module loading and linking mechanisms.
- Optimization opportunities when the runtime observes actual behavior.
- Standardized bridges to the operating system or native code.
- Certain protection boundaries and resource limits.

These benefits do not appear automatically just because a VM exists. They depend on runtime design, the verifier, host APIs, security policies, and implementation.

## 2. Artifacts Loaded by the VM

### 2.1. From Source Code to Intermediate Code

A common pipeline:

~~~text
High-level source or input
          │
          ▼
Compiler / translator
          │
          ▼
Intermediate representation
          │
          ▼
Bytecode or module artifact
          │
          ▼
VM loader
~~~

An artifact may contain instructions, metadata, symbol tables, type descriptions, dependency information, debug information, and data needed for the runtime.

Not every VM uses bytecode. Some environments load modules compiled to native code while still managing lifecycle, memory, or execution contexts via their own runtime. The common thread is that the runtime has a contract for loading and managing executable components.

### 2.2. What Is Bytecode?

**Bytecode** is an abstract form of machine code designed for a VM rather than a specific physical CPU. Instructions may describe:

- Loading and storing values.
- Performing arithmetic/logic operations.
- Comparisons and branching.
- Calling functions or methods.
- Creating objects.
- Accessing fields or elements.
- Throwing or catching exceptions.
- Returning results or ending a frame.

Bytecode may be encoded as a byte sequence, while the meaning of each opcode is defined by the VM's instruction set.

### 2.3. Modules and Metadata

An artifact typically contains more than instructions:

| Component | Purpose |
|---|---|
| Header/magic | Identifies the artifact format |
| Format version | Indicates the format version |
| Instruction/code section | Contains executable code |
| Constant pool/data section | Contains constants and referenced data |
| Type metadata | Describes types, fields, and methods |
| Symbol/reference table | Identifies referenced components |
| Dependency metadata | Declares required modules or libraries |
| Entry point | Starting execution point if present |
| Verification metadata | Assists code verification if supported by the format |
| Debug/source metadata | Aids diagnostics and source mapping |

The VM must know which part is data, which part is instructions, and how to interpret each region. One must not assume every byte in an artifact is executable code.

### 2.4. Format and Versioning

The loader must verify whether the format is supported. Relevant factors include:

- Magic number or format identifier.
- Byte order and encoding.
- Format version.
- Instruction set version.
- Feature flags.
- Target runtime or platform profile.
- Required metadata and extensions.

An artifact produced by a newer compiler may fail to run on an older VM if it uses opcodes or metadata not yet supported by that VM.

### 2.5. Untrusted Artifacts

If an artifact comes from an external source, the loader must treat its contents as untrusted input until verification finishes. Headers, lengths, offsets, counts, and indices all need validation to prevent:

- Out-of-bounds reads.
- Excessive memory allocations.
- Accessing nonexistent sections.
- Infinite parser loops.
- References to wrong data regions.
- Triggering bugs in the verifier or loader.

Bytecode verification cannot compensate for a parser with memory safety bugs or unsafe size handling.

## 3. General Architecture of a Managed VM

### 3.1. Main Components

A VM may include:

~~~text
             Application / Host
                     │
                     ▼
               VM Runtime API
                     │
       ┌─────────────┼─────────────┐
       ▼             ▼             ▼
     Loader       Runtime       Host Bridge
       │          Services          │
       ▼             │              ▼
   Verifier          │        OS / Native APIs
       │             │
       ▼             ▼
    Linker       Memory / Thread /
       │         Exception / I/O
       ▼
  Execution Engine
   ├── Interpreter
   ├── JIT compiler
   └── AOT code
~~~

This is a conceptual diagram. An implementation may combine the loader and linker, or use a separate compiler service.

### 3.2. Loader

The loader reads the artifact, checks the format, creates an internal representation, and prepares the module for verification or linking.

### 3.3. Verifier

The verifier checks rules that the VM can verify statically or semi-statically: instruction structure, data types, control flow, reference bounds, and invariants of the execution model.

### 3.4. Linker/Resolver

The linker or resolver locates components referenced by the module, checks compatibility, and connects references to corresponding implementations or runtime handles.

### 3.5. Execution Engine

The execution engine executes instructions. It may use an interpreter, JIT, or AOT code and may switch strategies during the module's lifecycle.

### 3.6. Runtime Services

The VM typically provides runtime services: memory management, exceptions, threads, synchronization, type metadata, I/O bridge, timers, or profiling.

### 3.7. Host Bridge

The host bridge enables code inside the VM to request services from the external environment. It may be a native interface, system API, capability handle, or IPC. This is a critical boundary for ABI, ownership, and security.

## 4. The Loading, Verification, and Execution Pipeline

### 4.1. Conceptual Sequence

~~~text
Artifact discovered
        │
        ▼
1. Parse format and metadata
        │
        ▼
2. Validate structure and limits
        │
        ▼
3. Verify instructions and control flow
        │
        ▼
4. Resolve dependencies / link symbols
        │
        ▼
5. Initialize module and runtime state
        │
        ▼
6. Execute entry point or method
        │
        ▼
7. Monitor, optimize, and clean up
~~~

The actual order may vary. A VM might resolve certain dependencies before or after verification; lazy-load modules; or perform part of verification when code is first invoked. What matters is knowing the runtime's exact contract and not assuming all implementations share the same pipeline.

### 4.2. Parse Before Trusting Data

The parser must verify file structure, lengths, offsets, indices, and versions. If a field points to a data region outside the artifact, the loader must reject it rather than continuing to read arbitrarily.

### 4.3. Verification Before Execution

The verifier determines whether instructions conform to the execution model. If an artifact fails mandatory checks, the VM must not transition it to an execution-ready state.

### 4.4. Linking Before Using References

A module may reference types, functions, or resources residing in other modules. Required references must be resolved or have a clearly defined lazy resolution mechanism.

### 4.5. Initialization Before Reporting READY

A module may need to run initialization hooks, create runtime objects, or register services. Successful loading does not mean the module is ready to serve. The runtime must distinguish loaded, verified, linked, initialized, and ready.

### 4.6. Execution and Cleanup

During execution, the VM tracks frames, memory, exceptions, and runtime services. When a module unloads or the VM shuts down, the runtime must handle remaining tasks, callbacks, objects, and references per the lifetime contract.

## 5. Artifact Parsing and Validation

### 5.1. Header Checks

The loader typically starts by confirming:

- Is the artifact in the expected format?
- Are the magic/version supported?
- Does the target architecture or VM profile match?
- Are mandatory sections present?
- Is metadata within permitted limits?

### 5.2. Section and Offset Checks

Each section must have a valid offset, length, and alignment. `offset + length` calculations must be checked for overflow prior to access.

### 5.3. Reference Table Checks

Indices in the constant pool, symbol table, or type table must be within valid bounds. References must not point to missing entries or wrong kinds.

### 5.4. Instruction Boundary Checks

Instructions may have fixed or variable length. The parser must know valid instruction boundaries so branch targets cannot jump into the middle of an operand or data region.

### 5.5. Resource Limits

An artifact may declare a huge number of types, methods, constants, or sections. The loader should enforce limits on:

- Artifact size.
- Section count.
- Instruction count.
- Nesting depth.
- Dependency count.
- Memory to allocate.
- Parse and verification time.

These limits help reduce denial-of-service risks from artifacts intentionally crafted to exhaust resources.

## 6. Bytecode Verification

### 6.1. Goals of the Verifier

The verifier checks whether intermediate code adheres to rules required by the VM before or during execution. Checks may include:

- Are opcodes valid?
- Are operands properly formed?
- Is stack or register state consistent?
- Are control-flow targets valid?
- Do data types match the operations?
- Do references point to valid types/members?
- Is access permitted?
- Do control-flow merge points have compatible states?

The verifier reduces errors caused by malformed bytecode or execution model violations.

### 6.2. Structural Verification

Structural checks confirm:

- Instructions are not truncated.
- Operands have enough bytes.
- Branch targets fall on instruction boundaries.
- Indices and constant references are valid.
- Method bodies and metadata are structurally valid.

### 6.3. Type Verification

For VMs with a type system, the verifier can track value types across instructions. For example, an integer addition must not receive an arbitrary reference if the instruction set requires integers.

Type verification can catch certain errors before execution, though it does not prove business logic is correct.

### 6.4. Stack-State Verification

For stack-based VMs, the verifier can track the number and types of elements on the operand stack at each control-flow point.

~~~text
Block A:
  push integer
  push integer
  add
  branch Block C

Block B:
  push reference
  branch Block C

Block C:
  merge state
~~~

If two paths reach Block C with incompatible stack heights or type states per the contract, the verifier may reject the module.

### 6.5. Control-Flow Verification

The verifier may check:

- Are branch targets valid?
- Can execution fall off the end of a method body?
- Do return instructions match the method signature?
- Are exception handler ranges valid?
- Does control flow obey VM rules?

### 6.6. Access Verification

Some VMs check access permissions to types, methods, fields, or capabilities. This helps ensure a module does not call a component disallowed by the contract.

Access checks must be paired with runtime checks if state or permissions can change after verification.

### 6.7. Verification Does Not Prove Program Correctness

A module passing the verifier can still:

- Compute wrong business results.
- Loop infinitely.
- Consume excessive CPU or memory.
- Call external services with inappropriate data.
- Deadlock.
- Cause logic errors or data corruption.

The verifier enforces a specific set of rules; it does not prove the entire program is safe or useful.

### 6.8. Static Verification vs. Dynamic Checks

Some conditions can be checked before running; others are only known with actual values, host state, or current permissions. The runtime may require dynamic checks such as:

- Bounds checks.
- Null/reference checks.
- Permission/capability checks.
- Array/type checks.
- Resource quota checks.
- Guards for JIT assumptions.

Verification and runtime checks complement each other.

## 7. Linking and Resolution

### 7.1. References Inside Modules

Bytecode typically does not contain fixed machine addresses for every function or type. It may contain symbolic references to component names, indices, or IDs.

The linker/resolver turns those references into links to the appropriate implementations or runtime objects.

### 7.2. Resolution Steps

~~~text
Symbolic reference
       │
       ▼
Locate module/type/member
       │
       ▼
Check version and visibility
       │
       ▼
Check ABI/contract
       │
       ▼
Create resolved reference or handle
~~~

### 7.3. Eager and Lazy Resolution

- **Eager resolution:** resolves required references during load/link. Errors are caught earlier, though startup may take longer.
- **Lazy resolution:** resolves only when the reference is used. Startup may be faster, but missing-dependency errors surface late on a feature execution path.

A runtime can combine both, such as eager resolution for mandatory dependencies and lazy resolution for optional plugins.

### 7.4. Versioning and Compatibility

The resolver must determine whether a located module is compatible with the caller:

- Format version.
- VM instruction version.
- Public API version.
- ABI or calling convention of the native bridge.
- Type layout and runtime metadata.
- Platform/capability requirements.

Matching module names alone does not guarantee compatibility.

### 7.5. Dependency Cycles

Module A may reference B and B may reference A. Some VMs allow resolving symbolic references before initialization completes; others require ordering or lazy resolution mechanisms.

Cycles are especially dangerous when A's initialization calls B while B's initialization calls back into A before A is ready. The runtime needs clear rules for partially initialized state.

### 7.6. Successful Linking Does Not Mean Successful Initialization

Symbols may resolve properly while the initializer still fails due to missing config, resources, or services. Linked and initialized states must be separated to avoid using an unready module.

## 8. Module Initialization and Lifecycle

### 8.1. Module States

A module may transition through these states:

~~~text
DISCOVERED
    │
    ▼
LOADED
    │
    ▼
VERIFIED
    │
    ▼
LINKED
    │
    ▼
INITIALIZING
    │
    ▼
READY
    │
    ▼
UNLOADING
    │
    ▼
UNLOADED
~~~

This is an illustrative state model. A VM may merge or split states, or allow per-method lazy verification/linking.

### 8.2. Initialization Order

If module A requires B during initialization, B must reach the appropriate state before A uses it. Ordering may be determined from the dependency graph, metadata, or loader rules.

### 8.3. Partial Initialization

If initialization fails midway, some resources may already have been created. The runtime needs to:

- Record that the module is not READY.
- Prevent callers from using the module as if initialization succeeded.
- Run cleanup for already created parts if required by the contract.
- Preserve the original error and any cleanup failure information.
- Handle other dependencies that were already initialized.

### 8.4. Initialization Side Effects

Initializers may open files, register callbacks, spawn threads, or connect to services. These side effects can happen before the module becomes READY. Hence, initialization should support rollback/cleanup or be designed for safe retry.

### 8.5. Unloading

A module should not be unloaded while:

- Threads are executing the module's code.
- The module has pending callbacks.
- Objects created by the module are still in use.
- Function pointers are still held by other modules.
- TLS or cleanup hooks still need to run.

Unloading requires stopping new work, draining references/tasks, cleaning up, and only then releasing code/data.

## 9. VM Execution Models

### 9.1. Virtual Instruction Set

The VM defines instructions and their meanings. Instructions may represent operations, data access, control flow, function calls, or runtime interactions.

A virtual instruction set need not match a CPU ISA. One VM instruction may be interpreted using many machine instructions or JIT-compiled into a native code sequence.

### 9.2. Stack-Based VM

In a stack-based VM, instructions typically pop operands from a stack and push results back:

~~~text
push 7
push 5
add
return

Operand stack:
  [7]       push 7
  [7, 5]    push 5
  [12]      add
~~~

Advantages:

- Instructions can be compact with little need to specify registers.
- Bytecode is relatively independent of CPU register count.
- Stack state can be tracked by the verifier.

Disadvantages may include frequent push/pop operations and interpreter pressure if the implementation is unoptimized.

### 9.3. Register-Based VM

In a register-based VM, instructions reference virtual registers:

~~~text
r0 = 7
r1 = 5
r2 = add r0, r1
return r2
~~~

Virtual registers do not necessarily map one-to-one to physical registers. An interpreter may store them in a frame; a JIT may allocate them into CPU registers.

### 9.4. Frames and Function Calls

When calling a function, the VM may create an execution frame containing:

- Local variables or virtual registers.
- An operand stack if using a stack model.
- Arguments.
- Return location.
- Metadata for exceptions and debugging.
- Reference to the current module/type.

When the function returns, the frame is reclaimed according to VM rules. Recursive calls can create many frames; the runtime must enforce limits or handle stack overflow.

### 9.5. Control Flow

The VM supports branches, conditional branches, calls, returns, and exception transfers. The verifier may check targets, while the execution engine must still maintain accurate runtime state.

### 9.6. VM Instructions vs. Native Instructions

A VM instruction is a bytecode unit; a native instruction is a CPU instruction. One VM instruction may correspond to:

- Many native instructions.
- One native instruction.
- A runtime helper call.
- An interpreter dispatch branch.
- An optimized JIT code sequence.

One should not deduce the cost of a VM instruction solely from the opcode count in bytecode.

## 10. Interpreter

### 10.1. How an Interpreter Executes Instructions

An interpreter reads the next instruction, decodes the opcode, retrieves operands, executes semantics, and updates the program counter or frame state.

~~~text
while execution_not_finished:
    instruction = fetch(program_counter)
    opcode, operands = decode(instruction)
    execute(opcode, operands, vm_state)
    update(program_counter)
~~~

This is conceptual pseudocode. Actual interpreters may use dispatch tables, threaded dispatch, decoded instruction caches, or other techniques.

### 10.2. Advantages

- Can start quickly without pre-compiling native code.
- Easy to control instruction semantics.
- Can support multiple CPU architectures with the same bytecode.
- Can provide instruction-level instrumentation and debugging.

### 10.3. Limitations

- Each instruction requires fetch/decode/dispatch.
- Interpreter overhead can be high for workloads with many tiny instructions.
- Global optimization is harder when executing one instruction at a time.
- Performance depends on interpreter quality and runtime services.

### 10.4. An Interpreter Is Not Always Slow

Short-lived, startup-sensitive, or primarily I/O-bound workloads may not benefit from JIT. A well-optimized interpreter can be preferable to paying compilation and warm-up costs.

## 11. Just-in-Time Compilation (JIT)

### 11.1. What Is JIT?

**Just-in-time compilation** compiles intermediate code to native code while the program is running. The VM may choose to compile methods, functions, or hot regions after observing execution frequency.

~~~text
Bytecode
   │
   ├── cold code ──► Interpreter
   │
   └── hot code ───► JIT compiler
                         │
                         ▼
                     Native code
                         │
                         ▼
                     CPU executes
~~~

### 11.2. Hotness Detection

The VM may collect:

- Function invocation counts.
- Loop iteration counts.
- Branch frequencies.
- Frequently encountered data types.
- Commonly observed call targets.

Once a code region is sufficiently hot, the runtime can submit it for JIT compilation.

### 11.3. Optimization

A JIT may apply:

- Function call inlining.
- Constant folding.
- Dead code elimination.
- Loop optimizations.
- Register allocation.
- Common subexpression elimination.
- Devirtualization when sufficient evidence exists.

Assumption-based optimizations require guards or invalidation mechanisms if conditions change.

### 11.4. Speculative Optimization

A VM may optimize based on observations, such as a call site consistently invoking the same implementation. If the assumption ceases to hold, the runtime must fall back to a general path or deoptimize.

Speculative assumptions must never turn into incorrect results. Guards, dependency tracking, and deoptimization are essential mechanisms.

### 11.5. Warm-Up

JIT can make startup or initial runs slower due to profiling and compilation. After warm-up, hot paths can run faster.

Therefore, benchmarks must distinguish:

- Cold start.
- First invocation.
- Warm-up.
- Steady state.
- Compilation overhead.

### 11.6. Code Cache

Native code generated by the JIT may reside in a code cache. The runtime must manage capacity, invalidation, unloading, and related metadata.

## 12. Ahead-of-Time Compilation (AOT)

### 12.1. What Is AOT?

**Ahead-of-time compilation** compiles intermediate code or source to native code before the program runs or prior to deployment.

~~~text
Source / bytecode
       │
       ▼
 AOT compiler
       │
       ▼
Native artifact
       │
       ▼
Runtime / OS loader
       │
       ▼
CPU executes
~~~

### 12.2. Advantages

- Reduces or eliminates runtime JIT overhead.
- Startup can be faster.
- Does not require permission to generate executable code at runtime if the artifact is already prepared.
- Can suit environments that restrict dynamic code generation.

### 12.3. Limitations

- Artifacts are typically tied to a specific architecture and platform.
- May miss optimization opportunities based on actual runtime profiles.
- Requires distributing artifacts per target.
- Certain runtime services are still needed for memory, exceptions, or the object model.

### 12.4. Hybrid Execution

A runtime can combine:

- AOT for startup-critical code.
- Interpreter for cold code.
- JIT for hot code.
- Native libraries for specialized tasks.

No single strategy fits every workload.

## 13. Managed Memory and Object Model

### 13.1. A VM Can Manage Objects

A managed VM can define objects, arrays, references, type metadata, and lifetimes. The runtime is responsible for allocating, tracking, and reclaiming some or all of those objects.

### 13.2. Garbage Collection

Some VMs use **garbage collection (GC)** to reclaim unreachable objects per the runtime's management model. GC may:

- Find objects still reachable from roots.
- Reclaim unreachable objects.
- Relocate objects to reduce fragmentation.
- Adjust the heap or allocation regions.

Not every VM has GC; some use ownership, reference counting, regions, or other mechanisms.

### 13.3. Safepoints and Execution State

If the runtime needs to pause or coordinate threads to scan/move objects, it must know points where execution state can be safely observed. Some VMs use safepoints or stack maps to locate live references.

JIT/AOT code must provide appropriate metadata so the runtime can find root references in registers and stacks.

### 13.4. Managed Objects and Native Resources

VM-managed objects may hold native resources such as file handles, sockets, or GPU resources. GC reclaiming an object does not necessarily release native resources at the desired time.

Resources requiring timely closure should have explicit dispose/close/lease mechanisms; one should not rely on when GC runs.

### 13.5. Heap and Native Memory

The VM heap may be only one portion of process memory. Native libraries, JIT code cache, thread stacks, direct buffers, and memory mappings can sit outside the managed heap.

Consequently, low heap usage does not prove the process is not running out of memory. Both native memory and system limits must be monitored.

## 14. Threading, Exceptions, and Runtime Services

### 14.1. Thread Model

The VM may map its thread abstraction to OS threads, use a user-mode scheduler, or combine multiple models. The contract must define:

- How threads are created and terminated.
- Scheduling and priority.
- Thread-local state.
- Synchronization primitives.
- Which thread callbacks execute on.
- Shutdown and join behavior.

### 14.2. Exception Model

The VM may define how exceptions are created, thrown, caught, and propagated across frames. Exception handlers must be compatible with bytecode metadata and the execution engine.

If code is JIT-compiled, native stack unwinding requires suitable metadata so the runtime can handle exceptions and cleanup.

### 14.3. Type Metadata and Reflection

Some VMs retain metadata about types, methods, fields, or annotations to support reflection, dynamic dispatch, serialization, or diagnostics. This metadata can increase artifact size and memory footprint.

### 14.4. Runtime APIs and Host Services

The VM may provide APIs for:

- Files and streams.
- Networking.
- Timers and clocks.
- Threads and synchronization.
- Processes and environment.
- Logging and diagnostics.
- Cryptography or random sources.

APIs may be OS wrappers, portable abstractions, or host-granted capabilities. Having a VM does not mean every API is portable or every permission is granted.

## 15. Isolation and Security Limits

### 15.1. A VM Is Not Automatically a Sandbox

A managed VM can verify bytecode and manage objects, but if code is permitted to call native APIs or unrestricted host services, it can still access sensitive resources with the process's privileges.

The verifier alone does not turn an untrusted module into a safe one.

### 15.2. Trust Boundaries

When loading code from external sources, determine:

- Who built and signed the artifact?
- Are source and integrity verified?
- Which host APIs is the module permitted to call?
- Is it allowed to load native libraries?
- Does it have file or network read/write permissions?
- Can it spawn threads or processes?
- Are CPU, memory, and time limits enforced?

### 15.3. Capability-Based Access

A design may grant a module only the necessary capabilities rather than full process access. For example, the module only receives a handle to read a specific directory or invoke a restricted service API.

Capabilities must be enforced at the boundary; do not merely omit APIs from documentation.

### 15.4. Resource Limits

The VM or host may limit:

- Heap size.
- CPU time or instruction budget.
- Thread/task count.
- File/socket handle count.
- Message size.
- Call stack depth.
- Request execution time.
- Module count or compilation count.

Limits must be enforced at the appropriate tier. A module can consume native memory or open network requests outside the VM heap, so quotas must cover those resources as needed.

### 15.5. Native Escapes and Process Isolation

If a module can invoke native code, FFI, or powerful host APIs, the managed VM boundary can be bypassed. When running untrusted code, process isolation, OS sandboxes, containers, or system VMs may be required.

Even system VMs require security hardening, hypervisor patching, and virtual device restrictions; the label "virtual machine" is not an absolute guarantee.

## 16. Compatibility Between Artifacts and VMs

### 16.1. Bytecode Compatibility

An artifact must match the VM on:

- Format version.
- Opcode set.
- Type system.
- Metadata format.
- Runtime API.
- Security policy.
- Platform-specific extensions.

### 16.2. Backward and Forward Compatibility

- **Backward compatibility:** a newer VM can run older artifacts within the supported scope.
- **Forward compatibility:** an older VM can understand newer artifacts; this is usually harder if the artifact uses new opcodes or metadata.

One should not assume a newer VM always runs all older artifacts or an older VM can safely ignore every extension in newer artifacts.

### 16.3. Capability Negotiation

A module can declare required features. The VM can advertise its capability set or version to decide whether to load the module or fall back.

### 16.4. Native Dependencies Still Require ABI Compatibility

Portable bytecode does not eliminate native dependencies. When a module calls a shared library or host bridge, caller and callee must still agree on ABI, platform, and ownership contracts.

### 16.5. Runtime Upgrades

Upgrading a VM can impact:

- Performance and JIT decisions.
- Garbage collection behavior.
- Thread scheduling.
- Default limits.
- API behavior.
- Security checks.
- Supported bytecode versions.

Applications should be tested on the target runtime version and have a rollback policy in case changes expose bugs relying on unguaranteed behavior.

## 17. Startup, Warm-Up, and Performance

### 17.1. Time Phases

VM startup time may include:

1. Initializing the process and runtime host.
2. Locating and reading the artifact.
3. Parsing metadata.
4. Verifying code.
5. Resolving dependencies and linking.
6. Initializing modules.
7. JIT compiling or preparing AOT code.
8. Running the application entry point.

Some steps can be lazy or parallelized, but measurements must know which phases lie on the startup path.

### 17.2. Cold Start and Warm Start

A cold start may incur loading, parsing, verification, linking, and cache initialization costs. A warm start may benefit from OS file caches, runtime caches, or existing profiles depending on implementation.

Two runs should not be compared without noting differences in cache state, JIT profiles, or workloads.

### 17.3. Warm-Up

A JIT runtime may need a number of executions to identify hot code. Short benchmarks may primarily measure interpreter and compilation overhead rather than steady-state performance.

### 17.4. Profile-Guided Optimization

The runtime can use profiles from prior runs to optimize code or arrange layouts. Stale profiles may no longer fit when workloads change; validation and update mechanisms are needed.

### 17.5. Cost Is More Than Execution

Overall performance also depends on:

- Load/verification time.
- Dependency resolution.
- JIT compilation.
- Garbage collection.
- Native bridge overhead.
- I/O and service latency.
- Memory footprint.
- Startup readiness.

Optimizing interpreter instruction counts while ignoring dependency loading or GC pauses may fail to improve user latency.

## 18. Common Errors and Diagnostics

| Symptom | Possible Cause | What to Check |
|---|---|---|
| VM rejects artifact immediately on load | Wrong format/version or target | Check header, format, and VM version |
| Parse failure or invalid section error | Wrong offset, length, or index | Inspect artifact structure and limits |
| Verification failure | Invalid opcode, type, or control flow | Check verifier diagnostics and compiler output |
| Missing symbol/type | Unresolved dependency | Check module graph, search path, and versions |
| Module links but init fails | Missing config/resource/service or initializer error | Check lifecycle state and init errors |
| Error appears only when invoking a feature | Lazy-loaded dependency or lazy verification | Check execution path and modules loaded then |
| Crash in native bridge | Wrong ABI, ownership, or pointer lifetime | Check caller/callee contract and native stack |
| Performance improves after a while | JIT warm-up or caching | Separate cold and steady-state metrics |
| Memory grows despite stable managed heap | Native memory, code cache, or resource leak | Monitor process memory and runtime pools |
| Unloading causes a crash | Callback/thread/reference still pointing into module | Check drain and unload protocol |
| Untrusted module consumes resources | Missing quotas or unrestricted host APIs | Check resource budgets and isolation |
| Behavior differs across VM versions | Contract or implementation behavior changed | Compare versions, features, and compatibility notes |

### 18.1. Distinguishing Loader, Verifier, and Execution Errors

- **Loader error:** the artifact could not be read or prepared properly.
- **Verification error:** the code does not satisfy VM-required rules.
- **Link error:** references could not be resolved.
- **Initialization error:** the module did not reach READY state.
- **Execution error:** error raised while instructions or runtime services are running.

Proper classification prevents hunting for bugs in the JIT when the artifact actually failed verification.

### 18.2. Information to Record

For diagnostics, record:

- Artifact identity/hash and format version.
- VM/runtime version and build.
- OS, architecture, and platform profile.
- Resolved module/dependency graph.
- Verifier/linker diagnostics.
- Execution mode: interpreter, JIT, or AOT.
- JIT compilation and deoptimization events if available.
- Exceptions, stack traces, and module identities.
- Resource limits and memory statistics.

Do not log secrets or sensitive data in artifact metadata or diagnostic logs unnecessarily.

## 19. Comprehensive Example: Loading a Data-Processing Module

Suppose an application host loads a data-processing module from a package. The module contains bytecode, type metadata, and references to a standard VM library.

### 19.1. Discovery and Parsing

The host locates the artifact from package metadata, verifies its origin, and reads the header. The loader checks format version, section lengths, instruction set, and target runtime.

### 19.2. Verification

The verifier checks instruction boundaries, branch targets, operand types, stack states, and access rules. If the module is invalid, it is rejected before the entry point runs.

### 19.3. Linking

The resolver locates types and functions in the standard module. It validates versions/capabilities and creates resolved references. If a mandatory dependency is missing, the module is not marked LINKED.

### 19.4. Initialization

The runtime creates module state, registers types, and prepares resources. If initialization fails, the runtime cleans up already created parts and reports a clear error.

### 19.5. Execution

The VM runs the entry point via the interpreter. Once a function becomes hot, the JIT can compile it to native code. The runtime maintains metadata to handle exceptions, memory, and safepoints.

### 19.6. Shutdown

The host stops dispatching new work to the module, waits for running tasks, cancels callbacks, releases objects/handles, and only then unloads the module.

~~~text
Package artifact
      │
      ▼
Discover + Parse
      │
      ▼
Validate + Verify
      │
      ▼
Resolve + Link
      │
      ▼
Initialize
      │
      ▼
Interpret / JIT / AOT
      │
      ▼
Drain + Cleanup + Unload
~~~

## 20. Principles for Using Managed VMs Safely

1. **Know the VM type.** Distinguish a managed execution VM from a system VM and containers.
2. **Define the artifact contract.** Format, instruction set, version, and target runtime must be explicit.
3. **Treat artifacts as input.** Parse lengths, offsets, indices, and metadata with bounds checks.
4. **Verify before execution.** Do not bypass mandatory verification just because an artifact comes from an internal build.
5. **Distinguish loaded from ready.** Allow invoking a module only after dependencies and initialization reach the required state.
6. **Control dependency resolution.** Check versions, ABI, platform, and search paths.
7. **Do not assume a single execution mode.** Understand interpreter/JIT/AOT and warm-up costs.
8. **Manage resources explicitly.** GC does not replace close/dispose for all native resources.
9. **Restrict privileges and resources.** A VM is not automatically a sandbox; the host bridge needs capabilities and quotas.
10. **Manage lifecycle.** Do not unload while tasks, callbacks, or references remain active.
11. **Track the right stage.** Separate loader, verifier, linker, initialization, and execution errors.
12. **Test on the target runtime.** Verify compatibility and behavior on the exact deployment version/platform.

## 21. Self-Check Questions

**Question 1.** What is a managed execution VM?

**Answer:** An execution environment that provides an instruction model and runtime services to load, verify, link, and execute code or modules under an abstract contract.

**Question 2.** How does a managed execution VM differ from a system VM?

**Answer:** A managed VM executes bytecode/modules inside a runtime; a system VM virtualizes a computer to run a guest operating system.

**Question 3.** What is bytecode?

**Answer:** Code written against a VM's abstract instruction set, not necessarily tied directly to any physical CPU's instruction set.

**Question 4.** Why do artifacts need metadata in addition to instructions?

**Answer:** The loader and runtime need format versions, types, symbols, dependencies, entry points, and verification or diagnostic information to prepare execution.

**Question 5.** Does the verifier prove a program is business-correct?

**Answer:** No. It checks a set of structural, type, control-flow, or access rules defined by the VM; logic bugs, deadlocks, and resource exhaustion can still occur.

**Question 6.** How does eager resolution differ from lazy resolution?

**Answer:** Eager resolution resolves dependencies early during load/link; lazy resolution resolves when references are used, reducing startup time at the cost of errors surfacing later.

**Question 7.** Why is loaded not synonymous with ready?

**Answer:** A module may have been read and loaded without completing verification, linking, or initialization.

**Question 8.** How do an interpreter and a JIT differ?

**Answer:** An interpreter executes VM instructions according to their semantics; a JIT compiles VM code to native code at runtime.

**Question 9.** Does AOT eliminate all runtime dependencies?

**Answer:** No. AOT produces native artifacts ahead of runtime, yet runtime services, OS APIs, libraries, and external dependencies may still be needed.

**Question 10.** Why does GC not replace closing files or sockets?

**Answer:** GC reclaims objects based on reachability and runtime scheduling; its timing may not align with timely release of native resources.

**Question 11.** Is a VM automatically a secure sandbox?

**Answer:** No. Host APIs, native bridges, process privileges, and resource limits determine what code can access.

**Question 12.** Why is draining required before unloading a module?

**Answer:** Threads, callbacks, objects, or function pointers may still reference the module's code/data; unloading early can cause use-after-unload errors.

**Question 13.** Why must VM benchmarks separate cold start from warm-up?

**Answer:** Loading, verification, JIT compilation, and caching have different costs across phases; a short single run may not reflect steady-state performance.

## 22. Conceptual Summary

A managed execution VM provides an abstract execution model for code or modules. The runtime reads artifacts, validates formats, verifies required rules, resolves dependencies, initializes modules, and executes via interpreter, JIT, or AOT. Steps may be eager, lazy, or combined, but loaded, verified, linked, initialized, and ready states must be distinguished.

The verifier helps detect certain structural, type, and control-flow errors; it does not prove business logic correctness or guarantee safety against all behaviors. A VM can manage memory, objects, threads, and exceptions, while native resources, host APIs, and external services still require explicit ownership, permissions, and lifecycles.

A VM is not automatically a sandbox, portable bytecode does not eliminate native dependency ABIs, and GC does not replace closing resources promptly. Reliable operation requires controlling artifacts/versions, dependency resolution, verification, resource limits, compatibility, and shutdown/unloading. This forms the foundation for understanding how code is loaded, verified, and executed in managed environments of general software runtimes.
