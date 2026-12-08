# Generated Code Optimization in DSLs

## Learning Objectives

After completing this lesson, learners can:

- Explain why the performance of generated programs is a critical concern in DSL design.
- Describe the pipeline from DSL source through AST, semantic analysis, intermediate representation (IR), optimization passes, and code generation.
- Distinguish optimizations at the DSL, IR, compiler backend, and runtime levels.
- Preserve program semantics when applying optimization transformations.
- Apply constant folding, constant propagation, dead-code elimination, common subexpression elimination, and strength reduction.
- Understand inlining, specialization, loop optimizations, allocation reduction, boxing elimination, and data layout.
- Balance execution speed, code size, compile time, memory usage, and debuggability.
- Measure performance through controlled benchmarks and interpret profiling results.
- Design conditional, toggleable, verifiable optimization passes.
- Formulate generated-code optimization strategies across multiple targets such as the JVM, native code, JavaScript, and SQL.

## 1. What is generated-code optimization?

A DSL (Domain-Specific Language) lets users express tasks in a language tailored to a business domain. The DSL compiler or interpreter translates that description into an executable program. Output code may be Java, Kotlin, C, JVM bytecode, JavaScript, SQL, a query plan, or custom instructions.

**Generated-code optimization** is the process of improving the generated program or representation to achieve goals such as:

- Faster execution.
- Lower CPU or memory consumption.
- Fewer object allocations.
- Fewer function calls or dynamic dispatches.
- Smaller code artifacts and faster loading.
- Higher throughput or lower latency.
- Lower interaction overhead with databases, networks, or runtimes.
- Preserved debuggability, observability, and maintainability.

For example, consider a DSL pricing expression:

~~~text
price = (unitPrice * quantity) + 0
~~~

Naive generated code might look like:

~~~java
int price = (unitPrice * quantity) + 0;
~~~

After optimization, the compiler can drop adding zero:

~~~java
int price = unitPrice * quantity;
~~~

This transformation looks simple, yet the compiler may apply it only if doing so preserves data types, overflow behavior, exception behavior, and DSL operator semantics.

Generated-code optimization is not merely making code look shorter. Code with fewer lines is not guaranteed to run faster; code with explicit, straightforward operations can actually be optimized better by a JIT compiler than convoluted code. Goals must be verified on the actual target runtime.

## 2. The code generation pipeline and where optimization fits

A typical DSL pipeline consists of:

~~~text
DSL Source
    |
    v
Lexer / Parser
    |
    v
AST
    |
    v
Name Resolution
    |
    v
Type Checking
    |
    v
Semantic Analysis
    |
    v
Intermediate Representation
    |
    v
Optimization Passes
    |
    v
Target Lowering
    |
    v
Code Generation
    |
    v
Generated Program / Bytecode / Query
    |
    v
Runtime
~~~

### 2.1. Lexer and parser

The lexer recognizes tokens and the parser builds the AST. Generally, runtime optimization does not occur here, though the parser can normalize syntax or construct nodes friendly to downstream passes.

### 2.2. AST

The AST mirrors syntactic structure close to DSL source. Simple optimizations can run directly on the AST, whereas deeper optimizations typically require type information, control flow, and data flow.

### 2.3. Semantic analysis

The compiler resolves names, types, scopes, overloads, access permissions, and semantic rules. This information is essential because valid optimization requires knowing whether an operation can cause side effects or throw exceptions.

### 2.4. Intermediate representation

IR sits between the DSL and target backends. IR may take the form of trees, graphs, control-flow graphs, SSA form, or custom instruction sequences.

A well-designed IR decouples DSL semantics from target-specific details, letting the compiler optimize once and emit code for multiple backends.

### 2.5. Optimization passes

Each pass performs a focused set of transformations—such as constant folding, dead-code elimination, inlining, or loop optimization.

### 2.6. Lowering and code generation

Lowering translates high-level constructs into target-supported primitives. The code generator selects instructions, runtime APIs, calling conventions, and data representations.

### 2.7. Runtime optimization

Some optimizations happen at runtime, including JIT compilation, inline caching, profile-guided optimization, and adaptive specialization. A DSL compiler should avoid hindering these mechanisms by emitting overly dynamic or opaque code.

## 3. Optimization layers

Performance can be improved at multiple levels, each with different visibility and information.

| Layer | Examples | Primary Benefit |
|---|---|---|
| DSL source | Simplifying expressions, choosing better operations | Readable source, avoiding redundant work |
| AST | Pruning redundant nodes, normalizing expressions | Reducing complexity prior to lowering |
| IR | Constant folding, DCE, CSE | Target-independent optimization |
| Target backend | Instruction selection, register allocation | Leveraging target architecture and runtime |
| Runtime | JIT, inline caches, adaptive optimization | Exploiting observed runtime behavior |
| Data access | Batching, pushdowns, projections | Cutting I/O and data transfer |

### 3.1. High-level optimization

The DSL layer understands business intent. For instance, an aggregate expression can lower directly to an aggregate query instead of generating an element-by-element loop. High levels spot opportunities invisible to low-level backends.

### 3.2. Low-level optimization

Backends understand target architectures, selecting efficient instructions, assigning registers, and exploiting intrinsics, without needing to understand DSL domain meaning.

### 3.3. Avoiding redundant optimization

Some transformations could occur at several layers. Assign explicit ownership per pass to avoid wasting compile time or erasing high-level facts useful to later passes.

