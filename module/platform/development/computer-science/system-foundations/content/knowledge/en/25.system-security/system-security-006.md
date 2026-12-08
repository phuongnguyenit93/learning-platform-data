# DEP, NX, ASLR, Canaries, and the Limits of Each Mitigation

Memory bugs such as buffer overflow, use-after-free, and out-of-bounds writes can corrupt program data or control flow. Such a bug does not automatically become an exploitable vulnerability: an attacker still has to turn the corrupted memory state into advantageous behavior. Mechanisms like **DEP/NX**, **ASLR**, and **stack canaries** make that harder by restricting where the CPU may execute code, making addresses harder to predict, and detecting certain stack overwrites.

Each mechanism protects a different part of the system. DEP/NX controls page execution permissions; ASLR varies memory region locations; canaries detect certain overwrites that go past local variables toward control data on the stack. They complement one another, yet do not fix memory management bugs in the program and do not guarantee an application is immune to exploitation.

Within the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects system security with virtual addressing, page tables, page permissions, the CPU, compilers, and the ELF format. We will examine how each mechanism works, how to inspect a binary on Linux, common limitations, and how to combine multiple layers of defense.

## 1. From Memory Bugs to Exploitability

A program can suffer several forms of memory management bugs:

- **Buffer overflow:** writing more data than a buffer's size.
- **Out-of-bounds access:** reading or writing outside the bounds of an array/object.
- **Use-after-free:** continuing to use memory after it has been freed.
- **Double free:** freeing the same memory region multiple times.
- **Uninitialized memory:** using data that has not been initialized.
- **Format-string misuse:** passing untrusted data as a format string.

Consequences can include crashes, data leaks, corrupted application state, or altered control flow. Exploitability depends on many conditions: bug location, process privileges, memory layout, controllable inputs, library versions, and active protection mechanisms.

The mitigations covered in this lesson primarily reduce the likelihood of turning a memory bug into code execution or control-flow hijacking:

| Mechanism | Protected Target | Core Idea |
|---|---|---|
| DEP/NX | Memory pages and execution flow | Prevent CPU from executing instructions from pages marked non-executable |
| ASLR | Address space layout | Randomize memory region positions to make addresses hard to guess |
| Stack canary | Certain stack frames | Detect certain stack overwrites before a function returns |

No mechanism replaces bounds checking, object lifetime management, input validation, or secure API design.

## 2. DEP and NX: Preventing Code Execution on Data Pages

**DEP (Data Execution Prevention)** is the common name for the policy that blocks code execution from memory regions treated as data. **NX (No-eXecute)** is the hardware/architectural attribute marking a memory page as ineligible for instruction fetch and execution. On some architectures or documentation, similar features are named XD (Execute Disable), XN, or UXN/PXN.

A process typically has multiple memory regions with different purposes:

- Program code regions (text/code) need read and execute permissions.
- Data, heap, and stack regions normally need read/write permissions without needing execute.
- Read-only regions such as constants may need only read permission.

When NX is supported and enabled, page tables can mark stack or heap pages as non-executable. If the CPU attempts to fetch instructions from such a page, the MMU raises a protection fault and the kernel handles it as an access violation.

### Memory Page Permissions

A memory page is typically described by permissions such as:

| Permission | Meaning |
|---|---|
| Read (R) | Allows reading data |
| Write (W) | Allows writing data |
| Execute (X) | Allows CPU to fetch instructions from the page for execution |

Examples of intended policies:

| Memory Region | Typical Permissions |
|---|---|
| Code/text | R-X |
| Constants/rodata | R-- |
| Heap | RW- |
| Stack | RW- |
| Data buffers | RW- |

Actual permissions also depend on architecture, kernel, loader, and program. Some pages may be mapped differently during initialization or execution.

### Where Is NX Checked?

The CPU coordinates with the MMU to check page-table entry permissions during instruction fetch. If a page carries the non-executable attribute, the CPU refuses to run instructions from that page. The kernel receives an exception and typically faults the process.

~~~mermaid
flowchart TD
    A["CPU needs to fetch instruction at virtual address"] --> B["MMU consults TLB / page table"]
    B --> C{"Does page have Execute permission?"}
    C -->|Yes| D["Allow instruction fetch"]
    C -->|No| E["Raise protection fault"]
    E --> F["Kernel handles access violation"]
    F --> G["Signal / terminate process if unrecoverable"]
