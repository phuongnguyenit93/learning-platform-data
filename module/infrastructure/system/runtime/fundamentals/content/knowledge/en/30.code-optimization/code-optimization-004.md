# Tiered Compilation and Switching Between Code Versions

## 1. Why Does a Runtime Need Multiple Code Versions?

A program can start running immediately via a simple execution path, and then frequently executed parts can be optimized to run faster. A runtime can start with interpretation or baseline code, gather data on actual runtime behavior, and recompile heavily used code with a higher-optimization tier.

This process is called **tiered compilation**. Each tier produces a code version with different compilation costs and optimization levels. The runtime selects the version suited to the program's current state:

- Initial execution paths need fast startup and low preparation cost.
- Frequently executed paths need reduced execution cost.
- Paths with stable behavior can be specialized using observed data.
- When optimization assumptions no longer hold, the runtime must fall back to a general version or recompile.

Thus, optimization is not merely generating faster machine code. The runtime must also manage **multiple coexisting code versions**, determine which version to invoke next, and safely transition in-flight executions.

In the **RUNTIME_FUNDAMENTALS** module, "runtime" refers to the runtime of **programs and software in general**, independent of any specific programming language. Tiered compilation can appear in application VMs, emulators, query processors, expression engines, binary translators, or execution systems capable of dynamic code generation.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Explain why runtimes use multiple execution and compilation tiers.
2. Distinguish between an interpreter, a baseline compiler, and an optimizing compiler.
3. Understand profiling, hotness, and how runtimes select code segments for optimization.
4. Distinguish tier-up, on-stack replacement, and deoptimization.
5. Explain speculative optimization, guards, and code invalidation.
6. Describe how runtimes switch among existing code versions.
7. Understand the roles of safepoints, stack maps, metadata, and the code cache.
8. Identify trade-offs among startup latency, compilation cost, and steady-state performance.

## 2. What Is Tiered Compilation?

Tiered compilation is a strategy for generating and using multiple executable forms of the same program unit. Each form is produced by a tier with distinct goals.

A conceptual model:

~~~text
          Program / intermediate representation
                       |
                       v
                 Interpreter
                       |
               Collect profile
                       |
                       v
               Baseline compiler
                       |
               Collect profile
                       |
                       v
              Optimizing compiler
                       |
                       v
                Optimized code
~~~

This is a common example rather than a mandatory architecture. A runtime may have two tiers, more than three tiers, or start directly with a baseline compiler. Some systems compile by basic block, trace, function, or query rather than traditional function units.

### 2.1. Why Not Optimize Everything Up Front?

Deep optimization takes CPU time, memory, and analysis effort. If a code segment runs only once, compilation cost can outweigh the execution time saved by running optimized code.

Conversely, a segment called millions of times warrants investing in analysis and compilation. The runtime uses execution data to focus compilation effort where it is likely to pay off.

### 2.2. Each Tier Optimizes a Different Goal

- Early tiers prioritize startup time and simplicity.
- Intermediate tiers prioritize relatively fast machine code at moderate compile cost.
- High-optimization tiers prioritize long-term performance, leveraging profiles and specialized assumptions.

### 2.3. Not Everything Needs to Tier Up

Rarely executed code can remain in a lower tier. The runtime promotes tiers only when expected benefits exceed compilation and version-management costs.

## 3. Initial Execution Modes

Before optimizing, a runtime needs a way to execute the program.

### 3.1. Interpreter

An interpreter reads program operations or instructions, decodes their meaning, and runs corresponding routines. This enables quick startup, straightforward state control, and suitability for colder paths.

Costs can include:

- Instruction fetch and decode.
- Dispatching to execution routines.
- State or type checks.
- Updating the program counter and runtime state.
- Converting between intermediate representation and runtime data.

### 3.2. Baseline Compilation

A baseline compiler generates executable code quickly with minimal optimization analysis. The goal is to cut interpreter overhead while keeping compile cost low.

Baseline code typically retains many checks and little specialization. It may use simple register allocation, minimal inlining, and less control-flow analysis than higher optimizing tiers.

### 3.3. Ahead-of-Time Code

Some programs already have machine code generated before execution. A runtime can still use multiple versions if the system supports profile-guided optimization, dynamic recompilation, or runtime code replacement.

### 3.4. Not Every Runtime Has an Interpreter

A query engine may start with a simple execution plan and then compile hot operators. An emulator may interpret certain instructions and translate hot blocks to host code. An expression evaluator may evaluate directly before generating specialized code. The shared principle is having multiple tiers with different costs and optimization levels.

