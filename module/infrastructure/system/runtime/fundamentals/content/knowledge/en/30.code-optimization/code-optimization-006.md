# Constant Propagation, Dead Code Elimination, and Loop Optimizations

Programs frequently perform computations or control-flow branches whose results can already be inferred from prior information. A known value can be substituted directly into an expression; an impossible branch can be eliminated; a computation producing no observable effect can be deleted. Inside loops, computations invariant across iterations can be hoisted outside, while repeated calculations can be replaced with simpler updates.

These techniques reduce operation counts, branches, and redundant work. They commonly appear in compilers, runtime optimizers, JIT compilers, and code analysis systems. However, optimizations are valid only when they preserve all observable program behavior: results, side effects, required ordering, errors, synchronization, and execution environment rules.

This lesson belongs to the **Code Optimization** chapter of **RUNTIME_FUNDAMENTALS**. Here, "runtime" refers to the runtime of programs and software in general, not tied to any specific programming language. Examples use pseudocode and intermediate representations to explain principles applicable to ahead-of-time compiled code, interpreted code, and JIT-optimized code at runtime.

## 1. Why Can Code Be Optimized While Preserving Behavior?

A program can express the same outcome in multiple ways. For example:

```text
quantity = 4
unit_price = 25
total = quantity * unit_price
```

If the optimizer knows both inputs to the multiplication are constants, it can precompute `total = 100`. The program no longer needs to perform that multiplication at runtime.

Similarly:

```text
enabled = false
if enabled:
    send_notification()
else:
    record_status()
```

If `enabled` is guaranteed to be `false` at this point, the branch calling `send_notification()` cannot execute and can be eliminated from optimized code.

The critical requirement is preserving semantics: all observable outcomes and side effects before and after optimization must remain equivalent under the conditions the optimizer is permitted to assume.

## 2. Constant Folding and Constant Propagation

These two techniques often work together yet solve distinct problems:

- **Constant folding:** precomputing an expression when its operands are already constants.
- **Constant propagation:** forwarding a known constant value to places where the variable is used.

Original example:

```text
base = 6
factor = 7
product = base * factor
result = product + 1
```

Constant propagation substitutes the uses of `base` and `factor` with their known values. Constant folding evaluates `6 * 7` to `42`, then evaluates `42 + 1` to `43`.

Optimized code may become simply:

```text
result = 43
```

If `result` is also unused and the assignment has no side effects, dead code elimination can remove it next.

### 2.1. Constant Folding Is Not Always Legal

An expression may be folded only when the optimizer preserves arithmetic and error rules of the environment:

- Integer overflow may wrap, trap, or be undefined behavior depending on the model.
- Division by zero may raise an exception or error.
- Floating-point has NaN, infinity, signed zero, and rounding rules.
- Operations may carry side effects or read mutable state.
- An expression may depend on the environment, such as current time or random values.

The optimizer must never arbitrarily replace a runtime calculation with a compile-time result if doing so alters guaranteed behavior.

## 3. Propagating Constants Across Multiple Steps

Constant propagation can apply iteratively so a constant flows across multiple assignments:

```text
limit = 8
capacity = limit * 4
half_capacity = capacity / 2
message_size = half_capacity + 3
```

After propagation and folding:

```text
limit = 8
capacity = 32
half_capacity = 16
message_size = 19
```

If intermediate variables are no longer used, the optimizer can remove them. The result uses fewer instructions and may lower register pressure.

### 3.1. When a Variable Is Reassigned

A constant cannot be propagated past a point where the variable receives another value:

```text
mode = 2
use(mode)       // guaranteed to receive 2
mode = read_mode()
use(mode)       // value no longer known ahead of time
```

The constant value holds only within the region where the optimizer proves no intervening write occurs.

### 3.2. When Control-Flow Branches Merge

If two branches assign the same value, the variable after the merge point can still be constant:

```text
if condition:
    result = 10
else:
    result = 10

consume(result)
```

If the two branches assign different values, the optimizer generally cannot treat the variable as a single constant:

```text
if condition:
    result = 10
else:
    result = 20
```

In SSA representation, the merge point can use a phi node selecting the value from the corresponding predecessor. If all inputs to the phi node are the same constant, it can be replaced by that constant.

## 4. Data-Flow Analysis to Determine Which Values Are Constant

Optimizers typically track possible value states at each program point. A simple lattice model:

| State | Meaning |
| --- | --- |
| Constant(v) | Proven that the variable holds constant value v |
| Unknown/Overdefined | Value may vary or cannot be proven constant |
| Uninitialized/Undefined in analysis | Insufficient information yet at this analysis stage |

