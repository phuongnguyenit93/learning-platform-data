# Dependence on CPU Architecture, Operating System, and ABI

## 1. Why Does a Software Package Not Run on Every Machine?

A software package may contain executables, libraries, data, and metadata. To run, the binary components must match the CPU, operating system, binary format, ABI, and dependencies present on the target machine. Having the same application name or the same source code does not guarantee binary compatibility.

For example, an executable built for x86-64/Linux cannot by default run directly on ARM64/Windows. Even on two machines both running x86-64 and Linux, a binary can still fail if it requires an ISA extension that the target CPU lacks, needs a newer glibc version, or depends on a different ABI.

This lesson belongs to the **Packaging and Compatibility** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtime independently of programming languages. Within the module scope, runtime here refers to the runtime of **programs and software in general**, not tied to any single programming language. The lesson examines native programs, libraries, runtime hosts, packages, and deployment environments.

**Main idea:** the runnability of a binary is the intersection of multiple conditions: architecture/ISA, operating system, binary format, ABI, libraries/runtime, platform version, and configuration. Packaging must accurately describe these conditions so the software installs and runs on the right target.

## 2. Compatibility Has Multiple Layers

A program must pass through multiple compatibility layers:

~~~text
Application behavior
        |
        v
Package metadata and dependencies
        |
        v
Runtime libraries / native libraries
        |
        v
ABI and binary format
        |
        v
Operating system APIs and kernel interface
        |
        v
CPU architecture and ISA features
        |
        v
Hardware
~~~

Incompatibility at any layer can prevent a program from installing, loading, starting, or cause it to behave incorrectly when hitting a specific instruction/API.

When assessing compatibility, ask: Can the CPU execute the instructions; does the OS understand the executable format; does the ABI match; are dynamic dependencies available; are the API/kernel features supported; and does the package declare the right platform?

## 3. CPU Architecture and Microarchitecture

**CPU architecture**, or instruction set architecture (ISA), defines the contract used by machine code: instructions, registers, memory model, exceptions, and architectural features.

**Microarchitecture** is how a specific CPU implements that ISA, such as pipelines, caches, execution units, and branch predictors.

Two CPUs with different microarchitectures that support the same baseline ISA can run the same binary. Performance and power consumption may differ significantly.

Conversely, two CPUs with similar commercial names may still differ in ISA features or extensions. A binary using extensions absent on the target CPU can raise an illegal instruction fault.

## 4. ISA and Instruction Extensions

Common ISA families include x86/x86-64, ARM/AArch64, RISC-V, Power ISA, and several mainframe or embedded architectures.

An ISA may have many extensions or features:

- SIMD/vector instructions.
- Crypto instructions.
- Atomic operations.
- Bit manipulation.
- Matrix/vector acceleration.
- Virtualization features.

During build, the compiler can emit code using only a common baseline or leverage specific extensions. If a binary contains instructions not supported by the target CPU, the program can crash as soon as that code path executes.

Do not merely label a package as x86-64 and assume every x86-64 CPU can run it. You need to know which ISA baseline/extensions the binary requires.

## 5. 32-Bit, 64-Bit, and Word Size

32-bit and 64-bit typically relate to register width, pointer size, and the addressing model used by the ABI/platform. This difference affects:

- Pointer size.
- Size of `size_t` or equivalent native types.
- Struct layout and alignment.
- Addressable memory capacity.
- Calling conventions and register usage.
- Binary and library sizes.

A 32-bit binary can run on a 64-bit OS if the OS supports a compatibility layer and provides sufficient 32-bit libraries. Conversely, you generally cannot run a 64-bit binary on an OS/kernel that only supports a 32-bit userland.

### Data Model

The sizes of `long`, `int`, `size_t`, and pointers depend on the data model/ABI:

| Data model | int | long | Pointer |
| --- | ---: | ---: | ---: |
| ILP32 | 32 bit | 32 bit | 32 bit |
| LP64 | 32 bit | 64 bit | 64 bit |
| LLP64 | 32 bit | 32 bit | 64 bit |

Many 64-bit Unix-like systems use LP64; 64-bit Windows typically uses LLP64. Code or binary serialization that assumes `long` is always as wide as a pointer may not be portable.

## 6. Endianness and Data Representation

