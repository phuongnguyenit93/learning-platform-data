# Optimization Assumptions and Situations That Invalidate Them

The JIT compiler optimizes code based on both Java semantics and information gathered while the program runs. A method frequently called with one object type, a branch commonly taken, or a class hierarchy currently having only one implementation can help the compiler generate faster machine code. Yet runtime profiles describe only what the JVM has observed; they are not a promise that future workloads will stay the same.

To optimize aggressively, HotSpot can make checked assumptions (speculative assumptions), insert guards, or record dependencies on the class hierarchy. When an assumption no longer holds, the JVM must ensure the program still conforms to Java semantics. It can deoptimize compiled code, return to the interpreter or another compilation level, update profiles, and recompile with new information.

Therefore, deoptimization is a normal mechanism for maintaining correctness when optimization assumptions no longer fit. It does not automatically mean a bug, GC error, or application crash. What warrants investigation is which assumption broke, why the workload changed, and whether deoptimization/recompilation cost affects latency or throughput.

This lesson belongs to the **Optimization and Deoptimization** chapter of the `RUNTIME_JVM_RUNTIME` module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also practices reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and tune runtime behavior.

After this lesson, you will be able to:

- Distinguish Java semantics from profile-based optimization assumptions.
- Explain profile-guided optimization and speculative optimization.
- Recognize monomorphic, polymorphic, and megamorphic assumptions at call sites.
- Explain inlining, class hierarchy analysis, and dependency invalidation.
- Identify changes in data types, branches, nulls, exceptions, and class loading that can make old profiles unrepresentative.
- Describe the roles of guards, uncommon traps, deoptimization, and recompilation.
- Understand the relationship among escape analysis, scalar replacement, lock elimination, and object state reconstruction.
- Distinguish deoptimization from OSR, tier transitions, and runtime errors.
- Read compilation/deoptimization information using logs, JFR, and HotSpot diagnostic tools.
- Design benchmarks and rollouts to detect workload shifts and outdated optimization costs.

## 1. Program semantics and optimization assumptions are two separate layers

The JIT compiler must preserve behavior defined by Java. It is allowed to change how execution happens as long as observable outcomes still conform to program semantics.

Information used by the compiler can be split into two groups:

- **Program semantic truths:** type rules, control flow, visibility under the Java Memory Model, exception semantics, class initialization, and language/runtime constraints.
- **Profile information:** commonly appearing object types, which branch is usually taken, which methods are called frequently, how many times loops run, how many receiver types a call site sees, and observed runtime characteristics.

Profiles help the compiler pick an optimization strategy. However, they can change when inputs, traffic, class loading, or application state change.

### Example of a profile-based assumption

~~~java
interface Renderer {
    int render();
}

final class FastRenderer implements Renderer {
    public int render() {
        return 1;
    }
}

final class DetailedRenderer implements Renderer {
    public int render() {
        return 2;
    }
}

int execute(Renderer renderer) {
    return renderer.render();
}
~~~

If the call site in `execute()` almost always receives `FastRenderer`, the profile may show only one receiver type. The JIT can inline `FastRenderer.render()` and insert a guard checking whether the receiver has the type expected by optimized code.

If `DetailedRenderer` later begins appearing at the same call site, the single-type assumption no longer represents the workload. The guard can fail, leading to an uncommon trap/deoptimization or prompting the compiler to recompile with a polymorphic profile.

### Profiles are not an application contract

You should not write code assuming that:

- A method will always receive the same implementation.
- A branch will always be true.
- A field will always hold the same value.
- A class hierarchy will gain no further implementations.
- A method will always be JIT-compiled at a specific tier.
- A single warm-up benchmark represents all production traffic.

Application contracts must come from data types, APIs, validation, and business logic. Profiles are merely runtime data helping the JVM optimize common execution paths.

## 2. Profile-guided optimization and speculative optimization

**Profile-guided optimization (PGO)** uses collected execution data to decide how to optimize. In HotSpot, the interpreter and compilation tiers can gather information on invocations, back edges, branches, receiver types, and other behaviors.

