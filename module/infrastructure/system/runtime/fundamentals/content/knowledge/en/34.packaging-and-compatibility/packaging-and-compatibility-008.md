# Portability of Intermediate Code and Compatibility Limits of Native Code

## 1. Why Can the Same Program Run in One Place Yet Fail in Another?

A program may be written once yet yield varying outcomes when distributed: working on a developer machine yet failing on a user machine; running on Linux yet failing on Windows; running on an x86-64 CPU yet failing on ARM64; working on a newer runtime version yet failing on an older runtime; or loading the executable yet missing a required native library.

The reason is that portability does not depend solely on language or file format. A program needs a matching set of compatibility conditions:

- The instruction set architecture of the target CPU or virtual machine.
- The code format and runtime version capable of executing that format.
- ABI, calling conventions, data layout, and linkage rules.
- Operating system APIs and platform services used by the program.
- Required libraries, modules, plugins, and dependencies.
- Runtime configuration, permissions, data, and environmental conditions.

Intermediate code is usually more portable than native code because it is designed for a runtime to execute across multiple architectures. However, intermediate code still depends on the runtime, bytecode version, APIs, and dependencies. Native code typically couples more tightly to a specific CPU architecture, ABI, operating system, and binary libraries.

This lesson belongs to the **Packaging and Compatibility** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages** module. Runtime in this module means the runtime of programs and software in general, not tied to any single programming language. Examples of bytecode, IL, WebAssembly, executables, and shared libraries merely illustrate different artifact forms; the principles apply to VMs, interpreters, JIT/AOT runtimes, and native software.

After this lesson, learners can:

- Distinguish portability from compatibility.
- Understand why intermediate code can run across CPUs yet still needs an appropriate runtime.
- Identify constraints on native binaries across ISA, ABI, OS, and dependencies.
- Interpret an artifact's target platform and target triple.
- Distinguish source packages, bytecode packages, native packages, and universal/fat binaries.
- Understand the roles of dynamic linking, static linking, loaders, and runtime libraries.
- Evaluate the limits of containers, emulation, and compatibility layers.
- Design versioning, packaging metadata, and cross-platform testing.

## 2. Portability and Compatibility Are Two Different Questions

**Portability** asks with what level of modification a program or artifact can be moved to another environment. **Compatibility** asks whether two components or two versions can work together according to contract.

Examples:

- A bytecode package can be portable between x86-64 and ARM64 if both have a compatible runtime.
- A native library built for x86-64 Linux may not be compatible with ARM64 Linux even on the same operating system.
- Two library versions can run on the same OS/CPU yet have different ABIs, making direct substitution impossible.
- A program may load on a newer runtime yet invoke an API that was removed, becoming behaviorally incompatible.

Portability is usually a property of an artifact relative to a target environment set. Compatibility is a relation between two specific sides: producer/consumer, caller/callee, application/runtime, or package/dependency.

## 3. Compatibility Dimensions to Consider

| Dimension | Question |
| --- | --- |
| CPU/ISA | Does the binary contain instructions supported by the target CPU? |
| Binary format | Does the OS loader understand the executable/library format? |
| ABI | Do calling conventions, symbols, layout, and data widths match? |
| OS API | Does the program invoke APIs present on the target OS/version? |
| Runtime | Does the runtime understand the required bytecode, metadata, and semantics? |
| Libraries | Are dependencies at the right version, architecture, and ABI? |
| Data/config | Are files, encoding, paths, and configuration compatible? |
| Security policy | Do identity, permissions, sandboxes, and signing policies permit execution? |
| Behavior | Do components preserve the semantics the application expects? |

A package is considered runnable only when every mandatory dimension holds. File existence or the loader opening the binary confirms only a small fraction.

~~~mermaid
flowchart TD
    A["Package / artifact"]
    B["Format and runtime version"]
    C["OS and API profile"]
    D["CPU / ISA"]
    E["ABI and dependencies"]
    F["Data, config, and security policy"]
    G{"Are all mandatory conditions met?"}
    H["Deployable and testable"]
    I["Incompatible: another artifact / adapter needed"]
    A --> B --> G
    A --> C --> G
    A --> D --> G
    A --> E --> G
    A --> F --> G
    G -->|"Yes"| H
    G -->|"No"| I
