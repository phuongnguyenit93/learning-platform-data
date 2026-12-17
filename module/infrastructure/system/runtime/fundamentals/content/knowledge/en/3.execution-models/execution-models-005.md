# Just-in-Time Compilation and Adapting to Live Data

## 1. The Problem: Why Does a Program Need Optimization After It Has Started Running?

When building software, compilation tools often do not yet know precisely how the program will be used: which functions will be called millions of times, which conditional branches will usually evaluate to true, which data types will appear most often, or whether a code path will become a bottleneck in the deployment environment. That information only becomes clearer once **the program actually operates**.

Some execution systems capitalize on this opportunity through **just-in-time compilation** (**JIT**) and **adaptive optimization** based on runtime observations. A system can start with a simple execution strategy, measure heavily used code paths, compile a faster version, and adjust when live behavior shifts.

This topic belongs to the **Execution Models** chapter of **RUNTIME_FUNDAMENTALS**, the module on *understanding runtime independent of programming languages*. Within the scope of this lesson, **runtime** refers to the operational process and execution environment of **programs and software in general**, not the name of one specific language runtime. The principles here can appear in virtual machines, browsers, query-processing engines, emulators, or systems capable of generating and running dynamic code.

**Key insight:** running a program and compiling a program are not necessarily mutually exclusive intervals. A system can **be executing code** while collecting observations to **recompile part of that code**, provided every active version preserves the behavior specified by the program.

## 2. Two Related but Distinct Ideas

| Term | Question It Answers | Characteristic |
| --- | --- | --- |
| **Ahead-of-time compilation (AOT)** | "How is code converted before a particular run begins?" | Usually happens at build, installation, or pre-deployment; may leverage measurements from prior runs |
| **Just-in-time compilation (JIT)** | "How is code compiled once the program is already active?" | Generates executable code during execution, on demand, upon thresholds, or per another policy |
| **Adaptive optimization** | "How does the system adjust execution strategy as it receives more evidence?" | Uses observed data to pick code regions, optimization levels, specialized assumptions, recompilation timing, or safe fallbacks |
| **Profile-guided optimization (PGO)** | "What real-world information informs optimization decisions?" | Uses call counts, hotness, branch frequencies, data shapes, etc.; profiles may be collected live or from a separate run |

**JIT does not automatically imply adaptive optimization.** A JIT compiler can simply translate input code into machine code on demand without collecting profiles to revise its policies. Conversely, an AOT compiler can use *profiles* gathered from test runs or production environments to produce a better artifact for future deployments.

The intersection examined closely in this lesson is **feedback-directed JIT**: both compiling at runtime and using observed data to guide and adjust compilation decisions.

## 3. A Typical Adaptive Lifecycle

In a system featuring interpretation or multiple compilation tiers, the flow may proceed as follows:

```mermaid
flowchart TD
    S["Start running program"] --> B["Execute via interpreter or baseline code"]
    B --> P["Collect execution profile: call counts, branches, data shapes"]
    P --> D{"Sufficient expected benefit to optimize?"}
    D -->|"Not yet"| B
    D -->|"Yes"| C["Compile hot region using observed info"]
    C --> I["Verify and install optimized version"]
    I --> G{"Do optimization assumptions still hold?"}
    G -->|"Yes"| F["Execute optimized code"]
    F --> P
    G -->|"No"| X["Return to general execution path / deoptimization"]
    X --> P
```

This is **an illustrative model**, not a mandatory lifecycle for all runtimes. Some systems compile directly the first time a function is called; some use sampling rather than inserting counters; some lack *deoptimization* fallback, lack an interpreter, or lack multiple compilation tiers.

### Main Actors

1. **Initial execution engine:** interprets intermediate code, runs lightly optimized compiled code, or uses another general strategy so the program can start promptly.
2. **Profile / feedback collector:** observes path frequencies and characteristics while the program operates.
3. **Decision maker (policy / hotness manager):** weighs which code regions should be compiled, at what optimization level, and when.
4. **Compiler:** converts code/internal representations into a new executable version, potentially applying safe profile-based transformations.
5. **Execution version manager:** puts new code into service, supports assumption checks, tracks state-recovery info, and swaps versions when necessary.

These components are **logical roles**: a real system can combine or distribute them in many ways.

## 4. What Is "Live Data"?

