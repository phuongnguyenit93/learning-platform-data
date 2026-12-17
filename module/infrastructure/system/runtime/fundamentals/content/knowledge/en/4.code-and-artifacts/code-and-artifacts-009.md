# Self-Contained Artifacts vs. Artifacts Requiring External Runtime Services

## 1. In What Form Is a Program Delivered?

Two development teams build the same data-processing program. The first team delivers an executable file that launches on a matching target machine without separately installing a virtual machine or interpreter. The second team delivers intermediate-code files, requiring the target machine to already have a compatible execution environment. Both deliver valid **software artifacts**, yet the responsibility for supplying code, libraries, and needed services sits in different places.

In the **Code and Artifacts** chapter of the **RUNTIME_FUNDAMENTALS** module, this lesson distinguishes **self-contained code artifacts** from **artifacts requiring external runtime services**. The module studies runtime **independently of programming language**: runtime here means the environment, mechanisms, and services helping **a program/software in general** operate, without assuming the runtime of any specific language, framework, or product.

Three guiding questions are:

1. **What does the artifact carry with it?** Source code, intermediate code, machine code, libraries, execution engine, or data?
2. **At deployment, what still must come from outside?** Interpreter, virtual machine, loader, shared libraries, OS services, or platform services?
3. **Who is responsible for supplying and updating the missing pieces?** Development team, operators, deployment image, hosting platform, or operating system?

**Foundational conclusion:** "Self-contained" is always **self-contained up to a stated boundary**; it never means the artifact operates completely independently of hardware, operating system, permissions, data, or all external services.

## 2. Definitions: Artifact, Self-Contained Code, and External Runtime

### 2.1. What Is a Software Artifact?

An **artifact** is a storable, distributable, testable, or deployable output of software development. Depending on the system, it may be:

- An executable containing machine code plus metadata.
- One or more shared library files.
- Intermediate code / bytecode and accompanying resources.
- A package containing executables, libraries, configuration, and data.
- A system/container image containing multiple software layers.
- A set of source files read and executed by a target environment.

"Artifact" **does not equate to a single file** and **does not have to contain machine code**. A deployment unit can be a set of files or a multi-layered image. When comparing, define the exact boundary: *one file*, *one application bundle*, or *the entire delivered image*.

### 2.2. What Is a Self-Contained Code Artifact?

Within this lesson's scope, a **self-contained code artifact** is an artifact containing enough of the program's core executable code and execution components committed by the packaging scheme so the program does not require **a separate application execution engine** preinstalled outside that artifact's boundary.

Examples: a native binary containing compiled machine code and many statically linked libraries; or an application bundle carrying the needed execution engine/runtime environment. Both achieve "self-containment" via **different mechanisms**.

Do not assume all application libraries or services always live inside. A self-contained native machine-code binary may still require a **dynamic linker**, shared libraries, or system interfaces; a bundle carrying its runtime may still call network services, databases, or hardware.

### 2.3. What Is an Artifact Requiring External Runtime Services?

An **artifact depending on an external runtime** requires a component lying **outside the artifact's boundary** to provide loading, verification, compilation, or code execution, or to supply services not bundled inside.

Examples:

- A bytecode package needing a compatible virtual machine preinstalled on the target machine.
- Source code / scripts needing an interpreter outside the package.
- A WebAssembly module needing a host runtime compatible with interfaces the module uses.
- Browser code executed by the engine and APIs provided by the browser.
- A native binary needing shared libraries on the target machine or compatible OS service versions.

These dependency forms **are not identical**. "Having an external runtime" may refer to a **code execution engine**, **shared runtime libraries**, or **platform services**. In practice, name the exact dependency clearly.

## 3. Three Classification Axes Not to Merge Into One

| Axis | Typical Possibilities | Practical Question |
| --- | --- | --- |
| **Code representation** | Source code, intermediate code / bytecode, native machine code | Does the CPU run application code directly, or are an interpreter/VM involved? |
| **Location of runtime components** | Bundled inside package, integrated into executable, installed outside package, platform-provided | Who supplies the needed engine/libraries? |
| **How dependencies link and load** | Static linking, dynamic linking, on-demand plugin loading, remote service calls | Are components combined at build, load, or runtime? |