~~~

## 4. Source Code, Intermediate Code, and Native Code

Three common artifact forms can be distinguished:

- **Source code:** program representation at the source-language level. Requires a matching compiler/interpreter and dependencies to execute.
- **Intermediate representation/code (IR/bytecode/IL):** intermediate form understood by a runtime or compiler backend. Can be interpreted, JIT-compiled, or AOT-compiled.
- **Native machine code:** instructions generated for a specific ISA and ABI, typically loaded directly by the OS loader or via libraries.

~~~mermaid
flowchart TD
    A["Source code"]
    B["Compiler / frontend"]
    C["Intermediate code"]
    D["Interpreter"]
    E["JIT compiler"]
    F["AOT compiler"]
    G["Native machine code"]
    H["CPU / OS"]
    A --> B --> C
    C --> D --> H
    C --> E --> G --> H
    C --> F --> G
~~~

Not every system has all three stages. Some compilers emit native code directly; some runtimes use bytecode; some use an internal IR before generating machine code. The diagram illustrates common deployment paths rather than a mandatory pipeline.

## 5. Why Is Intermediate Code More Portable?

Intermediate code typically describes operations at a higher level of abstraction than a CPU instruction set. The runtime on each platform is responsible for executing or lowering that code into suitable machine code.

Examples:

- VM bytecode can be interpreted across multiple architectures.
- A JIT-enabled runtime can compile the same bytecode into different machine code on x86-64 and ARM64.
- A WebAssembly module can run on many hosts with compatible WebAssembly runtimes.
- An IL format can be supported by a runtime across multiple OSes/CPUs if APIs and dependencies are also present.

This shifts part of platform adaptation from application developers to the runtime. Yet the runtime cannot automatically make every OS API or native dependency portable.

## 6. Intermediate Code Still Depends on the Runtime

Bytecode is not a universal format understood by every VM. Each runtime may define:

- Magic numbers, file formats, and metadata layouts.
- Opcodes or instruction sets.
- Bytecode and metadata versions.
- Type systems, verification rules, and execution semantics.
- Garbage collection or object models.
- Exception, threading, and synchronization semantics.
- Native interfaces and external symbol resolution.

A bytecode file built for runtime A does not automatically run on runtime B simply because both are called VMs. Runtime B must support the exact format and semantics, or provide a compatible compiler/translator.

## 7. Bytecode Version and Runtime Version

A runtime typically supports a range of bytecode versions. A newer runtime may support older bytecode; an older runtime may fail to understand new opcodes, metadata, or features emitted by a newer compiler.

A package should specify:

- Minimum format version.
- Minimum/maximum runtime version if constrained.
- Mandatory features or extensions.
- API profile or platform target.
- Handling when the runtime is too old.

Do not assume "a newer runtime version always runs every old package" or "same bytecode version means all APIs are identical." A runtime can preserve format while changing APIs, security policies, or behavior in another component.

## 8. Examples of Bytecode and Host Runtimes

Different ecosystems define intermediate code differently:

| Ecosystem | Intermediate artifact | Requirements to run |
| --- | --- | --- |
| JVM-based | Class files/bytecode | JVM supports the class-file version, bytecode features, and required APIs. |
| .NET | CIL/IL in assemblies | Runtime supports IL, metadata, target framework, and dependencies. |
| WebAssembly | Wasm module | Engine supports required proposals/features and host provides matching imports. |
| Python | Interpreter internal bytecode/cache | Must match interpreter implementation and version; `.pyc` should not be treated as a portable artifact across all Python runtimes. |

These examples do not share the same stability levels or compatibility guarantees. Even a format with a public specification can still depend on host APIs, extensions, or concrete profiles.

## 9. WebAssembly: Portable Instruction Format, Host-Dependent