In the context of execution optimization, **live data** primarily refers to *observed behavioral information* of the program, for example:

| Observed Signal | What the System Can Infer | Possible Application |
| --- | --- | --- |
| **Function call count** | Is the function invoked frequently? | Prioritize compiling hot functions |
| **Loop iteration count** | Is there a small hot spot executing very many times? | Optimize loops, potentially switching straight to better code mid-loop |
| **Branch traversal frequency** | Which branch is more common? | Lay out favorable code paths, prioritize optimizing common branches |
| **Object types/shapes at call sites** | Does the same call site usually see one or multiple data shapes? | Specialize operations, make direct calls when guarded by checks |
| **Dynamic call targets** | Where does an indirect call actually point most often? | Inline or speed up the common call target |
| **Time spent and CPU samples** | Which code regions account for significant runtime? | Avoid wasting compilation effort on rarely executed code |
| **Assumption violation / deopt rate** | Does the optimized version repeatedly see unpredicted data? | Change strategy, recompile, or stop specializing |

A system does not necessarily collect all these signals. It may use **direct instrumentation** at certain points, periodic **sampling** of state, or a mix of both. Accuracy and overhead differ by approach.

For example, a program processes 1 million records. Initially, 98% of records are of kind A; after switching data sources, most records are of kind B. This is a shift in **observed input distribution**, which can make a prior optimization ineffective or cause it to fail specialization conditions.

Profile data informs **optimization decisions**, rather than proving future inputs will always match past inputs. Never equate "observed 98% A" with "the program only needs to handle A."

## 5. Identifying "Hot Code"

**Hot code** is a region of code used heavily or accounting for substantial cost relative to the rest of the work. Depending on the runtime, the unit can be a function, method, straight-line block, loop, execution trace, or another unit.

A simple policy may mark a function hot when:

```text
call_count(function) >= HOT_THRESHOLD
```

However, call count **is not always the best metric**. A function called 10 times taking several seconds per call can matter more than one called 10,000 times taking negligible time. Sophisticated runtimes may combine counters, sampling time, code size, CPU state, profile stability, and estimated compilation cost.

### Why Not Optimize Everything Immediately?

Compilation also consumes CPU, memory, and time. If a program is about to exit or a function only runs a few times, the time spent optimizing may never be recovered. Thus the system must balance:

**Costs incurred:** profiling + compilation + allocating/storing code + version-transition management.

**Expected benefit:** reduced total CPU time or latency across future executions.

Illustrative calculation (not measured data from a real runtime):

- One optimizing compilation takes **20 ms**.
- After compilation, each execution of that code runs faster by **50 ns** on average.
- Ignoring all other overheads, roughly **400,000 subsequent executions** are needed just to recoup the 20 ms compilation cost:

\[
\text{Break-even executions} = \frac{20\ \text{ms}}{50\ \text{ns}} = 400{.}000
\]

If only 10,000 executions remain, compiling can worsen **total processing time** even though each subsequent iteration is faster. In practice, one must also factor in profiling overhead, code memory, recompilations, and potential latency spikes when compilation triggers.

## 6. Tiered Compilation

A common strategy passes the same code region through multiple execution tiers:

| Illustrative Tier | Goal | Characteristics |
| --- | --- | --- |
| **Interpretation or generic handling** | Start fast, support all input cases | Low preparation cost; per-iteration execution may be slower |
| **Baseline compiled code** | Speed up early without spending much optimization time | Fast code generation; retains observation info if needed |
| **Optimized code** | Maximize gains on heavily called code regions | Uses deep analysis, live profiles, and verified transformations |
| **Replacement or fallback version** | Respond to changes in data types, code paths, or assumptions | Fall back to generic code, patch caches, or recompile depending on system |

Not every runtime has all four tiers. Some use two tiers; some interpret then compile; some always compile directly yet use multiple optimization levels.

```text
Execution time       t0                t1                t2               t3
                      |                 |                 |                |
One function's code  interpret ----> baseline -------> optimized ------> optimized
                                       ^                  ^               |
                                       |                  |               v
                                sufficiently hot     stable profile   guard failed?
                                                                          |
                                                                    fallback/recompile
```

The key virtue of **tiering** is avoiding paying the entire optimization cost at *startup*. A short-lived program can stay mainly in early tiers, whereas a long-running server can amortize heavier compilation costs over millions of subsequent runs.

