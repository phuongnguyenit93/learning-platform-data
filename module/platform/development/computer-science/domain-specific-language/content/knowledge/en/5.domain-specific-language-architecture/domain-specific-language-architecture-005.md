# DSL Runtime

A Domain-Specific Language (DSL) needs a mechanism to turn programs written by users into observable behavior: computing results, checking rules, querying data, orchestrating workflows, or generating a configuration. The mechanism responsible for receiving and executing DSL programs in a specific environment is called the **DSL runtime**.

The runtime is a key part of DSL architecture. Syntax defines what users can write; semantics defines what those constructs mean; the runtime realizes those semantics when the program is executed. If the runtime interprets the same statement differently depending on the run, the DSL will be unreliable regardless of how well the syntax is designed.

A runtime can be an interpreter directly walking the syntax tree, a virtual machine running bytecode, a library inside a host application, a remote execution service, or a combination of components. Implementation forms vary, but a runtime always needs a clear contract for input data, execution environment, behavior, outputs, errors, and resources.

## 1. What Is a Runtime?

A **runtime** is the environment and software components responsible for executing or orchestrating the execution of a DSL program. The runtime provides services that a DSL program needs at runtime, such as storing variables, evaluating expressions, invoking domain functions, accessing authorized data, managing state, and returning results.

For example, a DSL used to describe shipping policies might allow users to declare:

```text
chinh_sach giao_hang_tieu_chuan {
    mien_phi_khi tong_tien >= 500000 VND
    phi_co_ban = 30000 VND
    phi_moi_km = 5000 VND
}
```

The runtime for this DSL can receive an order, load the compiled or parsed policy, evaluate the free-shipping condition, calculate the fee, and return the result. It must understand currency types, distance units, value comparison rules, rounding rules, and how to handle missing data.

A runtime does not have to be an independent process. It can live inside a Java application, be embedded in a server, run as a service, or be part of a command-line tool. What defines it is that this component is responsible for realizing the semantics of the DSL.

### 1.1. Runtime vs. Syntax and Parser

These concepts often appear together, but they have distinct responsibilities:

| Component | Question the component answers |
|---|---|
| Syntax | In what form must users write the program? |
| Grammar and parser | Does the text follow the permitted structure? |
| Semantic checking | Are names, types, references, and rules valid? |
| Compiler or translator | Which representation is the program converted into for processing? |
| Runtime | How and in what environment is a valid program executed? |
| Host application | How are data, UI, and the DSL integrated into the product? |

A small system may combine multiple responsibilities within a single library. However, distinguishing them architecturally helps identify which stage an error belongs to and allows one component to change without disrupting the entire system.

### 1.2. DSL Runtime and Host Language Execution Environment

A DSL often relies on a host language or platform. For example, a DSL runtime may be written in Java and run on the JVM. In that case, the JVM manages Java bytecode, memory, and threads; the DSL runtime manages DSL-specific semantics such as domain variables, rules, expressions, and domain functions.

The two runtime layers interact, but they are not identical. The JVM does not inherently understand the meaning of `mien_phi_khi`; that is the responsibility of the DSL runtime. Likewise, the DSL runtime usually does not manage physical memory or CPU scheduling directly, relying instead on the host platform.

## 2. Position of the Runtime in DSL Architecture

A textual DSL architecture typically has the following processing flow:

```mermaid
flowchart TD
    A[DSL Program] --> B[Lexer and Parser]
    B --> C[AST or Syntax Model]
    C --> D[Semantic Checking]
    D --> E[Executable Representation]
    E --> F[DSL Runtime]
    G[Host Application] --> F
    H[Domain Data and Services] --> F
    F --> I[Results, Events, or Effects]
    F --> J[Diagnostics and Logs]
```

The executable representation at step E can be an AST, bytecode, a linked domain model, or host-language code. The runtime receives that representation along with the necessary context to execute it.

### 2.1. Core Responsibilities

Depending on the DSL, the runtime may take on some or all of the following responsibilities:

- **Program loading:** receiving an AST, bytecode, compiled model, or declarative document.
- **Context creation:** preparing variables, parameters, domain data, and permitted services.
- **Evaluation:** computing expression values, applying operators, and executing statements.
- **Calling domain functions:** executing functions such as `tinh_phi`, `kiem_tra_hop_le`, or `chuyen_trang_thai`.
- **State management:** tracking local variables, execution state, or sessions if permitted by the DSL.
- **Effect orchestration:** performing or requesting the host application to perform actions with external side effects.
- **Resource control:** bounding time, step counts, memory, or service call counts.
- **Error reporting:** returning errors with source location, context, and diagnostic info.
- **Completion:** releasing temporary resources, closing sessions, or finalizing transactions per contract.

