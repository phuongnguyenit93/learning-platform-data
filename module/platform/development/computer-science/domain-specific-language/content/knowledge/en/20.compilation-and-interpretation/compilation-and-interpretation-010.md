# Trade-offs Between Compilation and Interpretation

## 1. Two Execution Strategies in DSLs

When designing a Domain-Specific Language (*DSL*), the team must decide how to turn source programs into runtime behavior. The two classic strategies are **compilation** and **interpretation**.

- **Compilation:** a compiler analyzes the source program, enforces required rules, and translates the program into a target form such as machine code, bytecode, intermediate code, or source code in another language. That target form is then executed by hardware, a virtual machine, or a corresponding runtime.
- **Interpretation:** an interpreter reads the program structure and directly drives the evaluation of DSL expressions, statements, or operations inside a runtime environment.

These two strategies represent opposite ends of a design spectrum. Many practical systems combine them: a parser constructs an AST, a compiler lowers the AST to bytecode, and a virtual machine interprets the bytecode; or a runtime compiles frequently executed segments to machine code via JIT (*Just-in-Time compilation*).

For example, the same rule DSL:

~~~text
rule "large-order" {
    when order.total >= 1000000
    then applyDiscount(order, 0.05)
}
~~~

An interpreter can traverse the AST, evaluate the condition, and call the corresponding execution function. A compiler can translate the rule into bytecode or machine code, after which the runtime executes the compiled output.

The goal of this problem is not to find one approach that always beats the other. You must pick an architecture suited to program scale, execution frequency, deployment environment, error-feedback needs, flexibility, and operational risks of the DSL.

## 2. Compilation and Interpretation Pipelines

### 2.1. Compiler Pipeline

A typical compiler consists of the following steps:

~~~text
DSL source
    |
    v
Lexer
    |
    v
Parser
    |
    v
AST / semantic model
    |
    v
Semantic analysis
    |
    v
Intermediate representation (IR)
    |
    v
Optimization
    |
    v
Code generation
    |
    v
Machine code / bytecode / target source
    |
    v
Execution
~~~

Depending on the system, some steps may be merged or repeated. For example, a compiler might emit bytecode for a VM instead of native machine code. A source-to-source compiler might generate Java, JavaScript, or SQL and delegate execution to the target platform.

### 2.2. Interpreter Pipeline

A traditional interpreter typically follows this pipeline:

~~~text
DSL source
    |
    v
Lexer
    |
    v
Parser
    |
    v
AST / semantic model
    |
    v
Interpreter
    |
    v
Evaluation environment
    |
    v
Result / side effects
~~~

An interpreter still needs a lexer, parser, and usually semantic analysis. The primary difference lies in the execution step: instead of producing a standalone target program, the interpreter walks the program structure and performs the corresponding behavior.

An interpreter can parse source on every run or cache the parsed AST to run repeatedly. Hence, never equate "interpretation" with reading characters one by one and executing them on the spot.

### 2.3. Hybrid Pipeline

A DSL can use a bytecode VM:

~~~text
DSL source
    |
    v
Lexer / Parser / Semantic analysis
    |
    v
Bytecode compiler
    |
    v
Bytecode
    |
    v
Virtual machine
    |
    +----> Interpreter for bytecode
    |
    +----> JIT compiler for hot code
                 |
                 v
             Native code
~~~

This approach retains runtime flexibility and can achieve high performance when code segments execute frequently. In return, the system must manage the bytecode format, VM, profiling, caches, and multiple diagnostic layers.

## 3. High-Level Comparison

| Criterion | Compilation | Interpretation |
|---|---|---|
| Conversion timing | Before running or during build/deploy | At runtime or right before evaluation |
| Intermediate output | Machine code, bytecode, IR, or target code | AST, semantic model, or instructions processed by interpreter |
| Startup time | Can be low if artifacts are ready; builds can take time | Can be fast for small scripts, though runtime parse/analysis adds startup cost |
| Repeated performance | Usually strong when target code is optimized | Can be lower due to dispatch and runtime checks |
| Optimization | Can optimize whole programs or per module | Can optimize dynamically, depending on interpreter/JIT |
| Error feedback | Can catch many errors before running | May catch errors only when an execution path runs |
| Flexibility | Changes usually require recompiling artifacts | Can load or swap rules at runtime |
| Deployment | May need platform-specific artifacts | Requires a compatible interpreter/runtime |
| Source debugging | Needs source maps or metadata | AST/source locations usually stay closer to source |
| Security | Artifacts may be harder to read yet still need sandboxes and checks | Runtime can centralize capability checks; source is easier to inspect |
| Platform dependence | Machine code depends on architecture; bytecode depends on VM | Depends on interpreter and runtime |
| Best suited for | Stable programs, high execution counts, high throughput needs | Frequently changing rules, short tasks, interactive and dynamic control |

