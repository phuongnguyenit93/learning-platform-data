# Deoptimization and Falling Back to General Execution

A runtime can select a fast execution path for common work: optimized machine code, a specialized algorithm, cached data, CPU vector instructions, or a processing pipeline tailored to specific conditions. Yet runtime conditions can change. New data may take a different shape, type or layout assumptions may cease to hold, hardware may lack a required feature, or initial profiling results may no longer represent the current workload.

When the optimized path becomes unsafe or unsuitable, the runtime must switch to a general execution mechanism capable of handling a wider range of inputs. In some runtimes, leaving optimized code and resuming from an equivalent state is called **deoptimization**. In other architectures, the system simply takes a generic path, invalidates a cache, or switches to a fallback implementation without reconstructing stack frames.

This lesson belongs to the **Code Optimization** chapter of the **RUNTIME_FUNDAMENTALS** module. Here, "runtime" refers to the runtime of **programs and software in general**, not tied to a specific programming language. JIT deoptimization serves as a primary example, while the broader principles also govern adaptive optimization, specialized execution paths, hardware acceleration, caching, and general-purpose algorithms.

## 1. Optimized Execution Paths vs. General Execution Paths

A program can execute the same calculation or operation in more than one way.

- **Generic path:** handles broad input types and conditions; relies minimally on specialized assumptions.
- **Optimized path:** designed to run faster under a specific set of conditions or workloads.
- **Fallback path:** used when the primary path cannot or should not continue.
- **Deoptimization:** in adaptive runtimes, exiting an optimized execution form and restoring state to continue in a more general form.

For instance, a vector-processing library may use SIMD when CPU support exists and fall back to a scalar loop otherwise. A JIT runtime may compile code assuming uniform data types; if a later invocation violates that assumption, the runtime exits specialized code and resumes in the interpreter or baseline code.

~~~mermaid
flowchart TD
    A["Receive work"] --> B["Check conditions / capabilities"]
    B --> C{"Optimized path still valid?"}
    C -- "Yes" --> D["Execute optimized path"]
    C -- "No" --> E["Select generic / fallback path"]
    D --> F["Return result"]
    E --> F
~~~

The generic path is the foundation of correctness. The optimized path may run only when its preconditions hold and a recovery mechanism exists when conditions change.

## 2. Why Must a Runtime Deoptimize?

Optimizations typically rely on known facts or high-probability assumptions. Those assumptions may fail over a program's lifetime.

Common triggers include:

- **Speculative assumption failure:** the runtime predicted a type, object layout, or branch would dominate, yet the current call differs.
- **Guard failure:** a precondition check before entering the fast path fails.
- **Changed or invalidated dependency:** class metadata, method targets, modules, configurations, or code versions relied on by optimized code changed.
- **Unsupported hardware capability:** CPU features, alignment, or accelerator devices fail requirements.
- **Out-of-range specialized data:** sizes, shapes, encodings, or formats lie outside what the fast path handles.
- **Ineffective cache or specialization:** cache entries became stale, overloaded, or mismatched.
- **Stale profiling:** workload changes made older optimization choices slower than the generic path.

Deoptimization may be triggered for correctness (e.g., a guard failure) or for performance (e.g., the runtime notices specialization no longer pays off). Distinguish these two cases in telemetry and optimization policies.

## 3. Deoptimization Is More Than Flipping an Optimization Flag

In a JIT runtime, optimized code may have:

- Inlined multiple functions into a single code block.
- Eliminated intermediate variables.
- Kept values in registers instead of on the stack.
- Merged or eliminated checks.
- Replaced object allocations with scalar values.
- Transformed loops into vectorized or unrolled forms.
- Relied on type, class, or call-target assumptions.

Therefore, when exiting optimized code, the runtime must reconstruct an execution state equivalent to what the general path expects. Jumping arbitrarily to an interpreter address is insufficient.

JIT deoptimization typically involves:

1. Detecting an invalid guard or dependency.
2. Stopping or exiting optimized code at a safe point.
3. Reading metadata describing the optimized state.
4. Rebuilding frames, local values, and the logical call stack.
5. Transferring control to the interpreter, baseline code, or a more general tier.
6. Resuming execution without losing or repeating already-executed side effects.

Not every fallback requires these complex reconstruction steps. A SIMD dispatcher can check capabilities up front and pick a scalar implementation; that is fallback selection rather than JIT deoptimization.

