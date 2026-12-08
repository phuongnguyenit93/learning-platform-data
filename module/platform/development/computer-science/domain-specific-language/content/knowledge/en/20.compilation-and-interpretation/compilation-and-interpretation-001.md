# DSL Interpretation

## 1. What Is DSL Interpretation?

DSL (Domain-Specific Language) interpretation is the process of reading a program written in a specialized language, analyzing its structure, and executing the corresponding operations in a runtime environment. The component that performs this work is typically called an **interpreter**.

For example, a DSL used to describe order review rules might be written as:

~~~text
rule large-order {
    when order.total > money(10000000, VND)
    then requireManualReview(order.id)
}
~~~

The interpreter receives the text above, recognizes the rule, condition, and action, and then evaluates the condition using the order's data. If the condition is true, it invokes the action to request manual review.

Interpretation is not simply reading each line of text and executing it immediately. A complete interpreter typically has the following stages:

1. Reading the DSL source and recognizing tokens.
2. Parsing tokens into a syntax tree or intermediate representation.
3. Checking names, types, and static constraints if the language supports them.
4. Linking the functions, modules, and capabilities that the program is allowed to use.
5. Evaluating expressions and executing statements at runtime.
6. Collecting results, errors, and information for debugging or auditing.

The interpreter is a critical part of DSL architecture because it determines the actual meaning of the program, how data is accessed, how actions are invoked, and the safety boundaries during execution.

## 2. How Do Interpretation and Compilation Differ?

Compilation transforms the source program into a target form before the program is run. The target form can be machine code, bytecode, host-language source code, or an intermediate representation. Interpretation typically evaluates a representation of the program within a runtime instead of producing a standalone executable beforehand.

| Criterion | Interpretation | Compilation |
|---|---|---|
| Processing time | Can parse and execute within the same run flow | Usually has a transformation step before running |
| Output | Execution results, runtime state, or temporary bytecode | Machine code, bytecode, target source code, or artifact |
| Flexibility | Can receive a new program and run it immediately | Requires recompilation when source or dependencies change |
| Error detection | Can detect errors during parsing, checking, or when entering an execution branch | Can detect many errors before running |
| Performance | Depends on the interpreter, optimizations, and runtime overhead | Target code can be heavily optimized beforehand or at runtime |
| Portability | The runtime must be present on the target environment | The artifact depends on the target code type and corresponding runtime |

This distinction is not absolute. An interpreter can compile a DSL into bytecode and then execute it with a virtual machine. A compiled system can also use an interpreter to run certain expressions or evaluation phases.

Therefore, we need to distinguish between the **execution model** and the **implementation steps**. A system is called a DSL interpreter if the runtime is responsible for interpreting the program's meaning and orchestrating execution, even if it includes a step that translates the AST into internal bytecode.

## 3. Pipeline of an Interpreter

A typical interpretation pipeline:

~~~mermaid
flowchart TD
    A["DSL source"] --> B["Lexer"]
    B --> C["Parser"]
    C --> D["AST"]
    D --> E["Static checks"]
    E --> F["Link functions and modules"]
    F --> G["Interpreter / VM"]
    G --> H["Runtime context"]
    H --> I["Results and diagnostics"]
~~~

### 3.1. Reading and Parsing the Source

The lexer turns characters into tokens. The parser uses a grammar to construct an AST (Abstract Syntax Tree). The AST represents the meaningful structure of the program, such as rule declarations, comparison expressions, function calls, and actions.

For example:

~~~text
let payable = subtotal - discount;
~~~

can be represented conceptually as:

~~~text
VariableDeclaration
  name: payable
  initializer:
    BinaryExpression
      operator: SUBTRACT
      left: Identifier(subtotal)
      right: Identifier(discount)
~~~

The interpreter works with this structure instead of having to re-parse the character string on every execution.

### 3.2. Checking and Linking

Before running, the system can check declared names, expression types, function signatures, and access permissions. Then, a linker or registry binds function names in the AST to their actual implementations.