## 4. Preserving semantics

Every valid optimization must preserve the behavior promised by the DSL. Two programs may agree on ordinary inputs yet diverge on overflow, null, exceptions, side effects, or evaluation order.

### 4.1. Observable program behavior

Semantics to preserve include:
- Return values.
- State mutations.
- Order of side effects.
- Thrown exceptions.
- Timing or count of external operation calls.
- Event emission order.
- Access permissions and security checks.
- Null and missing-value rules.

### 4.2. Example: adding zero

In pure integer arithmetic, `x + 0 = x`. However, if the DSL allows operator overloading on a numeric type, addition could log or trigger side effects. If the operation can throw an exception, the compiler must also verify safety before removing the node.

### 4.3. Evaluation order

Consider:

~~~text
checkA() and checkB()
~~~

If `and` short-circuits, `checkB` runs only when `checkA` evaluates true. The compiler must not reorder or eagerly evaluate both operands if doing so alters side effects or exceptions.

### 4.4. Floating-point precision

Floating-point arithmetic is not always associative due to rounding:

\[
(a+b)+c \ne a+(b+c)
\]

Reassociation can alter numeric outcomes. Apply it only when the DSL specifies relaxed floating-point semantics or equivalence is proven.

### 4.5. Null and three-valued logic

If a DSL supports TRUE, FALSE, and UNKNOWN logic, Boolean rewrites must preserve those rules. Pushing `NOT` inward or rewriting comparisons can change results when an operand is null.

### 4.6. Integer overflow

A DSL may define overflow as wraparound, an exception, or checked arithmetic. Constant folding and strength reduction must obey identical overflow semantics.

### 4.7. Purity and side effects

The compiler must distinguish pure functions from side-effecting functions. Pure expressions can be precomputed or deduplicated; a function sending email must never be omitted or executed twice.

## 5. Constant folding

Constant folding precomputes expressions depending solely on constants.

Example:

~~~text
limit = 60 * 60
timeout = limit + 5
~~~

IR before optimization:

~~~text
t1 = multiply 60, 60
t2 = add t1, 5
timeout = t2
~~~

IR after optimization:

~~~text
timeout = 3605
~~~

### 5.1. Applicability conditions

An expression may be constant-folded if:
- Every operand is a compile-time constant.
- The operation is well-defined in the DSL.
- It has no side effects.
- It does not depend on runtime locale, timezone, or environment.
- It triggers no exceptions differing from required runtime semantics.

### 5.2. Constant folding across types

Compilers must accurately respect:
- Integer bit widths.
- Signed vs. unsigned rules.
- Decimal scales.
- Floating-point rounding modes.
- String encodings.
- Date/time zones.
- Enums and bit flags.

### 5.3. Compile-time vs. runtime errors

If a constant expression definitely divides by zero, the DSL may either report a compile error or preserve the runtime error depending on language specification. Behavior must be consistent and documented.

### 5.4. Avoiding unsafe constant evaluation

A seemingly pure function may depend on system clocks, random seeds, environment variables, or locales. Never evaluate it inside the compiler merely because its arguments are literals.

## 6. Constant propagation

Constant propagation substitutes known constant values into variable reads.

Before:

~~~text
let taxRate = 0.1
let subtotal = 1000
let tax = subtotal * taxRate
let total = subtotal + tax
~~~

After propagation and folding:

~~~text
let tax = 100
let total = 1100
~~~

### 6.1. Data-flow analysis

The compiler tracks variable values along control flow. If all paths reaching a point assign the same constant, reads can be replaced by that constant.

### 6.2. Merging at branches

~~~text
if condition:
    x = 10
else:
    x = 10

use(x)
~~~

At the merge point, `x` is still `10`.

If one branch assigns `10` and the other assigns `20`, the compiler cannot treat `x` as a single constant.

### 6.3. SSA form

Static Single Assignment (SSA) ensures every variable has a single definition. At control-flow merges, phi nodes select values from incoming branches, simplifying constant propagation and data-flow analyses.

### 6.4. Scopes and closures

Variables captured by closures or mutated through aliases require careful analysis. Never replace a variable with a constant if another reference could mutate it.

## 7. Dead-code elimination

Dead-code elimination (DCE) removes computations or branches that cannot affect observable results.

Example:

~~~text
let temporary = calculateSomething()
let answer = 42
return answer
~~~

If `calculateSomething` is pure and throws no exceptions, `temporary` is unused and its computation can be removed.

### 7.1. Dead assignments

A value overwritten before being read can be eliminated:

~~~text
x = 10
x = 20
print(x)
~~~

Assigning `x = 10` is a dead store assuming no intervening observations.

### 7.2. Unreachable code

~~~text
return result
log("unreachable")
~~~

If `return` terminates the block, the subsequent `log` call can never execute and can be eliminated.

### 7.3. Side-effect analysis

A function call whose return value is unused cannot be removed if it causes side effects, logs, updates state, emits events, or throws observable exceptions.

### 7.4. Dead branches

When a condition is a compile-time constant, keep the reachable branch and drop the unreachable one, provided evaluating the condition itself has no side effects.

### 7.5. Dead store elimination

Compilers can drop writes to variables or memory locations never read before being overwritten. Alias analysis is critical whenever pointers or references exist.

## 8. Common subexpression elimination

Common subexpression elimination (CSE) identifies identical expressions computed multiple times and reuses the result.

Before:

~~~text
a = customer.age * customer.age
b = customer.age * customer.age + 10
~~~