## 4. Guards and Speculative Optimization

**Speculative optimization** optimizes under an assumption likely true in most executions while still checking correctness when the assumption fails.

A **guard** is the condition verifying that assumption. If the guard passes, the optimized path proceeds. If the guard fails, the runtime routes execution to a path supporting the new case.

Type-assumption example:

~~~text
if input has expected representation:
    execute specialized numeric operation
else:
    execute generic operation
~~~

CPU-feature example:

~~~text
if CPU supports required vector instructions
   and buffer alignment is sufficient:
    use vectorized implementation
else:
    use portable scalar implementation
~~~

Guards can verify:

- Value types or representations.
- Object shape or layout versions.
- Class or method identities.
- Array or buffer bounds.
- Alignment and size.
- CPU feature or accelerator availability.
- Cache generation or dependency versions.
- Configuration state.

Guards must execute before operations depending on the assumption. Checking too late risks reading invalid memory or performing illegal side effects.

### 4.1. Guard Failures

A guard failure is not necessarily a program error. When the runtime anticipates the case and provides a valid fallback, it merely indicates the fast path cannot handle this instance.

Example:

1. The runtime compiles an addition assuming both operands are small integers.
2. A subsequent call passes a different value type.
3. The guard detects the mismatched representation.
4. The runtime exits specialized code and performs addition using general semantics.

If guard failures happen frequently, specialization loses value and the runtime may downgrade tiers or retire the optimized code.

### 4.2. Guards Protect Correctness and Memory Safety

Guards do more than protect speed. They prevent:

- Out-of-bounds accesses.
- Misinterpreting object layouts.
- Calling wrong method targets.
- Executing unsupported CPU vector instructions.
- Misaligned buffer accesses.
- Using expired cache entries.

Never remove guards merely because profiles show a condition usually holds. Profiling is statistical evidence, not a guarantee for all future runs.

## 5. Dependencies and Invalidation of Optimized Code

Optimized code often relies on information external to the instructions themselves:

- Class hierarchies or type metadata.
- Method implementations.
- Module versions.
- Object layouts.
- Runtime configuration.
- Hardware capabilities.
- Cache entries or compiled helpers.
- Function targets or callback addresses.

If a dependency changes, optimized code may need to be **invalidated**.

For instance, a runtime optimizes a call because only one implementation existed at compile time. Later, a new module loads and alters the set of implementations. The runtime must ensure old code no longer assumes the prior single target remains valid.

~~~mermaid
flowchart TD
    A["Optimized code"] --> D["Dependency registry"]
    D --> C["Metadata / method / layout"]
    C --> U{"Dependency changed?"}
    U -- "No" --> V["Code remains valid"]
    U -- "Yes" --> I["Invalidate optimized code"]
    I --> G["Guard / safepoint / deopt"]
    G --> F["Generic or baseline execution"]
~~~

### 5.1. Invalidation vs. Deoptimization

- **Invalidation:** marking code or a cache entry unusable for new executions.
- **Deoptimization:** transitioning an active execution inside optimized code back to a state able to continue on a general path.
- **Recompilation:** generating fresh optimized code using updated profiles or dependencies.

A runtime may invalidate code first while active frames deoptimize at safe points. Some runtimes defer reclaiming code memory until no thread executes within it.

### 5.2. Dependency Tracking

A runtime can track dependencies per compiled unit:

~~~text
compiled_unit:
    code_version = 17
    depends_on:
        method_table_generation = 8
        object_layout_generation = 4
        cpu_feature_set = AVX2
~~~

When a generation advances or a capability becomes invalid, the runtime checks metadata to decide whether code remains usable or must be invalidated. This illustrates the concept; real systems may use dependency graphs, watchpoints, inline caches, or patchable guards.

## 6. Deoptimization Points and Safe Points

A runtime cannot always exit optimized code at an arbitrary instruction. It must know the state at the transition point and ensure in-progress operations do not expose broken state.

A **deoptimization point** is a location where the runtime can transition from optimized execution to a documented general state.

A **safe point** is a point where the runtime can perform management work such as garbage collection, thread coordination, or deoptimization according to system rules. The two concepts relate closely but are not always identical.

A runtime may:

- Insert guards wherever assumptions are checked.
- Insert polls or safepoint checks in loops.
- Record metadata at call sites.
- Maintain stack maps describing register and stack values.
- Transition at compiler-generated exception or deopt exits.

