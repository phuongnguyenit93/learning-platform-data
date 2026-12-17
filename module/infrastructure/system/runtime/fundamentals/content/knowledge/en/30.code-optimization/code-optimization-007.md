# Profile-Guided Specialization and Assumption Guards

A runtime can optimize code based on what it observes during execution. For example, a function call site consistently receives the same object type; a branch nearly always follows one direction; a loop usually processes arrays of uniform element type; or a module is consistently invoked with a stable parameter set. These observations allow the system to generate specialized execution paths tailored to the common case.

However, observed data only describes the past or the current workload. It does not guarantee the next call will share the same type, value, or state. Therefore, optimization driven by observed data must pair with **assumption checks** (*guards*). When the condition still holds, the runtime executes the fast path; when the condition fails, it falls back to a general path or recovers execution state to continue safely.

This approach appears in JIT compilers, profiling runtimes, feedback-directed optimization systems, and build pipelines leveraging profiles from prior runs. It improves performance while preserving program semantics, provided every assumption is checked, tracked, and invalidated on time.

This lesson belongs to the **Code Optimization** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, independent of any specific programming language. The focus is how a runtime gathers execution feedback, specializes execution paths, and guards assumptions to keep the program correct when data or state changes.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain specialization and why observed runtime information enables code optimization.
2. Distinguish profiling, feedback-directed optimization, profile-guided optimization, and speculative optimization.
3. Identify feedback types including type, call-site, branch, value-range, and object-shape feedback.
4. Explain monomorphic, polymorphic, and megamorphic call sites.
5. Describe guards and how they protect specialized code paths.
6. Distinguish fast paths, generic paths, deoptimization, and invalidation.
7. Explain inline caches, dependency tracking, and assumption lifetimes.
8. Describe the roles of warm-up, representative workloads, and profile drift.
9. Evaluate costs of profiling, code specialization, guards, and deoptimization.
10. Design benchmarks and tests verifying optimizations are both fast and semantically faithful.

## 1. What Is Specialization?

**Specialization** is generating or selecting an optimized execution path for a known or common case. Rather than handling every possibility with one general routine, the runtime leverages input, type, state, or environment information to streamline work.

Examples:
- A call site consistently receives objects of one concrete type.
- A function is routinely called with buffer sizes inside a small range.
- A conditional branch is almost always `true` in observed workloads.
- A loop consistently processes elements with a stable layout.
- A method dispatch consistently resolves to the same implementation.
- An operation consistently runs on CPUs supporting a specific instruction feature.

### 1.1. Generic Paths vs. Specialized Paths

A generic path must handle a wide variety of cases. A specialized path can omit lookups or repeated checks once certain conditions are verified.

```mermaid
flowchart TD
    A["Call / input data"] --> B{"Guard: assumption still holds?"}
    B -->|True| C["Specialized fast path"]
    B -->|False| D["Generic path / fallback"]
    C --> E["Result per shared semantics"]
    D --> E
```

For example, if a call site sees only one object type, the runtime can check the type once and invoke the matching implementation directly. When another type arrives, it reverts to generic dispatch.

### 1.2. Specialization Must Not Alter Results

Optimization must preserve all behavior promised by the program. It may change:
- Number of executed steps.
- Method lookup mechanics.
- Instruction layout.
- Use of caches or compiled code.
- The path taken for common cases.

It must never arbitrarily alter outputs, ordering of side effects, observable errors, or synchronization guarantees relied upon by the program.

### 1.3. Specialization Differs from Hard-Coding

Hard-coding assumes one case always happens and typically lacks handling when that assumption fails. True specialization includes applicability checks and fallback or deoptimization mechanisms.

For instance, "every object at this call site is Type A" is an observation. The runtime may optimize for Type A, but must check the type before entering that path.

## 2. Profiling and Sources of Real Execution Data

**Profiling** collects information on runtime behavior. This data can be consumed immediately within the runtime or saved for optimizing future builds.

### 2.1. Types of Feedback