A **native** artifact is not necessarily **self-contained for all dependencies**; it may dynamically link many libraries. A **bytecode** artifact does not necessarily **require users to install a separate runtime**; developers can bundle bytecode alongside a matching virtual machine. A **statically linked** executable can still call operating system services.

That is why one cannot classify accurately from filename extensions, language names, or "it's already compiled."

### Example Deployment Configurations

| Illustrative Configuration | Inside Examined Artifact | Still Needed Outside Artifact | Assessment of Self-Containment |
| --- | --- | --- | --- |
| **Native, mostly statically linked libraries** | Program machine code, linked library code | Compatible OS/ABI, system services and resources | Relatively self-contained for code and linked libraries |
| **Native, dynamically linked** | Machine code, library reference info | Loader, right-version/ABI shared libraries, OS | Has machine code yet depends on external libraries |
| **Bytecode package needing preinstalled runtime** | Bytecode, metadata, resources | Compatible VM or execution environment | Depends on external runtime engine |
| **Application bundle including runtime** | Bytecode or code, runtime engine and related libraries | Suitable target OS/system, external services if any | Self-contained within application-bundle boundary |
| **Script deployed into host environment** | Code/script and resources | Host interpreter/engine and APIs | Depends on external host runtime |
| **Container image with app and runtime** | Filesystem layers holding app, runtime, libraries | Container runtime, host OS kernel, matching architecture/infra | Self-contained inside image, not self-contained for entire system |

Rows represent **possible models**, rather than asserting every ecosystem has identical packaging structure or capabilities.

## 4. Diagram: How Packaging Boundaries Shift Dependencies

```mermaid
flowchart LR
  subgraph A["A — Self-contained code app bundle"]
    A1["Machine code / app code"]
    A2["Bundled libraries or runtime"]
    A1 --> A2
  end
  subgraph B["B — Package depending on external runtime"]
    B1["Source code / bytecode / module"]
  end
  subgraph E["Environment supplied outside the package"]
    R["Virtual machine / interpreter / runtime libraries"]
    OS["Operating system, system services"]
    HW["Hardware / CPU"]
    R --> OS --> HW
  end
  A2 --> OS
  B1 --> R
```

In branch A, part of the work branch B delegates to the target environment has been **integrated into the artifact**. Yet both branches must still operate on a compatible environment. The diagram focuses solely on execution components; real applications may still need network, data, configuration, certificates, devices, or remote services.

**Terminology note:** in branch A, "bundled runtime" may mean an execution engine, support libraries, or both. For a native executable, a separate virtual machine need not exist; the CPU can execute application machine code directly.

## 5. Runtime Bundling Differs From Static Linking

Two approaches often treated as identical:

**Static linking** combines code from libraries into the output file during a build/link stage. This can reduce the need to load corresponding shared libraries on target machines. However, there may still be other dynamically linked libraries, external resources, plugins, or OS dependencies.

**Runtime bundling** places the execution engine and/or support libraries into the **same distribution package** as the application. The runtime may exist as library files, helper executables, or separate components in the package, and still be loaded dynamically when the application starts.

| Aspect | Static Linking | Runtime Bundling |
| --- | --- | --- |
| Primary unit | Output binary file with merged library code | Distribution package potentially spanning multiple files |
| Time of combination | Usually at build/link | Usually at build/package |
| Reduced external dependencies | Statically linked libraries | Engine and runtime libraries bundled in package |
| Needs an OS? | Yes, for apps running on an OS | Yes, for apps running on an OS |
| Still allows dynamic loading? | Possibly | Possibly |
| Guarantees portability on its own? | No | No |

A single product can simultaneously **statically link some libraries**, **bundle a virtual machine**, and **dynamically load a plugin**. These three are not contradictory.

### Runtime Dependencies Differ From Business Dependencies

Suppose an application needs a virtual machine to run bytecode, an encryption library to process data, and a database server for storage.

