# Debug Information and Source-to-Execution Mapping

> **Chapter:** Code and Artifacts  
> **Scope:** Runtime of programs and software in general, not tied to any specific programming language or ecosystem. This lesson focuses on how to connect **what developers write** with **what the system actually executes** to explain errors, pause programs, trace control flow, and analyze performance.

## 1. Why Do We Need a Map Between Source Code and Executable Code?

Developers typically think in function names, expressions, variables, and line numbers in source files. Yet during execution, the system may operate on machine code by address, bytecode by instruction position, syntax trees by node, or IR by abstract operation. When a program throws an error, a profiler records an instruction address, or a debugger pauses a thread, we need ways to answer:

- Which source code snippet corresponds to the **current execution location**?
- Which **function, variable, and type names** help describe the observed state?
- Why does **a single source line** produce multiple operations, or why does one operation relate to multiple lines?
- After optimization, is there still an **exact source location** for every instruction and a value for every variable?
- How do we know debug data **matches the exact program build currently running**?

These questions form the subject of **debug information (debug metadata)** and **source-to-execution mapping**. They appear across compiled programs, interpreted programs, virtual machines, browsers, embedded systems, services, and environments with dynamic compilation.

After this lesson, you should be able to:

1. Identify artifact types: source code, intermediate representations, executable code, and debugging metadata.
2. Describe how an instruction location maps back to file, line, column, and call context when suitable info exists.
3. Distinguish **location mapping tables**, **symbols/functions**, **variable/type info**, and **stack unwinding info**.
4. Explain why optimization, function inlining, dynamic code loading, and version mismatches can make debug results incomplete or misleading.
5. Know the workflow for checking a stack trace or profiler sample using the **exact artifact** of the running program.

## 2. Boundaries Between Source Code, Artifacts, and Runtime State

An **artifact** is the stored or distributed output of a program-preparation stage. A system may have multiple artifacts, or may construct some artifacts right during execution.

| Layer | What Does It Contain? | Typical Identifier / Location | Primary Role |
|---|---|---|---|
| **Source code** | Statements, expressions, comments, declarations | File, line, column, character range | Expresses the program in a form developers read |
| **Parsed structure** | AST, semantic nodes, name scopes | Node ID, source position span | Helps validate and transform the program |
| **IR / bytecode** | Intermediate instructions, operators, blocks, or virtual registers | Offset / opcode / instruction index | Serves optimization, further compilation, or interpretation |
| **Executable artifact** | Machine code, modules, executable images, VM-runnable IR | Module + offset, virtual instruction position | Loaded and executed by runtime / host environment |
| **Debug information** | Position maps, symbol names, variable scopes, types, call descriptors | Address-to-location tables, symbol IDs, build IDs | Helps tools explain runtime state from a source perspective |
| **Runtime state** | PC, registers, stack, memory, objects, tasks | Current address, thread, session, timestamp | Shows what is actually happening |

A key point is that **debug metadata does not produce program behavior**. It helps tools explain behavior that has occurred. A program can run normally without that metadata, though debuggers or profilers will have limited ability to show useful names and source lines.

Conversely, metadata alone is insufficient to faithfully reconstruct a run's state: knowing actual variable values also requires runtime data, state-read permissions, and the exact semantics of that program version.

### "Location in the Program" Depends on the Execution Model

Do not assume every runtime has machine-code addresses:

- On **machine code**, an observation point may be an instruction address or an offset relative to a loaded module.
- On a **bytecode VM**, an observation point may be a bytecode index/offset and a virtual call frame.
- On an **AST interpreter**, an observation point may be the node currently under evaluation and the source span attached to that node.
- With **JIT** or dynamic code generation, machine-code addresses exist only after code emission and can change when code is replaced.

Therefore, the general concept to grasp is **execution coordinates + enough context to identify the artifact + mapping metadata**, rather than memorizing only one address type or debug format.

## 3. Categories of Debug Information and Their Specific Purposes

### 3.1. Source Location Mapping

A location table (*line table*, *source map*, or equivalent structure) can connect:

**Execution instruction position → source file + line + column + span or auxiliary info.**