### 6.1. Why Are Safe Points Required?

Suppose optimized code is updating a data structure. Switching to the generic path mid-update when only part of an invariant is updated would expose an invalid state to generic code.

The runtime needs transition points where:

- Indivisible operations have completed or have well-defined semantics.
- Register and stack state can be interpreted.
- Executed side effects are unambiguous.
- Locks and ownership remain valid.
- Other threads cannot observe broken intermediate states.

### 6.2. Deoptimization Does Not Mean Rollback

If optimized code already wrote a file, sent a message, or mutated external state, deoptimization does not undo those side effects. Execution must resume from the state after committed side effects, or use explicit transactions/compensation if business logic requires undo.

This marks a crucial distinction between execution-path switching and data recovery.

## 7. Reconstructing Program State

A JIT may optimize away or transform value representations. Upon deoptimization, the runtime must restore the logical values expected by the interpreter or baseline frame.

Metadata can describe:

- Active logical functions and frames.
- Program counter or matching bytecode/source position.
- Local variables and operand stacks.
- Which register holds a value.
- Which stack slot holds a value.
- Reconstructible constants.
- Recomputable expressions (rematerialization).
- Scalar-replaced virtual objects needing materialization.
- Relationships between inlined frames and the logical call stack.

### 7.1. Register Maps and Stack Maps

The compiler can map logical values to physical storage:

~~~text
logical value       physical location
-------------------------------------
local_0             register R1
local_1             stack slot [SP + 24]
temporary_2         constant 10
object_field_a      rematerialize from scalar values
return_position     deopt metadata entry
~~~

This mapping lets the runtime rebuild frames once optimized code stops. Exact locations depend on the architecture and compiler.

### 7.2. Rematerialization

Simple values can be recomputed rather than stored in memory. For instance, a constant or side-effect-free expression can be reconstructed at deopt time.

Rematerialization lowers register pressure and memory traffic in optimized code, but is safe only when the expression can be accurately recomputed at transition time without depending on mutated state.

### 7.3. Materializing Virtual Objects

Compilers can eliminate object allocations by keeping fields as scalar values. Upon deoptimization, generic execution may require a real object to proceed.

The runtime then materializes the object:

1. Allocate the object with the proper layout.
2. Populate fields from retained scalar values.
3. Set up references and metadata.
4. Place the object into the frame or heap per semantics.

Not every optimized object requires materialization. If generic continuation no longer references the object, the runtime may skip recreating it.

### 7.4. Logical Frames After Inlining

A compiler may inline function B into function A. The machine stack lacks a physical frame for B, yet logical execution must preserve B when reconstructing the stack.

Deopt metadata describes the chain of logical frames and continuation positions for each frame, enabling debuggers, exception handlers, or interpreters to resume with an accurate call stack.

## 8. Example: Deoptimization from a Data-Type Assumption

Suppose the runtime routinely sees an addition receiving two integers and compiles specialized code:

~~~text
specialized_add(a, b):
    guard a is integer
    guard b is integer
    return machine_integer_add(a, b)
~~~

Next, the program passes a value outside that representation:

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant J as Optimized code
    participant R as Runtime
    participant G as Generic execution
    C->>J: add(value_a, value_b)
    J->>J: Guard type/representation
    J-->>R: Guard failed
    R->>R: Restore logical frames and values
    R->>G: Continue generic addition
    G-->>C: Return result per shared semantics
~~~

The generic path handles big integers, mixed types, overflow, or conversion rules unsupported by the specialized path. Results remain semantically identical even though execution mechanics differ.

Key takeaway: a guard failure changes how the computation executes, not what the computation means.

## 9. Tiered Execution and Fallback Across Tiers

A runtime can include multiple execution tiers:

- An interpreter or generic engine.
- A baseline compiler producing code quickly with light optimization.
- An optimizing compiler generating specialized code from profiles.
- Specialized code for specific call sites or workloads.

~~~mermaid
flowchart TD
    A["Start execution"] --> I["Interpreter / generic tier"]
    I --> P["Collect profile"]
    P --> B["Baseline compiled tier"]
    B --> O["Optimizing tier"]
    O --> G{"Assumptions still valid?"}
    G -- "Yes" --> F["Continue optimized code"]
    G -- "No" --> D["Deoptimization"]
    D --> B
    D --> I