| Feedback Type | What Is Observed | Optimizations Enabled |
| --- | --- | --- |
| Type feedback | Actual types appearing at an access or call site. | Inlining, direct dispatch, layout specialization. |
| Call-site feedback | Number and frequency of invoked implementations. | Monomorphic/polymorphic inline caches. |
| Branch feedback | Frequency with which each branch is taken. | Branch layout, code placement, prediction hints. |
| Value-range feedback | Common value ranges, sizes, or data domains. | Bounds simplification, specialized loops. |
| Shape/layout feedback | Common object structures or schemas. | Field-access specialization. |
| Allocation feedback | Allocation types and frequencies. | Allocation fast paths, object layout tuning. |
| Hotness feedback | Functions, loops, or call sites executing heavily. | JIT compilation, inlining, optimization budgets. |
| CPU/environment feedback | Instruction features, core counts, memory topology, or runtime capabilities. | Selecting environment-matched code variants. |

Not all feedback needs to be collected. Runtimes must weigh information value against instrumentation, storage, and analysis costs.

### 2.2. Instrumentation

Instrumentation inserts counters or event probes into execution paths:
- Incrementing a counter when a branch executes.
- Recording type IDs at call sites.
- Counting function invocations.
- Tracking input size distributions.
- Recording cache hits and misses.

Its advantage is collecting precise per-location data. Its drawback is altering execution timing, increasing memory use, and potentially affecting concurrency.

### 2.3. Sampling

Sampling observes program state at periodic intervals rather than recording every event. For example, a profiler takes periodic stack samples to identify hot functions.

Sampling generally adds lower overhead than dense instrumentation, though it can miss brief or rare events. Output represents a statistical estimate rather than an exact record of every execution.

### 2.4. Runtime Feedback vs. Prior-Run Feedback

- **Runtime feedback:** collected within the current process; JIT or adaptive runtimes can apply it immediately.
- **Prior-run profiles:** saved from an earlier workload and fed into subsequent builds or runs.
- **Static analysis:** deduced from code and structure without observing live workloads.
- **Hybrid:** combining static analysis with runtime feedback.

Prior-run profiles help AOT compilers lay out code or optimize branches. JITs use in-process feedback to emit specialized code. The two differ in timing and in how they respond when profiles cease to be representative.

## 3. Type and Call-Site Feedback

Type feedback is a major driver for specialization because it reveals which concrete data types or objects appear at a specific site.

### 3.1. Monomorphic Call Sites

A call site is **monomorphic** when it observes only a single implementation or type in the monitored workload.

The runtime can:
1. Record the observed type/implementation.
2. Check the type on the next call.
3. Call the known implementation directly if the guard passes.
4. Fall back to generic dispatch if the guard fails.

### 3.2. Polymorphic Call Sites

A call site is **polymorphic** when it commonly encounters a small set of types or implementations. The runtime can maintain multiple guarded branches:
- If Type A, call implementation A.
- If Type B, call implementation B.
- Otherwise, use generic dispatch.

The number of specialized branches must be bounded because excessive guards bloat code and increase checking cost.

### 3.3. Megamorphic Call Sites

A call site is **megamorphic** when it encounters too many distinct types or implementations. Multi-branch inline caches lose effectiveness there. The runtime may switch to a generic lookup or shared cache instead.

Thresholds separating monomorphic, polymorphic, and megamorphic states are implementation choices rather than fixed universal constants.

```mermaid
flowchart TD
    A["Observe call site"] --> B{"Number of types/implementations"}
    B -->|"One"| C["Monomorphic"]
    B -->|"A few"| D["Polymorphic"]
    B -->|"Many"| E["Megamorphic"]
    C --> F["Guard + direct call"]
    D --> G["Multiple guards + fallback"]
    E --> H["Generic lookup / shared cache"]
```

### 3.4. Inline Caches

An **inline cache (IC)** stores recent lookup outcomes at a call site to eliminate repeated dispatch overhead.

An IC can:
- Record seen types and their corresponding targets.
- Check the type before using the cached target.
- Expand to hold multiple type-target pairs.
- Transition to megamorphic handling when too many types appear.
- Be invalidated when type/module relationships change.

Inline caching does not mean caching function return values. It caches lookup metadata to locate an implementation or execute an operation faster.