**Endianness** describes the byte order when representing a multi-byte value in memory:

- Little-endian: the least significant byte sits at the lowest address.
- Big-endian: the most significant byte sits at the lowest address.

Some architectures support multiple modes or have specific conventions for certain interfaces. Do not assume all CPUs or devices use the same byte order.

If a program writes raw struct memory to a file or network, the data may depend on endianness, word size, padding, and ABI. Portable data formats should specify byte order, field width, encoding, and version instead of dumping memory layouts directly.

## 7. Target Architecture and Target Triple

When building native software, the toolchain usually needs to know the target platform. A **target triple** can describe the architecture/CPU family, vendor or platform family, operating system, and ABI/environment variant.

Examples:

~~~text
x86_64-unknown-linux-gnu
aarch64-unknown-linux-gnu
x86_64-pc-windows-msvc
aarch64-apple-darwin
~~~

The exact format and components depend on the toolchain. The triple helps the compiler select the right instructions, calling conventions, object format, system headers, and libraries.

### Build Host and Target

- **Build host:** the machine running the compiler/build tools.
- **Target:** the platform where the output binary will run.

These two platforms can differ during cross-compilation. Do not confuse libraries on the build host with libraries required for the target.

## 8. Operating System and Userland

The operating system provides multiple layers:

- Kernel and system call interface.
- User-space system libraries.
- Dynamic loader.
- Filesystem and device interfaces.
- Process/thread/synchronization APIs.
- Service manager and platform services.

Two operating systems running on the same CPU architecture can still use different binary formats, ABIs, syscall interfaces, and system APIs.

For example, an ELF executable for Linux does not automatically run as a PE executable on Windows just because both machines use x86-64.

## 9. Kernel Compatibility and User-Space Compatibility

The kernel manages processes, memory, devices, filesystems, and provides system calls. Userland includes the loader, libc/system libraries, runtime, and applications.

A program may load yet call a system API absent on an older OS version; invoke a new syscall unsupported by an older kernel; require a newer user-space library even if the kernel is new enough; or fail to locate the dynamic loader even though the file is installed.

Therefore, OS version requirements must specify both kernel features and user-space dependencies whenever they affect the application.

## 10. Binary Formats: ELF, PE, and Mach-O

The OS loader must understand the executable/shared library format:

| Binary format | Common platforms | Related components |
| --- | --- | --- |
| ELF | Linux, many Unix-like systems | Program headers, sections, symbols, relocations, dynamic metadata |
| PE/COFF | Windows | Headers, sections, import/export tables, relocations |
| Mach-O | Apple platforms | Load commands, segments, symbols, dylib references |

These formats are not directly interchangeable. Each loader has its own rules for mapping, relocation, symbol resolution, dependencies, and initialization.

A file having the right extension or name does not guarantee its internal binary format is suitable.

## 11. The Loader and the Binary Loading Process

When launching an executable, the OS loader or runtime loader typically needs to:

1. Check the binary format and architecture.
2. Create the process address space and map required segments.
3. Load or locate dynamic dependencies.
4. Apply relocations.
5. Resolve symbols/imports.
6. Set up the stack, environment, and startup state.
7. Run initializers according to platform rules.
8. Transfer control to the entry point.

A failure at any step can prevent the program from starting even if the file was installed successfully.

## 12. What Is an ABI and Why Does It Affect Compatibility?

**Application Binary Interface (ABI)** is the binary-level contract between compiled components. An ABI may specify:

- Calling conventions.
- Registers used for arguments and return values.
- Caller-saved/callee-saved registers.
- Stack layout and alignment.
- Data type sizes, alignment, and struct layout.
- Symbol naming and name mangling.
- Exception/unwind conventions.
- TLS, object layout, or platform-specific runtime metadata.

Two binaries can share the same ISA yet be incompatible if they use different ABIs.

### API Compatibility Differs from ABI Compatibility

API is the contract at the source-code and behavioral level. ABI is the contract at the binary level. Keeping the same function name does not guarantee preserving the ABI if data types, calling conventions, struct layouts, or symbol versions change.

## 13. Calling Conventions and Register Mapping

A calling convention specifies how the caller passes arguments and receives results. ABIs may differ on:

- Which registers hold integer/pointer arguments.
- Which registers hold floating-point/vector arguments.
- How overflow arguments are placed on the stack.
- Which registers the callee must preserve.
- Stack alignment at call sites.
- Hidden parameters for aggregate returns.

For example, Windows x64 and System V AMD64 allocate arguments differently even though both are x86-64. A library built for an incompatible ABI may receive wrong arguments or corrupt the caller's state.

## 14. Data Layout and Struct Packing

The layout of a struct/record can depend on:

- Field types and sizes.
- Alignment of each field.
- Padding inserted by the compiler.
- Packing options.
- ABI and compiler target.
- Bitfield representation.
- Enum size and underlying type.

If two binaries exchange structs via memory without agreeing on layout, fields may be misread.

To design stable interfaces, use fixed-size types when a stable binary format is needed; define versions and packing explicitly; use serialization instead of dumping raw structs; use opaque handles when hiding internal layout; and avoid exposing bitfields or compiler-dependent native types across a public ABI.

## 15. System Call ABI

The system call interface also has a binary convention: syscall numbers, registers holding arguments, how pointers are passed, how error codes are returned, and rules for transitioning into the kernel.

Applications typically call system libraries instead of issuing syscalls directly. Libraries translate API calls into appropriate syscalls and handle platform details.

If a program issues syscalls directly, it couples more tightly to the OS, architecture, and syscall ABI. The kernel may change or lack support for a syscall on older versions.

## 16. System Libraries and C Runtime

Native binaries typically depend on user-space libraries:

- libc or the system C library.
- Threading library.
- Math library.
- Runtime startup/support library.
- Dynamic loader.
- Crypto, graphics, networking, or platform frameworks.

On Linux, a binary may depend on glibc or musl. These two environments are not always directly ABI-compatible. A binary linked against glibc may require newer symbol versions than the glibc present on the target machine.

Packages should declare or bundle dependencies per platform policy. Do not assume every host has the exact same system libraries installed just because they share the same OS name.

## 17. Dynamic Linking and Shared Libraries

Dynamic linking allows an executable to reference shared libraries loaded by the loader at runtime or on demand.

Benefits:

- Multiple processes can share code pages.
- Libraries can be updated independently if the ABI is compatible.
- Reduces repeated bundling of the same library.

Risks:

- Missing library at runtime.
- Version does not satisfy symbol/version requirements.
- Wrong library found with the same name.
- ABI mismatch.
- Unsafe or altered search paths.

A package must describe dynamic dependencies and ensure the loader can locate the right library version.

## 18. Static Linking Does Not Eliminate All Platform Dependencies

Static linking pulls required library code into the binary at build time. This can reduce shared library dependencies on the target machine, but does not make a binary universally portable.

The binary still depends on ISA and CPU features, OS binary format and system call behavior, kernel features and permissions, ABIs of remaining dynamic interfaces, drivers/devices or external services, and dynamically loaded plugins or libraries.

Static linking can also make the binary larger and require rebuilding/redeploying the application to pick up library patches.

## 19. Dynamic Loader Search Paths

The loader finds shared libraries according to OS rules and binary metadata. Sources may include system library directories, loader cache/configuration, RPATH/RUNPATH or equivalent metadata, environment variables, the application bundle directory, and Windows DLL search rules.

Unsafe search paths can cause a process to load a spoofed library or a wrong library version. For privileged applications, avoid relying on directories writable by untrusted users.

Do not copy search paths from one OS to another; loader semantics differ.

## 20. Symbol Versioning and Compatibility

A shared library can export multiple symbols or versions of a symbol. Symbol versioning helps a binary require the exact interface it was built against.

If a binary needs a newer symbol version while the target machine only has an older version, the loader may refuse to start with an unresolved version/symbol error.

Versioning mechanisms differ across ELF, PE, and Mach-O. Packages must declare minimum platform/library versions and be tested on the oldest supported environment.

## 21. Runtime Dependencies

A binary may need runtime support beyond system libraries:

- Runtime startup library.
- Exception/unwind support.
- Garbage collector or object runtime.
- JIT/compiler runtime.
- Thread/task scheduler support.
- Native extension host.
- Runtime-specific metadata or shared components.