Not every DSL needs variables, loops, state, or side effects. A DSL containing only mathematical expressions can have a very small runtime. A workflow orchestration DSL requires richer orchestration, state, and error-handling mechanisms.

### 2.2. Runtime and Host Application

The host application typically manages the business lifecycle outside the DSL. It authenticates users, loads data, selects the program to run, invokes the runtime, and decides how to use the result.

For example, in an e-commerce application:

1. The application validates the shipping fee calculation request for an order.
2. The application loads the order and the corresponding shipping policy.
3. The application invokes the DSL runtime with the program and input data.
4. The runtime evaluates the rules and returns the calculated fee.
5. The application displays or persists the result according to its workflow.

This division lets the DSL focus on domain rules, while the host application retains responsibility for UI, authentication, persistence, and system integration.

## 3. DSL Execution Models

A runtime can execute programs using several models. The choice affects performance, debuggability, flexibility, and system complexity.

### 3.1. AST-Interpreting Runtime

In the direct interpretation model, the parser builds an Abstract Syntax Tree (AST). The runtime traverses the tree and evaluates each node.

For example, the expression:

```text
tong_tien >= 500000 VND
```

can be represented by a tree with a `>=` comparison node, a reference node `tong_tien`, and a monetary literal node `500000 VND`. The interpreter evaluates both sides and applies the comparison defined for the money type.

Advantages:

- Direct architecture, easy to build for small DSLs.
- AST can retain source locations for accurate error reporting.
- Easy to adjust semantics during experimentation.
- Structure can be inspected or transformed before execution.

Limitations:

- Each run may have to traverse many AST nodes.
- Must guard against deep recursion or large input trees.
- Optimization can be harder than with a dedicated intermediate representation.

This model fits rule DSLs, expressions, filters, or small-to-medium configuration languages.

### 3.2. Virtual Machine and Bytecode Runtime

A compiler can translate the AST into bytecode, a simple intermediate instruction set for the DSL's virtual machine. The VM runtime reads and executes each instruction on an abstract machine.

For example, a comparison expression can be compiled into an illustrative instruction sequence:

```text
LOAD_FIELD tong_tien
PUSH_MONEY 500000 VND
COMPARE_GREATER_OR_EQUAL
RETURN
```

The virtual machine must define an instruction set, stack or registers, value types, function invocation, control jumps, and error rules. Bytecode can be persisted to avoid re-parsing and re-compiling on every run.

Advantages:

- Compact representation that is often efficient to execute.
- Bytecode can be verified before execution.
- Compiled programs can be persisted, distributed, and cached.
- The virtual machine clearly constrains which operations the DSL is allowed to perform.

Limitations:

- Must design and maintain the instruction set and virtual machine.
- Debugging tools must map bytecode instructions back to source code positions.
- Bytecode format changes can affect compatibility.

### 3.3. Compilation to a Host Language

A DSL can be translated into Java, Kotlin, JavaScript, or another host language. The host platform's compiler and runtime then execute the generated code.

For example, the rule:

```text
mien_phi_khi tong_tien >= 500000 VND
```

can be turned into a Java expression invoking methods on a context object. The DSL runtime may only be responsible for loading, linking, and calling the generated code.

The advantage is leveraging the host language's compiler ecosystem, optimizations, and debugging tools. Limitations are that generated code can be hard to read, errors must be mapped back to the DSL, and controlling program access capabilities must be designed carefully.

### 3.4. Declarative Engine Runtime

Some DSLs describe events, conditions, and rules rather than sequential instruction lists. The runtime can be a rule engine or workflow engine. The engine observes data, finds rules whose conditions match, and determines the next actions.

For example, a declarative DSL:

```text
quy_tac uu_tien_khach_hang {
    khi khach_hang.thanh_vien == VIP
    thi ap_dung_uu_tien_xu_ly
}
```

The engine can evaluate multiple rules over the same dataset, resolve conflicts, and execute rules in priority order. In this model, the runtime does not necessarily proceed from first line to last like an imperative program.

### 3.5. Hybrid Runtime

A hybrid architecture may use an AST for validation and optimization, bytecode for frequently run computations, and host application services for external effects. This is a common approach when a DSL evolves from a simple rule set into a larger component.

No single model is best for every DSL. Choose a model based on semantics, execution frequency, complexity, control requirements, and operability.

## 4. Execution Lifecycle

A DSL execution typically passes through clearly identifiable stages. Separating stages helps the system catch errors early and avoid redundant work.

```mermaid
flowchart TD
    A[Load source or compiled program] --> B[Parse if needed]
    B --> C[Syntax and semantic checking]
    C --> D[Link functions and resources]
    D --> E[Create Execution Context]
    E --> F[Evaluate or execute]
    F --> G{Succeeded?}
    G -->|Yes| H[Return result and finalize]
    G -->|No| I[Produce diagnostics or error]
    H --> J[Release resources]
    I --> J
```