WebAssembly defines a code format and execution model implementable by multiple runtimes across architectures. However, a module may still need host imports to read files, read clocks, open sockets, or invoke services.

Runnability depends on:

- The runtime supporting the versions and proposals used by the module.
- The host supplying imports with matching names, types, and semantics.
- Compatible WASI or host APIs if the module depends on them.
- Memory/table limits and enabled features aligning.
- The module not assuming capabilities the host does not grant.

A Wasm module can be valid by format yet fail to instantiate due to missing imports. Instruction-format portability does not imply whole-application portability.

## 10. API Profiles and Platform Dependencies

Intermediate code can call abstract APIs supplied by the runtime or APIs tied to a platform. For example, an application using the runtime's standard file/network APIs may be more portable than one directly calling an OS-specific API.

An **API profile** describes the set of APIs required by a package. That set may be:

- Standard APIs provided by the runtime.
- APIs by target framework/version.
- APIs by OS family.
- Vendor-provided API extensions.
- Host imports or capabilities supplied by an embedding application.

If a package requires an API absent on some platforms, declare the platform target explicitly or provide adapters/fallbacks.

## 11. Native Binaries Are Constrained by ISA

Native machine code is generated for a specific instruction set architecture (ISA) or ISA subset. An x86-64 binary does not run directly on an ARM64 CPU; nor does an ARM64 binary run directly on x86-64 without appropriate emulation/translation.

Even within the same CPU family, a binary can require specific features:

- AVX/AVX2/AVX-512 on certain x86 CPUs.
- NEON or other extensions on ARM.
- RISC-V instruction set versions or extensions.
- Platform-specific vector, crypto, or accelerator instructions.

If the compiler emits instructions unsupported by the target CPU, the program can fail with an illegal instruction fault. Build targets must define the baseline ISA and permitted features.

## 12. Target Triple and Target Platform

Compilers typically need to know the target to build an artifact. A target triple may describe:

- Architecture: `x86_64`, `aarch64`, `riscv64`...
- Vendor or platform family.
- Operating system.
- ABI/environment, such as a libc variant or calling convention.

Conceptual examples:

~~~text
x86_64-unknown-linux-gnu
aarch64-unknown-linux-musl
x86_64-pc-windows-msvc
aarch64-apple-darwin
~~~

Exact triple names and interpretation depend on the toolchain. Two artifacts with the same architecture and OS can still differ in ABI, libc, minimum OS version, or runtime dependencies.

Never label a binary merely as a "Linux binary" or "Windows binary" while omitting architecture and ABI.

~~~mermaid
flowchart LR
    A["Source / IR"]
    B["Toolchain"]
    C["Target triple + sysroot"]
    D["ISA-specific code"]
    E["OS binary format"]
    F["Loader + ABI + libraries"]
    G["Target machine"]
    A --> B --> C --> D --> E --> F --> G
~~~

## 13. ABI Is the Compatibility Boundary of Native Code

The Application Binary Interface specifies how binary components interact:

- Calling conventions and register/stack usage.
- Data types, widths, alignment, and struct layout.
- Symbol naming, exports/imports, and versioning.
- Return value conventions and passing aggregates.
- Exception/unwind conventions.
- Thread-local storage and certain runtime rules.

Two libraries built for the same CPU and OS can still be ABI-incompatible. For example, the caller expects a struct with field layout A while the library uses layout B; or caller and callee use different calling conventions.

### 13.1. API Compatibility Does Not Imply ABI Compatibility

Two versions can preserve function names and meanings at the source API level while changing binary layout or calling conventions. In that case, source code may recompile cleanly, yet an older binary cannot safely use the new library.

Conversely, the ABI may stay intact while API behavior changes in ways that break application logic. Verify the source/API contract, ABI, and behavior.

## 14. Native Binaries Depend on the Operating System

Executables and shared libraries require a format understood by the OS loader:

- ELF on many Unix-like systems.
- PE/COFF on Windows.
- Mach-O on macOS.

