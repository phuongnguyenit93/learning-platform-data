# Roles of System Libraries, Runtime Libraries, and Application Libraries

## 1. Why distinguish between library groups?

A program rarely implements every capability on its own. It typically calls libraries to use operating system services, support execution, or reuse capabilities that the application needs. Libraries may coexist in the same process while serving different purposes.

Distinguishing **system libraries**, **runtime libraries**, and **application libraries** helps answer:

- Which component provides the bridge to the operating system and platform?
- Which component helps the program operate correctly throughout its execution lifecycle?
- Which component provides reusable capabilities for the application or business domain?
- Who is responsible for updates, ABI compatibility, resource allocation/deallocation, and error handling?

This lesson belongs to the **Libraries and Dependencies** chapter of **RUNTIME_FUNDAMENTALS** — exploring runtime independently of any specific programming language. Within the scope of this module, runtime refers to the runtime of **programs and software in general**, not tied to a single programming language.

**Key takeaway:** the three groups are distinguished by role. System libraries provide foundational capabilities of the OS/environment; runtime libraries support the rules and services required for a program to execute; application libraries provide reusable capabilities close to product features or the business domain. A single concrete library may serve multiple roles.

## 2. What is a library?

A **library** is a collection of code, data, or resources that can be used by another program through a defined interface. A library may provide:

- Functions and procedures.
- Data types, structures, and algorithms.
- Objects or services with a lifecycle.
- Driver wrappers or adapters.
- Resources, metadata, lookup tables, and accompanying data.
- APIs to access operating system, device, or other service functionality.

A library can be linked into an executable, loaded dynamically at runtime, managed by a runtime, or distributed as a package that an application loads and uses.

### A library is not synonymous with an executable

An executable is typically a unit with an entry point for the operating system or runtime to launch. A library is usually loaded or linked to provide functionality to an executable or another component. However, some platforms allow libraries to be launched directly or contain a plugin entry point; you should examine the actual role rather than relying solely on the file extension.

## 3. What is a system library?

A **system library** is a library that provides foundational capabilities of the operating system or system environment to programs. It usually sits between the application and low-level OS interfaces, enabling programs to use common services under a more stable contract.

Common functional groups:

- Files and filesystems.
- Processes, threads, and synchronization.
- Network sockets and inter-process communication.
- Memory mapping and system-level memory management.
- Time, timers, and clocks.
- Devices, graphics, or operating system interfaces.
- Cryptography, authentication, or foundational services provided by the OS.

System libraries are often shared across many programs. They may be installed and updated alongside the operating system or as part of a runtime/platform package.

## 4. Roles of system libraries

System libraries allow applications to use foundational capabilities without reimplementing every OS- or hardware-dependent detail.

### Providing an abstraction for OS services

For example, an application that wants to open a file can call a library API instead of manually constructing a syscall instruction, setting up registers, and interpreting kernel error codes.

### Standardizing resource access

A library can provide handle types, wrappers, data structures, and management rules for files, sockets, threads, or timers.

### Hiding platform differences at an appropriate level

A library API can expose a uniform interface across multiple OS versions, even though it must use different system calls or mechanisms underneath.

### Reuse and maintainability

Programs share a tested and maintained implementation. Bugs or patches in a system library can be fixed in one place and then applied to many compatible applications.

## 5. System libraries are not the kernel

The kernel is the core of the operating system that runs with privileged access, manages resources, and provides system calls. A system library is typically code running in user space that provides APIs to programs and may call down into the kernel.

~~~text
Application
    |
    v
System library / OS user-space API
    |
    v
System call interface
    |
    v
Kernel
    |
    v
Driver / hardware
~~~

This is a conceptual model. Not every library call results in a syscall; some operations can be handled entirely in user space, read from caches, or use shared memory mechanisms.

### Why is this distinction important?

- A bug in a system library is not necessarily a kernel bug.
- Updating a user-space library differs from updating the kernel.
- The privileges and security boundaries of the two components differ.
- Some system APIs are merely wrappers or abstractions over multiple underlying mechanisms.

## 6. Examples of system libraries across platforms

