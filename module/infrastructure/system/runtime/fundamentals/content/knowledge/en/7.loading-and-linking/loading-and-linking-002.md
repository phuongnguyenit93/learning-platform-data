# Static Linking and Dynamic Linking

## 1. Why Does a Program Need Linking?

A program is typically split into multiple parts: business logic code, shared libraries, operating system interface components, and modules developed by other teams. During a build, these parts may be compiled separately into different code units. To create a program that can be loaded and executed, the system must determine **which definition in one code unit corresponds to a call or reference in another code unit**.

The process of combining and resolving those references is called **linking**. Depending on how it is organized, library code may be placed directly into the final artifact or kept as a separate component and connected when the program is loaded/run. Two common approaches are **static linking** and **dynamic linking**.

This lesson belongs to the **Loading and Linking** chapter of **RUNTIME_FUNDAMENTALS** — studying runtime independent of any programming language. Runtime in this scope is the runtime of **programs and software in general**, not tied to a specific language. Linking concepts appear in native programs, virtual machines, system libraries, plugins, and many other execution systems.

**Key idea:** static linking typically brings the required library code into the executable artifact during the build/link phase; dynamic linking keeps libraries as separate components so the loader/dynamic linker locates and connects them when the program is loaded or when a component is requested. Both approaches affect packaging, compatibility, updates, memory, startup time, and operations differently.

## 2. Distinguishing Compilation, Linking, and Loading

These three activities often happen close together but solve three different problems:

| Activity | Primary Question | Typical Work | Output |
| --- | --- | --- | --- |
| **Compilation** | Which representation is the code converted into? | Parsing, checking, optimizing, and generating machine code or intermediate code | Object files, bytecode, machine code, or another representation |
| **Linking** | Which definition are references in code units connected to? | Finding symbols, combining objects/modules, handling relocations, and recording dependency info | Linked executable or library |
| **Loading** | How are code and data prepared in the execution environment? | Reading/mapping artifacts, setting up memory, loading dependencies, completing some link steps, and preparing the entry point | Code ready to be executed in a process/host |

A program may be compiled into multiple object files first, and then the linker combines them. At launch, the loader prepares the executable and libraries in the address space. With dynamic linking, part of reference resolution is deferred until load time or even until the first call to a symbol.

```mermaid
flowchart LR
    SRC["Source code / modules"] --> COMP["Compilation"]
    COMP --> OBJ["Object files / intermediate code"]
    OBJ --> LINK["Linking"]
    LINK --> ART["Executable / libraries"]
    ART --> LOAD["Load into execution environment"]
    LOAD --> RUN["Execution"]
    SHARED["Shared libraries"] --> LOAD
    SHARED -.->|"Can load on demand"| RUN
```

The diagram simplifies the pipeline. Some systems use virtual machines or interpreters and thus do not have traditional native object files; module and symbol resolution may still exist in equivalent forms.

## 3. What Are Symbols, References, and Relocation?

To understand linking, you need to understand three basic concepts:

- **Symbol:** a name representing an entity that other code can reference, such as a function, global variable, data item, or exported entry point.
- **Symbol reference:** a place in code that needs to call a function or access data identified by a symbol.
- **Relocation:** adjusting addresses or reference fields in code/data so they point to the right locations after parts are laid out in the executable or memory.

Hypothetical example with two code units:

```text
module-order:
    call calculate_total

module-pricing:
    define calculate_total
```

During the build, the linker must find a suitable `calculate_total` definition, verify that the symbol is exported and compatible, and record the necessary information so the call reaches the right code. If the definition does not exist or multiple conflicting definitions exist, linking may fail.

In native binaries, symbols may be represented by names, indices, symbol tables, or format-specific metadata. Some symbol information may be stripped from release builds, yet code can still execute thanks to already processed addresses and relocations.

**Linking is not merely concatenating files.** It also resolves references, checks compatibility rules, and establishes relationships between code units.

## 4. How Does Static Linking Work?

With **static linking**, the required library code is combined into the final artifact during the build/link phase. When a linker processes a static library, it may pull in only the necessary objects/modules from that library rather than copying the entire library contents. Symbols are resolved and appropriate relocations are processed to produce the output executable or library.

