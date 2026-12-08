# Transpilation

In **Domain-Specific Language (DSL)** design, a program can be executed by an interpreter, compiled into bytecode, or translated into the code of another language. The process of translating from a source language to another target language at a similar level of expressiveness is commonly called **transpilation** or **source-to-source compilation**.

For example, a rule-describing DSL:

~~~text
rule "bulk-discount" {
    when order.quantity >= 10
    then order.discountRate = 0.15
}
~~~

can be translated into TypeScript code:

~~~typescript
function bulkDiscount(order: Order): void {
    if (order.quantity >= 10) {
        order.discountRate = 0.15;
    }
}
~~~

The target code remains a program that can be read, compiled, or run on another platform. The transpiler is responsible for translating the structure and semantics of the DSL into corresponding constructs in the target language.

Transpilation is especially useful when a DSL needs to leverage the ecosystem of a host language: compiler, runtime, libraries, testing tools, debugger, or deployment platform. However, generating syntactically valid target code is not enough. The transpiler must preserve the meaning of the source program, manage differences between the two type systems and execution models, and provide diagnostics that can be traced back to the DSL source.

## 1. What Is Transpilation?

**Transpilation** is the process of translating a program from a source language into another target language, where the result remains a program or code representation at a relatively high level that can continue to be processed by the target language's toolchain.

A transpiler typically performs:

1. Reading the DSL source.
2. Parsing and building the AST.
3. Semantic analysis: name resolution, type checking, and constraint checking.
4. Converting the AST or semantic model into an appropriate intermediate model.
5. Mapping DSL constructs to target language constructs.
6. Generating the target source code.
7. Writing source maps, metadata, or debug information if needed.
8. Optionally invoking the target language compiler to validate or produce the final artifact.

Example flow:

~~~mermaid
flowchart TD
    A[DSL source] --> B[Lexer and parser]
    B --> C[Source AST]
    C --> D[Semantic analysis]
    D --> E[Typed semantic model]
    E --> F[Target IR]
    F --> G[Code generator]
    G --> H[Target source]
    H --> I[Target compiler or runtime]
~~~

A transpiler does not necessarily translate each source line into one target line. A single DSL declaration may be expanded into multiple functions, classes, library calls, or state-management code snippets in the target language.

## 2. Distinguishing Transpiler, Compiler, and Interpreter

These terms overlap somewhat, but they describe different processing approaches:

- **Compiler** translates a program into another representation for further processing or execution. The target may be machine code, bytecode, IR, or the source of another language.
- **Transpiler** is a compiler whose target is another language or source code form, usually at an equivalent level of abstraction.
- **Interpreter** reads the source or AST and directly executes the program according to the semantics of the source language, without necessarily producing target source.

Examples:

| Processing approach | Input | Output |
|---|---|---|
| Interpreter | DSL source or AST | Execution result |
| Transpiler | DSL source | Target language source |
| Native compiler | DSL source or IR | Machine code or executable |
| Bytecode compiler | DSL source or IR | Bytecode |

A system can combine these approaches. A transpiler generates TypeScript, then the TypeScript compiler produces JavaScript; the JavaScript runtime finally executes the code. In that case, transpilation is one step in a larger compilation pipeline.

## 3. Why Translate a DSL to Another Language?

### 3.1. Leveraging Existing Ecosystems

Instead of building an entire runtime, library set, debugger, and deployment stack from scratch, a DSL can translate into a language with a mature toolchain.

For example, a UI DSL can transpile to TypeScript/JavaScript to run in the browser; a query DSL can generate SQL; a workflow DSL can generate configuration or code calling an orchestration platform's API.

### 3.2. Deploying Across Multiple Platforms

With appropriate backends, the same DSL can generate code for multiple targets:

- TypeScript/JavaScript for browsers or Node.js.
- Java or Kotlin for the JVM.
- C# for .NET.
- Python for data analysis environments.
- SQL for database management systems.
- C or Rust for native or embedded environments.

Not every DSL can support every target. Each backend needs to fully implement the semantics and capabilities required by the source program.

### 3.3. Integrating with the Host Application

A rule DSL can be translated into a class or function in the host language. The application can call that code just like a normal module, pass domain objects, and receive results.

### 3.4. Performance and Optimization Potential