### 4.1. Loading the Program

The runtime receives the DSL program from a string, file, repository, AST, or bytecode. If receiving text, the parser usually needs to run first. If receiving bytecode, the runtime needs to check the format version and validate integrity before executing.

Inputs should be bounded in size and structure. An oversized file or excessively deep syntax tree can consume substantial memory and time even before execution.

### 4.2. Validation and Linking

Before execution, the runtime or compiler can verify:

- Whether variables and functions are declared or provided.
- Whether data types are compatible with operations.
- Whether references to domain resources are valid.
- Whether the program version is compatible with the runtime.
- Whether extension functions exist and are permitted to be called.
- Whether the program exceeds defined structural limits.

**Linking** is the step that connects references in the program to actual functions, modules, data, or services. For example, the name `tinh_phi_vung` in the DSL can be linked to a function registered in the runtime.

### 4.3. Creating the Execution Context

The runtime creates an **execution context** containing the data and services needed for a single run. The context may include input parameters, variables, environment, function registry, caller identity, configuration, resource limits, and a diagnostics/logging sink.

The context needs a clear lifecycle. Data used only in one run must not accidentally persist into the next run. Shared objects must have defined concurrency rules and access permissions.

### 4.4. Evaluation and Execution

The runtime evaluates expressions, executes statements, or orchestrates rules according to published semantics. The result can be a value, a list of intended actions, a new state, events, or errors.

For declarative DSLs, the runtime may construct an execution plan before applying effects. For imperative DSLs, the runtime typically executes statements in order unless semantics specify otherwise.

### 4.5. Finalization and Resource Cleanup

When finished, the runtime returns the result and closes temporary resources such as cursors, streams, contexts, or internal transactions. If an error occurs, cleanup must still happen. Finalization rules must clarify which effects occurred and which effects were rolled back.

## 5. Execution Context and Environment

The runtime needs to know the environment in which a program runs. The same DSL expression can yield different results if data or configuration differs, so the environment is part of the execution contract.

### 5.1. Execution Context

An execution context typically contains:

| Component | Role |
|---|---|
| Input parameters | Input data for the current run |
| Variable environment | Available variables and name scopes |
| Function registry | DSL functions eligible to be called |
| Domain services | Authorized domain services |
| Configuration | Configuration affecting semantics or operations |
| Security context | Caller identity and permissions |
| Resource budget | Limits on time, steps, memory, or calls |
| Diagnostics sink | Destination for errors, warnings, and trace info |

Not every DSL program is allowed to access every component. For example, a pure expression evaluation DSL might not be permitted to access the network or database.

### 5.2. Variable Environment and Name Scope

If the DSL supports variables, the runtime must define where values are stored and how names are looked up. A common model is an **environment** consisting of name-to-value mappings, which can link to a parent environment to create nested scopes.

Example:

```text
nguong = 500000

neu tong_tien >= nguong {
    ket_qua = "du_dieu_kien"
}
```

The runtime must determine where `nguong` and `tong_tien` are resolved, which scope `ket_qua` belongs to, and whether variables inside a block shadow outer variables.

Common scope models:

- **Global scope:** values accessible across the entire program or module.
- **Local scope:** values existing only inside a block or function.
- **Parameter scope:** values passed in when calling a function.
- **Session scope:** values persisting within a time-bounded execution session.

Name shadowing, duplicate declarations, and reading uninitialized variables must have clearly defined rules. Behavior should not depend on implementation details of the host language.

### 5.3. Runtime Data Types and Values

The runtime must have representations for the types supported by the DSL. Primitive types may include numbers, strings, booleans, date/time, lists, records, and null values. Domain DSLs can add specialized types such as money, distance, weight, percentage, or order ID.

For example, `500000 VND` and `500000 USD` can both be represented with a number and currency code, but they must not be compared directly without a conversion rule. Similarly, `5 km` and `500 m` can be compared after converting to a common unit.

The runtime needs to define:

- How values are stored and passed.
- Which operations are valid for each type.
- Explicit and implicit type conversion rules.
- How absent, unknown, or invalid values are represented.
- Precision, rounding, and overflow rules.
- How domain values are compared.

Ordinary binary floating-point numbers should not be used for every quantity. Money typically requires a decimal type or integer in minor units to avoid unintended rounding errors.

### 5.4. Null Values and Unknown Data

A field with no value can mean several things: not provided, not applicable, nonexistent, or unknown. If a DSL collapses every case into a single `null` value, comparisons and conditions can yield surprises.

For example, the condition `ngay_giao < ngay_hien_tai` cannot automatically evaluate to false or true if `ngay_giao` is unknown. The runtime needs rules for missing values, such as raising an error, returning an unknown state, or using three-valued logic.

## 6. Evaluating Expressions and Executing Statements

