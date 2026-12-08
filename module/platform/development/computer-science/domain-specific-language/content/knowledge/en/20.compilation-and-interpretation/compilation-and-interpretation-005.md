# Optimization in DSL Compilation and Interpretation

## Learning Objectives

After this lesson, learners will be able to:

- Explain the goals of optimization in a DSL compiler and interpreter.
- Distinguish optimizations across source code, syntax trees, intermediate representations, and runtime behavior.
- Describe an optimization pipeline and the role of optimization passes.
- Understand techniques such as constant folding, constant propagation, dead code elimination, common subexpression elimination, and inlining.
- Recognize control-flow, loop, memory, and runtime optimization techniques.
- Explain why optimizations must preserve program semantics.
- Choose optimization strategies based on measured metrics, DSL characteristics, and execution costs.
- Test equivalence, measure performance, and troubleshoot when optimizations alter behavior.

## 1. What Is Optimization?

Optimization is the process of transforming a program or how a program is executed to improve one or more properties such as speed, memory usage, code size, energy consumption, or latency. In the context of DSL compilation and interpretation, optimization is typically performed after the source has been parsed into an AST or an intermediate representation (IR).

For example, a rule DSL might contain:

~~~text
let subtotal = order.quantity * order.unitPrice
let shipping = 0
let total = subtotal + shipping
return total
~~~

If `shipping` is always `0` and addition has no side effects, the compiler can simplify this to:

~~~text
let subtotal = order.quantity * order.unitPrice
return subtotal
~~~

The resulting program performs fewer operations while still producing the same result and preserving observable behavior.

Optimization is not merely making code shorter. Shorter code can run slower; code with fewer operations can use more memory; an apparently obvious transformation can change side-effect ordering or error handling. Therefore, every optimization must be evaluated on both correctness and practical benefit.

## 2. Why Does a DSL Need Optimization?

A DSL is typically designed to solve a specific set of tasks: describing business rules, querying data, configuring workflows, defining UIs, performing financial calculations, or controlling devices. Although the syntax may be concise, a DSL program can still generate substantial work at execution time.

For example, a query DSL might describe:

~~~text
from orders
where status == "PAID"
select customerId, total
order by total descending
~~~

The compiler can analyze the query and choose an efficient execution strategy: filtering early, reading only required columns, using indexes, or pushing filters down to the database management system. This is optimization grounded in DSL semantics and backend capabilities.

Common goals include:

- **Execution speed:** reducing operation counts, function calls, or data accesses.
- **Latency:** reducing response time for a single request, especially in interactive systems.
- **Throughput:** increasing the number of programs or tasks processed per unit time.
- **Memory:** reducing allocations, data copies, or reusing structures.
- **Code size:** shrinking bytecode, machine code, or deployment bundles.
- **Runtime overhead:** reducing dispatches, lookups, type conversions, or service calls.
- **Scalability:** keeping large programs running steadily as data volume or rule count grows.

Not all goals can be optimized simultaneously. For instance, inlining can speed up function calls while increasing code size. Caching can reduce computation time while increasing memory usage and creating invalidation requirements.

## 3. At Which Stages Does Optimization Occur?

A compiler or interpreter can optimize across multiple layers:

~~~text
DSL source
    |
    v
Lexer and Parser
    |
    v
AST
    |  AST simplification
    v
Semantic analysis and type checking
    |
    v
Intermediate Representation (IR)
    |  IR optimization passes
    v
Backend or bytecode
    |  code generation / bytecode optimization
    v
Runtime
    |  caching, specialization, JIT
    v
Execution
~~~

### 3.1. Source-Level Optimization

At the source level, tools can normalize syntax or remove redundant constructs before creating IR. However, modifying source code can lose comments, formatting, or original positions. If the DSL supports a formatter or IDE, retain metadata to map results back to the original source.

### 3.2. AST Optimization

The AST holds meaningful constructs such as addition expressions, function calls, conditionals, and loops. Certain simplifications can run directly on the AST, such as replacing constant arithmetic expressions with the resulting literal.

### 3.3. IR Optimization

IR is more independent of DSL syntax and structured conveniently for data-flow analysis. This is typically where most optimization passes live because transformations can be shared across multiple source syntaxes and backends.

### 3.4. Bytecode or Machine-Code Optimization

The backend can select machine instructions, registers, data layouts, or instruction sequences tailored to the target architecture. Some optimizations make sense only once CPU or runtime characteristics are known.

### 3.5. Runtime Optimization

An interpreter can observe actual data types and runtime behavior to optimize hot spots. A JIT compiler can compile frequently executed segments into specialized machine code.

## 4. The Most Important Condition: Preserving Semantics

A valid optimization must preserve the program's observable behavior. This is commonly called semantic preservation or a semantics-preserving transformation.

Observable behavior can include:

- Return values.
- Order of side effects such as writing data, sending notifications, or calling services.
- Exceptions and errors raised.
- Evaluation order of expressions if they have side effects.
- Results depending on time, state, or external data.
- Concurrency and synchronization behavior if the DSL supports parallel execution.

For example:

~~~text
let a = chargeCard(order)
let b = writeAuditLog(order)
return b
~~~

The call to `chargeCard` cannot be removed simply because variable `a` is unused. That call has side effects and alters payment state.

Conversely:

~~~text
let unused = 10 * 20
return order.total
~~~

If multiplication is pure and cannot raise observable errors, the assignment to `unused` can be removed.

### 4.1. Pure Functions and Side Effects

A pure function's output depends solely on its arguments and causes no external state mutations. Pure functions are easier to optimize because the compiler can precompute, merge, or eliminate calls when the result is proven unnecessary.

Functions with side effects can read or write external state, perform I/O, throw errors, mutate data, or call external systems. The compiler must preserve those behaviors.

For example:

~~~text
tax = calculateTax(amount)
log("tax calculated")
~~~

If `calculateTax` is pure, the compiler can precompute it when `amount` is constant. However, `log` cannot be removed merely because its return value is unused.

### 4.2. Evaluation Order

Suppose a DSL specifies left-to-right evaluation of arguments:

~~~text
combine(nextValue(), updateCounter())
~~~

Swapping the order of the two calls can produce different results if both mutate state. An optimization may reorder computations only when they are proven independent or free of mutually interfering side effects.

### 4.3. Floating-Point Arithmetic

Floating-point operations can be affected by associativity and rounding:

~~~text
(a + b) + c
a + (b + c)
~~~

These two expressions can yield different results due to finite precision. Therefore, the compiler must not arbitrarily reorder operations if the DSL requires IEEE compliance or exact numeric semantics under published rules.

### 4.4. Overflow and Division by Zero

Constant expression optimization must know the DSL's rules for overflow, division by zero, and invalid operations. For instance, if division by zero must throw a runtime error, the compiler should not transform or drop the expression in a way that suppresses that error.

### 4.5. Assumptions About Data and Environment

A transformation is valid only when its assumptions hold. If the compiler assumes a field can never be `null` while runtime data can be `null`, optimizing property access can break the program. Assumptions must be guaranteed by the type system, schema, validation, or runtime guards.

## 5. Intermediate Representation and Optimization Passes

IR is the program representation after analysis. An IR can be close to an AST, three-address form, bytecode, a control-flow graph, or SSA (Static Single Assignment).

For example, the expression:

~~~text
total = quantity * unitPrice + shipping
~~~

can be lowered to three-address IR:

~~~text
t1 = quantity * unitPrice
t2 = t1 + shipping
total = t2
~~~

Each instruction performs one simple operation. This helps the compiler analyze dependencies and apply step-by-step transformations.

### 5.1. Control-Flow Graph

A control-flow graph (CFG) represents basic blocks and control-transfer edges between them.

~~~text
          [Entry]
             |
         [Check x]
          /     \
       true     false
        /         \
 [Block A]       [Block B]
        \         /
         [Merge]
             |
          [Exit]
~~~

The CFG helps the compiler determine which branches are reachable, where variables are defined, and which computations can move across blocks.

### 5.2. Static Single Assignment

In SSA form, each variable is assigned only once. New values receive distinct version names:

~~~text
x1 = 10
x2 = x1 + 5
x3 = x2 * 2
~~~

If multiple branches produce different values for the same variable, SSA can use a phi node to merge values at the join point.

~~~text
if condition:
    x1 = 10
else:
    x2 = 20
x3 = phi(x1, x2)
~~~

SSA clarifies variable definitions and uses, supporting constant propagation, dead code elimination, and many other optimizations.

### 5.3. Optimization Passes

An optimization pass is an IR analysis or transformation step. Examples include:

- Constant folding: precomputing constant expressions.
- Constant propagation: substituting constant values at use sites.
- Dead code elimination: removing instructions that cannot affect results.
- Common subexpression elimination: reusing results of identical expressions.
- Loop-invariant code motion: hoisting invariant computations out of loops.

Passes typically run in sequence. One pass can expose opportunities for another, so ordering and iteration count must be designed intentionally.

## 6. Constant Folding

Constant folding precomputes expressions whose operands are all known at compile time.

Before:

~~~text
timeout = 60 * 5
threshold = 100 + 20
~~~

After:

~~~text
timeout = 300
threshold = 120
~~~

The compiler eliminates the need to execute those multiplications or additions on every program run.

### 6.1. Nested Expressions

~~~text
limit = (10 + 5) * (8 - 2)
~~~

Can be simplified to:

~~~text
limit = 90
~~~

Compilers typically traverse the AST in post-order: optimize child nodes first, then evaluate the parent node.

### 6.2. Literals and Types