After:

~~~text
ageSquared = customer.age * customer.age
a = ageSquared
b = ageSquared + 10
~~~

### 8.1. Reuse conditions

CSE is safe when:
- Operands hold identical values.
- Expressions share identical semantics.
- No side effects occur.
- No intervening write modifies operands between evaluations.
- Results do not depend on mutable external state.

### 8.2. Global value numbering

Global value numbering (GVN) assigns value numbers to equivalent expressions across a control-flow graph, catching duplicates even across different basic blocks with identical input values.

### 8.3. Aliasing and mutable state

If `customer.age` can change between reads or its getter has side effects, the compiler cannot assume the two reads yield the same value.

### 8.4. Storage cost of CSE

CSE reduces computation but extends variable lifetimes and increases register pressure. On some targets, recomputing a cheap expression can be cheaper than holding many values in registers.

## 9. Strength reduction

Strength reduction replaces a relatively expensive operation with a cheaper equivalent operation when equivalence is proven.

For example, inside a loop:

~~~text
for i from 0 to n:
    address = base + i * 8
    use(address)
~~~

Can become an incremental update:

~~~text
address = base
for i from 0 to n:
    use(address)
    address = address + 8
~~~

### 9.1. Common transformations

- Multiplying by powers of two converted to shifts where numeric semantics allow.
- Incremental address stepping instead of multiplying by loop index each iteration.
- Replacing eligible modulo operations with bit masks.
- Reusing loop-invariant values.

### 9.2. Shifts are not always faster

Target compiler backends already excel at instruction selection. Manually replacing multiplication with shifts at the DSL layer can hurt readability and hinder backend optimizations.

### 9.3. Overflow and signedness

Transformations involving shifts, multiplication, and modulo must respect signedness, bit width, and overflow. Never assume infinite-precision arithmetic.

## 10. Inlining

Inlining replaces a function call with the body of the callee at the call site.

Before:

~~~text
function double(x):
    return x * 2

result = double(value)
~~~

After inlining:

~~~text
result = value * 2
~~~

### 10.1. Benefits

Inlining can:
- Eliminate call overhead.
- Unlock constant propagation.
- Enable DCE to strip unreachable branches.
- Create specialization opportunities.
- Allow control-flow analysis across call boundaries.

### 10.2. Costs

Excessive inlining causes:
- Larger code size.
- Longer compile times.
- Higher instruction cache pressure.
- Harder-to-read stack traces and debugging.
- Increased register pressure.

### 10.3. Heuristics

Compilers weigh:
- Function size.
- Number of call sites.
- Call frequency if profile data exists.
- Potential for constant arguments.
- Inlining depth.
- Code size budgets.

### 10.4. Recursive functions

Inlining recursion requires depth limits or dedicated strategies; otherwise, code size can grow unboundedly.

### 10.5. Dynamic dispatch

Inlining virtual calls requires knowing whether the target can be resolved safely. Devirtualization converts dynamic dispatch into a direct call when the compiler proves only one implementation is possible in context.

## 11. Function specialization and partial evaluation

Specialization generates dedicated function versions for known types or specific constant arguments.

Example:

~~~text
function format(value, locale):
    ...
~~~

If `locale` is the constant `"vi-VN"` at a call site, the compiler can emit a specialized version:

~~~text
format_vi(value):
    ...
~~~

### 11.1. Type specialization

Generic functions can specialize per concrete data type to avoid boxing and dynamic dispatch.

### 11.2. Value specialization

Compilers can specialize for specific constant parameters, such as fixed precision, modes, or algorithm options.

### 11.3. Partial evaluation

Partial evaluation precomputes parts depending on compile-time-known inputs so runtime executes only the remaining work.

### 11.4. Code explosion

Too many type or constant combinations can generate hundreds of function clones. Cap specialization counts and keep a generic fallback implementation.

### 11.5. Caching specializations

Generated specializations can be cached under a specialization key. Keys must capture enough context to prevent reusing code with wrong types or semantics.

## 12. Loop optimization

Loops often dominate CPU time, particularly over large collections.

### 12.1. Loop-invariant code motion

Hoist computations whose values never change across iterations outside the loop.

Before:

~~~text
for item in items:
    threshold = config.limit * 2
    if item.score > threshold:
        process(item)
~~~

After:

~~~text
threshold = config.limit * 2
for item in items:
    if item.score > threshold:
        process(item)
~~~

Valid only if `config.limit` cannot change inside the loop and the computation has no side effects.

### 12.2. Loop unrolling

Unrolling expands loop bodies to reduce branch overhead:

~~~text
for i from 0 to n step 4:
    process(i)
    process(i + 1)
    process(i + 2)
    process(i + 3)
~~~

Remainder elements and bounds checks must still be handled properly.

### 12.3. Loop fusion

Two loops iterating over the same collection can fuse when semantics allow:

~~~text
for item in items:
    calculateA(item)

for item in items:
    calculateB(item)
~~~

After fusion:

~~~text
for item in items:
    calculateA(item)
    calculateB(item)
~~~

Fusion cuts iteration count and improves locality, but may alter side-effect ordering across the two passes.

### 12.4. Loop interchange

Swapping nested loop ordering improves memory locality depending on data layout and access patterns.

### 12.5. Vectorization

Vectorization processes multiple elements per vector instruction rather than one by one. Applicability depends on alignment, data types, loop-carried dependencies, and target SIMD support.