Some runtimes are bundled with the application; others are installed machine-wide. If a package requires an external runtime without declaring it, the application may work on a development machine and fail on a clean machine.

### Self-Contained and Framework-Dependent

- **Self-contained deployment:** the package includes the required runtime/dependencies per the deployment model, reducing the need for separate runtime installation at the cost of larger size.
- **Framework-dependent deployment:** the package requires a compatible runtime/framework already present on the target machine.

Exact terminology varies by ecosystem. Either way, explicitly state the runtime version and target architecture.

## 22. OS Version and Minimum Deployment Target

A binary may depend on APIs or kernel features introduced in a specific OS version.

Common requirements include minimum OS version, minimum kernel version, API level/platform SDK, minimum system library version, driver/device features, and security framework/certificate store capabilities.

Building with a newer SDK does not automatically mean the binary runs on all older OSes. The compiler/linker may emit references to newer APIs or symbols absent on older targets.

## 23. Linux Distributions and libc Compatibility

Linux distributions can differ in glibc version, musl or other libc, dynamic loader path, library packaging and symbol versions, kernel version/configuration, system services, and filesystem layout.

A binary built on a newer distro may require glibc symbol versions not provided by an older distro. Building on an older baseline environment can increase compatibility across many newer distros, provided other dependencies are compatible.

The Linux kernel syscall ABI is one layer; the user-space ABI, libc, and package conventions are other layers. Specify the concrete target environment rather than writing simply "Linux".

## 24. Windows and Runtime Redistributables

Windows applications may depend on Windows APIs and a minimum Windows version, system DLLs, the Visual C++ runtime or other runtime redistributables, the Windows SDK/API set, x86/x64/ARM64 architecture, calling conventions, and compiler ABI.

If a runtime DLL is missing, the loader may report a missing module. If the DLL exists but has the wrong architecture or lacks a required export, loading can also fail.

Do not arbitrarily copy system DLLs into a package. Follow the platform's redistributable and servicing rules.

## 25. Apple Platforms and Universal Binaries

Apple platforms use Mach-O and have distinct targets such as macOS, iOS, and related platforms. Sharing an architecture does not mean a binary works on every Apple OS, because APIs, entitlements, sandboxes, and minimum deployment targets differ.

A **universal/fat binary** can contain multiple architecture slices in a single file, such as `x86-64` and `arm64`. The loader selects the slice matching the running machine.

A universal binary solves architecture differences within the supported platform scope; it does not turn a macOS binary into an iOS binary or automatically resolve all dependencies.

## 26. Multi-Architecture Packages

A package repository can distribute multiple artifacts:

~~~text
application/
    linux-x86_64/
    linux-aarch64/
    windows-x86_64/
    windows-arm64/
    macos-universal/
~~~

The package manager or installer selects the artifact matching the target. Actual organization can use package names, metadata, manifests, or multi-platform indices.

Metadata must describe the OS/platform, CPU architecture, ISA feature baseline if needed, ABI/environment variant, minimum OS/runtime version, dependencies, and integrity information.

Do not rely solely on filenames to select artifacts when metadata can describe the target explicitly.

## 27. Cross-Compilation

Cross-compilation is building on one host to produce a binary for a different target.

~~~text
Build host: x86_64 Linux
Target:     aarch64 Linux

Compiler runs on x86_64
Compiler emits AArch64 object code
Linker uses AArch64 target libraries
Output runs on compatible AArch64 environment
~~~

Cross-compiling requires a compiler supporting the target, target headers and libraries, an appropriate sysroot, target linker and binary tools, build scripts distinguishing build-time tools from target executables, and configuration of the target ABI and CPU features.

A common mistake is a build script accidentally executing a target binary as if it were a build-host tool.

## 28. Sysroot and Toolchain

A **sysroot** is a directory tree representing the target environment that the compiler/linker uses to find headers, libraries, and certain platform metadata.

A sysroot prevents accidentally linking against the build host's libraries. However, the sysroot must match the target architecture, ABI and libc, minimum OS/kernel environment, SDK version, and toolchain/linker.

If the sysroot is newer than the target environment, the binary may reference symbols/APIs absent on older machines.

## 29. Native Extensions and FFI