When two control-flow paths merge, the optimizer combines facts from each branch. It retains `Constant(v)` only if all reachable paths yield the same value and no write or side effect invalidates the assumption.

### 4.1. Control-Flow Graph

A control-flow graph (CFG) represents basic blocks and edges showing possible transitions between blocks. Constant propagation traverses the CFG to determine which paths values can flow through.

```mermaid
flowchart TD
    A["Entry: x = 5"] --> B{"condition?"}
    B -->|true| C["y = x + 2"]
    B -->|false| D["y = x + 2"]
    C --> E["Merge"]
    D --> E
    E --> F["use(y)"]
```

In this example, both branches use `x = 5` and assign `y = 7`. The optimizer can prove `y` is 7 at the merge block.

If one branch modifies `x`, or calls a function capable of mutating related state via aliasing, the analysis must reflect that.

## 5. Propagation Can Simplify Conditions and Branches

When a condition becomes constant, the optimizer can drop the unreachable branch:

```text
feature_supported = true

if feature_supported:
    use_fast_path()
else:
    use_compatibility_path()
```

Once `feature_supported` is known to be `true`:

```text
use_fast_path()
```

This is a form of **branch simplification** and can unlock further optimizations. If the eliminated branch contained intermediate computations no longer needed, dead code elimination can delete them.

### 5.1. Configuration-Dependent Conditions

Constants can originate from:

- Build configurations.
- Fixed feature flags in a deployment build.
- Specialized template/generic parameters.
- Constant arguments to an inlined call.
- JIT guards based on runtime assumptions.

Distinguish true contract constants from configuration values that are merely "usually true." If a configuration can change without rebuilding or without a guard, the optimizer must not treat it as an unconditional constant.

## 6. What Is Dead Code Elimination?

**Dead code elimination (DCE)** removes instructions or code segments that cannot influence the observable output of the program.

Example:

```text
temporary = 12 * 5
unused = temporary + 9
answer = 42
return answer
```

If the first two computations produce unused values without side effects, the optimizer can delete them.

### 6.1. Dead Values vs. Dead Instructions

A value may go unused while the instruction producing it cannot be deleted. For example:

```text
write_to_file(data)
unused_result = 5
return success
```

`unused_result` is a dead value, whereas `write_to_file` has side effects and cannot be deleted simply because its return value is ignored.

Optimizers must distinguish:

- Result values that are never used.
- Instructions with no side effects and no impact on behavior.
- Instructions with observable side effects.

### 6.2. Unreachable Code

Code unreachable from the entry point in the control-flow graph can be removed:

```text
return result
cleanup_unreachable()
```

However, cleanup is genuinely unreachable only if no language mechanism—such as `finally`/`defer`, destructors, exception cleanup, or special semantics—requires executing it.

## 7. Dead Store Elimination

**Dead store elimination (DSE)** removes writes whose stored value is guaranteed to be overwritten before any valid read or observation occurs.

Example:

```text
status = PENDING
status = COMPLETED
publish(status)
```

If the first assignment has no side effects and cannot be observed, it can be deleted.

However, if the first write is memory-mapped I/O, a volatile access, an atomic operation, or carries synchronization semantics, it is observable and must not be deleted under standard rules.

### 7.1. DCE vs. DSE

| Technique | What It Eliminates | Example |
| --- | --- | --- |
| DCE | Instructions/results not affecting behavior | Computing a value that is never used |
| DSE | Writes overwritten before being read | Assigning a variable, then overwriting it before any read |
| Unreachable-code elimination | Unreachable blocks | Statements after `return` with no cleanup semantics |

These techniques reinforce one another: DCE removes a computation, turning a write dead; DSE removes a write, leaving an upstream value unused so DCE can delete it as well.

## 8. Side Effects and Limits on Deleting Code

Optimizers must preserve operations that are observable or can alter behavior:

- I/O, file writes, sending messages, or network requests.
- Writes to shared memory.
- Atomic/volatile operations per the memory model.
- Calls to functions not proven free of side effects.
- Operations capable of throwing exceptions or trapping per semantics.
- Interactions with devices, timers, or system state.
- Cleanups mandated by language/runtime contracts.

Returning a value does not mean a function call can be deleted. For instance, a function may write a log entry and return a number; even if the number goes unused, the log write remains observable behavior.

### 8.1. Pure Functions and Effect Analysis