**Speculative optimization** is optimizing based on an assumption that appears true from profiles or runtime state, paired with a mechanism to detect when the assumption stops holding.

For example, if a call site sees only one implementation, the compiler can generate code equivalent to a direct call instead of keeping general virtual dispatch. To preserve correctness, optimized code needs an appropriate guard or dependency.

### General workflow

~~~text
Method executes in interpreter / lower tier
                  |
                  v
       Runtime profile is collected
                  |
                  v
      Compiler selects an optimization
                  |
                  v
       Optimized machine code runs
                  |
                  v
       Guard/dependency still valid?
              /           \
            yes            no
             |              |
             v              v
       Keep optimized    Uncommon trap /
          execution      deoptimization
                            |
                            v
                    Resume with valid state
                            |
                            v
                    Update profile / recompile
~~~

The diagram is a conceptual model. HotSpot has multiple tiers, profile kinds, and handling paths; not every deoptimization follows the exact same sequence or always triggers immediate recompilation.

### Why does the compiler accept controlled risk?

A general code path must handle many possibilities. If the profile shows one possibility is overwhelming, the compiler can optimize the common path and shift rare cases to a slow branch or uncommon trap.

In exchange, the JVM must retain enough information to resume correct execution when an assumption fails. This is why optimized machine code is often accompanied by guards, dependencies, and deoptimization metadata.

## 3. Monomorphic, polymorphic, and megamorphic call sites

A call site is a bytecode location where the program invokes a method. Profiles at a call site can show how many receiver types have appeared.

| Call-site shape | Characteristics | Typical optimization direction |
|---|---|---|
| Monomorphic | Predominantly only one receiver type | Inline the common implementation with guard/dependency |
| Bimorphic | Two common receiver types | Can emit two type-check branches and inline both |
| Polymorphic | Multiple receiver types | Can use type checks/dispatch or selective inlining strategy |
| Megamorphic | Many receiver types, diverse distribution | Usually hard to inline deeply; may use general dispatch |

Exact thresholds and handling depend on the compiler, profile, and JDK version. Do not treat a fixed receiver count as a universal rule for every call site.

### When a call site shifts from monomorphic to polymorphic

Initially:

~~~text
execute(renderer)
       |
       v
FastRenderer only
       |
       v
Inline FastRenderer.render()
       |
       v
Guard: receiver is FastRenderer
~~~

After the workload changes:

~~~text
execute(renderer)
       |
       +------> FastRenderer
       |
       +------> DetailedRenderer
~~~

A guard for `FastRenderer` can fail when `DetailedRenderer` arrives. The JVM can exit the optimized code segment at an uncommon trap, continue from an equivalent state in the interpreter or an appropriate tier, update the profile, and consider recompiling.

### Why does a new implementation appear?

- A plugin is loaded after startup.
- A class loader loads a different implementation.
- A feature flag switches implementations.
- New traffic flows through the same call site.
- A proxy or decorator object is added.
- A framework changes the kind of object injected.

If a benchmark uses only one implementation, it can evaluate performance too optimistically compared to production with multiple receiver types.

## 4. Inlining and its accompanying assumptions

Inlining replaces a method call with the called method's body inside the caller. It reduces call overhead and lets the compiler spot further optimization opportunities like constant propagation, dead code elimination, or cross-method escape analysis.

Example:

~~~java
int square(int value) {
    return value * value;
}

int calculate(int input) {
    return square(input) + 1;
}
~~~

After inlining, the compiler can optimize `calculate()` as a single continuous expression if conditions permit.

### Inlining virtual methods

A virtual call normally requires dispatch based on runtime type. If the profile shows a single receiver type, the compiler can speculatively inline that implementation with a guard.

When another receiver type appears, the guard may cease to hold. The JVM must still invoke the proper implementation under dynamic dispatch semantics.

### Factors that make inlining unsuitable

- The call site receives additional receiver types.
- The called method grows too large or has too many branches.
- Increased code size reduces instruction cache efficiency.
- The profile no longer represents the current workload.
- A class hierarchy dependency is invalidated.
- Recompilation with a new profile makes a different decision.

Inlining does not always make code faster. Excessive inlining can bloat code and increase pressure on the instruction cache or code cache.

