# Limits of Portability and Differences Across Virtual Machine Implementations

## 1. Why Can the Same Virtual Machine Still Behave Differently?

A virtual machine (VM) creates an abstract execution contract so a program or guest operating system does not have to depend directly on every detail of the physical machine. However, abstraction does not mean all host differences vanish.

A program may run across multiple VMs yet still exhibit differences due to:

- Different virtual instruction set or virtual hardware versions.
- Runtime/VM implementations interpreting or optimizing instructions differently.
- Different host OSes, CPU features, memory models, and devices.
- Platform-dependent native libraries, system APIs, or FFI.
- Different clocks, schedulers, filesystems, networks, and resource limits.
- Different security configurations, permissions, and capabilities.

This lesson belongs to the **Virtual Machines** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtimes independent of programming languages. Per the module's scope, runtime here means the runtime of **programs and software in general**, not belonging to a single programming language. The lesson examines both system VMs and process/application VMs, while distinguishing portability of programs, execution environments, and virtual machine state.

**Key takeaway:** portability is always conditional. Identify which parts are standardized by the virtual ISA/ABI, which depend on the runtime implementation, and which still depend on the host or external services.

## 2. What Is VM Portability?

**Portability** is the ability to move a program, workload, or execution state to another environment while preserving required behavior under a defined contract.

The word "portable" can refer to several distinct things:

- **Source portability:** source code can be built on multiple platforms.
- **Binary portability:** a binary can be loaded and run on multiple platforms without rebuilding.
- **Virtual instruction portability:** bytecode or a virtual ISA can be executed by multiple VM implementations.
- **Runtime portability:** the runtime exists on target platforms and provides the same required semantics.
- **Environment portability:** required configuration, libraries, permissions, and services can be recreated.
- **State portability:** snapshots/checkpoints can be restored on another implementation or host.
- **Operational portability:** the workload can be deployed, monitored, backed up, and recovered using equivalent procedures.

A workload may be portable at the instruction tier yet non-portable at the device, native library, or snapshot tier.

## 3. Two VM Scopes Have Different Portability Limits

| Aspect | System VM | Process/Application VM |
| --- | --- | --- |
| Provided environment | Virtual computer including CPU, memory, firmware, and devices | Execution model for a process/workload |
| Units to relocate | VM image, disk, memory, and virtual device state | Bytecode/modules, runtime config, heap/task state if needed |
| Notable dependencies | Hypervisor, virtual hardware, CPU features, device models | Virtual ISA, runtime version, host APIs, and native dependencies |
| Cross-architecture | Usually needs emulation/translation if ISA differs | Feasible if a VM implementation exists for the new host |
| Snapshots | May include CPU, RAM, device, and disk state | May include heap, threads/tasks, continuations, and runtime metadata |

Both types must guarantee state and semantics, yet their dependency scopes differ. One must not assume bytecode portability implies an entire system VM image can run on every host.

## 4. Layers Determining Portability

Portability can be analyzed across layers:

~~~text
Application behavior and data
            |
            v
Application libraries / native extensions
            |
            v
Runtime APIs and virtual instruction semantics
            |
            v
Virtual ABI / module and state format
            |
            v
VM implementation / hypervisor
            |
            v
Host OS, CPU, devices and external services
~~~

Upper layers may be portable while still calling into a lower layer that depends on the platform. For example, bytecode can run across multiple architectures while a native extension is compiled for only one OS/CPU.

### Analysis Questions

At each layer, determine:

- Which contract is standardized?
- Which component supplies the implementation?
- Is there version or feature negotiation?
- Which differences are permitted and which alter behavior?
- Are adapters or fallbacks available when the host lacks a capability?

## 5. How Portable Is a Virtual ISA?

A virtual ISA can define instructions independent of physical ISAs. If two VM implementations adhere to the same semantics, the same bytecode can run on multiple host architectures.

However, portability depends on:

- Are module/bytecode formats compatible?
- Are opcodes and semantics identical?
- Do numeric types, overflow, conversions, and floating-point follow the same rules?
- Are the memory model and atomic operations supported?
- Are exceptions, traps, and instruction side effects equivalent?
- Are optional extensions or features checked?

Matching opcodes alone is insufficient. Two implementations must also agree on how instructions handle data types, errors, and observable state.

## 6. Virtual ISA and Module Format Versions

