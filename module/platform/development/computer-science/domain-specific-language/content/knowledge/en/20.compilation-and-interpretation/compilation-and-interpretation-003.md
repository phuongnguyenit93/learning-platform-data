# Processing Pipeline

## What Is a Processing Pipeline in a DSL?

A domain-specific language (DSL) typically starts as text written by a user, yet the system cannot execute that character string directly as a fully understood program. The system must go through multiple steps to recognize tokens, analyze structure, verify meaning, transform representations, and ultimately execute or generate appropriate output.

This organized sequence of steps is called a **processing pipeline**. In the context of compilation and interpretation, a pipeline describes how a DSL program moves from source code to execution results, target code, configuration, queries, or another form of artifact.

A typical pipeline may consist of:

1. Receiving source code and compilation configuration.
2. Preprocessing or loading dependent resources.
3. Lexical analysis (lexing).
4. Syntactic analysis (parsing).
5. Building an AST or CST.
6. Semantic analysis and name resolution.
7. Type checking and domain constraint validation.
8. Lowering to an intermediate representation (IR).
9. Analysis and optimization.
10. Generating target code or preparing a representation for an interpreter.
11. Linking required libraries and resources.
12. Executing, evaluating, or deploying the result.
13. Collecting diagnostics, metadata, and trace information.

Not every DSL needs all of these stages. A small configuration DSL may only need parsing, validation, and creating configuration objects. A query DSL may parse into a query plan and send it to a database engine. A business DSL may compile into bytecode or invoke runtime services. The pipeline should reflect the actual purpose of the language.

What matters is that each stage has clear inputs, outputs, and responsibilities. As a result, errors can be localized to the right layer, components can be tested independently, and the system can modify one step without rewriting the entire frontend or backend.

## Overall Picture of the Pipeline

Conceptual diagram:

~~~text
       DSL source files
              |
              v
     Source manager / loader
              |
              v
       Preprocessing
              |
              v
            Lexer
              |
              v
            Parser
              |
              v
         AST / CST
              |
              v
      Semantic analysis
       /      |       \
      v       v        v
   Resolve  Type    Domain rules
    names  checking  validation
       \      |       /
              v
        Typed AST / HIR
              |
              v
     Intermediate Representation
              |
              v
       Optimization passes
              |
              v
       Lowered IR / Plan
              |
              v
      Backend / Code generation
              |
              v
     Artifact / Executable / Plan
              |
              v
       Runtime / Deployment
              |
              v
        Result and diagnostics
~~~

The diagram above illustrates a multi-tier compilation pipeline. For an interpreter, some steps after semantic analysis may be replaced by an evaluator reading the AST or IR. For a configuration DSL, the backend may be a serializer producing JSON, YAML, or an object graph. For a query DSL, the output may be a query plan rather than a standalone executable.

A useful perspective is dividing the pipeline into three regions:

- **Frontend:** understands the DSL text and determines whether the program has valid structure, names, and types.
- **Middle-end:** converts the program into an intermediate form, analyzes dependencies, and optimizes according to platform-independent rules.
- **Backend and runtime:** transforms the processed representation into concrete output or executes it in the target environment.

This boundary decouples the language's syntax from how programs are executed. A DSL can keep the same frontend and middle-end while having multiple backends for JavaScript, JVM bytecode, SQL, or a custom engine.

## Pipeline Inputs: Source, Project, and Context

A pipeline does not always receive a single string. A DSL program may consist of multiple files, modules, libraries, compilation parameters, environment configuration, and language version.

The source manager or project loader is responsible for gathering these inputs and creating a consistent context for subsequent stages.

Common input types:

- One or more DSL files.
- Module and namespace names.
- Imported or included files.
- Grammar version or language level.
- Available type libraries and declarations.
- Compiler or interpreter configuration.
- Feature flags and compatibility options.
- Permitted environment variables.
- Domain schema, catalog, or metadata resources.
- Source location and encoding information.

### Source Manager

The source manager manages source contents and identifiers for each document. It can provide APIs to read text spans, map offsets to line/column numbers, and retrieve filenames in diagnostics.

Example model:

~~~text
SourceFile
  id
  uri
  text
  encoding
  version
  lineIndex
~~~

When the parser creates an AST node, the node can keep a source span referencing `SourceFile`. Consequently, the semantic analyzer can report errors at the original location and the IDE can highlight the exact code snippet.

### Loading Modules and Imports

If the DSL supports modules, the pipeline must locate and load dependent modules. This may occur before full parsing, or be orchestrated after the parser identifies `import` declarations.

For example:

~~~text
MODULE checkout
IMPORT common.pricing
IMPORT common.customer

RULE "VIP discount"
WHEN customer.isVip
THEN pricing.applyDiscount(order)
~~~

The pipeline must locate `common.pricing` and `common.customer`, verify they exist, read the right versions, and bring declarations into the name resolution environment.

Module dependencies can form a graph. If an import cycle exists, the system must specify whether it is allowed or rejected, and if allowed, how incomplete declarations are handled. File loading order must not accidentally dictate resolution results.

### Configuration and Reproducibility

The same source can yield different results if the compiler uses different grammar versions, libraries, schemas, or configurations. A reproducible pipeline must record the inputs that affect the output.

A compilation context may contain:

~~~text
CompilationContext
  languageVersion
  compilerVersion
  targetPlatform
  modulePath
  dependencyVersions
  featureFlags
  unitCatalogVersion
  schemaVersion
  buildOptions
~~~

This information supports caching, debugging, auditing, and reproducing bugs. If compilation output is deployed across multiple environments, build-time configuration must be distinguished from runtime configuration.