For example, the call `requireManualReview` can be bound to a function handle registered by the host application. If the function does not exist or is not permitted under the current policy, the system should report an error before executing the rule.

### 3.3. Execution

The interpreter traverses the AST or runs bytecode inside a runtime context. The context provides variables, input data, built-in functions, configuration, permissions, and resource limits. The result can be a value, a set of changes, or a sequence of actions.

## 4. Common Interpretation Architectures

### 4.1. Tree-Walk Interpreter

A tree-walk interpreter traverses the AST directly. Each node type has its own evaluation rule. For example:

- A literal returns its corresponding value.
- An identifier looks up its value in the current environment.
- A binary expression evaluates both operands and applies the operator.
- A function call evaluates its arguments and invokes the corresponding function.
- An `if` statement evaluates the condition and executes the appropriate branch.

A common way to organize this is using a visitor:

~~~java
interface ExpressionVisitor<T> {
    T visitLiteral(LiteralExpr expression);
    T visitVariable(VariableExpr expression);
    T visitBinary(BinaryExpr expression);
    T visitCall(CallExpr expression);
}

interface Expression {
    <T> T accept(ExpressionVisitor<T> visitor);
}
~~~

The interpreter implements the visitor to evaluate each node. The return type `T` can be `Value` or a specific runtime value type.

Advantages:

- Simple architecture, easy to implement for a small DSL.
- Easy to map runtime errors back to source nodes.
- Easy to add new expression types and evaluation rules.
- No need to generate target code or build a dedicated virtual machine.

Trade-offs:

- Every execution typically has to traverse the AST.
- Many node classes and visitor calls can create overhead.
- Optimization over the instruction stream is harder compared to bytecode.
- Recursion management needs attention when expressions or blocks are deeply nested.

Tree-walk is well suited for configuration DSLs, rule engines, business expressions, or languages with a moderate set of statements.

### 4.2. Bytecode Interpreter and Virtual Machine

Instead of traversing the AST directly, the system can translate the AST into bytecode. Bytecode is a high-level instruction set designed for a dedicated virtual machine.

For example, the expression:

~~~text
total = subtotal - discount
~~~

can be translated into hypothetical instructions:

~~~text
LOAD subtotal
LOAD discount
SUBTRACT
STORE total
~~~

The virtual machine (VM) reads and executes each instruction. A VM typically has:

- Instruction set: the supported instructions.
- Program counter: the position of the next instruction.
- Operand stack or registers: where intermediate values are stored.
- Call stack: function call information and execution frames.
- Runtime values: the DSL's value model.
- Exception or error mechanism: error-handling mechanism.

Advantages of bytecode:

- Compact representation that can be executed repeatedly.
- Can be optimized before running.
- Decouples the parser from the execution engine.
- Easy to cache or package parsed programs.
- Can enforce instruction limits and verify bytecode before running.

Trade-offs:

- Must design the instruction set and VM.
- Debugging requires mapping bytecode instructions back to AST nodes or source locations.
- Must manage bytecode version compatibility.
- Testing and optimizing a VM is more complex than tree-walk.

### 4.3. Hybrid Interpreter

A system can use tree-walk initially, and then compile frequently invoked expressions or rules into bytecode. This approach preserves simplicity during development while paving the way for optimization when needed.

A hybrid architecture can:

1. Parse the DSL into an AST.
2. Execute the AST directly for small programs or initial runs.
3. Track the invocation frequency of nodes or rules.
4. Compile hot paths into bytecode.
5. Cache bytecode keyed by source version and runtime version.
6. Run bytecode for subsequent executions.

Not every DSL needs a hybrid approach. Only add multiple execution tiers when specific performance or deployment requirements call for it.

## 5. Runtime Environment

The runtime environment is the set of state and services visible to the DSL program when it runs. It may contain:

- Local and global variables.
- Input data, such as `order` or `customer`.
- Built-in functions and operators.
- Module, type, and object registries.
- Per-tenant or per-environment configuration.
- Clock, locale, and timezone if the DSL requires them.
- Capability access permissions.
- Time, memory, and execution step budgets.

For example, a rule using order data:

~~~text
rule priority-customer {
    when customer.membership == "GOLD"
    then setPriority(order.id, HIGH)
}
~~~

The interpreter needs a way to provide `customer`, `order`, and the `setPriority` function into the runtime. These names should not automatically have access to all data in the host application. The context should provide only the exact data and actions the program is permitted to use.

## 6. Variable Environment and Scope

The interpreter needs to track variable values while the program runs. A common structure is an **environment**, which maps names or symbols to values.

For example:

~~~text
let threshold = 100;

function isLarge(value) {
    let minimum = threshold;
    return value > minimum;
}
~~~

When calling `isLarge`, the interpreter creates an environment for the parameter `value` and variable `minimum`. The function can access `threshold` from the outer scope if the DSL uses lexical scoping.

### 6.1. Lexical Scope

Lexical scope determines variable visibility based on declaration position in the source code. A function or block can see declarations in enclosing scopes according to the language's rules.

For example:

~~~text
let rate = 5;

function calculate(amount) {
    let fee = amount * rate / 100;
    return fee;
}
~~~

Inside `calculate`, `rate` is looked up in the outer scope if there is no local declaration with the same name.

### 6.2. Dynamic Scope

Dynamic scope resolves variables based on the runtime call chain. This approach is less common in modern DSLs because the same function can receive different values depending on the caller, making behavior hard to predict.

If a DSL supports dynamic scope, lookup rules must be clearly documented and tested. For business rules and policies, lexical scope is generally easier to understand and analyze.

### 6.3. Shadowing

Shadowing occurs when an inner declaration hides a name from an outer scope:

~~~text
let limit = 100;

function evaluate() {
    let limit = 50;
    return limit;
}
~~~

Inside the function, `limit` refers to the value `50`. The interpreter needs to store environments by scope to resolve names properly. The DSL must also decide whether to allow shadowing or report an error when a name is redeclared.

## 7. Runtime Value Model

The interpreter needs a model to represent DSL values. A common set of values includes:

- Boolean.
- Integer and Decimal.
- String.
- Date, Time, and Duration.
- List, Map, and Tuple.
- Object or record conforming to a schema.
- Null, None, or Option.
- Function or callable.
- Domain values such as `Money`, `CustomerId`, or `OrderStatus`.

A general `Value` type can be used:

~~~java
sealed interface Value
        permits BooleanValue, NumberValue, StringValue,
                ListValue, RecordValue, NullValue {
}

record BooleanValue(boolean value) implements Value {}
record NumberValue(BigDecimal value) implements Value {}
record StringValue(String value) implements Value {}
record NullValue() implements Value {}
~~~

This is an illustrative model. A real implementation can use a tagged union, a class hierarchy, or data types from the host language.

Using a unified value model helps the interpreter clearly define comparison, type conversion, serialization, and error reporting. Avoid letting every expression return an arbitrary `Object` if the runtime needs to control types and access permissions.

### 7.1. Null and Missing Values

A DSL needs to distinguish between a `null` value, a nonexistent field, and unprovided data if these states carry different meanings. For example, the `discountRate` field could:

- Not exist in the schema.
- Exist but have no value.
- Have a value equal to `0`.

If all three are collapsed into `null`, a rule can make the wrong decision. An `Option`, `Maybe`, or a lookup result with an explicit status helps reduce ambiguity.

## 8. Expression Evaluation

The interpreter evaluates expressions according to the DSL's rules. For example:

~~~text
let payable = subtotal - discount;
let approved = payable <= creditLimit and customer.isActive;
~~~

To evaluate the second expression, the interpreter needs to:

1. Look up `payable` and `creditLimit`.
2. Perform the comparison and obtain a Boolean.
3. Evaluate `customer.isActive` according to property access rules.
4. Combine the two Booleans using the `and` operator.

### 8.1. Evaluation Order

The DSL must specify the evaluation order of operands and function arguments. For example, with addition, the left-hand side is usually evaluated before the right-hand side. With function calls, arguments may be evaluated from left to right.

An explicit order matters when expressions have side effects. If an expression writes logs or updates state, changing the order can produce different results.

### 8.2. Short-Circuit Evaluation

For the `and` and `or` operators, the DSL can use short-circuiting:

- For `A and B`, if `A` is `false`, `B` does not need to be evaluated.
- For `A or B`, if `A` is `true`, `B` does not need to be evaluated.

For example:

~~~text
customer != null and customer.isActive
~~~

If the left-hand side is `false`, the interpreter does not evaluate `customer.isActive`. This can prevent property access on a `null` value. If the DSL chooses to evaluate both sides, the behavior and null-checking requirements will differ; this must be specified clearly.

### 8.3. Comparison and Arithmetic

The runtime must define valid operations for each type. For example, adding two `Money` values is only valid if they have the same currency or a specified conversion rule exists. Division may return a `Decimal` or a ratio type depending on the DSL.

Floating-point arithmetic should not be used for financial quantities when decimal precision is required. Precision, rounding, and division-by-zero handling must be specified.

## 9. Statement Execution and Control Flow

Besides expressions, the interpreter must handle statements and control flow:

- Variable declarations.
- Assignments.
- `If`/`else`.
- Loops.
- `Return`, `break`, and `continue`.
- Function calls.
- Rule declarations or executions.
- Error handling.

For example:

~~~text
if order.total > threshold {
    requireManualReview(order.id);
} else {
    approveAutomatically(order.id);
}
~~~

The interpreter evaluates the condition and then executes one branch based on the result. For loops, there must be a mechanism to limit the iteration count or step count so that the program cannot run infinitely.

### 9.1. Return and Control Flow

A `return` statement terminates the current function and returns a value to the caller. In an interpreter, `return` can be represented using a dedicated control signal instead of a generic exception. Similarly, `break` and `continue` must be handled at the nearest enclosing loop according to scoping rules.

This allows nested control flow to execute properly without confusing runtime errors with normal control signals.

## 10. Built-in Functions and Host Language Binding

A DSL often needs to call functions provided by the host application, such as:

- Reading properties from business data.
- Computing or transforming values.
- Sending notifications.
- Creating approval requests.
- Recording events.
- Querying an authorized data source.

These functions are typically registered in a function registry:

~~~java
public interface DslFunction {
    String name();
    Value invoke(List<Value> arguments, EvaluationContext context);
}
~~~

When the interpreter encounters a function call, it looks up the name in the registry, validates argument count and types, and then invokes the implementation.

The DSL should not be allowed to arbitrarily invoke any public method of the host application. An explicit registry creates an API boundary, helping control permissions, record logs, and change implementations without coupling the DSL directly to application structure.

### 10.1. Binding and Adapters

Binding is the mechanism that maps a DSL function or type to a runtime implementation. An adapter can convert data types between the DSL and the host language.

For example, the DSL uses `Money<VND>` while the host application uses its own `Money` class. The adapter is responsible for converting and validating. This boundary needs to clearly define:

- Input and output types.
- Conversion rules.
- Which DSL error each exception maps to.
- Side effects that may occur.
- Permissions and budgets applied.

## 11. User-Defined Functions and the Call Stack

If the DSL allows users to define functions, the interpreter must handle nested calls and recursion.

Each function call typically creates a **call frame** containing:

- Parameters and local variables.
- Lexical environment or reference to a closure.
- Position of the currently executing instruction or node.
- Return address after the function finishes.
- Information for debugging and tracing.

For example:

~~~text
function calculateFee(order) {
    let subtotal = order.total;
    return subtotal * 0.02;
}