Trends in this table are not absolute guarantees. An interpreter with a solid JIT can outperform a naive compiler; a compiler can emit portable bytecode; an interpreter can cache ASTs and avoid re-parsing on every run. Measure on real workloads.

## 4. Performance Trade-offs

### 4.1. Execution Overhead

An interpreter usually executes a dispatch cycle for every node or instruction. For instance, when evaluating:

~~~text
total = subtotal + tax
~~~

An interpreter may:
1. Read the `Add` node.
2. Call the evaluator for the left operand.
3. Call the evaluator for the right operand.
4. Check types and perform addition.
5. Store the result into the environment.

If this expression runs millions of times, dispatch, variable lookup, and dynamic checking overhead can become substantial.

A compiler can translate the expression into instructions or machine code close to target primitives. Much coordination work is resolved upfront. A compiler can also inline functions, eliminate redundant computations, or optimize data access when semantics permit.

### 4.2. Compilation Cost

Compilation incurs upfront costs before execution:
- Parsing and checking the program.
- Constructing IR.
- Optimization.
- Target code generation.
- Saving or loading artifacts.

For a rule run only once, compile time may exceed saved execution time. For a program run millions of times, initial compile cost amortizes across many runs.

### 4.3. Break-Even Point

Total time over $N$ runs can be modeled as:

~~~text
T_interpreter(N) = T_parse + N * T_eval

T_compiler(N) = T_parse + T_compile + N * T_native
~~~

Where:
- `T_parse` is shared parse and analysis overhead.
- `T_compile` is additional compilation cost.
- `T_eval` is per-run cost through the interpreter.
- `T_native` is per-run cost of the compiled artifact.

If `T_eval` exceeds `T_native`, the break-even run count is roughly:

~~~text
N_break_even = T_compile / (T_eval - T_native)
~~~

This is a simplified model. It omits caching, JIT warm-up, garbage collection, I/O, runtime load times, and optimization costs. Still, it asks the right question: how many times will the program run, and will compilation cost pay for itself?

### 4.4. Throughput and Latency

Two systems may have different performance goals:

- **Throughput:** number of rules or transactions processed per unit time.
- **Latency:** response time for a single evaluation.

Compilers typically favor throughput when artifacts run repeatedly. Simple interpreters can deliver low latency for tiny scripts because no separate build step is needed. JITs can boost throughput after warm-up while increasing initial latency.

If a DSL powers an API requiring steady sub-few-millisecond responses, startup time and latency variance can matter more than average throughput benchmarks.

### 4.5. Memory Footprint

Compilers can produce sizable artifacts, IR, debug metadata, and machine-code caches. Interpreters need ASTs, environments, runtime state, and may retain many node objects. JITs can hold both bytecode and native code.

Neither approach universally uses less memory. Measure:
- Source and AST size.
- Bytecode or native artifact size.
- Cache memory.
- Number of concurrent programs.
- Temporary memory during compilation/optimization.
- Shared runtime overhead.

## 5. Startup Time and Program Lifecycle Trade-offs

### 5.1. One-Off Runs

For small scripts run once, an interpreter can fit well by avoiding a separate build step. Still, the interpreter must parse source and possibly run semantic analysis before evaluating.

If a compiler compiles quickly or artifacts are prebuilt, startup differences can be tiny.

### 5.2. Repeated Runs

For rules or workflows invoked continuously, compiling once and reusing the artifact reduces per-run cost.

For example, a pricing rule is evaluated on thousands of orders per minute. Compiling the rule when configuration changes and executing the artifact per order is typically preferable to repeatedly parsing and interpreting.