### 12.6. Auto-vectorization

Backends can auto-vectorize eligible loops. Generated code should use contiguous data, minimal aliasing, and simple control flow to give backends a chance to vectorize.

### 12.7. Parallel loops

A loop can split across tasks, provided race conditions, reductions, side-effect ordering, cancellation, and concurrency limits are handled. Not every loop is safe to parallelize.

## 13. Allocation reduction and object lifetimes

Allocating many short-lived objects strains garbage collectors and allocators.

### 13.1. Temporary objects

DSLs may allocate temporary objects when concatenating strings or transforming collections. Optimize using builders, reusable buffers, or lazy representations when semantics permit.

### 13.2. Escape analysis

Escape analysis determines whether an object escapes its creating scope. Non-escaping objects enable:
- Scalar replacement.
- Stack allocation if supported by the target.
- Complete allocation elimination.
- Keeping fields in local variables/registers.

### 13.3. Scalar replacement

A small object can decompose into separate scalar fields if object identity is never observed.

### 13.4. Object pooling

Pooling reuses objects but is not universally beneficial. Pools can introduce contention, prolong memory retention, and cause stale-state bugs. Use only when profiling confirms allocations are a bottleneck.

### 13.5. Buffer reuse

Parsers and serializers can reuse buffers to cut allocations, provided ownership and lifetimes guarantee consumers no longer hold references.

### 13.6. Lazy evaluation

Lazy collections avoid materializing intermediate collections, though they can raise per-element cost, retain references longer, or re-evaluate computations repeatedly if uncached.

## 14. Boxing, unboxing, and type representations

Boxing wraps a primitive value in an object; unboxing extracts the primitive from the object.

For example, on the JVM, a DSL might generate:

~~~java
Integer total = Integer.valueOf(0);
total = total + Integer.valueOf(item.quantity());
~~~

Operations may incur repeated unboxing and boxing depending on context.

### 14.1. Primitive specialization

When a DSL type is an integer, backends can emit `int` or `long` instead of wrapper objects whenever nullability and object identity are unneeded.

### 14.2. Generic collections

Generic collections may force boxing of primitives. Primitive-specialized collections or code specialization avoid this when target APIs allow.

### 14.3. Nullability

If the DSL allows `null`, bare target primitives cannot represent null directly. Backends may use wrappers, tagged representations, or nullable primitive encodings.

### 14.4. Boxing in hot loops

Repeated boxing inside hot loops creates heavy allocation and slows execution. Profiling identifies where optimization matters.

### 14.5. Never sacrifice semantics

If the DSL exposes object identity, wrapper caching, or nullability, switching to primitives can alter behavior. Prove semantic equivalence first.

## 15. Data layout and locality

Memory layout directly impacts cache locality and throughput.

### 15.1. Array of Structures (AoS)

Each element packs all fields of a record together:

~~~text
Customer[] {
    {age, score, active},
    {age, score, active},
    ...
}
~~~

Suited when processing all fields of each individual record.

### 15.2. Structure of Arrays (SoA)

Each field resides in its own array:

~~~text
ages[]
scores[]
activeFlags[]
~~~

Suited when scanning one field across many elements and often aids vectorization.

### 15.3. DSLs and data-oriented code generation

Analytics, simulation, or query DSLs can emit SoA or columnar layouts, whereas object-centric DSLs often fit AoS better.

### 15.4. Cache locality

Sequential memory access utilizes CPU caches far better than chasing scattered pointers. Code generators can pick layouts and traversal orders tailored to workloads.

### 15.5. Alignment and padding

Native backends must respect alignment, struct padding, and ABI rules. Incompatible layouts break FFI calls or binary I/O.

### 15.6. Avoid arbitrary layout changes

Layouts may be part of serialization, reflection, FFI, or public ABIs. Optimize internal layouts only when contracts remain intact.

## 16. Optimizing dispatch and function calls

Dynamic dispatch offers flexibility at the cost of call overhead and blocked inlining.

### 16.1. Devirtualization

When the compiler proves a call site has a single concrete target, replace the virtual call with a direct call.

### 16.2. Inline caches

Runtimes can cache recent targets at a call site. When receiver types remain steady, dispatch speeds up considerably.

### 16.3. Monomorphic vs. polymorphic call sites

Monomorphic call sites see a single target type; polymorphic sites see multiple types. Optimize the monomorphic path while retaining a fallback for other types.

### 16.4. Dispatch tables

DSLs with many actions or rules can emit dispatch tables instead of long if/else chains, depending on case count, stability, and branch prediction.

### 16.5. Branch prediction

Branch ordering affects prediction, yet reordering conditions is valid only when semantics remain unchanged and profile data supports it. Do not guess hot branches solely from source text.

## 17. Optimizing strings, serialization, and collections

DSLs often emit data-transformation code, which can allocate and copy heavily.

### 17.1. String concatenation

Repeated string concatenation in loops allocates many temporary strings. Backends can lower loops to `StringBuilder` or an appropriate buffer.

### 17.2. Serialization

Serializer optimizations include:
- Generating direct field-access code.
- Avoiding reflection on hot paths.
- Reusing buffers.
- Streaming output instead of building whole documents in memory.
- Eliminating redundant type conversions.
- Caching schema metadata.

### 17.3. Collection pipelines

`map`, `filter`, and `reduce` chains can create intermediate collections. Pipeline fusion combines them into a single pass:

~~~text
items
  .filter(isActive)
  .map(calculateValue)
  .sum()