Names and distribution mechanisms depend on the operating system:

| Platform | Examples | Typical role |
| --- | --- | --- |
| Linux and Unix-like | libc, C system libraries, platform interface libraries | Files, processes, memory, threads, and common user-space APIs |
| Apple platforms | System frameworks and foundational libraries | OS services, networking, graphics, security, and system interfaces |
| Windows | System DLLs and Win32/platform libraries | Processes, files, synchronization, networking, and Windows services |
| Android | Native system libraries and platform libraries | Connecting applications to Android services and components |

These are examples for recognizing roles, not an exhaustive list or a claim that all APIs on these platforms reside in a single library.

## 7. What is a runtime library?

A **runtime library** is a library that supports the services and rules required while a program is executing. It typically provides shared implementations for operations that a compiler, executable, runtime host, or application needs at runtime.

Its functions may include:

- Process/runtime initialization and termination.
- Memory allocation, deallocation, and management support.
- Thread, synchronization, and task scheduling support.
- Exception handling, stack unwinding, and cleanup.
- Object management or garbage collection if the environment uses it.
- I/O, string, formatting, arithmetic, or foundational operation support.
- Module initialization, TLS (thread-local storage), and runtime metadata.

Not every runtime library has all of the capabilities above. The scope depends on the runtime, platform, compiler, and how the program is built.

## 8. What does a runtime library support?

A runtime library typically implements or supports the work required for compiled code to operate according to the semantics provided by the execution environment.

Examples:

- A memory allocation function may request memory from the runtime's allocator.
- A thread creation operation may require a runtime wrapper to manage state and integrate with a scheduler.
- Exceptions may require metadata and helpers to locate handlers, unwind the stack, and invoke cleanup.
- An executable may need a startup routine to set up the environment before entering the program's entry point.
- The runtime may need to perform cleanup or invoke finalization when the process terminates according to a contract.

A runtime library may therefore sit on top of system libraries and call them to perform work. It may also contain OS-independent code or provide shared abstractions.

## 9. Runtime in this lesson does not belong to a single language

Some documentation uses the term runtime library to refer specifically to a library bundled with a particular language or compiler. In this module, it must be understood more broadly: **runtime is the environment and mechanisms that enable a program/software to execute**, not by default the runtime of a single language.

Therefore, a runtime library may support:

- Native programs written in one or more languages.
- Applications hosted by a virtual machine or execution engine.
- Servers with an event loop, worker pool, and task scheduler.
- Plugin systems or processes with their own lifecycle.
- Software using shared allocator, threading, exception, or I/O support.

A concrete runtime may be language-dependent, but the concept of a runtime library in this lesson is classified by its **execution-support role**.

## 10. Examples of runtime libraries

| Component | Typical runtime role |
| --- | --- |
| Startup/initialization support | Sets up state before the program enters its main logic |
| Memory allocator | Allocates and frees memory regions according to runtime policy |
| Threading/task support | Creates, schedules, or manages threads/tasks |
| Exception/unwind support | Locates handlers, unwinds the stack, and performs cleanup |
| Garbage collector support | Tracks objects and reclaims memory if the runtime has a GC |
| I/O support | Shared buffering, streams, or I/O wrappers |
| Runtime metadata support | Provides information about modules, types, symbols, or objects to the runtime |

Some components may be integrated directly into the executable rather than existing as a separate library. The runtime role does not depend on whether they are packaged as a standalone library file.

## 11. What is an application library?

An **application library** is a library that provides functionality an application or product needs to accomplish specific work. It is typically closer to user, product, or business-domain needs than system/runtime libraries.

Examples:

- HTTP clients, RPC clients, and service SDKs.
- Database drivers or data access libraries.
- Image, audio, video, and document processing libraries.
- UI, charting, and data visualization libraries.
- Compression, application-level encryption, or format-processing libraries.
- Computation, search, analytics, or business-logic libraries.
- Authentication, payment, mapping, or notification libraries.

Application libraries let development teams focus on product logic instead of rebuilding common functionality from scratch.

## 12. Roles of application libraries

### Providing business capabilities or product features