### 5.3. Hot Loading and Rule Updates

Interpreters can easily load a fresh AST when an administrator updates a rule. However, compilers can also support hot reload:
1. Receive new source.
2. Compile in the background.
3. Verify the artifact.
4. Atomically swap the active rule version.
5. Keep the older version for in-flight requests.

The challenge is not merely compiler versus interpreter. It also involves transactions, versioning, cache invalidation, and handling in-flight executions.

### 5.4. Cold Starts and Warm Starts

Serverless or scale-to-zero environments are sensitive to cold starts. Interpreters must load the runtime and possibly parse source; compilers must load artifacts, VMs, or native libraries. If a JIT is used, warm-up time can affect initial requests.

Measure separately:
- Cold start.
- Warm start.
- Compile time.
- Artifact load time.
- First-evaluation time.
- Steady-state time after caches/JIT warm up.

## 6. Error Detection and Diagnostics Trade-offs

### 6.1. Errors Detected Before Execution

Compilers typically run many checks before execution:
- Name resolution.
- Type checking.
- Overload checking.
- Structure and constraint checking.
- Checking certain unreachable or impossible conditions.

This surfaces errors early for authors. Still, only statically determinable issues are caught; errors depending on runtime data can still surface at runtime.

### 6.2. Errors Detected at Runtime

An interpreter may check conditions when evaluating nodes. For example, if a branch is not taken, an error in that branch's expression might not surface during the current run.

This behavior can be desirable in dynamic DSLs, yet risks hiding bugs until rare data or execution paths occur.

### 6.3. Static Checking vs. Dynamic Checking

Compilation does not mean all errors are caught statically; interpretation does not mean static checking is absent.

An interpreter can still parse, resolve symbols, check types, and validate constraints before running. A compiler can emit code that defers many type or null-safety checks to runtime.

Separate two decisions:
- Which DSL rules are checked statically?
- Does the runtime execute via compilation or interpretation?

### 6.4. Source Mapping

Compilers lower source into IR or target code, so diagnostics and stack traces need source maps:
- Which source snippet corresponds to an IR instruction.
- Which DSL node corresponds to native code.
- How inlined functions or optimizations shifted positions.

Interpreters typically retain direct links between AST nodes and source spans, making line and column reporting easier. Still, interpreters must manage mappings whenever macros, templates, or code generation are used.

### 6.5. Debugging and Tracing

Interpreters can record AST-level traces:
- Which node was evaluated.
- Intermediate values.
- Which conditional branch was taken.
- Which functions were called.
- Which variables changed.

Compilers can emit debug metadata and instrumentation, though mapping optimized code back to source takes extra work. Conversely, compilers can leverage target-platform debuggers when emitting code for a familiar runtime.

## 7. Optimization Trade-offs

### 7.1. Static Optimization

Compilers can analyze broad program scopes ahead of execution:
- Constant folding.
- Dead code elimination.
- Common subexpression elimination.
- Inlining.
- Loop optimization.
- Specialization based on known types.
- Eliminating redundant checks when safely proven.

For example:

~~~text
let threshold = 10 * 100
if order.total > threshold then
    allow()
end
~~~

The compiler can precompute `threshold` as `1000`. However, optimize only without altering observable behavior, including errors, overflow, side-effect ordering, and numeric precision.

### 7.2. Dynamic Optimization

Interpreters can optimize via:
- Caching name-resolution results.
- Inline caches for property access.
- Caching parse trees or compiled expressions.
- Specializing for common runtime data types.
- Memoizing pure expressions.

A JIT can use profiling to spot hot code and compile specialized versions based on observed types or data. When optimization assumptions break, the runtime must deoptimize back to the general execution path.

### 7.3. Cost and Complexity

Optimization increases:
- Compile time.
- IR and cache memory.
- Debugger complexity.
- Difficulty explaining execution traces.
- Risk of optimizer bugs.
- Warm-up and deoptimization overhead.

For small rule DSLs, simple optimizations or a caching interpreter may suffice. Do not add a JIT solely on theoretical expectations; require benchmarks proving net benefit.

## 8. Flexibility and Dynamism Trade-offs

### 8.1. Dynamic Behavior