## Preprocessing

Some DSLs have a preprocessing stage before the lexer or parser. A preprocessor can handle includes, macros, directives, conditional compilation, variable substitution, or synthetic source generation.

For example:

~~~text
INCLUDE "common/types.dsl"

IF_FEATURE "shipping"
  INCLUDE "shipping/rules.dsl"
END_FEATURE
~~~

Preprocessing can aid definition reuse, but it also complicates source mapping and diagnostics. When an error appears in text after macro expansion, the user needs to know where the error originated in the original file.

A good preprocessor should:

- Clearly define directive syntax.
- Restrict allowed include paths.
- Detect include cycles.
- Control macro expansion and recursion limits.
- Maintain mapping from expanded text back to original sources.
- Record feature configurations used.
- Return diagnostics with source locations.
- Avoid executing arbitrary content during preprocessing.

Not every DSL needs a preprocessor. If imports and macros can be handled at the module or AST layer, the pipeline can remain simpler. Choose mechanisms based on reuse needs and traceability.

## Lexical Analysis (Lexing)

The lexer reads source characters and produces a token stream. Tokens represent keywords, identifiers, literals, operators, delimiters, or special symbols.

Example source:

~~~text
RULE "VIP"
WHEN order.total >= 1000
THEN discount.rate = 10
~~~

Illustrative token stream:

~~~text
RULE_KEYWORD
STRING_LITERAL("VIP")
NEWLINE
WHEN_KEYWORD
IDENTIFIER("order")
DOT
IDENTIFIER("total")
GREATER_EQUAL
INTEGER_LITERAL(1000)
NEWLINE
THEN_KEYWORD
IDENTIFIER("discount")
DOT
IDENTIFIER("rate")
ASSIGN
INTEGER_LITERAL(10)
EOF
~~~

The lexer is responsible for recognizing tokens according to lexical grammar, longest match, handling whitespace/comments, and preserving source spans. It should not decide business constraints such as whether a variable name exists or whether an expression has valid types.

### Lexer Output

A token typically has:

- Token kind.
- Original lexeme or decoded value.
- Start/end offset.
- Source ID.
- Channel or trivia flags if needed.
- Error information if the token is invalid.

The lexer can skip whitespace and comments if they carry no syntactic meaning. If a formatter or IDE needs to preserve the exact source, the lexer can store trivia or emit tokens on a separate channel.

### Lexical Errors

For example:

~~~text
RULE "VIP
WHEN order.total >= @
~~~

The lexer can report an unterminated string and an invalid `@` character. The pipeline should store diagnostics and decide whether to continue parsing the rest. For an IDE, continuing after errors is usually useful; for some batch compilers, stopping early may be preferable if the token stream is unreliable.

## Syntactic Analysis (Parsing)

The parser receives the token stream and applies the grammar to determine program structure. It usually starts from a start rule such as `program`, `module`, or `expression`.

Example grammar:

~~~ebnf
program = { declaration } ;
declaration = ruleDeclaration | constantDeclaration ;

ruleDeclaration = "RULE", string,
                  "WHEN", expression,
                  "THEN", action,
                  [ "ELSE", action ] ;

constantDeclaration = "DEFINE", identifier, "=", literal ;
~~~

The parser determines which tokens belong to each production, checks ordering, and constructs a syntax tree. For grammars with precedence, the parser must group operators properly. For lists, the parser must preserve order and handle separators. For nested structures, the parser must match delimiter pairs accurately.

### AST and CST

A Concrete Syntax Tree (CST) keeps structure close to tokens and original syntax. An Abstract Syntax Tree (AST) keeps structures meaningful for semantic analysis and execution.

For example, the expression:

~~~text
(a + b) * c
~~~

A CST might preserve the parentheses. An AST might represent:

~~~text
Multiply
  Add
    Identifier(a)
    Identifier(b)
  Identifier(c)
~~~

ASTs are usually convenient for semantic analysis and code generation. CSTs are useful for formatters, refactoring, and tools that need to preserve textual details.

### Parser Diagnostics

The parser must report errors when the token stream does not match the grammar. Diagnostics can include expected tokens, actual token, source span, and fix suggestions.

For example:

~~~text
Expected an expression after '>='.
Found NEWLINE at rules.dsl:4:21.
~~~

An IDE parser may produce a partial tree and recover to keep analyzing. A deployment compiler may require a complete parse and consume all tokens up to `EOF`.

## Semantic Analysis

Valid syntax does not guarantee a valid program. Semantic analysis determines the meaning of AST nodes and checks constraints that cannot be fully expressed by the grammar.

Typical tasks include:

- Building scopes and symbol tables.
- Resolving variable, function, module, type, and property names.
- Checking visibility and access permissions.
- Checking data types and compatibility.
- Checking parameter counts and types.
- Checking measurement units or dimensions.
- Validating domain constraints.
- Analyzing control flow and reachability if needed.
- Detecting duplicate or missing declarations.
- Checking dependencies and cycles according to language policy.

### Symbol Table and Name Resolution

For example:

~~~text
DEFINE MIN_TOTAL = 1000000

RULE "VIP discount"
WHEN order.total >= MIN_TOTAL
THEN applyDiscount(order)
~~~

The parser can produce an `IdentifierNode` for `MIN_TOTAL` and a `FunctionCallNode` for `applyDiscount`. The semantic analyzer looks up these names in the current scope and imported modules, then attaches references to the corresponding declarations.