let fee = calculateFee(currentOrder);
~~~

When calling `calculateFee`, the interpreter creates a frame with `order` bound to the `currentOrder` argument. The variable `subtotal` resides in that frame. On `return`, the frame is popped from the call stack and the result is returned to the call site.

Recursion needs a depth limit or an appropriate execution technique to avoid stack overflow. If the DSL does not need recursion, it can be disallowed or restricted to reduce risk.

## 12. Closures and Higher-Order Functions

A closure is a function bundled with the environment at the place where it was created. Closures allow a function to use outer variables even after the scope that created the function has exited.

For example:

~~~text
function makeThresholdChecker(limit) {
    return value -> value > limit;
}

let isLargeOrder = makeThresholdChecker(1000000);
let result = isLargeOrder(order.total);
~~~

The lambda retains the value of `limit` from the call to `makeThresholdChecker`. The interpreter needs to represent a closure with:

- The code or AST of the function body.
- Parameters.
- The captured environment.
- Type or signature information if the DSL supports type checking.

If a closure captures mutable variables, it must be specified whether capture is by value or by reference. This rule affects behavior when an outer variable changes after the closure is created.

## 13. Runtime Errors During Interpretation

A program can parse successfully and pass static checks yet still encounter errors at runtime:

- Division by zero.
- Accessing a field that does not exist in actual data.
- Type conversion failure.
- Calling a built-in function with invalid data.
- Exceeding loop limits or recursion depth.
- External service timeout or request rejection.
- Missing capability permissions.

The interpreter should distinguish errors caused by the DSL program from infrastructure errors or host application errors. For example, calling a nonexistent function may be a program linking error; a timeout when calling a payment service is a runtime integration error.

### 13.1. Runtime Diagnostics

Runtime error information should include:

- A stable error code.
- A clear, understandable message.
- Source location of the expression or statement.
- Currently executing rule, function, or action.
- Call stack or execution trace if available.
- Correlation ID to link with host application logs.

For example:

~~~text
RUNTIME-014: Division by zero.
  at pricing.dsl:18:22
  function calculateAverage(order)
  called from rule monthly-report
~~~

Stack traces should be bounded and stripped of sensitive information. For integration errors, the root cause can be attached without putting tokens, credentials, or personal data into the message.

### 13.2. Error Handling in the DSL

The DSL can provide `try`/`catch` constructs or result types so authors can handle predictable errors. However, programs should not be allowed to catch and hide all system errors. Security errors, runtime configuration errors, or limit violations may need to halt execution immediately.

## 14. Determinism and Side Effects

An interpreter may run the same program multiple times. For predictable results, it must specify how time, random numbers, external data, and side effects are handled.

### 14.1. Deterministic Execution

Deterministic execution means the same program and the same inputs under the contract will produce the same observable results.

This is easier to achieve if:

- Pure DSL functions do not mutate state.
- Clock and random generators are passed in as explicit dependencies.
- Collection iteration order is deterministic.
- Arithmetic and rounding rules are stable.
- External data is snapshotted or versioned.

Not every DSL needs to be completely deterministic. Workflows with side effects often need to call external services. However, side effects should be declared or controlled via capabilities rather than arising implicitly from arbitrary expressions.

### 14.2. Side Effects and Transactions

An action may update an order, send an email, or create an approval request. If the program fails partway through, the system must decide which changes are retained.

Options include:

- Executing inside a transaction if all operations reside in a system that supports transactions.
- Producing an execution plan first, after which the host application decides whether to commit.
- Using an outbox or workflow state to handle distributed side effects.
- Designing idempotent actions so retries are safe.

An interpreter cannot automatically create a distributed transaction merely by wrapping function calls in a block. The transaction contract must be coordinated by the runtime and integrated systems.

## 15. Security When Interpreting a DSL

If users can submit DSL programs for execution, the interpreter must treat the source code as untrusted input. Running inside the host application process creates risk if the DSL is allowed to arbitrarily access classes, files, networks, or reflection.