## 4. Profiling and Hotness

The runtime needs to know which parts are worth optimizing. **Profiling** gathers information on execution behavior; **hotness** measures how heavily a unit of code is used or consumes resources.

Collected data may include:

- Invocation counts of functions or operations.
- Loop iteration counts.
- Frequently taken branches.
- Frequently observed data types or shapes.
- Common indirect call targets.
- Field or structure access frequencies.
- CPU time and execution counts.
- Common exit paths, exceptions, or cache misses.

### 4.1. Invocation Counters

A counter can increment each time a code unit is invoked. Once it exceeds a threshold, the runtime considers compiling the next tier.

### 4.2. Back-Edge Counters

A loop can become hot even if its enclosing function is called only a few times. The runtime can count backward branches to the loop header to detect hot loops needing optimization.

### 4.3. Sampling

Rather than counting every execution, a runtime can sample periodically to estimate where the CPU spends time. Sampling lowers overhead, though profiles may miss rare events.

### 4.4. Profiles Can Be Skewed

Profiles collected from an earlier workload may not represent future data. A program might process data type A during startup and later switch to type B; optimizations tailored to A may no longer fit.

### 4.5. Profiling Also Has Cost

Counters, instrumentation, and sampling consume CPU and memory and can influence timing. Runtimes must balance detail against overhead and may reduce or stop profiling once sufficient data is collected.

## 5. From Profile to Tier-Up Decision

Runtimes typically apply a policy to decide when to recompile.

Factors may include:

- Has hotness crossed the threshold?
- Does the code segment have enough profile data to optimize?
- What is the estimated compilation cost?
- Is there sufficient space in the code cache?
- Will the workload run long enough to amortize the cost?
- Is the unit already being compiled or replaced?
- Is the profile stable or shifting rapidly?

### 5.1. Fixed Thresholds

A simple runtime may compile when invocation counts cross a fixed threshold. This is easy to implement, though it does not fully reflect function size, compilation cost, or expected benefit.

### 5.2. Adaptive Thresholds

Runtimes can adjust thresholds based on startup time, system load, profiles, code size, and compilation history. Short-lived workloads may need higher thresholds to avoid wasted compilation; long-running workloads can justify deeper investment.

### 5.3. Tiering Policy as an Economic Decision

Tier-up can be viewed as an investment: pay compilation cost now to save execution time later. If expected savings will not repay the cost, the runtime should stay on the current version.

### 5.4. Deferring or Rejecting Compilation

When CPU or the code cache is under pressure, the runtime can defer compilation. Not every hot segment must be promoted simultaneously.

## 6. Baseline Compilers vs. Optimizing Compilers

These two compilation tiers typically differ in analysis depth and degree of specialization.

| Aspect | Baseline Compiler | Optimizing Compiler |
| --- | --- | --- |
| Goal | Generate code quickly | Make code run fast |
| Compile time | Low | Higher |
| Analysis | Simple | Multi-pass and deeper |
| Profiles | Often minimal usage | Typically leverages profiles |
| Generated code | General, lightly optimized | Can be specialized |
| Risk | Few dynamic assumptions | Needs guards and deoptimization when assumptions fail |

### 6.1. Baseline Code

Baseline code provides a stable execution path so the program does not wait on high-level optimization. It also serves as a fallback target when optimized code is invalidated.

### 6.2. Optimized Code

Optimized code may apply inlining, constant propagation, dead-code elimination, loop optimization, stronger register allocation, and profile-driven assumptions.

### 6.3. Not Every Optimization Helps

Excessive inlining can bloat code and increase instruction-cache pressure. Loop unrolling increases code size. Over-specialization can trigger frequent deoptimizations as data shifts.

### 6.4. Intermediate Tiers

Some runtimes place multiple tiers between baseline and top-level optimizing code. Intermediate tiers may compile faster than full optimization while generating better code than baseline, or partially optimize before profiles stabilize.

## 7. Common Techniques in Higher Tiers

An optimizing compiler can apply numerous techniques:

- **Inlining:** replacing a function call with the callee's body when beneficial.
- **Constant propagation:** propagating known values across computations.
- **Dead-code elimination:** removing operations that do not affect observable outcomes.
- **Common subexpression elimination:** reusing results of repeated expressions.
- **Loop optimization:** improving loops, reducing checks, or hoisting invariant work out of loops.
- **Register allocation:** keeping frequently accessed values in registers.
- **Devirtualization:** converting indirect calls into direct calls when justified.
- **Specialization:** generating execution paths tailored to common data types or states.