This is the core of the runtime. The runtime must turn each syntactic construct into consistent behavior according to the semantic specification.

### 6.1. Expression Evaluation

An expression produces a value. Examples:

```text
tong_tien + phi_giao_hang
so_luong * don_gia
trang_thai == DA_XAC_NHAN
```

With an AST, the runtime usually handles each node type using an evaluator function or visitor. Illustrative pseudocode:

```java
Value evaluate(Expression expression, Environment env) {
    if (expression instanceof Literal literal) {
        return literal.value();
    }

    if (expression instanceof Variable variable) {
        return env.lookup(variable.name());
    }

    if (expression instanceof Binary binary) {
        Value left = evaluate(binary.left(), env);
        Value right = evaluate(binary.right(), env);
        return apply(binary.operator(), left, right);
    }

    throw new EvaluationException("Unsupported expression");
}
```

This is simplified pseudocode. A real runtime must handle data types, source locations, errors, recursion limits, and evaluation order according to the specification.

### 6.2. Evaluation Order

For expressions with multiple operators, the DSL must define operator precedence and associativity. For example, `a + b * c` is usually understood as `a + (b * c)`, but only when the grammar defines multiplication as having higher precedence than addition.

Evaluation order also matters when expressions contain function calls or side effects. If the DSL permits `f() + g()`, the runtime must specify which function is called first and what happens if the first function fails.

### 6.3. Short-Circuit Evaluation

For logical operators `AND` and `OR`, the runtime may use short-circuit evaluation:

- For `A AND B`, if A is already false, B does not need to be evaluated.
- For `A OR B`, if A is already true, B does not need to be evaluated.

This affects side effects if B invokes a function. Therefore, short-circuiting must be part of the published semantics, not an arbitrary optimization.

### 6.4. Statements and Control Flow

If the DSL supports statements, the runtime may need to handle variable assignment, conditionals, loops, function calls, returns, or emitting events.

Example:

```text
neu tong_tien >= 500000 {
    mien_phi_giao_hang()
} nguoc_lai {
    tinh_phi_chuan()
}
```

The runtime must determine whether conditions are evaluated once or multiple times, which block runs, and what value is returned. For loops, limits or cancellation mechanisms are needed to prevent infinite execution.

### 6.5. Sequential and Declarative Semantics

In imperative DSLs, statement order usually carries meaning. In declarative DSLs, textual order may not affect results unless the specification defines priority or overriding rules.

For example, two resource declarations in an infrastructure DSL may be processed according to dependency relationships rather than order of appearance. The runtime then needs to construct a dependency graph and determine a valid execution order.

## 7. Functions and Runtime Extensibility

Functions help a DSL reuse operations and connect with host application capabilities. A runtime typically provides a set of built-in functions and a mechanism to register extension functions.

### 7.1. Built-in Functions

A built-in function is one provided out of the box by the DSL. Examples:

```text
lam_tron(tong_tien, 0)
ngay_hien_tai()
co_trong(danh_sach, gia_tri)
```

Each function needs a clear contract: name, parameter count, parameter types, return type, possible errors, and whether it has side effects.

### 7.2. Registering Functions from the Host Application

The host application can provide domain functions to the runtime. For example, `tra_cuu_khu_vuc(dia_chi)` can call a geographic service managed by the application.

A simple registry can map function names to executable implementations:

```java
FunctionRegistry registry = new FunctionRegistry();

registry.register("tinh_phi", arguments -> {
    Money amount = arguments.getMoney("tong_tien");
    Distance distance = arguments.getDistance("khoang_cach");
    return shippingService.calculate(amount, distance);
});
```

This is an API illustration. An actual runtime must validate parameter types and counts before invocation, and translate exceptions from host code according to the DSL contract.

### 7.3. Pure Functions vs. Side-Effecting Functions

A **pure function** returns a result determined solely by its arguments and does not mutate external state. Pure functions are easy to test, cache, and re-evaluate.

Functions with side effects can read external data, write data, send notifications, or change state. These functions require clear access permissions and execution policies.

For example, `tinh_tong` is usually a pure function; `gui_email` has side effects. If the runtime allows the DSL to call arbitrary host application methods, safety boundaries and language predictability degrade.

### 7.4. Versioning Function Contracts

When parameter types or function meanings change, older DSL programs may change results. Function API versions should be managed, recorded in programs, or supported via compatibility layers when needed. Do not silently change the meaning of a function already in use.

## 8. State, Side Effects, and Transactions

A runtime may only compute pure values or it may modify systems. This distinction must be clearly reflected in the architecture.

### 8.1. Program State

State can exist at multiple scopes:

- **Transient within an expression:** intermediate values during evaluation.
- **Within a single run:** local variables or intermediate results.
- **Within a session:** data retained across multiple related calls.
- **Within the business domain:** order, account, or resource state persisted by the host application.

