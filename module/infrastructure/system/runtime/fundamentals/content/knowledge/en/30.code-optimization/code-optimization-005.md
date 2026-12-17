# Call Inlining and Its Effect on Observable Call Chains

## Learning Objectives

In the **Code Optimization** chapter of **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes**, this lesson enables you to:

1. Explain function inlining and distinguish it from merely declaring a function `inline` or hinting the compiler to prefer inlining.
2. Describe how a compiler or JIT substitutes a function body at a call site and the conditions influencing that decision.
3. Distinguish physical machine call frames from logical frames displayed by debuggers, profilers, or stack traces.
4. Understand how inlining affects stack traces, debugging, profiling, exceptions, stack unwinding, and instrumentation.
5. Recognize the benefits of reduced call overhead and follow-on optimizations, alongside costs in code size, instruction cache, register pressure, and compile time.
6. Distinguish inlining from tail-call optimization, devirtualization, and inline caching.
7. Evaluate module boundaries, dynamic libraries, ABIs, and observability under interprocedural optimization.
8. Verify effectiveness using benchmarks and appropriate observability tools.

> **Scope:** "Runtime" in this module refers to the execution environment of **programs and software in general**, independent of any specific programming language. Inlining can be performed by a compiler ahead of binary generation, a linker during cross-module optimization, or a JIT at runtime. Exact syntax and observability depend on the compiler, runtime, object format, debug information, and tooling.

## 1. What Does a Function Call Create?

A function call normally creates an execution boundary between caller and callee. Conceptually, when a caller invokes a callee, the program must:

- Pass arguments according to the calling convention.
- Transfer control to the callee's code.
- Set up execution state, typically including a return address and part of a call frame.
- Execute the function body.
- Return a result or propagate an error state.
- Restore state and resume at the location after the call.

Not every call requires constructing a full stack frame. Compilers may pass values in registers, omit frame pointers, reuse stack slots, or transform calls into other forms. Nevertheless, the call boundary remains a key boundary in source models and observability tools.

Example:

~~~text
main()
  -> calculate()
       -> validate()
       -> compute()
  -> display()
~~~

This chain describes logical call relationships. At runtime, the program may create corresponding stack frames, though optimizations can cause certain frames not to exist physically.

## 2. What Is Inlining?

**Function inlining** is an optimization in which the compiler replaces a function call with the body of the called function directly at the call site after applying necessary transformations.

Before inlining:

~~~text
function calculate_total(x):
    return normalize(x) + tax(x)

function normalize(x):
    return x * 2
~~~

After inlining `normalize` at the call site:

~~~text
function calculate_total(x):
    return (x * 2) + tax(x)
~~~

This is a conceptual illustration. The compiler may retain checks, type conversions, debug metadata, or fallback paths. Inlining is not simply pasting verbatim source code into the call site.

### What Is a Call Site?

A call site is the location in a program where a call originates. The same function can be called from multiple distinct call sites:

~~~text
parse_request():
    parse_header()       // call site A
    parse_payload()      // call site B

reload_config():
    parse_header()       // call site C
~~~

The compiler might inline the function at A while keeping an actual call at C. Decisions are made per call site based on local benefits and constraints.

## 3. Inlining Differs from the `inline` Keyword or Hint

In some languages, a keyword or annotation named `inline` expresses a hint, constraint, or language linkage rule associated with a function. It does not automatically guarantee the compiler will substitute the body at every call site.

Distinguish among:

- **Inline request/hint:** the author suggests or permits the compiler to inline.
- **Inlining decision:** the compiler actually decides to substitute the body at a call site.
- **Inline expansion:** the callee body is expanded into the caller's code.
- **Inline metadata:** debug or runtime data enabling tools to reconstruct logical frames after optimization.

A compiler may decline to inline despite a hint because the function is too large, recursive, unsuitable, or causes excessive code growth. Conversely, a compiler may automatically inline a function even without an `inline` keyword in source.

Thus, inspecting source code or annotations alone is not enough to conclude a binary inlined a call. Check optimization reports, assembly, disassembly, or profiler output.