A virtual ISA can evolve over time:

- Adding new instructions or features.
- Fixing bugs or clarifying semantics.
- Changing module metadata.
- Adding data types or memory models.
- Removing old features or marking them deprecated.

A module built for a newer version may not run on an older VM. Conversely, a newer VM may need a compatibility mode to run older modules.

### Compatibility Strategies

- Embed versions in modules or bytecode.
- Declare mandatory and optional features.
- Reject unsupported modules with clear errors.
- Maintain compatibility profiles for older modules.
- Convert modules using toolchains with semantic checks.

Never assume every VM implementation automatically supports every version or extension of the same format.

## 7. Runtime Implementations Can Differ

The same virtual ISA can be executed using multiple strategies:

| Implementation | How It Works | Characteristics |
| --- | --- | --- |
| **Interpreter** | Reads, decodes, and executes each instruction or group of instructions | Easy to control semantics; incurs dispatch cost |
| **JIT compiler** | Translates instructions to machine code while the program runs | Can optimize for the workload; must manage code cache and deoptimization |
| **AOT compiler** | Translates ahead of runtime into machine code or an optimized representation | Reduces runtime compile work; binary is usually target-specific |
| **Dynamic translator** | Translates blocks or instructions from source ISA to host ISA | Can bridge different architectures; must preserve source state accurately |
| **Hardware-assisted virtualization** | Uses CPU features to run guest with hypervisor support | Efficient for compatible host/guest ISAs; still incurs VM exits and I/O cost |
| **Full emulation** | Simulates CPU/device behavior in software | Can emulate different architectures; usually incurs higher overhead |

Strategies can be combined. For instance, a VM uses an interpreter as its initial execution path and JIT-compiles hot regions.

## 8. Interpreters and JITs May Differ in Performance but Not Semantics

An interpreter and a JIT may differ in startup latency, throughput, memory footprint, and observability. Yet if both claim to support a virtual ISA profile, they must preserve the behavior specified by that profile.

Points requiring equivalence:

- Instruction results and data types.
- Side-effect ordering per the memory model.
- Exceptions/traps and PC location on error.
- Overflow, conversion, and rounding behavior.
- Object/memory access rules.
- Atomics and synchronization semantics.

A JIT may optimize based on assumptions. When an assumption fails, the runtime must deoptimize or fall back to the proper execution path. If an optimized implementation yields a different result from the interpreter in a valid scenario, that is a compatibility bug.

## 9. AOT and Target-Dependent Binaries

AOT compilation can generate machine code prior to execution. Output code typically depends on:

- CPU ISA and extensions.
- OS and binary format.
- ABI and calling conventions.
- Runtime support libraries.
- Linker, loader, and relocation rules.

An AOT binary built for x86-64 will not inherently run directly on AArch64. Rebuilding, dynamic translation, or running inside a VM/emulator supporting that ISA may be required.

Some systems produce multiple code variants or use a portable intermediate representation compiled on the target machine. Intermediate module files must be distinguished from final native binaries.

## 10. Hardware Virtualization vs. Emulation

**Hardware virtualization** lets a guest run on a CPU with virtualization support, with the hypervisor controlling privileged operations and resources. Typically, the guest virtual CPU belongs to the same ISA family as the host CPU, though the hypervisor may mask or emulate certain features.

**Emulation** simulates an architecture or device in software. It can run a guest ISA different from the host ISA, but must translate instructions, registers, exceptions, and device behavior.

| Criterion | Hardware Virtualization | Emulation |
| --- | --- | --- |
| Guest/host ISA | Typically same family or compatible | Can differ in architecture |
| CPU execution | Most instructions run directly under hypervisor control | Instructions are simulated/translated in software or hybrid |
| Performance | Usually closer to native for suitable workloads | Can be slower, especially when emulating devices/ISAs |
| Portability | Depends on CPU features and hypervisor | Can be broader across architectures, bounded by emulator completeness |
| Device behavior | Virtual devices or passthrough | Device models are simulated or forwarded |

Not every feature is supported merely because a CPU has virtualization extensions; the hypervisor and VM configuration must support it too.

## 11. Host CPU Features and ISA Extensions

Two machines sharing a general architecture can still differ in CPU feature sets:

- Vector/SIMD extensions.
- Atomic instructions or memory features.
- Cryptographic acceleration.
- Virtualization extensions.
- Additional registers or control state.
- Page sizes and memory management features.