- **Virtual machine** is a component in the **code-execution** chain.
- **Encryption library** is a code/library dependency; it may be bundled or provided externally.
- **Database server** is a **remote application service**, not an engine directly executing bytecode.

In deployment assessments, all three matter; calling all of them "runtime" destroys accurate diagnostics.

## 6. From Build to Runtime: Which Components Are Required at Each Step?

```mermaid
flowchart TD
  SRC["Source code and dependency definitions"] --> BUILD["Compile / build"]
  BUILD --> PACK["Package artifact"]
  PACK --> DIST["Distribute to target environment"]
  DIST --> CHECK{"Sufficient and compatible components?"}
  CHECK -->|"No"| FAIL["Cannot start or load component"]
  CHECK -->|"Yes"| LOAD["Load code / initialize runtime"]
  LOAD --> RUN["Execute program"]
  RUN --> DYN{"Need on-demand components?"}
  DYN -->|"Yes"| DL["Load plugin / locate service or library"]
  DL --> RUN
  DYN -->|"No"| RUN
```

**A successful build does not imply a successful run.** Build-time checks verify only conditions known in the build environment. At deployment, issues may surface:

1. **Wrong OS or CPU architecture**: native binary built for another format/architecture.
2. **Wrong ABI or dynamic library**: incompatible symbol names/order/versions, calling conventions, or library interfaces.
3. **Missing virtual machine or interpreter**: bytecode/script artifact relies on an engine absent from the target machine.
4. **Runtime version mismatch**: bytecode or API calls require features missing in the present runtime.
5. **Missing permissions/resources**: system denies reading files, spawning processes, or mapping memory.
6. **Late-loaded dependencies**: application starts cleanly, yet crashes only when an optional feature is invoked.

A package deemed "self-contained" can still encounter errors 1, 5, or 6; if any component loads dynamically from elsewhere, errors 2–4 can also occur. Good technical documentation should state **which components are self-contained**.

## 7. What Components Do Machine Code and Intermediate Code Need to Execute?

### 7.1. Artifacts Containing Machine Code

For a native program, at least part of the application code has been translated into **machine instructions** tailored to a specific CPU architecture. At runtime, the system loads the executable, sets up the address space, resolves remaining dependencies, and transfers control to the program entry point.

Factors that may be required:

- CPU with an instruction set compatible with the generated code.
- Compatible binary format, loader, and OS/ABI interfaces.
- Dynamically linked libraries not contained in the artifact.
- System resources such as memory, I/O permissions, paths, and configuration.

This **does not demand** an independent language virtual machine if the program runs native code directly. Yet it still requires platform services the program invokes.

### 7.2. Artifacts Containing Intermediate Code or Bytecode

Bytecode is typically defined for an **abstract machine**. A compatible virtual machine, interpreter, or JIT must load, verify, and execute/compile that intermediate code.

```text
Bytecode artifact
      |
      v
Compatible VM / engine
      |         \
      |          +--> Can JIT-compile to machine code
      v
Program behavior on real platform
```

Bytecode artifacts can be **smaller** when target machines already hold a shared engine, at the cost of ensuring the engine exists and has the right version. If the engine is bundled right inside the app, the package becomes more self-contained yet **larger**, and publishers usually have to update that bundled engine themselves when fixes arrive.

Bytecode also **is not automatically portable to every machine**: it only runs where an environment understands its format and required APIs. Instructions manipulating network, files, or device interfaces also depend on permissions and capabilities granted by the host.

### 7.3. Source/Scripts and Host-Environment Runtime

For directly distributed scripts or source code, the target environment needs a tool to parse and execute code at runtime. That tool may interpret directly, emit internal bytecode, or partially JIT; details depend on the system.

Code running in a browser is a clear example of a **host-provided runtime**: developers distribute application code, while the browser supplies the execution engine and host APIs. This packaging style shares the engine across many apps yet requires compatibility with user environments.

### 7.4. How Can Code Run Across Multiple Platforms?

There are at least two strategies:

- **Produce multiple native builds**: build separately for each target OS/CPU/ABI pair, optionally bundling needed libraries.
- **Distribute an intermediate representation**: use a common format and require each platform to supply a matching VM/engine.