## 5. Class hierarchy analysis and class loading

Class hierarchy analysis (CHA) lets the compiler reason about implementations that can exist in the hierarchy at compile time. If the JVM knows a virtual method has only one available implementation, it can optimize the call under that assumption.

However, Java supports dynamic class loading. A new class can be loaded after the method has already been compiled. If the new class breaks the CHA assumption, the JVM needs to invalidate code depending on that assumption or use appropriate guards.

### Conceptual example

~~~java
interface PaymentMethod {
    int fee();
}

class CardPayment implements PaymentMethod {
    public int fee() {
        return 2;
    }
}
~~~

At one point, `CardPayment` may be the sole loaded implementation. A method calling `PaymentMethod.fee()` can be optimized based on the current class hierarchy.

Later a plugin loads:

~~~java
class WalletPayment implements PaymentMethod {
    public int fee() {
        return 1;
    }
}
~~~

The JVM must not continue returning `CardPayment`'s result for `WalletPayment`. Dependency invalidation or guards ensure dynamic dispatch remains accurate.

### Dependency invalidation

A compiled method can record dependencies on the class hierarchy or runtime state. When class loading renders a dependency invalid, the JVM can mark compiled code `not entrant` or require deoptimization on running frames, depending on the case.

Not every class load causes code to deoptimize. Only genuinely affected dependencies need handling.

### Sealed classes and final classes

Final classes, final methods, or sealed hierarchies can help the compiler infer implementation bounds under Java semantics. Still, distinguish between:

- True language constraints.
- Hierarchy information at compile time.
- Speculative assumptions backed by dependencies or guards.

Do not confuse a temporary profile observation with a guarantee that no subclass can exist.

## 6. Branch profiles and shifting input distributions

The JIT can collect information on branch frequencies. If a branch is taken almost every time, the compiler can lay out code or optimize the common path.

~~~java
int classify(int value) {
    if (value >= 0) {
        return fastPath(value);
    }
    return slowPath(value);
}
~~~

If benchmarks supply only positive numbers, profiles may treat the `value >= 0` branch as overwhelmingly common. Production starting to receive many negative numbers can make the slow path run much more often.

### Old profiles stop representing new workloads

Common changes:

- Input distribution shifts over time.
- New features create additional request types.
- Seasonal or tenant-based traffic shifts.
- Unusual data appears.
- Cache hit/miss ratios change.
- Error paths become common execution paths when dependent services fail.

When a rare branch runs, optimized code may go through an uncommon trap or simply execute the general branch if the compiler retained it in code. Exact behavior depends on the optimization type.

### CPU branch prediction and JIT branch profiles

Two related yet non-identical concepts:

- A JIT branch profile is runtime JVM data used during compilation.
- A CPU branch predictor is hardware predicting branch direction in executing machine code.

A workload shift can affect both JIT profiles and branch predictors. However, do not conclude every branch miss leads to deoptimization. CPU branch mispredictions usually just hurt pipeline efficiency; deoptimization is a runtime mechanism triggered when a compiled code assumption/guard becomes invalid.

## 7. Nulls, exceptions, and rare paths

A method may routinely receive non-null values, throw no exceptions, or skip error branches. The JIT can optimize the common path and handle rare paths differently.

~~~java
int length(String value) {
    return value.length();
}
~~~

If the profile shows `value` is almost always non-null, the compiler can optimize null checking or use implicit null checks depending on runtime capabilities. Yet if `null` arrives, the program must still throw `NullPointerException` properly.

### Exception paths

Exceptions are usually rare, expensive paths. The compiler can optimize the normal path and leave exception paths less optimized. When a workload shifts toward throwing exceptions frequently, throughput can drop significantly.

Do not use exceptions for normal control flow on hot paths when cost and frequency are unsuitable.

### Uncommon traps

An uncommon trap is a HotSpot mechanism for handling a situation the compiler considers rare or outside the normal optimized path. When it occurs, the runtime can deoptimize the frame, record updated profile information, and decide whether to recompile.

An uncommon trap does not mean an exception in every case and is not always an error. It is part of the speculative execution strategy.