Not every format stores all these fields. A simple table holds only line numbers; another includes columns, code spans, inlining info, or labels distinguishing multiple expressions on the same line. Which location gets attached to an instruction also depends on the compiler, transpiler, or interpreter.

Mapping is useful for stack traces, line breakpoints, source stepping, and profilers attributing execution time to code snippets. It **does not guarantee exactly one line per instruction**, nor that every line emits executable directives.

### 3.2. Symbols and Names

A **symbol** can associate a name with a function, procedure, method, module, or other entity. A symbol set meant for linking/loading often holds only info needed for that task; full debug info can additionally hold names, scopes, types, and source locations.

Translating an instruction address into a function name or source location is commonly called **symbolization/symbolication**. Having only a function name is not necessarily enough to find the exact line; having only a line table does not guarantee human-readable function names.

### 3.3. Variables, Scopes, Types, and Storage Locations

For a debugger to display the value of variable **x**, it needs to know:

1. In which scope the name **x** is valid.
2. At the observed execution point, whether **x**'s value resides in a register, on the stack, in memory, or is computed by some expression.
3. If binary content must be interpreted, what the type/layout of the value is.

A variable may change storage location across code segments; metadata may have to describe **multiple execution-position ranges** with different value-lookup formulas. A variable optimized out may no longer have a physical storage location at a pause point. Even when a variable name remains in source code, **it does not mean a debugger can always recover its value**.

### 3.4. Function Context and Inlined Code

When a function is **inlined**, its operations can be placed directly inside the caller's code body. The machine does not necessarily create a separate call frame for the inlined function, yet metadata can store the **logical call-context chain** so a debugger can still display "inside a function called from where."

Distinction to note: a **physical call frame** maintained by the execution engine and a **logical call frame** reconstructed by tools from metadata do not always correspond one-to-one.

### 3.5. Stack Unwinding Information (Unwind Information)

To walk from a stop location back to earlier call frames, tools may need **unwind** info: how to determine the previous frame's state, return address, and key registers or stack regions.

Unwind info and source mapping serve different goals:

- **Unwinding:** helps identify the *chain of execution frames*.
- **Symbols and source locations:** helps attach *names, files, and lines* onto those discovered positions.

Some tools rely on calling conventions, frame pointers, or other heuristics when unwind metadata is absent. Reconstruction results can be incomplete if the stack is corrupted, optimizations omit frame pointers, metadata is missing, or profiler samples are insufficient.

### 3.6. Artifact Identifiers

**Build IDs, UUIDs, hashes, or equivalent version identifiers** tie a running code artifact to the exact matching symbol/debug info set. Identification methods vary by format and build system, yet the invariant rule is:

> Syntactically valid metadata belonging to a **different build** can produce **wrong** function names, source lines, and state interpretations.

## 4. How Is Debug Metadata Generated and Used?

Mapping info typically begins at source-parsing time: the parser knows which file and character span produced each token or construct. Transformation passes can **carry along, synthesize, alter, or drop** source marks. When emitting bytecode/machine code, the system can record correlations between instruction positions, source positions, and symbols.

~~~mermaid
flowchart TD
    S["Source code with file / line / column info"] --> P["Parse and build AST"]
    P --> IR["Generate and transform IR / bytecode"]
    IR --> G["Emit or load executable code form"]
    P -. "Source marks" .-> M["Debug information"]
    IR -. "Source marks after transforms" .-> M
    G -. "Addresses / offsets and artifact ID" .-> M
    G --> R["Runtime executes and creates state"]
    R --> O["PC / frames / errors / profiler samples"]
    M --> D["Debugger / symbolizer / profiler"]
    O --> D
    D --> H["Function names, source lines, context"]
~~~

This diagram gives an overview. With an **AST interpreter**, source marks can travel right on the evaluated node. With a **bytecode VM**, line tables can attach to bytecode offsets. With **machine code** using dynamic linking/loading, tools must convert actual addresses into coordinates used by debug data. With **JIT**, metadata may be generated and registered right inside the running session.

### Where Is Debug Artifact Stored?

Debug information may:

- Reside inside the executable artifact itself.
- Be stored in a **separate debug file**, installed only on developer machines or in a symbolization repository.
- Accompany **source map** files linking transformed/minified code back to original source.
- Be exposed to a debugger via a runtime service or support interface.