Target code can be optimized, inlined, type-analyzed, or ahead-of-time compiled by the platform compiler. However, transpilation does not automatically make a program faster. Output quality depends on the mapping strategy, runtime helper overhead, and optimization capabilities of the target toolchain.

### 3.5. Reducing the Cost of Building a Custom Runtime

If the target language already provides suitable memory management, exceptions, schedulers, or standard libraries, the transpiler can reuse them. Semantic differences still need to be handled through code generation or runtime support.

## 4. Overall Architecture of a Transpiler

A typical architecture has the following components:

~~~mermaid
flowchart TD
    A[DSL files] --> B[Lexer]
    B --> C[Parser]
    C --> D[AST]
    D --> E[Name and type analysis]
    E --> F[Semantic model]
    F --> G[Lowering]
    G --> H[Target-independent IR]
    H --> I[Target-specific backend]
    I --> J[Code emitter]
    J --> K[Generated source]
    K --> L[Target toolchain]
    L --> M[Executable or deployable artifact]
    F --> N[Diagnostics and source mapping]
    J --> N
~~~

Each component has distinct responsibilities:

- The frontend understands DSL syntax and semantics.
- The semantic model records resolved meaning.
- Lowering converts high-level constructs into simpler operations.
- The IR represents the program in a way suitable for multiple backends.
- The backend maps the IR to a specific target.
- The emitter produces validly formatted source code.
- Source mapping links the target output back to the original source location.

For small DSLs, the frontend may generate target code directly from the AST. When a DSL is large or has multiple targets, a separate semantic model and IR help decouple source syntax from individual backends.

## 5. Frontend: Analyzing the DSL Source

The frontend performs steps similar to a conventional compiler.

### 5.1. Lexical Analysis

The lexer converts a character stream into tokens, such as identifiers, keywords, literals, operators, and delimiters.

For example:

~~~text
discount = price * 0.1
~~~

may produce the token sequence:

~~~text
IDENTIFIER(discount)
EQUAL
IDENTIFIER(price)
STAR
NUMBER(0.1)
~~~

Each token should retain its source span or line/column position so diagnostics and source maps can point back to the original source.

### 5.2. Parsing and AST

The parser validates structure against the grammar and builds an AST. For example:

~~~text
Assign(
    Name("discount"),
    Multiply(
        Name("price"),
        Number(0.1)
    )
)
~~~

The AST drops syntactic details unnecessary for translation, but must retain sufficient metadata to reproduce errors and source locations. If a formatter or refactoring tool needs to preserve comments and parentheses, a Concrete Syntax Tree (CST) or trivia can also be maintained.

### 5.3. Semantic Analysis

The frontend needs to resolve names, check types, resolve overloads, and validate DSL constraints before generating code.

For example, if `price` has type `Money` and `0.1` is `Decimal`, the frontend needs to know whether that multiplication is valid and what the result type is. If the DSL specifies that `Money` carries a currency unit, the multiplication may require a dedicated rule rather than emitting a direct arithmetic multiplication.

The backend should not guess the meaning of unresolved names or ill-typed expressions. It should receive a complete semantic model or clearly marked error nodes to support IDE mode.

## 6. Mapping Semantics to the Target Language

This is the core of transpilation. Each DSL construct must be mapped to one or more target constructs such that observable behavior is preserved.

Examples:

| DSL construct | Possible target construct |
|---|---|
| Variable and constant | Variable or constant |
| Function | Function or method |
| Record/schema | Type, interface, or class |
| Conditional | `if/else` or conditional expression |
| Loop | Loop or iterator |
| Rule | Predicate combined with action |
| Workflow step | Function/task with dependency metadata |
| Optional type | Nullable type, `Option`, or wrapper |
| Pattern matching | `switch`, `match`, or chain of checks |

Not every mapping is one-to-one. A single DSL construct may require multiple target nodes to emulate its behavior. For example, a workflow step with retry and timeout might be generated as a function wrapper, a policy object, and a scheduler call.

### 6.1. Semantic Preservation

Let \(P\) be the source program and \(T(P)\) be the transpiled program. The goal is:

\[
\llbracket P \rrbracket_{DSL}
\approx
\llbracket T(P) \rrbracket_{Target}
\]

The symbol \(\approx\) denotes that the two programs are equivalent with respect to the observable behaviors specified by the DSL. The two sides do not need to share the same internal structure or memory management strategy.