## 8. Escape analysis, scalar replacement, and lock elimination

Escape analysis checks whether an object escapes the scope analyzed by the compiler. If the compiler proves an object does not need to exist as an ordinary heap allocation, it can apply scalar replacement or remove certain synchronization operations.

Example:

~~~java
class Point {
    int x;
    int y;
}

int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;

    return point.x * point.x + point.y * point.y;
}
~~~

If `Point` does not escape the method and the compiler optimizes it, the allocation can be eliminated; fields can be held as scalar values in registers or stack state rather than a full heap object.

### What makes an object escape?

- Returning the object from the method.
- Storing the object in a field of a longer-lived object.
- Storing it in a static field or shared collection.
- Passing it to a method the compiler cannot sufficiently analyze.
- Placing the object into a callback or task executed later.
- Passing it to native code in a way that exposes the reference.

When an object truly needs sharing or outlives the analyzed scope, the compiler cannot apply the same scalar replacement strategy for that path.

### Lock elimination

If an object monitor is used by only one thread and the object does not escape, the compiler can remove unnecessary lock/unlock operations.

If the object becomes shared or potentially escapes, the proof conditions may no longer hold in a new compilation. Do not blindly assume all `synchronized` blocks on local objects are eliminated.

### Deoptimization and virtual object reconstruction

When a compiled frame must deoptimize, the JVM must reconstruct state equivalent to bytecode state. A scalar-replaced object may need to be materialized into a heap object so the interpreter or frame can keep using it under Java semantics. Compiled code metadata can describe virtual objects and fields to restore.

This explains why deoptimization still preserves correctness even when an object was not allocated as a normal heap object in optimized code.

### Not every escape causes immediate deoptimization

Escape analysis is usually a compile-time analysis outcome. If another code path makes an object escape, a new compilation may stop applying that optimization. Only violated guards/dependencies or specific runtime conditions trigger deoptimization; do not assume any reference escape immediately deoptimizes the whole method.

## 9. Constant folding and stable-value assumptions

Constant folding replaces precomputable expressions with computed values. The compiler may do this only when it has sufficient basis to preserve semantics.

~~~java
static final int BUFFER_SIZE = 4096;

byte[] createBuffer() {
    return new byte[BUFFER_SIZE];
}
~~~

A `static final` primitive or `String` initialized with a constant expression can be a compile-time constant under Java rules. Consuming classes can embed that value under constant-variable semantics.

Yet not every `final` field is a compile-time constant.

~~~java
static final Config CONFIG = loadConfig();
~~~

`CONFIG` is a final reference, yet the object it points to may be mutable. `final` does not mean every field inside the referenced object is immutable.

### Stable values and runtime assumptions

HotSpot can leverage field or class-initialization information in specific optimizations. When a value is not genuinely immutable or a dependency is invalidated, code must have mechanisms ensuring correctness.

Do not rely on assuming the JIT "will definitely constant-fold" a field simply because it is declared `final`. Distinguish compile-time constants, final references, immutable objects, and profile-based speculation.

## 10. Loop optimization and iteration-count assumptions

Compilers can optimize loops via:

- Loop unrolling.
- Loop peeling.
- Range check elimination.
- Hoisting invariant code.
- Vectorization in suitable cases.
- OSR to move a running loop into compiled code.

Example:

~~~java
int sum(int[] values) {
    int total = 0;

    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }

    return total;
}
~~~

The compiler can prove certain boundary conditions and remove repeated range checks across part of the loop.

### Changes that can make loop profiles unrepresentative

- Array lengths change dramatically.
- Loops frequently exit early in production.
- Input sizes are much larger than in benchmarks.
- Branch distributions inside the loop change.
- Exceptions appear in the loop body.
- Code paths gain new side effects or synchronization.

If an optimization assumption backed by a guard breaks, the runtime can deoptimize. If no speculative assumption is violated, code may simply run slower because the workload differs from the profile.

### OSR is not deoptimization

On-Stack Replacement (OSR) lets the JVM move a running loop from the interpreter or a lower tier into compiled code at a suitable point. Deoptimization goes the opposite way: exiting compiled code to resume in another execution representation.