If a VM exposes features absent on the destination host, the guest may fail to boot or instructions may fault at runtime.

### CPU Feature Baseline

One way to increase portability is configuring virtual CPUs to a common baseline supported by all target hosts. The guest sees fewer host-specific features, trading off access to newer hardware capabilities.

If advanced features are needed, one must:

- Check capabilities before use.
- Provide fallback code paths.
- Migrate only between hosts with compatible feature sets.
- Keep the virtual CPU model stable throughout the VM's lifecycle.

## 12. Endianness, Word Size, and Data Representation

A virtual ISA may define byte order, type sizes, and data representations. Yet when a program calls native code or exchanges data with the host, differences can emerge:

- Little-endian vs. big-endian.
- 32-bit vs. 64-bit pointer widths.
- Native type sizes like `long` or enums.
- Struct padding and alignment.
- Floating-point or vector representations.
- Character encodings and string representations.

If a module uses a portable serialization format with explicit sizes/byte order, data transfers across hosts more easily. Writing raw struct memory layouts directly to files or the network couples data to compiler/ABI/architecture.

## 13. Floating-Point and Arithmetic Consistency

Implementations may differ in:

- Support and usage of fused multiply-add.
- Operation evaluation order.
- Rounding modes.
- Subnormal handling.
- NaN payloads and NaN comparisons.
- Intermediate precision.
- Math libraries and optimization algorithms.

A virtual ISA may standardize part of the semantics, yet results can still diverge if the specification allows tolerances or implementations rely on different host libraries.

### Design Practices

- Define numerical tolerances for the problem.
- Avoid comparing floating-point numbers with strict equality where inappropriate.
- Use numerically stable algorithms.
- Test across different host/runtime implementations.
- If bit-for-bit identical results are required, strictly specify rounding, operation ordering, and math libraries.

Do not assume every floating-point operation yields bit-identical results across all CPUs and runtimes.

## 14. Memory Models and Concurrency

A VM may run on a host CPU with a different memory model. The runtime must implement the virtual machine semantics relied upon by the program.

Differences can arise in:

- Observable load/store ordering across threads.
- Atomic operations and memory orderings.
- Data visibility after lock/unlock.
- Cache coherence and barriers.
- Scheduling and timing of race conditions.

A program containing a data race or relying on unguaranteed ordering may pass by coincidence on one implementation and fail on another.

### Portability Requires Proper Synchronization

- Use locks, atomics, and synchronization primitives per contract.
- Do not rely on timing or incidental thread ordering.
- Do not assume `volatile` replaces atomics/memory barriers.
- Test across varied vCPU/thread counts and load levels.

## 15. Host OS and System APIs

A process VM can offer portable instructions, yet programs may still call host APIs:

- Files and filesystems.
- Processes, threads, and signals.
- Network sockets.
- Clocks and timers.
- Devices, graphics, and audio.
- Credentials, security stores, and service managers.

These APIs differ across operating systems. A runtime may offer common abstractions, yet if an application calls native APIs directly, portability drops.

### Example

A bytecode module can run on multiple OSes. However, if it requires a Windows-only native library or invokes a Linux-specific API, the module is no longer portable across all hosts solely because it uses bytecode.

## 16. Filesystems and Paths

Filesystems have numerous differences:

- Path separators and drive/volume conventions.
- Case sensitivity vs. case insensitivity.
- Permission models, owners, and ACLs.
- Symbolic links, hard links, and file types.
- File locking and sharing semantics.
- Atomic rename and durability.
- Maximum path lengths and reserved names.
- Timestamp resolution and metadata.

An application assuming `A.txt` and `a.txt` are always two distinct files will behave differently on a case-insensitive filesystem.

### Reducing Dependencies

- Use runtime filesystem APIs or abstraction layers.
- Normalize encodings and path rules.
- Avoid hardcoding absolute paths.
- Check permissions and features instead of guessing.
- Use portable data formats instead of dumping raw memory.

## 17. Networking, Proxies, and External Services

Network connectivity depends on more than the virtual ISA:

- DNS, proxies, and routing.
- Firewalls, NAT, and load balancers.
- TLS libraries, certificate stores, and trust policies.
- Socket options and timeout behavior.
- IPv4/IPv6 and network interfaces.
- Protocol versions and server capabilities.