~~~

This diagram illustrates one architecture. Not every runtime includes all tiers or falls back identically. A runtime may deopt to an interpreter, baseline code, or a generic native implementation.

### 9.1. Why Not Always Run the Highest Optimization Tier?

Heavily optimized code incurs costs in:

- Profiling time.
- Compilation time.
- Memory for code caches and metadata.
- Guard and dependency tracking overhead.
- Deoptimization cost when assumptions fail.

For rarely executed code, an interpreter or baseline code can be faster overall by avoiding compilation overhead. Tiering balances startup latency against steady-state performance.

### 9.2. Fallback Tiers

Fallbacks do not have to be an interpreter. A fallback can be:

- Baseline machine code.
- A precompiled generic implementation.
- A scalar path instead of SIMD.
- A CPU implementation instead of GPU execution.
- A general algorithm instead of a specialized one.
- Uncached lookup instead of cached lookup.
- A fully checked path instead of a speculative fast path.

What matters is that the fallback preserves the contract, regardless of differences in speed or specialization.

## 10. On-Stack Replacement and Deoptimization

**On-stack replacement (OSR)** transitions an active execution mid-function or mid-loop to another code form without waiting for the function to return.

OSR often promotes a loop executing in an interpreter or baseline tier into optimized code once sufficient profile data accumulates.

Deoptimization works in the reverse direction: a loop executing optimized code exits back to generic or baseline execution when a guard or dependency becomes invalid.

### 10.1. Switching Tiers Inside a Loop

~~~text
loop:
    update state
    process next item
    check optimization / deopt condition
    continue
~~~

During OSR or deoptimization, the runtime maps loop state:

- Iteration index.
- Local variables.
- Accumulators.
- Iterator or cursor state.
- Exception/cleanup state.
- Continuation point within the loop.

Incorrect mapping risks skipping or repeating an iteration, yielding wrong results.

### 10.2. OSR vs. Deoptimization

- OSR moves from the current execution form to another form, typically to speed up remaining work.
- Deoptimization exits an optimized code form because assumptions or dependencies no longer hold.

Both require transferring state across representations, though their purposes and directions differ.

## 11. Fallbacks in Hardware Optimization

Fallback principles extend well beyond JITs.

A library may offer:

- A SIMD implementation.
- A GPU implementation.
- Hardware cryptographic acceleration.
- Vectorized database kernels.
- Compressed or specialized decoders.
- A generic CPU implementation.

Example:

~~~text
initialize:
    detect CPU capabilities

process(buffer):
    if vector feature available
       and input length is suitable
       and alignment contract is met:
        vectorized_process(buffer)
    else:
        generic_process(buffer)
~~~

If capabilities are probed only once at startup, the runtime must guarantee the process cannot migrate to an environment with fewer capabilities during the code's lifetime, or re-check when contexts change.

### 11.1. Fallbacks Must Preserve Semantics

SIMD and scalar paths must yield equivalent results per contract. Potential divergence areas include:

- Operation ordering.
- Rounding.
- Overflow.
- NaN handling.
- Alignment.
- Block sizing.
- Error reporting.

If floating-point calculations differ due to ordering, the contract must specify acceptable tolerances. Never label two paths equivalent if their semantics diverge undocumentedly.

### 11.2. Fallback When an Accelerator Disconnects

A GPU task can fail due to device reset or lost context. A CPU fallback can re-execute the work, provided you account for:

- Did the GPU execute part of the work?
- Which buffers remain held by the device?
- Was a completion event received?
- Can work retry safely without duplicating side effects?
- Must partial outputs be discarded or verified?

These are resource lifecycle and recovery concerns beyond merely selecting an alternate implementation.

## 12. Fallbacks in Caches and Specialized Lookups

Caches and inline caches save lookup results to avoid full searches every time.

Example:

~~~text
if cache key matches current object shape:
    use cached target
else:
    perform generic lookup
    update cache if policy allows
~~~

When the cache misses, generic lookup guarantees the correct answer is still found. A cache miss is not an error; it is a normal condition that must be handled properly.

### 12.1. Monomorphic, Polymorphic, and Megamorphic Behavior

A call site may:

- Typically see one target.
- See a few targets.
- See many diverse targets.