Optimizations must preserve observable behavior per the program's contract. If an optimization relies on mutable assumptions, the runtime must verify those assumptions at execution time.

## 8. Speculative Optimization and Guards

**Speculative optimization** optimizes based on an assumption suggested by a profile but not guaranteed to hold across every run.

For example, a profile indicates an indirect call site almost always targets the same object type. The compiler can emit a fast path for that common type:

~~~text
if receiverMatchesExpectedShape:
    executeSpecializedFastPath()
else:
    goToFallbackOrDeoptimize()
~~~

### 8.1. Guards

A guard is a runtime check confirming an assumption remains valid. Guards can check type, object shape, structure version, class state, call target, or other conditions.

### 8.2. Fast Path and Slow Path

If the guard succeeds, execution follows the optimized fast path. If the guard fails, the runtime switches to a general slow path or triggers deoptimization.

### 8.3. Assumptions Must Be Grounded

The compiler must not treat profile observations as absolute invariants. Without a guard or equivalent invalidation mechanism, results can become incorrect when the workload changes.

### 8.4. Guards Have Cost

Checking too many guards erodes optimization gains. Compilers must choose assumptions with sufficient payoff and place guards appropriately.

## 9. Code Versions and Code Entries

When multiple versions of the same program unit coexist, the runtime needs a mechanism to determine which version is invoked.

One model:

~~~text
Function identity
       |
       v
Entry point / dispatch cell
       |
       +----> Interpreter version
       |
       +----> Baseline version
       |
       +----> Optimized version
~~~

### 9.1. Function Identity

The logical identity of a function or code unit can outlive any individual machine-code version. It lets the runtime locate the active version and associated metadata.

### 9.2. Entry Points

An entry point or dispatch cell is an indirection through which calls pass. The runtime updates this point so subsequent calls route to the new version.

### 9.3. Code Versions

Each version can carry its own machine-code address, profile, metadata, validity state, and link to prior versions. A raw machine-code address should not be treated as a function's stable identity.

### 9.4. Old Versions May Still Be In Use

When an entry point switches to new code, stack frames already executing inside the old code may still exist. The runtime must allow old frames to finish, transition frames at safe points, or invalidate according to rules; it must never free old code immediately upon updating the entry point if execution references remain.

## 10. Tier-Up: Promoting to a Higher Optimization Tier

**Tier-up** is the transition of execution to a higher-tier version once the runtime gathers enough evidence of hotness or benefit.

Conceptual steps:

1. The runtime detects a hot code unit.
2. Current profiles and state are collected.
3. The optimizing compiler builds a new version.
4. The runtime verifies code and metadata are ready.
5. The entry point switches to the new version.
6. Subsequent calls use the new version.
7. Active frames are handled per the version-transition policy.

### 10.1. Compilation Can Run in the Background

Compilation can run on worker threads to avoid blocking application threads. Once compilation finishes, the runtime publishes the new version safely and synchronously.

### 10.2. Compilation Completion Is Not Publication

The compiler may finish generating code, yet the runtime cannot use it immediately if metadata, relocations, guards, stack maps, or memory permissions are not ready. Publication must be a controlled step.

### 10.3. Atomic Publication

Dispatch points must be updated so new calls observe a complete version. No other thread may jump into partially written code or metadata.

### 10.4. Tier-Up Need Not Transition In-Flight Frames

Some runtimes update only the entry point for future calls, letting active frames finish in the older version until return. Other runtimes use on-stack replacement to transition mid-execution at suitable points.

## 11. On-Stack Replacement (OSR)

**On-stack replacement** is a technique for transitioning an active execution mid-function or mid-loop from one code version to another without waiting for the entire call to return.

For example, a function with a long-running loop stays hot long enough to warrant optimization. The runtime can move the running loop into an optimized version at a designated transition point.

### 11.1. Why Is OSR Needed?

If only the entry point changes, a long-running function could stay in baseline code for a very long time. OSR allows the current execution itself to benefit from optimized code.

### 11.2. OSR Entry

The compiler generates an entry tailored to the transition point in the program. This entry takes the live state of the older version and converts it into the form expected by the new version.

### 11.3. State Mapping

The runtime must map:

- Current execution position.
- Live variable and register values.
- Stack frames and call state.
- Held objects or handles.
- Exception state and continuation point.