Interpreters are usually convenient when the DSL supports:
- Loading rules from a database.
- Constructing expressions at runtime.
- Per-tenant configuration changes.
- Dynamic function or variable declarations.
- Reflection or metadata inspection.
- Plugin extensibility.

Because ASTs can be built and evaluated immediately, systems can support constructs unknown when building the application.

### 8.2. Compile-Time Validation

Compilers fit well when you want to:
- Reject broken programs before deployment.
- Produce inspectable, signable artifacts.
- Pin dependencies and types.
- Identify required capabilities.
- Optimize against known schemas or contexts.
- Emit manifests describing required resources.

These features can also be layered atop an interpreter via a dedicated validation step.

### 8.3. Dynamic Loading in Compiled Systems

Compilation does not force programs to be compiled together with the host application. Individual rules can be compiled when users update them, stored as artifacts, and loaded into the runtime.

This requires specifying:
- Which runtime versions an artifact is compatible with.
- Which schemas and symbols are bound.
- When caches must be invalidated.
- How to roll back to an earlier artifact.
- Which version in-flight requests use.

## 9. Portability and Platform Trade-offs

### 9.1. Native Compilation

Compilers emitting machine code must account for:
- CPU architecture.
- Operating system.
- ABI.
- Calling conventions.
- Runtime libraries.
- Hardware instruction sets and features.

Distributing native artifacts often means separate builds per platform. In return, artifacts integrate directly with the OS and native libraries.

### 9.2. Bytecode and Virtual Machines

Compilers targeting bytecode for a VM achieve higher portability than native code. Artifacts run anywhere a compatible VM exists.

In return, you must distribute the VM and manage:
- Bytecode versions.
- VM runtime versions.
- Compatibility.
- Security verification.
- Runtime libraries.

### 9.3. Cross-Platform Interpreters

An interpreter written in a portable language runs across many platforms. Users distribute DSL source alongside a compatible runtime.

This simplifies artifacts while creating dependence on interpreter versions. The same source can behave differently if the runtime changes semantics or domain libraries.

### 9.4. Transpilation

Compilers can translate DSL into a target language like Java, JavaScript, SQL, or WebAssembly. Then:
- You leverage the target platform's compiler/runtime.
- Integration into existing ecosystems is easy.
- DSL diagnostics and semantics must map cleanly to target semantics.
- Differences in types, `null`, concurrency, exceptions, and numeric behavior must be controlled.

Emitting target code does not automatically ensure semantic equivalence. The compiler must enforce the DSL's contract.

## 10. Deployment and Operations Trade-offs

### 10.1. Distributing Source vs. Artifacts

Interpreters typically need DSL source and the runtime. This helps editing and auditing, though source can expose business logic.

Compilers can distribute bytecode or native artifacts. Artifacts do not guarantee secrecy; bytecode can be reverse engineered and native binaries can be analyzed. If logic needs protection, rely on access controls, encryption, artifact signing, and threat modeling rather than assuming compilation hides secrets.

### 10.2. Build Pipelines

Compilers typically add steps:
- Compile.
- Validate artifacts.
- Package dependencies.
- Sign and store artifacts.
- Verify runtime compatibility.
- Manage caches and rollbacks.

Interpreters can skip artifact building yet still need:
- Source validation.
- Version management.
- Runtime loading.
- Capability checks.
- Parse-tree or semantic-model caching.
- Execution monitoring.

### 10.3. Updates and Rollbacks

With a compiler, you can deploy versioned artifacts and roll back to an earlier build. With an interpreter, you can roll back source or AST versions. Both must ensure in-flight requests do not switch semantics mid-execution.

A common pattern:
1. Compile or validate the new version.
2. Run against test fixtures.
3. Mark the version ready.
4. Shift traffic or rule evaluation to the new version.
5. Monitor errors and latency.
6. Roll back if thresholds are breached.

### 10.4. Observability and Auditing

Business DSLs may require auditing:
- Who changed a rule.
- Which source or artifact version ran.
- Which input context was supplied.
- Which results and side effects occurred.
- Which runtime version processed it.
- Which diagnostics or exceptions occurred.

Interpreters trace easily at the node level; compilers can rely on artifact hashes and execution metadata. Either way, audits must tie to immutable versions so events are reproducible.

## 11. Security and Isolation Trade-offs