```text
Application objects ----+
                        |
Static library A -------+--> Static linker --> Executable containing combined code
                        |
Static library B -------+

At run time:
Executable --> Loader / OS --> Execute code
```

The resulting artifact contains linked code from the selected static libraries. It does not need to locate those same static libraries on the target machine to execute the embedded code.

### Structural Example

```text
Build inputs:
  application.o
  lib-format-static.a
  lib-compress-static.a

Link output:
  application-executable

Deployment:
  application-executable
  configuration/
  data/
```

The file extensions here merely illustrate one common convention; actual library formats and tools depend on the platform.

### Common Advantages

- **Fewer library dependencies on the target machine:** statically linked libraries do not need to exist as separate files at run time.
- **Easier single-executable packaging:** can simplify installation and deployment in constrained environments.
- **Control over library code version:** the artifact carries the exact code version selected at build time, avoiding accidentally using a different shared library version on the target machine.
- **Potential cross-module optimization:** some linkers/compilers can apply cross-unit optimizations when full code information is available.

### Costs and Limitations

- **Executables may be larger:** multiple programs embedding the same library code create multiple copies across artifacts.
- **Updating a library usually requires rebuilding/re-releasing the application:** fixes in a library do not automatically update code already embedded in old executables.
- **Does not eliminate all dependencies:** an executable still needs a compatible OS, ABI, loader, CPU, and may still dynamically link with other libraries.
- **May increase build time or create more variants:** each application/architecture may require its own artifact.
- **Code memory sharing may be less favorable:** independent executables may carry their own code copies, although operating systems still have other caching/sharing mechanisms.

Static linking is often useful when a compact deployment package with fewer separate components is needed, but responsibility for updating embedded libraries must be weighed.

## 5. How Does Dynamic Linking Work?

With **dynamic linking**, the executable retains references and information specifying which shared libraries are needed. Library code remains in separate files or modules. When the program is loaded, the **dynamic linker/loader** finds compatible libraries, maps them into the process, resolves references, and performs required relocations.

```text
Application executable -----+
                            |
Shared library A -----------+--> Dynamic linker / loader
                            |        |
Shared library B -----------+        v
                                Link symbols,
                                map code and data
                                        |
                                        v
                                Process ready
```

Depending on the system, the dynamic linker and loader may be separate logical components or integrated. Some libraries are loaded immediately at startup; others may be loaded later by an explicit request from the program.

### Structural Example

```text
Deployment:
  application-executable
  shared-libraries/
    lib-format
    lib-compress
  configuration/
  data/

At startup:
  loader finds compatible shared libraries
  dynamic linker resolves required references
  program begins execution
```

File and directory names are illustrative. Libraries may reside in system directories, application directories, or a location configured in the environment.

### Common Advantages

- **Library sharing:** multiple processes can use the same compatible library copy; operating systems can typically share read-only code pages in physical memory.
- **Smaller executable size:** the application stores only references and its own code, without embedding all shared library code.
- **Centralized library updates:** replacing a shared library can update behavior or patch bugs for multiple applications without re-embedding each code copy, provided compatibility holds.
- **Deployment flexibility:** environment-appropriate libraries can be selected or extension components loaded when needed.

### Costs and Limitations

- **Target environment dependency:** libraries must exist in searchable locations and be compatible with the executable.
- **Errors may appear at load time or first use:** missing symbols, wrong ABI, or incompatible libraries can cause startup/feature failure.
- **Complex version management:** updating a shared library can break older applications.
- **Additional loading and resolution overhead:** locating libraries, mapping, relocation, and symbol binding consume time/resources.
- **Search path risks:** if a library of the same name is loaded by mistake from an untrusted location, the program may execute unintended code.

Dynamic linking reduces duplication and supports centralized updates, but requires strict management of compatibility contracts and library provenance.

## 6. Direct Comparison of Static Linking and Dynamic Linking