Both mechanisms can occur in a single method's lifecycle, yet their purposes differ.

## 11. Changes that commonly invalidate optimization assumptions

| Change | Old assumption might be | Possible visible impact |
|---|---|---|
| Loading a new implementation | Call site has only one receiver type | Guard failure, dependency invalidation, deoptimization, or recompilation |
| Traffic distribution shifts | One branch is almost always true | New profile, different branch path, lower performance |
| Nulls begin appearing | Input is always non-null | Rare exception/guard paths trigger |
| Exceptions surge | Error path is very rare | Throughput drops, profile and compilation strategy change |
| Object starts escaping | Object lives only inside the method | Scalar replacement/lock elimination no longer applies to new compilations |
| Class loader/plugin changes | Current hierarchy is stable | CHA dependencies may be invalidated |
| Method grows | Method is small and worth inlining | Inlining rejected or code layout changes |
| Unrepresentative warm-up | Profile mirrors production | Compilation picks a poorly suited strategy |
| CPU quota or core count changes | Runtime has resources similar to benchmark | Throughput and scheduling change even without deopt |
| JDK/flags change | Compiler and collector behavior stays the same | Tiering, thresholds, and optimizations may differ |

A workload shift does not necessarily cause deoptimization. It can simply make existing code less efficient. Deoptimization happens only when a specific assumption/guard/dependency becomes invalid or the runtime encounters a situation requiring exit from compiled code.

## 12. How does deoptimization happen?

Compiled code typically contains metadata so the JVM can determine bytecode position, local variables, operand stack, and object state needed if it must leave compiled execution.

When a guard fails or a dependency is invalidated, the JVM can:

1. Identify the deoptimization point or uncommon trap.
2. Pause or transition the running frame using the appropriate runtime mechanism.
3. Use debug metadata to reconstruct state equivalent to bytecode.
4. Materialize virtual objects if needed.
5. Continue execution in the interpreter or an appropriate tier.
6. Update profiles and potentially recompile later.

~~~text
Optimized compiled frame
          |
          v
 Guard fails / dependency invalidated
          |
          v
 Deoptimization metadata
          |
          v
 Reconstruct bytecode-level state
          |
          v
 Interpreter or lower-tier execution
          |
          v
 Collect updated profile
          |
          v
 Possible recompilation
~~~

This is a general conceptual model. Deoptimization can affect one frame or multiple related frames depending on dependencies and stack state; the entire JVM does not necessarily fall back to the interpreter.

### Why must state be reconstructed?

A Java program must continue observing outcomes as if execution followed bytecode semantics. If the compiler eliminated allocations or inlined multiple methods, the JVM still needs to restore the state required for exceptions, stack traces, debuggers, and execution to remain valid.

### Can deoptimized code be recompiled?

Yes. Once the profile updates, the compiler can produce a new, better-suited compiled code version. A method might also not be recompiled immediately if it is no longer hot enough, if compilation is delayed, or if the code is no longer called frequently.

## 13. Deoptimization, invalidation, uncommon traps, and tier transitions

These terms are related yet not synonymous.

| Term | Meaning |
|---|---|
| Deoptimization | Exiting compiled code and continuing in another execution representation with reconstructed state |
| Uncommon trap | Runtime handling path for a situation the compiler deemed rare or requiring exit from the optimized path |
| Dependency invalidation | An assumption/dependency relied on by compiled code is no longer valid |
| Not entrant | Code state not chosen for new calls; running frames may still need separate handling |
| Recompilation | Compiler generates a new code version, potentially using updated profiles |
| Tier transition | Method moves between interpreter and compiler levels in tiered compilation |
| OSR | Transitions a running frame/loop into compiled code at an appropriate point |

Do not conclude deoptimization is a bug just because logs show an uncommon trap line. Inspect frequency, reason, code location, and latency impact.

## 14. When is deoptimization normal, and when should it be investigated?

### Usually normal

- A new class/plugin changes the class hierarchy.
- A call site starts receiving a new receiver type.
- A rare branch runs for the first time.
- Profiles change after the warm-up phase.
- The runtime updates information and recompiles.
- The compiler exits a speculative fast path to use a general path.