Behaviors to consider may include:

- Return values.
- State mutations.
- Evaluation order.
- Exceptions and domain errors.
- I/O and side effects.
- Timing or scheduling if specified by the DSL.
- Access permissions and capability limits.

A translation is valid only if it preserves the behaviors belonging to the DSL contract.

## 7. Designing the Target Language

Before writing a backend, one must choose the target and define the scope of supported features.

### 7.1. Choosing a Target Based on Usage Environment

Factors:

- Existing deployment platform.
- Host language the application integrates with.
- Required runtime and libraries.
- Performance, startup time, and memory footprint.
- Debugging and observability capabilities.
- Level of type safety.
- Distribution and update capabilities.

### 7.2. Targets Can Be Specialized Languages or Formats

Transpilation is not limited to general-purpose programming languages. Examples:

- Query DSL to SQL.
- Build DSL to build tool configuration.
- UI DSL to HTML/CSS/JavaScript.
- Workflow DSL to scheduler configuration.
- Infrastructure DSL to deployment manifests.

For declarative targets like SQL or YAML, the backend must preserve the DSL's semantics in the target query or configuration model. Generating syntactically valid text still does not guarantee identical behavior across all engines.

### 7.3. Single or Multiple Backends

If there is only one stable target, a backend directly from the semantic model may suffice. If there are multiple targets, a target-independent IR should be used to avoid duplicating the frontend and semantic analysis.

## 8. Intermediate Representation (IR)

An **Intermediate Representation** is an intermediate model representing the program after syntax and part or all of the semantics have been understood. IR decouples the frontend from the backend.

DSL example:

~~~text
let total = subtotal + tax
if total > limit {
    approve()
}
~~~

A simple IR:

~~~text
Declare total
    Add
        Load subtotal
        Load tax

BranchGreaterThan total, limit
    Then:
        Call approve
~~~

IR can be designed as:

- **High-level IR:** retains DSL concepts such as rule, workflow, and schema.
- **Lower-level IR:** represents simple operations like load, store, branch, and call.
- **SSA form:** each variable is assigned once, aiding analysis and optimization.
- **Graph IR:** suited for dependencies, dataflow, or workflows.
- **Target-oriented IR:** close to the capabilities of a specific platform.

### 8.1. When Is IR Needed?

IR is useful when:

- There are multiple backends.
- Target-independent optimizations are needed.
- The DSL has high-level constructs requiring multi-step lowering.
- Dependency or control-flow analysis is needed.
- You want to test the frontend and backend separately.

For a small DSL, an overly complex IR can add unnecessary overhead. Choose an abstraction level sufficient to express semantics and serve the intended targets.

## 9. Lowering: Converting High-Level Constructs into Simpler Operations

**Lowering** is the process of converting an abstract or high-level construct into a simpler representation. It typically takes place between the semantic model and target code generation.

Suppose a DSL has the construct:

~~~text
retry 3 times {
    call service()
}
~~~

If the target lacks a corresponding retry construct, lowering can generate a loop and error handling:

~~~typescript
let attempt = 0;
while (attempt < 3) {
    try {
        service();
        break;
    } catch (error) {
        attempt += 1;
        if (attempt >= 3) throw error;
    }
}
~~~

This is only one way to emulate it. One must determine precisely how the DSL counts attempts, which errors are retried, wait durations, and cancellation behavior. If the DSL has a complex retry policy, lowering can emit a call to a runtime library helper instead of duplicating all the retry logic for every node.

Lowering allows the backend to focus on a smaller set of constructs, but each lowering step must preserve semantics.

## 10. Code Generation

The code generator converts the IR or semantic model into target source code.

Responsibilities:

- Selecting valid target syntax.
- Generating variable, function, and module names.
- Emitting literals and expressions.
- Emitting control-flow structures.
- Inserting runtime helpers when needed.
- Managing imports and dependencies.
- Preserving mappings from target nodes to source spans.
- Formatting stable, readable output.

### 10.1. Generating Expressions

DSL:

~~~text
total = base + quantity * price
~~~

TypeScript:

~~~typescript
total = base + quantity * price;
~~~

If the precedence of the two languages matches, the structure can be kept with the corresponding expression. If they differ, the emitter must insert parentheses to preserve the AST.