Constant folding must obey the DSL's type and arithmetic rules. If `10` is `Integer` and `2.5` is `Decimal`, the result may be `Decimal`. If `Money` requires a currency unit, arithmetic cannot operate solely on the numeric part while ignoring the unit.

### 6.3. Constant Expressions That May Error

~~~text
ratio = 10 / 0
~~~

The compiler must know how the DSL defines division by zero. It may report a compile-time error if this is definitely an error and semantics permit early detection. If the language specifies that exceptions must occur at runtime, the compiler must preserve the timing and error behavior.

### 6.4. Limits of Constant Folding

An expression depending on runtime data cannot be precomputed:

~~~text
discount = order.total * rate
~~~

unless the compiler has proof that `order.total` and `rate` are compile-time constants. A variable merely happening to have the same value in examples is not enough to treat it as constant.

## 7. Constant Propagation

Constant propagation replaces uses of a variable with a constant value when the compiler proves the variable holds that value.

Before:

~~~text
let limit = 100
let accepted = order.quantity <= limit
~~~

After constant propagation:

~~~text
let accepted = order.quantity <= 100
~~~

If constant folding or other simplifications follow, the compiler can optimize further.

### 7.1. When a Value Is No Longer Constant

~~~text
let limit = 100
if urgent:
    limit = 50
check(order.quantity <= limit)
~~~

After the conditional branch, `limit` no longer holds a single constant value across all paths. The compiler needs control-flow analysis to know the value can be `100` or `50`.

### 7.2. Combining with SSA

SSA gives each version of a variable a single clear definition. If a version is assigned a constant literal, the compiler can propagate that constant to all uses of that version, provided no transformation invalidates the assumption.

### 7.3. Configuration Constants

A configuration DSL may define values resolved at compile time per profile:

~~~text
constant MAX_RETRIES = 3
if retryCount < MAX_RETRIES:
    retry()
~~~

If the profile and constant are fixed, the compiler can propagate the value `3`. However, if the same artifact is shared across multiple profiles, avoid hardcoding one profile's constant into the shared artifact.

## 8. Dead Code Elimination

Dead code elimination (DCE) removes statements or computations that cannot affect the program's observable output.

For example:

~~~text
let temporary = 10 * 2
let result = order.total
return result
~~~

If `temporary` is unused and the multiplication has no side effects, the compiler can remove the computation:

~~~text
let result = order.total
return result
~~~

### 8.1. Unreachable Code

~~~text
return result
log("This line cannot run")
~~~

If `return` terminates the function, the subsequent `log` call can never execute. The compiler can eliminate the unreachable code block and emit a warning if appropriate.

### 8.2. Always-True or Always-False Conditional Branches

~~~text
if true:
    approve(order)
else:
    reject(order)
~~~

If `true` is constant and the condition has no side effects, the compiler can keep the `approve` branch and drop the `reject` branch.

### 8.3. Never Remove Side Effects

~~~text
sendNotification(customer)
let unused = 5
return success
~~~

The variable `unused` can be removed, but `sendNotification` cannot be removed simply because its return value is unused.

### 8.4. Dead Store Elimination

A value written to a variable and overwritten before being read can be a dead store:

~~~text
status = "NEW"
status = "PAID"
return status
~~~

If the first assignment has no side effects and cannot be observed by closures, callbacks, or other mechanisms, `status = "NEW"` can be eliminated.

## 9. Common Subexpression Elimination

Common subexpression elimination (CSE) detects when the same expression is computed multiple times and reuses the result when safe to do so.

Before:

~~~text
let a = order.quantity * order.unitPrice
let b = order.quantity * order.unitPrice + 10000
~~~

After:

~~~text
let product = order.quantity * order.unitPrice
let a = product
let b = product + 10000
~~~

The compiler avoids recomputing the multiplication.

### 9.1. Safety Conditions

Syntactically identical expressions do not necessarily yield identical results if they read mutable state or call functions with side effects.

For example:

~~~text
let a = currentTime()
let b = currentTime()
~~~

The two calls can return different timestamps. Do not merge them unless the function is known to be pure or have stable output.

### 9.2. Local and Global CSE

- **Local CSE:** finds repeated expressions within the same basic block.
- **Global CSE:** finds expressions that can be shared across multiple blocks in a CFG.

Global CSE requires data-flow analysis and verifying that input variables are not modified between the two sites.

### 9.3. Cost of Saving Results

Holding an intermediate result also has a cost: it occupies a register or memory and can increase register pressure. If an expression is cheap while the intermediate value lives too long, recomputing can sometimes be faster than storing and reloading.

## 10. Copy Propagation and Algebraic Simplification

### 10.1. Copy Propagation

If a variable merely copies a value from another variable, the compiler can replace uses with the original variable:

~~~text
let a = order.total
let b = a
return b
~~~