### 11.1. Interpreters Are Not Automatically Safe

An interpreter that allows calling arbitrary host application methods can be as dangerous as any code-execution engine. DSLs need capability limits:
- Expose only necessary APIs.
- Restrict file/network access.
- Control reflection.
- Enforce time and memory limits.
- Cap service call counts.
- Isolate data across tenants.

### 11.2. Compilers Are Not Automatically Safe

A compiler emitting native code or bytecode can still produce dangerous programs if the DSL permits them. Compilers must:
- Validate allowed constructs.
- Never emit calls beyond granted capabilities.
- Verify artifacts and metadata.
- Sign artifacts when provenance guarantees are needed.
- Execute inside an appropriate sandbox.
- Enforce runtime resource limits.

### 11.3. Static Validation vs. Runtime Enforcement

Static checks can catch certain disallowed actions before execution. However, permissions change, data can be untrusted, and external dependencies can change.

Therefore, sensitive operations need permission checks at runtime or inside target services, even if the compiler checked them beforehand.

### 11.4. Multi-Tenant DSLs

If each tenant authors its own rules:
- Interpreters can spin up isolated environments and load rules dynamically.
- Compilers can compile per tenant or rule group, then cache artifacts by tenant and version.
- Caches must isolate tenants so artifacts or contexts never cross boundaries.
- Logs and diagnostics must never leak another tenant's source or data.

The choice depends on tenant count, rule-change frequency, invocation volume, and isolation requirements.

## 12. Development and Maintenance Costs

### 12.1. Simple Interpreters

A basic AST interpreter can be easy to build:
- Each node type has an `evaluate` function.
- A runtime environment manages variables and scopes.
- Operations invoke corresponding handlers.
- Every node can be traced.

For small DSLs, this is a fast way to prototype and validate semantics with domain experts.

### 12.2. Compilers

Compilers may additionally require:
- A stable IR.
- Type lowering.
- Code generation.
- A register or stack model.
- A runtime ABI.
- Optimization passes.
- Debug metadata.
- Artifact versioning.

Complexity rises sharply if multiple target platforms or aggressive optimizations are needed.

### 12.3. Complex Interpreters

A production interpreter can also grow very large when supporting:
- Type inference.
- Closures.
- Concurrency.
- Transactions.
- Sandboxing.
- Incremental evaluation.
- Profiling.
- Caching.
- Hot reload.
- A debugger.

Thus, cost comparisons should examine actual feature sets rather than assuming every interpreter is small and every compiler is large.

### 12.4. Compatibility Costs

Compiler artifacts must remain compatible with runtimes and targets. Interpreters must preserve behavior across engine versions. Both must manage:
- DSL versions.
- Standard library versions.
- Schemas or domain models.
- Deprecations.
- Migrations.
- Regression tests.

## 13. Hybrid Models: Bytecode, VM, and JIT

### 13.1. Bytecode VM

A compiler can translate an AST into bytecode:

~~~text
DSL:
total = subtotal + tax
~~~

Illustrative bytecode:

~~~text
LOAD subtotal
LOAD tax
ADD
STORE total
~~~

The VM reads and executes each instruction. This is interpretation at the bytecode level, even though the DSL went through a compilation step.

Advantages:
- Small, stable instruction set.
- Easy capability enforcement.
- Artifacts smaller than ASTs in many systems.
- Cacheable and reusable.
- Easy to add a bytecode verifier.

Limitations:
- Must design and maintain the VM.
- Must version bytecode.
- Performance depends on interpreter dispatch and optimizations.
- Source debugging requires mapping instructions back to source.

### 13.2. Just-in-Time Compilation

JIT compiles code at runtime. A common strategy:
1. Start with an interpreter or bytecode VM.
2. Collect profiling data.
3. Identify frequently called functions or rules.
4. Compile hot segments to native code.
5. Run native code.
6. Deoptimize if optimization assumptions break.

JIT fits code executed repeatedly where compiling everything before deployment is impossible or undesirable.

### 13.3. Ahead-of-Time Compilation

AOT (*Ahead-of-Time compilation*) compiles before the program runs. It reduces startup time, avoids JIT warm-up costs, and emits inspectable, deployable artifacts.