If current state cannot be represented in the new version, OSR cannot occur at that point, and the runtime must wait for another safe point or remain on the older version.

### 11.4. OSR Is Not Deoptimization

OSR typically transitions from simpler code to optimized code to improve performance. Deoptimization transitions from optimized code back to general execution when optimization assumptions no longer hold. The two directions serve different goals, even though both require state mapping.

## 12. Deoptimization: Falling Back to General Execution

**Deoptimization** is the process of exiting optimized code and restoring execution state in a more general form, typically an interpreter or baseline code.

Deoptimization can occur when:

- A guard check fails.
- Type or shape assumptions no longer hold.
- Dependency structure or version changes.
- An exception requires handling under general semantics.
- The runtime marks the code version invalid.

### 12.1. Deopt Points

The compiler designates points where, if needed, the runtime can reconstruct general execution state. Metadata at those points describes which logical values reside in registers, stack slots, constants, or reconstructible expressions.

### 12.2. Reconstructing State

The runtime uses metadata to rebuild interpreter or baseline frames. Values that were optimized, merged, or eliminated must be reconstructed so the program continues with identical semantics.

### 12.3. Deoptimization Is Not Necessarily a Program Error

A guard failure can be an entirely valid event when the workload shifts. The runtime returns to the general path to preserve correct results, and can then collect new profiles and compile another version.

### 12.4. Deoptimization Has Cost

Rebuilding frames, materializing objects, or switching states consumes CPU and can cause latency spikes. If deoptimization occurs frequently, the prior optimization may have been unsuitable.

## 13. Invalidation: Retiring Code Versions

An optimized code version may depend on external assumptions or metadata. When those conditions change, the runtime must prevent the stale version from being used where it could produce incorrect results.

Examples:

- A data structure changes shape.
- A module is replaced.
- A method is updated.
- A dependency is unloaded.
- A class or interface assumption no longer holds.

### 13.1. Dependency Tracking

The compiler or runtime records which conditions a code version depends on. When a condition changes, the runtime locates affected code versions for invalidation.

### 13.2. Mark Invalid Before Reclaiming

A version can be marked unused for new calls. However, if older frames are still executing inside it, the code and metadata must stay intact until no thread uses them.

### 13.3. Recompilation

After invalidation, the runtime can fall back to baseline or the interpreter, update profiles, and recompile with more appropriate assumptions.

### 13.4. Invalidation Is Not Immediate Deletion

Invalidation changes validity state and dispatch routing. Reclamation frees code memory once no references remain. These two steps must remain distinct.

## 14. Safepoints and Safe State-Transition Points

Runtimes often need locations where execution state can be inspected, paused, or safely transitioned. Depending on the architecture, these are commonly called **safepoints** or safe check points.

A safepoint can support:

- Deoptimization.
- Garbage collection or reference scanning.
- Debuggers and profiling.
- Thread suspension.
- Code patching or runtime state changes.
- Snapshots or consistency checks.

### 14.1. Why Can't Execution Stop at Any Arbitrary Instruction?

Between two instructions, values may be in intermediate states or metadata may be insufficient to interpret logical state. The runtime needs to know where live values reside and how to reconstruct them before transitioning.

### 14.2. Safepoint Polls

Compiled code may include check points allowing threads to detect a safepoint request. When no request is pending, the poll has minimal cost; when active, the thread enters a state where it can pause safely.

### 14.3. Safepoint Latency

If code runs for a long time without reaching a safepoint, the runtime may have to wait a long time to pause or transition state. Compilers must insert safepoints appropriately, especially in long loops.

### 14.4. Safepoints vs. OSR and Deoptimization

A safepoint is a state-synchronization point; OSR and deoptimization are version-transition operations. A runtime may use safepoints or deopt points to perform transitions, but the concepts are distinct.

## 15. Stack Maps and Compiled Code Metadata

Optimized code frequently alters how values are stored compared to the initial representation. The runtime needs metadata to interpret state at inspection or transition points.

### 15.1. Stack Maps

A stack map describes the locations of important values or references at a given point in the code. For instance, it can identify which registers or stack slots hold object references so memory management can track them.

### 15.2. Deoptimization Metadata

Deoptimization metadata specifies how to reconstruct general frames from optimized code state. A logical variable might reside in a register, constant, stack slot, or be recomputed from an expression.

### 15.3. Unwind Metadata