Can simplify to:

~~~text
return order.total
~~~

Perform only when no mutation, aliasing, or side effect breaks equivalence.

### 10.2. Basic Algebraic Identities

Some common transformations:

| Expression | Possible Simplified Form |
|---|---|
| `x + 0` | `x` |
| `x * 1` | `x` |
| `x - 0` | `x` |
| `x * 0` | `0` |
| `x / 1` | `x` |
| `true and x` | `x` |
| `false or x` | `x` |

These rules hold only when consistent with the DSL's types and semantics.

### 10.3. Caution with Side Effects

~~~text
calculateAndLog() * 0
~~~

The entire expression cannot be replaced with `0` if `calculateAndLog` has side effects or can raise an error. The compiler may discard the multiplication result but must still preserve the function call in order.

### 10.4. Caution with Floating-Point Arithmetic

`x * 0` cannot always be replaced with `0` under strict floating-point semantics due to `NaN`, infinity, and signed zero. The compiler must follow the DSL's arithmetic policy and selected optimization level.

## 11. Control-Flow Optimization

Control flow determines the execution order of instruction blocks. Optimizing at this layer can reduce branches, eliminate unnecessary blocks, or merge equivalent paths.

### 11.1. Constant Branch Elimination

~~~text
if environment == "production":
    enableCache()
else:
    disableCache()
~~~

If `environment` is a compile-time constant for the current build, the compiler can retain the matching branch. If the artifact must run across multiple environments, do not hardcode the branch to a single value.

### 11.2. Branch Simplification

~~~text
if condition:
    result = true
else:
    result = false
~~~

Can be replaced with:

~~~text
result = condition
~~~

This transformation requires `condition` to be evaluated exactly once while preserving evaluation order.

### 11.3. Block Merging

If one block unconditionally jumps to another with no needed intermediate action, the compiler can merge them to reduce CFG edges and simplify analysis.

### 11.4. Unreachable Branch Elimination

If the CFG proves a block cannot be reached from entry, that block can be removed. Take care with labels, breakpoints, metadata, or constructs a debugger needs to retain.

## 12. Loop Optimization

Loops execute the same work repeatedly, making them prime candidates for significant optimization.

### 12.1. Loop-Invariant Code Motion

A loop invariant is an expression whose result remains constant across iterations. If an expression depends on no variable modified inside the loop and has no side effects, it can be hoisted outside.

Before:

~~~text
for item in items:
    threshold = baseLimit * multiplier
    if item.price > threshold:
        flag(item)
~~~

After:

~~~text
threshold = baseLimit * multiplier
for item in items:
    if item.price > threshold:
        flag(item)
~~~

The compiler must prove that `baseLimit` and `multiplier` do not change inside the loop and that the multiplication introduces no altered side effects or error behavior.

### 12.2. Induction Variable Simplification

An induction variable changes by a fixed pattern on each iteration, such as `i` incrementing by one. The compiler can replace repeated multiplications with simpler updates.

~~~text
for i from 0 to n:
    index = i * 4
    use(index)
~~~

The backend can maintain `index` by adding `4` each iteration instead of multiplying `i` by `4` on every iteration. The transformation must preserve bounds and overflow behavior.

### 12.3. Loop Unrolling

Loop unrolling expands the loop body to reduce condition checks and jumps:

~~~text
for i from 0 to 3:
    process(items[i])
~~~

Can be expanded into separate `process` calls per element if the compiler knows the exact iteration count and expansion does not alter side effects.

Unrolling increases code size and instruction-cache pressure. For large loops or unknown iteration counts, excessive unrolling can slow the program down.

### 12.4. Vectorization

Vectorization applies the same operation across multiple elements using SIMD instructions or collection primitives. For example, summing numeric values can process multiple elements at once.

Not every loop can be vectorized. If each iteration depends on the previous iteration's result or contains complex branches, the compiler may be unable to apply it. For floating-point arithmetic, vectorization can alter evaluation order and must conform to precision policy.

### 12.5. Loop Fusion and Loop Fission

- **Loop fusion:** merges two loops iterating over the same data to reduce loop overhead and improve locality.
- **Loop fission:** splits one loop into multiple loops when splitting enables vectorization, parallelization, or better memory access.

Both transformations require data-dependence analysis and preserving side-effect order.

## 13. Function Inlining and Call Optimization

Inlining replaces a function call with the function's body at the call site.

Before:

~~~text
function addTax(amount):
    return amount * 1.1

total = addTax(subtotal)
~~~

After inlining:

~~~text
total = subtotal * 1.1
~~~

Inlining eliminates call overhead and exposes opportunities for constant folding or CSE. However, it can also:

- Increase code size.
- Increase compilation time.
- Increase register pressure.
- Degrade instruction-cache effectiveness.
- Make stack traces and debugging harder to follow if metadata is not preserved.