### 3.5. Type Feedback Can Go Stale

An initial workload may pass only Type A, while later plugins or new data introduce Type B. The runtime must never treat past feedback as permanent truth. Guards and IC update mechanisms detect these shifts.

## 4. Branch and Value Feedback

Specialization is not limited to types. Runtimes and compilers can also leverage branch probabilities and value ranges to optimize code layout or build fast paths.

### 4.1. Branch Probability

If a branch is taken almost every time, the compiler can:
- Place the dominant branch on the fall-through path.
- Order basic blocks to reduce jumps.
- Optimize instruction layout.
- Build fast paths for common conditions.

Even so, rare branches must remain semantically correct. Branch probability is a performance hint, not a semantic condition.

### 4.2. Value Ranges

If profiling shows buffer lengths are usually below a threshold, the compiler can emit a fast path for that size range. A guard verifies the current length falls within the assumed range.

Conceptual example:

```text
if length <= SMALL_LIMIT:
    process_small_buffer_fast(data, length)
else:
    process_general_buffer(data, length)
```

Both fast and general paths must yield identical outcomes under the contract. Guards must never skip overflow, bounds, or required validation checks.

### 4.3. Shape Feedback

Some runtimes track object shapes or layouts:
- Present field sets.
- Field offsets.
- Property storage representations.
- Common value types or representations.

When shapes remain stable, field accesses can reduce to fixed-offset loads after a shape/version check.

When an object adds fields, changes representation, or undergoes transitions, shape guards must fail or caches must update.

### 4.4. Feedback Does Not Represent All Possible Data

If profiles were collected solely on small inputs, value-range optimizations may perform poorly when production receives large inputs. Profiles should cover realistic data segments and states, and guards must handle out-of-profile inputs properly.

## 5. Guards: Checking Assumptions Before Using the Fast Path

A **guard** is a runtime check validating a condition an optimization relies on. Guards ensure specialized code runs only when its applicability criteria still hold.

### 5.1. Common Types of Guards

- Type guard: does the object match the assumed type or type set?
- Shape guard: does the object have the expected layout/version?
- Value guard: does the value lie within the expected range?
- Null guard: is the reference non-null?
- Bounds guard: do index and length satisfy bounds?
- Dependency guard: are modules, method tables, or class hierarchies unchanged since optimization?
- Environment guard: are required CPU features or runtime capabilities present?
- Version guard: does data/configuration match the version supported by specialized code?

### 5.2. Guards and Fallbacks

When a guard passes, execution enters the fast path. When it fails, the runtime can:
- Execute the generic path.
- Update feedback and inline caches.
- Generate a new specialized variant.
- Deoptimize to an interpreter or general code.
- Raise an error if the condition violates the program's own contract.

A guard failure is not necessarily a bug. It may simply signal that the workload shifted.

### 5.3. Guards Must Check the Exact Right Condition

An overly weak guard can let the fast path execute after its assumptions no longer hold. An overly strict guard causes frequent fast-path failures and wastes optimization gains.

For example, if specialization assumes object layout version V, checking only the type name may be insufficient when the same type identity permits multiple shape transitions. Guards must validate both identity and the layout assumptions the code relies on.

### 5.4. Guard Placement

Guards are typically placed before operations relying on the assumption. When several operations depend on the same condition, the runtime can check once and reuse the guarantee across a safe scope.

However, guards must never be moved across side effects or synchronization points in ways that change semantics. Placement must account for exceptions, concurrency, and state changes between check and use.

### 5.5. Check-Then-Use and Concurrency

If a condition can mutate concurrently, a guard passing at check time does not automatically guarantee the condition remains valid at use time. The runtime needs:
- Appropriate locks or synchronization.
- Version/epoch checks.
- Immutable metadata.
- Coordinated dependency invalidation.
- Mechanisms ensuring code and descriptors stay alive long enough.

Never read unsynchronized mutable state in a guard and assume it cannot change.

## 6. Speculative Optimization

**Speculative optimization** optimizes based on assumptions inferred from profiles or current state, paired with guards and recovery paths if assumptions fail.