The runtime should clarify which scopes are supported. If a DSL program needs long-lived state, storage should usually be delegated to the host application's domain services rather than having the runtime manage a data store without a clear contract.

### 8.2. Side Effects

A side effect is observable behavior beyond the return value, such as writing data, sending notifications, calling APIs, or mutating state. Side effects complicate retries, parallel execution, and error recovery.

For rule DSLs, a useful design pattern is separating **evaluation** from **applying effects**:

1. The runtime evaluates the policy against input data.
2. The runtime returns a list of decisions or intended actions.
3. The host application checks permissions and current conditions.
4. The host application applies the actions within its own transaction.

This approach allows inspecting results before acting and supports preview mode (dry run).

### 8.3. Transactions and Atomicity

If a DSL program performs multiple changes, determine whether they must be applied atomically. For example, transitioning order status and deducting inventory may need to happen within the same transaction to avoid inconsistent state.

The runtime must not assume that every external service participates in the same database transaction. For distributed effects such as sending email or calling a shipping system, patterns like outbox, saga, or compensating actions orchestrated by the host application may be needed.

### 8.4. Dry Run and Preview

Dry-run mode lets the runtime evaluate a program and report intended actions without applying real effects. This is a valuable feature when users write policies, configurations, or high-impact rules.

Dry run is only trustworthy when the runtime and extension functions honor the read-only contract. If a function invoked during a dry run still sends emails or updates a database, preview mode is no longer safe.

## 9. Asynchrony and Task Orchestration

Some DSLs need to call network services, wait for approvals, or execute long-running workflows. In such cases, the runtime needs to define how asynchrony is handled.

### 9.1. Synchronous and Asynchronous Function Calls

With a synchronous call, the runtime waits for the function to finish before continuing. With an asynchronous call, the runtime may receive a future, promise, or task handle and resume when the result is ready.

The DSL must specify how authors await results, compose multiple tasks, or handle asynchronous errors. Handling should not depend on internal details of an underlying library.

### 9.2. Timeouts and Cancellation

Each run may have a maximum deadline. When the deadline expires, the runtime must request cancellation of cancellable tasks, stop evaluating subsequent steps, and return a timeout status. However, an effect already accepted by an external system may not be reversible; the result must reflect that clearly.

### 9.3. Long-Running Tasks and Workflows

If a DSL describes processes spanning hours or days, the runtime may need to persist workflow state, checkpoints, event history, and recovery mechanisms after process restarts.

This differs from evaluating an expression in a few milliseconds. A dedicated workflow engine can serve as the runtime, or the DSL can integrate with an existing engine.

## 10. Error Handling and Diagnostics

The runtime must distinguish errors in the DSL program from infrastructure errors or host application errors. Clear messages help users fix programs and help operations teams identify root causes.

### 10.1. Error Categories

| Error category | Examples | Usually detected at |
|---|---|---|
| Syntax error | Missing closing brace | Parse |
| Reference error | Using an undeclared variable | Semantic check or runtime |
| Type error | Adding money and a string | Type check or evaluation |
| Domain error | Negative weight | Domain rule check |
| Execution error | Division by zero, step limit exceeded | Runtime |
| Integration error | Lookup service unresponsive | Extension function or host |
| Permission error | Program calls unauthorized functionality | Permission check or runtime |
| Resource error | Timeout or out of memory | Runtime or platform |

Errors can be caught early during parsing or semantic checking. Errors that depend on runtime input data or external services can only surface during execution.

### 10.2. Source-Linked Diagnostics

A useful message should include:

- A stable error code so machines or tools can classify it.
- A clear message for the DSL author.
- Line and column numbers in the source program.
- The relevant code snippet or expression when appropriate.
- Expected and actual values if safe to disclose.
- Fix suggestions or reference documentation.
- Root cause or inner exception for engineering diagnosis.

Example:

```text
DSL-E-TYPE-004: Cannot compare Money with String.
At: policy.dsl, line 8, column 12
Expression: tong_tien >= "500000"
Hint: Use a monetary value, for example 500000 VND.
```

### 10.3. Stack Traces and Extension Function Errors

If a domain function calls a service that throws an exception, the runtime should retain the technical root cause in internal logs while translating it into an appropriate DSL error at the user interface. Do not leak sensitive details such as tokens, connection strings, or personal data in user-facing messages.

For DSLs with nested functions, stack traces should show the DSL call chain and corresponding source locations. When executing bytecode or generated code, the runtime needs to preserve mappings from execution instructions back to original DSL positions.

### 10.4. Continue or Halt Policies

An error may halt the entire program, skip a single rule, or be recorded for later handling. The policy depends on the DSL type. For instance, in data reporting, a faulty row may be isolated while other rows continue; in payment processing, an error may require aborting the entire operation.