Both carry a **compatibility contract**. Code portability depends not only on format, but also on APIs, data, permissions, and the actual environment.

## 8. How "Self-Contained"? Establish Boundaries Before Evaluating

Consider an application delivered as `AppBundle/`:

```text
AppBundle/
  app-executable
  runtime/
    engine
    support-libraries/
  resources/
    config.defaults
```

This is an **illustrative directory tree** for a bundle self-containing a runtime engine, not a mandatory structure for any technology. Looking solely at `app-executable`, the engine still sits **outside the file**; looking at **all of `AppBundle/`**, the engine sits **inside the bundle**. The same product yields different "self-contained" verdicts because the **unit of comparison differs**.

Another model:

```text
ApplicationPackage/
  app.bytecode
  resources/
    config.defaults

TargetEnvironment/
  compatible-runtime-engine
  system-libraries
  operating-system
```

Here, deployment policy relies on an **external runtime**. If the runtime is not installed, the app may fail to launch; if multiple apps share that runtime, operators can manage updates centrally.

To describe an artifact clearly, document **at minimum**: artifact unit, code representation, required runtime, minimum/compatible version, supported architectures/OSes, and list of dependencies loaded outside the package.

## 9. Is a Container Image a Completely Self-Contained Artifact?

A container image can package the application, interpreter/VM, and user-space libraries, reducing differences across deployment environments. Within the **image filesystem** boundary, many dependencies that previously had to be installed separately on machines are brought inside the package.

Yet typical containers:

- **Use the host's OS kernel**; they do not contain an independent dedicated kernel like each full virtual machine.
- Require a **container runtime**, configuration, permissions, and suitable features on the host.
- Still depend on **CPU architecture**, kernel interfaces, drivers, networking, storage, and allocated container resources.
- May call databases, queues, or network services outside the image.

Hence, the accurate statement is: **"An image can self-contain most user-space libraries and runtime engines needed by the app"**, rather than "an image carries the entire execution environment with zero host dependence."

For example, an image holding an app and interpreter that invokes a system call unsupported by the host kernel can still fail. Similarly, an image built for one CPU architecture cannot be assumed to run on a different-architecture host without a suitable compatibility layer.

## 10. Trade-Offs Between Self-Contained Artifacts and External Runtime Dependencies

| Criterion | Package Carrying More Execution Components | Package Using External Runtime |
| --- | --- | --- |
| **Environment preparation** | Reduces preinstalled engine/library requirements | Needs installing, configuring, or selecting matching environment |
| **Package size** | Usually larger when carrying engine/libraries | Can be smaller when environment provides shared components |
| **Version control** | Developers easily pin versions inside package | Versions managed by environment/operations team |
| **Security patches** | Bundled runtime copies must be updated/re-released | Shared runtime can be patched centrally, requiring compatibility tests |
| **Code and memory sharing** | May duplicate libraries across multiple packages | Enables sharing libraries, caches, or engines depending on platform |
| **Target compatibility** | Still requires checking OS, CPU, ABI, permissions, APIs | Must additionally check external runtime version and capabilities |
| **Offline deployment** | Easier to self-manage if all needed dependencies are packaged | Must ensure external runtime/dependencies are staged offline |
| **Mass fixes or upgrades** | May require updating many artifacts | Can update one shared component, risking impact across many apps |
| **Fault diagnosis** | Easy to isolate bundled version; host-interaction errors still possible | Must inspect runtime state and version where it runs |

These tendencies are **not absolute rules**. A multi-layer shared image can save storage compared to separate self-contained bundles; a centrally installed runtime can become version-locked by an app, complicating management. Evaluate using actual packaging and operational practices.

### Version Control Comes With Update Responsibility

When shipping a package bundling a runtime, the release team controls **exactly which version** runs. That aids reproducibility, yet does not absolve responsibility for tracking patches of bundled libraries/runtimes.

When runtime dependencies are platform-managed, many apps can receive bug fixes through one shared process. However, upgrades can alter APIs, behavior, or ABIs, necessitating **compatibility policies and testing**.