## 4. How Inlining Changes Control Flow

Before optimization, the caller transfers control to a separate code address for the callee and returns when the function finishes.

~~~mermaid
flowchart TD
    A["Caller"] --> B["Call callee"]
    B --> C["Callee body"]
    C --> D["Return"]
    D --> E["Caller resumes"]
~~~

After inlining, the callee body resides directly within the caller's execution flow:

~~~mermaid
flowchart TD
    A["Caller"] --> B["Inline-expanded body"]
    B --> C["Caller resumes"]
~~~

This can eliminate:

- Some call/return operations.
- Some argument passing and frame setup.
- Some control-flow branches to function addresses.
- Boundaries preventing the compiler from seeing relationships between input values and computations inside the callee.

Inlining often yields value beyond saving a call instruction. Once the callee body appears inside the caller, the optimizer can simplify expressions, eliminate branches, propagate constants, and remove intermediate data.

## 5. Why Can Inlining Speed Up Execution?

### Reducing Call Boundary Overhead

For very small, frequently called functions, call overhead can represent a significant share of actual work. Inlining can remove part of that overhead.

### Expanding Optimization Opportunities

When the compiler sees both caller and callee within a single optimization scope, it can perform:

- Constant propagation: passing known constants into the callee body.
- Dead-code elimination: removing branches or computations no longer needed.
- Common subexpression elimination: reusing previously computed expressions.
- Scalar replacement: replacing small objects with individual scalar values when appropriate.
- Loop optimization: moving computations into or out of loops.
- Branch simplification: removing known conditions.

Example:

~~~text
caller:
    result = is_positive(5)

is_positive(value):
    return value > 0
~~~

After inlining and constant folding, the result can collapse to `true` without executing a separate function call.

### Eliminating Abstraction Overhead

An API may be structured into many small functions for separation of concerns. If each function merely checks a condition or forwards a value, call overhead can become noticeable on hot paths. Inlining preserves readable API structure while exposing the implementation to the optimizer.

However, compilers do not necessarily inline every abstraction layer; measure whether the abstraction actually sits on a hot path.

## 6. Inlining Can Slow a Program Down

Inlining is not free. Duplicating a function body across many call sites increases code size.

Costs can include:

- **Code bloat:** larger binaries or generated code regions.
- **Instruction-cache pressure:** more code must fit in the instruction cache.
- **Instruction TLB pressure:** increased pressure on the code translation lookaside buffer.
- **Register pressure:** more simultaneously live values, potentially increasing stack spills.
- **Compile-time cost:** the optimizer processes larger code regions.
- **Branch layout changes:** code layout and branch prediction may degrade.
- **Debug complexity:** source and machine code become harder to correlate.

If a large function is inlined at hundreds of call sites, call-overhead savings may be outweighed by code footprint growth and cache misses.

### A Trade-Off Example

Suppose a utility function has a 40-instruction body and is invoked at 100 call sites. Inlining everywhere can add substantial code size. If the function runs rarely, duplicating that code is likely not worthwhile.

Conversely, a 2–3 instruction function inside a very hot loop can benefit clearly from inlining and constant propagation.

There is no universal function-size threshold. Compilers use heuristics weighing estimated instruction counts, call-site frequency, profiles, optimization level, and code-growth budgets.

## 7. Inlining and Physical Call Frames

The physical call stack represents the actual frames or call states traversed by the runtime/OS during stack walking.

Before inlining:

~~~text
Physical call stack:
    main
      calculate_total
        normalize
~~~

After inlining `normalize` into `calculate_total`:

~~~text
Physical call stack:
    main
      calculate_total
~~~

At the machine-code level, there is no longer a separate call to `normalize` at that call site, so no separate physical frame exists for that call.

That does not mean program logic lacks `normalize`. Debug metadata can preserve information allowing tools to display a logical inline frame as if the function were still called.

### Physical Frames vs. Logical Frames