| Criterion | Static Linking | Dynamic Linking |
| --- | --- | --- |
| **Primary connection timing** | Build/link | Program loading or at time of use |
| **Location of library code** | Combined into the output artifact | Kept as separate libraries/modules |
| **Library file dependency on target machine** | Not needed for statically linked parts | Requires compatible libraries when loaded |
| **Executable size** | Usually larger | Usually smaller |
| **Code sharing across processes** | May have separate code copies per executable | Can share shared library code pages |
| **Library updates** | Usually requires rebuilding/re-releasing artifacts | Can update shared libraries; compatibility must be ensured |
| **Missing library errors** | Rare for statically linked parts | May occur at load time or on-demand loading |
| **Flexibility to swap libraries** | Lower after binary creation | Higher if interface is compatible |
| **Version reproducibility** | Easy to pin library code in binary | Requires locking/controlling library versions in the environment |
| **Security maintenance** | Must release new artifact containing patched code | Can patch library centrally, but must test application impact |

The words "usually" and "can" are important: actual outcomes depend on the linker, loader, operating system, binary format, packaging, and workload.

## 7. Dynamic Linking at Load Time vs. Lazy Binding

Dynamic linking does not always resolve every symbol immediately at startup. Two common strategies exist:

### 7.1. Load-Time Binding

The dynamic linker locates libraries and resolves required symbols before transferring control to application code or before a module is used. If a required library or symbol is missing, loading may fail immediately.

**Benefit:** dependency errors appear early and linking state is established when the program begins executing its main logic.

**Cost:** startup must process more references, including code paths that may never be called during that run.

### 7.2. Lazy Binding

Some platforms allow deferring resolution of certain dynamic function calls until the first time that symbol is called. The first call may pass through an intermediate mechanism to find the function address, save the result, and subsequent calls use the resolved address.

**Benefit:** avoids the cost of resolving symbols never used during a run.

**Cost:** first use may be slower; symbol errors may surface late, after the application has already been running for a while.

Lazy binding is an implementation detail and is not supported or applied uniformly across all platforms or configurations. Some environments intentionally disable or restrict this mechanism for security and predictability reasons.

### 7.3. On-Demand Library Loading

A program can request the loader to load a module at run time, such as when a user opens an extension feature. This is typically called **dynamic loading**. The loaded module may contain symbols that need to be resolved and linked with the program.

Dynamic loading relates to dynamic linking, yet is **not completely synonymous**:

- Dynamic linking describes how references to separate libraries are connected with the program.
- Dynamic loading emphasizes the action of loading a component into the execution environment when requested.

A system may dynamically link a library at startup without on-demand plugin loading; or dynamically load a plugin when a user activates a feature.

## 8. Dynamic Linking and Memory Sharing

An important benefit of shared libraries is that multiple processes can share library code in physical memory. On systems supporting virtual memory, each process can map the same library code pages into its own address space.

```text
Process A                    Process B
Address space                Address space
  app A                        app B
  mapping lib-X ------------- mapping lib-X
         \                     /
          \                   /
           Shared lib-X code pages
                   in RAM
```

The diagram illustrates sharing **eligible code pages**; it does not mean all library data is shared. Writable data typically has per-process state unless explicitly designed to be shared. Pages may require relocation or appropriate mapping mechanisms; systems may use copy-on-write for certain regions.

Therefore, one should not conclude "dynamic linking always reduces memory" in every situation. The benefit depends on the number of processes, library size, pages actually touched, relocations, private data, and OS caching mechanisms.

## 9. ABI and Library Version Compatibility

Dynamic linking works safely only when the executable and library agree on the **Application Binary Interface (ABI)**. The ABI specifies conventions that compiled code must follow when interacting, such as:

- How arguments are passed and results are returned.
- How data is placed in registers/stack.
- Symbol naming and export rules.
- Size, alignment, and layout of data structures.
- Exception handling, function calling, or platform object management rules.

Two libraries with the same name but incompatible ABIs can still prevent a program from loading or cause runtime errors. Conversely, two different versions can remain compatible if the provider preserves the required ABI contract.

### Example of an Incompatible Change

Suppose an executable is built against the interface:

```text
calculate_fee(amount, currency) -> result
```