AOT may sacrifice some runtime data specialization. Some systems combine AOT for stable code with JIT for dynamic code.

### 13.4. When to Choose a Hybrid Model

A hybrid model is useful when:
- Rules need dynamic loading yet execute many times.
- Fast startup and high post-warm-up throughput are both needed.
- Static checks are needed alongside partial dynamism.
- You want portable bytecode distribution plus native speed on hot paths.
- Workloads are skewed: a few rules are very hot while many rules run rarely.

The cost is greater architectural complexity requiring profiling, caching, invalidation, deoptimization, and multi-tier debugging tools.

## 14. Example Choices for Different Kinds of DSLs

### 14.1. Configuration DSLs

For example:

~~~text
service "billing" {
    timeout = 5s
    retries = 3
    endpoint = "https://billing.example"
}
~~~

Configurations are usually parsed, validated, and converted into objects or models. A full interpreter or native compiler is rarely necessary.

A suitable approach can be:
- Parse source into a model.
- Validate types, required fields, and constraints.
- Convert the model into runtime config.
- Cache validated results.

If configs include dynamic expressions, a small interpreter can evaluate those expressions.

### 14.2. Business Rule DSLs

For example:

~~~text
rule "vip-customer" {
    when customer.totalSpent > 10000000
    then customer.level = "VIP"
}
~~~

If users edit rules frequently and need immediate effect, an interpreter or bytecode compiler with hot reload works well.

If rules are evaluated millions of times, compile once on update and cache the artifact. Measure rule count, execution count, context size, and expression complexity.

### 14.3. Query DSLs

Query DSLs can compile to SQL or a query plan. Compilation helps:
- Validate table and column names against schemas.
- Bind parameters.
- Optimize predicates.
- Build query plans.
- Restrict permitted queries.

An interpreter can help for in-memory filter expressions or environments lacking a query compiler backend. However, if the goal is leveraging a database optimizer, compiling to SQL/query plans is more natural.

### 14.4. Workflow DSLs

Workflows usually require durable state, retries, timeouts, events, and compensation. An interpreter can orchestrate steps from a workflow model. A compiler can translate workflows into state machines or execution plans.

Workflow engines are often hybrid: parse/validate the workflow, compile into a plan, then let a runtime engine interpret the plan while persisting state. This illustrates how both strategies coexist at different layers.

### 14.5. Numerical or Data-Transformation DSLs

If expressions run repeatedly over large datasets, compilers or vectorized execution offer advantages. If expressions are small, constantly changing, and need flexible control, an interpreter can be simpler.

## 15. Decision Matrix

Evaluate against the following questions:

| Question | Favors Interpretation | Favors Compilation |
|---|---|---|
| Do rules change frequently? | Yes, immediate activation needed | Infrequently, artifacts can be built |
| How often does each program run? | Few times or unpredictable | Many times, steady workload |
| Is high throughput required? | May require JIT/caching | Usually suits ahead-of-time compilation |
| Must static errors block deployment? | Static validation can be added | Compilers fit this pipeline naturally |
| Must expressions load dynamically? | Natural fit | Can compile upon loading |
| Are there multiple target platforms? | Ship source and runtime | Bytecode/VM or multiple native targets |
| Must platform optimizers be leveraged? | Usually less direct | Compile to appropriate target |
| Is per-node tracing required? | Usually straightforward | Needs debug metadata/instrumentation |
| Is the runtime resource-constrained? | Manageable via evaluator | Manageable via verifier and sandbox |
| Does the team have compiler expertise? | Interpreters are easier to start | Requires investing in IR/codegen/tooling |

This matrix guides thinking; it does not replace benchmarks or risk analysis.

## 16. How to Measure Before Deciding

Do not pick a compiler assuming "compiled code is always faster," or pick an interpreter solely because it takes less code. Build benchmarks reflecting real workloads.

### 16.1. Characterize the Workload

Gather:
- Number of DSL programs/rules.
- Average and maximum source sizes.
- Update frequency.
- Evaluations per version.
- Expression complexity.
- Host function or service call counts.
- Context size.
- Ratio of executed vs. skipped rules.
- Number of concurrent tenants or workspaces.

### 16.2. Metrics to Measure