A program running on a portable virtual machine or runtime may still call native extensions via FFI. Those extensions are typically built separately for each combination of OS, CPU architecture, ABI/calling convention, runtime version/extension API, and libc/system libraries.

For example, a portable module calling a native image codec may need separate codec binaries for Linux x86-64, Linux ARM64, and Windows x64.

To reduce risk, package artifacts per target, use stable ABI boundaries, check capabilities before loading extensions, provide fallbacks if appropriate, and fail with a clear error when an extension is missing or incompatible.

## 30. Container Images and CPU Architecture

Container images typically contain userland and application dependencies for a target architecture. Containers do not carry their own kernel; they use the host kernel.

An image can declare platforms such as `Linux/amd64` or `Linux/arm64`. Multi-platform image manifests let the runtime pick the matching image variant.

Container images still depend on host kernel and system call compatibility, CPU architecture/ISA, native libraries inside the image, driver/device access, and runtime/container engine features.

A `Linux/amd64` image does not run directly on `Linux/arm64` without appropriate emulation/translation. Nor do containers make the Windows kernel equivalent to the Linux kernel.

## 31. Emulation and Compatibility Layers

When the target differs from the host, you can use:

- **CPU emulation:** simulates instructions of another ISA.
- **Dynamic binary translation:** translates code blocks to the host ISA at runtime.
- **OS compatibility layers:** translates APIs/ABIs from one environment to another.
- **Subsystems/virtualization:** provides a compatible kernel or execution environment.

These approaches vary in compatibility. A compatibility layer may support most common APIs, yet not every syscall, driver, or specialized behavior.

Emulation extends where software can run, but usually adds overhead and may not support every feature.

## 32. CPU Feature Detection and Runtime Dispatch

An application can contain multiple code paths: a baseline using common instructions; an optimized path using SIMD/crypto extensions; and a fallback path for CPUs lacking the feature.

Runtime dispatch must:

1. Detect CPU features via a reliable API.
2. Check that the OS has enabled/saved the required state for that feature.
3. Invoke the code path only when all conditions hold.
4. Provide a semantically equivalent fallback.
5. Test on CPUs lacking the extension.

Checking only the model name or inferring from CPU frequency is insufficient. Incorrect dispatch can crash the program with an illegal instruction fault.

## 33. Package Metadata and Dependency Declarations

The package manager needs to know which environments a package fits. Metadata typically describes package name/version, OS/distribution/platform, CPU architecture, ABI or libc requirements, minimum OS/runtime version, dependency/version constraints, optional features/conflicts, file ownership/entry point/install scripts, and signatures/checksums/provenance.

Accurate metadata lets the package manager reject incompatible installations before any binary executes.

Overly broad dependency constraints can install incompatible versions; overly narrow constraints can make the package hard to install on systems that would actually satisfy it.

## 34. Package Formats and Package Managers

Ecosystems have different package formats and management rules:

- Debian packages.
- RPM packages.
- Windows installers/MSIX or other package formats.
- Apple application bundles/packages.
- Container images.
- Archives or portable application bundles.

The package format defines how metadata, files, dependencies, install scripts, and signatures are represented. A package format does not by itself make the binaries inside portable to another OS.

## 35. Versioning and Compatibility Policies

A product should publish the lowest supported OS version, CPU architecture and ISA baseline, ABI/libc/runtime requirements, minimum shared library versions, runtime/SDK/API levels, device/driver requirements, and platforms no longer supported.

A compatibility policy tells users and deployment systems which targets are supported. When dropping support for a platform, communicate clearly and provide an upgrade path.

### Backward and Forward Compatibility

- **Backward compatibility:** newer versions still support older artifacts/interfaces per the contract.
- **Forward compatibility:** older components can handle newer data/interfaces to a defined extent.

Do not assume an old package automatically understands new features or that a new package always runs on an old OS.

## 36. Package Security and Integrity

Packages need protection for both origin and integrity:

- Digital signatures or signature verification.
- Checksum/integrity checks.
- Trusted repositories.
- Provenance/build metadata.
- Control over dependencies and update sources.
- Secure update procedures.
- Review of install scripts and execution privileges.

A signature authenticates that the artifact was signed by a trusted key and has not been altered since signing under the verification mechanism; it does not by itself prove the code is safe or bug-free.