### Warrants further investigation

- Deoptimization repeats very frequently in hot methods.
- The same guard repeatedly fails and the method keeps recompiling under the old assumption.
- Latency spikes coincide with recompilation or code invalidation.
- Production workloads differ substantially from benchmark profiles.
- Class loading/plugin churn occurs continuously on request paths.
- Many uncommon traps fire on paths that are not actually rare.
- Throughput drops after rollout despite equivalent inputs and traffic.

### Distinguish from other issues

- **Exception:** the program actually throws an exception under Java semantics.
- **GC pause:** the collector pauses application threads.
- **Safepoint:** the JVM brings threads to a safe state for a runtime operation; safepoints serve many tasks and are not synonymous with deoptimization.
- **OS context switch:** the OS switches CPUs among native threads.
- **CPU branch misprediction:** hardware mispredicts a branch; not itself deoptimization.
- **JIT compilation:** produces compiled code; does not mean old code was deoptimized.

## 15. Reading compilation and deoptimization in HotSpot

Diagnostic tools and flags can vary across JDKs. Verify on the exact runtime in use.

### PrintCompilation

~~~bash
-XX:+PrintCompilation
~~~

This flag prints method compilation details, tiers, and related states. Output helps show which methods were compiled and when compilation occurred.

### PrintInlining

~~~bash
-XX:+UnlockDiagnosticVMOptions
-XX:+PrintInlining
~~~

`PrintInlining` provides information on inline decisions and reasons some calls were not inlined. Read it together with compilation logs for context.

### Unified logging

On modern JDKs, compilation- and deoptimization-related logging can be enabled with runtime-supported unified logging tags, such as:

~~~bash
-Xlog:jit+compilation=debug
~~~

Tags and log levels can vary by JDK build. Check runtime output and documentation; do not assume every tag exists across all versions.

### LogCompilation

~~~bash
-XX:+UnlockDiagnosticVMOptions
-XX:+LogCompilation
~~~

`LogCompilation` can generate a detailed XML file covering compilation, inlining, and runtime events. Files can grow large; enable only for needed measurement windows and store alongside JDK/flag metadata.

### jcmd

Useful commands on HotSpot:

~~~bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
jcmd <pid> VM.flags
~~~

These commands report the compilation queue, code cache, and JVM flags at observation time. Available commands and output may depend on the JDK.

### Java Flight Recorder

JFR can record compilation, code cache, CPU, allocations, and some deoptimization events depending on version/runtime and recording settings:

~~~bash
jcmd <pid> JFR.start name=jit-study settings=profile duration=60s filename=jit-study.jfr
~~~

Then analyze the recording with JDK Mission Control or a compatible tool. Not every default profile enables every event; inspect the recording's event settings and metadata.

## 16. Reading logs: an interpretation example

Suppose compilation logs show `execute(Renderer)` was compiled with optimization after profiles observed only `FastRenderer`. Later, logs show an uncommon trap at the call site and a new compilation appears.

This can be interpreted as the following sequence:

1. The call site was initially monomorphic.
2. The compiler inlined `FastRenderer.render()` based on the profile.
3. Another receiver type arrived.
4. The relevant guard or assumption no longer held.
5. The runtime left the optimized path and updated the profile.
6. The compiler could generate new code with general dispatch or inline multiple implementations.

This is a hypothesis to verify against specific logs, not a conclusion from a single log line. Cross-check method, bytecode index, trap reason, tier, compilation ID, and when the workload shifted.

### Questions when reading logs

- Which method was deoptimized?
- Which compilation ID/tier was active?
- At which bytecode position did the trap occur?
- Was the reason a type check, class dependency, or some rare condition?
- Did deoptimization repeat?
- Was the method recompiled afterward?
- How did the profile change afterward?
- Did latency/CPU/throughput fluctuate at the same time?

## 17. Designing benchmarks to avoid wrong profile assumptions

A benchmark can measure inaccurately if warm-up does not represent the measured workload or if profiles are polluted by setup.

### Separate warm-up and measurement