## 7. Optimizations That Benefit From Runtime Profiles

### 7.1. Type or Data-Shape Specialization

Suppose a call site `process(item)` can receive various record kinds. When most inputs are `NumericRecord`, the runtime can build a specialized fast path for that kind. However, it **must still support** all other valid kinds per the program contract.

The pseudocode below illustrates the concept, not a specific language API:

```text
// Generic model: check and handle all valid record kinds
function process_generic(item):
    handler = resolve_handler(item.kind)
    return handler(item)

// Optimized model allowed when profiles show NumericRecord is very common
function process_optimized(item):
    if guard(item.kind == NumericRecord):
        return fast_numeric_path(item)  // specialized path
    else:
        return process_generic(item)    // all other cases remain correct
```

A **guard** is a condition check on which an optimization relies. When the condition fails, the system must handle it accurately: branch to a generic path, switch to less optimized code, or reconstruct state to continue in another execution tier.

The sketch above assumes `fast_numeric_path` has been verified semantically equivalent to the generic path for guard-satisfying inputs. A real runtime must account for side effects, observable ordering, exceptions, synchronization, and language/environment rules; **it cannot arbitrarily drop behavior just because it was rare in observed data**.

### 7.2. Inlining Based on Common Call Targets

When a dynamic call consistently resolves to the same target function, the optimizer can attempt to **inline** that function's body at the call site, reducing call overhead and unlocking further optimizations. If the target no longer matches, the guard check must route to correct handling.

Inlining has downsides: increased machine code size, potentially hurting instruction cache efficiency, longer compile times, and forcing recompilation when assumptions break. Systems therefore typically limit inlining depth and code growth.

### 7.3. Branch, Loop, and Data-Layout Optimization

If profiles indicate which branch is usually taken, the compiler can arrange a more favorable code layout. Some systems can hoist or eliminate repeated checks, optimize in-loop computations, exploit guarded value/type info, or apply optimizations also found in AOT compilers.

**The difference is not in the optimization names**, but in that the compiler can leverage **evidence from the current run** to decide where to apply them and recognize when assumptions stop being useful.

### 7.4. Inline Caches at Call Sites

Some systems keep a small cache of resolved results for dynamic operations (such as function or property lookups). When data shares the same shape or call target as last time, the system takes the fast path. Other cases update the cache or take the generic path.

*Inline caching* can pair well with JIT, yet it is itself a **lookup/execution acceleration technique** and does not inherently require emitting fresh machine code on every cache update.

## 8. Checked Assumptions, Deoptimization, and Recompilation

An optimization relying on 99% of requests being kind A must **remain correct** on the 1,000,001st request of kind B. The runtime can deploy a fast path for A paired with a **guard**. When a guard fails, common mechanisms include:

1. **Local fallback:** keep the optimized version intact, routing only the current invocation to a generic branch.
2. **Deoptimization:** leave the specialized version and reconstruct sufficient state to continue accurately in a more general execution tier.
3. **Recompilation:** use the updated profile to generate a more suitable version, if cost-effective.

```mermaid
sequenceDiagram
    participant Input as Input Data
    participant Opt as Optimized Code for Kind A
    participant Runtime as Runtime Coordinator
    participant Base as Generic / Lower-Tier Code
    Input->>Opt: Case A
    Opt->>Opt: Guard holds → fast path
    Opt-->>Input: Correct result
    Input->>Opt: Case B
    Opt->>Runtime: Guard fails
    Note over Runtime: Choose fallback or deoptimization
    Runtime->>Base: Transfer appropriate execution state
    Base-->>Input: Correct result for B
```

For deoptimization to be safe, the runtime may need to store **state-mapping metadata**: which register holds which variable/object value, which point corresponds in the generic code, stack/continuation state, and info supporting exceptions or garbage collection if present. This is why adaptive optimization is harder than simply "recompiling a function to make it fast."

### A Failing Guard Does Not Automatically Mean a Program Bug

A broken performance assumption does not imply invalid input. It may just be a valid data shape that appeared rarely during profiling. Provided the runtime has a correct fallback, the program still returns the right result, albeit possibly slower for that invocation.