Common ecosystem format examples include **DWARF**, **PDB**, and **source maps** for transformed code. They illustrate ways of storing metadata, **not three mandatory components of every runtime**. Consult the documentation of the specific format and toolchain when working with real fields.

## 5. End-to-End Example: From Source Line to VM Instructions

Consider a hypothetical program without relying on a specific language's syntax. Numbers at the start of each line are **source coordinates**:

~~~text
1  function compute_price(base, fee):
2      total = base + fee
3      if total > 100:
4          return total * 0.9
5      return total
~~~

Suppose a translation step produces bytecode for an **illustrative stack machine**. Each instruction in the example is addressed by a hypothetical offset; offsets do not assert real encoding lengths:

~~~text
Offset   Instruction
0x000    LOAD_ARG 0
0x002    LOAD_ARG 1
0x004    ADD
0x006    STORE_LOCAL total
0x008    LOAD_LOCAL total
0x00A    PUSH_CONST 100
0x00C    GREATER_THAN
0x00E    JUMP_IF_FALSE 0x01A
0x010    LOAD_LOCAL total
0x012    PUSH_CONST 0.9
0x014    MULTIPLY
0x016    RETURN
0x01A    LOAD_LOCAL total
0x01C    RETURN
~~~

The jump at **0x00E** means: if condition is false, branch to **0x01A**; if true, continue at **0x010**. This illustrative instruction set intentionally does not describe any concrete ecosystem's bytecode.

### Location Mapping Table

| Bytecode Range / Offset | Illustrative Source Line | Corresponding Construct |
|---|---:|---|
| 0x000–0x006 | 2 | Read arguments, add, and assign to variable `total` |
| 0x008–0x00E | 3 | Read `total`, compare, and branch |
| 0x010–0x016 | 4 | Compute discounted value and return |
| 0x01A–0x01C | 5 | Return default value |

For example, suppose the VM faults while executing instruction **0x014**. Tools can use location info tied to that instruction to display **line 4 of the corresponding source file**. With only the offset and no source metadata, tools know the machine halted at **0x014** but not which line the developer wrote.

### What Happens When Setting a Breakpoint?

If a user requests "stop at line 3," the debugger can:

1. Identify the **exact artifact** loaded.
2. Query the mapping table **from source location to candidate execution positions**.
3. Pick one or more breakpoint sites, in this example possibly including **0x008**.
4. When the runtime reaches that point, pause the thread/task per environment capabilities.
5. Read execution state and use metadata to display relevant variables and frames.

This inverse mapping is not always unique: a line may map to multiple instruction sites, may have been optimized away, or may have no breakable site. A debugger might snap the breakpoint to the nearest valid execution site, or report that a breakpoint cannot be bound.

### One Source Line Can Produce Multiple Instructions

Line 2 describes a single assignment yet generated four VM instructions. A complex statement can produce multiple code segments at different locations; conversely, multiple source expressions can be merged into one operation after optimization. **Source line count does not measure execution step count.**

## 6. Mapping Is Not a One-to-One Relationship

In practice, mapping between source and executed code can be **one-to-many, many-to-one, one-to-zero, or zero-to-one**.

| Situation | Possible Relationship | Consequence for Debugging |
|---|---|---|
| One source operation lowered into multiple instructions | One source site → multiple execution sites | Instruction stepping may take multiple steps on the same line |
| Multiple source operations merged/optimized | Multiple source sites → one or fewer execution sites | Hard to attribute time or breakpoints separately to each operation |
| Comments, non-behavioral declarations, or dead code | Source site → no corresponding instructions | No execution address to break on |
| System-generated init, checks, or cleanup code | Execution instruction → no direct source line | Stack/profiler may show synthetic or sourceless locations |
| Function inlined at multiple call sites | One source function → multiple code blocks across callers | Requires inline call context to distinguish |
| Code transformed across multiple stages | Original source → IR → final code | Must preserve or compose multiple mapping layers |

### 6.1. Function Inlining

Suppose source code has a function **check(x)** called in two places. An optimizer may place the function body directly into both call sites. On the machine, there will not necessarily be a physical call to **check** at that moment.