Warm-up gives the JVM a chance to load classes, gather profiles, and compile hot methods. Measurement should reflect the workload you intend to evaluate.

However, if warm-up calls only one implementation while measurement uses multiple implementations, profiles can skew. Conversely, if the benchmark uses an input distribution differing from production, results are unrepresentative.

### Use JMH

JMH supports:

- Warm-up iterations.
- Measurement iterations.
- Isolated JVM forks.
- State and input parameterization.
- `Blackhole` to avoid dead code elimination.
- Result analysis across multiple runs.

Do not write microbenchmarks with just a `nanoTime` loop and draw conclusions about JIT performance. The compiler can inline, constant-fold, or eliminate benchmark code in ways that render measurements unrepresentative.

### Test multiple profiles

For polymorphic call sites, benchmark scenarios such as:

- One receiver type.
- Two receiver types.
- Many receiver types.
- Changing receiver ratios.
- Warm-up and measurement sharing the same distribution.
- Warm-up differing from measurement to observe profile shifts.

The goal is to understand performance across workloads, not merely find the best number in the easiest case.

### Measure multiple metrics

- Throughput.
- Average latency and latency percentiles.
- CPU utilization.
- Compilation/deoptimization events.
- Allocation rate and GC activity.
- Code cache usage.
- Warm-up duration and startup time.

A change that increases mean throughput yet spikes p99 sharply may be unsuitable for latency-sensitive services.

## 18. Reducing unnecessary deoptimization

Do not try to eliminate all deoptimizations. The goal is avoiding workload churn or designs that force the compiler to keep optimizing under a profile only to break it repeatedly.

Approaches:

- Keep input types stable when business logic allows, without distorting the domain model just to please the JIT.
- Avoid routing unnecessarily many implementations through the same hot call site if responsibilities can be cleanly separated.
- Load plugins/classes with a clear lifecycle, avoiding unnecessary class hierarchy churn.
- Warm up with workloads close to production.
- Monitor traffic shifts and receiver type ratios.
- Avoid microbenchmarks representing only a single rare case.
- Check overly large methods or unsuitable inlining.
- Measure before changing code or JVM flags.

Do not force the compiler with strings of internal flags without evidence. Diagnostic or experimental flags can change across JDKs and add operational overhead.

## 19. Procedure for investigating performance drops after workload shifts

When an application runs fast after startup yet slows down once traffic changes:

1. **Identify timing:** did performance drop right after deploy, after class loading, after warm-up, or when traffic shifted?
2. **Compare workloads:** did input distribution, receiver types, branch frequency, exception rates, or cache hit ratios change?
3. **Identify hot methods:** use JFR, profilers, or compilation logs to locate CPU-consuming methods.
4. **Check tiers and compilation:** is the method in the interpreter, C1, or C2? Are there recompilations or deoptimizations?
5. **Find traps/dependencies:** inspect uncommon trap reasons, class loading, and call-site profiles.
6. **Measure impact:** did latency percentiles, throughput, CPU, code cache, or GC change?
7. **Create a representative benchmark:** use warm-up and measurement profiles close to production.
8. **Check across JDKs:** if runtime versions changed, compare compiler behavior and flags.
9. **Adjust design:** reduce profile churn or change call structure when backed by evidence.
10. **Re-measure:** run equivalent workloads and verify stable performance across phases.

If no deoptimization appears yet performance dropped, causes may include CPU cache, memory bandwidth, lock contention, GC, I/O, or simply heavier workload data. Do not assume every slowdown is caused by the JIT.