### 13.1. When to Inline

Small functions, frequently called functions, or calls with constant arguments are good candidates. Large functions or functions called only once may not be worth inlining.

### 13.2. Recursive Functions

Inlining recursive functions must be bounded to prevent infinite expansion. The compiler can inline a few initial levels, or skip inlining if benefits are unclear.

### 13.3. Functions with Side Effects

Inlining must not change how many times a function executes, its execution order, or its error behavior. Substituting the body at the call site does not automatically make transformations inside safe.

## 14. Memory and Data Optimization

In DSLs operating on collections, objects, or business data, memory costs can exceed arithmetic costs.

### 14.1. Eliminating Temporary Allocations

~~~text
result = filter(items, predicate).map(transform)
~~~

A naive execution might allocate an intermediate collection after `filter` and a second collection after `map`. The compiler or runtime can fuse the two steps into a single pass to avoid temporary collections if semantics allow.

### 14.2. Escape Analysis

Escape analysis determines whether an object escapes the scope in which it was created. If an object is used only within a function and never stored outside, the runtime can optimize its allocation or lifetime.

Some runtimes can eliminate the allocation or place data in a more suitable memory region. Exact techniques depend on the host language and runtime.

### 14.3. Object Layout and Locality

Accessing fields laid out contiguously in memory improves cache locality. For data-intensive DSLs, choosing row, column, map, or array representations can significantly affect speed.

### 14.4. Copy Elimination

If a large value is copied without needing an independent copy, the runtime can use references or move semantics when the data ownership model permits. Do not eliminate a copy if users can observe mutations to one copy affecting the other.

### 14.5. Caching

Caching stores computation or lookup results for reuse. You must define:

- Cache key.
- Expiration and eviction policy.
- Which data invalidates the result.
- Concurrency safety.
- Maximum memory allocated to the cache.

A cache lacking proper invalidation can return stale data and violate semantics, even if it runs faster.

## 15. DSL-Specific Optimizations

One advantage of a DSL is that the compiler knows the domain meaning of statements. As a result, it can optimize at a higher level than general-purpose machine operations.

### 15.1. Query Optimization

For query DSLs, the compiler can:

- Push filters closer to the data source (predicate pushdown).
- Select only needed columns (projection pruning).
- Reorder joins based on size estimates.
- Use indexes or partition pruning.
- Fuse compatible transformation steps.

For example:

~~~text
from orders
where status == "PAID"
select customerId, total
~~~

If the backend supports source-side filtering, the compiler can send the condition down to the database instead of loading the entire table and filtering in the interpreter.

### 15.2. Rule Engine Optimization

For rule DSLs, the compiler can:

- Group shared conditions.
- Order pure conditions by cost and early-rejection likelihood, if order is unobservable.
- Build indexes on frequently compared properties.
- Partition rules by event type or data field.
- Avoid re-evaluating invariant conditions.

Do not reorder conditions if they have side effects, raise different errors, or if the DSL mandates sequential evaluation.

### 15.3. Workflow Optimization

For workflow DSLs, the compiler can eliminate unreachable steps, fuse pure steps, or precompute configuration expressions. However, it cannot drop a step that sends an email, writes an audit log, or calls a service just because it produces no return value.

### 15.4. Schema-Driven Optimization

If a schema specifies fixed field types and available indexes, the compiler can choose efficient access paths. If schemas evolve across versions, optimized artifacts must be tied to schema versions or checked for compatibility.

## 16. Optimizations Inside an Interpreter

Interpreters typically execute AST or bytecode directly. Even without emitting machine code upfront, an interpreter still has many optimization opportunities.

### 16.1. Compiling AST to Bytecode

Instead of traversing the AST and dispatching on node type each time, an interpreter can compile the AST to more compact bytecode:

~~~text
LOAD order.quantity
LOAD order.unitPrice
MULTIPLY
STORE subtotal
~~~

Bytecode reduces AST traversal overhead and can be optimized prior to execution.

### 16.2. Efficient Dispatch

An interpreter can reduce opcode handler dispatch overhead by organizing dispatch efficiently, batching operations, or leveraging optimal host-language execution constructs.

### 16.3. Inline Caches

If an expression repeatedly accesses the same object type or field, the runtime can cache lookup details. For instance, `order.total` repeatedly accesses the `total` property on an `Order` object. An inline cache can remember the field offset or access path.

If the object type changes, the cache must check a guard and update or fall back to the general path.

### 16.4. Specialization

The runtime can generate specialized versions of an operation based on common types:

- Fast path for `Integer + Integer`.
- Fast path for `Money + Money`.
- General path when types are unknown ahead of time.

Specialization must include guards to confirm the assumption still holds. Otherwise, the program can misbehave when encountering data of a different type.

## 17. JIT Compilation and Profile-Guided Optimization