Good metadata can store two distinct facts: **this operation block originated from the body of `check`** and **which call site it was inlined into**. Thus the debugger can construct a *logical frame* reflecting the source location, even though no corresponding physical frame exists.

### 6.2. Code Elimination and Reordering

An optimizer can:

- Eliminate computations that do not affect observable behavior.
- Precompute constant values.
- Merge expressions or hoist operations to advantageous positions.
- Alter instruction layout, reorder basic blocks, or apply call optimizations.

Consequently, "run to line N" may not correspond to a clean linear step. **The displayed line indicates semantic origin**, sometimes not matching the textual order a reader expects.

### 6.3. "Optimized Out" Variables and Shifting Locations

A variable may:

- Exist only as a constant inside machine code.
- Hold its value in a register in one segment and on the stack in another.
- Be coalesced with another variable or disappear from physical state.
- Have a value impossible to reconstruct at a specific pause point.

Debug info can describe where to find the value per instruction range; when insufficient data remains, tools should report the variable as **unavailable / optimized out**. Metadata cannot conjure a nonexistent value into reliable data.

## 7. How Do Debuggers Use Mapping?

### 7.1. Source Breakpoints vs. Instruction Breakpoints

**Source breakpoints** start from file + line/column and must be translated to suitable execution points. **Address/instruction breakpoints** start from execution coordinates; tools can reverse-map them to explain them in source terms.

Results depend on:

- Whether the debugger loaded matching metadata.
- Whether code was optimized, relocated, or dynamically generated.
- Whether a line has multiple entry/branch points.
- Whether the runtime allows pausing at that exact spot.

### 7.2. Step Into, Step Over, and Step Out

Source-level stepping operations typically use metadata to find the *next meaningful source location*. Yet the CPU or VM still advances state instruction by instruction:

- **Step into:** tries to enter a call operation at source level, if the tool can represent it.
- **Step over:** tries to execute a call without pausing inside its internal steps.
- **Step out:** tries to run until leaving the currently observed function context.

These are **debugger-defined behaviors built atop runtime and metadata**, not universal machine instructions. Optimization and inlining can make these steps behave unexpectedly, while asynchronous code can switch across contexts.

### 7.3. Displaying Variables and Evaluating Expressions

When pausing a program, a debugger combines **current state** with metadata about **scope**, **type**, and **storage location**. If a debugger supports arbitrary expression evaluation, expression behavior may depend on runtime rules and sometimes cause side effects; understand the mechanism before using it in sensitive environments.

Do not confuse **a debugger-reconstructed value** with an immutable copy of every value that ever existed in the past. Given only a snapshot at a breakpoint, some earlier values cannot be recovered.

## 8. Stack Traces: Unwinding Frames and Attaching Source Info

A stack trace displays function names, call locations, or an execution frame chain, yet constructing it can require **two independent tasks**:

1. **Unwinding:** finding relevant frames/return addresses from stack state, registers, and unwind info or execution conventions.
2. **Symbolization:** converting those positions into function names, files, and lines using symbols, line tables, and the exact artifact.

~~~mermaid
flowchart LR
    A["State at stop: PC, stack, registers"] --> U["Unwind frames"]
    U --> F["Chain of execution positions"]
    F --> S["Look up symbols + location tables"]
    M["Debug info of exact build"] --> S
    S --> O["Function names, files, lines, inline context"]
~~~

**Hypothetical example:** The system records:

~~~text
Program: service-worker
Build ID: build-7c2
Frame 0: module-X + 0x02A4
Frame 1: module-X + 0x0150
~~~

Given debug artifacts carrying the **exact ID `build-7c2`** and describing **module-X**, tools can map these two offsets to functions and source lines. If only debug files from **`build-7c1`** are available, results may look plausible yet point to wrong locations, especially if code layout changed.

Note: the return address in a frame is not necessarily the address of the call instruction itself. Selecting the address used to look up source position may follow tool/architecture-specific conventions. Never blindly add or subtract a fixed offset to every address without understanding sample or frame address semantics.

### Execution Stacks vs. Asynchronous Causality Chains

In software with tasks, callbacks, coroutines, or asynchronous mechanisms, an operation may have been initiated at a different time or on a different thread from where the error occurs. The physical stack at fault time may not hold the entire **logical request chain**.