### 10.2. Generating Statements

DSL:

~~~text
if eligible {
    approve(order)
} else {
    reject(order)
}
~~~

Target:

~~~typescript
if (eligible) {
    approve(order);
} else {
    reject(order);
}
~~~

### 10.3. Generating Names

A name in the DSL may be invalid or collide with a keyword in the target. For example, a DSL might allow `class` as a field name, whereas TypeScript treats `class` as a keyword in many contexts.

The backend needs a stable name mangling or escaping rule. At the same time, it must maintain a mapping table between DSL names and target names so diagnostics and debuggers display the source names.

## 11. Preserving Precedence and Associativity When Generating Expressions

A common transpiler bug is emitting expression strings without preserving AST structure.

DSL example:

~~~text
a * (b + c)
~~~

If the emitter drops parentheses and generates:

~~~typescript
a * b + c
~~~

the target interprets it as `(a * b) + c`, which differs from the source. The emitter must know the precedence of each node and add parentheses whenever a subexpression has lower precedence than its parent context.

An expression-printing algorithm can accept `parentPrecedence`:

~~~text
emitExpression(node, parentPrecedence):
    ownPrecedence = precedenceOf(node)
    text = emitNode(node)

    if ownPrecedence < parentPrecedence:
        return "(" + text + ")"

    return text
~~~

In practice, associativity, left/right position, and non-associative operators must also be considered. Comparing a single precedence number may not suffice for every case.

## 12. Type System Differences Between Source and Target

Two languages can have vastly different type systems. The transpiler must map source types to target types or create wrappers to emulate behavior.

Examples:

| DSL type | Possible target type |
|---|---|
| Integer | `number`, `bigint`, `int`, or `long` |
| Exact Decimal | decimal library or target's decimal type |
| Boolean | `boolean` |
| String | `string` |
| `Optional<T>` | `T?`, `Option<T>`, or wrapper |
| `List<T>` | `Array<T>`, `List<T>`, or corresponding collection |
| Record | `interface`, `struct`, or `class` |
| Duration | duration type or number with unit |

### 12.1. Arithmetic and Precision

If the DSL defines an exact `Decimal` but the JavaScript target uses IEEE 754 `number`, emitting direct arithmetic operations can alter results. The backend may need to use a decimal library or runtime helper.

For example:

~~~text
money = price * quantity
~~~

If `Money` has currency-specific rounding rules, the target code must apply those exact rules. One should not assume arithmetic operations in two languages share identical overflow, rounding, and precision behavior.

### 12.2. Nullability and Optionals

A DSL may clearly distinguish `T` and `T?`. The target may have `null` or `undefined` with different semantics. The transpiler must choose an appropriate representation and checks, potentially using an `Option` wrapper or runtime checks.

### 12.3. Domain Types

`CustomerId` and `OrderId` might both be represented by `String` while having distinct meanings. If the DSL uses nominal types, the target should preserve that boundary using branded types, wrappers, or classes rather than erasing everything to plain `string`.

### 12.4. Generics and Variance

If the source and target have different variance rules, the backend must ensure collection read/write operations remain safe. One cannot simply copy generic annotations while ignoring type contracts.

## 13. Control Flow and Evaluation Order Differences

The transpiler must examine how source and target handle conditionals, loops, exceptions, and expressions with side effects.

Example DSL with short-circuiting:

~~~text
isAuthorized and loadRecord()
~~~

If target `&&` also short-circuits in the same order, a direct mapping works. If the target lacks equivalent semantics, an explicit conditional structure must be generated.

Cases to examine:

- Operand evaluation order.
- Short-circuiting of AND/OR.
- Loops and scope of `break`/`continue`.
- Exceptions and `finally`/cleanup.
- `return` inside closures or nested functions.
- `async/await` and cancellation.
- Iterators with side effects.
- Collection traversal order.

For example, if the DSL specifies that a loop iterates over a snapshot of a collection, whereas the target iterator observes newly added elements during traversal, emitting a direct loop can change behavior. The backend must emulate a snapshot or use a corresponding helper.

## 14. Runtime Support and Helper Libraries

Not every DSL construct has a direct equivalent in the target. A **runtime support library** provides helper functions or types to emulate semantics.

DSL example:

~~~text
duration = 5 minutes
money = 10.25 USD
retry policy = exponentialBackoff(maxAttempts = 4)
~~~