Avoid implicit continue behaviors. The specification should state clearly which errors are recoverable, which terminate the run, and what the result state is upon partial execution.

## 11. Isolation, Security, and Resource Limits

A DSL may be authored by end users or third parties. The runtime must therefore treat programs as untrusted input that requires control, especially when programs can invoke functions or affect systems.

### 11.1. Permission Model

The runtime should provide only the capabilities a program genuinely needs. For example, a fee-calculation DSL may be permitted to read order values and call fee functions, but needs no permission to read arbitrary files, open network connections, or execute OS commands.

A **capability-based** model grants permissions through specific objects or functions passed into the execution context. A program can only perform effects for which it has been granted the corresponding capability.

### 11.2. Sandboxing

A sandbox is an isolated environment designed to limit a program's effects. Depending on architecture, a sandbox may rely on a DSL virtual machine, a separate process, a container, or platform restriction mechanisms.

Do not assume that merely using an embedded language or custom parser provides a safe sandbox. If DSL code can call arbitrary Java methods or access host objects directly, it can escape intended boundaries.

### 11.3. Resource Limits

The runtime should enforce appropriate limits on:

- Maximum execution time.
- Number of steps or node evaluations.
- Recursion depth and syntax tree depth.
- Program size and input data size.
- Number of elements created in lists or outputs.
- Number of function and external service calls.
- Memory or concurrent resources.

Limits must be enforced during execution, not only on input. For example, an iterative expression can generate an unbounded list even from a very short DSL text.

### 11.4. Data Isolation Between Runs

In a server handling many requests, the runtime can reuse compilers, registries, or immutable objects. However, environments, temporary variables, and sensitive data from one run must never leak into another run.

If shared caches exist, partition them by tenant, permissions, and program version whenever those factors affect outcomes. Never cache results that depend on identity or private data without corresponding distinguishing keys.

## 12. Concurrency and Reentrancy

A runtime embedded in a server often processes multiple programs or requests concurrently. Concurrency design directly impacts correctness.

### 12.1. Reusing Immutable Components

Configured parsers, immutable ASTs, bytecode, and function registries can be shared across multiple runs if they hold no per-request mutable state. Execution contexts should usually be created separately for each run.

### 12.2. Thread Safety

A thread-safe component can be used concurrently by multiple threads without corrupting state. If the function registry can mutate while the system is running, synchronization or startup-only registration rules are required.

Never store request data in global variables or shared fields on the runtime object. That practice can cause two users to read each other's data.

### 12.3. Reentrancy

A reentrant runtime can be called nestedly or re-entered before a previous run finishes without corrupting state. This matters if an extension function calls back into the runtime or one rule triggers another DSL program.

If reentrancy is not supported, the contract should state so clearly, and the runtime should detect invalid nested calls rather than failing with obscure errors.

### 12.4. Ordering and Conflicts

When multiple rules match simultaneously or multiple tasks update the same object, the runtime needs policies for ordering, priority, locking, or conflict resolution. Never let arbitrary collection iteration order or thread scheduling determine business outcomes.

## 13. Performance and Optimization

Runtime performance depends on program size, execution frequency, expression complexity, data, and external service call overhead.

### 13.1. Separating Compilation from Execution

If a policy runs thousands of times against different order payloads, do not re-parse and validate the full text every time. Compile once, store the validated representation, and create a fresh execution context per run.

### 13.2. Caching Compiled Programs

A cache can store ASTs, bytecode, or linked models. The cache key should account for program content, DSL version, runtime version, extension function versions, and configuration affecting semantics.

If a policy changes while the cache still serves an old program, the system may run outdated rules. Explicit invalidation or versioning mechanisms are required.

### 13.3. Expression Optimization

A compiler can perform constant folding, eliminate redundant computations, or optimize logical expressions. Optimize only when observable semantics remain unchanged.

For example, `2 + 3` can be precomputed to `5`. However, a function call with side effects cannot be arbitrarily dropped merely because its return value is unused.

### 13.4. Reducing Service Call Overhead

Network or database calls usually take much longer than in-memory expression evaluation. Queries can be batched, required data preloaded, or time-bounded caches used. Consider data consistency and permissions when caching.

### 13.5. Measure Before Optimizing

Measure parsing, compilation, linking, evaluation, and service-call latencies separately. A slow program may be caused by external queries rather than the interpreter. Optimizing the wrong layer increases complexity without meaningful gains.

## 14. Debugging and Observability

The runtime needs to provide enough information for developers and operators to understand what a program did.

### 14.1. Execution Traces

A trace can record events such as run start, condition evaluation, function calls, branch selection, errors raised, and completion. For a rule DSL, a trace can show which rules were considered, which conditions evaluated true or false, and why an action was selected.