| Concept | Meaning |
| --- | --- |
| **Physical frame** | Actual frame or call state reconstructed by a stack walker from stack, registers, and code |
| **Logical frame** | Source-level or execution-model frame reconstructed via debug metadata or runtime support |
| **Inline frame** | Logical frame representing a function that was inlined into another function |

A stack trace may display multiple logical frames even with fewer physical frames. Other tools may display only physical frames.

## 8. Impact on Stack Traces

Inlining can make stack traces differ from the call chain developers expect from source code.

Source example:

~~~text
main
  -> handle_request
       -> validate
            -> parse_field
~~~

If `validate` and `parse_field` are inlined, a stack trace without debug metadata may show only:

~~~text
main
  -> handle_request
~~~

If debug information retains inline call-site metadata, a debugger or symbolizer can reconstruct:

~~~text
main
  -> handle_request
       -> validate [inlined]
            -> parse_field [inlined]
~~~

### Why Can Stack Traces Differ Across Builds?

- Debug builds may disable or restrict inlining.
- Release builds typically enable stronger optimizations.
- Debug information may preserve or strip inline metadata.
- Symbol stripping can remove names or source details.
- The runtime may use its own stack walker.
- JIT compilation can alter code over time and based on profiles.

Consequently, two builds from the same source can produce different stack traces. This does not automatically prove different business control flow.

## 9. Impact on Debuggers and Source Stepping

When a function is inlined, the debugger no longer has a conventional call instruction to step into. Still, debug metadata can map machine-code ranges to source lines and inline call sites.

A debugger can:

- Display inlined functions in the call stack.
- Allow stepping into logical inline frames.
- Show local variables held in registers or eliminated by optimization.
- Report that a variable no longer has a single physical location.
- Jump across multiple source lines that were merged or optimized.

### Why Can Step-Over / Step-Into Behave Unexpectedly?

An inlined function may lack a call instruction. The debugger relies on debug metadata to simulate step-into behavior. If metadata is incomplete, stepping may skip through the body or display unintuitive positions.

In optimized builds, one source line can correspond to multiple code regions, or one code region can represent multiple source expressions. Thus, source stepping is not always a linear walk in source order.

## 10. Impact on Profilers and Attribution

Profilers can sample instruction pointers or stacks to identify CPU-consuming code.

Inlining places an inlined function's instructions inside the caller's code range. If a profiler relies solely on machine-code addresses without inline metadata, costs may be attributed to the caller without showing the callee as a separate frame.

If the profiler reads debug info or JIT metadata, it can split samples into logical inline frames.

### Two Attribution Outcomes Can Differ

| Display Mode | Result |
| --- | --- |
| Physical frames only | Samples are attributed to the caller containing the inlined code |
| Inline-aware symbolization | Samples can be attributed to the logical inlined callee |

When comparing profiles between two builds, check whether the profiler supports inline frames. Without support, a function disappearing from the call tree may simply have been inlined, not stopped consuming CPU.

### Inclusive and Exclusive Time

Inlining can also alter how inclusive and exclusive times appear. An inline-aware tool can attribute time to both caller and logical callee; a physical-stack-only tool assigns all samples to the caller's code region.

Do not sum inclusive times across frames as if they were independent; a single sample can be counted at multiple levels along the same call chain.

## 11. Exceptions, Stack Unwinding, and Error Handling

In runtimes with exceptions or unwinding mechanisms, the call stack is commonly walked to locate handlers, execute cleanups, or reconstruct exit state.

Inlining alters the physical shape of the call stack, yet the compiler and runtime must preserve language or ABI semantics:

- Exceptions must reach the proper handler per language rules.
- Cleanups/destructors/finally blocks must run in the proper order.
- Stack unwinding must traverse optimized code regions accurately.
- Debuggers and crash reporters may need logical inline frames to explain failures.

Inlining never permits the compiler to omit cleanup or alter observable error behavior under the language contract. It changes only code representation and execution mechanics.

### Unwind Metadata

Some platforms rely on unwind metadata to describe how to restore registers and stack state at code addresses. Compilers must emit accurate metadata for optimized code so exception unwinding, profilers, and debuggers can walk the stack.