Similarly, deoptimization can be normal system behavior. However, if it occurs too frequently (*optimization thrashing*), transition and recompilation overhead can outweigh expected gains. Well-designed runtimes typically enforce policies to prevent pointless loops, such as temporarily lowering optimization levels or waiting for profiles to stabilize.

## 9. Running Loops and Swapping Code at Safe Points

For a very long-running loop, waiting for the enclosing function to finish before using optimized code can miss the window of opportunity. Some systems support **on-stack replacement (OSR)**: switching currently executing code—usually at a designated point inside the loop—to another version while preserving required state.

```text
Loop starts in baseline code
        |
        v
  Many iterations → hot code detected
        |
        v
  Compile optimized loop version
        |
        v
  Reach suitable transition point (OSR entry)
        |
        v
  Transfer state → resume in optimized code
```

OSR is **not mandatory** in every JIT, nor can newly generated code swap in at any arbitrary CPU instruction immediately. The system must ensure live variable state, resumption points, exception semantics, synchronization, and other constraints are preserved.

Systems compiling on background threads must also coordinate when a new version is ready, how running threads are notified, and when old versions can be reclaimed. **Publishing executable code** involves state synchronization, memory permissions, and sometimes instruction-cache synchronization depending on hardware.

## 10. Differences Among Warm-Up, Steady-State Speed, and Tail Latency

In performance benchmarks, two runs of the same program can yield different numbers due to *warm-up* progress and compilation schedules.

### Commonly Observed Phases

| Phase | What May Be Happening | Measurement Consequence |
| --- | --- | --- |
| **Startup** | Loading code, initializing systems, executing in generic tier, possibly compiling initial code | App launch time or first-response latency may be high |
| **Warm-up** | Collecting profiles, detecting hot spots, compiling and promoting tiers | Throughput/latency shift noticeably across measurement windows |
| **Relative steady state** | Common code paths sit in appropriate tiers, fewer version transitions | Easier to compare long-term execution efficiency |
| **Load/data shift** | Data types or common branches change, guards fail, system adapts | Variance or temporary slowdowns may appear |

Not every program reaches a durable steady state. Multi-tenant systems, seasonal traffic, servers handling diverse request types, or short-lived programs may continuously shift profiles.

### Faster Per-Iteration JIT Can Still Slow Responses

If compilation runs on the request-handling path, a request may stall waiting for compilation. If compilation runs in the background, it still consumes CPU and memory, potentially contending with serving threads. Therefore:

- **Throughput:** work completed per unit time may increase after warm-up.
- **Average latency:** may drop, yet also depends on I/O, scheduling, and other components.
- **Tail latency (p95/p99):** may degrade during compilation bursts, deopts, GC, or CPU contention, even if the mean improves.
- **Startup/cold start:** tends to be more sensitive to code-preparation and counter overhead than a server running for hours.

One cannot claim "JIT is definitely faster than AOT" or "more optimization is always better." Choices must align with goals: startup time, steady-state throughput, memory, acceptable latency bounds, and workload diversity.

## 11. Preserving Semantics: The Boundary That Must Not Be Crossed

Changing the execution path is valid **only if observable program behavior still obeys system semantics and contracts**. This imposes strict requirements:

- **Correct for all valid inputs:** profiles reflect the past and cannot justify dropping unseen cases that the program still allows.
- **Preserve side effects:** ordering and visibility of I/O, synchronization operations, state updates, and exceptions must follow applicable rules.
- **Accurate state transfer:** fallback/deopt must never lose live values, replay already-occurred side effects, or skip required side effects.
- **Cooperate with memory management:** if the runtime has a GC, generated code must supply info needed to locate references, relocate objects, and reach safepoints per design.
- **Respect OS/hardware protection:** generated machine code regions must be allocated and made executable through valid mechanisms; some systems enforce write-xor-execute (W^X) rules or corresponding sandbox policies.

For example, seeing an expression evaluate non-zero 1 million times **does not allow** deleting the zero-value handler if zero remains valid with defined behavior. The compiler may only elide a check with **sound proof** or must protect the assumption with a guard/fallback.

### A Profile Is Not a Command

An execution profile is **statistical evidence** predicting optimization opportunities; it does not override semantic rules. "This branch has never occurred" may lead the system to place that branch on a slow path, but never makes that branch vanish from the cases the program must support.

## 12. End-to-End Example: A Record-Processing Service