For example, an image-processing library can decode formats, resize, convert colors, and export images; a database client library can manage queries, connections, and data mapping.

### Encapsulating reusable algorithms and workflows

A library can provide search, validation, serialization, compression, or business-rule algorithms across multiple applications.

### Creating application-level abstractions

Instead of working directly with sockets, an application uses an HTTP client. Instead of implementing a database protocol itself, an application uses a driver or SDK.

### Allowing implementation swaps

If the library contract is stable, the application can swap implementations or providers with minimal changes to calling logic.

## 13. Comparing the three library groups

| Criterion | System library | Runtime library | Application library |
| --- | --- | --- | --- |
| **Primary goal** | Provide foundational OS/platform functionality | Support program execution and maintain runtime semantics | Provide reusable capabilities for applications/products |
| **Direct consumers** | Applications, runtimes, frameworks, other libraries | Executables, runtime hosts, compiler-generated code, or applications | Application services, product code, frameworks |
| **Scope** | Operating system, processes, resources, and platform | Lifecycle, memory, threading, scheduling, exceptions, I/O support | Protocols, formats, algorithms, UI, and business logic |
| **Common dependencies** | OS/platform and ABI | OS, system libraries, compiler/runtime contract | System/runtime libraries and other dependencies |
| **Update mechanism** | Usually via OS/platform packages | Via runtime/toolchain or application distribution | Via product dependencies |
| **Primary risks** | Platform compatibility and system ABI | Runtime mismatch, lifecycle, allocator/threading contracts | Version conflicts, API/ABI, security, and business behavior |

This is a classification by typical role. A single library may act as both a runtime component and a system library, or an application library may provide an abstraction shared across many applications.

## 14. The groups have overlapping boundaries

Boundaries are not always rigid:

- An OS threading library may be used by a runtime to implement a scheduler.
- Runtime I/O may call a system networking library.
- A TLS library may be distributed by the OS yet used directly by applications.
- A database driver may be used by many applications, yet remain an application-layer dependency.
- A UI framework may expose product APIs while building on top of system frameworks.

To classify a component, ask **what is this component primarily responsible for, and which layer does its contract serve?** Do not rely solely on package names, vendors, or file locations.

## 15. How does a program typically use all three groups?

Consider a server that receives a request, reads data, processes it, and returns a response:

~~~text
Application logic
    |
    +--> Application libraries
    |       HTTP routing, database client, serialization
    |
    +--> Runtime libraries
    |       task scheduling, memory, threading, exception support
    |
    +--> System libraries
            sockets, files, clocks, synchronization, OS services
                    |
                    v
                 Kernel / devices
~~~

The diagram illustrates logical roles. In an actual binary, dependencies may call across layers, be inlined, or be loaded through multiple tiers. Not every application has three layers separated into three independent sets of files.

## 16. System libraries and system calls

Applications usually do not call the kernel directly by preparing every architecture-specific detail themselves. Instead, they may call a system library; the library translates the call into the appropriate system call, normalizes arguments, and interprets results.

Conceptual example:

~~~text
application calls open_file()
        |
        v
system library validates/prepares arguments
        |
        v
system call enters kernel
        |
        v
kernel checks permission and filesystem state
        |
        v
library returns handle or error
~~~

Some library APIs do not map one-to-one to a system call. A library may issue multiple syscalls, use caches, or complete an operation in user space.

## 17. Runtime libraries and program startup

When a process starts, several steps may be needed before application logic runs:

- Setting up the stack and initial state according to the ABI.
- Initializing runtime metadata or TLS.
- Setting up required allocators or subsystems.
- Running module/library initializers according to platform rules.
- Preparing input arguments and environment.
- Calling the application's entry point.

On termination, the runtime may run finalizers, cleanup, or flushing according to its contract. Not every program has an explicit startup library; part of this work may be handled by the loader, OS, or the executable itself.

## 18. Linking: how are libraries attached to a program?

Two common linking approaches:

- **Static linking:** required library code is included into the executable or binary output at build time.
- **Dynamic linking:** the executable references a shared library; the loader locates and loads the library at program startup or when needed.