Just-in-time compilation (JIT) compiles parts of a program to machine code at runtime. JIT is typically beneficial when segments execute repeatedly.

### 17.1. Interpreter and JIT

A runtime can:

1. Start execution using an interpreter.
2. Collect function call counts or loop iteration counts.
3. Identify hot spots.
4. Compile hot spots to machine code.
5. Execute machine code while assumptions remain valid.
6. Fall back to the interpreter or deoptimize if an assumption is violated.

### 17.2. Profile-Guided Optimization

Profile-guided optimization (PGO) uses actual execution data to guide optimization. Profiles can reveal:

- Which functions are called frequently.
- Which branches are taken most often.
- Which types appear at a given site.
- Which loops execute many iterations.
- Which data accesses consume the most time.

The compiler can use this data to prioritize inlining, specialization, or branch layout.

### 17.3. Guards and Deoptimization

Suppose the JIT optimizes an expression assuming `order` always has type `Order`. Specialized machine code checks a guard before accessing fields. If the guard fails, the runtime falls back to the general path or invalidates the specialized code.

Deoptimization preserves correctness when runtime assumptions no longer hold. This mechanism requires mapping machine-code state back to interpreter state to continue execution.

### 17.4. JIT Costs

JIT incurs startup overhead, memory for machine code, and compilation time. For one-off or very short programs, these costs can outweigh the benefits. Not every DSL needs a JIT; a bytecode interpreter or ahead-of-time compiler may be more suitable.

## 18. Optimization Levels

Compilers typically provide optimization levels to balance compilation speed, execution speed, and debuggability.

| Level | Common Goal | Characteristics |
|---|---|---|
| O0 | Easy debugging, fast compilation | Minimal or no optimization |
| O1 | Basic optimization | Constant folding, propagation, simple DCE |
| O2 | Stronger optimization | CSE, CFG optimization, loop opts, selective inlining |
| O3 | Prioritize performance | May add vectorization, unrolling, and aggressive inlining |
| Os | Reduce size | Prioritizes smaller code |
| Oz | Maximum size reduction per compiler | May sacrifice speed to reduce footprint |

Level names and contents are not uniform across all compilers. A DSL may name profiles differently or offer only a few options.

### 18.1. Debug Level

In debug mode, tools can retain variables, source locations, and statement boundaries so breakpoints and stepping behave predictably.

### 18.2. Production Level

In production mode, the compiler can optimize more aggressively, while retaining enough source maps and metadata so logs and stack traces remain useful.

### 18.3. Optimizing for Size

For DSLs embedded on devices or sent over a network, bytecode size and load time can matter more than peak execution speed. Eliminating duplicate code and avoiding excessive inlining can be good choices.

## 19. Ordering and Interaction Among Optimization Passes

Passes can create opportunities for one another. For example:

1. Constant propagation replaces variables with constants.
2. Constant folding simplifies new expressions to literals.
3. Branch simplification removes unreachable branches.
4. Dead code elimination deletes instructions left solely in removed branches.

~~~text
Before:
limit = 10
if limit > 5:
    result = 2 * 3
else:
    result = 99
return result

After several passes:
return 6
~~~

### 19.1. Pass Manager

A pass manager coordinates execution order, run conditions, and reused analysis info. A pass can declare that it invalidates the CFG or data-flow info so dependent analyses are recomputed when needed.

### 19.2. Iterating to a Fixed Point

Some passes run repeatedly until no further transformations occur or an iteration limit is reached. This finds a stable state (fixed point).

Never loop indefinitely. The compiler must cap iterations, detect oscillating passes, and log termination reasons.

### 19.3. Avoiding Conflicting Passes

One pass may destroy a structure needed by another pass. For instance, inlining can help constant propagation while bloating code and hindering other analyses. The pass manager must sequence and scope passes to balance net benefit.

## 20. Costs and Trade-offs of Optimization

No optimization is universally beneficial. Evaluate against real workloads.

| Technique | Potential Benefit | Cost or Risk |
|---|---|---|
| Constant folding | Fewer runtime operations | Compile time; must obey arithmetic rules |
| CSE | Avoids recomputation | Extends value lifetimes and register pressure |
| DCE | Fewer instructions and smaller code | Requires accurate side-effect analysis |
| Inlining | Reduces call overhead | Increases code size |
| Loop unrolling | Reduces branch overhead | Larger code, worse instruction-cache locality |
| Vectorization | Higher operation throughput | Requires compatible data dependencies and numeric semantics |
| Caching | Reduces computation or lookups | Memory, invalidation, and consistency |
| JIT | Accelerates hot paths | Startup, compilation, and code-management overhead |

### 20.1. Amdahl's Law

Optimizing only a small fraction of a program limits overall speedup by the remaining fraction. For example, if 80% of runtime is spent in data queries and only 20% in DSL expressions, doubling expression speed will not double overall system speed.