Runtimes or observability libraries may stitch **async stack traces**, parent-child markers, or distributed traces. This is **supplementary causality info**, not a claim that all those frames physically coexisted on a single machine stack at measurement time.

## 9. From Runtime Address Back to Location in an Artifact

For machine code, an instruction position at runtime is sometimes a **loaded virtual address**, whereas debug info describes offsets or addresses differently. Tools need to determine:

1. **Which module/artifact** contains the observed address.
2. **Load position or segment mapping table** applying to that module.
3. **Corresponding coordinate inside the artifact** that metadata can query.
4. **Build identifier** of the module and debug info set.

Simple mental example: if a module is loaded at base address **`0x500000`** and a position within the module is **`0x5002A4`**, the relative offset is **`0x2A4`** *in that simple linear address model*. In real systems, conversion may depend on segments, module layout, executable image format, relocations, and tool rules. **Never assume subtracting a single base from an address is always valid.**

### ASLR and Dynamic Loading

A module can be loaded at different addresses across two runs, such as due to **Address Space Layout Randomization (ASLR)** or changing memory layouts. Hence absolute addresses can differ even when code is unchanged. Typically one must record **module + offset/artifact ID** or retain enough data to normalize addresses for that exact run.

For a VM, translation may be simpler since coordinates are already **bytecode offset + function/module identifier**, though one still needs to distinguish which bytecode version is executing.

## 10. Interpreted, Dynamically Generated, and Runtime-Optimized Code

Not all debug metadata is generated in a build step before launch.

### 10.1. AST Interpreters

An interpreter may immediately know **which AST node is being evaluated**, because the node already retains source location info. Interpreted-language stack traces can be constructed from virtual call frames and node coordinates, without requiring machine addresses per expression.

### 10.2. Bytecode Machines

A VM may retain **bytecode offset → source location** tables and frame metadata of the running program. If the VM's execution engine is itself compiled machine code, a host-machine debugger and a bytecode debugger may observe **two different stack layers**.

### 10.3. JIT and Regenerated Code

When a JIT compiles bytecode/IR to machine code, new machine instruction positions can be mapped back to IR and source. The runtime can register code regions and metadata with debuggers/profilers. When a code segment is re-optimized, replaced, or freed, earlier mappings may become invalid.

This creates a need to tie metadata to **versions and lifecycles of code regions**, especially when analyzing profiler samples collected over multiple timestamps. An address reused at a different time does not inherently represent the same program snippet.

### 10.4. Falling Back From Optimized Code to Less Optimized State

Some dynamically optimizing runtimes have mechanisms to fall back to less optimized execution when optimization assumptions cease to hold. To do so, the runtime may need metadata to reconstruct valid logical state. This is **a feature of certain runtimes**, distinct from merely having a simple line table.

## 11. What Metadata Should Exist in Release Environments?

A system must balance operability, artifact size, and information protection.

| Strategy | Benefit | Caveats |
|---|---|---|
| Keep full debug info inside executable artifact | Convenient for on-site diagnosis | Increases size; can expose names, structures, source paths |
| Separate debug info from runtime artifact | Reduces footprint on runtime machines while enabling symbolization with a repository | Must maintain exact correspondence between runtime and debug artifacts |
| Keep only certain symbols and unwind info | Sufficient for partial stack traces or crash reporting | Lines/variables/types may be missing |
| Use controlled symbol/source-map repository | Supports post-release crash analysis | Requires access control, build-ID storage, and retaining data for active versions |
| Ship no debug metadata | Can reduce size and exposure | Crash investigation, breakpoints, and profiler analysis become harder |

**Stripping** is the operation of removing part of the info unnecessary for execution from an artifact; how much is removed depends on tools and format. Do not assume "stripped" means losing all names, all unwind info, or all diagnostic capability. Nor should one assume keeping full metadata is security-harmless: it can reveal internal names, type layouts, and source file paths.

For a release, establish a **process to archive metadata by artifact identifier**, manage access permissions, and retain data long enough to diagnose failures on active versions.

## 12. Diagnosing Mis-Mappings: Verification Checklist

Suppose a system reports an error at a displayed line, yet the current source at that line has no matching operation. Before blaming the debugger, check in order:

1. **Verify the running program build.** Read build ID, version, and actually loaded modules; do not infer from matching filenames.
2. **Verify matching source revision.** Does code in the current directory share the same revision/code-gen inputs as the running build? Are auto-generated code or transformation steps versioned?
3. **Verify matching metadata.** Does the symbol/source-map set share the artifact's ID? Was data from another deployment accidentally mixed in?
4. **Check execution coordinates.** Is it a runtime address, module offset, bytecode PC, or AST node? Is the conversion back to the artifact accurate?
5. **Check location semantics.** The observed address might be a return site, profiler sample site, or next instruction after an op; location types are not strictly equivalent.
6. **Check optimizations and transforms.** Were there inlining, instruction reordering, dead-code elimination, or bytecode-to-JIT transitions?
7. **Check unwinding and asynchronicity.** Is the physical stack missing frames, mis-unwound, or diverging from the logical chain due to async tasks?
8. **Cross-check other evidence.** Do versioned logs, behavioral traces, input values, timestamps, and I/O metrics align with the hypothesis?

This checklist avoids two common operational errors: **attaching wrong symbols to a release** and **reading current source lines as if they produced the running code**.

### Version Troubleshooting Example

Suppose two artifacts share the name **runtime-service**:

~~~text
Deployment A:
  build ID = release-a17
  crash    = module-core + 0x02A4

Available debug build:
  build ID = release-a18
  lookup offset 0x02A4 -> other_function_name, line 88
~~~

One cannot assert the bug is on **line 88** merely because the tool returned a result. We need **debug info for `release-a17`** or other verified mapping evidence. When exact-version data is missing, the sound report is **observed offset `0x02A4`, reliable source location undetermined**.

## 13. Interaction With Logs, Traces, and Profilers

Debug info is one resource for explaining execution traces, yet each observability type has its own purpose:

| Observation Data | What Does It Record? | How Does Debug Metadata Help? | Limits to Understand |
|---|---|---|---|
| **Crash dump / fault state** | Portions of stack, registers, memory, and stop point | Recovers function/line/variable names if sufficient data remains | Snapshots do not reflect all prior timestamps |
| **Stack trace** | Reconstructed chain of frames or call contexts | Symbolization and location origin | May miss physical frames or omit full async chains |
| **Sampling profiler** | Execution locations sampled by time/event | Aggregates samples by function, line, inline context | Samples are statistical estimates; not exact execution counts per line |
| **Tracing / instrumentation** | Event sequences or spans recorded by app/runtime | Tags events with code names and versions | Observes only where instrumentation or traces exist |
| **Application logs** | Messages/events at log sites | Connects messages to code positions in matching version | Logs may drop events, interleave across tasks, or lack context |

When a profiler flags a "hot line," understand that time may be **attributed** to that line via sampling and mapping; not all that time is necessarily CPU executing a single expression on that line. With optimizing compilers, multiple source lines can share the same code snippet; with I/O, most latency may be wait time.

Measurement also carries overhead. Tracing every instruction, every variable access, or logging full values can alter runtime timing and risk data exposure. Choose the level of observation suited to the question being asked.

## 14. Rules for Designing Verifiable Metadata

When building an interpreter, virtual machine, code translator, or artifact-distribution system, consider:

**At code generation:**

1. Attach source locations to structures right during parsing if source-level debugging is needed.
2. Carry source info through IR transformations or explicitly mark when exact relations cannot be kept.
3. Embed artifact/build identifiers into both runnable code and corresponding metadata.
4. Store inline info, symbol names, variable locations, and unwind info when diagnostics require them.
5. Test location tables on **the final artifact itself**, not merely on pre-optimization intermediate representations.

**At loading and execution:**

1. Record which modules loaded, their offsets/addresses, and exact versions.
2. If dynamic code generation exists, publish metadata registration/deregistration following the code region's lifecycle.
3. Distinguish physical stack, virtual call frames, and async causality chains.
4. Configure appropriate privilege boundaries when accessing symbols, source code, and state data.

**At diagnosis:**