Inline metadata and unwind metadata serve different purposes:

- Unwind metadata reconstructs state across physical frames.
- Inline debug metadata reconstructs logical frames that were inlined.

Do not treat the two metadata types as identical.

## 12. Inlining and Runtime Call-Chain Inspection

Systems observe call chains in various ways:

- Stack traces captured by a stack walker.
- Sampling profilers.
- Tracing instrumentation at function entry/exit.
- Hooks or interposition at symbol boundaries.
- Crash dumps and postmortem symbolization.
- APIs allowing applications to query callers or the current stack.

Inlining can alter the results of these mechanisms:

1. An inlined function no longer has a dedicated machine call entry/exit at that call site.
2. Hooks attached to a symbol or function address may miss inlined paths.
3. Physical stack traces may omit the callee.
4. Profilers may attribute code to the caller without inline metadata support.
5. The runtime can reconstruct logical frames if appropriate metadata exists.

### Is the Call Chain Always a Stable API?

Typically, a call stack is treated as diagnostic data rather than a business contract. If a program inspects caller names or stack depth to make access-control decisions, behavior may vary between optimized and debug builds.

Some platforms offer stack-inspection or caller-introspection APIs with defined semantics. When using them, recognize that compilers can inline, eliminate frames, or transform call chains, and use platform-supported annotations or no-inline attributes if the contract truly requires preserving the boundary.

Never rely on stack-trace strings as a stable caller identity when explicit context or identity passing is available.

## 13. Instrumentation, Tracing, and Profiling Hooks

Instrumentation can be attached at:

- Source level via wrappers or decorators.
- Compiler passes or instrumentation passes.
- Function entry/exit in binaries.
- Symbol boundaries via linker/loader or dynamic interposition.
- Runtime/JIT method events.
- Instruction-pointer sampling.

If a function is inlined, instrumentation attached solely at function entry may no longer run at every call site. Depending on the compiler, instrumentation may:

- Prevent inlining.
- Be inserted into every inline expansion.
- Be placed in a shared code region.
- Measure only remaining non-inlined calls.
- Rely on metadata to reconstruct logical calls.

This is why benchmarks run under profilers or sanitizers can yield different binaries and performance from production builds. Know how instrumentation alters optimization decisions.

### Dynamic Symbol Hooks Do Not Always Catch Inline Calls

If a tool overrides or intercepts an exported symbol, calls inlined into a caller may not pass through that symbol. Hooks observe only actual remaining calls or paths crossing the symbol boundary.

To observe every logical invocation, use compiler/runtime instrumentation or explicit telemetry APIs rather than relying solely on dynamic symbol hooks.

## 14. Inlining and Library Boundaries

Inlining is easiest when the compiler can see the callee body at optimization time. When caller and callee live in separate translation units or modules, interprocedural optimization mechanisms are required.

Common mechanisms include:

- Link-time optimization (LTO).
- Whole-program optimization.
- Profile-guided optimization (PGO).
- JIT compilation when the runtime observes code and profiles.
- Module/package-level optimization in certain toolchains.

### Why Do Shared Library Boundaries Often Limit Inlining?

A separately built caller may know only the library's symbols and ABI, lacking the function body. Because the dynamic loader resolves symbols at runtime, the compiler cannot always copy code from a shared library into a caller at build time.

Mechanisms that extend optimization across boundaries include:

- LTO when intermediate representation is available and cross-module optimization is permitted.
- Headers or module interfaces exposing function bodies.
- PGO guiding which call sites merit optimization.
- JIT or runtime specialization inlining after observing actual runtime targets.

Inlining across module boundaries can increase coupling to implementations and requires careful versioning and ABI management.

## 15. Inlining in JIT Runtimes

In JIT-enabled runtimes, inlining can occur after execution has started:

1. The runtime profiles call counts and targets.
2. The JIT identifies hot call sites or dominant targets.
3. The JIT generates an inlined code version.
4. The new code is activated.
5. If assumptions cease to hold, the runtime can deoptimize or revert to general code.

### Guards and Deoptimization