The target can use:

~~~typescript
const duration = Runtime.duration(5, "minutes");
const money = Runtime.money("10.25", "USD");
const retryPolicy = Runtime.exponentialBackoff({ maxAttempts: 4 });
~~~

Runtime helpers can provide:

- Specialized data types.
- Comparisons and type conversions.
- Exact arithmetic.
- Date/time and timezones.
- Pattern matching.
- Retry, timeout, and scheduling.
- Serialization.
- Error types.
- Capability bridges.

### 14.1. Contract Between Generated Code and Runtime

Generated code needs to know which helpers exist, along with their signatures and versions. Manifests or package metadata can record runtime dependencies.

If the code generator emits a call to `Runtime.money`, but the runtime package does not export that function or changes its semantics, the program will fail to build or run properly. Therefore, the runtime API is part of the transpilation contract.

### 14.2. When to Emit Inline Code vs. Call a Helper?

Inline code can reduce dependencies and help the target compiler optimize, but it makes output longer and prone to duplicated logic. Helpers centralize semantics and simplify updates, but introduce a dependency and call overhead.

The choice depends on:

- Semantic complexity.
- Frequency of construct usage.
- Performance requirements.
- Debuggability of generated code.
- Versioning policy.

## 15. Modules, Imports, and Dependencies

A DSL may have its own modules, packages, or libraries. The transpiler needs to map them onto the target's module system.

For example:

~~~text
module billing {
    import customer.Customer
    export function invoiceFor(customer: Customer) { ... }
}
~~~

A TypeScript backend may generate:

~~~typescript
import { Customer } from "../customer/Customer";

export function invoiceFor(customer: Customer) {
    // generated implementation
}
~~~

Issues to define:

- Module path and filename rules.
- Default exports/imports.
- Namespaces and aliases.
- Circular dependencies.
- Visibility and access modifiers.
- Package version resolution.
- Runtime helper packaging.

If the target has different module rules from the source, the transpiler must generate module wrappers or barrel files to preserve visibility and public names.

## 16. Generating Code for Multiple Targets

A DSL can have multiple backends:

~~~mermaid
flowchart TD
    A[DSL source] --> B[Frontend]
    B --> C[Semantic model]
    C --> D[Common IR]
    D --> E[TypeScript backend]
    D --> F[Java backend]
    D --> G[SQL backend]
    E --> H[JavaScript toolchain]
    F --> I[JVM toolchain]
    G --> J[Database engine]
~~~

### 16.1. Sharing the Frontend

Backends share the lexer, parser, name resolution, type checking, and semantic model. This ensures all targets start from the same understanding of the source.

### 16.2. Capability-Based Backends

Not every target supports every feature. Capabilities can be defined:

| DSL capability | TypeScript | Java | SQL |
|---|---|---|---|
| Arithmetic expressions | Yes | Yes | Yes, depending on type |
| Workflow scheduling | Needs runtime | Needs runtime | Usually not direct |
| Transaction query | Via client | Via client | Expressible |
| Async task | Yes | Yes | Engine-dependent |
| Object method | Yes | Yes | No direct equivalent |

The backend must report meaningful errors if a program uses a feature unsupported by the target. It must never silently ignore a source construct.

### 16.3. Semantic Compatibility Across Backends

If the same DSL is translated to two targets, both must adhere to the same specification. A shared semantic test suite can run the DSL source on each backend and compare results.

## 17. Source Maps and Tracing Back to the DSL Source

After transpilation, errors may appear in the target file:

~~~text
generated/pricing.ts:48:17
Type 'string' is not assignable to type 'number'.
~~~

The DSL author needs to know where the error originated in the source. A **source map** stores the mapping between locations in the target code and locations in the original source.

A mapping can contain:

- Source file.
- Line and column in the DSL.
- Target file.
- Line and column in generated code.
- Corresponding symbol or node name.
- Metadata for the debugger.

Diagram:

~~~mermaid
flowchart LR
    A[DSL source span] --> B[AST node]
    B --> C[IR node]
    C --> D[Generated target span]
    D --> E[Source map]
    E --> F[Diagnostic shown in DSL editor]
~~~

Source maps are useful for:

- Displaying target compile errors on the DSL line.
- Setting debugger breakpoints in the DSL source.
- Showing original function names and positions in stack traces.
- Mapping coverage reports back to DSL constructs.
- Profiling which source parts consume time.

If a DSL node expands into multiple target snippets, the mapping may be one-to-many. If a target snippet is formed from multiple DSL nodes, the mapping may need to retain multiple source locations or pick a primary location.

## 18. Diagnostics in a Transpiler

Errors can occur at multiple stages:

| Stage | Example |
|---|---|
| Lexer/parser | Invalid token, missing brace |
| Name resolution | Variable or resource does not exist |
| Type checking | Incompatible type assignment |
| Lowering | DSL construct cannot be lowered to IR |
| Backend | Target does not support capability |
| Code emission | Invalid target name or output cannot be generated |
| Target compiler | Generated code has type or syntax errors |

A good diagnostic should:

- State errors in terms of DSL concepts when possible.
- Point to the DSL source location.
- Provide target information when the error originates in the backend.
- Suggest fixes without hiding the root cause.
- Distinguish source errors from target toolchain errors.

For example:

~~~text
pricing.dsl:12:9
The target backend cannot represent exact Decimal arithmetic
without the decimal runtime library.
Enable the decimal runtime feature or choose a compatible backend.
~~~

Instead of only surfacing a TypeScript error on an auto-generated operation, the transpiler can explain the limitation at the DSL level.

## 19. Debugging Generated Code

Generated code can be read directly to assist debugging, though users should not be required to understand every backend detail.

Useful features:

- Readable formatted code emission mode.
- Comments pointing to the corresponding DSL source.
- Stable, traceable target variable names.
- Source maps.
- Debug metadata for functions, blocks, and expressions.
- Option to retain intermediate artifacts.
- Displaying both DSL source and generated code side-by-side in the IDE.

Example comment:

~~~typescript
// Generated from pricing.dsl:12
if (order.quantity >= 10) {
    order.discountRate = 0.15;
}
~~~

Comments assist human readers, but they do not replace source maps because comments can be stripped by formatters, bundlers, or optimizers.

## 20. Output Formatting and Reproducibility

The code generator should produce deterministic output. The same source, compiler version, and configuration should produce identical output in content, or at least equivalent output under the published contract.

Stability is useful for:

- Readable Git diffs.
- Build caches.
- Reproducible builds.
- Inspecting generated code changes.
- Debugging and user support.

Some principles:

- Sort imports and declarations deterministically.
- Use a consistent formatter.
- Omit timestamps or random data from output unless needed.
- Use deterministic auto-generated names.
- Normalize newlines and encoding.
- Record compiler version and target profile in metadata when needed.

The code generator must also handle literal escaping properly. DSL strings containing quotes, newlines, or special characters must be encoded according to target syntax, never concatenated directly into source code in ways that could alter the program.

## 21. Testing a Transpiler

Testing must verify both the structure of generated code and the runtime behavior of the translated program.

### 21.1. Golden Tests

Each sample DSL source has an expected generated output file. Tests run the transpiler and compare output against the golden file.

The advantage is detecting changes in code generation. However, golden tests alone do not prove semantic preservation; a formatting change can cause large diffs even when behavior is unchanged.

### 21.2. Compiling Generated Code

After generating target source, run the target compiler to catch syntax, type, or import errors. This verifies that target code is valid according to the target toolchain.

### 21.3. Differential Testing

If a reference interpreter exists, run the same input on both the interpreter and the transpiled program and compare results:

~~~text
source = loadDsl("pricing.dsl")
input = sampleOrder()

expected = referenceInterpreter.execute(source, input)
actual = compiledTarget.execute(input)

assertEquivalent(expected, actual)
~~~

Comparison must consider results, errors, and observable side effects per the DSL contract.

### 21.4. Property-Based Testing

Generate many valid DSL programs, transpile them, and check general properties. For example, translating source to target and executing must not lose the value of a pure expression.

### 21.5. Testing Source Maps

Inject intentional errors into the target and verify positions map back to the exact DSL line and column. Test cases where one source node produces multiple target nodes as well.

### 21.6. Multi-Backend Testing

Run the same semantic test suite across all supported backends. If results differ, determine whether it is a transpiler bug, a documented target limitation, or undefined DSL behavior.

## 22. Performance and Optimization