~~~

Can lower to a single loop as long as lazy/eager semantics and exception ordering are preserved.

### 17.4. Pre-sizing collections

When expected element counts are known, allocate collections with matching initial capacity to avoid resizing and array copies.

### 17.5. Batch operations

When a DSL calls services or databases per item, code generators can batch calls where APIs and transaction semantics allow.

## 18. Query optimization and pushdown

For data-query DSLs, generated-code optimization includes pushing computations down into databases or data engines.

### 18.1. Predicate pushdown

Rather than fetching all rows and filtering in the application, push `WHERE` predicates down to the database.

### 18.2. Projection pushdown

Fetch only required columns instead of `SELECT *`, reducing I/O, network transfer, and memory.

### 18.3. Aggregation pushdown

Delegate `SUM`, `COUNT`, or `GROUP BY` to the data engine when semantics match.

### 18.4. Join strategies

Backends select hash join, merge join, or nested-loop join from statistics and capabilities. DSL compilers can forward metadata to guide the query optimizer.

### 18.5. Not every expression can be pushed down

Custom functions, timezone semantics, collations, or specialized types may behave differently in the database. Keep incompatible operations in the application layer or use verified equivalent mappings.

### 18.6. Parameterization

Emit parameterized queries rather than concatenating literals for safety and query plan caching. Optimizations must preserve parameter binding.

## 19. Code size, compile time, and runtime trade-offs

Optimizations routinely trade competing goals against one another.

| Objective | Potential Impact |
|---|---|
| Aggressive inlining | Faster runtime, larger code size |
| Heavy specialization | Less dispatch, longer compile time and larger code |
| Loop unrolling | Lower loop overhead, higher instruction count |
| CSE | Fewer computations, longer register lifetimes |
| Debug instrumentation | Easier debugging, higher runtime overhead |
| Aggressive constant folding | Less runtime work, possibly longer compile time |
| Reusing generated helpers | Smaller code size, extra call overhead |

### 19.1. Code bloat

Code bloat increases binary size, class loading, instruction cache misses, and deployment time. Enforce code-size budgets on optimizations.

### 19.2. Compile-time budgets

DSLs compiled in CI or at startup need reasonable compile times. Overly expensive passes slow developer feedback or startup.

### 19.3. Cold start vs. steady state

A program may run fast after JIT warmup yet start slowly. Measure both cold starts and steady state whenever both matter.

### 19.4. Memory footprint

Runtime optimizations may retain caches, specialized code, or objects longer. Monitor heap, native memory, and metaspace—not just CPU.

### 19.5. Target-specific optimization

Never assume an optimization helps on every target. JVMs, native CPUs, JavaScript engines, and SQL optimizers all behave differently.

## 20. Profile-guided optimization

Profile-guided optimization (PGO) uses execution data to steer compiler decisions.

### 20.1. Collecting profiles

Useful profile signals include:
- Function call frequency.
- Branch probabilities.
- Receiver types at call sites.
- Hot loops.
- Allocation sites.
- Branch mispredictions.
- Cache misses.
- Function latency.

### 20.2. Applying profiles

The compiler can:
- Inline hot functions.
- Devirtualize monomorphic call sites.
- Lay out hot paths contiguously.
- Optimize branch layouts.
- Specialize hot functions.
- Separate cold paths.

### 20.3. Profiles must be representative

Unrepresentative profiles can pessimize other workloads. Collect data across diverse inputs and verify stability.

### 20.4. Profile drift

Production behavior evolves over time. PGO needs profile refresh workflows and versioning.

### 20.5. Never let profiles alter semantics

Profiles guide implementation choices only; they must never change results, side-effect order, or business rules.

## 21. Optimization pass architecture

Structure compiler optimizations into small, focused passes with explicit inputs, outputs, and invariants.

### 21.1. Pass manager

The pass manager orchestrates pass ordering, dependencies, analysis results, and invalidation.

Example pipeline:

~~~text
Build Typed IR
    |
    v
Normalize Expressions
    |
    v
Constant Folding
    |
    v
Constant Propagation
    |
    v
Simplify Control Flow
    |
    v
Dead Code Elimination
    |
    v
Common Subexpression Elimination
    |
    v
Loop Optimizations
    |
    v
Inlining / Specialization
    |
    v
Target Lowering
    |
    v
Backend Optimization
~~~

Actual ordering depends on the compiler. Because one pass unlocks another, certain passes may iterate to a fixed point or iteration cap.

### 21.2. Independent passes

Each pass should:
- Have a single focused goal.
- Specify required IR versions or invariants.
- Preserve source locations and debug metadata.
- Avoid mutating inputs when using immutable IR.
- Emit diagnostics if optimization is blocked.
- Be toggleable via compiler configuration.

### 21.3. Analysis passes

Some passes only compute information:
- Control-flow graphs.
- Dominator trees.
- Alias analysis.
- Liveness.
- Type facts.
- Loop structures.
- Call graphs.

Optimization passes reuse analysis results; any pass modifying IR must invalidate stale analyses.

### 21.4. Fixed-point iteration

Constant propagation and simplification often create cascading opportunities. Iterate until no changes occur or a loop limit prevents infinite compile loops.

### 21.5. Pass ordering

Running DCE right after constant folding cleans up newly unreachable branches. Inlining unlocks fresh constant propagation. Order passes around these dependencies.

## 22. IR and SSA for optimization

IR must represent data dependencies and control flow explicitly.