These formats have different metadata, relocations, symbols, sections, and loader rules. A binary built for one format cannot load natively on an OS using another format.

Beyond file format, native code can invoke OS-specific APIs: Win32, POSIX, Linux-specific APIs, Apple frameworks, or driver interfaces. Compatibility or porting layers can bridge some gaps, but do not assume every API has an equivalent.

## 15. libc, Runtime Libraries, and C++ ABI

Native applications typically depend on runtime libraries:

- C runtime/libc.
- C++ standard library and ABI implementation.
- Compiler runtime support.
- Unwinder and exception runtime.
- Threading, math, or sanitizer runtimes.
- Vendor-specific runtime libraries.

On Linux, differences between glibc and musl can affect binary compatibility. A binary linked against newer glibc symbols/versions may fail to run on a system with only an older glibc. Static linking can reduce some dependencies, yet does not eliminate kernel, loader, or dynamic plugin dependencies.

For C++, compiler ABI, standard library, exceptions, RTTI, allocators, and class layouts introduce constraints. Do not assume two compilers or two standard library versions can freely exchange C++ objects. A C ABI with opaque handles and explicit data types is often used to reduce coupling, though it still requires an ABI contract.

## 16. Dynamic Linking and Dependency Resolution

A native executable may depend on shared libraries. The loader locates and loads dependencies at startup or when a module is dynamically loaded.

Dependency resolution can depend on:

- Library name and version.
- Search paths and loader configuration.
- System library paths.
- RPATH/RUNPATH or equivalent mechanisms.
- Environment variables.
- Dependency architecture and ABI.
- Symbol versions and export tables.

If a library or symbol is missing, the program may fail to start or fail only when the code path loading that module runs.

### 16.1. Search Paths Are Part of Compatibility and Security

A program can accidentally load a wrong library of the same name from another directory. Ambiguous search paths cause both compatibility failures and unwanted code-loading risks.

Packages should explicitly declare dependencies, prefer controlled paths and loader mechanisms, and avoid relying on working directories or untrusted environments.

## 17. Static Linking Does Not Make a Binary Completely Independent

Static linking embeds certain library code into the executable, reducing shared library dependencies at runtime. Yet the binary still depends on:

- ISA and CPU features.
- Binary format and loader.
- System calls and kernel behavior.
- Driver/device interfaces.
- External files, certificates, locales, or resources.
- Dynamically loaded plugins or modules.
- Security policies and access permissions.

Static linking also brings trade-offs in binary size, delivering security fixes, license obligations, and multiple processes carrying duplicate copies of code. It is not the default answer for every distribution problem.

## 18. Native Libraries and Plugin Compatibility

Native plugins typically must match the host on:

- Architecture and binary format.
- ABI/calling conventions.
- Plugin API version.
- Struct layout and ownership rules.
- Runtime library and dependency versions.
- Threading, callback, and unload semantics.

The host can check plugin metadata before loading. However, metadata only catches mismatches; it does not prove a plugin is safe or adheres to all semantics.

A plugin built for an older ABI version may require an adapter or compatibility shim. When an ABI breaks, safe solutions typically involve versioned interfaces, rebuilding plugins, or isolating plugins into separate processes with a stable protocol.

## 19. Forward Compatibility and Backward Compatibility

Two commonly used concepts:

- **Backward compatibility:** newer versions continue supporting older artifacts/clients.
- **Forward compatibility:** older components can handle newer data or artifacts to a defined extent.

Forward compatibility is harder if a new format adds opcodes, fields, or semantics unknown to older readers. A reader can skip unknown fields in data schemas, yet cannot execute a new instruction if the runtime does not know its meaning.

When designing formats:

- Use explicit versions.
- Specify how unknown fields/extensions are handled.
- Reserve fields when needed.
- Avoid silently changing existing semantics.
- Define feature negotiation or minimum runtime versions.

## 20. Compatibility Matrix

A cross-platform product should maintain a matrix of supported environments:

| Component | Example values to verify |
| --- | --- |
| OS | Windows, Linux distributions, macOS, BSD... |
| Architecture | x86-64, ARM64, RISC-V... |
| Runtime | Runtime family, version, and feature profile. |
| ABI | Calling conventions, libc, C++ ABI, plugin ABI. |
| Dependencies | Native libraries, system packages, drivers, plugins. |
| Packaging | Installer, archive, container image, app bundle. |
| Security | Signing, permissions, sandboxes, and policies. |

Supporting every combination is unnecessary. Publish tested combinations and distinguish supported, tested, best-effort, and unsupported.

A large matrix can reach hundreds of combinations. Select representative combinations based on prevalence, risk, and ABI differences, while testing targets with special dependencies or features separately.

## 21. Artifact Distribution Strategies

Depending on program type, you can distribute:

- Source packages for users to build in the target environment.
- Bytecode/IL packages requiring a compatible runtime.
- Separate native executables per OS/architecture.
- Shared libraries/plugins per ABI target.
- Universal/fat binaries containing multiple architecture slices.
- Container images for a defined OS/architecture and runtime environment.
- Bundles combining application, runtime, and partial dependencies.

Each approach carries trade-offs in size, startup, updates, reproducibility, system privileges, and support complexity.

## 22. Source Packages and Building at Deployment

Distributing source enables compiling against the user's toolchain and platform. However, build success depends on:

- Compiler and compiler version.
- Build system and build scripts.
- Headers, SDKs, and system libraries.
- Compiler flags, feature detection, and target triple.
- Source/binary dependencies and package managers.
- Network, permissions, and build environment.

Source packages are not automatically portable if code uses OS-specific APIs or assumes a concrete data model. Building at deployment can also yield different artifacts across machines, complicating reproducibility and support.

## 23. Bytecode Packages and Bundled Runtimes

An intermediate-code package can:

- Require users to install the runtime separately.
- Bundle the runtime with the application.
- Run on a host-provided runtime.
- Use a runtime embedded inside another application.

Bundling the runtime gives version control and avoids "target machine missing runtime," at the cost of larger packages and responsibility for shipping security fixes. Using a system runtime shares updates, though compatibility can vary with the installed environment.

The package must publish runtime versions, feature requirements, platform API requirements, and how the runtime is updated.

## 24. Per-Target Native Packages

For native code, separate artifacts are usually needed per target combination:

~~~text
application-linux-x86_64
application-linux-aarch64
application-windows-x86_64
application-windows-arm64
application-macos-arm64
application-macos-x86_64
~~~

Filenames illustrate only the classification scheme. Real targets also require specifying minimum OS version, ABI/libc, compiler runtime, and CPU baseline.

Do not pack binaries of differing architectures into one package without metadata or artifact selection logic. The installer/launcher must pick the right binary and fail clearly if the platform is unsupported.

## 25. Universal/Fat Binaries

Some platforms support a single file containing multiple machine code slices for different architectures. The loader or launch mechanism picks the slice matching the machine.

Advantages:

- Users receive a single artifact.
- Simpler installers.
- Can support multiple architectures in one package.

Trade-offs:

- Larger file size.
- Every slice must be built, signed, and tested.
- External native dependencies must also supply matching slices.
- Certain features/OS versions may differ across slices.

A universal binary does not mean a single instruction stream runs on every CPU; the file contains separate native variants.

## 26. Limits of Container Portability

Container images package the filesystem, application, and user-space dependencies in a defined configuration. They improve user-space reproducibility, yet containers typically use the host kernel.

Therefore:

- Linux containers need a compatible Linux kernel on the host.
- Images must match the architecture or have suitable emulation.
- Kernel features and system calls must exist on the host.
- Device, GPU, filesystem, and network behavior depend on the host.
- Runtime/container engine and security policies remain prerequisites.

Containers reduce differences across user-space environments, yet do not turn an x86-64 binary into native ARM64 or bundle a separate kernel like a VM.

## 27. Emulation and Compatibility Layers

When an artifact does not run directly on the target, you can use:

- **CPU emulation:** simulates a different ISA.
- **Binary translation:** translates instructions or code blocks to the host ISA.
- **OS compatibility layers:** provide APIs/ABIs compatible with another OS.
- **Runtime compatibility:** re-implements runtimes or APIs to run bytecode/packages.
- **Containers/VMs:** provide a more suitable system environment.

These solutions extend reach, yet do not guarantee compatibility for all applications. Drivers, kernel interfaces, timing, privileged instructions, anti-cheat, JITs, self-modifying code, and platform-dependent behaviors can impose limits.

## 28. Performance and Correctness Under Emulation

Emulation can add CPU and memory overhead, especially when translating instructions or converting syscalls. Overhead magnitude depends on technology, workload, and host.

A program that launches via a compatibility layer still requires checking:

- Are calculation results and semantics accurate?
- Do threading, atomic operations, and memory ordering behave properly?
- Are file/network/permission behaviors equivalent?
- Do timing and latency meet requirements?
- Are JIT and native extensions supported?
- Do error handling and signal/exception behavior differ?

"Starts up" is only step one; verify functionality and performance along real execution paths.

## 29. Cross-Compilation and Build Reproducibility

Cross-compilation creates artifacts for a target differing from the build machine. The toolchain needs the target architecture, OS, ABI, sysroot, and target dependencies.

Risks:

- Using host headers or libraries by mistake.
- Linking against wrong-architecture dependencies.
- Compiler choosing CPU features absent on target.
- Sysroot not reflecting minimum OS/library versions.
- Build scripts running target binaries on the host without an emulator.
- Non-reproducible artifacts due to changing dependencies or build inputs.

A sound pipeline pins toolchains and dependencies, records target metadata, inspects binary outputs, and stores build provenance.

## 30. Versioning and Compatibility Contracts

Packages and libraries should publish:

- Package version.
- API version.
- ABI version if exposing a binary interface.
- Bytecode/file format version.
- Minimum runtime version.
- OS/architecture targets.
- Dependency constraints.
- Feature flags or capability requirements.
- Migration/deprecation policies.

Version numbers alone are insufficient. Document the compatibility policy: which versions are backward compatible, which changes break ABI, how unknown features are handled, and support lifetimes for older runtimes.

## 31. Dependency Bundling vs. System Dependencies

Dependencies can be bundled with the application or required from the system:

| Strategy | Benefits | Risks/trade-offs |
| --- | --- | --- |
| Bundle dependencies | Version control and fewer missing-library failures. | Larger packages; security updates follow app releases. |
| System dependencies | Uses OS-managed copies. | Versions may vary across machines. |
| Plugin dependencies | Modular updates/separation. | Complex ABI/version/load-path management. |
| Static linking | Reduces shared library dependencies. | Larger binaries; updates and licenses must be managed. |
| Dynamic linking | Shared libraries and independent updates. | Loader/search-path/ABI dependencies. |

No single strategy fits every application. Balance reproducibility, security patching, licensing, package size, and operational ownership.

## 32. Package Metadata and Manifests

A good manifest helps the installer, launcher, or runtime select the right artifact:

- Package name and version.
- OS and architecture.
- Runtime requirements.
- ABI/API versions.
- Entry points and executables.
- Dependency list.
- Resource/data files.
- Required capabilities/permissions.
- Signatures/hashes and provenance.

Metadata must be verified rather than trusting filenames alone. A package labeled ARM64 containing an x86-64 binary is still the wrong package; hashes/signatures verify integrity and origin without proving code is bug-free.

## 33. Reproducible Builds and Software Supply Chain

Reproducible builds aim to have identical sources and build inputs produce identical artifacts under defined rules. This helps investigate discrepancies and verify binary origins.

Components to control:

- Source revision.
- Compiler, linker, and SDK versions.
- Build flags and target triple.
- Dependency versions and checksums.
- Generated code and build-time tools.
- Timestamps, paths, and environment affecting output.
- Signing and release processes.

Reproducibility does not prove source is safe, yet helps verify the artifact came from published inputs. SBOMs/provenance add dependency and build-process details.