A secure interpreter should:

1. Export only approved functions and types.
2. Prevent the DSL from arbitrarily calling host-language APIs or reflection.
3. Enforce capabilities for files, networks, databases, and other resources.
4. Limit steps, time, memory, call depth, and data sizes.
5. Validate inputs and outputs at the binding boundary.
6. Isolate tenants and execution contexts.
7. Record audit events for sensitive actions.
8. Provide a mechanism to stop or cancel an execution.

### 15.1. Resource Limits

An infinite loop can consume CPU:

~~~text
while true {
    doWork();
}
~~~

The runtime can use an instruction budget, deadline, or cancellation token to stop the program. Limits must be checked frequently inside loops and function calls.

### 15.2. Isolation

If an untrusted DSL program can run arbitrary host code, limits inside the interpreter are no longer enough. When running extensions or arbitrary code is needed, use process/container isolation and appropriate operating system policies.

A DSL that only exposes expressions and allowlisted built-in functions is much easier to control than one that allows access to the entire host-language runtime.

## 16. Performance and Optimization

Interpretation performance depends on AST size, execution frequency, variable lookup cost, function calls, and interactions with external systems.

Some common optimizations:

- **Parse cache:** stores ASTs by source hash and grammar version.
- **Compiled-plan cache:** stores bytecode or execution plans by program and compatible configuration.
- **Constant folding:** precomputes expressions containing only constants.
- **Inlining or specialization:** optimizes frequently used calls or types.
- **Symbol indexing:** uses symbol IDs instead of string name lookups on every evaluation.
- **Reusing runtime structures:** reuses immutable structures across runs.

For example:

~~~text
let minimum = 100 * 10;
when order.total > minimum {
    approve();
}
~~~

If `100` and `10` are constants, the compiler or interpreter can precompute `minimum` as `1000`. Optimizations must preserve semantics, including numeric types, overflow, and rounding rules.

Do not cache the result of an expression that depends on mutable data or state without a precise cache key and invalidation policy. Caching the AST is generally safer than caching runtime results.

## 17. Debugging, Tracing, and Execution Observability

The interpreter should provide information to understand how a program ran:

- Breakpoints at rules or statements.
- Step into, step over, and step out if supported by the runtime.
- Inspecting variable values in the current scope.
- Viewing the call stack.
- Tracing evaluated rules and condition outcomes.
- Measuring execution time for each step.
- Correlating execution with a request or workflow.

Example trace:

~~~text
Execution: exec-42
Rule: large-order
Condition: order.total > 10000000
Result: true
Action: requireManualReview(order.id)
Status: completed
~~~

Traces help operators understand why a rule fired. Detail levels must be controlled to avoid logging excessive data, slowing down the runtime, or exposing sensitive information.

## 18. Packaging and Deploying an Interpreter

An interpreter can be deployed under several models:

### 18.1. Embedded Interpreter

The interpreter runs inside the host application as a library. The application provides data and built-in functions via APIs.

Suitable when:

- The DSL needs access to application data.
- The number of executed programs is controlled.
- Low latency and direct integration are needed.

The main risk is that DSL code runs in the same process as the application, so APIs and resources must be restricted.

### 18.2. Interpreter Service

The interpreter runs as a separate service. Applications send the program or program identifier along with input data over an API.

Advantages:

- Can scale and manage the runtime independently.
- Easy to isolate processes.
- Can enforce quotas, authentication, and auditing at the service boundary.

Trade-offs:

- Increases network latency.
- Requires API and data schema versioning.
- Must handle timeouts, retries, and service errors.

### 18.3. Offline Validation and Runtime Execution

Another model is validating programs before publishing, after which the runtime executes only verified artifacts. This helps catch errors early and reduces parse overhead at runtime.

Artifacts must be tied to compatible DSL versions, schemas, function registries, and runtimes. If these components change, the system must revalidate or recompile the artifact.