## 11. At What Point Are Dependencies Resolved?

Saying "needs an external runtime" is helpful only when knowing **when a missing piece will surface**.

| Moment | What May Happen | Typical Failure Mode |
| --- | --- | --- |
| **Build/link** | Linker resolves symbol definitions, merges code, or records dependency info | Missing library in build environment, unresolvable symbol |
| **Install/deploy** | Installer checks or provides dependent runtime | No supported version, missing install permissions |
| **Load/startup** | Loader locates shared libraries, engine locates modules or verifies bytecode format | Missing file, wrong architecture, wrong ABI, incompatible version |
| **Execution** | New feature requests loading a plugin or calling an unused API | Missing library/host API at time of use, plugin fails to load |

An application may **start cleanly yet still not have checked every dependency**. Software often loads modules on demand; some systems defer symbol resolution or resource loading until actual use. Hence a smoke test that merely opens the app is insufficient to certify full deployment readiness.

### Two Commonly Confused Scenarios

**Scenario A — Dynamically linked native build fails on a new machine.** The executable already holds machine code, yet the loader reports a missing shared library or fails to find a matching ABI version. The cause is an **external dependency**, not uncompiled source code.

**Scenario B — Bytecode package runs in staging, fails in production.** Production has a virtual machine, yet its version is too old or lacks required APIs. Saying "runtime is installed" is not enough: verify **exact runtime, exact version, and exact features**.

## 12. End-to-End Example: A Data-Conversion Program

Suppose a program reads a file, normalizes records, and outputs results. Business logic is identical, yet there are three delivery options:

**Option A: A native executable, statically linking most library code.**

```text
Delivery A:
  converter-native

Target needs:
  Compatible OS + CPU architecture + ABI
  file and resource permissions
```

The machine does not need a separate language virtual machine just to execute application code. However, the binary still needs the kernel and OS interfaces, plus any dynamic dependencies not statically linked.

**Option B: Intermediate-code package requiring an existing runtime.**

```text
Delivery B:
  converter.bytecode
  rules.dat

Target needs:
  compatible runtime-engine
  OS/host + file permissions
```

The package can be small; the execution engine is managed separately. Target machines lacking the runtime or having an incompatible version cannot process the code as expected.

**Option C: Package containing intermediate code and runtime.**

```text
Delivery C:
  converter.bytecode
  runtime-engine/
  rules.dat

Target needs:
  OS/host and architecture compatible with bundled runtime
  file permissions
```

Users do not have to install an app runtime separately, yet the publisher must update the bundled runtime when fixes or compatibility requirements change.

| Operational Requirement | A | B | C |
| --- | --- | --- | --- |
| Avoid installing separate VM/interpreter | Usually fits | Must prepare engine | Fits since engine is bundled |
| Patch runtime centrally on target machines | Does not apply same way to native code; still depends on shared libs | Advantageous if platform manages engine | Must have mechanism to update engine per package/image |
| Pin exact application engine version | No separate engine required | Depends on environment policy | Easily pinned when packaging |
| Deploy across multiple CPU architectures | Needs binary matching each architecture or compatibility layer | Needs engine supporting targets with compatible bytecode/APIs | Must bundle engine matching each target |

No single option is **best for every situation**. What matters is a clear deployment contract and tests operating accurately on the target environment.

## 13. Example Dependency Declaration Config

Simple handover docs should clearly state what the artifact provides and what the target needs. The following pseudocode illustrates **conceptual metadata** only, not a concrete packaging standard:

```yaml
artifact:
  name: converter
  codeFormat: intermediate-code
  includesRuntimeEngine: false

executionRequirements:
  engine:
    interface: compatible-vm
    minimumVersion: "3.0"
  host:
    osFamilies: ["supported-os-a", "supported-os-b"]
  permissions:
    - read-input-file
    - write-output-directory
```

The example indicates bytecode **without a bundled engine**. If changed to `includesRuntimeEngine: true`, docs must state **engine version, supported architectures, and update mechanism**. Flipping a metadata flag without bundling the actual engine does not make the package self-contained.