A pure function, by contract, depends only on its inputs and produces no observable side effects. If the optimizer proves a pure call cannot affect any outcome, it can eliminate or precompute it.

Never infer purity solely from a getter-like name or because one test run showed no side effects. Rely on annotations, metadata, body analysis, or trusted contracts.

### 8.2. Exceptions and Traps

Division can fail when the divisor is zero. Deleting a division merely because its quotient is unused could suppress an observable exception.

Similarly, a computation can trap on overflow or invalid memory access under the execution model. Optimizers must obey those exact rules.

## 9. Loop Optimizations: Why Are They Especially Important?

A loop can repeat the same body of work thousands or millions of times. Even a small redundant operation per iteration adds up to substantial cost.

Common goals:

- Moving invariant computations outside the loop.
- Reducing multiplications/divisions inside each iteration.
- Eliminating redundant branches or checks when proven safe.
- Reducing memory loads and stores.
- Leveraging vectorization or unrolling where suitable.

Loop optimization requires caution because altering evaluation order can affect results—particularly with floating-point math, overflow, aliasing, exceptions, and synchronization.

## 10. Loop-Invariant Code Motion

**Loop-invariant code motion (LICM)** moves computations whose results do not change across iterations out of the loop, provided the move preserves semantics.

Original example:

```text
for i from 0 to count - 1:
    scale = width * height
    output[i] = input[i] * scale
```

If `width` and `height` do not change inside the loop, the multiplication can be hoisted before it:

```text
scale = width * height
for i from 0 to count - 1:
    output[i] = input[i] * scale
```

The multiplication executes once instead of on every iteration.

### 10.1. Conditions for Safe Hoisting

The optimizer must prove:

- Operands are unmodified inside the loop.
- No alias or callback mutates the relevant data.
- The computation has no side effects.
- Executing it early cannot trigger an exception or trap in cases where the loop previously ran zero iterations.
- Results maintain identical overflow, floating-point, and ordering semantics.

For example, hoisting a potentially faulting memory access ahead of a loop could crash the program even when the loop runs zero iterations. The optimizer must preserve execution conditions or guard the hoisted work appropriately.

### 10.2. Hoisting Can Either Lower or Raise Cost

If the loop executes zero times, computing the expression beforehand creates new work. If the expression carries high register or memory pressure, leaving it inside a rare branch can be better. Optimizers can weigh profiles and execution likelihood.

## 11. Induction Variables and Strength Reduction

An **induction variable** changes predictably across iterations, typically incrementing or decrementing by a fixed amount each iteration.

Example:

```text
for i from 0 to count - 1:
    address = base + i * element_size
    process(address)
```

The expression `i * element_size` changes linearly. The optimizer can maintain the address by adding the stride each iteration:

```text
address = base
for i from 0 to count - 1:
    process(address)
    address = address + element_size
```

This is a form of **strength reduction**: replacing a costlier operation with a cheaper one when appropriate for the target architecture's real costs.

### 11.1. Derived Induction Variables

If a loop uses both `i` and `2*i`, the optimizer can maintain a derived variable incremented by 2 per iteration:

```text
double_i = 0
for i from 0 to count - 1:
    use(double_i)
    double_i = double_i + 2
```

This avoids multiplication inside the loop body. Still, modern CPUs and compilers often optimize scaling into addressing modes or cheap instructions, so measure on the actual target architecture.

### 11.2. Overflow and Termination Conditions

Induction variables can overflow. If addition wraps, traps, or carries special semantics, changing the representation can alter termination conditions. For example, transforming a comparison into a countdown loop is valid only when value ranges and overflow behaviors are preserved.

## 12. Loop Unrolling and Vectorization

Two related techniques can cut loop overhead:

- **Loop unrolling:** replicating the loop body to process multiple elements per iteration.
- **Vectorization:** performing the same operation across multiple elements using vector/SIMD instructions or equivalent mechanisms.

Conceptual unrolling example:

```text
for i from 0 to n - 1:
    sum += values[i]
```

This can process four elements per iteration, followed by a remainder loop. It reduces condition checks and index updates at the cost of increased code size.

### 12.1. Vectorization Has Preconditions

The optimizer must verify iterations can execute in parallel without violating dependencies:

- No read-after-write dependencies across elements.
- No aliasing causing overwrites of other iterations' data.
- Alignment and tail handling are addressed properly.
- Reordering operations remains valid.
- Side effects and exceptions preserve semantics.

Floating-point reductions can produce slightly different results when summation order changes due to rounding. Some environments permit vectorization only under relaxed math flags or when equivalence is proven under contract.