If `MIN_TOTAL` is not found, that is a name resolution error. If `applyDiscount` exists but does not accept the `order` parameter, that may be a function signature error.

### Type Checking

For example:

~~~text
let distance: Length = 12 km
let duration: Time = 30 min
let speed = distance / duration
let invalid = distance + duration
~~~

The type checker can infer that `speed` has type `Velocity` and reject `invalid` because `Length` cannot be added to `Time`.

For domain DSLs, semantic analysis can also verify units, permissions, business states, or schemas. For example, a rule may be syntactically and type-valid yet forbidden from modifying a locked property.

### Typed AST

After semantic analysis, the AST can be enriched with types, symbol references, and metadata:

~~~text
TypedAssignment
  target: PropertySymbol(shipment.fee)
  targetType: Money<VND>
  value:
    TypedLiteral(0)
    inferredType: Money<VND>
~~~

It is not mandatory to mutate the original AST directly. Some systems build a separate typed AST or HIR to maintain a clean separation between source syntax and resolved semantics.

## Intermediate Representation (IR)

An IR (Intermediate Representation) is a program representation sitting between the frontend and the backend. It is designed to be easier to analyze, transform, optimize, or generate code from than the source AST.

ASTs usually reflect source syntax and user-written concepts. IR usually clarifies control flow, data flow, types, operations, and runtime actions.

A DSL may have multiple IR levels:

- AST: close to source syntactic structure.
- HIR (High-level IR): keeps high-level domain concepts with resolved names and types.
- MIR (Mid-level IR): represents operations and control flow with less syntax dependence.
- LIR (Low-level IR): close to VM instructions, bytecode, or backend APIs.

Not every project needs multiple tiers. Each additional IR increases translation and maintenance cost, so introduce one only when there is a concrete benefit.

### Example of Translating AST to IR

Source:

~~~text
RULE "VIP discount"
WHEN order.total >= 1000 AND customer.segment IS "VIP"
THEN discount.rate = 10
~~~

The AST may contain `RuleNode`, `AndExpression`, `ComparisonExpression`, and `AssignmentNode`. HIR can explicitly represent resolved symbols:

~~~text
Rule
  condition:
    And
      CompareGreaterEqual
        LoadProperty(Order.total)
        Constant(Money(1000, VND))
      CompareEqual
        LoadProperty(Customer.segment)
        Constant(Segment.VIP)
  action:
    StoreProperty(Discount.rate, Constant(10))
~~~

A lower-level IR can split out intermediate values:

~~~text
v1 = load_property order.total
v2 = constant 1000 VND
v3 = compare_ge v1, v2
v4 = load_property customer.segment
v5 = constant VIP
v6 = compare_eq v4, v5
v7 = and v3, v6
branch_if_false v7, next_rule
store_property discount.rate, 10
next_rule:
~~~

This example illustrates lowering representations; actual IR syntax depends on the engine.

### Properties of a Good IR

A suitable IR should:

- Have a clear data model.
- Fully represent semantics needed by the backend.
- Have its own validation rules.
- Preserve source mappings for diagnostics and debugging.
- Support verifiable transformations.
- Limit coupling to a single backend if multiple targets are needed.
- Have a version or compatibility contract when cached.

An IR should not merely be an AST copy with renamed nodes. It must address a concrete need such as optimization, dependency analysis, VM execution, or multi-target code generation.

## Passes in the Pipeline

A pass is a processing step that takes a program representation, performs a defined task, and returns a result or diagnostics. Pipelines are typically built by chaining multiple passes in sequence.

For example:

~~~text
AST
 |
 +--> ResolveImports
 |
 +--> BuildScopes
 |
 +--> ResolveNames
 |
 +--> TypeCheck
 |
 +--> ValidateDomainRules
 |
 +--> LowerToHIR
 |
 +--> SimplifyExpressions
 |
 +--> LowerControlFlow
 |
 +--> GenerateTarget
~~~

Each pass should have a contract:

- Input representation and input invariants.
- Output representation and output invariants.
- Diagnostics that may be raised.
- Metadata added, modified, or removed.
- Whether it is safe to run repeatedly (idempotency).
- Whether it depends on target or environment.
- Whether results can be cached or require runtime data.

### Analysis Passes and Transformation Passes

An **analysis pass** reads the program and computes auxiliary information without necessarily changing structure. Examples include building a call graph, computing types, detecting unused variables, or analyzing control flow.

A **transformation pass** alters the program representation. Examples include lowering a domain loop into jumps, replacing constant expressions with computed values, or translating a DSL call into an IR instruction.

Separating these two types makes them easier to understand and verify. If a pass both analyzes and transforms structure, clearly document what information is computed beforehand and how it remains valid after transformation.

### Pass Ordering

Pass ordering can affect results. For instance, name resolution must have modules and symbols available before type checking can determine function call types. Constant folding is only safe once expressions are known to be side-effect-free and operations have defined semantics.

A pipeline should express dependencies between passes rather than ordering purely by name. If pass A requires an invariant established by pass B, that should be reflected in configuration or APIs.

## Optimization

Optimization transforms a program to improve runtime speed, memory, output size, or query cost while preserving semantics under the DSL contract.

Common techniques:

- Constant folding: precomputing constant expressions.
- Constant propagation: propagating constant values across variables.
- Dead code elimination: removing parts that cannot affect the result.
- Common subexpression elimination: reusing repeated expressions that can be safely shared.
- Inlining: replacing a function call with the function body when appropriate.
- Loop optimization: optimizing loops.
- Query optimization: choosing join order, indexes, or query strategies.
- Rule simplification: simplifying conditions and branches.
- Data layout optimization: changing how data is organized for the backend.