## 34. Code Signing and Platform Policy

A technically compatible artifact can still be blocked by OS or security policies:

- Invalid signature or untrusted signer.
- Package not notarized/approved per platform policy.
- Incorrect executable bit or file permissions.
- Blocked by SmartScreen, Gatekeeper, SELinux, or enterprise policy.
- Runtime requiring signed or allowlisted modules.

Signing verifies origin and detects post-signing tampering; it does not prove ABI compatibility or absence of vulnerabilities. Verify signatures, platform policies, and runtime requirements together.

## 35. Data Portability and Storage Formats

A portable program needs more than a runnable binary. Data it reads/writes also needs a stable format:

- Endianness and integer widths.
- Text encoding.
- Timestamp/timezone semantics.
- Path separators and case sensitivity.
- File permissions and metadata.
- Schema versions and unknown-field handling.
- Floating-point representation and rounding assumptions.

Never write raw in-memory struct layouts to files expecting every compiler/architecture to read them. Use serialization formats with schemas/versions or explicitly defined wire formats.

## 36. Compatibility Testing Across a Platform Matrix

Testing must cover supported combinations, not just the developer machine:

- OS/version.
- CPU architecture and feature baseline.
- Runtime/version and mode (interpreter/JIT/AOT).
- ABI and native dependencies.
- Installation/upgrade paths.
- Permissions, signing, and sandbox policies.
- Data formats/configuration.
- Startup, first use, and steady-state.

Tests can be structured into levels:

- **Build tests:** artifact produced for the right target.
- **Load tests:** loader/runtime loads the artifact and dependencies.
- **Smoke tests:** program starts and performs a basic operation.
- **Functional tests:** behavior and data are correct.
- **Integration tests:** native libraries, OS services, and external dependencies work.
- **Performance tests:** latency/throughput meet targets on the target machine.
- **Upgrade/rollback tests:** newer versions and older data interact properly.

## 37. Diagnosing Portability and Compatibility Failures

When an artifact works in one environment yet fails in another, check layer by layer:

| Symptom | What to inspect |
| --- | --- |
| Illegal instruction | CPU architecture, ISA baseline, and feature flags. |
| Executable format error | Binary format, architecture, and OS loader. |
| Missing shared library | Dependencies, search paths, runtime libraries, and architecture. |
| Undefined symbol | ABI version, export tables, and symbol versions. |
| Bytecode rejected | Runtime version, format version, and unsupported features. |
| Missing import/function | Host API, WASI/profile, or plugin interface. |
| Runs yet produces wrong results | Behavior/API compatibility, data layout, encoding, and numeric semantics. |
| Fails only on older OS | Minimum OS/API/library version. |
| Plugin load failure | Plugin ABI, architecture, dependencies, and signature. |
| Container runs on one host but fails on another | Kernel features, architecture, cgroups/devices, and container runtime. |
| Binary runs yet gets blocked | Code signing, permissions, and platform security policy. |
| Upgrade corrupts data | Schema/version migration and backward compatibility. |

### 37.1. Questions Before Claiming Support for a Platform

- Which target was the artifact built for?
- What are the minimum runtime and API versions?
- Which native dependencies are required?
- Are CPU features beyond baseline used?
- Does the binary require a specific libc or compiler runtime?
- Does the loader find the right dependencies?
- Is the plugin/FFI ABI versioned?
- Are data/config portable?
- Have signing and permission policies been verified?
- Has this combination passed functional/integration tests?

## 38. Common Misconceptions

**"Intermediate code runs everywhere."** False. It needs a runtime that understands the format, version, APIs, and dependencies.

**"Same VM means same bytecode compatibility."** False. Different runtimes may use different formats or semantics; versions of the same runtime can also differ.

**"Same OS means native binaries are compatible."** False. Architecture, ABI, libc, CPU features, and minimum OS versions can still differ.

**"Same CPU architecture means it will run."** False. Binary format, OS APIs, ABI, and dependencies may mismatch.