A new library version changes parameter-passing conventions or alters the layout of `result` without preserving compatibility. The old executable still references a symbol that may have the same name, but how the two sides interpret data no longer matches. The result may be a load failure, call crash, or corrupted data.

This is a conceptual example; a function name is not enough to determine ABI. You must rely on the actual binary contract and platform checking tools.

### How to Manage Versioning

- Use versioning for library interfaces and publish breaking changes.
- Keep ABI stable when older executables must be supported.
- Bundle or pin library versions in the deployment environment when reproducibility is needed.
- Test applications against supported library versions.
- Have an upgrade and rollback plan if a library update causes errors.

## 10. Library Search Paths and Security Risks

When an executable requires a dynamic library, the loader must find the corresponding file. Search locations may depend on metadata in the executable, the application directory, system directories, OS configuration, environment variables, or runtime policies.

If search rules are uncontrolled, a program may mistakenly load a library of the same name from a location writable by others. This is a form of **library hijacking / binary planting**: an attacker places a forged library in a prioritized path so malicious code is loaded into the process.

### Principles to Reduce Risk

1. Search for libraries only in trusted directories with controlled write permissions.
2. Restrict using relative search paths or untrusted working directories.
3. Do not pass library paths from user input into the loader without validation.
4. Verify signatures, provenance, and integrity of packages/libraries per system policy.
5. Monitor dependencies and versions to detect outdated or unsupported libraries.
6. Run applications with appropriate least privilege; if a wrong library is loaded, privilege limits reduce blast radius.

Static linking also carries supply-chain risks: malicious or outdated library code can be embedded into executables and become hard to spot without component inventory. Thus, both linking methods require provenance tracking, patching, and dependency lists.

## 11. Updating Libraries: Benefits and Responsibilities

### When Using Static Linking

If a library has a vulnerability, the development team typically needs to update source code/dependencies, rebuild the executable, test, and release a new version. Operators must deploy the new artifact to relevant environments.

The advantage is each artifact keeps the selected code version. The drawback is multiple applications may carry different old copies; without dependency scanning and rebuild processes, patches are easily missed.

### When Using Dynamic Linking

Operators can update a shared library and multiple applications will use the new version on next load or after process restart. This enables centralized patching, though a new library can change behavior or ABI and break old applications.

Never replace a library used by multiple applications without knowing the compatibility contract. Some processes that have already loaded the old library may keep the old mapping until restarted; replacing the file on disk does not necessarily change code already in memory.

### Responsibility Matrix

| Task | Static Linking | Dynamic Linking |
| --- | --- | --- |
| Track library versions | Build team must record embedded versions | Build and ops teams must track deployed versions |
| Apply patches | Usually rebuild and re-release executable | Update shared library, verify compatibility, and plan restarts if needed |
| Testing | Test new artifact against target environment | Test applications against each supported library version |
| Rollback | Redeploy previous executable | Restore compatible library and check which versions running processes have loaded |

## 12. Can Static and Dynamic Linking Be Combined in the Same Program?

**Yes.** An executable can statically link a data-formatting library, dynamically link with system libraries, and load optional plugins when a user activates a feature.

```mermaid
flowchart TD
    APP["Application executable"]
    ST["Statically linked library code"]
    DY["Dynamically linked shared libraries"]
    PL["On-demand loaded plugins"]
    OS["Operating system services"]
    APP --> ST
    APP --> DY
    APP --> OS
    APP -.->|"When feature enabled"| PL
```

When analyzing a product, build a **per-component dependency map** rather than applying a single "static" or "dynamic" label to the whole application.

Example:

| Component | Connection Method | Timing |
| --- | --- | --- |
| Small data parser | Static link | Build |
| System libraries | Dynamic link | Program load |
| Report export plugin | Dynamic loading | When user invokes feature |
| Remote database | Service connection, not code linking | At initialization or when access is needed |

Clear distinction avoids calling a network service a "dynamically linked library" or treating every late-loaded module as a shared library using the exact same mechanism.

## 13. Practical Scenario: Why Does an Application Work on the Build Machine but Fail on the Target Machine?