For native executables, metadata can specify OS, architecture, ABI, and required shared libraries; once a library is statically linked, it should not be listed as a separately loaded dependency on the target machine.

## 14. Verifying an Artifact in the Target Environment

To verify a product truly meets its claimed self-containment level, testing should pass through **four layers**:

1. **Artifact inventory**: are the announced executable/bytecode, libraries, engine, config, and resources actually present?
2. **Code-loading dependency check**: which shared libraries does the binary need? Which engine, APIs, or bytecode version does the module require? Could anything be missing at runtime?
3. **Target compatibility check**: do OS, CPU architecture, ABI, system permissions, and OS/host features satisfy requirements?
4. **Business-flow verification**: startup, core workflows, optional features, on-demand plugin loads, and resource-error handling.

Sample acceptance checklist:

| Check | Passing Condition |
| --- | --- |
| Run artifact on clean supported environment | Does not secretly demand installing an engine promised to be bundled |
| List external runtime dependencies | Names, versions, APIs/ABIs, and owning supplier are explicit |
| Run on declared architecture/OS | Starts and executes business logic properly |
| Intentionally omit external runtime | Clear error message with remediation guidance |
| Invoke lazy-loaded features | No undeclared dependencies surface |
| Test runtime and library updates | Clear process for rolling out patches and testing compatibility |

During verification, use a clean or reproducibly isolated environment. Testing on a developer machine packed with runtimes and libraries can let a supposedly self-contained package **silently rely on unbundled external dependencies**.

### Root-Cause Diagnosis by Question

**Cannot start:** identify artifact format; inspect architecture/OS, loader, runtime engine, and shared libraries.

**Starts yet one feature fails:** inspect lazy-loaded modules/plugins, host APIs, resource permissions, or services invoked during execution.

**Fails only on some machines:** compare runtime versions, ABI, libraries, security policies, CPU features, and target configuration.

**Mass failures after an update:** determine whether runtime is centrally updated or separately bundled; compare interface changes and distribution policies.

## 15. Portability and Reproducibility Do Not Come From "Self-Contained" Alone

An artifact bundling lots of code **does not necessarily have high portability**. A heavily bundled native binary can still run only on one CPU architecture and OS. Conversely, a small bytecode package can run on many systems if each provides a compatible engine.

**Portability** is the ability to run across multiple compatible target environments. **Reproducibility** is the ability to produce or operate consistent results under controlled conditions. **Self-containment** only states which components are integrated within the artifact's boundary.

| Property | Verification Question |
| --- | --- |
| **Self-contained** | Which execution engine/code libraries does the package contain, and what stays external? |
| **Portable** | Across which CPUs, OSes, ABIs, engines, and host APIs can it operate? |
| **Reproducible build** | Are inputs, tools, versions, and build steps pinned to produce verifiable outputs? |
| **Reproducible deployment** | Are package, environment, config, and data specified well enough for repeatable behavior? |
| **Maintainable** | When the runtime/library has a bug or vulnerability, who updates and rolls out the fix? |

For instance, bundling a fixed-version engine reduces variance across machines, yet does not solve differences in system time, access permissions, architecture, data, or network services. Meanwhile, if that bundle is never updated, version stability comes with maintenance risk.

## 16. How to Choose an Appropriate Packaging Approach

Decide through the following steps:

1. **Identify the consumer environment**: personal computers, embedded devices, servers, containers, centrally managed platforms, or third-party-controlled browsers/hosts.
2. **Define the handover boundary**: single file, app folder, image, or a system with multiple preinstalled components.
3. **Enumerate runtime dependencies**: engine, libraries, OS/ABI, APIs, plugins, permissions, resources, and external services.
4. **Assign provisioning responsibility**: bundle with each app or require the target environment to provide and manage centrally.
5. **Evaluate trade-offs**: size, offline deployment, version sprawl, security, updatability, and multi-platform support.
6. **Test on clean and target environments**: validate the deployment contract through real execution, including lazy-loaded features.