| Characteristic | Static linking | Dynamic linking |
| --- | --- | --- |
| Packaging | May embed library code inside the binary | Depends on external shared libraries |
| Library updates | Usually requires rebuilding/re-releasing the executable | Library can be updated independently if ABI is compatible |
| Size | May be larger due to linked code | A single library copy can be shared across multiple processes |
| Risks | May retain outdated code for long periods if not rebuilt | May encounter missing libraries or version mismatches at runtime |
| Dependency visibility | Part of the dependencies is already inside the binary | Dynamic dependencies must be resolved by the loader |

Static/dynamic linking is a packaging/linking mechanism, not a classification of system/runtime/application. All three groups can be statically or dynamically linked depending on the platform.

## 19. The dynamic loader and library discovery

When launching an executable with dynamic dependencies, the loader needs to locate the required libraries:

1. Read dependency metadata in the binary.
2. Search for shared libraries according to OS rules, loader configuration, and application packaging.
3. Verify architecture/format and required compatibility.
4. Map the necessary segments into the address space.
5. Perform relocation and symbol resolution.
6. Run initialization routines according to platform rules.
7. Transfer control to the program.

Filenames, search paths, caches, versioned symbols, and resolution order differ across operating systems. You should not apply Windows DLL search rules to ELF or vice versa.

### Common errors

- Shared library not found.
- Found library has the wrong architecture.
- Required symbol does not exist.
- Incompatible ABI.
- Dependency version does not meet requirements.
- Initialization routine failed.

## 20. Dependency graph and transitive dependencies

An application may directly depend on library A, while A depends on B and C:

~~~text
Application
    |
    +--> Library A
    |       |
    |       +--> Library B
    |       |
    |       +--> Library C
    |
    +--> Library D
            |
            +--> Library C
~~~

B and C are **transitive dependencies**. The application might not call them directly yet still needs them for A or D to function.

### Why know the dependency graph?

- Identify the root cause of runtime errors.
- Detect version conflicts.
- Check for outdated or vulnerable libraries.
- Understand the application's size and attack surface.
- Know which libraries must be packaged or installed on the target machine.
- Identify which dependencies can be replaced or removed.

## 21. Versioning and compatibility

A library can change its API, ABI, or behavior across versions.

- **Source/API compatibility:** does caller source code still compile and use the interface correctly?
- **Binary/ABI compatibility:** can a previously built binary still call the new library under the same contract?
- **Behavioral compatibility:** does the observed behavior still match caller expectations?
- **Data/protocol compatibility:** are data formats or protocols between two versions still compatible?

A release may keep function names identical while changing struct layout, ownership, or semantics, causing failures for binary/API callers.

### Semantic versioning does not replace ABI checks

Versioning rules such as major/minor/patch help communicate compatibility intent, but are only reliable when the project strictly adheres to its policy. For binary dependencies, you must check the actual ABI, symbol versions, compiler options, and target platform.

## 22. ABI and boundaries between libraries

When two libraries interact, they must agree on:

- Calling conventions and parameter passing.
- Data size, alignment, and layout.
- Ownership of objects/buffers.
- Which allocator allocates and which allocator frees.
- How errors/exceptions are propagated.
- Threading and callback lifetimes.
- Symbol versions and interface contracts.

A library may compile cleanly yet remain incompatible with a caller if it uses a different ABI. This is why plugin, FFI, and shared library boundaries typically require stable interfaces, opaque handles, or adapters.

## 23. Ownership and resource management across libraries

When a library returns an object or buffer to a caller, both sides must know:

- Who owns the object?
- Who is allowed to free it?
- Can the object be used after the function returns?
- Can it be shared across multiple threads?
- How long may a callback retain a reference?
- On error or cancellation, who performs cleanup?

### Do not arbitrarily mix allocators

If library A allocates an object with an internal allocator, the caller must not use allocator B to free it unless the contract permits it. Two allocators may maintain different metadata and heap management structures.

A common pattern is for the library to provide paired create/destroy or allocate/free functions so the same component manages the lifecycle.

## 24. Thread safety and reentrancy