Unwind metadata supports walking back up the stack for exceptions, profilers, or debuggers. Optimized code may inline multiple functions, so the logical stack no longer maps one-to-one with physical frames.

### 15.4. Metadata Must Stay Synchronized with Code Versions

A new code version must never be paired with an older version's stack map or deoptimization metadata. During publication, invalidation, and reclamation, the runtime must manage code and metadata as a cohesive unit.

## 16. Inlining and Multiple Logical Frames

Inlining replaces a function call with the callee body at the call site. This reduces call overhead and unlocks further interprocedural optimizations.

### 16.1. Profile-Guided Inlining

If a call site consistently targets a specific implementation, the compiler can inline that target and insert a guard verifying the call target remains valid.

### 16.2. Inline Frames

After inlining, multiple logical functions may occupy a single physical frame. When deoptimization or a debugger needs to display the stack, the runtime reconstructs logical frames from metadata.

### 16.3. Excessive Inlining

Inlining can inflate code size, pressure the instruction cache, and lengthen compilation times. Compilers must balance local gains against whole-program code growth.

### 16.4. Deoptimization Across Inline Frames

If a guard inside an inlined function fails, the runtime may need to reconstruct multiple logical frames to resume execution in the interpreter or baseline tier. Metadata must preserve complete details for every frame.

## 17. Background Compilation and Coordination with Running Threads

Optimizing compilation can be time-consuming. Runtimes typically offload it to background workers to minimize disruption to main execution threads.

### 17.1. Concurrent Compilation

Compiler workers read code and profiles, generating machine code and metadata while the application continues executing the current version. Before publishing, the runtime checks that source code versions and dependencies remain valid.

### 17.2. Profiles Can Change During Compilation

While the compiler works, workload behavior may shift or module dependencies may be replaced. The compiler must track which profile snapshot was used and validate assumptions upon publication.

### 17.3. Stale Compilation Results

If the source code version was invalidated or a newer version was already published, an older compilation result may no longer apply. The runtime must discard, cancel, or hold it only for valid purposes rather than overwriting a newer version.

### 17.4. Publication and Memory Visibility

Running threads must observe only fully initialized versions. Updating entry points, dependency metadata, and validity flags requires proper memory synchronization so no thread sees half-constructed structures.

### 17.5. Reclaiming Old Code

After updating the entry point, the runtime must track which threads remain in old code using reference counts, epochs, safepoints, or other reclamation mechanisms. Reclaim code only when no execution path can return to it.

## 18. Code Cache and Code Memory Management

Compiled machine code is typically stored in a **code cache** or similar managed code region. The code cache has finite capacity and requires allocation, reclamation, and accounting policies.

### 18.1. Why Is the Code Cache Bounded?

- Machine code consumes memory.
- Optimized versions can be larger than baseline versions.
- Multiple versions may coexist during transitions.
- Metadata, relocations, and stubs also consume space.
- Code memory may require special access permissions.

### 18.2. Code Cache Pressure

If the cache approaches capacity, the runtime can throttle new compilations, reclaim unused code, or evict lower-value versions. Some systems fall back to lower tiers when space for optimized code runs out.

### 18.3. Eviction

Eviction removes regenerable code versions. The runtime must verify the version is no longer referenced by running threads or entry points. If needed, dispatchers update to another version before reclamation.

### 18.4. Fragmentation

Repeated allocation and freeing of variable-sized code regions can cause fragmentation. Runtimes may use separate cache regions, partition by tier, or compact code depending on design.

## 19. When Optimization Assumptions Change

Profiles only describe past observations. When workloads shift, the runtime must preserve correctness first and then regain performance.

Example:

1. A call site typically receives type A.
2. The compiler generates a fast path for A.
3. New data sends type B to the call site.
4. The guard detects the input is no longer A.
5. The runtime falls back to the slow path or deoptimizes.
6. The profile updates.
7. The compiler may build a version supporting both A and B.

### 19.1. Polymorphism

If a call site frequently encounters multiple data types or targets, the compiler can emit several specialized branches plus a general fallback. If too many cases appear, specialized optimizations may lose effectiveness.

### 19.2. Megamorphic Behavior

A call site with too many distinct call targets may be treated as megamorphic in some runtimes. In that case, single-target inlining or specialization is generally ineffective.

### 19.3. Repeated Deoptimization

If the same code version repeatedly deoptimizes, the runtime may raise optimization thresholds, reduce specialization, re-collect profiles, or stay on a general path. Repeatedly recompiling without changing strategy wastes CPU.