~~~

DEP/NX is especially helpful when a data-write bug causes untrusted content to appear on the stack or heap. The page remains readable/writable as permitted, yet the CPU cannot execute instructions from that page.

## 3. W^X: Never Both Writable and Executable

**W^X (Write XOR Execute)** is a design principle stating that a memory region should not simultaneously hold write and execute permissions. The idea is that newly generated or updated code stays writable while written; when transitioning to execution, write permission is dropped. This reduces the risk that a data area can be modified and immediately run as code.

A W^X policy generally aims for:

- Loaded code: readable and executable, not writable.
- Data buffers: readable/writable, not executable.
- Dynamic code regions: writable during code generation, then switched to read/execute.

On Linux, `mmap()` and `mprotect()` allow requesting page permissions such as `PROT_READ`, `PROT_WRITE`, and `PROT_EXEC`. The kernel may reject certain permission combinations depending on architecture, configuration, and security policies. W^X should not be assumed to be an automatic, uniform guarantee across every OS.

### JIT and Runtime-Generated Code

A Just-in-Time (JIT) compiler generates machine code at runtime. It needs a controlled allocation and permission transition workflow. A common pattern creates a writable region, emits code, and then switches the region to executable while dropping write permission. Some runtimes use two distinct mappings for the same backing memory to separate write and execute rights.

A JIT engine must be treated as a privileged component: if an attacker controls JIT inputs or can modify dynamic code regions, NX/W^X policies alone may not prevent dangerous behavior.

## 4. What DEP/NX Prevents and What It Does Not

DEP/NX makes directly executing data written onto non-executable pages harder. However, the CPU can still execute valid code already residing in executable pages. Attackers can seek to leverage existing code snippets or alter control data so the program performs unintended actions.

### Code-Reuse Attacks

Techniques such as **return-to-libc**, **ROP (Return-Oriented Programming)**, and **JOP (Jump-Oriented Programming)** reuse existing instruction sequences in permitted executable code regions. They do not need to place new code on the stack and ask the CPU to execute the stack page.

ROP chains short instruction sequences (gadgets) ending in control-transfer instructions, typically relying on addresses present in the binary or libraries. DEP/NX still functions properly: the CPU executes instructions only from executable pages. The issue is that the program is steered into running an unintended sequence of valid instructions.

### Limitations of DEP/NX

- Does not prevent buffer overflows; it only restricts execution from pages lacking X permission.
- Does not prevent unauthorized reads/writes if pages still have R/W permissions.
- Does not prevent ROP/JOP or code reuse inside executable regions.
- Does not detect use-after-free, double free, or logic bugs.
- Does not guarantee executable code regions cannot be abused through a hijacked control flow.
- JITs, plugins, or dynamic code loaders may require execute permission and must be carefully designed.

DEP/NX is a mitigation for the consequences of certain memory bugs, not a memory-safety checking mechanism.

## 5. ASLR: Address Space Layout Randomization

**ASLR (Address Space Layout Randomization)** varies the positions of memory regions in a process's address space each time a program starts in a supported way. Instead of always placing the stack, heap, shared libraries, and mappings at identical addresses, the OS chooses varying locations within permitted ranges.

Regions commonly randomized:

- Process stack.
- Heap region.
- Shared library mappings.
- `mmap` regions and other anonymous mappings.
- Main executable load address if the binary is built as PIE.

The goal is to make addresses needed by an exploit harder to predict. ASLR does not encrypt memory and does not alter program logic; it changes where components are loaded.

### ASLR Requires PIE for the Main Executable

A traditional ELF executable of type `ET_EXEC` is typically linked to load at a fixed address. ASLR can still randomize stack, heap, and shared libraries, yet the main executable's code addresses may stay fixed.

**PIE (Position-Independent Executable)** allows the main executable to be loaded at a varying base address. On GCC/Clang, this normally requires compiling with `-fPIE` and linking with `-pie`.

Shared libraries are normally built as position-independent code (`-fPIC`) so they can be loaded at varying addresses.

### ASLR and KASLR

- **User-space ASLR:** randomizes the address layout of user processes.
- **KASLR (Kernel ASLR):** randomizes the location of the kernel or certain kernel regions at boot, depending on the system.

KASLR raises the difficulty of exploiting kernel bugs, though it has its own limits and can be weakened by kernel address leaks or side channels.