A library must clearly document its concurrency rules:

- **Thread-safe:** multiple threads can call concurrently under the contract without corrupting shared state.
- **Reentrant:** can be called again in appropriate nested or interrupted situations without corrupting internal state; the exact definition depends on context.
- **Thread-confined:** an object or context may only be used from a single thread.
- **Externally synchronized:** the caller must synchronize access across multiple threads.

Do not assume every function in the same library has the same thread-safety guarantees. Some stateless APIs may be thread-safe while the library's objects or global state require locking.

## 25. Errors and exceptions across library boundaries

A library must define how errors are reported:

- Error codes/statuses.
- Result objects.
- Exceptions under a compatible runtime.
- Callback error channels.
- Future/task failures.

Across an ABI or FFI boundary, exceptions should not propagate arbitrarily if both sides do not share the same exception ABI and runtime. Errors can be caught inside the library and translated into stable error codes/results.

When translating errors, preserve the underlying cause and necessary context without leaking sensitive internal data through public APIs.

## 26. Library initialization and termination

A library may need to initialize:

- Global state.
- Thread pools or schedulers.
- Caches and connection pools.
- TLS/contexts or configuration.
- Resource handles to OS/devices.
- Module registrations or plugin hooks.

It may also need to shut down:

- Stop accepting new work.
- Wait for or cancel running tasks.
- Flush data.
- Close connections/files/handles.
- Release threads and buffers.

### Avoid implicit initialization order dependencies

If library A assumes B was already initialized without expressing the dependency, failures may appear only under a specific load or shutdown order. Use explicit init/close APIs or platform-guaranteed lifecycle mechanisms.

## 27. Performance and overhead of using libraries

Libraries enable reuse, yet also carry costs:

- Function call and abstraction overhead.
- Data conversion between representations.
- Buffer copying and serialization.
- Lock contention or thread scheduling.
- Dynamic symbol lookup/relocation at startup.
- Memory footprint and cache pressure.
- Subsystem or connection pool initialization.

Not every abstraction is slow. Compilers can inline or optimize calls; a library may use far better algorithms than hand-written code. Measure actual workloads rather than drawing conclusions solely from the number of call layers.

## 28. Security and the dependency supply chain

Every library added to an application can expand the attack surface:

- Vulnerabilities in parsers, codecs, protocols, or native code.
- Overlooked transitive dependencies.
- Compromised packages or malicious releases.
- Binaries of unknown origin or non-reproducible builds.
- Build configurations that fetch dependencies without control.
- Legacy libraries that no longer receive patches.

### Management practices

- Use only trusted package sources.
- Track direct and transitive dependencies.
- Apply appropriate pinning/version constraints and controlled updates.
- Scan for vulnerabilities and monitor security advisories.
- Verify checksums/signatures when supported by the workflow.
- Minimize unnecessary dependencies.
- Audit licenses and provenance.
- Maintain a plan to patch or replace unmaintained libraries.

Do not automatically update all dependencies in production without compatibility testing.

## 29. Version management and reproducible builds

A project should explicitly record the dependencies needed to build and run:

- Package versions or ranges.
- Lockfiles or dependency manifests.
- Compiler/toolchain versions and target ABI.
- Shared libraries/system packages required on the target machine.
- Package sources and checksums if needed.
- Update and rollback procedures.

**Reproducible builds** ensure that identical source and dependency inputs produce reproducible build outputs within the guarantees of the toolchain. This aids incident investigation, auditing, and detecting unintended changes.

A lockfile does not strictly guarantee binary compatibility if the OS, compiler, build flags, or target ABI differ. Pin the underlying platform environment as well when high reproducibility is required.

## 30. Licenses and distribution obligations

Libraries may carry different licenses and distribution terms. When packaging an application, know:

- Licenses of direct libraries and transitive dependencies.
- Source/binary distribution terms.
- Attribution or notice requirements.
- Obligations to share modifications or allow relinking under applicable licenses.
- Usage rights for bundled assets, data, or codecs.
- Security update and notification obligations upon distribution.