## 20. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| The JIT optimizes once and stays fixed forever. | Methods can compile multiple times and code can be invalidated/deoptimized. |
| Observed profiles guarantee the future. | Profiles reflect only workloads seen so far. |
| Deoptimization is a JVM bug. | It is a normal correctness mechanism when assumptions become invalid. |
| Every workload shift causes deoptimization. | Some changes merely make existing code less efficient; deopt requires specific runtime triggers. |
| A monomorphic call site stays monomorphic forever. | New receiver types can appear via traffic or class loading. |
| Virtual calls can never be inlined. | The JIT can inline based on profiles and guards/dependencies. |
| Class loading always deoptimizes the entire application. | Only code with affected dependencies needs invalidation/deoptimization. |
| CPU branch misprediction is deoptimization. | They are mechanisms at two different layers. |
| OSR and deoptimization are the same thing. | OSR transitions frames into compiled code; deopt exits optimized code. |
| Escape analysis always allocates objects on the stack. | Scalar replacement can eliminate allocations; it is not a general stack-allocation rule. |
| Every escaping object immediately deoptimizes the method. | Escape analysis is a compile-time analysis; only broken guards/dependencies or specific conditions require deopt. |
| Final fields are always compile-time constants. | Only constant variables per Java rules have constant-expression semantics; final references can point to mutable objects. |
| PrintCompilation alone explains every trap. | Needs combination with inlining, deoptimization reasons, JFR, and workload timeline. |
| Disabling deoptimization makes programs faster. | Deoptimization protects correctness; trying to disable it can break semantics or is unsupported. |
| Longer warm-up always makes benchmarks more accurate. | Warm-up must represent the workload without polluting measurement profiles. |

## 21. Self-check exercises

### Exercise 1: Call site changes receiver type

A method initially receives only `FastRenderer`. After a plugin loads, `DetailedRenderer` begins appearing at the same call site.

**Question:** Why can inlining based on a monomorphic profile become unsuitable? By what mechanism does the JVM preserve dynamic dispatch?

**Hint:** Guards, uncommon traps, profile updates, and recompilation.

### Exercise 2: Class hierarchy changes

A virtual method was optimized based on the sole loaded implementation. Later a class loader loads a new implementation.

**Question:** How can CHA dependencies be affected? Why does every class load not deoptimize the entire JVM?

**Hint:** Only compiled code depending on the assumption gets invalidated.

### Exercise 3: Branch distribution shifts

Benchmarks use only valid inputs; production begins receiving many invalid inputs and exceptions.

**Question:** How can branch/exception profiles change? How do you distinguish slowdowns from frequent error paths versus deoptimization?

**Hint:** Combine JFR, compilation logs, and exception rates.

### Exercise 4: Escape analysis

A local object initially does not escape a method. After refactoring, the object is stored in a shared collection.

**Question:** How can scalar replacement/lock elimination change in new compilations? Why does deoptimization need to reconstruct virtual objects?

**Hint:** Object graphs and bytecode state must be restored upon exiting compiled code.

### Exercise 5: Is deoptimization a bug?

Logs record an uncommon trap in a hot method after a rare receiver type appears.

**Question:** What details must be inspected before concluding this is a performance issue?

**Hint:** Trap reason, frequency, recompilation, latency, and post-trap profile.

### Exercise 6: Unrepresentative benchmark profile

Warm-up uses only one implementation, while measurement uses multiple implementations.

**Question:** How can results be skewed? Redesign the benchmark with JMH using multiple profiles and forks.

**Hint:** Warm-up and measurement must reflect the workload you want to understand.

### Exercise 7: Performance drops without deoptimization

After deploy, throughput drops; logs show no increase in deopt.

**Question:** What other causes should be checked? Why shouldn't the JIT be assumed the culprit?

**Hint:** GC, contention, allocations, CPU, I/O, cache locality, and workload complexity.

## 22. Key takeaways when analyzing optimization assumptions

When performance changes, separate three questions:

1. **What did the compiler assume?** Inspect profiles on receiver types, branches, nulls, exceptions, class hierarchy, and escapes.
2. **What changed?** Compare workloads, class loading, input distributions, code versions, and runtime configuration.
3. **How did the runtime respond?** Look for guard failures, uncommon traps, dependency invalidation, deoptimization, and recompilation; then measure the impact on latency/throughput.

The JIT optimizes based on profiles to accelerate common execution paths, yet profiles are not immutable contracts. Guards and dependencies detect when assumptions stop holding; deoptimization reconstructs valid state so the program continues under Java semantics, and recompilation can generate code suited to the updated profile. Use compilation logs, JFR, representative benchmarks, and workload analysis to pinpoint which assumption changed, rather than treating every deoptimization as an error or attempting to disable the JVM's recovery mechanism.