Examples:
- Assuming a call site typically receives Type A to inline method A.
- Assuming branch X dominates so code lays out around X.
- Assuming object shape remains fixed to use static offsets.
- Assuming a dependency method has not been overridden to make a direct call.
- Assuming a value stays in range to use simpler arithmetic.

### 6.1. Speculative Optimization Loop

```mermaid
flowchart TD
    A["Collect profile / feedback"] --> B["Select profitable assumption"]
    B --> C["Generate specialized code"]
    C --> D["Attach guards and dependencies"]
    D --> E["Execute"]
    E --> F{"Assumption still holds?"}
    F -->|True| G["Fast path"]
    F -->|False| H["Fallback / deoptimization"]
    H --> I["Update feedback"]
    I --> B
```

### 6.2. Why Is Speculative Optimization Effective?

Many programs exhibit strong locality:
- A call site usually sees only a few types.
- A function typically operates on a narrow data domain.
- Dependencies rarely change over long intervals.
- Branches often show skewed probabilities.

Specialization exploits this observed stability to cut repeated dispatches, lookups, branches, and checks.

### 6.3. Risks When Assumptions Fail

Without guards, specialized code could:
- Invoke the wrong implementation.
- Read fields at invalid offsets.
- Skip required validation.
- Execute unsupported CPU instructions.
- Return wrong results when values exceed ranges.
- Call into unloaded modules or reclaimed code.

Speculative optimization is therefore safe only when assumptions are guarded or protected by active dependency contracts.

## 7. Deoptimization and State Recovery

**Deoptimization** is exiting optimized code when an assumption no longer holds or when the runtime needs to revert to a more general execution mode.

### 7.1. Why Is Deoptimization Needed?

Optimized code may have:
- Inlined multiple functions.
- Eliminated checks covered by guards.
- Held values in registers.
- Eliminated or merged frames.
- Used specialized representations.
- Relied on observed types or dependencies.

When a guard fails, the runtime must resume execution as if those optimizations never altered observable semantics.

### 7.2. Deoptimization Must Reconstruct State

The runtime may need to restore:
- Corresponding logical execution position.
- Local variable values.
- Operand stack or frame state.
- Object representations.
- Exception/cancellation context.
- Relationships between inlined frames and original functions.

Metadata such as stack maps, deoptimization maps, or safepoint tables supports this reconstruction.

### 7.3. Deoptimization Does Not Roll Back Side Effects

Deoptimization switches execution modes; it does not automatically undo I/O, database writes, or prior side effects. The runtime must align deopt points and side-effect ordering so operations are neither duplicated nor skipped.

### 7.4. On-Stack Replacement (OSR)

A runtime may start executing a function in an interpreter or generic code and transition an active loop into optimized code mid-flight. This mechanism is commonly called **On-Stack Replacement (OSR)**.

OSR transforms live execution state into the new representation at a safe point, complementing whole-function compilation before entry.

### 7.5. Guard Failures vs. Mandatory Deoptimization

A guard failure may simply route one call site to generic dispatch without deoptimizing the entire function. Broader deoptimization is needed when compiled code relied on assumptions across multiple sites or cannot safely continue inside the current compiled frame.

## 8. Dependency Tracking and Invalidation

Some optimizations depend on metadata or state that can change after code generation. The runtime must track dependencies to know when to invalidate code or caches.

### 8.1. What Is a Dependency?

Example dependencies:
- A type's method implementation.
- Class/interface hierarchy relationships.
- Module versions.
- Object layout/shape versions.
- CPU capabilities.
- Configuration or feature flags.
- Symbol targets in dynamic libraries.

Specialized code records which conditions it depends on.

### 8.2. Invalidation

When a dependency changes, the runtime can:
- Mark inline caches stale.
- Patch call sites back to a dispatcher.
- Mark compiled code invalid.
- Wait for running threads to reach safepoints.
- Deoptimize dependent frames.
- Recompile using updated profiles.

### 8.3. Invalidation and Concurrency