A **reasonable case for bundling** is deploying apps across user machines where engine versions are hard to control, installation steps must stay minimal, and version pinning is desired. A **reasonable case for external runtimes** is a server fleet with operations teams managing a shared engine, running centralized compatibility tests, and patching many apps together.

The choice need not be binary: an application can **bundle its core engine**, dynamically link system libraries, load plugins on demand, and call external services.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Compiled to machine code means completely self-contained artifact." | Machine code may still need dynamic libraries, loader, OS/ABI, and external services. |
| "A self-contained artifact needs no runtime." | It may have **bundled the runtime inside the package** or integrated support code; the program still operates within the system's broader runtime environment. |
| "External runtimes are always a design flaw." | Sharing engines/libraries reduces footprint and enables centralized maintenance in suited environments. |
| "Static linking means bundling a virtual machine." | Static linking is a library-combining mechanism; bundling an engine is an independent packaging decision. |
| "Bytecode definitely requires installing a separate runtime." | Bytecode can be shipped alongside an engine in a self-contained bundle. |
| "Having a container image means zero host dependence." | Containers usually need a container runtime and use the host OS kernel. |
| "Running on the dev machine means no external dependencies." | The dev machine may already have supporting libraries, engines, or configs installed. |
| "Successful build means external runtime is compatible." | Compatibility must be verified in the deployment environment and when exercising features. |
| "Larger packages always run faster." | Package size does not directly govern CPU, I/O, or startup performance. |
| "Self-contained and cross-platform are the same." | Self-contained describes dependencies carried in the package; cross-platform describes supported target environments. |

## 18. Self-Check

**Question 1.** A native file statically linked most libraries. Moving it to another machine, the OS reports the executable format is unsupported. Why does this not contradict self-containment?

**Question 2.** A bytecode app and its execution engine ship in the same folder. Which statement is more accurate: "the app uses no runtime" or "the app bundled the runtime inside the package boundary"?

**Question 3.** A browser app distributes only application code. Which entity provides the execution engine and usable host APIs?

**Question 4.** A container image has all user-space libraries yet fails on a host because the kernel lacks a needed feature. Which limitation does this illustrate?

**Question 5.** Two apps share a centrally installed runtime. When the runtime is upgraded, what operational benefits and risks can emerge?

**Question 6.** An app runs after opening, yet clicking "Export report" triggers a missing plugin error. Which dependency-resolution timing does this relate to?

**Question 7.** A team ships a binary for OS and CPU X. To use it on OS and CPU Y, what should they verify beyond the binary having sufficient libraries?

### Suggested Answers

1. **Self-containment is relative.** The binary still needs compatible OS, executable format, loader, CPU architecture, and ABI.
2. **Bundled the runtime inside the package boundary.** The program still uses an engine to execute bytecode.
3. **The browser or host environment** provides the engine and available APIs, subject to version, permissions, and policies.
4. **Containers do not carry the entire host OS kernel.** Artifacts self-containing user-space libraries still depend on external kernel capabilities.
5. **Centralized patching/optimization** for multiple apps is gained, yet there is risk of **compatibility regressions**, causing widespread impact without testing.
6. **On-demand code loading / dependency resolution while the program is running**.
7. Check **architecture/instruction set**, executable format, **OS/ABI**, loader, permissions, and required platform APIs/services; a separate binary for Y may have to be built.

## 19. Takeaways

To evaluate a software artifact, do not merely ask "is it compiled?" Identify step by step: **what form is the code in**, **where are the runtime and libraries**, **what is the artifact boundary**, and **what must the target environment provide**.

**Self-contained code artifacts** shift part of the responsibility for providing code/engine/libraries into the deployment package. **Artifacts relying on external runtimes** share or delegate part of that responsibility to the execution environment. Both must still satisfy contracts regarding hardware, operating system, access permissions, and related services.

For **RUNTIME_FUNDAMENTALS**, accurately understanding this division explains why some programs need only a suitable binary, why others require preinstalling an engine, why bundles carrying an engine still depend on the OS, and why an artifact running cleanly on one machine can fail on another. These principles apply to **the runtime of programs and software in general**, unbound to any specific programming language.