A JIT can inline a polymorphic call site assuming the target is usually one concrete implementation. It inserts a guard checking the target. If the guard fails, the runtime transitions to a general path or deoptimization.

This leverages real runtime profiles but introduces requirements:

- Guards must validate the exact assumption.
- Deoptimization must restore necessary logical state.
- Stack traces must reconstruct appropriate logical frames.
- Debuggers and profilers must understand code versions and inline metadata.

### Inlining Is Not Inline Caching

These two concepts are related yet distinct:

- **Inlining:** embedding the callee body at the call site.
- **Inline cache:** storing previously seen target information at a call site to speed up dispatch, common in dynamic runtimes.

A JIT can use an inline cache to identify a target and then inline that target. However, an inline cache by itself does not mean the callee body was expanded into the caller.

## 16. Factors Influencing Compiler Inlining Decisions

Compilers may evaluate:

- Callee body size.
- Number of call sites.
- Call frequency from profiles.
- Whether the call site sits inside a hot loop.
- Whether the callee can be resolved at compile time.
- Whether the function is recursive or has complex branching.
- Estimated register and code-size costs.
- Optimization level and code-growth limits.
- Module boundaries and IR/source visibility.
- Debug, sanitizer, or instrumentation modes.

Typically favorable cases:

- Small, frequently called functions.
- Simple wrappers or accessors.
- Callees statically known at compile time.
- Calls inside hot loops.
- Cases where inlining eliminates subsequent branches or computations.

Typically unfavorable cases:

- Large functions or ones with many cold branches.
- Rarely executed call sites.
- Inlining that sharply raises register pressure.
- Recursive functions that cannot be bounded cleanly.
- Dynamically resolved callees without runtime specialization.
- Code growth exceeding budget.

These are heuristics, not universal laws. Two compilers or two versions of the same compiler may make different decisions.

## 17. Inlining, Devirtualization, and Specialization

Inlining frequently works in tandem with other optimizations.

### Devirtualization

Devirtualization turns an indirect/virtual call into a direct call when the compiler or runtime can determine the target safely.

Once the target is known, the compiler can inline its body. Thus, devirtualization often paves the way for inlining.

### Specialization

Specialization generates an optimized code version for a specific data type, parameter, or condition. That specialized version can be inlined into the caller to eliminate generic checks.

### Constant Propagation

If arguments are known at the call site, post-inlining constant propagation replaces parameters with constants and eliminates unreachable branches.

~~~mermaid
flowchart TD
    A["Call site"] --> B["Devirtualization if possible"]
    B --> C["Resolve callee"]
    C --> D["Inlining"]
    D --> E["Constant propagation / dead-code elimination"]
    E --> F["Optimized code"]
~~~

Not all indirect calls can be devirtualized; targets may vary or safety may be unprovable. Runtimes can use guards and fallbacks when optimizing from profiles.

## 18. Inlining Differs from Tail-Call Optimization

**Tail-call optimization (TCO)** optimizes a call in the final position of a function where the caller has no remaining work after the callee returns. The compiler/runtime can reuse the caller's frame or transfer control without growing the call stack normally.

Comparison:

| Optimization | Primary Action | Call-Chain Effect |
| --- | --- | --- |
| **Inlining** | Replaces call with callee body at call site | Callee may lose a separate physical frame |
| **Tail-call optimization** | Reuses or drops caller frame when transferring to callee | Caller may disappear from physical stack |
| **Devirtualization** | Resolves target of an indirect call | Can enable direct calls or inlining |

A tail call need not be inlined, and an inlined call need not be a tail call. Both can make stack traces diverge from source call chains, through different mechanisms.

## 19. Recursion and Inlining Limits

Recursive functions call themselves directly or via cyclic call chains. Unbounded expansion would prevent generating finite code.

Compilers may:

- Decline to inline recursive calls.
- Inline up to a finite depth and keep an actual call deeper down.
- Transform tail recursion into a loop when proven equivalent.
- Use specialization or partial inlining.