One thread may be executing code while another updates metadata or unloads a module. The runtime must coordinate:
- Never freeing code while threads execute inside it.
- Preventing call sites from jumping to stale entries.
- Synchronizing publication of new code.
- Ensuring cache invalidations propagate per memory ordering.
- Draining callbacks/frames before unloading dependencies.

### 8.4. Versions and Epochs

Version counters or epochs let guards detect state changes. When metadata updates, its version increments; specialized code compares the current version against its assumed version.

This mechanism must address counter overflow, lifetimes, and consistent publication. Versions are meaningful only if every relevant mutation updates them according to contract.

## 9. Profile-Guided Optimization and Feedback-Directed Optimization

These terms describe using observed execution data to guide compilers and runtimes.

### 9.1. Profile-Guided Optimization (PGO)

PGO typically involves:
1. Building the program with instrumentation or profiling support.
2. Running a representative workload.
3. Saving the resulting profile.
4. Rebuilding or optimizing code using that profile.
5. Verifying the profile still matches the target build and workload.

Compilers use profiles to optimize branch layouts, inlining decisions, code placement, and other choices.

### 9.2. Feedback-Directed Optimization (FDO)

FDO is the broader term for optimizations guided by observed feedback, whether gathered from build-time profiles or at runtime. PGO is typically one workflow using profiles to guide builds.

### 9.3. Adaptive JIT Optimization

A JIT can:
- Track hotness.
- Collect type feedback.
- Select functions/loops for optimization.
- Generate specialized code.
- Update inline caches.
- Deoptimize upon guard failures.
- Recompile as profiles evolve.

A JIT adapts to the live process's workload without rebuilding the entire application.

### 9.4. AOT with Profiles

An AOT compiler can consume profiles from previous runs to emit optimized code before startup. This avoids part of the warm-up cost, though profiles can diverge from new workloads.

### 9.5. High-Level Comparison

| Approach | When Feedback Is Collected | When Optimized Code Is Produced | Handling Profile Changes |
| --- | --- | --- | --- |
| Static optimization | No runtime profile needed. | Build time. | Rebuild when source/target changes. |
| PGO/AOT | Prior runs on workloads. | Build time. | Collect fresh profile and rebuild. |
| Adaptive JIT | In-process. | At runtime. | Update profile, specialize, or deoptimize. |
| Hybrid | Build-time and runtime. | Both build time and runtime. | Combine guards, invalidation, and rebuilds. |

## 10. Warm-Up and Profile Quality

Runtimes often need time to gather sufficient feedback and compile hot code. This phase is commonly called **warm-up**.

### 10.1. Cold Paths vs. Hot Paths

- Cold paths execute rarely and rarely justify optimization investment.
- Hot paths execute frequently or consume major resources.
- Warm-up lets the runtime discover hot paths and gather data to guide specialization.

Not every runtime exhibits JIT warm-up. With AOT/PGO, many decisions happen before process launch. However, application caches, allocators, and data structures can still experience cold/warm states.

### 10.2. Representative Profiles

A profile is useful only if the collection workload resembles deployment traffic. Consider:
- Input distributions.
- Request-type mixes.
- Sets of types and object shapes.
- Branch frequencies.
- Concurrency and worker counts.
- Data sizes.
- Error and timeout rates.
- Dependencies and feature configurations.

A profile collected from a narrow test using one input type can over-specialize code for that test alone.

### 10.3. Profile Drift

Profile drift occurs when the current workload diverges substantially from the profiled workload:
- New users introduce different input distributions.
- New features reshape the call graph.
- New plugins appear.
- Traffic shifts seasonally.
- Dependencies or configurations change.
- Data volumes grow.

Adaptive runtimes respond with live feedback; AOT/PGO workflows require periodic profile recollection and rebuilds.

### 10.4. Profile Hygiene

Profiles should be tagged with:
- Build identity.
- Compiler/runtime versions.
- Target architecture and features.
- Workload/test suite identity.
- Collection timestamp.
- Relevant configurations.
- Instrumentation sampling rate and scope.

Avoid mixing profiles across incompatible builds or targets without explicit rules.

## 11. Choosing Specialization: Benefits and Costs

Specialization reduces hot-path work but introduces code and state to manage.