### 19.4. Hysteresis

A policy with hysteresis prevents constant tier upgrades and downgrades when hotness hovers near a threshold. The runtime may require sustained stability or apply separate thresholds for tier-up and tier-down.

## 20. Tier-Down and Reverting to Lower Versions

Not all transitions move upward. A runtime may downgrade tiers or revert to general code when:

- Profile shifts eliminate optimization benefits.
- Guards fail frequently.
- Dependencies are invalidated.
- The code cache is under pressure.
- Debug or instrumentation mode is needed.
- Higher tiers hit limits or detect internal errors.

### 20.1. Tier-Down vs. Deoptimization

Tier-down is a policy decision to execute future calls or a code unit at a lower tier. Deoptimization is the mechanism of restoring a specific active execution from optimized code back to general state.

### 20.2. Retaining Older Versions for Fallback

A runtime can keep baseline code available as a fallback when optimized code is invalidated, avoiding immediate recompilation delays before resuming execution.

### 20.3. Do Not Downgrade for a Single Guard Failure

A guard may fail rarely while the optimization still provides net benefit. Runtimes should re-profile frequencies and costs rather than overreacting to an isolated event.

## 21. Correctness: New Versions Must Preserve Semantics

Optimizations are only valid when observable outcomes match the original program.

Runtimes and compilers must preserve:

- Order of side effects per contract.
- Exception rules and failure points.
- Access permissions and safety checks.
- Synchronization and atomic operations.
- Memory and reference state.
- Overflow, precision, or evaluation-order rules if required by contract.
- Relationships between code versions and dependencies.

### 21.1. Reordering

Compilers may reorder operations if doing so does not alter observable behavior under the memory model and contract. Operations must not be moved across side-effect or synchronization boundaries if semantics change.

### 21.2. Speculation Requires Guards

Type or call-target assumptions may be used only if the runtime can verify or enforce those assumptions throughout the code version's valid lifetime.

### 21.3. Exceptions and Deoptimization

If optimized code triggers an error, the runtime must reconstruct the proper state and position so the exception appears exactly as in general execution. Exceptions must not be dropped or raised at contract-violating points.

### 21.4. Compiler Bugs

If a compiler generates faulty code, fallback mechanisms can assist temporary recovery but do not replace root-cause investigation. The runtime needs ways to disable faulty versions, capture diagnostics, and prevent uncontrolled recompilation of the same bug.

## 22. Security of Dynamically Generated Code

Code generated at runtime forms part of the runtime's security surface.

Principles:

- Compile only from inputs validated under the contract.
- Never execute code from untrusted sources without sandboxing or privilege controls.
- Protect the code cache and metadata from unauthorized writes.
- Enforce appropriate memory permissions, such as avoiding long-lived regions that are simultaneously writable and executable where the platform allows.
- Verify relocations, entry points, and address bounds.
- Upon unloading or invalidation, prevent stale pointers from referencing reclaimed code regions.
- Protect profiles and caches if they can influence specialization decisions.

### 22.1. Code Injection and the Code Cache

If untrusted components can write into executable code regions or alter entry points, they can hijack control flow. The code cache must be managed by trusted components and enforce memory protections.

### 22.2. Speculation and Untrusted Data

Guards and permission checks must remain intact during optimization. Never omit checks simply because profiles indicate a path is normally valid, especially across untrusted data boundaries.

### 22.3. Compiler Resource Limits

A workload could intentionally generate excessive unique code paths or expressions to exhaust the code cache and compiler. Cap compilation queues, code sizes, and version counts.

## 23. Observing and Diagnosing Tiered Execution

To understand which version the runtime executes and why performance shifts, track:

| Metric | Question Answered |
| --- | --- |
| **Code tier distribution** | How much code runs in interpreter, baseline, or optimized tiers? |
| **Compilation count** | How many compilations occurred per tier? |
| **Compilation time** | How much CPU and time did the compiler consume? |
| **Hotness threshold** | Which code units crossed promotion thresholds? |
| **Tier-up count** | How many code units were promoted? |
| **OSR count** | How many running executions transitioned versions mid-flight? |
| **Deoptimization count** | How many times did execution revert to general paths? |
| **Invalidation reason** | Which assumption or dependency caused code version invalidation? |
| **Code cache usage** | How much code memory remains, and is it fragmented? |
| **Queue delay** | How long did background compilations wait for workers? |
| **First-use latency** | Was initial execution affected by loading or compilation? |
| **Steady-state throughput** | How did throughput change after warm-up? |