An executable builds successfully in the build environment. On the developer machine, the application runs normally; when deployed to a clean machine, the loader reports library `lib-format` cannot be found.

Analysis:

1. Application code compiled and the linker produced the executable.
2. The executable has a reference to `lib-format` as a dynamic dependency.
3. The developer machine already had that library, so the loader found it and the application ran.
4. The target machine lacks the library or search paths do not include where it resides.
5. The error occurs at the **load/dynamic linking stage**, before the corresponding business logic executes.

Possible fixes include:

- Installing the right shared library version on the target machine.
- Packaging the library with the application and configuring safe load paths.
- Switching the appropriate dependency to static linking and rebuilding.
- Using a deployment package with explicit runtime/library controls.

Do not simply copy an arbitrary file with the same name into a system directory. Verify provenance, version, ABI, architecture, and access permissions.

## 14. Diagnosing Errors by Phase

| Symptom | Potentially Involved Phase | Questions to Check |
| --- | --- | --- |
| Linker reports missing symbol | Build/link | Does a library define the symbol? Were the right version/architecture selected? |
| Linker reports duplicate definitions | Build/link | Are multiple objects/libraries exporting the symbol? Which precedence rules apply? |
| Executable cannot find shared library | Load | Is the library installed/packaged? Which paths is the loader searching? |
| Library exists but cannot be loaded | Load | Wrong architecture, ABI, format, transitive dependency, or permissions? |
| Symbol not found at startup | Dynamic linking | Is the symbol exported? Is the library version compatible? |
| Error appears only when invoking a rarely used feature | Lazy binding or dynamic loading | When is the symbol/plugin resolved? Is a module missing? |
| Program runs but behaves wrongly after library update | Runtime/ABI | Were there incompatible ABI, behavioral, or data changes? |
| Application loads an unintended library | Loader/security | Are search paths, directory permissions, and library provenance trustworthy? |

**Do not infer the phase solely from a generic "library error" message.** Determine whether the error occurred during build, while the loader prepared the process, during symbol binding, or inside an actual function call.

## 15. Choosing a Linking Approach Based on Operational Requirements

There is no single best choice for every program. Useful questions:

1. **Are target machines centrally managed?** If yes, installing and updating shared libraries may be convenient; if environments are heterogeneous, bundling or static linking may reduce setup requirements.
2. **Do multiple processes need to share the library?** Shared libraries can reduce code duplication and support centralized updates.
3. **What are the security patching frequency and release responsibilities?** Static linking usually requires rebuilds; dynamic linking requires controlling compatibility and versions on target machines.
4. **Is loading plugins or optional features required?** Dynamic loading helps extend after startup, but requires verifying provenance and module contracts.
5. **What are the startup targets?** Loading and binding many libraries can increase startup time; lazy binding shifts cost to first call.
6. **How reproducible must artifacts be?** Pin versions, record metadata, and test exact libraries used.
7. **What does the platform support?** Binary formats, loaders, ABIs, security policies, and build tools may limit options.

### Contextual Guidance

| Context | Commonly Considered Direction | What to Verify |
| --- | --- | --- |
| Small tool deployed across many non-uniformly managed machines | Statically link suitable libraries | Size, licenses, remaining OS dependencies, and security updates |
| Multiple applications on a platform with managed standard runtime/libraries | Dynamic linking | ABI compatibility, versions, and shared update process |
| Application with optional plugins | Dynamic loading for plugins | Signatures/trust provenance, module API, late load errors |
| Embedded device with limited memory and fixed configuration | Static linking may fit | Binary size, patching capability, and firmware regeneration |
| Server service with immutable deployment images | Can bundle shared libraries in image | Image is updated and re-released when libraries have patches |

This is guidance for asking the right questions, not a formula replacing measurement or specific platform requirements.

## 16. Linking Dependency Verification Checklist