A VM image may run identically on two hosts yet requests still fail due to different network policies or external dependencies.

### External Services Are Not Automatically Snapshotted

Database sessions, message broker connections, cloud identities, and remote leases may expire or change during VM pause/restore/migration. Upon resuming, applications must reconnect or re-authenticate per contract.

## 18. Virtual Devices, Passthrough, and Portability

System VMs usually use virtual device models so the guest sees standardized devices. However, VMs can support different models/versions:

- Virtual disk controllers.
- Network adapters.
- Display/graphics adapters.
- USB controllers.
- Timers/interrupt controllers.
- TPMs or virtual security devices.

### Passthrough Increases Host Coupling

Assigning a physical device directly to a VM can give the guest better performance or capabilities. However:

- The destination host needs a compatible device.
- Guest drivers must support the device.
- IOMMU and hypervisor must allow safe mapping.
- Device state may not be snapshottable or migratable.
- The device may not detach or reset as required.

VMs using standard virtual devices are usually more portable than VMs relying on passthrough devices.

## 19. Paravirtualization and Guest Drivers

Some VMs use **paravirtualized interfaces**: guest drivers know they run inside a virtual environment and communicate with the hypervisor over optimized interfaces rather than emulating physical devices completely.

Advantages:

- Reduced device emulation cost.
- Higher I/O throughput.
- Improved latency and batching.

Trade-offs:

- The guest needs compatible drivers or modules.
- The hypervisor/host must support the same protocol/version.
- Migration may require ensuring driver and device model compatibility.

Paravirtualization is a contract between guest and hypervisor; it is not automatically portable if an interface exists on only one platform.

## 20. Clocks, Timers, and Pause Time

VM implementations can differ in:

- Virtual wall clocks and monotonic clocks.
- Whether timers count pause/suspend duration.
- How clock drift is compensated after migration.
- How timer interrupts are injected.
- Latency when the guest receives timer events.
- Time sources after snapshot/restore.

If an application assumes timers keep ticking during VM pause, behavior may differ across hypervisors. If deadlines are derived from wall clock, clock steps can trigger unexpected timeouts.

### Principles

- Use monotonic clocks for durations/deadlines.
- Clarify whether timers count suspend duration.
- Synchronize guest time after resume per platform policy.
- Do not treat raw monotonic timestamps from an old VM as global timestamps after restore.

## 21. Randomness and Entropy Sources

Randomness can come from:

- Virtual CPU instructions.
- OS random services.
- Guest entropy pools.
- Hypervisor-provided virtual devices.
- Seeds supplied at VM creation.

Cloning a snapshot can duplicate PRNG or entropy pool state. If multiple cloned VMs continue from the same state, they might generate identical pseudorandom sequences or weaken independence.

For security purposes, use cryptographic random APIs of the OS/runtime and ensure guests are properly seeded/reseeded after cloning, restoration, or resuming. Never use timestamps as a cryptographic entropy source.

## 22. Native Libraries and FFI Are Major Portability Limits

A process VM can run portable modules while still depending on native libraries:

- Libraries compiled for one OS/CPU/ABI.
- Struct layouts and calling conventions differing across platforms.
- Native handles or pointers lacking portable representations.
- Different allocators and ownership models.
- Incompatible exception or callback ABIs.

### Reducing Coupling

- Use standard interfaces or C-compatible ABIs with clear contracts.
- Package separate binaries for each target.
- Use adapters to hide platform differences.
- Avoid serializing raw pointers or native object layouts.
- Keep ownership and allocators within the same boundary.

For high portability, restrict FFI to small boundaries and isolate platform-specific parts.

## 23. Inconsistent Runtime APIs and Extensions

Two runtimes supporting the same virtual ISA can differ in extension APIs:

- Supplementary file/network APIs.
- Threading/task models.
- Reflection or metadata services.
- Native interop.
- Graphics/audio/device services.
- Security providers and cryptography.
- Debugging/profiling interfaces.

A program using only the common standard subset is more broadly portable. Programs using extensions must declare features/versions and provide fallbacks when unsupported by a runtime.

### Capability Detection

Do not check only runtime name or version if a feature can be disabled via configuration. Query specific capabilities and handle absence gracefully.

## 24. Host Environment and Configuration

Application behavior can depend on:

- Environment variables.
- Locale and character encodings.
- Timezones and DST rules.
- Current working directory.
- User/group identities and permissions.
- Certificate stores and trust roots.
- Proxies, DNS, and network policies.
- Resource limits, quotas, and cgroups.

The same VM image with different host configurations can behave differently. Manage environment settings as part of the deployment contract.

## 25. Resource Limits and Scheduling

VMs share CPU, memory, storage, and networking with the host or other VMs. Limits can come from:

- vCPU quotas or CPU shares.
- Memory limits, ballooning, or overcommit.
- Storage IOPS/throughput quotas.
- Network bandwidth and packet rates.
- File descriptor and process limits.
- Worker/thread limits.
- Hypervisor scheduling and noisy neighbors.

A program may run functionally correctly yet exhibit vastly different latency/throughput across hosts. Functional portability does not guarantee identical performance.

### Capacity Is Part of the Environment

Applications should implement concurrency limits, backpressure, timeouts, and resource monitoring. Never assume a guest always receives all virtual resources simultaneously.

## 26. Determinism and Reproducible Results

Two runs of the same module can produce different results if the program depends on:

- Thread or event ordering.
- Clocks/timezones.
- Random seeds.
- Network responses.
- Filesystem state.
- External services.
- Floating-point behavior.
- Resource pressure and timeouts.

**Deterministic execution** requires controlling or recording non-deterministic sources. VMs can support deterministic replay, yet must capture sufficient events and state; snapshotting RAM alone cannot recreate all external interactions.

### Separating Correctness from Reproducibility

A program can be correct per contract even if log order or completion timings differ. If bit-for-bit results or exact replay are required, state those requirements explicitly and control clocks, randomness, I/O, scheduling, and external dependencies.

## 27. Snapshots and Migration May Not Be Portable Across VM Implementations

Snapshots typically hold implementation-dependent data:

- CPU models and register states.
- Virtual device models/versions.
- Hypervisor metadata.
- Memory layouts and page states.
- Timer/interrupt states.
- Disk formats and snapshot chains.
- Runtime/JIT metadata or native code caches.

A snapshot taken by hypervisor A may not restore directly on hypervisor B even if both run the same guest OS.

### Distinguishing Three Artifact Types

| Artifact | Contents | Typical Portability |
| --- | --- | --- |
| Application package/module | Code, config, and application dependencies | Can be high if interfaces are portable |
| VM disk/image | OS, filesystem, and software installed inside guest | Depends on virtual hardware, boot, and image format |
| VM snapshot/checkpoint | RAM/CPU/device state at a point in time | Usually tightly coupled to implementation and version |

Do not treat snapshots as a universal interchange format unless the platform publishes a compatibility contract.

## 28. Conditional Live Migration

Live migration usually requires source and destination hosts to be compatible in:

- CPU features and virtual CPU model.
- Hypervisor version or migration protocol.
- Virtual device models and drivers.
- Storage visibility or disk copy mechanisms.
- Network configuration and identity.
- Timer, interrupt, and device state.
- Security policies and encryption keys.

Migration can fail if the destination host lacks features or passthrough devices cannot be moved. Some platforms support migration only within the same cluster/version or compatibility profile.

### Migration Does Not Magically Relocate External State

Database sessions, distributed locks, leases, and remote transactions can expire during migration. Applications must reconnect, renew leases, and verify side-effect states after resuming.

## 29. Containers Are Not System VMs

Containers typically isolate processes and resources using host kernel mechanisms while sharing that kernel. System VMs provide a separate guest kernel running on virtual hardware.

| Container | System VM |
| --- | --- |
| Shares host kernel | Has its own guest kernel |
| Image primarily contains user-space filesystem and config | Image may contain the disk of an entire guest OS |
| Depends on host kernel and system ABI | Depends on hypervisor, virtual hardware, and guest OS |
| Typically lighter and faster to start | Typically has higher overhead and startup time |
| Cannot run a different kernel family merely by swapping images on an unsupported host | Can run a different guest OS if supported by hypervisor/emulator |

Containers can run inside a system VM. In that case, portability depends on the container image, guest kernel, host hypervisor, and configuration combined.

## 30. Security and Policies Can Limit Portability

A VM may be technically runnable yet blocked by policy:

- Hypervisor disallows nested virtualization.
- Guest is barred from device passthrough.
- Sandbox blocks syscalls or host imports.
- Capabilities or permissions are withheld.
- Secure boot requires different keys/certificates.
- Encryption keys are absent on the destination host.
- Runtime policy disables JIT or native code.