### Constant Folding

For example:

~~~text
let threshold = 100 * 10
~~~

If the multiplication uses only literals and has no side effects, the compiler can transform it into:

~~~text
let threshold = 1000
~~~

For DSLs with units, precomputation must preserve units and rounding rules. For financial DSLs, floating-point arithmetic must not be used when semantics require exact `Decimal`.

### Dead Code Elimination

For example:

~~~text
IF FALSE THEN
  performAction()
END
~~~

If the condition is genuinely a constant `FALSE` and removing the branch does not alter observable side effects, the compiler can eliminate the action. However, if the DSL requires tracing, auditing, or keeping branches to explain decisions, the pass must respect those semantics.

### Semantics-Dependent Optimizations

Not every mathematically equivalent transformation is safe at runtime. For example, floating-point addition may not be associative due to rounding error. Function calls may have side effects. Queries may depend on result ordering. A pass may only apply a transformation when semantic conditions are proven or permitted by specification.

### Verifying Passes

Each transformation pass should have tests with input IR and expected output IR. Checks can include:

- Post-transformation IR satisfies invariants.
- Observable semantics are preserved.
- Source mappings remain useful.
- The pass does not enter infinite transformation loops.
- Running the pass repeatedly has deterministic behavior.
- Diagnostics are neither lost nor misattributed.

These tests belong to compiler development; they do not replace end-to-end pipeline testing with real DSL programs.

## Backend and Code Generation

The backend translates IR into a target form. Targets can include:

- Native machine code.
- JVM bytecode.
- JavaScript or WebAssembly.
- Bytecode for a custom virtual machine.
- SQL or a query plan.
- JSON, YAML, or system configuration.
- Workflow definitions.
- API calls or an execution plan.

A backend-independent frontend enables the same DSL to support multiple environments. The backend is responsible for mapping types, operators, control flow, function calls, and runtime services to the target.

### Type Mapping

For example, a DSL `Integer` type might map to `int32`, `int64`, or `BigInt` depending on target and value range. `Money` might map to `Decimal` or a value object structure. `DateTime` must map to a time API with appropriate timezone rules.

Type mapping must preserve semantics. If the target lacks an equivalent type, the backend can use a runtime library or composite representation.

### Control-Flow Mapping

A DSL construct:

~~~text
IF condition THEN
  actionA()
ELSE
  actionB()
END
~~~

can be generated as branches in bytecode, conditional statements in a target language, or nodes in a workflow graph.

The backend must preserve:

- When the condition is evaluated.
- Which branch executes.
- Order of side effects.
- Behavior when exceptions or errors occur.
- `return`, `break`, and `continue` rules if present.

### Runtime Helpers

Some DSL operations do not map directly to target instructions. The backend can emit calls to runtime helpers:

~~~text
call runtime.compareMoney(valueA, valueB)
call runtime.resolveEntity(entityId)
call runtime.evaluateRule(ruleId, context)
~~~

Runtime helpers need a clear versioning contract. Generated artifacts must be compatible with the runtime on which they will execute.

## Interpreters and the Interpretation Pipeline

Not every DSL needs to generate an executable. An interpreter can evaluate the AST or IR directly.

A typical interpretation pipeline:

~~~text
Source
  |
Lexer
  |
Parser
  |
AST
  |
Semantic analysis
  |
Typed AST / IR
  |
Evaluator
  |
Runtime context
  |
Result
~~~

The evaluator traverses nodes and performs corresponding behaviors. For example, an `Add` node evaluates its two operands and applies addition according to the determined type; an `If` node evaluates the condition and selects a branch; a `FunctionCall` node looks up the implementation and calls it with argument values.

### Tree-Walk Interpreter

A tree-walk interpreter walks directly over the AST. It is simple and suited for small DSLs or prototyping tools.

Advantages:

- Minimal infrastructure steps.
- Easy to attach diagnostics to nodes.
- Easy initial implementation.
- Can preserve domain structure for debugging.

Limitations:

- Evaluation can be slow due to frequent dispatch and node traversal.
- Optimization is harder if the AST is close to syntax.
- Requires explicit management of scope, call stack, and runtime state.
- AST nodes may carry details unnecessary for execution.

### Interpreter Over IR or Bytecode VM

Another interpreter lowers the AST to IR or bytecode and runs it on a virtual machine. The VM uses an instruction set and a runtime stack or register model.

Hypothetical bytecode example:

~~~text
LOAD_PROPERTY order.total
PUSH_CONST 1000
COMPARE_GE
JUMP_IF_FALSE L1
PUSH_CONST 10
STORE_PROPERTY discount.rate
JUMP L2
L1:
PUSH_CONST 0
STORE_PROPERTY discount.rate
L2:
~~~

This approach decouples the frontend from the evaluator and supports IR-level optimization. It also creates a clear boundary for sandboxing, resource limits, and tracing.

## Runtime and Execution Environment

The runtime provides services the DSL program needs when running. Depending on the language, the runtime can include:

- Variable and scope management.
- Function registry and module loader.
- Object model and property access.
- Built-in functions.
- Data types and domain operations.
- I/O and service connections.
- Transaction or workflow state.
- Exception and error handling.
- Logging, tracing, and metrics.
- Resource limits and cancellation.
- Permission checks and sandboxing.

A runtime context can contain:

~~~text
RuntimeContext
  inputData
  variables
  functionRegistry
  moduleRegistry
  services
  permissions
  clock
  locale
  cancellationToken
  resourceBudget