Consider a service receiving records over a network and computing results per record kind. Initially, 95% of records are `NumericRecord`; after an upstream source change, that share drops to 30%.

### Before Having a Profile

The service uses a generic path: inspect the record kind, resolve the matching handler, and produce a result. This path is correct for `NumericRecord`, `TextRecord`, and all other valid kinds.

### After Running for a While

The runtime observes the handler site is invoked very frequently and nearly always receives `NumericRecord`. It decides compilation cost is worthwhile, emits a specialized fast path for that kind, and attaches a guard to handle other cases properly.

### When Workload Shifts

After the data source changes, many invocations no longer pass the guard. Depending on design, each call may go through fallback; the runtime can gather fresh profiles, revert to keeping the generic path, or optimize for the new input distribution.

| Milestone | Observation | Possible Decision | Performance Risk |
| --- | --- | --- | --- |
| Initial | Common kind unknown | Use generic/baseline code | Each run may be slower |
| Many subsequent runs | `NumericRecord` accounts for 95% | Generate specialized guarded code | Consumes compilation resources |
| After source change | `NumericRecord` drops to 30% | More fallbacks, re-profile | Increased guard/deopt overhead |
| Once stabilized | New distribution clearer | Keep generic version or re-optimize | Risk of over-specializing before load shifts again |

This is an **example of possible policies**, not a specification that every runtime makes identical choices or uses these exact percentage thresholds. The takeaway is the feedback loop **observe → decide → compile → verify assumptions → adjust**.

## 13. Important Trade-Offs and Limitations

| Potential Benefit | Cost or Limitation |
| --- | --- |
| Accelerating hot paths based on live behavior | Requires CPU for profiling and compilation |
| Specializing for current data distributions | Distribution shifts can trigger fallbacks/deopts |
| Deferring optimization to improve startup vs. optimizing everything upfront | Early outputs may be slower; warm-up time needed |
| Recompiling to adapt to load or environment | Increases complexity, risk of over-compilation |
| Retaining multiple code versions for tiering | Consumes **code cache** memory, increases instruction-cache pressure and code-lifecycle management |
| Self-tuning over long application runs | Short-lived programs may exit before recouping compilation cost |

For programs with little repeated code, short lifespans, or strict memory limits, JIT overhead can outweigh its gains. For long-lived services executing repeated operations with relatively stable data distributions, adaptive JIT can deliver substantial benefits. Both claims still require **measuring on representative workloads**.

Some environments restrict dynamic executable code generation; in those settings, systems can use AOT, interpretation, or solutions compliant with platform protections. JIT feasibility depends on the deployment environment, not just source code.

## 14. How to Measure Adaptive JIT?

A sound measurement methodology should clearly specify optimization targets and load generation:

1. **Define the workload:** request types, data sizes, type/branch distributions, concurrency level, I/O ratio, and run duration.
2. **Separate startup time from steady-state time:** measure *cold start*, warm-up, and the phase after hot regions are compiled.
3. **Repeat multiple times:** avoid conclusions from a single noisy run affected by OS activity, machine load, cache, GC, or CPU scheduling.
4. **Track resource usage too:** compiler CPU time, generated code memory, compile/recompile counts, deopt frequency, latency variance.
5. **Keep comparisons fair:** identical work, verified correct results, equivalent inputs, and documented hardware/environment conditions.
6. **Evaluate across distribution shifts:** observe performance after workload transitions from kind A to B, especially for long-running apps.

A minimal measurement table might look like:

| Metric | Reason to Measure |
| --- | --- |
| Time to first result | Check startup and initial compilation cost |
| Throughput after warm-up | Evaluate long-term benefit of optimized code |
| p50 / p95 / p99 latency | Distinguish typical performance from abnormal slowdowns |
| CPU spent on JIT / profiling | Understand resources consumed by optimization |
| Code cache memory and total RSS | Track code storage cost and memory footprint |
| Deopt / recompile counts | Assess stability of assumptions and policies |

**Pitfall:** a benchmark repeating a single function with one uniform data shape can make a specialized version look stellar while failing to reflect production services seeing varied inputs. Conversely, measuring only the first few requests overlooks post-warm-up gains. Match metrics to real operational objectives.

### Interpreting an Illustrative Result