### 11.1. Benefits

- Fewer dynamic dispatches.
- Fewer redundant lookups and branches.
- Greater inlining opportunities.
- Exploitation of common layouts or value ranges.
- Target-CPU-tailored instruction selection.
- Improved locality and code placement.
- Lower overhead at hot call sites.

### 11.2. Costs

- Profiling/instrumentation overhead.
- Runtime guard checks along the path.
- Larger code footprint.
- Longer compilation/JIT times.
- Memory for metadata and inline caches.
- Deoptimization overhead when assumptions fail.
- Invalidation and synchronization overhead.
- Warm-up latency.
- Cache pressure from multiple code variants.

### 11.3. Code Bloat

Creating variants for every type, shape, or value range strains the instruction cache and raises compilation time. Runtimes must bound variant counts or revert to generic paths when specialization stops paying off.

### 11.4. Guard Hit Rate

A specialized path pays off when its guards succeed most of the time and saved work is substantial. If guards fail repeatedly, checking, fallback, and deoptimization costs can make performance worse than the generic path.

### 11.5. Do Not Optimize by Call Count Alone

A frequently called function that is very cheap per call may not be a bottleneck. A rarely called function handling large payloads or waiting on dependencies may matter far more. Combine hotness with CPU time, allocations, latency, and critical-path analysis.

## 12. Measuring Specialization Effectiveness

Optimizations must be verified using appropriate workloads and metrics.

### 12.1. Baseline

Before optimizing, record:
- Throughput.
- Latency P50/P95/P99.
- CPU time and cycles if available.
- Allocations and memory footprint.
- Compile/JIT time.
- Startup/warm-up time.
- Error rates and correctness.
- Hot-path profiles.

### 12.2. Specialization-Specific Metrics

- Invocations hitting specialized code.
- Guard success/failure rates.
- Inline cache hits/misses.
- Deoptimization counts.
- Number of active code variants.
- Code cache consumption.
- Invalidation counts.
- Time spent profiling and compiling.
- Generic fallback frequency.

### 12.3. A/B Testing and Workload Matrix

Compare builds with specialization enabled vs. disabled under identical workloads, configurations, and environments. Test:
- Representative workloads.
- Off-profile workloads.
- Small and large inputs.
- Monomorphic, polymorphic, and megamorphic call sites.
- Low and high load.
- Cold start and steady state.
- Cases with frequent guard failures.

### 12.4. Correctness Verification

Better speed means nothing if outputs shift. Compare:
- Outputs.
- Side effects and ordering.
- Exception/error behavior.
- Cancellation/deadline semantics.
- Races and thread safety.
- Behavior on out-of-profile inputs.

## 13. Common Design Mistakes

### 13.1. Treating Profiles as Guarantees

Profiles say "this happened often," not "this will always happen." Never omit guards simply because training runs or earlier production traffic never saw another case.

### 13.2. Guards That Miss Dependencies

Code may assume a method target never changes while checking only the object's type. If module reloading or overrides can change targets, guards/dependency tracking must cover method bindings too.

### 13.3. Unsynchronized Invalidation

One thread updates metadata while another executes code relying on stale caches. This can invoke wrong code or dereference freed descriptors. Coordinate invalidation with active frames and module lifetimes.

### 13.4. Unrepresentative Profiles

Profiles from a narrow workload misdirect compiler optimizations. Code may benchmark fast while slowing down in production.

### 13.5. Over-Specialization

Generating variants for every value or type causes code bloat, slow compilation, and cache misses. Favor a handful of high-payoff cases and handle the rest via the generic path.

### 13.6. Repeated Deoptimization

When workloads constantly shift types or shapes, code can repeatedly specialize and deoptimize. Detect unstable call sites and switch to a general strategy instead of recompiling endlessly.

## 14. Comprehensive Example: Specializing a Call Site

Suppose a runtime observes a call site usually receiving objects of Type A. The method is invoked via an interface, and generic dispatch requires a method-table lookup.

### 14.1. Generic Path

```text
function invoke(receiver, argument):
    target = lookup_method(receiver.runtime_type, METHOD_ID)
    return call(target, receiver, argument)
```