**"Containers package the kernel too."** False. Containers typically share the host kernel; VMs provide separate guest kernels.

**"Static linking eliminates all dependencies."** False. Kernel, loader, devices, data, and dynamic modules can still be dependencies.

**"Universal binaries are a single instruction stream for all CPUs."** False. They usually contain multiple separate native slices.

**"Emulation guarantees applications behave identically to native."** False. Limits exist around APIs, drivers, timing, performance, and behavior.

**"API compatibility means ABI compatibility."** False. Source/API can remain compatible while binary layout/calling conventions changed.

**"A valid signature means the package is compatible and safe."** False. A signature verifies origin/integrity per trust policy; it does not prove behavior or ABI.

## 39. Self-Check Scenarios

**Scenario A — Bytecode across CPUs.** A bytecode package runs on x86-64 and ARM64. Why is that possible? **Both environments have a runtime that understands the bytecode and supplies compatible APIs/dependencies; the runtime executes or compiles to each ISA.**

**Scenario B — Bytecode version.** An older runtime rejects class files generated by a newer compiler. What might cause this? **Format/opcode/metadata versions or new features exceed what the runtime supports.**

**Scenario C — Native ISA.** An x86-64 binary is copied to an ARM64 machine. Why doesn't it run directly? **Machine instructions were generated for a different ISA; an ARM64 binary or appropriate emulation/translation is needed.**

**Scenario D — ABI mismatch.** Caller and shared library are both on Linux x86-64 yet have different struct layouts. What is the risk? **Both sides misread fields or corrupt data due to ABI incompatibility.**

**Scenario E — libc.** A binary built on a newer system fails on an older host. What should be checked? **Symbol versions and minimum versions of libc/runtime dependencies, along with the target ABI.**

**Scenario F — WebAssembly.** A module validates successfully yet fails to instantiate due to a missing import. Is that contradictory? **No.** A valid format does not guarantee the host supplies every capability/import the module needs.

**Scenario G — Containers.** A Linux x86-64 image runs on a Linux ARM64 host without emulation. Can it run natively? **No.** Containers do not translate ISAs; an ARM64 image or a supported translation mechanism is required.

**Scenario H — Static linking.** A statically linked binary still fails on an older kernel. Why? **It still depends on system calls and kernel behavior; static linking only folds certain libraries into the binary.**

**Scenario I — Plugins.** The host loads a plugin yet calling a function crashes. What should be checked? **Plugin ABI, calling conventions, struct layout, ownership, and version contracts.**

**Scenario J — Universal binaries.** A package has x86-64 and ARM64 slices yet lacks ARM64 native dependencies. What happens? **The ARM64 slice may be selected, yet dependencies fail to load; every dependency also needs a compatible target.**

**Scenario K — Data portability.** A program writes raw structs to a file on a little-endian machine and reads them on a differently endian architecture. What is the risk? **Numeric fields may be misinterpreted; an explicit wire format and byte order are required.**

**Scenario L — Compatibility claims.** A vendor says "supports Linux." What follow-up questions should you ask? **Architecture, distribution/libc, kernel baseline, runtime, dependencies, and tested versions.**

## 40. Summary

Intermediate code is usually more portable than native code because the runtime can execute or compile it for multiple architectures. Yet portability is always conditional: the runtime must understand the format/version, API profiles and dependencies must exist, and the host must provide required capabilities. Bytecode is not a universal format across all VMs.

Native binaries are bound to ISA, binary format, OS APIs, ABI, libc/runtime libraries, CPU features, and dependencies. Sharing an architecture or OS alone does not guarantee compatibility. Containers package user space yet typically share the kernel; emulation and compatibility layers extend reach yet impose limits on APIs, behavior, and performance.

Document target platforms and compatibility contracts in package metadata; version bytecode, APIs, ABIs, and plugin interfaces; manage dependencies, signing, and provenance; and test across the actually supported OS/CPU/runtime matrix. An artifact is portable only within the scope of environments that have been defined and verified—not merely because it uses bytecode or is packaged into a single file.