Do not assume a dependency is permitted simply because it is free to download. Review licenses and your organization's legal policies.

## 31. Choosing the right library category

When evaluating a dependency, determine:

1. Does it provide foundational capabilities, runtime support, or application functionality?
2. Is it already provided by the OS/runtime?
3. Are its API and ABI suitable for the target platform?
4. Is it actively maintained and receiving security patches?
5. Is the license compatible with your distribution model?
6. Does it pull in many transitive dependencies?
7. Are thread-safety, ownership, and error contracts clear?
8. Are performance costs and memory footprint acceptable?
9. Are there alternatives or adapters if the dependency becomes unmaintained?

Building from scratch is not always better. Custom implementations can increase bugs, maintenance costs, and security risks. Conversely, pulling in a large library for a minor feature can bloat the dependency graph unnecessarily.

## 32. Designing boundaries between application and library

Applications should depend on clear contracts rather than letting library implementation details leak throughout the codebase.

Common techniques:

- Adapters/wrappers translating external APIs into internal interfaces.
- Dependency injection to select implementations.
- Opaque handles to hide object layouts.
- Minimal interfaces exposing only required capabilities.
- Standardized error types at the boundary.
- Centralized ownership and lifecycle management.

Example:

~~~text
Application service
       |
       v
Internal storage interface
       |
       +--> Adapter for Library A
       |
       +--> Adapter for Library B
~~~

If a library changes its API, the adapter may be the only place needing adjustment. However, an adapter does not automatically resolve ABI mismatches or semantic differences; it must properly translate ownership, errors, threading, and behavior.

## 33. Libraries and plugins

A plugin is typically a module loaded to extend a host's functionality. It may be packaged as a shared library, though not every shared library is a plugin.

A plugin boundary must define:

- Entry point and how the host discovers plugins.
- ABI/API versioning and capability negotiation.
- Ownership of objects/buffers.
- Threading and callback lifetimes.
- Error isolation and crash handling.
- Init/shutdown ordering.
- How to unload while callbacks or code may still be running.

If the host unloads a library while its function pointers or callbacks are still in use, the process may crash or execute invalid code. Plugin lifecycles must be synchronized before unloading.

## 34. Packaging libraries for deployment

Libraries can be delivered in several ways:

- Installed with the operating system.
- Bundled alongside the executable.
- Placed inside an application bundle.
- Loaded from a runtime image or container image.
- Provided by a package manager.
- Statically linked into the binary.

### What to verify on the target environment

- Are the shared libraries present?
- Are the architecture and ABI compatible?
- Do search paths point to the right locations?
- Do system library versions meet requirements?
- Are runtime dependencies packaged properly?
- Are licenses and security patches managed?

Running successfully on a build machine does not guarantee it will run on a target machine if the build machine has different libraries or versions.

## 35. End-to-end example: image-processing application

An application receives images from users, processes them, and saves the results:

| Component | Role |
| --- | --- |
| System library | Opens files, accesses the filesystem, allocates OS resources |
| Runtime library | Manages memory, threads/tasks, exceptions, and lifecycle |
| Application library | Decodes images, resizes, applies filters, and encodes output formats |
| Application code | Validates requests, selects processing workflows, persists business metadata |

Conceptual flow:

~~~text
User request
    |
    v
Application validation
    |
    v
Image application library
    |
    +--> Runtime memory/thread support
    |
    +--> System file I/O
    |
    v
Output file and application result
~~~

If a file cannot be opened, the system layer may detect a permission error. The application layer decides how to display an appropriate error. If a codec does not support the format, the application library reports a format error. If a worker is cancelled, the runtime/task layer propagates cancellation. Each component detects errors within its scope, while the application coordinates the final behavior.