The runtime can apply matching specializations. If a call site grows overly polymorphic, monomorphic optimized code may be invalidated or downgraded to a more general lookup.

### 12.2. Cache Invalidation

When dependencies change, older cache entries lose validity. The runtime must:

- Identify which entries depend on which data.
- Invalidate or refresh entries.
- Prevent other threads from using stale entries.
- Provide a fallback when caches are cleared.

Cache invalidation does not necessarily require deoptimizing an entire function. The runtime may simply clear the cache entry and use generic lookup at that call site.

## 13. When Is Falling Back a Performance Choice?

Sometimes an optimized path remains semantically valid yet ceases to be faster:

- Inputs are too small for vectorization to pay off.
- Batches are too small to amortize overhead.
- Cache hit rates drop.
- Branch prediction degrades.
- Data loses locality.
- GPU transfer overhead exceeds compute savings.
- Code specialization raises instruction-cache pressure.

A runtime or library may choose the generic path based on input size, profiles, or telemetry.

### 13.1. Avoiding Over-Optimization

A specialization that accelerates workload A can slow down workload B. Excessive specialization also inflates code size and instruction-cache pressure.

A sound strategy:

- Keep the generic path simple and reliable.
- Specialize only with profiling evidence.
- Place clear guards.
- Measure fallback frequencies.
- Prune underused specializations.
- Cap concurrent code variants.

## 14. Deoptimization Storms and Optimization Thrashing

If a runtime continuously optimizes, deoptimizes, and re-optimizes, it enters **thrashing**.

Example:

1. Profiles show Type A dominates.
2. Runtime compiles code specialized for A.
3. Workload shifts to Type B; guard fails.
4. Runtime deoptimizes and re-profiles.
5. Profiles temporarily skew toward B; runtime compiles specialization B.
6. Workload shifts back to A.

This wastes compile time, code cache space, and transition overhead without lasting gains.

### 14.1. Mitigating Thrashing

Techniques include:

- **Hysteresis:** requiring clear margins before changing tiers.
- **Cooldown:** avoiding immediate recompilation after a deopt.
- **Profile windows:** using long enough windows to smooth short-term fluctuations.
- **Polymorphic specialization:** supporting several common shapes instead of just one.
- **Generic fallback:** staying on the generic path when workloads are highly diverse.
- **Deopt reason tracking:** distinguishing guard failures, invalidations, and other triggers.

Never apply one fixed threshold to all workloads. Policies should reflect compile costs, fallback costs, and data volatility.

## 15. Deoptimization and Exceptions/Errors Are Different Mechanisms

A guard failure can trigger deoptimization without signaling an error to the caller. Conversely, exceptions or errors can arise inside the generic path unrelated to deoptimization.

| Situation | Goal | Outcome |
| --- | --- | --- |
| Guard failure | Exit specialized code when assumptions fail | Continue on generic/baseline path |
| Code invalidation | Stop using code with stale dependencies | New code or generic path takes over |
| Exception | Signal an error condition per program semantics | Handler runs or error propagates |
| Cancellation | Stop work as requested | Cleanup and exit per cancellation contract |
| Rollback | Undo transactional changes | Pre-commit state restored if supported |
| Process crash | Process cannot continue execution | Supervisor/recovery may restart |

Never catch a normal exception and label it deoptimization. Deoptimization is a representation/execution switch; an exception is semantic control flow or an error result.

## 16. Side Effects and Correctness During Path Transitions

Deoptimization must ensure the program neither drops nor duplicates side effects.

Suppose optimized code performs:

1. Compute a value.
2. Write a record.
3. Call an external service.
4. Continue computation.
5. Guard fails.

The runtime cannot jump back to the generic path before step 1 and replay everything if that repeats the record write or service call.

The runtime must track program position and completed side effects so execution resumes from an equivalent point. In JITs, metadata and deopt points map machine state to logical state. In distributed systems or hardware fallbacks, operation IDs, transactions, or idempotency may be needed.

### 16.1. Deopt Is Not Restarting the Function

Restarting a function from the top rarely preserves semantics. The function may have:

- Mutated state.
- Consumed an input stream.
- Sent messages.
- Incremented counters.
- Allocated resources.
- Altered device state.

Only resuming from a valid logical point preserves semantics—unless the function is explicitly designed for idempotent retry from the start.

## 17. Concurrency and Code Invalidation

In multithreaded runtimes, multiple threads may execute the same optimized code version when a dependency is invalidated.