Therefore, measure to find bottlenecks before choosing techniques.

### 20.2. Compile Time vs. Runtime

A compiler may spend more time optimizing to reduce execution time. This makes sense for programs run thousands of times, but may not pay off for a rule executed once.

### 20.3. Memory and Cache

Optimizations via caching or inlining can reduce processing time while increasing memory usage. On resource-constrained devices, optimization objectives must account for RAM, flash, and energy.

## 21. Debugging and Observability After Optimization

Optimization can make the executed code structure differ substantially from the DSL source. Expressions can be merged, variables eliminated, or functions inlined.

To support debugging, the compiler should preserve metadata:

- Source spans of expressions and statements.
- Mappings from IR or bytecode back to source locations.
- Variable names and scope information.
- Function boundaries and inlining info.
- Optimization pass IDs or transformation reasons if analysis is needed.

### 21.1. Source Maps

Source maps map IR/bytecode instructions or machine-code positions back to lines and columns in DSL source. When runtime throws an error, tools can show a location the author recognizes rather than only a generated-code position.

### 21.2. Optimization and Breakpoints

If a statement is eliminated or merged with another, breakpoints may no longer map one-to-one. The debugger needs explicit rules: a breakpoint on a source statement can stop at the nearest corresponding instruction or report that it cannot be placed precisely.

### 21.3. Optimization Diagnostics

An explain mode or optimization report can indicate:

- Which passes modified the IR.
- Which expressions were constant-folded.
- Which functions were inlined.
- Which loops were vectorized.
- Why an optimization was not applied.

This information helps DSL developers, though it need not be exposed to everyday business users.

## 22. Testing Optimization Correctness

An optimized program must preserve results and observable behaviors under DSL semantics.

### 22.1. Before-and-After Transformation Testing

Run identical inputs through unoptimized and optimized programs, comparing results and permitted observable side effects.

For example:

~~~text
source program -> interpreter without optimization -> result A
source program -> optimized IR -> interpreter or backend -> result B
~~~

Results must be equivalent according to the DSL definition.

### 22.2. Differential Testing

If the DSL has a reference interpreter and an optimizing backend, run identical programs on both and compare. Discrepancies can expose bugs in passes, runtime, or semantic specifications.

### 22.3. Property-Based Testing

Generate many random expressions conforming to the grammar and verify equivalence before and after optimization. Bound expression size, avoid generating only constant expressions, and cover types, branches, errors, and side effects.

### 22.4. Testing Side Effects

Do not compare only final return values. Record call order, write counts, logs, or events. If an optimization drops or reorders a side effect, that is a bug even if the final value happens to match.

### 22.5. Arithmetic Testing

Include:

- Negative and positive values.
- Large values near type bounds.
- Overflow per DSL rules.
- Division by zero.
- `NaN` and infinity if floating point exists.
- Rounding and precision.
- Currency values and measurement units.

### 22.6. Benchmarking

Benchmarks measure performance on representative workloads. You should:

- Use data with realistic sizes and distributions.
- Run multiple iterations and compute appropriate statistics.
- Separate parse, compile, warm-up, and execution times.
- Prevent benchmarks from being skewed by caches or uncontrolled background tasks.
- Measure time, memory, and code size as needed.

An optimization should be retained only if measured gains are substantial enough and do not overly increase maintenance risk.

## 23. Process for Applying Optimizations

A practical process can include:

1. Define the objective: runtime, latency, memory, size, or throughput.
2. Measure the baseline on a representative workload.
3. Identify bottlenecks with a profiler or runtime statistics.
4. Pick an optimization matching the identified cause.
5. Implement or enable the pass with a narrow scope.
6. Verify semantics-preservation conditions.
7. Run equivalence and regression tests.
8. Re-measure performance and memory cost.
9. Compare results against the baseline.
10. Document assumptions, gains, limits, and invalidation conditions.

Avoid enabling multiple transformations at once without knowing which one delivers gains or introduces bugs. Making one measurable change at a time makes investigation easier.

## 24. End-to-End Example: Optimizing a DSL Rule

Consider the program:

~~~text
rule "bulk_discount" {
    let minimumQuantity = 10
    let unitDiscount = 5

    if true:
        let subtotal = order.quantity * order.unitPrice
        let repeated = order.quantity * order.unitPrice
        let discount = repeated * unitDiscount / 100
        let unused = minimumQuantity * 2
        if order.quantity >= minimumQuantity:
            return subtotal - discount
        else:
            return subtotal
}
~~~

Suppose:

- `minimumQuantity` and `unitDiscount` are constants within the rule.
- Operations on these data types are pure and have no side effects.
- `order.quantity` and `order.unitPrice` do not mutate while evaluating the rule.
- The condition `true` has no side effects.
- Numeric semantics permit the applied transformations.

The compiler can sequentially apply:

### 24.1. Constant Folding