SSA example:

~~~text
entry:
    a1 = load inputA
    b1 = const 10
    c1 = add a1, b1
    branch condition, thenBlock, elseBlock

thenBlock:
    x1 = const 20
    jump merge

elseBlock:
    x2 = const 20
    jump merge

merge:
    x3 = phi(x1, x2)
    return x3
~~~

At `merge`, the compiler sees both branches supply `20` and replaces the `phi` node with constant `20`.

### 22.1. Benefits of SSA

SSA ensures:
- Single definition per value.
- Simple data-flow analysis.
- Straightforward constant detection.
- Explicit use-def chains.
- Cleaner DCE and CSE.
- Accurate liveness analysis.

### 22.2. Memory SSA and aliasing

With loads/stores, represent memory dependencies explicitly. If two pointers might alias, stay conservative and skip unsafe transformations.

### 22.3. Source mapping

Retain source spans on IR nodes so compile errors, debuggers, and profilers trace generated code back to original DSL locations.

## 23. Debuggability and observability of generated code

Optimizations can obscure generated code. DSL compilers must balance performance with diagnosability.

### 23.1. Source maps

Source maps translate generated locations back to DSL source, letting runtime exceptions report DSL operations and lines instead of internal generated methods.

### 23.2. Debug mode

Compilers can provide a debug mode:
- Minimal inlining.
- Preserved variable names.
- Rich source locations.
- Hard-to-debug optimizations disabled.
- Profiler metadata emitted.

Debug mode must preserve identical semantics even at lower performance.

### 23.3. Optimization remarks

Compilers can report:
- Which pass transformed code.
- Why a call was inlined.
- Why a loop failed to vectorize.
- Why an expression could not constant-fold.
- Why a function was not specialized.

### 23.4. Emitting generated source

Dumping generated source or IR in diagnostic modes helps engineers inspect compiler output, without necessarily emitting source in production.

### 23.5. Do not strip metadata too early

Source locations, type facts, and debug metadata may be needed by later passes or tooling. Strip them only when no longer needed and promised debuggability remains intact.

## 24. Measuring performance and benchmarking

Optimizations must be proven with measurements.

### 24.1. Selecting metrics

Depending on goals, measure:
- Throughput: operations per second.
- Latency: duration per operation.
- p50, p95, p99 latencies.
- CPU time.
- Allocation rate.
- Peak memory.
- Generated code size.
- Compile time.
- Startup time.
- Database query counts or bytes transferred.

### 24.2. Microbenchmarks vs. macrobenchmarks

Microbenchmarks isolate small routines like functions or loops; macrobenchmarks reflect realistic end-to-end applications. Both are needed because local speedups may fail to move system metrics.

### 24.3. Warmup

JIT runtimes require warmup to profile and compile hot methods. Measuring cold runs directly misrepresents steady state.

### 24.4. Measurement noise

Results fluctuate due to CPU frequency scaling, background tasks, GC, JIT compilation, filesystem caches, and network jitter. Run multiple iterations and report medians or percentiles.

### 24.5. Baselines

Capture baselines before optimizing. Compare identical inputs, runtimes, hardware, and configurations; never compare across different environments unannotated.

### 24.6. Statistical significance

Small changes may be noise. Collect adequate samples and apply confidence intervals or appropriate statistical tests.

### 24.7. Benchmarks do not replace profiling

Benchmarks reveal whether code is fast or slow; profilers explain where time goes and why.

## 25. Profiling and locating bottlenecks

Profiling observes runtime execution to locate resource hotspots.

### 25.1. CPU profiling

CPU sampling identifies functions and stacks dominating CPU. Hot generated evaluators suggest optimizing dispatch or expression evaluation.

### 25.2. Allocation profiling

Allocation profilers reveal frequently created objects such as temporary collections, strings, or boxed primitives.

### 25.3. Memory profiling

Heap dumps and allocation timelines uncover retained objects, unbounded caches, or closures pinning large graphs.

### 25.4. I/O profiling

When generated code calls databases or networks, CPU profiles miss the primary bottleneck. Measure query latency, request counts, payload sizes, and connection waits.

### 25.5. Flame graphs

Flame graphs visualize sampled call stacks; wide frames highlight CPU-heavy paths. Read frames in stack context rather than looking at leaf names in isolation.

### 25.6. Profiling generated code

Generated symbols need meaningful names or metadata mapping back to DSL nodes. Generic names make pinpointing expensive DSL operations difficult.

## 26. Verifying individual optimization passes

Evaluate every pass for both correctness and performance impact.

### 26.1. Correctness tests

Compare program outputs before and after optimization across diverse inputs, verifying exceptions, side effects, and semantic edge cases.

### 26.2. IR tests

Write tests asserting expected output IR for given input IR to verify transformation rules.

### 26.3. Differential testing

Execute identical programs on a reference interpreter and optimized generated code, comparing outputs while normalizing nondeterminism and external effects.

### 26.4. Property-based testing

Generate inputs covering constant expressions, integer boundaries, nulls, and nested branches to expose corner-case bugs.

### 26.5. Performance regression tests

Track representative benchmarks over time with realistic thresholds to avoid false positives from minor noise.

### 26.6. Compile-time regressions

A pass speeding up runtime may severely slow compilation. Measure both and weigh the trade-off.

## 27. Target-backend-specific optimization

A DSL may target multiple platforms, each with distinct performance characteristics.

### 27.1. JVM