The runtime must guarantee:

- New threads cannot begin executing invalidated code.
- Running threads reach safe points or deoptimize per policy.
- Code memory is not reclaimed while threads can still jump to it.
- Deopt metadata remains intact until all affected frames exit the code.
- Dependency generations are observed consistently.

### 17.1. Safepoint Coordination

Some runtimes require threads to pass through safepoints or polls to perform global invalidation/deoptimization. Threads may pause briefly at points where the runtime can inspect their state.

Other runtimes use guard patching, epochs, or lock-free mechanisms to avoid pausing the entire process. Exact mechanisms depend on runtime design and architecture.

### 17.2. Code Cache Reclamation

Once optimized code is invalidated, the runtime cannot always free its memory immediately. Threads may still execute inside it or hold return addresses pointing into it.

The runtime can defer reclamation until:

- No active frames reference the code.
- All threads pass a grace period.
- Reference counts or epochs confirm zero usage.
- Associated callbacks/function pointers are unregistered.

Freeing code prematurely risks threads jumping into invalid memory.

## 18. Profile-Guided Reoptimization

After deoptimization, the runtime can resume collecting profiles and decide whether to re-optimize.

Possible flow:

1. Deoptimize due to a guard failure.
2. Record the reason and new input shape.
3. Run the generic/baseline path.
4. Gather additional profile data.
5. Determine whether a suitable specialization exists.
6. Compile a new version or stay on the generic path.

~~~mermaid
flowchart TD
    A["Optimized code"] --> B["Guard failure"]
    B --> C["Deopt to generic tier"]
    C --> D["Collect updated profile"]
    D --> E{"Stable and profitable pattern?"}
    E -- "Yes" --> F["Compile new specialization"]
    E -- "No" --> G["Keep generic / baseline path"]
    F --> H["Execute new code version"]
    G --> I["Continue general execution"]
~~~

### 18.1. Not Every Deopt Warrants Recompilation

If inputs vary widely or specialization adds no value, the runtime can remain on generic code. Recompiling after a single guard failure creates overhead and thrashing.

### 18.2. Code Versions and Generations

A runtime can assign generations/versions to optimized code. When compiling a new version, it updates the code pointer or entry point for future calls. Older frames finish safely or deoptimize according to policy.

Version tracking prevents confusing stale code with new code and aids diagnostics.

## 19. Debugging and Observability

Deoptimization can be normal behavior, so measure both counts and causes.

Useful metrics:

- Compilations per tier.
- Deoptimization count.
- Deopt counts by function/call site.
- Guard failure counts by type.
- Invalidation counts by dependency.
- Compilation time.
- Time spent in generic execution post-deopt.
- Reoptimization counts.
- Code cache size and live version count.
- Fallback frequency for SIMD/GPU/cache paths.
- Latency before and after fallbacks.

### 19.1. Deoptimization Reasons

Categorize causes clearly:

- Type/representation mismatch.
- Shape/layout mismatch.
- Bounds or guard failure.
- Dependency invalidation.
- Hardware capability mismatch.
- Stale code version.
- Resource pressure.
- Profile-driven downgrade.

A single aggregate counter makes it hard to tell whether the runtime is adapting properly to workload shifts or suffering from dependency/guard bugs.

### 19.2. Source Positions and Logical Stacks

Upon deoptimization, the runtime can record:

- Function or code unit.
- Source/bytecode position.
- Logical inline frames.
- Guard ID.
- Dependency generation.
- Pre- and post-transition tiers.
- Thread/task ID.

This links deopt events to profiles, traces, and application errors. Avoid logging sensitive data values solely for diagnostics.

## 20. Measuring Performance Before and After Fallbacks

Deoptimization can raise immediate latency due to frame reconstruction or tier switching. However, if optimized code no longer fits, the generic path can outperform it long term.

Compare:

- Compilation cost.
- Warm-up time.
- Steady-state latency.
- Deopt transition cost.
- Generic fallback latency.
- Reoptimization cost.
- Memory/code cache overhead.
- Tail latency during workload shifts.

### 20.1. Do Not Judge by Deopt Count Alone

Many deopts are not automatically bad. A runtime might deopt once when a workload shifts and settle on a better generic path. Conversely, even one deopt can trigger a huge latency spike on a critical request.