1. Symbolize strictly with metadata **matching the exact build ID** or equivalent verified criteria.
2. When data is missing, display **unresolved address/offset** instead of guessing function names or lines.
3. Record optimization settings and measured address type (stop PC, return address, profiler sample, etc.).
4. Separate **certain observations** from **inferences about origin/root cause**.

### Illustrative Verification for a Bytecode Machine

A translator can self-verify by running the same input in two modes: with and without debug metadata. **Program results and side effects must follow identical semantics**, while the metadata-enabled mode adds the ability to explain instruction coordinates.

For the example in Section 5, a test suite can pause the VM at offset **0x014** and assert the mapping table leads back to **line 4** of the right source file. Tests should repeat across branches and optimized snippets rather than testing only linear execution paths.

## 15. Practice Exercises

### Exercise 1 — Reading Bytecode Mappings

Use the table in Section 5 to answer:

1. If the VM's PC is **0x00C**, which illustrative source line does it belong to?
2. If the PC is **0x01C**, what might the source line and control-flow branch be?
3. Why does setting a breakpoint on line 2 not imply a single execution offset?
4. If line 1 is merely a declaration under the compilation model used, why might no standalone instruction be attached to line 1?

**Guiding answer:** `0x00C` belongs to **line 3**; `0x01C` belongs to **line 5** after the conditional branch was not taken. Line 2 produces multiple instructions so the tool must choose stop points semantically; declarations might emit no standalone operations in this model.

### Exercise 2 — Distinguishing Unwinding and Symbolization

A crash dump contains several frame addresses, yet the tool displays only module names and offsets. Name two separate data groups to inspect:

- Which data helps **recover additional call frames**?
- Which data helps **display function names, files, and lines** for already-known frames?

**Guiding answer:** Unwind info/frame conventions serve frame recovery; symbols and source location tables serve symbolization. Having one type does not guarantee having the other.

### Exercise 3 — Optimization and Variable Values

A debugger lists a variable name from source code yet prints **value unavailable**. List three possible explanations and additional info needed to distinguish them: scope lifetime ended, variable optimized out, storage location undescribed, or runtime data unreadable. Why should a tool never silently fill "0" when it cannot find a variable?

### Exercise 4 — Debug Metadata From the Wrong Version

A system receives a crash reporting **module-Z + 0x0300**, build ID **b42**; the symbol store only holds **b41**. Draft an interim report containing:

- **Established evidence:** module, offset, build ID.
- **Inconclusive information:** specific function name, source line.
- **Next steps:** locate debug info matching **b42**, verify running artifact and source revision.

### Exercise 5 — Designing Source-to-Execution Mapping for an Interpreter

You are building a bytecode machine with instructions **LOAD, ADD, JUMP, CALL, RETURN**. Propose:

1. Table structure for **(function, offset) → (file, line, column)**.
2. How to represent multiple offsets sharing one source line.
3. How to preserve source line info when a call is inlined.
4. How to verify matching versions between bytecode and mapping table.
5. How to display an error if mapping is absent, yet offset and module name remain.

**Evaluation criteria:** A sound answer must separate **execution coordinates, source coordinates, artifact identity, and state at observation time**. Do not assume one line always emits one instruction.

## 16. Summary Checklist

Before trusting a function name or source line returned by a diagnostic tool, ask yourself:

1. **Where was the actual event observed?** Machine-code PC, bytecode PC, AST node, return address, or profiler sample?
2. **Which artifact and build does the event belong to?** Is the actually loaded module positively identified?
3. **Which metadata was used?** Line table, source map, symbols, variable/type info, or unwind info?
4. **Is the location conversion accurate?** Were dynamic loading, relative addresses, VM offsets, or runtime-generated code accounted for?
5. **Is the source-to-execution relationship unique?** Are there inlining, optimization, generated code, or non-emitting lines?
6. **What is the tool presenting as fact vs. inference?** Are any variables or frames unrecoverable?
7. **Is there sufficient independent evidence for root-cause diagnosis?** Are logs, traces, inputs, state, and metrics consistent?

**Debug information and source-to-execution mapping build a bridge between two viewpoints:** the developer's view of *program structure* and the runtime's view of *instruction locations, state, and events*. That bridge is helpful when **artifact, version, context, and mapping limits** are respected. Understanding these principles allows debugging and analyzing software independently of any programming language.