Partial inlining can also occur in functions with hot/cold splits: the compiler inlines the hot path into the caller while leaving the cold path in a separate function.

Therefore, seeing a function inlined at some frames does not mean all recursive calls or all paths were eliminated.

## 20. When Should You Not Rely on Physical Call Chains?

Do not use the physical stack as a stable identifier because:

- Inlining can eliminate frames.
- Tail-call optimization can remove caller frames.
- Compilers can omit frame pointers or alter stack layouts.
- JITs can swap code versions.
- Symbol stripping removes names.
- Async/await or continuations can decouple logical flow from the active thread stack.
- Signals, exceptions, and unwinding can expose different stack views over time.

If you need to know who called an API, pass explicit context or caller identity. For tracing, use trace/span IDs. For authorization, use an authenticated security context rather than checking function names on the stack.

Stack-inspection APIs can serve diagnostic or compatibility needs, while accepting the constraints of optimizations and metadata.

## 21. Verifying Inlining in Binaries

Do not infer inlining solely from source code or execution time.

Ways to verify:

1. Enable compiler optimization reports to inspect inline decisions.
2. Inspect intermediate representation if the toolchain exposes it.
3. Disassemble code around the call site.
4. Check whether a call instruction to the symbol remains.
5. Inspect debug information for inline call-site metadata.
6. Use a profiler capable of displaying inline frames.
7. Compare builds with an optimization toggled under controlled benchmarks.

### Caution When Reading Assembly

Not seeing a call instruction to a function is not proof it was inlined. The compiler may also have:

- Eliminated the entire call because its result was unused.
- Transformed the call into a jump or tail call.
- Substituted an intrinsic or special instruction.
- Fused multiple computations.
- Selected a different implementation.

Combine optimization reports, disassembly, and debug metadata.

## 22. Measuring Effectiveness

A useful benchmark answers both questions:

- Did inlining lower hot-path cost?
- Did code growth and cache pressure slow down the overall workload?

Measure:

| Metric | Purpose |
| --- | --- |
| **Throughput** | Operations completed per unit of time |
| **Latency P50/P95/P99** | Distribution of completion times |
| **CPU cycles / instruction count** | CPU execution cost |
| **Branch misses** | Branch prediction quality |
| **Instruction-cache misses** | Pressure on the instruction cache |
| **Instruction TLB misses** | Code address-translation pressure |
| **Code size / text size** | Growth of code footprint |
| **Register spills** | Values pushed to stack due to register scarcity |
| **Compile time** | Build cost |
| **Profile attribution** | How profilers assign time to inline frames |

### Controlled Benchmarking

- Use identical inputs and workloads.
- Run long enough to reduce startup noise.
- Measure both hot paths and overall workload.
- Hold compiler version, optimization flags, and test hardware constant.
- Control CPU frequency, thermal throttling, and background load where possible.
- Do not let profilers or sanitizers affect one build and not the other.
- Repeat runs and examine distributions rather than a single number.

A microbenchmark testing one tiny function may show inlining wins, while a real workload slows down due to expanded code footprint or altered cache behavior.

## 23. Practical Examples

### Example A — Accessor Function in a Hot Loop

An accessor merely returns an object field and is called millions of times. Inlining removes call overhead, lets the compiler keep values in registers, and optimizes the loop.

If the accessor lies outside hot paths, gains may be negligible.

### Example B — Large Function Over-Inlined

A multi-branch processing function is called from many locations. Inlining everywhere swells the `.text` section, increases instruction-cache misses, and degrades overall performance.

The compiler may cap code growth, inline only the hot path, or retain the call boundary.

### Example C — Missing Function in a Stack Trace

Source has A calling B, and B calling C. The release build inlines B and C into A. A crash stack shows only A. The debug build disables inlining so the stack trace shows A, B, and C.

If the release binary retains inline debug metadata, a symbolizer can rebuild logical frames. Otherwise, the source call chain cannot be fully recovered from the physical stack.

### Example D — Hook Misses Calls

A tool intercepts a helper function symbol in a shared library. Callers were built with LTO and inlined the helper into their own code. Those paths bypass the exported symbol, so the hook never sees the inlined invocations.