Measure impact on user-visible latency, throughput, and resources rather than counting events in isolation.

### 20.2. Multi-Phase Benchmarks

A thorough benchmark can include:

1. Cold start.
2. Warm-up and profile collection.
3. Steady-state workload.
4. Workload shift triggering guard failures.
5. Generic fallback period.
6. Reoptimization if applicable.
7. Recovery or restart when dependencies change.

Measuring only optimized steady state misses transition costs and behavior under changing inputs.

## 21. Designing a Reliable Generic Fallback

The generic path is the safety net enabling the system to handle cases outside the fast path.

A solid generic implementation should:

- Follow API semantics strictly.
- Support the full documented input domain.
- Validate bounds and representations.
- Exhibit clear error behavior.
- Avoid relying on fast-path assumptions.
- Be independently testable.
- Deliver acceptable sustained performance.

Never treat the generic path as throwaway or lightly tested code. If optimized paths invalidate frequently, the generic path can become the primary execution path.

### 21.1. Contract Between Optimized and Generic Paths

Both paths must agree on:

- Input domain.
- Output semantics.
- Error conditions.
- Side effects.
- Ordering.
- Resource ownership.
- Cancellation behavior.
- Thread safety.
- Numerical precision where relevant.

If the optimized path behaves differently, determine whether that difference is a contract-permitted optimization or a bug.

### 21.2. Differential Testing

Run identical inputs through generic and optimized paths in tests and compare results:

~~~text
for each test_input:
    expected = generic_implementation(test_input)
    actual = optimized_implementation(test_input)
    assert equivalent(expected, actual)
~~~

Comparisons must account for semantics such as floating-point tolerances, non-deterministic ordering, or side effects. Do not run non-idempotent operations concurrently against the same external resource across both paths.

## 22. Common Fallback Strategies

| Strategy | Transition Mechanism | Examples |
| --- | --- | --- |
| Guarded fast path | Check condition first; take generic if false | Data types, bounds |
| Deoptimization | Restore logical state and resume in another tier | Speculative JIT code |
| Code invalidation | Retire code with stale dependencies | Changed method/layout version |
| Tier downgrade | Switch to a less-optimized compiler tier | Optimized code down to baseline |
| Capability dispatch | Select implementation by hardware | SIMD or crypto acceleration |
| Cache fallback | Full lookup on cache miss/stale | Inline cache or memoization |
| Algorithm fallback | General algorithm when special case fails | Specialized sort/search |
| Device fallback | Move to CPU or another device | Unavailable GPU context |
| Resource fallback | Lower-resource path | Reduced parallelism or skipped cache |

Strategies can combine. For example, a guard failure triggers JIT deopt, and the generic path uses a scalar algorithm selected by capability.

## 23. Diagnosing Common Issues

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Repeated deoptimization | Shifting input shapes or overly narrow guards | Inspect deopt reasons and per-call-site profiles |
| Slow startup | Compiling too early or too much code | Measure cold start, compile time, and tier thresholds |
| Latency spikes on workload shifts | Deopt transitions or concurrent compilation | Trace transitions, safepoints, and compile activity |
| Unusually slow generic path | Unoptimized fallback or unnecessary overhead | Benchmark generic path independently |
| Optimized code uses wrong data | Missing guard or untracked dependency | Audit assumptions and invalidation coverage |
| Crash on module changes | Old code using stale symbols/layouts | Check dependency tracking and active frames |
| Crash after unloading code | Code cache/module freed with active references | Audit code lifetimes and in-flight calls |
| Duplicated outcomes after deopt | Wrong continuation or replayed side effects | Audit deopt metadata and logical program positions |
| Continuous recompilation | Optimization thrashing | Inspect profile windows, hysteresis, and cooldowns |
| Wrong SIMD results on one CPU | Faulty capability detection or alignment guard | Check feature dispatch and target tests |
| Missing GPU fallback data | Incomplete device operation or buffer lifetime bug | Inspect completion, cancellation, and output states |
| Stale cache still used | Unsynchronized invalidation | Audit generations, synchronization, and publication |

### 23.1. Investigation Workflow

1. Identify which optimized path or tier was executing.
2. Record which guard or dependency triggered the fallback.
3. Determine logical state and side effects at transition time.
4. Compare results with the generic implementation.
5. Inspect code versions and dependency generations.
6. Measure transition cost and generic-path performance.
7. Audit concurrency, code lifetimes, and cleanup.
8. Decide whether to keep the generic path, adjust guards, or re-optimize.