Suppose Option A returns its first response in 30 ms, Option B in 70 ms; yet in steady state, B achieves 40% higher throughput. If the application is a run-once CLI tool that exits immediately, A may fit better. If the application is a service handling millions of requests per hour, B may be worth considering; still compare p99, memory, compile cost, and stability under realistic load. **Never choose based on a single metric.**

## 15. Distinguishing Commonly Confused Statements

| Claim | Assessment and Explanation |
| --- | --- |
| "Once code is running, it can no longer be compiled." | **False.** JIT creates new code while the program is active. |
| "JIT always uses execution profiles to adapt." | **False.** Some JITs compile strictly on demand; profile-guided adaptation is an additional capability. |
| "Only runtimes of one specific language have a JIT." | **False.** JIT and dynamic compilation also appear in query engines, browsers, emulators, and other execution systems. |
| "PGO always happens at runtime." | **False.** Profiles can be collected in an earlier run and fed into AOT compilation. |
| "Seeing 99% of inputs of kind A lets us discard kind B." | **False.** Optimizations must preserve valid behavior, typically via guards and fallbacks. |
| "Deoptimization proves the program computed wrongly." | **False.** It can be a normal mechanism when a performance assumption no longer holds. |
| "A frequently called function should definitely be optimized immediately." | **Insufficient data.** Consider remaining runtime, compilation cost, and expected payoff. |
| "Recompilation does not affect running requests." | **Cannot be assumed.** Even with background compilation, CPU and memory may face contention; some systems also coordinate version switches at safe points. |
| "JIT is definitely faster than AOT." | **False.** Outcome depends on workload, policies, compiler, startup targets, and resources. |
| "Hot code is always the most-called function." | **False as a generalization.** A loop or infrequently called heavy function can be the primary bottleneck. |

## 16. Self-Check and Applied Questions

**Question 1.** A program starts with lightly optimized code. After 10,000 calls, the runtime compiles a function into machine code. Is this JIT, adaptive optimization, or both? What extra information is needed to conclude?

**Question 2.** An optimized version was generated because earlier requests were mostly kind A. Upon receiving a valid kind B, what must the runtime do to preserve semantics?

**Question 3.** A program processes a small file and exits after 100 ms. One optimizing compilation takes 40 ms and saves only a few ms over the remaining work. Should this be regarded as a guaranteed beneficial optimization?

**Question 4.** A server achieves higher throughput after warm-up, yet p99 spikes sharply when load type shifts. Name at least two components or phenomena to observe.

**Question 5.** An AOT compiler uses metrics gathered from yesterday's test run to pick branch optimizations. Is this JIT for the current run? Does it use the profile-guided idea?

**Question 6.** A long loop is running in baseline code. The runtime compiled the loop into optimized code, but the enclosing function has not returned. What technique can allow switching to the new code at an appropriate point?

### Suggested Answers

1. **Definitely JIT compilation** if the code was actually compiled while the program was running. To confirm **profile-guided adaptive optimization**, one must know whether compilation decisions or code specialization relied on observed data (e.g., call counts, branches, types).
2. **Check the assumption** and execute a **correct handling path** for B: fallback, deoptimization, or a semantically equivalent version; it must never silently skip B.
3. **No.** The 40 ms cost can exceed all time saved before the program finishes.
4. Inspect **guard failure / deoptimization counts**, **recompilation**, **CPU consumed by JIT**, **GC**, resource contention, and slow paths under the changed load distribution.
5. **Not JIT for the current run** because compilation occurred prior to running. It is still **profile-guided optimization (PGO)**.
6. **On-stack replacement (OSR)** if the system supports transferring state at safe/appropriate points.

## 17. Key Takeaways for General Runtimes

An adaptive JIT model can be read along the chain:

```text
Initial execution
    ↓
Observe live behavior and data distribution
    ↓
Estimate benefit vs. compilation cost
    ↓
Compile / specialize a code region
    ↓
Execute new version with assumption checks
    ↓
Keep, fall back, deopt, or re-optimize as needed
```

In the **runtime of programs and software in general**, **JIT** answers *when code is compiled*, while **adaptive optimization** answers *why and based on what evidence the system chooses to alter execution strategy*. Combining both lets a program learn from live execution paths for **performance**, while always preserving correct behavior and controlling profiling, compilation, version-transition, and memory costs. This forms the foundation for understanding interpretation, bytecode, tiered compilation, profiling, and execution optimization across diverse software systems.