Observing all invocations requires compiler/runtime instrumentation or an intentionally preserved API boundary.

### Example E — JIT Inlines a Dominant Target

A call site initially invokes multiple implementations. Profiles show nearly all requests hit one target. The JIT inserts a guard and inlines the dominant target; if another target appears, the runtime falls back or deoptimizes.

Profilers must understand code versions and inline metadata for accurate attribution.

## 24. Practical Guidelines

1. **Measure before forcing inlining:** verify the call site actually lies on a hot path.
2. **Distinguish hints from results:** check optimization reports or binaries to see what the compiler did.
3. **Balance call overhead and code size:** avoid inlining large functions broadly just to cut call counts.
4. **Watch cache and register pressure:** measure instruction-cache misses, code size, and register spills.
5. **Understand physical vs. logical frames:** stack traces may require inline metadata to reconstruct source call chains.
6. **Use inline-aware profilers:** avoid misreading callees missing from physical call trees.
7. **Preserve unwind semantics:** exceptions, cleanups, and stack walking must honor runtime/ABI contracts.
8. **Be mindful of hooks/interposition:** inlined calls can bypass symbol boundaries observed by hooks.
9. **Account for module boundaries:** LTO, PGO, and JIT can expand inlining while increasing coupling and code growth.
10. **Distinguish related optimizations:** inlining, devirtualization, inline caching, and tail-call optimization are not the same thing.
11. **Do not use stacks as security identities:** pass explicit context and identity.
12. **Benchmark real workloads:** inspect throughput, tail latency, code footprint, and compile costs.

## 25. Self-Check Exercises

**Question 1.** What is function inlining?

**Hint:** The compiler replaces a call with the callee's body at the call site after applying required transformations.

**Question 2.** Does the `inline` keyword guarantee the compiler will inline every call?

**Hint:** Not necessarily. It may be a hint or language rule; actual decisions depend on the compiler, call site, and optimization constraints.

**Question 3.** Why can inlining enable optimizations beyond removing a single call instruction?

**Hint:** Seeing caller and callee together lets the compiler propagate constants, prune branches, eliminate computations, and optimize data across function boundaries.

**Question 4.** Why can excessive inlining slow a program down?

**Hint:** Code bloat increases instruction-cache/ITLB pressure, register pressure, and branch effects, and can cause register spills.

**Question 5.** Why might a stack trace omit a function present in source?

**Hint:** The function may have been inlined and have no physical frame; debug metadata may or may not reconstruct the logical inline frame.

**Question 6.** How do physical frames and logical inline frames differ?

**Hint:** Physical frames reflect actual runtime call states; logical inline frames are reconstructed by debuggers/symbolizers from metadata to represent the source call chain.

**Question 7.** How does inlining differ from tail-call optimization?

**Hint:** Inlining substitutes the callee body at the call site; TCO drops or reuses the caller's frame when the call is in tail position.

**Question 8.** Why might a dynamic symbol hook miss an inlined call?

**Hint:** Inlined code executes inside the caller without crossing the symbol boundary intercepted by the hook.

**Question 9.** What should be measured besides call instruction counts when evaluating inlining?

**Hint:** Throughput, latency, CPU cycles, branch/cache misses, code size, register spills, compile time, and profiler attribution.

## 26. Summary

**Inlining** replaces a function call with the callee's body at a call site. It can lower call overhead and unlock constant propagation, dead-code elimination, or specialization. However, inlining also increases code size, instruction-cache pressure, register pressure, and compilation costs; compilers decide per call site and may decline inline hints.

Inlining reshapes physical call-frame boundaries. Stack traces, debuggers, profilers, unwinders, and instrumentation may require metadata to reconstruct logical inline frames; otherwise, source functions can vanish from observed call chains. **Physical call chains are not always a complete mirror of logical call chains.** Distinguish inlining from tail-call optimization, devirtualization, and inline caching; verify with optimization reports, binaries, and real-workload benchmarks before concluding effectiveness.