## 6. Entropy and ASLR Quality

ASLR effectiveness depends on how many positions can be chosen and how unpredictable that choice is. **Entropy** measures uncertainty in placement. With N independent, uniformly distributed positions, ideal entropy is:

\[
H = \log_2(N) \text{ bits}
\]

For example, 256 positions yield 8 bits of ideal entropy. This is purely a mathematical example; real entropy per region depends on address width, alignment, architecture, kernel, address-space bounds, and implementation.

Factors that weaken ASLR:

- Small address spaces, especially in some 32-bit environments.
- Non-PIE main binaries causing executable code to reside at fixed addresses.
- Layouts with few available slots due to mapping limits or configuration.
- Address leaks via logs, errors, debug APIs, or memory-read bugs.
- Child processes created via `fork()` can inherit the exact layout from the parent; attempts across workers in the same process family do not necessarily have independent layouts.
- A restarted service that spawns a fresh process can receive a new layout, though exact behavior depends on environment and launch method.

ASLR is layout randomization, not an absolute secrecy mechanism. Once a key address is disclosed, the benefit of address unpredictability can drop sharply.

## 7. What ASLR Prevents and What It Does Not

ASLR makes predicting addresses of code, stack, heap, and libraries harder. It can make an exploit that relies on fixed addresses unstable or fail.

However, ASLR does not prevent the underlying memory bugs:

- Does not prevent buffer overflow, use-after-free, or out-of-bounds access.
- Does not prevent data leaks; in fact, a memory-read bug can leak an address and defeat ASLR.
- Does not stop exploitation if addresses are known or can be guessed with enough attempts.
- Does not block techniques that do not require absolute addresses or leverage relative offsets.
- Does not automatically protect non-PIE binaries from fixed code placement.
- Does not prevent logic bugs or attacks unrelated to memory addresses.

ASLR is far more effective when combined with PIE, NX, canaries, control-flow protections, and eliminating information-leak flaws.

## 8. Stack Canaries: Detecting Certain Stack Overwrites

A **stack canary** is a check value placed by the compiler into the stack frame of certain functions. It sits between local buffers at risk of overflow and control data such as the saved frame pointer or return address, according to the ABI/compiler layout.

On function entry, compiler-generated code saves a guard value onto the stack frame. Before returning, the program compares the stack value against the original guard. If they differ, the program calls an error handler and typically terminates the process.

~~~mermaid
flowchart TD
    A["Function called"] --> B["Compiler stores stack guard"]
    B --> C["Function performs work"]
    C --> D["Before return: compare guard"]
    D --> E{"Is guard intact?"}
    E -->|Yes| F["Proceed with return"]
    E -->|No| G["Stack smashing detected / terminate"]
~~~

### Illustrative Stack Frame Layout

~~~text
High addresses
+-----------------------------+
| Return address              |
+-----------------------------+
| Saved frame pointer (if any)|
+-----------------------------+
| Stack canary                |
+-----------------------------+
| Local buffers / variables   |
+-----------------------------+
Low addresses
~~~

This is a conceptual diagram, not a fixed layout for every compiler, architecture, or function. Compilers may reorder variables, omit the frame pointer, or place the guard according to ABI and optimization strategy.

### Which Functions Does the Compiler Protect?

Compilers may offer multiple stack-protection levels. With GCC, common options include:

- `-fstack-protector`: adds guards to some functions with stack objects deemed at risk, such as buffers above a threshold size.
- `-fstack-protector-strong`: broadens protected functions to include many cases with local arrays or references to the frame.
- `-fstack-protector-all`: protects every eligible function under the compiler mechanism.
- `-fstack-protector-explicit`: protects functions explicitly marked with the corresponding attribute.

Coverage and selection details depend on compiler and version. One should not assume enabling a single flag protects every function and every bug class.

## 9. What Stack Canaries Detect and Where They Fall Short

Canaries can detect certain stack overflows that alter the guard value before the function returns. Upon detection, the program terminates rather than proceeding with an overwritten return address or corrupted stack state.

Key limitations:

- **Protects only certain stack frames:** uninstrumented functions may lack canaries.
- **Does not protect heap or globals:** overflows on the heap, static data, or other regions are not checked by stack canaries.
- **Does not detect all data overwrites:** a write bug can alter an important variable without touching the canary.
- **Does not prevent bugs before the check:** data in the stack frame may already be corrupted and used before the function reaches the guard check.
- **Can be affected by information leaks:** if the canary value is leaked, protection relying on guard secrecy weakens.
- **Does not replace bounds checks:** the program still performs the invalid write; canaries only detect some consequences at check time.
- **Does not protect all control mechanisms:** overwrites of function pointers, callbacks, or control data elsewhere may not cross that stack frame's canary.

Stack canaries are primarily a detection mechanism for stack overwrites capable of altering control data. They are not a general solution for all memory corruption.

## 10. Comparing the Three Mechanisms

| Criterion | DEP/NX | ASLR | Stack Canary |
|---|---|---|---|
| Primary protection | Page execution permissions | Memory region locations | Certain stack frames |
| Effect | Blocks instruction fetch from NX pages | Makes addresses hard to predict | Detects overwritten guard |
| Required support | CPU/MMU, kernel, and page permissions | Kernel, architecture; PIE for main executable | Compiler, runtime guard support |
| ROP/JOP protection | Not directly | Hinders if addresses unknown | Can detect some return-address overwrite paths, not all cases |
| Heap overflow protection | Does not prevent writes; only limits execution from NX pages | Can make heap addresses hard to guess | None |
| Notable limitations | Code reuse can still run executable code | Address leaks reduce effectiveness | Does not cover all functions/regions and guard can be leaked |

The three mechanisms play distinct roles. DEP/NX enforces page permissions, ASLR hinders address prediction, and canaries detect certain anomalies in stack frames. Combining them creates more independent barriers.

## 11. An Illustrative Scenario of Defense Layers

Suppose an application has an out-of-bounds write bug in a stack buffer. A sequence of outcomes could unfold:

1. Overly long input writes past the buffer.
2. If the write alters the canary, the check at function exit detects the mismatch and terminates the process.
3. If the canary is untouched or the function lacks one, ASLR makes memory region addresses harder to predict.
4. If overwritten data sits on NX-marked stack/heap, the CPU cannot directly execute that content.
5. Even so, if control flow is hijacked, existing code in executable regions could still be abused; ASLR and additional controls must further hinder that behavior.

This is a mental model to understand each layer's role, not an exploitation recipe. It illustrates how one mitigation may fail or not apply in a given scenario while another layer still holds.

## 12. PIE, ELF, and Checking ASLR on Linux

User-space ASLR can randomize the main executable's load address when the binary is built as PIE. In ELF, `ET_EXEC` is typically a traditional non-PIE executable; `ET_DYN` is used for shared objects and is also commonly the ELF type of PIE executables.

Check the header:

~~~bash
readelf -h ./program
~~~

Look at the `Type` field. `DYN` indicates a PIE or shared object; combine `file` output, link command, and context to determine the exact binary kind.

Check program headers:

~~~bash
readelf -W -l ./program
~~~

Look especially at `GNU_STACK`. A non-executable stack is normally shown with `RW` flags rather than `RWE`. If `RWE` appears, investigate the cause and build/linker configuration.

On Linux, check the system randomization level:

~~~bash
cat /proc/sys/kernel/randomize_va_space
~~~

Common values:

| Value | General Meaning |
|---:|---|
| 0 | ASLR disabled |
| 1 | Randomization enabled for regions such as stack, mmap, shared libraries, and PIE |
| 2 | Additional heap randomization enabled in common Linux configurations |

Exact scope depends on kernel and architecture. This is a system-wide setting; do not alter it on shared or production machines merely for testing.

## 13. Checking Canaries and Binary Protection Properties

Check symbols related to stack protector:

~~~bash
readelf -sW ./program | grep -E '__stack_chk_fail|__stack_chk_guard'
~~~

The presence of `__stack_chk_fail` indicates stack-protector-related code is linked, though it does not prove every function is protected. Compilers may use other mechanisms or symbols may be optimized/hidden by the toolchain.

If `checksec` is available, inspect attributes quickly:

~~~bash
checksec --file=./program
~~~

`checksec` is an external utility, not a mandatory Linux component. Its output is a summary; cross-check the ELF header, program headers, and build setup to confirm.

## 14. Building a Program with Common Mitigations

Example of a typical GCC command for a C program on Linux:

~~~bash
gcc -O2 -Wall -Wextra \
    -fstack-protector-strong \
    -D_FORTIFY_SOURCE=3 \
    -fPIE -pie \
    -Wl,-z,relro,-z,now \
    -Wl,-z,noexecstack \
    -o secure-example secure-example.c
~~~

Meaning of the flags:

- `-fstack-protector-strong`: instructs the compiler to insert stack guards in many at-risk functions.
- `-D_FORTIFY_SOURCE=3`: enables additional size checks for certain library functions when supported by compiler/libc; support depends on version and optimization.
- `-fPIE -pie`: produces an executable loadable at varying base addresses.
- `-Wl,-z,relro,-z,now`: enables full RELRO on supporting linkers, making certain relocation data areas read-only after relocation completes.
- `-Wl,-z,noexecstack`: requests marking the stack non-executable in ELF metadata.

These flags do not replace writing safe code. Build configurations may vary by toolchain, OS, ABI, and deployment needs. Verify the resulting binary after linking rather than assuming the build command enabled every property properly.

### Minimal Program Example

~~~c
#include <stdio.h>
#include <string.h>

static void print_message(const char *message) {
    char buffer[64];
    if (snprintf(buffer, sizeof buffer, "%s", message) < 0) {
        return;
    }
    puts(buffer);
}

int main(int argc, char **argv) {
    const char *message = argc > 1 ? argv[1] : "Hello";
    print_message(message);
    return 0;
}
~~~

This snippet uses `snprintf()` to cap bytes written to `buffer` and can be compiled with the mitigation flags above. Canary, PIE, and NX add defensive layers; bounding output length in code remains the direct way to avoid buffer overflow.

## 15. ASLR, PIE, and Address Leaks

A program may enable ASLR yet accidentally leak addresses via:

- Debug logs containing pointers or function addresses.
- APIs returning internal addresses.
- Format-string or out-of-bounds read bugs.
- Crash reports containing mapping details.
- Diagnostic interfaces allowing access to `/proc/<pid>/maps` when access controls are improper.

If an attacker learns the base address of a region, many other addresses in the same binary/library can be derived via offsets. Avoiding address leaks is therefore essential to preserving ASLR effectiveness.

ASLR also does not guarantee every process has a completely independent layout. Processes created with `fork()` inherit the parent's memory state; worker processes spawned from one master may share layouts. This does not make ASLR useless, yet affects entropy models and how many attempts the system permits.

## 16. Canaries and Information Leaks

Canaries are normally generated from unpredictable values and stored where the process can reference them for checking. If another flaw allows reading memory or leaking the guard value, the benefit of guard secrecy diminishes.

Some implementations use canaries containing special bytes to hinder copying via certain legacy string APIs, though this detail should not be treated as a universal guarantee. How guards are generated, stored, shared, and checked depends on ABI, runtime, and compiler.

Even when a canary is not leaked, it does not detect all data bugs. A program can overwrite state variables, pointers, or authorization flags without altering the guard. Bounds checks and testing remain foundational.

## 17. Additional Protection Layers

DEP/NX, ASLR, and canaries focus on certain memory-corruption exploitation paths. Real systems typically add other mechanisms:

- **RELRO:** protects certain ELF relocation structures after the loader finishes its work.
- **FORTIFY_SOURCE:** adds size checks to certain library functions when the compiler has sufficient information.
- **CFI (Control-Flow Integrity):** restricts certain indirect control transfers to valid target sets.
- **Shadow stack:** stores a copy of return addresses in a protected area to detect modifications to return addresses on the regular stack.
- **SafeStack:** separates certain sensitive stack data from stacks holding buffers prone to overflow, where supported by the toolchain.
- **Memory-safe languages:** eliminate entire bug classes like use-after-free and out-of-bounds through language/runtime rules.
- **Sandboxes and least privilege:** limit a process's privileges if control flow is hijacked.

These mechanisms also have their own scope and overhead. For instance, CFI does not validate all input data; sandboxes do not stop application logic bugs; memory-safe languages do not automatically protect all native components or FFI.

## 18. Why Defense in Depth Matters

A secure system does not depend on a single compiler flag. Defensive layers should cover different assumptions:

1. **Prevent bugs:** bounds checking, safe APIs, clear ownership/lifetime, review, and testing.
2. **Reduce code execution from data:** DEP/NX and W^X.
3. **Hinder layout prediction:** ASLR and PIE.
4. **Detect certain stack overwrites:** stack canaries.
5. **Protect control flow:** CFI or shadow stack where supported by the platform.
6. **Limit consequences:** sandboxes, least privilege, process separation, and restricted data access.
7. **Detect and respond:** logging, crash reporting, monitoring, and patching.