Consider:
- Primitives vs. boxed types.
- Allocations and GC.
- Method sizes and JIT inlining limits.
- Class loading and startup.
- Escape analysis.
- Dynamic dispatch and inline caches.

Readable Java source is not always optimal bytecode; inspect bytecode and runtime profiles.

### 27.2. Native code

Consider:
- Register allocation.
- Instruction selection.
- Calling conventions.
- SIMD.
- Cache locality.
- ABI and alignment.
- Link-time optimization.

### 27.3. JavaScript

Avoid:
- Mutating object shapes repeatedly.
- Megamorphic property accesses.
- Unnecessary allocations.
- Type instability causing deoptimization.
- Oversized bundles slowing page loads.

### 27.4. SQL

Focus on:
- Predicate and projection pushdown.
- Parameterization.
- Join ordering.
- Index utilization.
- Query plan stability.
- Avoiding N+1 queries.
- Minimizing round trips.

### 27.5. Backend capabilities

Model target capabilities explicitly—such as vectorization, tail calls, native decimals, or transactions—and restrict passes to supported capabilities.

### 27.6. Do not leak target assumptions into DSL semantics

DSL semantics must remain consistent across targets. Backends may pick different implementations while preserving promised results and side effects.

## 28. Configuring optimization levels

Compilers can expose optimization levels:

| Level | Goal | Example |
|---|---|---|
| O0 | Debugging, fast compiles | Minimal transformations |
| O1 | Safe, low-cost optimization | Constant folding, DCE |
| O2 | Balanced optimization | CSE, bounded inlining, loop optimization |
| O3 | Aggressive optimization | Specialization, vectorization, PGO |
| Os | Size reduction | Limited inlining, code deduplication |
| Oz | Minimal binary size | Stripping code and helper reuse |
| Custom | Workload-specific | Per-pass toggles |

These names are conventions; a DSL may use profiles like `debug`, `balanced`, `throughput`, or `low-latency`.

### 28.1. Optimization levels never change semantics

`O0` and `O3` must yield identical results per language contract, differing only in execution strategy and performance.

### 28.2. Per-operation configuration

Some DSLs allow annotations on functions or operations such as `no-inline`, inline hints, or specialization requests. Constrain annotations so users cannot destabilize the runtime.

### 28.3. Feature flags

Gate new passes behind feature flags to test on narrow workloads, compare metrics, and roll back on regressions.

### 28.4. Reproducible builds

Identical source, compiler version, flags, and target should emit artifacts matching the toolchain's determinism contract. Record profile data and environment details if they affect code generation.

## 29. Optimizing generated code in expression and rule DSLs

Expression DSLs typically generate evaluators for conditions or calculations.

Example:

~~~text
rule "eligible_customer" {
    when customer.active
      and customer.age >= 18
      and customer.balance > 0
    then approve(customer)
}
~~~

### 29.1. Compile expressions to evaluators

Generating specialized functions instead of interpreting AST nodes at runtime cuts dispatch and boxing at the cost of compilation overhead.

### 29.2. Short-circuiting

An `AND` condition stops as soon as one operand evaluates false. Emit branching code instead of evaluating all operands when semantics specify short-circuiting.

### 29.3. Caching compiled rules

Cache generated evaluators by rule version and compiler configuration when rules run repeatedly, ensuring keys prevent executing stale code after rule edits.

### 29.4. Schema specialization

When `customer`'s schema is statically known, emit direct field accesses instead of runtime name lookups, invalidating caches or artifacts whenever schemas change.

### 29.5. Preserve rule ordering

When DSL semantics specify rule ordering or side effects, never reorder rules solely to reduce branching without proven independence and priority preservation.

## 30. Code generation optimization for workflows

Workflow DSLs involve steps, branches, retries, and handlers.

### 30.1. State machine generation

Lower workflows into state machines rather than deeply nested callbacks, clarifying transitions and reducing closure allocations.

### 30.2. Eliminating empty transitions

Merge no-op transitions carrying no metadata if doing so preserves tracing, audits, and breakpoints.

### 30.3. Inlining local transitions

Small internal transitions can inline into the state machine, while preserving boundaries needed for observability and checkpoints.

### 30.4. Hoisting invariants

Expressions evaluated across multiple steps without changing can compute once, provided they do not depend on time or external state.

### 30.5. Async state

For asynchronous workflows, never block worker threads on I/O; generate continuation or coroutine state machines resuming on event arrival.

### 30.6. Preserve checkpoint boundaries

Boundaries may carry durability guarantees. Merging steps across checkpoints can break crash recovery.

## 31. Code generation optimization for data queries

Query DSLs offer wide optimization scope because compilers transform entire query plans.

### 31.1. Projection pruning

Drop columns never referenced by downstream query operations.

### 31.2. Predicate simplification

Simplify logical predicates using type and constant facts while preserving null semantics.

### 31.3. Join elimination

Drop a join only when no fields from the joined table are used and constraints prove the join cannot filter or duplicate rows—never drop solely because columns go unselected.

### 31.4. Common subquery elimination

Evaluate identical subqueries once when deterministic and independent of changing state.

### 31.5. Plan caching

Queries sharing structure across varying parameters can reuse prepared statements or cached plans. Parameterization reduces compile overhead and blocks injection.

### 31.6. Explain output

Provide explain plans or generated SQL output so developers understand optimizer choices.

## 32. Limitations and risks

### 32.1. Undefined behavior