- [ ] List the modules/objects and libraries the application uses.
- [ ] Classify each dependency: static link, dynamic link, dynamic loading, or external service.
- [ ] Record the version, architecture, ABI, and supply source of each library.
- [ ] Identify whether required symbols resolve at build, load, or first call.
- [ ] Verify library search paths and write permissions on those directories.
- [ ] Test running on a clean environment matching the target machine.
- [ ] Test rarely used features that load modules on demand.
- [ ] Verify library updates do not break deployed applications.
- [ ] Maintain a rebuild or shared library update workflow when patches arrive.
- [ ] Inventory components to detect outdated or unknown-provenance code/libraries.

This checklist applies to build and operations workflows. Additional checks can be added for specific binary formats, linker/loader tools, or target operating system policies.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Linking is just another part of compilation so it needs no separate attention." | Linking resolves references between code units and can fail even when each unit compiles cleanly. |
| "Static linking means no loader is needed." | The executable still must be loaded into the execution environment; only statically linked libraries do not need to be found as separate files. |
| "Dynamic linking always completes entirely at build time." | Build records metadata/dependencies; the loader/dynamic linker still must find libraries and resolve references at load time or later. |
| "With a shared library, all processes share all of its data." | Primarily eligible code pages can be shared; writable data usually has per-process state. |
| "Static linking guarantees an executable runs on every OS and CPU." | Still depends on architecture, executable format, ABI, and system interfaces. |
| "Replacing a shared library automatically makes every application safe." | The new version must be compatible; running processes may still hold the previously loaded version. |
| "Dynamic loading and dynamic linking are the same operation." | One concept emphasizes how libraries are connected; the other emphasizes loading components at run time. |
| "Missing-symbol errors can only appear at startup." | With lazy binding or late-loaded modules, errors may only surface when the feature is called. |
| "Static linking has no supply-chain security risks." | Outdated or malicious library code can still be embedded into binaries. |

## 18. Self-Check

**Question 1.** Two object files compiled cleanly, yet the linker reports the reference to `calculate_total` is unresolved. Which activity does the error belong to, and what should be checked?

**Question 2.** An executable statically links a data-processing library, yet the target machine still reports a wrong architecture error. Why does static linking not solve this?

**Question 3.** A program uses a shared library. Machine A runs it; machine B fails because the library is missing. Which component is responsible for finding and loading the library at launch?

**Question 4.** An application starts successfully, then fails the first time a user opens the report export feature. Which mechanisms can cause a dependency to be discovered only then?

**Question 5.** Two processes use the same shared library. Can we say every memory region of the library is shared between both processes?

**Question 6.** The operations team updates a shared library on a server. Why must applications depending on that library be tested?

**Question 7.** An application statically links library A and dynamically links library B. Can the entire application be classified as "static-only"?

### Answer Hints

1. This is a **build/link linking error**. Verify whether a module defines the symbol, whether the symbol is exported, whether the right library was passed to the link command, and whether versions/architectures match.
2. Static linking combines library code, but does not convert instructions of one architecture into another; the executable still requires a compatible CPU and OS.
3. The platform's **loader/dynamic linker** searches for and prepares shared libraries based on metadata and search policies.
4. **Lazy binding**, **dynamic loading**, or on-demand plugin loading can defer finding libraries/symbols until first use.
5. **No.** Eligible code pages can be shared; writable data regions and process state are generally separate.
6. The new version may change ABI, symbols, or behavior; old applications may become incompatible despite sharing the same library name.
7. **No.** Dependencies must be described individually; the application combines both static and dynamic linking.

## 19. Takeaways

When tracking an artifact's lifecycle, clearly separate:

- **Compilation** creates code representations from source code or other inputs.
- **Linking** connects references to definitions and processes related addresses.
- **Loading** brings code/libraries into the execution environment and completes the steps needed for code to be called.

**Static linking** puts selected library code into the artifact during build/link. **Dynamic linking** keeps libraries as separate components and resolves connections at load time or on demand. Each approach brings trade-offs in size, memory sharing, startup time, compatibility, updates, and security; a program can combine both.

For **the runtime of programs and software in general**, understanding linking explains why a built binary can still lack a library at launch, why a shared library update can affect many applications, and why dependency errors sometimes surface only when a feature is invoked. This is the foundation for analyzing code loading, module initialization, and execution across many kinds of software.