A transpiler can optimize at the IR level or rely on the target compiler.

Common techniques:

- Constant folding: precomputing constant expressions.
- Dead code elimination: removing code that cannot affect results.
- Common subexpression elimination: reusing repeated expressions when safe.
- Inlining: replacing a call with the function body under suitable conditions.
- Simplification: simplifying expressions and conditional branches.
- Lowering: converting high-level constructs into target operations.

Every optimization must preserve semantics. For example, do not eliminate a function call merely because its return value is unused if the function has side effects or can throw an exception.

### 22.1. Optimize in the Transpiler or Target Compiler?

The transpiler should perform optimizations based on DSL-specific semantics or needed for target representation. The target compiler should be leveraged for platform-dependent optimizations.

Avoid reimplementing every optimization that the target compiler already handles well. However, the target compiler does not know DSL domain invariants unless the transpiler conveys them through suitable structures.

## 23. Security When Generating and Running Target Code

Generated code is often compiled or executed as target-language code. Therefore, data from the DSL must be treated as untrusted input.

### 23.1. Avoid Direct Source Concatenation

Do not generate code by concatenating strings from user data:

~~~text
generated = "query = '" + userInput + "'"
~~~

If `userInput` contains quotes or target syntax, it can alter code structure. Use an AST builder, serializer, or proper escaping according to the target grammar.

### 23.2. SQL Injection

If the DSL generates SQL, runtime data must be passed via parameter binding. Never concatenate input values directly into SQL strings.

### 23.3. Capabilities and Permissions

Do not generate calls that grant the DSL access to arbitrary host APIs. The backend should only expose permitted capabilities, and the runtime must enforce corresponding permissions.

### 23.4. Securing Target Artifacts

If generated code is built or executed in an automated pipeline, control artifact sources, dependencies, compiler flags, and build process permissions.

## 24. Versioning and Compatibility

A transpiler has multiple components that can evolve independently:

- DSL language version.
- Compiler/transpiler version.
- IR schema version.
- Target language version.
- Runtime helper version.
- Target library or framework version.
- Source map/debug metadata version.

A backend change may alter generated code while preserving semantics; a frontend or language specification change may cause the same source to be interpreted differently.

### 24.1. Target Profile

The backend should define a target profile, such as:

~~~text
target:
    language: TypeScript
    languageVersion: 5.x
    moduleSystem: ESModules
    runtime: Node
    runtimeVersion: 22
~~~

The profile tells the code generator which syntax, libraries, and platform capabilities are allowed.

### 24.2. Breaking Changes

If DSL semantics change, consider bumping the language version or providing a migration. If only target formatting changes, the language version may not need to change, though the compiler version should still be recorded for reproducible builds.

If a runtime helper changes its signature, previously generated code may fail to build. Maintain API compatibility across supported ranges or publish artifacts with explicit dependency versions.

## 25. End-to-End Example: Transpiling a Rule DSL to TypeScript

Consider the DSL:

~~~text
rule "free-shipping" {
    when order.total >= 500000 and order.isPaid
    then order.shippingFee = 0
}
~~~

### 25.1. Conceptual AST

~~~text
Rule
    name: "free-shipping"
    condition:
        And
            GreaterThanOrEqual(
                Member(Name(order), "total"),
                Number(500000)
            )
            Member(Name(order), "isPaid")
    action:
        Assign(
            Member(Name(order), "shippingFee"),
            Number(0)
        )
~~~

### 25.2. Semantic Model

The frontend confirms:

- `order` is an input of type `Order`.
- `total` is `Money` or a numeric type with appropriate comparison rules.
- `isPaid` is `Boolean`.
- `shippingFee` has a type compatible with the value `0`.
- `AND` short-circuits according to DSL semantics.

### 25.3. Generated TypeScript

~~~typescript
export function freeShipping(order: Order): void {
    const eligible =
        order.total >= Money.fromMinorUnits(500000) &&
        order.isPaid;

    if (eligible) {
        order.shippingFee = Money.zero(order.currency);
    }
}
~~~

This snippet illustrates how the backend can invoke `Money` helpers to preserve currency semantics. The actual representation depends on the type system and target runtime.

### 25.4. Source Mapping