### 12.2. Unrolling Has Trade-Offs

Unrolling can:

- Reduce branch and loop-control overhead.
- Increase instruction-level parallelism.
- Increase code size.
- Increase register pressure.
- Reduce instruction-cache efficiency.

A larger unroll factor does not automatically run faster.

## 13. Bounds-Check Elimination and Redundant Checks

A loop accessing arrays may perform bounds checks on every iteration:

```text
for i from 0 to count - 1:
    output[i] = input[i] + offset
```

If the optimizer proves:

- `count` does not exceed either buffer's capacity.
- The index starts and increments within bounds.
- Length/capacity cannot change inside the loop.
- Offset calculation cannot overflow.

it can eliminate or hoist repeated bounds checks.

This is a key optimization in memory-safe runtimes. However, checks may only be removed when every access is proven within valid bounds; memory safety must never be traded for speed.

## 14. Dead Code Elimination Inside Loops

Constant propagation can make a branch inside a loop impossible:

```text
for i from 0 to count - 1:
    debug_enabled = false
    if debug_enabled:
        format_large_debug_message(i)
    process_item(i)
```

The optimizer can drop the debug branch and computations serving only that branch, cutting work per iteration.

Unused computations inside a loop can likewise be removed. However, I/O, atomic operations, volatile accesses, or calls with side effects must never be removed just because return values go unused.

## 15. Interacting Optimizations and Fixed-Point Iteration

Constant propagation, constant folding, branch simplification, and DCE regularly unlock one another:

1. Constant propagation turns a condition into `true` or `false`.
2. Unreachable branches are eliminated.
3. DCE deletes values serving only the eliminated branch.
4. Remaining computations collapse into constants.
5. Constant folding simplifies them further.
6. The loop can be re-analyzed with a smaller state.

Optimizers often run multiple passes or iterate analyses until reaching a steady state (fixed point), bounded by compile-time budgets.

```mermaid
flowchart TD
    A["Control/data-flow analysis"] --> B["Constant propagation"]
    B --> C["Constant folding"]
    C --> D["Simplify branches"]
    D --> E["Dead code / dead store elimination"]
    E --> F["Loop optimizations"]
    F --> G{"More optimization opportunities?"}
    G -->|Yes| A
    G -->|No| H["Generate or execute optimized code"]
```

Not every compiler uses this exact pass order or naming. This is a conceptual model of how transformations interact.

## 16. Alias Analysis and Indirectly Modified Data

Optimizers can propagate constants or hoist computations only when data cannot be modified via another path.

Example:

```text
settings.limit = 100
call_unknown_function(settings)
use(settings.limit)
```

If the called function can receive a pointer/reference to `settings` and mutate `limit`, the optimizer cannot assume the value remains `100` afterward.

**Alias analysis** determines whether two pointers or references may point to the same memory location. When independence cannot be proven, the optimizer must stay conservative.

Sources of indirect mutation:

- Pointer/reference aliases.
- Callbacks or plugins.
- Shared memory.
- Other threads.
- Signal handlers.
- Native libraries or devices.
- Memory-mapped I/O.

## 17. Concurrency, Volatile, and Atomics

In concurrent programs, another thread can update a variable. If the memory model permits the current thread to observe that update, the optimizer must not treat the value as constant across reads without valid synchronization.

### 17.1. Volatile

Some models use `volatile` to require compilers to preserve accesses to special memory regions. `volatile` is not a complete cross-thread synchronization mechanism and does not replace atomics or mutexes.

### 17.2. Atomics

Atomic operations carry atomicity and ordering semantics. Optimizers must honor those guarantees and never delete, merge, or reorder atomic operations in violation of the memory model.

### 17.3. Data Races

If a program contains a data race under the execution model, behavior may be undefined or unguaranteed. Optimizers may assume the program obeys the memory model. The fix is proper synchronization, not arbitrarily disabling optimizations.

## 18. JIT Optimization and Runtime Specialization

JIT compilers can observe actual data types, hot branches, or object shapes during execution and emit specialized code.

Examples:

- A call site consistently receives the same data type.
- A branch is taken nearly every time.
- A function is called with specific constant arguments.
- An object layout remains stable within a hot region.

The JIT can inline functions, propagate values, prune branches, or optimize loops under those assumptions.

### 18.1. Guards and Deoptimization

Runtime assumptions can change. JITs typically insert guards to verify conditions remain valid. If a guard fails, the runtime switches to more general code or deoptimizes to a state where execution can continue safely.