## 36. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “System libraries are the kernel.” | System libraries typically run in user space and may invoke system calls into the kernel. |
| “A runtime library is always specific to one language.” | Within this lesson's scope, runtime libraries are classified by their general execution-support role. |
| “An application library is used by only one application.” | It can be used by many products; the group name describes functional role, not consumer count. |
| “The three groups are always strictly separate.” | A single library can serve multiple roles or sit on overlapping boundaries. |
| “Every library is a shared library.” | Libraries can be statically linked, dynamically linked, or integrated into a binary. |
| “Static linking eliminates all runtime dependencies.” | Executables may still depend on the OS, drivers, devices, or external services. |
| “Dynamic libraries with the same name are compatible.” | You must verify architecture, symbols, ABI, version, and behavior. |
| “API compatibility means ABI compatibility.” | The binary contract can change even when the source-level API looks identical. |
| “Direct dependencies are all dependencies.” | Libraries also have transitive dependencies. |
| “If a library is thread-safe, all its objects are thread-safe.” | Thread-safety can vary by API, object, and state. |
| “The caller can freely deallocate objects returned by a library.” | You must follow the library's ownership/allocator contract. |
| “Catching exceptions in a global handler is sufficient.” | Errors should be handled at a layer with sufficient context, preserving the cause when propagating. |
| “If it runs on the build machine, it will run in production.” | The target environment may lack libraries or have a different ABI/version. |

## 37. Self-check

**Question 1.** How does a system library differ from the kernel?

**Question 2.** What tasks does a runtime library support while a program executes?

**Question 3.** Why should runtime libraries not be equated with a specific language's library in this module?

**Question 4.** Which group is an HTTP client library usually placed in? Why does classification still depend on usage role?

**Question 5.** Why can a single library have both a runtime role and a system role?

**Question 6.** How do static linking and dynamic linking differ?

**Question 7.** What is a transitive dependency and why must it be tracked?

**Question 8.** Why are matching function/API names insufficient to guarantee ABI compatibility?

**Question 9.** Why should an object not be freed with a different allocator than the one that allocated it unless the contract allows it?

**Question 10.** When deploying an application to another machine, which dependencies should be checked?

### Answer hints

1. The kernel is the OS core running with privileged access; a system library usually runs in user space, provides APIs, and may invoke system calls.
2. Startup, memory allocation, thread/task support, exception/unwinding, object lifecycle, I/O helpers, and other execution services depending on the runtime.
3. Because the learning scope is the runtime of programs/software in general, including execution mechanisms not tied to a single language.
4. Usually an application library because it provides HTTP communication for applications; if integrated as a foundational component of a runtime or OS, its role may differ.
5. A runtime can directly use OS services such as threads, clocks, memory, and I/O; a foundational library can simultaneously provide execution support.
6. Static linking embeds library code into the binary at build time; dynamic linking references a shared library that the loader finds/loads at runtime or when needed.
7. A dependency of a direct dependency; it must be tracked to detect version conflicts, vulnerabilities, licenses, and runtime errors.
8. The ABI also includes calling conventions, registers/stack, data layout, ownership, and symbol contracts.
9. Allocators may use separate metadata and heaps; cross-deallocation can cause corruption or memory errors.
10. System libraries, runtime libraries, application dependencies, architecture, ABI, versions, search paths, licenses, and security patches.

## 38. Key takeaways

When analyzing a library in a system, ask:

1. **What capability does it provide?** OS/platform service, execution support, or application functionality?
2. **Which layer depends on it?** Runtime, application, plugin, process, or multiple components?
3. **How is it linked and loaded?** Static, dynamic, package, framework, or plugin?
4. **What is the compatibility contract?** API, ABI, data layout, symbols, and versions?
5. **Who manages the lifecycle?** Initialization, ownership, allocator, threads, and cleanup?
6. **What risks does it introduce?** Transitive dependencies, security, licenses, platform, and operations?

System libraries provide foundational OS/platform capabilities; runtime libraries support startup, memory, threading, scheduling, exceptions, and mechanisms needed for program execution; application libraries provide algorithms, protocols, formats, or capabilities close to product/business features. The three groups are classified by role and may overlap. Whether statically or dynamically linked, every dependency requires clear API/ABI contracts, ownership, lifecycle, versioning, and security policies.

For **the runtime of programs and software in general**, understanding the roles of each library group helps structure system layers, select appropriate dependencies, diagnose loading/linking failures, maintain binary compatibility, and safely manage the entire dependency chain.