## 37. Reproducible Builds and Per-Target Artifacts

Reproducible builds help verify that an artifact came from deterministic sources and build inputs. For multiple targets, record the source revision, compiler/linker/toolchain versions, target triple and CPU feature baseline, sysroot/SDK, dependency versions, build flags/environment, and artifact checksums/signatures.

This helps investigate why two packages with the same version have different binaries, or why a specific target exhibits an issue.

## 38. Diagnosing Compatibility Failures

When a binary fails to run on a target machine, check in order:

1. **Architecture:** does the binary match the CPU architecture?
2. **ISA features:** does the CPU support the instruction extensions used?
3. **Binary format:** does the loader recognize the executable format?
4. **OS version:** are the minimum API/kernel features present?
5. **ABI:** do calling conventions, data layout, and symbol contracts match?
6. **Dynamic dependencies:** can the loader find the right shared libraries?
7. **Runtime:** is the runtime support library the right version/architecture?
8. **Package metadata:** was the right artifact selected for the target?
9. **Permissions/policy:** does the OS permit running or loading the binary?
10. **Devices/external dependencies:** are required drivers, services, or devices available?

### Indicative Symptoms

| Symptom | Layer to inspect |
| --- | --- |
| Exec format error / bad image | Binary format, architecture, or executable header |
| Illegal instruction | ISA extension or CPU feature baseline |
| Missing DLL/shared object | Dynamic dependency and loader search path |
| Undefined symbol/version | ABI, symbol exports, or library version |
| Entry point/API not found | OS version or platform API |
| Crash at FFI boundary | Calling convention, layout, ownership, or ABI |
| Fails only on older distros | libc, symbol version, kernel, or system libraries |
| Container fails to start on ARM | Image architecture, emulation, or native build |

## 39. Compatibility Testing Matrix

Do not test only on the build machine. A test matrix may include:

| Axis | Variants to consider |
| --- | --- |
| CPU architecture | x86-64, ARM64, and actual targets |
| ISA baseline | Oldest CPU and CPUs with optimized extensions |
| OS | Publicly supported OSes/platforms |
| OS version | Minimum supported and current releases |
| ABI/libc | ABI variants, glibc/musl, or relevant runtime ABIs |
| Runtime | Minimum version and newer versions |
| Linking | Static, dynamic, and plugins/native extensions |
| Packaging | Installer, package manager, bundle, or container |
| Lifecycle | Fresh install, upgrade, rollback, and uninstall |

If the matrix is too large, select representative risk-based combinations, but always test the minimum target, differing architectures, and critical dependency paths.

## 40. Comprehensive Example: Releasing a Command-Line Tool

Suppose a tool is released for Linux, Windows, and macOS, supporting x86-64 and ARM64.

A release workflow might:

1. Define the target triple for each artifact.
2. Select an appropriate CPU baseline without assuming the newest extensions.
3. Build with the corresponding sysroot/SDK.
4. Check ABIs and runtime dependencies.
5. Produce per-OS/architecture artifacts or universal binaries where supported by the platform.
6. Generate package metadata and dependency declarations.
7. Verify the dynamic loader on a clean machine.
8. Sign artifacts and generate checksums/provenance.
9. Install, upgrade, and run smoke tests on real targets.
10. Publish minimum OS, CPU features, runtime requirements, and support boundaries.

### Example Artifact Matrix

| Artifact | Target | Notes |
| --- | --- | --- |
| tool-linux-x86_64 | Linux x86-64 | Depends on published ABI/libc |
| tool-linux-aarch64 | Linux ARM64 | Native build or cross-compiled |
| tool-windows-x64 | Windows x86-64 | PE format and required runtime DLLs |
| tool-windows-arm64 | Windows ARM64 | ARM64 ABI and native dependencies |
| tool-macos-universal | macOS x86-64 + arm64 | Contains multiple architecture slices |

Artifact names are illustrative only. Real packages require appropriate metadata and signatures.