~~~

The DSL should not have direct access to the entire process or operating system if the domain does not require it. Runtime capabilities should be granted via explicit APIs to control permissions and make programs testable.

### Runtime Errors and Compile-Time Errors

Compile-time errors are detected before execution, such as syntax errors, nonexistent names, or incompatible types. Runtime errors appear when the program runs, such as missing data, timeouts, unavailable services, or division by zero if that condition depends on data.

A good pipeline classifies errors at the right time. Do not defer statically detectable errors to runtime if doing so increases risk. Conversely, do not pretend to know runtime data values at compile time when information is insufficient.

## Pipelines for Different Types of DSLs

The general pipeline should be tailored to the language's purpose.

### Configuration DSL

Configuration DSLs typically convert text into an object model or normalized configuration:

~~~text
Source
  -> Lexer/Parser
  -> Configuration AST
  -> Schema validation
  -> Default resolution
  -> Environment binding
  -> JSON/Object/Deployment config
~~~

Key steps:

- Check required fields and data types.
- Apply default values.
- Resolve references to secrets, resources, or modules.
- Check for conflicts among configurations.
- Separate build-time and runtime configurations.
- Emit deterministic output for easier review and caching.

A configuration DSL may not need optimization IR or bytecode. The backend may simply serialize the validated model.

### Query DSL

Query DSLs can translate queries into a logical plan and then a physical plan:

~~~text
Query source
  -> Parse
  -> Resolve tables and fields
  -> Type check
  -> Logical query plan
  -> Query optimization
  -> Physical plan
  -> Database execution
~~~

The logical plan describes query intent, such as scan, filter, project, and join. The optimizer chooses join order, pushes filters closer to the data source, or picks indexes. The physical plan specifies how to execute on a specific engine.

Semantics for `null`, collation, timezones, transactions, and ordering must be preserved. An optimization that changes results or guaranteed ordering is a compiler bug.

### Business Rule DSL

Rule engine DSLs typically compile rules into decision trees, condition graphs, or rule tables:

~~~text
Rule source
  -> Parse
  -> Resolve domain fields
  -> Type and policy validation
  -> Rule IR
  -> Rule normalization
  -> Decision structure
  -> Rule runtime
~~~

Steps may include detecting duplicate rules, ordering priorities, checking conflicts, indexing conditions, and preparing data contexts. The runtime must specify whether rules are evaluated sequentially, by priority groups, or by another strategy.

### Workflow DSL

Workflow DSLs can translate into a graph of nodes and edges:

~~~text
Workflow source
  -> Parse
  -> Validate node types
  -> Resolve services
  -> Build workflow graph
  -> Check reachability and cycles
  -> Lower to orchestration plan
  -> Deploy
  -> Orchestrator runtime
~~~

The pipeline must validate start points, end points, branches, loops, retries, timeouts, and error states. A workflow can be compiled into configuration for an orchestration engine rather than machine code.

### Template or Code-Generation DSL

Template DSLs can parse templates, resolve variables, and generate text or source code:

~~~text
Template
  -> Parse template blocks
  -> Resolve variables and helpers
  -> Validate context
  -> Render
  -> Validate generated output
~~~

With this kind, output may be HTML, SQL, source code, or documents. Proper target-context escaping is required, and passing untrusted data into generated code must be controlled.

## Error Management Across the Pipeline

Errors can occur at any stage. If a pipeline returns only a generic error string, users struggle to know whether to fix the source, configuration, dependencies, or runtime environment.

A diagnostic model can contain:

~~~text
Diagnostic
  code
  severity
  message
  primaryLocation
  relatedLocations
  stage
  notes
  suggestedFixes
~~~

Example classification:

| Stage | Example Errors |
|---|---|
| Source loading | Missing file, unsupported encoding |
| Preprocessing | Include cycle, macro expansion limit exceeded |
| Lexing | Invalid character, unterminated string |
| Parsing | Missing closing parenthesis, misplaced token |
| Name resolution | Identifier or function does not exist |
| Type checking | Type or unit mismatch |
| Domain validation | Rule violates domain constraints |
| Lowering | Construct unsupported in IR |
| Optimization | Pass invariant violated |
| Code generation | Target does not support a feature |
| Linking | Missing runtime symbol or dependency |
| Runtime | Timeout, bad data, service failure |

### Error Propagation

Each pass must decide which errors halt the pipeline. Some errors make subsequent steps unsafe to run; some warnings still allow producing output.

For example:

- Severe lexer errors may prevent the parser from receiving a reliable token stream.
- Parse errors may allow an IDE to continue with a partial AST.
- Unresolved symbol errors generally prevent code generation.
- Unused variable warnings may not block compilation.
- Runtime service failures may be handled by the program under an exception policy.

Diagnostics should not be dropped mid-pipeline. If a pass transforms nodes, source mappings and related locations must be updated or preserved.

### Fail-Fast and Error Accumulation

Fail-fast stops at the first error, keeping the compiler simple and avoiding analysis over broken data. Error accumulation attempts to collect multiple errors in a single run, which is helpful for IDEs and authoring experiences.

Policies can vary by mode:

- Editor mode: prioritizes partial results and multiple diagnostics.
- Build mode: collects sufficient independent errors but emits no artifact on severe errors.
- Deploy mode: requires all mandatory validations to succeed.
- Runtime: handles errors according to control flow and service policies.

These modes should share a common diagnostic format so UIs and tools can handle them consistently.

## Source Mapping and Traceability

As a program goes through multiple transformations, nodes in IR or target code may no longer correspond directly to a single source snippet. Yet users still need to know where results originated.