Never confuse "usually true in profiles" with an invariant constant. Profile-based optimizations require guards or invalidation mechanisms.

### 18.2. Warm-Up and Observed Performance

In JIT runtimes, initial execution includes interpretation, profiling, and compilation. Benchmarks that are too short measure mostly warm-up rather than steady-state performance. Measure both startup and steady state when both matter to the workload.

## 19. Optimization Costs and When Not to Apply Them

Optimizations can reduce instruction counts while introducing trade-offs:

- Unrolling inflates code size.
- Hoisting may evaluate expressions even when a loop runs zero times.
- Vectorization can alter floating-point summation order.
- Specialization increases code variants and compile costs.
- Over-inlining raises instruction-cache pressure.
- Complex alias analysis lengthens compile times.

Do not optimize based on guesswork. Measure representative workloads and locate bottlenecks first.

## 20. End-to-End Example: Optimizing a Record-Processing Loop

Original code:

```text
function process_records(records, count, width, height):
    total = 0
    for i from 0 to count - 1:
        scale = width * height
        mode = 1
        if mode == 1:
            value = records[i] * scale
        else:
            value = fallback_transform(records[i])
        total = total + value
    return total
```

The optimizer can deduce:

- `width * height` is loop-invariant if values cannot mutate via aliases.
- `mode == 1` is always `true`.
- The fallback branch is unreachable.
- `mode` and `scale` do not need recomputing on every iteration.

Simplified form:

```text
function process_records(records, count, width, height):
    scale = width * height
    total = 0
    for i from 0 to count - 1:
        value = records[i] * scale
        total = total + value
    return total
```

The optimizer may then consider strength reduction, bounds-check elimination, or vectorization if semantics, aliasing, alignment, and target architecture permit.

It cannot blindly drop bounds checks or alter summation order if doing so breaks guaranteed behavior. For example, floating-point accumulation can yield different results when vectorized and summed in lanes.

## 21. Verifying Correctness and Performance

After changing algorithms or toggling optimization passes, verify two aspects:

### 21.1. Correctness

- Compare outputs before and after on representative data.
- Test boundaries: empty, single-element, minimum/maximum values.
- Check overflow, NaN, infinity, and signed zero where applicable.
- Verify exceptions/traps and side effects.
- Verify concurrency, atomic, and volatile contracts.
- Test aliasing, callbacks, and plugins.
- Test zero-iteration paths and rare branches.

### 21.2. Performance

- Measure realistic workloads, not just isolated microbenchmarks.
- Separate compile time, warm-up, and steady state under JIT.
- Measure CPU cycles/time, throughput, latency, and allocations.
- Monitor code size, cache misses, and register pressure where relevant.
- Repeat runs and control system noise.
- Compare under identical compiler/runtime versions and configurations.

A valid optimization that fails to improve the real workload may not be worth keeping if it complicates code or build pipelines.

## 22. Measurement and Diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Instructions/operations per iteration | Work executed per loop iteration |
| Branch count/misprediction | Branch frequency and prediction misses |
| Loop trip count | Actual iteration count |
| CPU time/cycles | Execution cost |
| Memory loads/stores | Memory access volume |
| Allocation count/bytes | Associated allocation cost |
| Code size | Optimized code footprint |
| Vectorization report | Which loops vectorized or why they did not |
| JIT compilation/deoptimization count | Cost of runtime specialization |
| Compile time | Analysis and optimization cost |
| Cache misses/register pressure | Architectural execution impact |

### 22.1. Symptoms and Possible Causes

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Code retains redundant calculations | Constants not propagated or loop invariants unrecognized | Inspect IR / optimization reports |
| Unnecessary branches remain | Condition not proven constant | Check aliasing, inputs, and control flow |
| Wrong results after optimization | Overflow, floating-point, or side-effect semantics violated | Audit transformations and memory model |
| Faster loop but larger binary | Excessive unrolling or inlining | Measure code size and instruction cache |
| JIT fast eventually but slow startup | Profiling/compilation warm-up | Measure startup and steady state separately |
| Loop fails to vectorize | Dependencies, aliasing, alignment, or tail conditions | Inspect vectorization diagnostics |
| DCE mistakenly drops behavior | Faulty effect analysis or pure annotation | Audit side effects and call contracts |
| Unstable results across builds | Differing profiles/configurations or optimization flags | Compare compiler/runtime versions and flags |

### 22.2. Investigation Workflow