| Metric | How to Measure |
|---|---|
| Parse time | Time to build AST/model |
| Compile time | Time to produce bytecode/native artifact |
| First-run latency | Duration of the initial run |
| Warm latency | Duration after cache/JIT warm-up |
| Throughput | Evaluations per second |
| Memory | Heap, native memory, artifact caches |
| Update latency | Time from rule edit to activation |
| Error latency | Time to detect and return diagnostics |
| Tail latency | P95/P99 instead of averages alone |

### 16.3. Fair Benchmarks

Comparisons must hold constant:
- Inputs and semantics.
- Data context.
- Side effects.
- Runtime limits.
- Caching policies.
- Appropriate optimization levels.
- Machine specs and concurrency.

Letting an interpreter cache ASTs while forcing a compiler to recompile on every request misrepresents production architectures. Conversely, precompiling for the compiler while forcing the interpreter to re-parse on every run is equally unfair if production can cache parse trees.

### 16.4. Measure Correctness Too

Speed is not enough. Both implementations must yield equivalent results:
- Return values.
- State mutations.
- Side-effect ordering.
- Exceptions/diagnostics.
- Null rules and numeric precision.
- Behavior on timeouts or cancellation.

Optimizations are valid only when preserving published semantics.

## 17. Common Misconceptions

1. **Compiled languages are always faster:** performance depends on compiler, runtime, workload, and host-call overhead.
2. **Interpreted languages have no compile step:** interpreters may compile to bytecode or use JIT.
3. **Compilers catch every error before runtime:** data- and environment-dependent errors can still surface only at runtime.
4. **Interpreters cannot do static type checking:** interpreters can include full type checkers and semantic validators.
5. **Bytecode is pure interpretation:** bytecode is usually compiler output, which a VM may then interpret or JIT.
6. **Compiling keeps source safe or secret:** artifacts can still be reverse engineered, and behavior still needs sandboxing.
7. **Interpreters are always easier to maintain:** production interpreters often need complex caching, profiling, transactions, and security.
8. **Compilers are always harder to debug:** source maps, debug metadata, and solid tooling provide strong debugging experiences.
9. **JIT always improves performance:** short-lived or volatile workloads may not amortize warm-up and compile overhead.
10. **You can optimize freely without changing results:** numeric behavior, exceptions, evaluation order, and side effects can make transformations non-equivalent.

## 18. Process for Choosing a DSL Architecture

A practical process:

1. **Define the DSL's purpose:** configuration, rules, queries, workflows, scripting, or computation.
2. **Define source lifecycle:** authored at build time, by developers, or modified by users in production.
3. **Specify semantics:** types, evaluation order, side effects, errors, and capabilities.
4. **Estimate execution frequency:** runs per version and hot/cold rule skew.
5. **Set latency and throughput targets:** including cold starts and tail latency.
6. **Identify targets:** native, VM, browser, database, serverless, or multi-platform.
7. **Pick static checking strictness:** decide which errors must block deployment.
8. **Benchmark an interpreter baseline:** measure parse, evaluate, lookup, and host-call costs.
9. **Prototype a compiler or bytecode backend:** measure compile overhead, artifact size, and execution speed.
10. **Assess operations:** hot reload, rollback, auditing, source mapping, sandboxing, and versioning.
11. **Choose the smallest architecture meeting requirements:** add JIT or complex optimizers only when measurements justify them.
12. **Maintain shared conformance tests:** verify that interpreter and compiler behave identically when both support a DSL.

A solid design starts from semantics and workload. Once guaranteed behavior and usage patterns are clear, choosing an interpreter, compiler, or hybrid model rests on concrete evidence.

## 19. Conclusion

Compilation and interpretation are two execution strategies with distinct trade-offs. Compilation typically shines when programs run repeatedly, need heavy optimization, require controlled artifacts, or must integrate with a target platform. Interpretation is usually convenient when a DSL needs dynamic loading, rapid updates, direct AST tracing, or flexible, small workloads.

Practical DSL systems often blend both: parse and validate upfront, compile to bytecode, execute via a VM, and optionally JIT hot segments. Base the choice on rule lifecycle, invocation counts, latency, throughput, portability, diagnostics, security, and operational cost. Regardless of the path chosen, interpreters and compilers must obey the same semantic specification so DSL programs behave consistently.