Source mapping links output or intermediate nodes back to original source spans. It supports:

- Reporting compile errors at the DSL line.
- Debugging from instructions back to source rules or expressions.
- Tracing rule engine decisions.
- Showing the source that generated configuration or queries.
- Auditing and explaining results.
- Refactoring and navigation in an IDE.

An IR node can store its source origin:

~~~text
IRInstruction
  opcode
  operands
  sourceOrigin
  generatedFrom
~~~

A transformation may combine multiple source nodes into one instruction, or emit multiple instructions from one node. Mappings can be one-to-many or many-to-one, not necessarily a single span.

If a preprocessor or macro expansion is used, source mappings should retain both the expansion site and definition site so users can navigate to where edits belong.

## Caching and Incremental Compilation

For large projects, rerunning the entire pipeline after every edit can be expensive. Caching and incremental compilation reprocess only affected parts when older results can be proven still valid.

### Input-Based Caching

A cache key can depend on:

- Source contents.
- Language and compiler versions.
- Build configuration.
- Dependency versions.
- Schema and unit catalog.
- Target backend.
- Feature flags.
- Results of referenced modules.

If any semantic input changes, the cache may become invalid. Hashing only the source file is insufficient if the program depends on external schemas or libraries.

### Incremental Pipeline

An incremental pipeline can work as follows:

~~~text
File changed
    |
    v
Find affected source units
    |
    v
Re-lex changed regions
    |
    v
Re-parse affected modules
    |
    v
Invalidate dependent semantic results
    |
    v
Re-run required analysis passes
    |
    v
Rebuild affected IR and artifacts
~~~

If a public declaration changes, modules referencing it may need reanalysis. If only a literal inside an isolated rule changes, only the corresponding IR part may need updating.

### Dependency Graphs and Invalidation

Incremental compilation needs a dependency graph across modules, symbols, types, resources, and pass results. When a node changes, the system finds directly or transitively dependent results to invalidate.

An incorrect cache can be worse than no cache because it produces stale output without reporting errors. Test that changes to dependencies, compiler options, or schemas trigger proper invalidation.

## Determinism and Reproducibility

A deterministic pipeline produces identical results from identical inputs and configuration. This property matters for reproducible builds, caching, auditing, and debugging.

Sources of non-determinism can include:

- Iterating over maps or sets without guaranteed ordering.
- Implicitly reading system time.
- Random numbers without a fixed seed.
- Differing environments or locales.
- Unpinned dependency versions.
- External queries or services returning mutable data.
- Unspecified parallel execution ordering.
- Randomly generated IDs embedded in artifacts.

If the DSL permits using time, randomness, or external data, pass them explicitly into the runtime context. A reproducible build mode may require seeds, mocked clocks, and dependency locks.

Not every runtime result must be identical; a rule may depend on live order data. However, compiling the same source under the same build context should be deterministic under the contract.

## Parallel Execution and Pipeline Concurrency

Some stages can run in parallel when independent of each other. For example, multiple independent modules can be lexed and parsed concurrently; multiple analysis passes on distinct modules can execute simultaneously.

However, parallelization requires controlling:

- Dependencies among modules and passes.
- Ordering of diagnostics when displayed.
- Thread safety of symbol tables and caches.
- Atomic artifact updates.
- Task cancellation when a build fails.
- Memory and worker limits.
- Output determinism.

Do not run a pass in parallel if it mutates a shared AST or global registry without synchronization. Prefer pure transformations that take immutable inputs and return new outputs, as they are easier to parallelize and cache.

## Pipeline Security and Sandboxing

A DSL may allow untrusted users to write programs. In that case, the pipeline and runtime must control both analysis and execution.

Points to consider:

- Limit source size and token count.
- Limit macro expansion and include depth.
- Guard against expensive parser recursion or backtracking.
- Limit IR node count and expression depth.
- Disallow loading arbitrary modules from unauthorized paths.
- Avoid executing code during preprocessing unless necessary.
- Control function registries and runtime APIs.
- Limit CPU, memory, wall-clock time, and service call counts.
- Cancel execution when budgets are exceeded.
- Check permissions on data and actions.
- Isolate tenants and contexts in multi-user systems.
- Log audits for sensitive actions.

Sandboxing can be achieved through instruction-limited VMs, process isolation, containers, or a runtime with capability APIs. The choice depends on trust level, performance requirements, and deployment environment.

The pipeline should reject unsupported target features instead of emitting unchecked code. If a DSL allows calling plugin functions, symbol resolution should tie into an allowlist or granted capabilities.

## Pipeline Observability: Logging, Tracing, and Metrics

A multi-stage pipeline needs observability to identify bottlenecks and failures.

Useful information:

- Duration of each stage and pass.
- Counts of files, tokens, AST nodes, and IR instructions.
- Diagnostic counts by severity and stage.
- Cache hits/misses and invalidation reasons.
- Number of dependent modules and graph depth.
- Artifact sizes.
- Runtime duration and service call counts.
- Remaining resource budgets.
- Compiler, language, and target versions.

A compilation trace can share a compilation ID across all stages. When errors occur, this ID links logs, diagnostics, artifacts, and runtime executions together.

Do not log sensitive source contents or runtime data unnecessarily. Log hashes, source locations, and error codes rather than full values. In multi-tenant systems, logs and traces must preserve data boundaries.

## Testing the Processing Pipeline

Testing individual components is necessary but not sufficient. A pipeline can have each stage working properly in isolation while data passed between stages is incompatible.

Common test layers:

### Per-Stage Unit Tests

Test each component with small inputs/outputs:

- Lexer produces expected tokens.
- Parser produces expected AST.
- Name resolver attaches proper symbols.
- Type checker infers types and reports proper errors.
- Lowering produces valid IR.
- Optimization passes preserve invariants.
- Backend emits proper artifacts.
- Runtime evaluates instructions according to semantics.

### Inter-Stage Contract Tests

Verify that one stage's output satisfies invariants expected by the next stage. For example:

- Parser only emits nodes belonging to the defined AST schema.
- Semantic analysis does not pass unresolved references into code generation if the target does not support them.
- IR verifier confirms all operands have valid types.
- Backend receives valid target-specific IR.
- Runtime runs only version-compatible artifacts.

### End-to-End Tests

Run complete DSL programs from source to result:

~~~text
Source fixture
  -> Full pipeline
  -> Execute or render
  -> Compare expected result
~~~

End-to-end tests verify that all layers coordinate properly. Include representative examples for key features, errors across different stages, and varying target configurations.

### Golden Tests for Artifacts

If a backend emits stable code, bytecode, or JSON, golden tests can compare artifacts against expected outputs. If artifacts contain timestamps or random IDs, normalize those fields or exclude them from assertions.

Golden tests are useful for reviewing code-generation changes, though they do not replace runtime behavioral tests. Two different artifacts can be semantically equivalent; conversely, a superficially matching artifact might still fail if runtime dependencies change.

### Differential Tests

If two backends or two execution strategies exist for the same DSL, run the same program on both and compare results. For example, a tree-walk interpreter and a bytecode VM must yield equivalent results under the same runtime context.

Differential testing can uncover semantic discrepancies across implementations. Control data sources, clock, random seeds, and side effects so comparisons are meaningful.

### Regression Tests

Every fixed pipeline bug should have a reproducible fixture. The fixture should capture the source, compilation options, required dependency versions, and expected result or diagnostics.

## Complete Pipeline Example for a Rule Engine DSL

Suppose a DSL describes discount rules:

~~~text
DEFINE MIN_TOTAL = 1000000

RULE "VIP discount"
WHEN order.total >= MIN_TOTAL
  AND customer.segment IS "VIP"
THEN discount.rate = 10
ELSE discount.rate = 0
~~~

The pipeline can operate as follows.

### 1. Load Source

The source manager reads the file and determines encoding, language version, and module context. It creates a `SourceFile` so all subsequent tokens and nodes can point back to source positions.

### 2. Lexing

The lexer produces tokens for `DEFINE`, `RULE`, `WHEN`, `THEN`, `ELSE`, identifiers, literals, operators, and newlines. It preserves source spans for each token.

### 3. Parsing

The parser applies the grammar to construct an AST containing `ConstantDeclaration`, `RuleDeclaration`, `AndExpression`, `ComparisonExpression`, and `AssignmentNode`. The parser verifies required parts are present and no trailing tokens remain.

### 4. Name Resolution

The semantic analyzer registers `MIN_TOTAL` in the symbol table. `order.total`, `customer.segment`, and `discount.rate` are resolved to property symbols; domain types come from the schema.

### 5. Type Checking and Domain Validation

The type checker confirms `order.total` and `MIN_TOTAL` have compatible `Money` types, `customer.segment` has type `Segment`, and `discount.rate` accepts numeric values per the schema. Domain validation can check write permissions on `discount.rate` and discount rate bounds.

### 6. Lowering

The typed AST is lowered to Rule IR:

~~~text
RuleIR
  id: vip-discount
  condition:
    AND
      GE(Property(Order.total), Constant(MIN_TOTAL))
      EQ(Property(Customer.segment), Constant(VIP))
  then:
    SET(Discount.rate, 10)
  else:
    SET(Discount.rate, 0)
~~~

### 7. Optimization

The compiler can substitute `MIN_TOTAL` with its resolved constant value, normalize expressions, and build a decision structure. Optimize only while preserving semantics and the rule engine's audit requirements.

### 8. Backend

The backend generates a rule artifact for the target engine—such as JSON, bytecode, or a decision table. The artifact contains version, rule ID, dependency metadata, and needed source mappings.

### 9. Runtime

Given an `order` and `customer`, the rule engine loads the artifact, constructs the runtime context, evaluates the condition, and runs the appropriate action. The runtime enforces permissions, resource budgets, and handles service errors if the action calls external systems.

### 10. Tracing the Result

The execution trace records which rule was evaluated, what each subcondition returned, and which action executed. Operators can trace back from execution logs to the rule's source span to explain decisions.

This example demonstrates that a pipeline is not merely a chain of transformation functions. It is an end-to-end contract connecting text, models, types, artifacts, and the execution environment.

## Designing an Extensible and Maintainable Pipeline

A maintainable pipeline typically exhibits these qualities:

### Single-Responsibility Stages

Each stage performs a clearly describable task. The lexer does not resolve names; the parser does not check permissions; the backend does not guess domain types. This separation keeps errors localized and components reusable.

### Contracts on Inter-Stage Representations

Each representation needs a schema and invariants. For instance, a typed AST must have resolved references in required places; IR must have explicit operand types; target IR must use only instructions supported by the backend.

### End-to-End Diagnostics

Every node and instruction should retain sufficient source origin so error messages can trace back to source. Passes must intentionally preserve or transform metadata.

### Declared Dependencies

Passes and modules should declare dependencies. This supports ordering, parallel execution, caching, and incremental invalidation.

### Separating Language from Target