### 14.2. Guarded Specialized Path

```text
function optimized_invoke(receiver, argument):
    if receiver.runtime_type == TYPE_A:
        return call(TYPE_A_METHOD, receiver, argument)

    return generic_invoke(receiver, argument)
```

The guard ensures the direct call executes only when the receiver matches the assumed type. If Type B arrives, the generic path handles it accurately.

### 14.3. When the Hierarchy Changes

If the runtime supports loading modules or modifying method bindings, checking type alone may be insufficient. Code may depend on the target method or hierarchy version. The runtime needs dependency guards or invalidation when hierarchies change.

### 14.4. When the Call Site Becomes Polymorphic

If Type B appears frequently, the runtime can update the inline cache to two branches:
- Type A calls method A.
- Type B calls method B.
- Other types use generic lookup.

If the call site keeps encountering additional types, the runtime can transition to megamorphic dispatch to avoid generating excessive code variants.

## 15. Testing Specialization and Guards

Tests must verify both the fast path and fallbacks produce correct results, and that profile shifts do not compromise runtime consistency.

### 15.1. Testing Guards

- Guard passes and the fast path executes.
- Guard fails and the generic path executes.
- Values exactly on and outside range boundaries.
- Type changes after warm-up.
- Object shape changes.
- Dependency version increments.
- CPU features unavailable in target contexts when multiple variants exist.

### 15.2. Testing Deoptimization

- Guard failure inside compiled frames.
- Reconstructing local state and inline frames.
- Side effects before deopt are not duplicated.
- Exceptions and cancellations remain accurate.
- OSR transitioning from a generic loop to an optimized loop.
- Deoptimization while multiple threads run the affected code.

### 15.3. Testing Invalidation

- Method or module updates.
- Type hierarchy changes.
- Plugin unloading.
- Stale cache entries.
- Code variants invalidated while frames remain active.
- Function pointers or callbacks still referencing a module.

### 15.4. Testing Profiles

- Missing profile data.
- Corrupt or mismatched-build profiles.
- Workloads diverging from profiles.
- Post-deployment profile drift.
- Sampling noise or instrumentation overhead.
- Varying hotness thresholds.

### 15.5. Performance Testing

Measure baseline and optimized builds in the same environment, covering warm-up, steady state, cold start, guard failures, and code cache pressure. Never report only best-case fast-path numbers.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Profiles show a case always happens." | Profiles describe observed workloads; runtimes still need guards or fallbacks. |
| "Specialization means hard-coding a type." | Specialization builds a conditional fast path and must handle cases outside the assumption. |
| "A guard that passed once is always true." | State or dependencies can change; guards must check at the right scope and time. |
| "Inline caches store function return values." | Inline caches typically store dispatch/target lookup info at call sites. |
| "A monomorphic call site stays monomorphic forever." | Workloads change; new types can turn call sites polymorphic or megamorphic. |
| "A guard failure is always a bug." | Guard failures can be normal input or state changes; fallbacks must handle them. |
| "Deoptimization rolls back all side effects." | Deoptimization restores execution state; it does not undo committed I/O or transactions. |
| "PGO and JIT are the same mechanism." | PGO typically optimizes at build time from saved profiles; JIT collects feedback and compiles at runtime. |
| "Bigger profiles are always better." | Profiles must be representative and match build/target; noisy or skewed data misleads optimization. |
| "Warm-up only means warming caches." | Warm-up can include profiling, thresholding, compilation, and switching code variants. |
| "More specializations always run faster." | Code bloat, guard checks, compile time, and cache pressure can slow the system down. |
| "Invalidation just means clearing the cache." | Active code, frames, callbacks, and module lifetimes must also be coordinated. |
| "One fast-path benchmark proves effectiveness." | Also measure fallbacks, guard failures, cold start, tail latency, and off-profile workloads. |
| "Runtime checks can be dropped because profiles confirmed the data." | Profiles do not guarantee future inputs; dropping checks is legal only with another safety proof. |

## 17. Self-Check Exercises

### Exercise 1. Monomorphic Call Site