## 19. Testing an Interpreter

An interpreter should be tested across layers and by observable behavior.

### 19.1. Unit Tests for Expressions

Test literals, operators, comparisons, property access, function calls, and short-circuiting. Each test verifies the expected runtime value and type.

### 19.2. Statement and Control-Flow Tests

Test `if`/`else`, loops, `return`, `break`, `continue`, and nested blocks.

### 19.3. Scope and Closure Tests

Test lexical scope, shadowing, captured variables, and environment lifetimes.

### 19.4. Binding Integration Tests

Verify that host functions receive the correct arguments, types are converted properly, errors are mapped accurately, and capabilities are enforced.

### 19.5. Limit and Cancellation Tests

Run programs with infinite loops, deep recursion, or large data allocations to verify that budgets, deadlines, and cancellation work.

### 19.6. Determinism and Regression Tests

For programs without side effects or volatile dependencies, run multiple times with the same inputs and verify identical results. Save representative DSL programs as regression tests when modifying the interpreter.

## 20. Execution Flow of a DSL Program

A practical flow can be described as follows:

1. **Receive program.** Identify source, DSL version, and provenance.
2. **Parse.** Build the AST and report lexical or syntax errors if any.
3. **Validate.** Check names, types, structure, and static constraints.
4. **Resolve dependencies.** Link modules, functions, types, and library versions.
5. **Authorize.** Verify that the program is allowed to use the required capabilities.
6. **Prepare runtime context.** Provide inputs, variables, clock, configuration, and budget.
7. **Execute.** Traverse the AST or run bytecode, recording traces and side effects.
8. **Handle result.** Return the result, diagnostics, or execution status.
9. **Audit and cleanup.** Record required actions and release resources.

For programs executed repeatedly, parsing/validation can be separated from execution and immutable artifacts can be cached. However, each run still needs its own context, permissions, and input data.

## 21. Common Design Mistakes

### Executing Directly from Source Strings

If every execution searches strings and immediately runs operations, parsing, validation, and execution logic become mixed together. Build an AST or intermediate representation to establish clear boundaries.

### Allowing Arbitrary Access to Host APIs

This allows the DSL to escape its business domain and creates security risks. Use a function registry, capabilities, and allowlists.

### Missing Resource Limits

Infinite loops, deep recursion, or large data allocations can exhaust CPU and memory. Enforce budgets, deadlines, and cancellation.

### Undefined Evaluation Order

Expressions with side effects can yield different results if order is unclear. Specify operand, argument, and short-circuit order.

### Not Mapping Errors Back to Source Code

Errors in AST or bytecode are hard to fix without knowing the original DSL location. Preserve source spans and source maps throughout the pipeline.

### Caching at the Wrong Scope

Caching results that depend on user, tenant, or changing data can return stale results or leak data across users. Separate parse-artifact caching from execution-result caching.

### Unmanaged Side Effects

If an action updates a system and the run then fails, state can become inconsistent. Define transactions, idempotency, and retry policies at the integration boundary.

### Mixing Program Errors with Infrastructure Errors

A type error or missing function is different from an external service timeout. Classifying errors helps handle retries and notify users properly.

## 22. Conclusion

DSL interpretation is the process of analyzing a specialized program and executing its meaning at runtime. An interpreter can traverse the AST directly, run bytecode on a virtual machine, or combine multiple approaches. Whichever architecture is chosen, the system needs a clear value model, variable environments, expression evaluation rules, function-call mechanisms, and error handling.

An interpreter used in production applications must also manage scope, closures, side effects, determinism, resource limits, capabilities, and execution observability. Boundaries between the DSL and the host application should be expressed through bindings or function registries with stable contracts.

When building an interpreter, start from the semantics that need to be supported, choose the simplest architecture that meets requirements, maintain links from runtime back to source locations, and build safety limits directly into the design. That keeps the DSL executing consistently, easy to debug, and controllable when used in large systems.