1. Measure and identify which loop or expression actually consumes time.
2. Inspect intermediate representation or optimization reports if supported by tools.
3. Identify constants, writes, and aliases at the target location.
4. Check side effects, exceptions, volatile, and atomic semantics.
5. Compare code before and after optimization.
6. Test boundary conditions and rare branches.
7. Benchmark on the deployment workload and architecture.
8. Keep the optimization only when correctness holds and measured gains are meaningful.

## 23. Safe Design Principles

- **Separate folding and propagation:** one precomputes expressions; the other forwards known constants to uses.
- **Propagate only when proven:** account for all branches, writes, and aliases.
- **Preserve side effects:** never delete I/O, atomics, volatiles, or calls not proven pure.
- **Preserve error behavior:** account for exceptions, traps, overflow, and execution conditions when hoisting.
- **Optimize loops by dependencies:** check read/write ordering across iterations.
- **Never treat profiles as constants:** use guards/invalidation for JIT specialization.
- **Respect the memory model:** do not alter synchronization or atomic ordering against contract.
- **Measure before and after:** avoid optimizations that do not improve the workload.
- **Test edge cases:** include zero iterations, empty data, and extreme values.
- **Weigh code size:** unrolling and inlining can degrade cache efficiency.

## 24. Common Misconceptions

**"Constant folding and constant propagation are the same."** Incorrect. Folding precomputes constant expressions; propagation substitutes known constant values at variable uses.

**"If a variable isn't read at the end of a function, every assignment to it can be deleted."** Incorrect. Writes may have side effects or be observed through aliases or shared memory.

**"If a function's return value is unused, the call can be deleted."** Incorrect if the call performs I/O, logging, exceptions, synchronization, or other side effects.

**"Moving every calculation out of a loop is always faster."** Incorrect if the calculation normally runs only when the loop iterates, can trap, or increases register pressure.

**"Strength reduction is always faster than multiplication."** Not necessarily. Target architectures may execute multiplies or scaled addressing modes very efficiently.

**"More unrolling always speeds things up."** Incorrect. Larger code size and register pressure can degrade performance.

**"Vectorization always produces bit-identical arithmetic results."** Not always, especially for floating-point reductions and rounding rules.

**"Volatile replaces atomics."** Incorrect. `volatile` and atomics carry distinct semantics.

**"Once JIT optimizes code, guards aren't needed."** Incorrect if optimization relies on mutable runtime assumptions.

## 25. Self-Check

**Question 1.** How does constant folding differ from constant propagation?

**Answer:** Folding evaluates expressions whose operands are already constants; propagation replaces variable uses with known constant values.

**Question 2.** Why can a branch be eliminated after constant propagation?

**Answer:** Once a condition is proven always `true` or `false`, the opposing branch cannot execute and becomes unreachable.

**Question 3.** Can dead code elimination delete a file-write call if its return value is unused?

**Answer:** No, because writing a file is an observable side effect.

**Question 4.** What does dead store elimination remove?

**Answer:** Writes whose stored value is overwritten before any valid read or observation, provided the write itself has no side effects that must be preserved.

**Question 5.** What does loop-invariant code motion do?

**Answer:** Moves computations invariant across loop iterations outside the loop when doing so preserves semantics.

**Question 6.** Which expressions can strength reduction transform?

**Answer:** It can replace repeated calculations such as `base + i * stride` with an initial address incremented by `stride` per iteration, provided overflow and semantics remain preserved.

**Question 7.** Why must optimizers perform alias analysis?

**Answer:** Another call or pointer may modify data the optimizer assumed was unchanged; alias analysis determines when that assumption is safe.

**Question 8.** Why does a JIT need guards when specializing?

**Answer:** Because assumptions based on profiles, types, or runtime state can change. Guards detect when an assumption fails so the runtime transitions safely to a general path.

**Question 9.** Why can vectorization alter floating-point results?

**Answer:** Vectorization can change the order or grouping of additions, while floating-point arithmetic rounds and is not strictly associative.

**Takeaway:** Constant propagation delivers known values to uses; constant folding precomputes expressions; branch simplification and dead code elimination strip away work that cannot affect observable behavior. Inside loops, loop-invariant code motion, induction-variable optimization, and strength reduction cut repeated work; unrolling and vectorization can boost throughput when dependencies allow. Every transformation must preserve side effects, exceptions, overflow, aliasing, and memory-model semantics. For JITs, runtime assumptions require guards and deoptimization paths. Measure real workloads and verify results before concluding an optimization helps in programs and software runtimes in general.