Precompute `unused`:

~~~text
unused = 10 * 2
~~~

to:

~~~text
unused = 20
~~~

### 24.2. Dead Code Elimination

Because `unused` is unused and the computation is pure, remove that declaration.

### 24.3. Constant Propagation

Replace `minimumQuantity` with `10` and `unitDiscount` with `5` at use sites.

### 24.4. Common Subexpression Elimination

Merge the two `order.quantity * order.unitPrice` expressions into a single shared result.

### 24.5. Constant Branch Elimination

Because `if true` is always true and has no side effects, eliminate the `else` branch.

An illustrative simplified form:

~~~text
rule "bulk_discount" {
    let subtotal = order.quantity * order.unitPrice
    let discount = subtotal * 5 / 100
    if order.quantity >= 10:
        return subtotal - discount
    else:
        return subtotal
}
~~~

This example only illustrates the transformation steps. A real compiler must check `Money` types, percentages, rounding, overflow, and business rules before merging expressions or precomputing values.

## 25. Common Design Mistakes

### 25.1. Optimizing Before Measuring

Optimizing a segment that is not a bottleneck complicates the compiler without improving the system. Measure first to identify where time is spent.

### 25.2. Assuming Syntactically Identical Expressions Can Always Be Merged

Two calls with the same name might read time, state, or external data. Know purity and side effects before applying CSE.

### 25.3. Eliminating Instructions Merely Because Their Result Is Unused

An instruction may write data, send notifications, or raise errors. DCE must rely on observable effects, not merely whether the result variable is referenced.

### 25.4. Reordering Floating-Point Operations

Reassociating addition or multiplication can change floating-point results. Obey the DSL's precision mode.

### 25.5. Over-Inlining

Unbounded inlining bloats code, increases compile time, and can hurt cache performance. Enforce thresholds and use profile data.

### 25.6. Optimizing on Unguarded Assumptions

If the JIT assumes a property always has a specific type, guards or a deoptimization mechanism are required if the assumption fails.

### 25.7. Dropping Debug Metadata

Optimized code where runtime errors cannot be traced back to DSL source is hard to operate. Preserve source maps and diagnostic info appropriately.

### 25.8. Unrepresentative Benchmarks

A microbenchmark can make a pass look very fast without reflecting real workloads. Measure on representative data and execution paths.

## 26. Self-Check Exercises

### Exercise 1: Constant Folding

Given the expression:

~~~text
limit = (20 + 5) * 4 - 10
~~~

Perform constant folding and determine the result assuming all operands are `Integer` and no overflow occurs.

### Exercise 2: Constant Propagation

~~~text
let rate = 5
let discount = order.total * rate / 100
~~~

Write the IR form after propagating constant `rate`. State the conditions required for this transformation to be valid.

### Exercise 3: Dead Code Elimination

~~~text
let temporary = calculate()
return order.total
~~~

When can both `temporary` and the call to `calculate` be removed? When can only the assignment be removed while retaining the call?

### Exercise 4: Common Subexpression Elimination

~~~text
a = order.quantity * order.price
b = order.quantity * order.price + fee
~~~

Write the form sharing the common result. State the conditions for CSE to be safe if `order` can be mutated.

### Exercise 5: Loop Optimization

An expression depends on a configuration variable that remains constant throughout a loop. Describe how to hoist the expression out of the loop and what conditions must be proven.

### Exercise 6: Inlining

A function contains three simple operations but is called thousands of times. List potential benefits and costs of inlining it. Why must code size be considered?

### Exercise 7: Side Effects

Two conditions in a rule sequentially call `logDecision()` and `checkLimit()`. Explain why evaluation order cannot be arbitrarily swapped if the DSL permits side effects.

### Exercise 8: Floating-Point Arithmetic

Explain why `(a + b) + c` can differ from `a + (b + c)` with floating point. What should a DSL specify so the compiler knows whether operations can be reassociated?

### Exercise 9: Interpreter and JIT

Describe how a runtime identifies a function as a hot spot, JIT-compiles it, and uses guards to verify type assumptions remain valid.

### Exercise 10: Evaluating an Optimization

A pass reduces runtime by 8% but increases compile time by 40% and code size by 25%. List what information is needed before deciding to enable this pass by default.

## Conclusion

Optimization in DSL compilation and interpretation is the process of transforming AST, IR, bytecode, or execution strategies to improve speed, latency, memory, and other costs. Common techniques include constant folding, constant propagation, dead code elimination, common subexpression elimination, control-flow simplification, loop optimization, inlining, memory optimization, and runtime specialization. Every transformation must preserve semantics, including results, side effects, evaluation order, and error behavior. Compilers should optimize based on analysis and measurements, retain debugging metadata, and test equivalence before and after transformation. A sound strategy balances runtime gains against compile time, memory, code size, and maintainability.