## 41. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Same source code means the same binary runs everywhere." | Binaries must be built for the target's ISA, OS, ABI, and dependencies. |
| "Same x86-64 guarantees compatibility." | CPU feature baseline, OS, ABI, and library versions can still differ. |
| "64-bit just means 64-bit pointers." | The data model also determines native type sizes, layout, and ABI. |
| "Linux is a single target." | Distros, libc, loader, kernel, and userland can differ. |
| "Static linking eliminates all dependencies." | The binary still depends on ISA, OS/kernel, drivers, policies, and external services. |
| "Successful package installation means the binary will run." | Loader, symbol resolution, permissions, and runtime dependencies can still fail. |
| "Same DLL/shared library name means same ABI." | Check architecture, symbol versions, ABI, and behavior. |
| "Cross-compiling is just renaming the output." | Requires target compiler, sysroot, headers, libraries, and linker. |
| "Container images carry a kernel so they run on any host." | Containers share the host kernel and still depend on architecture/kernel features. |
| "Universal binaries run on every OS from the vendor." | They only contain multiple architecture slices within the built platform scope. |
| "A package signature proves the software is safe." | A signature verifies signing origin and integrity, not that the code is bug-free. |
| "Testing only on the newest machine is enough." | Test the minimum supported target and ABI/dependency boundaries. |

## 42. Self-Check

**Question 1.** Why does an x86-64/Linux binary not run directly by default on ARM64/Linux?

**Question 2.** How does CPU architecture differ from microarchitecture?

**Question 3.** Why can one CPU encounter an illegal instruction even within the same x86-64 family?

**Question 4.** What do ILP32, LP64, and LLP64 describe?

**Question 5.** Why are ELF, PE, and Mach-O not directly interchangeable?

**Question 6.** How does the ABI affect compatibility between an executable and a shared library?

**Question 7.** Why does static linking not make a binary universally portable?

**Question 8.** What problem does a sysroot solve in cross-compilation?

**Question 9.** Why does a container image still need the right architecture and a compatible host kernel?

**Question 10.** When releasing cross-platform, what requirements should package metadata describe?

### Answer Hints

1. Because the binary contains instructions for x86-64; ARM64 needs corresponding machine code or emulation/translation.
2. Architecture defines the ISA contract; microarchitecture is how a specific CPU implements that ISA.
3. The binary may use extensions such as vector/crypto instructions unsupported by the target CPU.
4. They describe the sizes of `int`, `long`, and pointers in a data model; LP64 and LLP64 differ in the size of `long` on 64-bit platforms.
5. Each OS loader understands its own binary format, headers, relocations, and dependency metadata.
6. The ABI determines calling conventions, registers, stack, layout, and symbols; mismatches can mispass arguments/returns or fail to load.
7. The binary still depends on CPU ISA, OS/kernel, permissions, drivers, dynamic plugins, and external services.
8. A sysroot provides target headers/libraries/metadata so the compiler and linker do not accidentally pull from the build host.
9. Containers share the host kernel; the userland image must match the CPU architecture and require compatible syscalls/kernel features.
10. OS/platform, architecture, ISA baseline, ABI/libc, minimum OS/runtime version, dependencies, package version, and integrity/signatures.

## 43. Takeaways

When evaluating a binary or package, ask:

1. **What is the target CPU?** Which architecture, word size, and ISA extension baseline?
2. **What is the target OS?** Which binary format, kernel features, and user-space APIs/versions?
3. **Which ABI is required?** Are calling conventions, data layouts, symbols, and runtime ABIs compatible?
4. **Which dependencies are needed?** libc, shared libraries, runtime support, drivers, and native extensions?
5. **Is the package metadata accurate?** Are OS, architecture, minimum versions, and dependency constraints declared?
6. **How was the artifact built?** Native build or cross-compiled; were the sysroot/SDK and toolchain right for the target?
7. **Was it tested on a real target?** Minimum supported OS, CPU baseline, loader, upgrades, and runtime behavior?

Package compatibility depends simultaneously on CPU architecture/ISA, OS and kernel, binary format, ABI, runtime/system libraries, and dependency metadata. Same architecture does not guarantee same ISA features; same OS does not guarantee same libc or userland; same API does not guarantee same ABI. Static linking, container images, universal binaries, and emulation address different layers, each with its own limitations.

For **program and software runtimes in general**, accurately specifying the target and verifying each compatibility layer helps select the right artifact, avoid loader/ABI errors, bundle complete dependencies, and ship software that installs, starts, and operates across all declared supported environments.