The frontend should describe DSL semantics; the backend decides how to realize them on the target platform. If target-specific logic leaks throughout the parser and semantic analyzer, adding new targets becomes harder.

### Intentional Versioning

Grammar, IR, runtime APIs, and artifacts need versioning rules. When one piece changes, the pipeline must determine whether older artifacts can still run or must be recompiled.

### Observability and Resource Limits

Each stage should expose timings, counters, and errors. The compiler must bound inputs and the runtime must bound execution, especially when DSLs are written by end users.

## Key Architectural Decisions

When designing a pipeline, the development team must make and document several decisions:

| Decision | Common Options | Impact |
|---|---|---|
| Frontend output | AST, CST, AST + trivia | Debugging, formatting, semantic analysis |
| Semantic model | Mutated AST, separate Typed AST, symbol side table | Boundaries and cacheability |
| IR | None, single IR, multi-level IR | Implementation cost and optimization |
| Execution | Code generation, tree-walk, bytecode VM | Performance and portability |
| Backend | Single target, multi-target | Platform independence |
| Error policy | Fail-fast, accumulate, partial parse | UX and build reliability |
| Module loading | Eager, lazy, incremental | Performance and dependencies |
| Optimization | None, static passes, profile-guided | Speed and complexity |
| Runtime access | Direct API, capability registry, sandbox | Security and controllability |
| Caching | No cache, per-file cache, dependency-graph cache | Speed and correctness |

No single architecture suits every DSL. A small language for internal configuration can use an AST directly and serialize after validation. A rule DSL executed millions of times may require IR, optimization, and a bytecode VM. A query DSL needs logical plans and a specialized optimizer.

## Common Design Mistakes

### Cramming All Logic into One Step

A single function that parses, resolves names, checks types, optimizes, and emits code blurs responsibilities. When errors happen, it is hard to tell which stage produced bad output. Separate tasks with distinct invariants.

### Dropping Source Locations

When lowering an AST to IR, discarding source spans too early makes it hard for the runtime and compiler to explain errors in user terms. Preserve source origins across meaningful transformations.

### Generating Code Before Semantic Validation

If the backend receives an unchecked AST or unresolved references, it has to guess and can produce broken artifacts. Define mandatory preconditions for the backend.

### Non-Semantics-Preserving Optimizations

Constant folding, inlining, or reordering can alter side effects, exceptions, precision, or result ordering. Each pass must respect DSL semantics and have matching tests.

### Not Versioning Dependencies

With the same source, changing dependencies or schemas can yield different outputs. If caching relies solely on source text, the system may reuse invalid stale artifacts.

### Failing to Distinguish Build-Time and Runtime

Values known only at runtime cannot be assumed at compile time. Conversely, type or name errors detectable early should not be deferred if doing so makes runtime more failure-prone.

### Overly Permissive Runtime

If a DSL can arbitrarily call system APIs or access unbounded resources, a simple rule can cause unintended impact. The runtime should grant capabilities on a need-to-use basis and enforce resource budgets.

### Testing Only Individual Stages

Stages may pass individually yet be incompatible across token schemas, AST schemas, IR versions, or runtime APIs. Use contract tests and end-to-end tests to validate the whole pipeline.

### Lacking an Incremental Invalidation Strategy

Improperly invalidated caches return stale results. Track dependencies across sources, symbols, schemas, catalogs, compiler options, and artifacts.

## Process for Building a DSL Processing Pipeline

A practical process can follow these steps:

1. **Define output artifacts:** whether programs are interpreted, code-generated, turned into configuration, query plans, or workflows.
2. **Define inputs:** source files, modules, schemas, dependencies, language version, and build options.
3. **Design the frontend:** source manager, preprocessing if needed, lexer, parser, and AST/CST.
4. **Design semantic analysis:** scopes, symbol resolution, type checking, and domain validation.
5. **Decide representations:** whether an AST suffices or HIR/IR and corresponding invariants are needed.
6. **Define passes:** analysis, lowering, and optimization; document order and dependencies.
7. **Design backend or evaluator:** type mapping, control flow, runtime helpers, and artifact format.
8. **Design runtime context:** data, services, permissions, cancellation, and resource budgets.
9. **Design diagnostics and source mapping:** retain links from errors and results back to source code.
10. **Design caching and incremental behavior:** cache keys, dependency graph, and invalidation.
11. **Design security and observability:** sandboxing, resource limits, logging, tracing, and metrics.
12. **Test by layers and end-to-end:** verify stage contracts, semantics, and execution results.
13. **Manage versions:** pin language, compiler, IR, artifact, and runtime compatibility.

Start with the minimal pipeline needed for the use case. Add IR, optimization passes, bytecode, or incremental compilation only when there is a clear, measurable need. Still, even a small pipeline needs clean responsibility boundaries, diagnostics, and source mapping so it can evolve.

## Conclusion

A processing pipeline is the sequence of stages taking a DSL program from source text to an executable or usable result. A pipeline typically includes loading source, preprocessing, lexing, parsing, building an AST, semantic analysis, generating IR, optimizing, generating code or evaluating via an interpreter, and running inside a runtime.

A well-designed pipeline has stages with clear responsibilities and contracts, preserves source mappings end-to-end, separates syntax errors from semantic and runtime errors, and manages dependencies, caches, versions, and resources. Specific organization depends on the DSL type: configuration, query, rule, workflow, or template languages may require different backends and runtimes.

By defining outputs, inputs, inter-stage invariants, and language semantics upfront, a team can build a pipeline that is testable, observable, and extensible without tightly coupling the frontend to a single execution platform.