Portability must account for authorization to use resources, not merely technical capability.

### Least Privilege

To simplify safe deployment, declare required capabilities explicitly and grant only those permissions. A VM demanding broad host privileges can be difficult to move into stricter environments.

## 31. Version Skew Across Host, Hypervisor, and Guest Tools

In a virtualized system, multiple independent versions can exist:

- Guest OS.
- Guest additions/tools/drivers.
- Virtual hardware version.
- Hypervisor.
- Management plane.
- Snapshot format.
- VM configuration schema.

A newer guest driver may require a newer device model; an older hypervisor may not understand a new feature. Maintain compatibility matrices and ordered upgrade procedures.

Do not upgrade an individual component without verifying cross-version contracts.

## 32. Compatibility Profiles and Feature Negotiation

One way to manage differences is defining a **compatibility profile**: the set of ISA features, virtual devices, and runtime APIs a VM/module is permitted to rely on.

A profile can specify:

- Virtual CPU baseline.
- Virtual hardware version.
- Required/optional instruction extensions.
- Runtime API level.
- Device models and driver versions.
- Memory model and atomic capabilities.
- Snapshot/migration compatibility.

At launch, the host or runtime can validate capabilities. Reject clearly if a mandatory feature is missing; fall back if an optional feature is unavailable.

## 33. Testing Portability

Do not test solely on a developer machine. A useful test matrix may cover:

| Test Axis | Variants |
| --- | --- |
| VM implementation | Supported interpreter, JIT, AOT, emulator, or hypervisors |
| Host OS | Supported OSes/versions |
| CPU | Different architectures and feature baselines |
| Runtime/VM version | Minimum, current, and upgraded versions |
| Virtual hardware | Different device models/versions |
| Resources | Low and high CPU/memory/I/O quotas |
| Lifecycle | Cold start, pause/resume, snapshot/restore, migration |
| Failures | Host restarts, network loss, device resets, timeouts |

Not every combination must run if the matrix grows huge. Select representative combinations, pairwise testing, and risk-critical boundaries.

## 34. Testing Semantics Instead of Only Testing Startup

A VM booting successfully does not prove a program is portable.

Tests should cover:

- Instruction results and data types.
- Floating-point and overflow boundaries.
- Concurrency, atomics, and memory ordering.
- File paths, permissions, and case sensitivity.
- Network timeouts, reconnects, and TLS.
- Clock steps/suspend/resume.
- Native libraries/FFI and ABIs.
- Resource exhaustion and scheduler delays.
- Snapshot/restore with pending I/O.
- Error behavior and recovery.

Verify results, side effects, and post-error state, not just exit codes.

## 35. Diagnosing Bugs That Occur on Only One VM Implementation

When a bug appears on only one host or VM:

1. Identify the running artifact: source, bytecode, AOT binary, VM image, or snapshot.
2. Record the VM/runtime implementation and version.
3. Inspect the virtual ISA profile and exposed features.
4. Compare host OS, CPU features, ABI, and native dependencies.
5. Inspect clock, memory, device, and resource limit configurations.
6. Check VM exit, exception, JIT/deoptimization, and guest driver logs.
7. Separate semantic bugs from timing/performance differences.
8. Create a minimal reproduction isolating the failing instruction/API.
9. Compare identical inputs against a reference implementation or interpreter if available.
10. Determine whether the difference is an implementation bug, an unsupported feature, or an application environment dependency.

### Information to Record

- VM/runtime/hypervisor name and version.
- Host OS, CPU model, and feature profile.
- Guest OS or module version.
- Virtual hardware/device model.
- Runtime flags and security policies.
- Resource quotas and pause/migration state.
- Inputs, event sequences, and correlation IDs.