A call site has received Type A 10 million times in observations.

- What can the runtime optimize?
- Why is a guard still required?
- What should happen when Type B appears?

**Hint:** Use an inline cache and direct call/inlining for Type A; guard checks the type; Type B takes the generic path or updates the cache/specialization.

### Exercise 2. Branch Feedback

A branch was taken 99% of the time in profiles, yet new production traffic shows nearly a 50/50 split.

- Which optimization based on the old profile becomes less effective?
- Why must semantics remain correct?
- What should be re-measured?

**Hint:** Branch layout and hot/cold code placement may no longer fit. Both branches must still produce correct results; gather fresh profiles and measure branch behavior, throughput, and latency.

### Exercise 3. Guards and Object Shapes

Specialized code reads a field at a fixed offset. Objects can add fields and change shape at runtime.

- Which guard is needed?
- If the guard fails, how does the runtime respond?
- Why might checking type identity alone be insufficient?

**Hint:** Check shape/layout version or corresponding dependency. Fall back or deoptimize; a single type may allow multiple shapes.

### Exercise 4. Dependency Invalidation

A JIT inlines a method assuming the module will not change. Later, the module is reloaded.

- Which dependencies must be tracked?
- How must invalidation coordinate with running threads?
- When can old code be freed?

**Hint:** Track module/method versions and hierarchy. Patch/invalidate entries, deoptimize or wait for active frames to drain; free memory only when no borrowers remain.

### Exercise 5. Profile Drift

Profiles gathered from tests used inputs under 1 KB. Production begins sending buffers up to 10 MB.

- Which specialization might be misaligned?
- What do guards and the generic path protect?
- Which workloads should be added?

**Hint:** Value-range/small-buffer specialization may no longer represent traffic. Guards select the fast path within range; the generic path handles large payloads. Add production size distributions and measure memory and latency.

### Exercise 6. Deoptimization and Side Effects

A function writes to a file, then a later guard fails and the runtime deoptimizes.

- Can execution restart from the beginning of the function?
- Which metadata or deopt point is needed?
- How are side effects preserved?

**Hint:** Writes must not repeat. Deoptimize at a point with accurate state reconstruction and resume after the completed side effect, preserving semantic ordering.

### Exercise 7. Code Bloat

The runtime generates 30 code variants for one function due to diverse type/value profiles.

- Which costs can increase?
- When should execution fall back to the generic path?
- Which metrics guide that decision?

**Hint:** Code cache, instruction cache, compile time, and memory rise. Use the generic path when guard hit rates are low or payoff is minor; measure variant count, code size, hit/fail counts, latency, and compile cost.

### Exercise 8. Test Design

Design a test verifying specialization works for Type A and remains correct when Type B arrives after warm-up.

- Which outputs and side effects should be checked?
- How do you confirm guard failures entered the fallback?
- Which profile/cache states should be inspected?

**Hint:** Compare semantics against the generic implementation, verify targets/fallbacks via instrumentation or counters, and confirm IC state transitions with no stale dependencies.

## Takeaways

- Specialization builds optimized paths for common cases based on observed feedback.
- Profiles describe observed workloads; they do not guarantee future inputs or states.
- Type, call-site, branch, value-range, object-shape, and hotness feedback guide optimization.
- Monomorphic, polymorphic, and megamorphic describe call-site diversity; inline caches cut repeated dispatch cost.
- Guards verify assumptions before entering fast paths; on guard failure, runtimes need safe fallbacks or deoptimization.
- Speculative optimization is valid only when assumptions are guarded and dependencies are tracked.
- Deoptimization restores execution state without rolling back prior side effects.
- Invalidation must coordinate code caches, metadata, active frames, callbacks, and module lifetimes.
- PGO/AOT uses profiles from prior workloads; adaptive JITs gather feedback and specialize inside the current process.
- Warm-up and profile quality affect outcomes; workloads must be representative and profile drift must be monitored.
- Evaluate specialization via correctness, guard hit/fail rates, deoptimizations, code size, warm-up, throughput, and tail latency.
- These principles apply to **the runtime of programs and software in general**, independent of any specific programming language.