~~~mermaid
flowchart TD
    A["Memory bug in application"] --> B["Prevent bugs: safe APIs, bounds checks"]
    B --> C["DEP/NX and W^X"]
    C --> D["ASLR and PIE"]
    D --> E["Canary / CFI / shadow stack"]
    E --> F["Sandbox and least privilege"]
    F --> G["Monitoring, patching, and response"]
~~~

This diagram describes defense layers by goal, not a mandatory sequence every request passes through. One layer may fail while remaining layers still reduce the probability or impact of an incident.

## 19. Testing and Verifying Mitigations

To verify a binary:

1. Identify the compiler, linker, libc, and target architecture.
2. Inspect build commands and compile/link flags.
3. Use `readelf -h` to check ELF type and PIE.
4. Use `readelf -W -l` to inspect `GNU_STACK` and program headers.
5. Use `readelf -sW` or equivalent tools to check for stack-protector symbols where possible.
6. Check `kernel.randomize_va_space` and system policies.
7. Inspect the layout of a test process via `/proc/<pid>/maps` if permitted.
8. Run functional tests and sanitizers in development environments.
9. Check all loaded native libraries and plugins, not only the main executable.
10. Store verification results by artifact/build ID for comparison across releases.

Do not disable ASLR, NX, or canaries on production hosts to test. If comparing behavior with mitigations off is needed, use an isolated VM or lab environment, test data, and dedicated binaries.

## 20. Checklist for Evaluating DEP/NX, ASLR, and Canaries

- [ ] Do the CPU, kernel, and OS support NX/DEP?
- [ ] Are stack and data regions marked non-executable?
- [ ] Does the application require JIT or dynamic code; if so, how is W^X enforced?
- [ ] Is the main executable built as PIE?
- [ ] Are shared libraries position-independent code and loaded with ASLR?
- [ ] Is system-wide ASLR enabled per deployment policy?
- [ ] Do any logs, APIs, or errors leak memory addresses?
- [ ] Does the compiler enable an appropriate stack protector?
- [ ] Are functions handling untrusted data within instrumentation coverage?
- [ ] Has the binary been checked for `GNU_STACK`, ELF type, and linker attributes?
- [ ] Are supplementary mechanisms like RELRO, CFI, or shadow stack enabled where appropriate?
- [ ] Does the process run with least privilege and an appropriate sandbox?
- [ ] Are tests, sanitizers, reviews, and native-library update processes in place?

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| DEP/NX prevents all buffer overflow exploits | It restricts execution from non-executable pages; overflows and code reuse can still happen |
| ASLR enabled means no address can ever be guessed | Entropy is finite; non-PIE binaries, address leaks, or repeated attempts reduce effectiveness |
| PIE is the same thing as ASLR | PIE lets an executable load at a varying base; kernel ASLR performs the runtime randomization |
| Canaries protect all local variables | Canaries detect only certain stack-frame overwrites and depend on compiler instrumentation scope |
| Canaries stop bad writes at the moment they occur | Guards are typically checked right before function return; other data may already be corrupted |
| NX and W^X are identical | NX marks a page non-executable; W^X is the policy avoiding simultaneous write and execute rights |
| Enabling many compiler flags automatically makes code safe | Mitigations reduce exploitability; memory management bugs still must be fixed |
| A clean `checksec` report proves an app is secure | Tools check only certain binary attributes, not that logic and runtime are free of vulnerabilities |

## 22. Connecting to Computer Architecture and System Security

DEP/NX relies on page execute permissions inside CPU/MMU address translation and memory protection. ASLR relies on loading address regions at varying positions, with kernel support and PIE executables. Stack canaries are inserted into machine code by the compiler, using runtime-supplied guard values to verify integrity of certain stack frames.

The three mechanisms represent three distinct approaches: **restricting permissions**, **hindering predictability**, and **detecting control-data corruption**. They reduce exploitability yet do not eliminate software bugs. A reliable system must combine mitigations across CPU, kernel, compiler, runtime, and development workflows, while prioritizing eliminating memory bugs, reducing process privileges, and limiting blast radius if a defensive layer is bypassed.