## 24. Common Misconceptions

**"Deoptimization is an exception."** False. Deoptimization is an execution/representation transition; it can happen normally without signaling an error to the caller.

**"Deoptimization means restarting the program from the start."** False. JIT deoptimization typically reconstructs logical state and resumes at an equivalent point to avoid duplicating side effects.

**"The generic path is always an interpreter."** False. It can be baseline code, a scalar implementation, a general algorithm, or another fallback implementation.

**"A guard failure means the program is broken."** False. Guards exist precisely to detect when fast-path assumptions no longer hold.

**"Profiles show the condition is always true, so guards can be removed."** False. Profiles do not guarantee future inputs; removing guards can break correctness or memory safety.

**"Invalidation and deoptimization are the same thing."** False. Invalidation marks code unusable; deoptimization transitions active executions inside that code to another state.

**"Deoptimization rolls back side effects."** False. Side effects that occurred remain; deopt must resume from the state after them.

**"Every guard failure requires recompiling."** False. Staying on the generic path may be better if the workload is diverse or specialization brings no benefit.

**"Many deopts always prove a runtime bug."** False. Deopts can be a healthy response to shifting inputs or dependencies; inspect reasons and costs.

**"Another thread or process can keep using invalidated code because it's still in memory."** Never assume that. Code validity and code memory lifetime are separate concerns; the runtime must govern both.

**"Fallbacks automatically guarantee identical results."** False. Both implementations must be designed and tested to preserve semantics, including side effects and error behavior.

**"Successful deopt means the workload will be faster."** False. Deopt prioritizes correctness and safe continuation; post-transition performance must be measured separately.

## 25. Self-Check Questions

**Scenario 1.** A runtime specialized an operation for integers, yet a new call passes a different representation. The guard fails. What should happen?

The runtime exits the fast path and executes the generic path or deoptimizes to a tier supporting the new representation. Results must obey the operation's shared semantics.

**Scenario 2.** An optimized function inlined several functions and kept local values in registers. Why can't execution just jump to the interpreter's entry point?

The interpreter requires logical call stacks, local values, and program positions. The runtime must use deopt metadata to reconstruct equivalent frames and values.

**Scenario 3.** A dependency of optimized code is invalidated while another thread executes inside that code. What must the runtime guarantee?

Prevent new executions from entering stale code; ensure running threads exit at safe points or per protocol; keep metadata and code memory alive until no active references remain.

**Scenario 4.** A SIMD implementation does not support the alignment of the current buffer. Should it raise an error immediately?

If the contract supports arbitrary alignment via the generic path, the runtime should route to the scalar/generic implementation. Raise an error only if alignment is a mandatory API constraint.

**Scenario 5.** Deoptimization occurs after optimized code already sent an external message. Should the function re-run from the beginning?

No, unless the operation is idempotent by design and retrying from the start is valid. Deopt must resume from the logical state after committed side effects.

**Scenario 6.** A call site changes targets continuously and optimized code deoptimizes repeatedly. What options exist?

Collect longer profile windows, use polymorphic specialization supporting multiple targets, apply hysteresis/cooldowns, or stay on generic lookup if the workload is too varied.

**Scenario 7.** Why can't invalidated code be freed immediately?

Threads may still execute inside it, or return addresses and callbacks may reference it. The runtime must wait until active references clear before reclaiming memory.

**Scenario 8.** The generic path returns a different result than the optimized path for a valid input. What does that indicate?

Either the optimized path violated semantics or the generic path has a bug. Audit contracts, guards, and numerical rules, and run differential tests to locate the faulty implementation.

## Summary

Deoptimization enables runtimes to leave specialized execution paths whenever assumptions or dependencies cease to hold. In JITs, deoptimization may require guards, safe points, metadata, stack maps, and state reconstruction to resume in an interpreter or baseline tier without losing or repeating side effects. In other systems, falling back can simply mean choosing a scalar path, generic algorithm, cache lookup, or CPU implementation.

The generic path must preserve semantics and remain reliable enough for long-term execution. Runtimes must track invalidation, manage code lifetimes under concurrency, measure transition costs, and prevent optimization thrashing. **Optimization is safe only when you can always detect whether assumptions still hold and continue validly when they do not.**