Traces need size limits and sensitive-data filtering policies. Logging every input value can cause data leaks and generate excessive log volume.

### 14.2. Breakpoints and Step Execution

A DSL development tool may support source-line breakpoints, step execution, variable inspection, and call stack inspection. For bytecode or generated-code runtimes, execution positions must map back to the original DSL program.

### 14.3. Metrics

Useful metrics include run counts, success rates, error rates by code, parse/compile/evaluate durations, executed step counts, function call counts, and timeout counts.

Metrics should be tagged with DSL and runtime versions to detect regressions after deploying a new release.

### 14.4. Audit

For DSLs controlling policies or workflows with business impact, it may be necessary to record who ran which program, which version, against which reference data, and what decision resulted. Auditing must balance traceability requirements with protecting personal data and trade secrets.

## 15. Example Runtime Architecture for a Shipping-Fee DSL

Suppose an application needs to execute fee policies declared by operations staff. The runtime can be organized into the following components:

```mermaid
flowchart LR
    A[Policy DSL] --> B[Parser and Validator]
    B --> C[Compiled Policy]
    C --> D[Runtime Engine]
    E[Order Context] --> D
    F[Function Registry] --> D
    G[Shipping Services] --> F
    D --> H[Shipping Decision]
    H --> I[Host Application]
```

### 15.1. Inputs

The host application provides an order context:

```json
{
  "orderId": "DH102",
  "totalAfterDiscount": 650000,
  "currency": "VND",
  "distanceKm": 8,
  "areaType": "INNER_CITY"
}
```

The runtime does not need to know which database table this data came from. It only needs an input model with a clear contract.

### 15.2. DSL Program

```text
chinh_sach giao_hang_chuan {
    mien_phi_khi tong_tien_sau_giam >= 500000 VND

    phi_co_ban = 30000 VND
    phi_moi_km = 5000 VND

    neu khu_vuc == NGOAI_THANH {
        phu_phi = 15000 VND
    } nguoc_lai {
        phu_phi = 0 VND
    }
}
```

### 15.3. Processing Flow

1. The parser builds an AST and the validator verifies syntax, currency types, and property names.
2. The compiler creates a reusable policy representation.
3. The application invokes the runtime with the policy, order data, and limit configuration.
4. The runtime evaluates the free-shipping condition and regional branches.
5. The runtime computes or produces a fee decision according to defined semantics.
6. The runtime returns a structured result to the host application.

Illustrative result:

```json
{
  "orderId": "DH102",
  "shippingFee": 0,
  "currency": "VND",
  "reason": "FREE_SHIPPING_THRESHOLD_MET",
  "policyVersion": "3"
}
```

This result assumes the free-shipping policy takes precedence over other fee components. The DSL specification must define that precedence explicitly. Otherwise, a runtime might calculate the surcharge and waive the entire fee, or waive the base fee while still charging the surcharge; either could make sense in different domains.

### 15.4. Why Separate the Runtime from the Shipping Service?

The runtime understands DSL structure and rule evaluation. The shipping service understands routes, rate tables, and actual carrier data. Separating the two responsibilities allows changing service providers or how rate tables are stored without changing the language, provided the domain function contract stays intact.

## 16. Integrating the Runtime into a Java Application

In a Java application, a DSL runtime is typically provided as a library or module. The host application initializes the runtime during system configuration and reuses components that are safe to share.

Illustrative example:

```java
DslRuntime runtime = DslRuntime.builder()
    .registerFunction("tinh_phi", shippingFunctions::calculate)
    .withExecutionLimit(Duration.ofSeconds(2))
    .build();

CompiledProgram program = runtime.compile(policySource);

ExecutionResult result = runtime.execute(
    program,
    ExecutionContext.builder()
        .put("tong_tien", Money.vnd(650_000))
        .put("khoang_cach", Distance.kilometers(8))
        .build()
);
```

The API above only illustrates an integration style. A real design must clearly define:

- Whether the runtime is thread-safe for concurrent use.
- Whether `CompiledProgram` is immutable and reusable.
- Whether `ExecutionContext` belongs to a single run or can be shared.
- Whether extension functions are registered at startup or can change dynamically.
- Whether errors are returned via exceptions, result objects, or both.
- Whether execution limits apply per function, per program, or per request.
- Which resources must be closed and who owns closing them.

### 16.1. Initialization and Reuse

Compilers, function registries, and immutable configurations are usually initialized once in the application lifecycle. Compiled programs can be cached. Per-request contexts and data must be created fresh.

### 16.2. Result Handling

Return a structured result type containing the value, status, warnings, and diagnostics. The host application can translate the result into an HTTP response, UI message, or business record.

Do not let the runtime write directly to the UI or HTTP response objects of the application. That tightly couples the DSL to a specific framework.

## 17. Testing the Runtime