### 23.1. Warm-Up

Warm-up is the period when the program collects profiles and may promote tiers. Performance differs from steady state during this phase. Benchmarks must separate startup, warm-up, and steady-state phases.

### 23.2. Compilation Overhead

Background compilation competes with the workload for CPU. Throughput can dip during warm-up even though the generated code runs faster later.

### 23.3. Deoptimization Storms

If multiple code versions deoptimize together following a dependency or profile change, the runtime can suffer latency spikes. Record reasons, code versions, and affected scope to locate the shared root cause.

### 23.4. Do Not Measure Only Code Execution Time

Total cost includes startup, profiling, compilation, dispatch, deoptimization, code cache usage, and execution time. Measuring only a single steady-state call hides the real cost of short-lived workloads.

## 24. Benchmarking and Tier Selection

To evaluate tiered compilation, measure multiple stages:

- Startup time.
- Time to first execution.
- Warm-up duration.
- Compilation CPU time.
- Steady-state latency and throughput.
- Tail latency during tier-up or deoptimization.
- Code cache and metadata memory.
- Total CPU and energy if measurable.

### 24.1. Cold Runs vs. Warm Runs

Cold runs capture initialization and loading costs. Warm runs leverage compiled code and caches. The two measurements answer different questions.

### 24.2. Short vs. Long Workloads

Deep compilation benefits long-running workloads significantly but rarely pays off for CLI tools running a few hundred milliseconds. Benchmark across realistic lifecycles.

### 24.3. Representative Profiles

Profiles from unrepresentative workloads steer compilers toward the wrong specializations. Test with varied datasets and realistic scenarios.

### 24.4. Comparing Under Identical Conditions

Hold hardware, background load, data, configurations, and cache state constant. Document tiering policies, warm-up counts, and measurement iterations.

## 25. Comprehensive Example: A Hot Function Tiers Up

Suppose a record-processing function is invoked continuously:

~~~text
Initial execution:
    interpreter executes processRecord()
    invocation counter increases

When hotness threshold is reached:
    compile baseline version
    publish baseline entry

During baseline execution:
    collect type and branch profile

When profile is useful:
    optimizing compiler builds version V2
    verify guards and metadata
    publish V2 entry

Future calls:
    dispatch to V2
~~~

### 25.1. Why Might an Active Call Not Use V2 Yet?

If the runtime updates only the entry point, active frames can continue running baseline until they return. Subsequent calls use V2. To accelerate the currently executing loop, the runtime can use OSR.

### 25.2. What If the Data Type Changes?

A guard in V2 detects data failing the assumption. The runtime can route to a slow path or deoptimize, update the profile, and build another version.

### 25.3. What If a Dependency Changes?

If V2 depends on a changed structure or interface, the runtime invalidates V2. New calls revert to baseline or the interpreter; active frames are handled safely before V2 is reclaimed.

## 26. Comprehensive Example: Runtime Processing a Query

A query engine can start with a general execution plan and then optimize hot operators:

~~~text
Query plan created
       |
       v
Generic operator execution
       |
       v
Collect row count, selectivity and value profile
       |
       v
Compile hot operator
       |
       v
Specialize filter / join / expression
       |
       v
Execute optimized operator
       |
       v
Fallback or recompile if assumptions change
~~~

### 26.1. Profiles Guide Strategy Selection

If a filter consistently discards most records, the engine can choose an appropriate operator order or data-access strategy. If data distributions change, the specialized plan may no longer be optimal.

### 26.2. Code Versions and Query Plan Versions

A query plan may have multiple physical or executable versions. When statistics shift, the engine can pick another plan for subsequent runs; in-flight queries must continue with valid plans or transition per contract.

### 26.3. Common Principles

Whether the optimization unit is a function, loop, trace, or operator, the runtime still requires profiling, compilation, version dispatch, invalidation, and state preservation mechanisms.

## 27. Common Misconceptions

**Misconception 1 — "Tiered compilation is just compiling multiple times."**  
It is a policy managing multiple code forms with distinct costs and objectives, involving profiling and version transitions.

**Misconception 2 — "Higher optimization tiers are always better."**  
Compilation cost, code size, profile skew, and deoptimization can make higher tiers counterproductive.

**Misconception 3 — "Hot code only means frequently called functions."**  
Loops, operators, traces, or execution paths can be hot even if their enclosing function is rarely called.