The `freeShipping` function can be mapped back to the `free-shipping` rule declaration. The condition maps to the `when` line, and the assignment maps to the `then` line. If the TypeScript compiler reports an error on the `Money` expression, the transpiler can display the error at the corresponding DSL node.

## 26. Choosing a Transpiler Architecture

| Architecture | Pros | Cons |
|---|---|---|
| AST directly to target | Simple, few layers | Backend tightly coupled to frontend |
| Semantic model to target | Translates using resolved info | Requires a clear semantic model |
| AST via common IR | Easy multi-backend support and optimization | Adds IR design overhead |
| DSL to intermediate DSL | Can reuse another compiler | Depends on intermediate semantics and toolchain |
| Code generation via runtime helpers | Centralizes domain logic | Requires managing runtime API/versions |

For a small DSL with a single target, AST-to-target may be appropriate. For a DSL with multiple targets, multiple optimizations, or rich semantics, a semantic model and IR generally provide cleaner, more maintainable boundaries.

## 27. Common Design Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Generating only syntactically valid code | Behavior may diverge from DSL | Define and test semantic preservation |
| Translating directly via string concatenation | Prone to escaping bugs and injection | Use AST/IR and structured emitters |
| Ignoring numeric type differences | Wrong precision, rounding, or overflow | Use proper type mapping and runtime helpers |
| Dropping parentheses when printing expressions | Alters precedence and results | Emit based on AST and target precedence |
| Ignoring evaluation order | Side effects happen out of order | Emulate the DSL's evaluation order |
| Emitting calls to unversioned helpers | Old artifacts may fail to build | Record dependencies and manage runtime APIs |
| Lacking source maps | Hard to debug target errors from DSL | Preserve source span mappings throughout pipeline |
| Assuming all targets support all features | Some semantics get dropped | Declare capabilities and reject incompatible targets |
| Using target compiler as sole validator | Errors reported in target concepts | Run semantic analysis in DSL frontend |
| Not testing behavior after translation | Golden output looks right but fails semantically | Run differential and integration testing |
| Backend changes break reproducibility | Unstable Git diffs and build caches | Standardize emitter and version metadata |
| Emitting overly broad host calls | Expanded privileges and security risks | Enforce capability boundaries and target policies |

## 28. Process for Implementing a Transpiler

Implementation can follow these steps:

1. **Specify DSL semantics:** define types, evaluation order, errors, side effects, and domain constructs.
2. **Choose targets:** determine supported languages, versions, runtimes, and platforms.
3. **Build the frontend:** lexer, parser, AST, name resolution, and type checking.
4. **Build the semantic model:** store bindings, types, source spans, and domain info.
5. **Design IR or lowering:** decide which constructs need lowering prior to code generation.
6. **Create a mapping table:** document how each DSL node is represented in the target.
7. **Build runtime support if needed:** define helpers, APIs, and versions.
8. **Write the backend and emitter:** generate valid, deterministic code with source mappings.
9. **Integrate target toolchain:** compile or validate generated code.
10. **Test semantics:** compare reference interpreter against translated output.
11. **Test diagnostics and source maps:** ensure errors trace back to the right source.
12. **Manage versioning and distribution:** record compiler, target profile, runtime dependencies, and migration process.

Each DSL construct should have a source example, expected semantic model, target output, and expected execution behavior. This establishes a solid foundation for implementing backends and verifying future changes.

## 29. Criteria for a Good Transpiler

A good transpiler produces valid target programs, preserves DSL semantics, explains errors in the user's language, and explicitly manages dependencies on the target runtime. It also requires deterministic output, testability, and traceability back to the original source.

Key questions:

- Can the target represent all required DSL constructs?
- How are differences in type systems and execution models handled?
- How are high-level constructs lowered?
- Is a shared IR needed for multiple backends?
- Which runtime helpers are required and how are versions managed?
- Are precedence, evaluation order, and side effects preserved?
- How do source maps link generated code back to the DSL source?
- Which toolchain validates the generated code?
- Are there tests comparing semantics between an interpreter and the backends?
- Can artifacts be rebuilt and deployed on the published target profile?

Transpilation enables a DSL to leverage existing languages and platforms by translating source into a target code form that can be further compiled or executed. When the frontend accurately understands semantics, IR and lowering preserve necessary structures, the backend properly handles target differences, and source mapping and versioning are well-managed, the transpiler becomes a reliable component of the DSL ecosystem.