Runtime testing must verify semantics and operational contracts. It can be organized across multiple layers:

- **Evaluator unit tests:** each expression kind, operator, and data type yields expected results.
- **Parser/compiler tests:** valid programs translate into the right executable representation; invalid programs emit proper diagnostics.
- **Domain function tests:** check input types, outputs, errors, and permissions for each extension function.
- **Integration tests:** run the DSL through the runtime with mocked data and services.
- **Limit tests:** verify timeouts, step counts, input sizes, and depth limits are enforced.
- **Concurrency tests:** multiple parallel runs do not leak state or data.
- **Compatibility tests:** legacy programs behave predictably when running on newer runtime versions.

For rule DSLs, maintain a conformance suite describing programs, input data, expected outputs, and expected errors. This suite helps verify whether different runtime implementations obey the same semantic specification.

## 18. Versioning and Deploying the Runtime

A runtime often outlives any single DSL version. When the language evolves, compatibility must be managed across programs, compilers, runtimes, and extension functions.

### 18.1. Language Version

A program can declare its DSL version or carry version metadata. The runtime uses this to select the corresponding parsing rules and semantics.

Syntax changes may only require parser updates. Semantic changes are riskier because the same program may yield different results. Document changes that affect outputs and provide a migration plan.

### 18.2. Runtime and Bytecode Version

If the runtime persists bytecode or compiled models, version the format. A newer runtime must know how to read older versions or reject them cleanly with a compatibility error. Never attempt to execute a representation that is not fully understood.

### 18.3. Centralized vs. Embedded Deployment

An embedded runtime inside an application reduces call latency and simplifies integration, but runtime updates are tied to the application's release lifecycle.

A runtime as a centralized service allows managing versions and resources independently while serving multiple applications. In return, networking, service authentication, latency, availability, and load limits must be handled.

### 18.4. Multi-Tenancy and Per-Tenant Configuration

If multiple organizations share a runtime, partition programs, registries, caches, and data by tenant. One tenant's permissions must never affect another tenant. Tenant-specific configurations must be passed into the execution context explicitly and with version control.

## 19. Common Pitfalls in Runtime Design

### 19.1. Letting the Runtime Guess Semantics

If the specification does not define missing values, evaluation order, or rule precedence, different runtime versions may behave differently. Semantics must be defined upfront and tested against conformance examples.

### 19.2. Mixing Domain Logic with UI Details

The runtime should not depend directly on screens, HTTP requests, or UI frameworks. Accept data via contracts and return structured results.

### 19.3. Granting Overly Broad Permissions to Extension Functions

Allowing the DSL to call arbitrary host code defeats the boundaries of a DSL. Register only needed functions and enforce permissions and type checks.

### 19.4. Sharing Mutable State Across Runs

Global variables or shared contexts can cause concurrency bugs and data leaks. Separate immutable shareable components from per-run state.

### 19.5. Missing Resource Limits

A buggy or malicious program can loop infinitely, allocate huge structures, or repeatedly call services. The runtime needs budgets and effective cancellation mechanisms.

### 19.6. Dropping Source Mappings

If users only see errors in bytecode or generated code, they cannot tell which DSL line to fix. Preserve source maps and location metadata across compilation stages.

### 19.7. Caching Without Version and Permission Keys

A cache keyed solely by program name can return stale representations or another tenant's data. Cache keys must reflect all factors affecting content, semantics, and access control.

## 20. Key Terms to Remember

| Term | Meaning |
|---|---|
| Runtime | Environment and components that execute or orchestrate DSL programs |
| Host application | Application integrating the DSL and providing data or services |
| AST | Tree representing the abstract syntactic structure of a program |
| Interpreter | Component that directly evaluates an AST or program representation |
| Bytecode | Intermediate instruction set targeting a virtual machine |
| Virtual Machine (VM) | Abstract machine that executes bytecode |
| Execution Context | Context containing variables, parameters, services, and limits for a run |
| Environment | Environment mapping variable names to values |
| Function Registry | Catalog of functions a DSL program is permitted to call |
| Side Effect | Observable effect beyond the returned value |
| Sandbox | Mechanism isolating and restricting a program's capabilities |
| Short-circuit Evaluation | Logical evaluation that stops early once the outcome is determined |
| Trace | Stream of events describing an execution |
| Dry Run | Trial run to inspect expected results or effects without applying real changes |
| Source Map | Mapping from execution representation positions back to DSL source code |
| Conformance Test | Test verifying a runtime complies with the language specification |

The runtime is where DSL semantics become actual behavior. A good runtime executes programs consistently, manages context and state cleanly, controls effects and resources, and provides errors and traces sufficient for inspection. When designing a runtime, start from the DSL's semantic contract and the domain's execution needs; only then choose an interpreter, virtual machine, host-language compilation, or specialized engine to realize that contract.