Unspecified overflow, evaluation order, or aliasing prevents optimizers from proving safety. Language specs must pin down semantics.

### 32.2. Nondeterminism

Randomness, wall clocks, concurrent state, and external calls alter outputs; never constant-fold or reorder them like pure expressions.

### 32.3. Reflection and dynamic features

Reflection, dynamic property lookups, and runtime code loading obscure call targets and block optimizations. Provide annotations or schemas to restore static facts.

### 32.4. Debugging and stack traces

Inlining and fusion diverge stack traces from source structure; maintain source maps and debug metadata.

### 32.5. Security checks

Never strip authorization checks or validations as seemingly redundant when they enforce security boundaries or observable side effects.

### 32.6. Compile resource exhaustion

Large DSL inputs or deep expressions can exhaust optimizer CPU/memory. Cap optimization depth, pass counts, specializations, and compile time.

### 32.7. Optimizer bugs

Faulty passes cause subtle bugs. Maintain differential tests, IR verifiers, and per-pass toggles for diagnosis.

## 33. Evidence-based optimization workflow

An effective workflow:

1. Define the objective: latency, throughput, memory, code size, or compile time.
2. Select representative workloads and inputs.
3. Measure a baseline before making changes.
4. Profile to locate bottlenecks.
5. Inspect generated code or IR at hot spots.
6. Identify candidate transformations and semantics to preserve.
7. Implement a small pass with clear invariants.
8. Run correctness and differential tests.
9. Re-measure under identical workloads and environments.
10. Check code size, allocations, compile time, and memory.
11. Archive optimization remarks and benchmark data.
12. Roll out gradually while monitoring regressions.
13. Retain rollback or pass-disable toggles.

Never optimize based on intuition that code looks complex—start from measured data.

## 34. End-to-end example: order-pricing DSL

Consider a pricing DSL:

~~~text
function calculateTotal(order):
    let unitPrice = order.product.price
    let quantity = order.quantity
    let taxRate = 0.1
    let subtotal = unitPrice * quantity
    let tax = subtotal * taxRate
    let unusedLabel = "order-total"
    let fee = 0
    return subtotal + tax + fee
~~~

### 34.1. Source-level facts

The compiler observes `taxRate` is constant, `fee` is `0`, and `unusedLabel` is unused. Assuming pure, exception-free arithmetic, simplification applies.

### 34.2. After constant propagation and DCE

~~~text
function calculateTotal(order):
    let unitPrice = order.product.price
    let quantity = order.quantity
    let subtotal = unitPrice * quantity
    let tax = subtotal * 0.1
    return subtotal + tax
~~~

### 34.3. After lowering

A JVM backend may emit primitive decimal representations or call a `Decimal` API per monetary semantics. A native backend may use a decimal library or fixed-point integers if precision and rounding rules allow.

### 34.4. Specialization

If currency and scale are known at compile time, the compiler can emit a specialized function for that scale, provided rounding rules and overflow behavior remain identical.

### 34.5. Profiling

If profiling reveals `Decimal` multiplication dominates execution time, dropping a temporary variable yields negligible impact. Measure the true hot operation before changing representations.

### 34.6. Correctness verification

Compare outputs against the reference interpreter for:
- Zero values.
- Large quantities.
- Boundary limits.
- High-precision decimals.
- Differing currency scales.
- Null or missing prices if permitted by the DSL.

## 35. Self-check exercises

### Exercise 1: Pipeline

Draw the pipeline from DSL source to generated code and indicate where type checking, IR optimization, and target lowering belong.

### Exercise 2: Semantics

An expression calls a side-effecting function whose return value is unused. Explain why DCE must not eliminate that call.

### Exercise 3: Constant folding

Simplify a constant expression containing addition, multiplication, and division. List conditions regarding numeric types, overflow, and exceptions.

### Exercise 4: Constant propagation

A variable is assigned the same constant in both `if`/`else` branches. Describe how the compiler replaces subsequent reads with the constant.

### Exercise 5: CSE

Two identical expressions appear inside a function. State conditions for reusing the result and give an aliasing scenario where CSE is unsafe.

### Exercise 6: Inlining

A small function is invoked at thousands of call sites. Analyze the benefits and code-bloat risks of inlining every call site.

### Exercise 7: Loop optimization

A loop computes an invariant expression on every iteration. Apply loop-invariant code motion and list semantic preservation conditions.

### Exercise 8: Allocation

A DSL allocates many temporary objects in a `map`/`filter` pipeline. Compare collection fusion, lazy evaluation, and object pooling.

### Exercise 9: Target backends

An optimization pass improves JVM performance yet slows down JavaScript. Propose how to structure target capabilities and backend-specific passes.

### Exercise 10: Benchmarking

Design a benchmark comparing generated code before and after optimization, covering baselines, warmups, metrics, profiling, and noise control.

## Conclusion

Generated-code optimization makes programs emitted from a DSL use resources more efficiently, while every transformation must preserve the language's promised semantics. A pipeline with clean IR and independent optimization passes lets compilers apply constant folding, propagation, dead-code elimination, CSE, inlining, specialization, loop optimizations, and allocation reduction in a controlled manner. Real impact depends on target backends, data layouts, runtimes, and actual workloads—requiring benchmarks, profiling, correctness testing, and tracking compile time, code size, and memory. Preserving source mappings, optimization remarks, and pass toggles enables teams to inspect generated code, diagnose regressions, and drive continued evidence-based improvements.