**Misconception 4 — "A profile guarantees future behavior matches the past."**  
Profiles are observations. Assumptions require guards or invalidation mechanisms.

**Misconception 5 — "Tier-up always replaces running code immediately."**  
A runtime may update only the entry point for future calls; OSR transitions active frames at suitable points.

**Misconception 6 — "OSR and deoptimization are the same thing."**  
OSR typically promotes execution to optimized code; deoptimization reverts to general state when needed.

**Misconception 7 — "Invalidation means freeing code immediately."**  
A code version can be blocked from new calls while still retained for active frames.

**Misconception 8 — "Once the compiler finishes, the code is ready to run."**  
Code and metadata must be complete, published with proper synchronization, and have a valid entry point.

**Misconception 9 — "A safepoint is an optimization instruction."**  
A safepoint is a state-synchronization point where the runtime performs safe inspection or transitions.

**Misconception 10 — "Inlining always reduces runtime."**  
Excessive inlining can bloat code, increase cache misses, and raise compilation costs.

**Misconception 11 — "Deoptimization means the program has a bug."**  
Guard failures can be normal runtime events; deoptimization preserves correct semantics.

**Misconception 12 — "Benchmarks only need to measure steady state."**  
Short workloads also experience startup, warm-up, and compilation overhead; tail latency can also be impacted during tier transitions.

## 28. Knowledge Check

### Scenario A: Rarely Called Function

A function executes only once per process. Should it be compiled with the optimizing compiler immediately?

**Hint:** Usually no. Analysis and compilation costs may outweigh execution gains; an interpreter or baseline tier is likely more suitable.

### Scenario B: Hot Loop

A function is called only once, yet a loop inside runs millions of iterations. What should the runtime observe?

**Hint:** Back-edge/loop hotness. Counting loop iterations identifies hot work that function invocation counters alone might miss.

### Scenario C: Guard Failure

Optimized code assumes the receiver always has shape A, but a new call passes shape B. What should the runtime do?

**Hint:** The guard routes to a slow path or deoptimizes, preserves correct results, updates the profile, and considers compiling a better-suited version.

### Scenario D: Tier-Up While a Function Is Running

The compiler finishes an optimized version while a baseline frame is still active. Can baseline code be freed immediately?

**Hint:** No. The active frame may still execute old code. Reclaim only when no threads or metadata reference it.

### Scenario E: Invalidation

A module is replaced while optimized code has inlined a function from the old module. What must happen?

**Hint:** Dependency tracking identifies affected code versions, invalidates new calls, and safely drains or transitions old frames before reclaiming.

### Scenario F: Late Background Compilation

A compilation job using an older profile completes after the source code version has been replaced. Should it be published blindly?

**Hint:** No. Check the source version and dependency generation; discard or mark stale if no longer valid.

### Scenario G: Code Cache Full

The runtime runs out of room for new optimized code. What options exist?

**Hint:** Reclaim unused versions, throttle compilation, evict regenerable code, or remain on baseline. Ensure running code is never reclaimed.

### Scenario H: Warm-Up Benchmark

A program is slow during the first few seconds and faster afterward. Which phases should be measured?

**Hint:** Startup, first-use, warm-up, compilation overhead, and steady state; also check tail latency during tier-ups or deoptimizations.

## 29. Key Takeaways

**Tiered compilation uses multiple code versions to balance startup time, compilation cost, and long-running performance.** The runtime observes behavior, selects hot code, builds suitable versions, and switches between them while preserving program state.

- Interpreters or baseline code enable quick starts with low preparation overhead.
- Profiling and hotness identify where optimization investment pays off.
- Optimizing compilers apply inlining, specialization, and deeper profile-driven transformations.
- Speculative optimizations rely on guards to check assumptions at runtime.
- Tier-up updates the version used by new calls; OSR transitions active frames mid-execution.
- Deoptimization restores general execution state when guards or assumptions fail.
- Invalidation prevents stale code versions from new use; reclamation runs only after active frame references clear.
- Safepoints, stack maps, and metadata enable safe pausing, inspection, reconstruction, and state transitions.
- Background compilation must verify source versions prior to publication; the code cache must manage capacity and lifetimes.
- Benchmarks must separate startup, warm-up, compilation overhead, steady state, and tail latency.

Tiered compilation is an adaptive mechanism of **program and software runtimes in general**. It focuses optimization effort on high-value execution paths while rigorously managing code versions, assumptions, and live state to preserve correctness.