## 36. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Running on a VM means it runs on every machine." | Still depends on virtual ISA version, runtime, host APIs, native libraries, devices, and policies. |
| "Portable bytecode makes the entire application portable." | FFI, native extensions, file/network APIs, and external services can remain platform-dependent. |
| "Same virtual ISA means identical performance." | Interpreters, JIT, AOT, CPUs, and resource scheduling perform differently. |
| "Interpreters and JITs can yield arbitrarily different results." | Within the same profile they must preserve semantics; differing valid results indicate bugs or unstandardized behavior. |
| "Same x86-64 means live migration works across all hosts." | CPU features, hypervisors, virtual devices, and state formats may still be incompatible. |
| "Hardware virtualization runs guests of any ISA." | Usually requires the same ISA family; differing ISAs normally require emulation or translation. |
| "Snapshots are a portable format across hypervisors." | Snapshots typically hold implementation/version-dependent state. |
| "Copying RAM suffices for migration." | CPU, memory, timers, devices, storage, and external state must be coordinated. |
| "A container is a lightweight system VM." | Containers share the host kernel; system VMs have their own guest kernels. |
| "Same API means identical behavior." | OS/runtimes can differ in fine-grained semantics, policies, and limits. |
| "Virtualization guarantees deterministic results." | Scheduling, clocks, I/O, randomness, and external services can remain nondeterministic. |
| "Testing only that the VM starts is enough." | Semantics, side effects, lifecycles, and recovery must be tested. |

## 37. Self-Check

**Question 1.** How does virtual instruction portability differ from VM snapshot portability?

**Question 2.** Why can an interpreter and a JIT differ in performance despite sharing the same virtual ISA?

**Question 3.** When is hardware virtualization insufficient to run a guest on a different-architecture host?

**Question 4.** Why can a native library break the portability of a bytecode module?

**Question 5.** How does a virtual CPU baseline assist migration and what is its trade-off?

**Question 6.** Why can floating-point results differ across implementations?

**Question 7.** Why might a snapshot fail to restore on a different hypervisor?

**Question 8.** When a VM pauses, why can timers and external leases become inconsistent?

**Question 9.** What risks can cloning a snapshot create for randomness and machine identities?

**Question 10.** Which axes should a portability test matrix include?

### Suggested Answers

1. Virtual instruction portability concerns executing the same module per ISA contract; snapshot portability also depends on CPU/device/runtime state formats and hypervisor versions.
2. Because decoding, dispatching, compiling, optimizing, and code cache management differ; semantics must hold while execution costs vary.
3. When the guest ISA differs from the host ISA or the host lacks required features; an emulator/translator or compatible virtual CPU profile is needed.
4. Native libraries bind to specific OSes, CPUs, ABIs, and binary formats; modules can call outside the virtual ISA.
5. A baseline restricts the guest to common features across hosts, aiding migration; the trade-off is foregoing newest host features.
6. Rounding, operation ordering, FMA, subnormal handling, and math libraries can differ if permitted by contract.
7. Snapshots may contain proprietary CPU/device models, hypervisor metadata, and formats unsupported by other implementations.
8. VM pause does not freeze external services; leases/connections can expire while the guest is paused, and virtual timers may either count or exclude pause time.
9. Cloning can duplicate PRNG/entropy state, keys, machine IDs, or network identities; proper reseeding and identity regeneration are needed.
10. VM implementation/version, host OS/CPU, runtime, virtual hardware, resource limits, lifecycle, and failure modes.

## 38. Key Takeaways

When evaluating portability of a VM or workload, ask:

1. **Which artifact must move?** Source, bytecode, native binary, VM image, or snapshot?
2. **Which contracts are shared?** Do virtual ISA, ABI, runtime APIs, device models, and state formats share compatible versions?
3. **Does the host have required capabilities?** CPU features, OS services, drivers, memory models, and security policies?
4. **Where do implementations differ?** Interpreter/JIT/AOT, emulation, hardware virtualization, and device models?
5. **Is external state still valid?** Clocks, network sessions, leases, identities, randomness, and transactions?
6. **Has behavior been tested across target environments?** Starting is not enough; test semantics, side effects, lifecycles, and recovery.

Virtual machine portability spans many layers: virtual ISA, runtime, ABI/API, host OS, CPU, devices, data, and operational state. Interpreters, JIT, AOT, emulation, and hardware virtualization can implement the same contract yet differ in performance, host requirements, and compatibility scope. Native dependencies, host APIs, clocks, memory models, device passthrough, resource limits, and external services can all constrain portability. Snapshots and live migration also require CPU/device/state format compatibility, not just the same guest OS.

For **runtimes of programs and software in general**, analyzing each layer clearly helps determine realistic portability, choose compatibility profiles, design fallbacks, test across implementations, and avoid confusing "can launch" with "works accurately and operates reliably."
