# Adding Semantic Checks

## 1. Adding semantic checks in a DSL project

A DSL compiler usually performs several steps before generating artifacts or executing a program: reading source, lexing, parsing, building an abstract syntax tree (AST), resolving names, type checking, checking domain rules, and only then lowering or code generation. The parser confirms the source has valid syntactic structure, yet a syntactically valid AST can still contain errors in meaning.

**Semantic checking** is the process of verifying that a DSL program obeys rules on names, types, scopes, relationships, states, and domain invariants. Adding semantic checks helps the compiler catch errors early, produce diagnostics near source locations, and prevent invalid programs from reaching runtime.

Example source that parses successfully:

~~~text
workflow "approve-order" {
    task "load-order" {
        result order = orders.load(order_id)
    }

    task "approve" {
        result approval = approval_service.approve(customer_id)
    }
}
~~~

Yet the program may contain semantic errors:

- order_id has not been declared.
- orders.load does not exist.
- approve expects Order but received CustomerId.
- task approve references order without a valid dependency or binding.
- two tasks share the same identifier within a scope that forbids duplicates.
- workflow lacks a required terminal outcome.

The parser cannot necessarily detect these errors because they depend on symbol tables, type models, or business rules. The semantic analyzer handles that part.

## 2. Distinguishing syntax checking and semantic checking

The two steps carry different responsibilities.

### 2.1. Syntax checking

The parser checks whether tokens form structures permitted by the grammar. For example, a missing brace or misordered keyword is a syntax error.

### 2.2. Semantic checking

The semantic analyzer checks whether parsed structures make sense in the current context. For example, calling a non-existent function or passing the wrong type is a semantic error.

### 2.3. Example

Valid syntax:

~~~text
let total = price + tax
~~~

Semantic error if price is Money and tax is Customer:

~~~text
let total = price + tax
~~~

The grammar remains valid, yet addition has no meaning under the type system.

### 2.4. Do not put all validation into the parser

The parser should focus on grammar and AST structure. If the parser must query databases, resolve symbols, or check policies, it becomes hard to test, hard to recover after errors, and coupled to runtime context.

### 2.5. Some checks can span multiple phases

For example, duplicate declarations can be caught while building the symbol table. Type compatibility requires resolved symbols. Domain invariants may require typed expressions and constant evaluation.

## 3. Defining semantic rules before writing code

Before adding an analyzer, list the language rules to enforce.

### 3.1. Name rules

- Every referenced identifier must resolve.
- Duplicate declarations must follow scope policy.
- Imports must exist and not form cycles if cycles are forbidden.
- References must point to the right kind of symbol.

### 3.2. Type rules

- Operator operands must have compatible types.
- Arguments must match parameters.
- Return expressions must match the return type.
- Nullable values must follow the nullability policy.

### 3.3. Structural rules

- Required fields must be provided.
- Blocks must contain allowed statement types.
- Collection cardinalities must be valid.
- A workflow must have an entry point or terminal state per contract.

### 3.4. Domain rules

- Amounts must be non-negative.
- Deadlines must follow start times.
- State transitions must be valid.
- Operations may only be used on appropriate resources.

### 3.5. Dependency rules

- References between tasks must exist.
- Dependency graphs must be acyclic if workflows require a DAG.
- A task's output must be produced before a consumer uses it.

### 3.6. Execution rules

- Termination conditions must exist where loops must finish.
- Side effects must occur only in permitted contexts.
- Resources must be closed or released.
- Retry and timeout policies must stay within limits.

### 3.7. Categorize by phase

Each rule should specify required data and the appropriate phase. This prevents running checks too early before symbols or types are resolved.

## 4. Compiler pipeline architecture

Semantic checking usually sits after parsing and name resolution, and before lowering or code generation.

~~~text
Source Text
    |
    v
Lexer
    |
    v
Parser
    |
    v
AST
    |
    v
Declaration Collection
    |
    v
Name Resolution
    |
    v
Type Checking
    |
    v
Domain Semantic Checks
    |
    v
Validated Model / Typed IR
    |
    v
Lowering and Code Generation
~~~

### 4.1. Declaration collection

Collect declarations first to support forward references if language semantics permit them.

### 4.2. Name resolution

Link identifier references to symbol declarations.

### 4.3. Type checking

Infer or check types for expressions, functions, fields, and operations.

### 4.4. Domain checks

Check domain-specific invariants and relationships once name and type information are ready.

### 4.5. Validated model

Downstream phases should receive a checked model or a clear error state, rather than repeating resolution and type checking.

### 4.6. Phase dependencies

Never run a rule before its prerequisites complete. For example, checking function argument types requires knowing the function signature and the type of each argument.

## 5. Designing the semantic context

The semantic context holds information needed by the analyzer while traversing the AST.

### 5.1. Symbol table

Stores declarations, scopes, symbol kinds, types, and source locations.

### 5.2. Type environment

Stores types of variables, functions, fields, generic parameters, and inferred expressions.

### 5.3. Module context

Holds imports, exported symbols, module versions, and dependencies.

### 5.4. Domain schema

Holds business models, state machines, constraints, and operation contracts.

### 5.5. Configuration

Holds language version, feature flags, and policies affecting semantic rules.

### 5.6. Diagnostic collector

Receives errors, warnings, and hints with source ranges, codes, and messages.

### 5.7. Cancellation and budgets

A compiler service or IDE needs cancellation tokens and time/depth limits so semantic analysis never runs indefinitely.

## 6. Source location and diagnostic model

Semantic errors must point accurately to source so users can fix them.

### 6.1. Source span

Every AST node should have a source span consisting of file ID, start offset, and end offset. Offsets can be converted to line/column at the display layer.

### 6.2. Diagnostic codes

Use stable codes like SEM001 for unknown symbol or SEM120 for type mismatch. Stable codes assist tests, IDEs, and reference docs.

### 6.3. Severity

- Error: the program cannot proceed to phases requiring semantic correctness.
- Warning: construct is valid yet risky or scheduled for removal.
- Information: supplementary details.
- Hint: improvement suggestion.

### 6.4. Primary and related locations

The primary location points to where the error was detected. Related locations can point to associated declarations, such as a duplicate symbol already declared on another line.

### 6.5. Expected and actual

Type mismatches should display expected type and actual type. Unknown symbols should name the unresolved identifier and search context.

### 6.6. Never embed sensitive payloads

Diagnostics must not contain secrets, tokens, or potentially sensitive input payloads.

## 7. Building symbol tables and scopes

Name resolution is one of the first semantic checks to implement.

### 7.1. Symbol model

~~~java
public enum SymbolKind {
    VARIABLE,
    FUNCTION,
    TYPE,
    SERVICE,
    WORKFLOW,
    CONSTANT
}

public record Symbol(
        String name,
        SymbolKind kind,
        Type type,
        SourceSpan declaration
) {
}
~~~

### 7.2. Scope

A Scope holds symbols declared inside a block and a reference to its parent scope.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;

public final class Scope {
    private final Scope parent;
    private final Map<String, Symbol> symbols = new LinkedHashMap<>();

    public Scope(Scope parent) {
        this.parent = parent;
    }

    public Optional<Symbol> declare(Symbol symbol) {
        Symbol previous = symbols.putIfAbsent(symbol.name(), symbol);
        return Optional.ofNullable(previous);
    }

    public Optional<Symbol> resolve(String name) {
        Symbol local = symbols.get(name);
        if (local != null) {
            return Optional.of(local);
        }
        return parent == null
            ? Optional.empty()
            : parent.resolve(name);
    }
}
~~~

This is a minimal example. A full implementation must specify case sensitivity, namespaces, import precedence, overload sets, and shadowing policy.

### 7.3. Duplicate declarations

When declare returns an existing symbol, the analyzer emits a diagnostic at the new declaration and can add a related location pointing to the earlier declaration.

### 7.4. Shadowing

If nested scopes allow shadowing, an inner-scope symbol hides an outer-scope symbol. If disallowed, the analyzer must check parent scopes and report an error per policy.

### 7.5. Forward references

If the language permits referencing later declarations, collect declarations first before resolving references. Otherwise, the resolver must enforce visibility order.

### 7.6. Scope lifetime

Block scopes should be created and closed matching AST structure. Do not share mutable scopes across compilation units without clear ownership.

## 8. Name resolution

Name resolution turns identifier text into references to concrete declarations.

### 8.1. Identifier expressions

For each identifier, the resolver searches symbols by scope and namespace.

### 8.2. Field access

For `customer.address.city`, the resolver must resolve `customer` first, then check that its type has field `address` and the resulting type has field `city`.

### 8.3. Function calls

The resolver locates the function by name and module/import context, then picks a matching overload if the language supports overloading.

### 8.4. Imports

Imports must resolve module paths, versions, and exported symbols. Circular imports must follow a clear policy.

### 8.5. Unknown symbols

If a symbol is not found, emit a diagnostic and attach ErrorSymbol or ErrorType so the analyzer can continue.

### 8.6. Ambiguous symbols

If multiple symbols match equally, report ambiguity rather than picking arbitrarily.

### 8.7. Binding identity

The typed AST should hold symbol IDs or direct references, not just string names. This saves later phases from re-resolving.

## 9. Type checking

Type checking confirms expressions and operations use values of compatible types.

### 9.1. Type model

The type model may include Boolean, Integer, Decimal, String, Duration, Money, Record, List, Optional, Function, and ErrorType.

### 9.2. Expression typing

Each expression is assigned a type. For example, comparisons usually return Boolean; arithmetic depends on the operator and operand types.

### 9.3. Assignments

Check whether the right-hand expression's type is assignable to the left-hand variable or field.

### 9.4. Function calls

Check arity, argument types, generic inference, and return type.

### 9.5. Operator typing

Define operator signatures. For example, adding two Money values requires matching currencies or an explicit conversion rule.

### 9.6. Nullability

Check dereferencing of nullable values and handle optionals according to DSL semantics.

### 9.7. Type coercion

>Implicit conversions can be convenient yet must be restricted to avoid silently altering precision or units.

### 9.8. ErrorType

>ErrorType prevents a cascade of secondary diagnostics after a first type error. When an operand already has ErrorType, the analyzer can skip reporting unhelpful additional mismatches.

## 10. Type checking in Java

A type checker can return a type together with diagnostics rather than just a boolean.

### 10.1. Type result

~~~java
public record TypeResult(
        Type type,
        java.util.List<Diagnostic> diagnostics
) {
}
~~~

### 10.2. Binary expressions

~~~java
public TypeResult checkBinary(
        BinaryExpression expression,
        SemanticContext context
) {
    TypeResult left = checkExpression(expression.left(), context);
    TypeResult right = checkExpression(expression.right(), context);

    if (left.type().isError() || right.type().isError()) {
        return TypeResult.error();
    }

    return operatorTyping.resolve(
        expression.operator(),
        left.type(),
        right.type(),
        expression.span()
    );
}
~~~

This illustrative example should be adapted to the project's Type model and Diagnostic API. The key point is that operator typing should live in one centralized rule rather than scattering type conditions across visitors.

### 10.3. Assignability

~~~java
public boolean isAssignable(Type source, Type target) {
    if (source.isError() || target.isError()) {
        return true;
    }
    if (source.equals(target)) {
        return true;
    }
    return conversions.hasSafeImplicitConversion(source, target);
}
~~~

### 10.4. Conversion policy

Implicit conversions should be classified as safe, lossy, or forbidden. For currency, time, and identifiers, conversions should be especially explicit.

## 11. Checking declarations and schemas

DSLs often allow declaring objects, records, services, or workflows.

### 11.1. Required fields

Check that all required fields are provided or have valid defaults.

### 11.2. Unknown fields

>If an object declares a field not present in the schema, emit a diagnostic instead of silently ignoring it.

### 11.3. Duplicate fields

>Detect fields assigned multiple times when the schema forbids overrides.

### 11.4. Field types

>Check the value's type against the declared field type.

### 11.5. Ranges and patterns

>Check whether constant values fall within ranges or match patterns.

### 11.6. Default values

>Defaults must be type-checked and applied only according to defined presence semantics.

### 11.7. Schema versions

>Externally imported schemas need versions or digests so builds remain reproducible.

## 12. Domain invariants and business rules

Semantic checking can verify domain-specific rules beyond types alone.

### 12.1. Numeric invariants

>For instance, amounts must be non-negative, percentages must fall within allowed bounds, or quantities must be greater than zero.

### 12.2. Temporal invariants

>For instance, end time must follow start time, deadlines must not exceed policy limits, or schedules must have no conflicting intervals.

### 12.3. State transitions

>Check whether transitioning from the current state to a new state is permitted in the state machine.

### 12.4. Cross-field invariants

>For instance, currency must match payment method or country; when one field depends on another, the analyzer needs sufficient context to check it.

### 12.5. Referential invariants

>Verify references to resources, tenants, or modules exist and have matching scopes.

### 12.6. Static versus runtime validation

>If values are known at compile time, check statically. If they depend on runtime inputs, emit a validation plan or runtime guard rather than pretending to know the outcome beforehand.

## 13. Checking workflows and dependency graphs

In workflow DSLs, many rules depend on relationships among tasks.

### 13.1. Build graph

>Create nodes for tasks and edges for dependencies.

### 13.2. Missing dependencies

>References to non-existent tasks must be reported as errors.

### 13.3. Cycle detection

>If the workflow requires a DAG, run DFS or topological sort to detect cycles and identify involved tasks.

### 13.4. Output availability

>Verify outputs are used only after their producer finishes and along all valid paths.

### 13.5. Parallel conflicts

>Two tasks running in parallel may write to the same resource. The analyzer can warn if the DSL declares no synchronization or ownership.

### 13.6. Terminal states

>Verify every path can reach a terminal state or has a failure/cancellation handling policy.

### 13.7. Retries and compensation

>Check that retry policies have valid bounds and compensations reference declared side effects.

## 14. Checking control flow and reachability

The semantic analyzer can trace paths inside functions or workflows.

### 14.1. Unreachable statements

>Statements after a return or unconditional transition may never execute.

### 14.2. Missing returns

>A function declaring a return type has a path that fails to return a required value.

### 14.3. Definite assignment

>Variables must be assigned before being read along all valid paths.

### 14.4. Exhaustive branches

>Match or decision branches must cover every variant if the language requires exhaustiveness.

### 14.5. Infinite loops

>The compiler may catch obvious loops lacking exit conditions, yet should not claim to prove termination for all programs without sufficiently strong analysis.

### 14.6. Data flow

>Data-flow analysis can track taint, nullability, resource ownership, or constant values.

## 15. Checking effects and capabilities

A DSL may need to distinguish pure expressions from operations with side effects.

### 15.1. Effect annotations

>Functions can declare read, write, network, filesystem, or external-call effects.

### 15.2. Context permissions

>Blocks may only call operations within granted capabilities. For example, policy evaluation may forbid network access.

### 15.3. Pure expressions

>Pure expressions can be constant-folded or cached more safely.

### 15.4. Resource lifetimes

>Files, streams, locks, or transactions must be closed or ended within scope.

### 15.5. Secret flow

>The analyzer can prevent secret values from flowing into public outputs, logs, or telemetry.

### 15.6. Static limitations

>Some effects are known only at runtime due to dynamic dispatch or plugins. The compiler must mark unknown effects and enforce runtime policies.

## 16. Error recovery and continuing analysis

>A single semantic error should not always halt the analyzer immediately.

### 16.1. Error symbols

>When an identifier fails to resolve, create an ErrorSymbol so later phases do not emit numerous secondary errors.

### 16.2. Error types

>Expressions with type errors can carry ErrorType so visitors keep processing other nodes.

### 16.3. Diagnostic suppression

>Suppress errors directly dependent on a root error to avoid overwhelming users.

### 16.4. Continue independent checks

>If one task has a type error, the analyzer can still check other independent tasks.

### 16.5. Error budgets

>An IDE can cap diagnostic counts or analysis time so the UI does not freeze on incomplete source.

### 16.6. Partial models

>The compiler can build a partial semantic model for the IDE, yet code generation or execution must reject models with mandatory semantic errors.

## 17. Designing the semantic analyzer with visitors or passes

>The analyzer can be implemented using visitors or multiple specialized passes.

### 17.1. Visitors

>Visitors fit when each AST node must be traversed by structure and context. They group logic by node type.

### 17.2. Multiple passes

>Separate passes fit when each check has distinct prerequisites such as declaration collection, resolution, typing, and domain validation.

### 17.3. Pass contracts

>Each pass should state input invariants, output metadata, diagnostics, and preconditions to run.

### 17.4. Avoid duplicated traversal

>For large ASTs, many passes can be costly. Independent checks can be combined into one traversal as long as semantics stay clear.

### 17.5. Deterministic order

>Diagnostic order should be deterministic by source order or a published rule so tests and editors do not fluctuate.

### 17.6. Incremental analysis

>An IDE can re-run passes only for affected files or dependencies, provided invalidation is accurate when symbols or schemas change.

## 18. Illustrative semantic pipeline in Java

A compiler service can organize passes through a shared interface.

### 18.1. Semantic pass

~~~java
public interface SemanticPass {
    void analyze(
        AstNode root,
        SemanticContext context,
        DiagnosticSink diagnostics
    );
}
~~~

### 18.2. Pipeline

~~~java
public final class SemanticPipeline {
    private final java.util.List<SemanticPass> passes;

    public SemanticPipeline(java.util.List<SemanticPass> passes) {
        this.passes = java.util.List.copyOf(passes);
    }

    public SemanticResult analyze(AstNode root, SemanticContext context) {
        DiagnosticCollector diagnostics = new DiagnosticCollector();
        for (SemanticPass pass : passes) {
            if (context.isCancelled()) {
                break;
            }
            pass.analyze(root, context, diagnostics);
        }
        return new SemanticResult(
            context.semanticModel(),
            diagnostics.snapshot()
        );
    }
}
~~~

This is a conceptual structure. In a real project, the pipeline should express dependencies between passes and prevent downstream passes from running when prerequisites are not met.

### 18.3. Diagnostic

~~~java
public record Diagnostic(
        String code,
        Severity severity,
        String message,
        SourceSpan primary,
        java.util.List<RelatedLocation> related
) {
}
~~~

### 18.4. Analyzer result

~~~java
public record SemanticResult(
        SemanticModel model,
        java.util.List<Diagnostic> diagnostics
) {
    public boolean hasErrors() {
        return diagnostics.stream()
            .anyMatch(d -> d.severity() == Severity.ERROR);
    }
}
~~~

## 19. Example of adding another semantic rule

Suppose the DSL requires task IDs to be unique within the same workflow.

### 19.1. Rule

~~~text
workflow "checkout" {
    task "reserve-stock" { ... }
    task "charge-payment" { ... }
    task "reserve-stock" { ... }
}
~~~

Two tasks sharing the same ID should trigger a diagnostic.

### 19.2. Analyzer

~~~java
public final class UniqueTaskIdPass implements SemanticPass {
    @Override
    public void analyze(
            AstNode root,
            SemanticContext context,
            DiagnosticSink diagnostics
    ) {
        for (WorkflowNode workflow : AstQueries.workflows(root)) {
            java.util.Map<String, TaskNode> seen = new java.util.HashMap<>();

            for (TaskNode task : workflow.tasks()) {
                TaskNode previous = seen.putIfAbsent(task.id(), task);
                if (previous != null) {
                    diagnostics.report(new Diagnostic(
                        "SEM-WF-001",
                        Severity.ERROR,
                        "Task identifier is duplicated: " + task.id(),
                        task.idSpan(),
                        java.util.List.of(
                            new RelatedLocation(
                                previous.idSpan(),
                                "First declaration is here"
                            )
                        )
                    ));
                }
            }
        }
    }
}
~~~

The example assumes the AST already has WorkflowNode and TaskNode. This rule checks uniqueness only within a single workflow; if scope policy differs, adjust the map's scope accordingly.

### 19.3. Diagnostic location

The primary location should sit on the duplicate second declaration; the related location points to the first declaration so users can find the cause.

### 19.4. Stable diagnostic code

Code SEM-WF-001 can be used in tests, IDEs, and docs. The message can be improved without changing the code.

## 20. Connecting semantic checks to the DSL schema

Do not hard-code every domain rule in the analyzer if the DSL allows users to declare schemas.

### 20.1. Schema-driven checks

The semantic analyzer reads the schema to check fields, types, required values, enums, and constraints.

### 20.2. Rule registry

>Domain rules can be registered by node kind or annotation. A registry lets you add rules without editing a giant visitor.

### 20.3. Rule priority

>If rules depend on each other, the registry needs a clear ordering or dependency graph.

### 20.4. Custom validators

>Plugins can supply validators, yet must adhere to contracts on input models, diagnostic outputs, timeouts, and capabilities.

### 20.5. Schema versioning

>Semantic rules should be tied to schema versions so identical source is not interpreted differently when a schema changes unintentionally.

## 21. Testing semantic checks

Each semantic rule should have fixtures demonstrating valid source and invalid source.

### 21.1. Positive fixtures

>Valid source must produce no corresponding diagnostic and must produce the expected semantic model.

### 21.2. Negative fixtures

>Invalid source must emit the right diagnostic code and source range.

### 21.3. Boundary fixtures

>For ranges or thresholds, test values just below, exactly on, and just above the boundary.

### 21.4. Scope fixtures

>Verify nested scopes, shadowing, imports, and forward references according to policy.

### 21.5. Error recovery fixtures

>One error must not prevent the analyzer from detecting independent errors in other declarations.

### 21.6. Golden diagnostics

>Diagnostic snapshots can check code, severity, message, and location. Avoid relying on unstable formatting unless it is part of the contract.

### 21.7. Property-based tests

>Generate valid ASTs or sources and verify general invariants, such as every resolved symbol reference pointing to a declaration of matching kind.

### 21.8. Mutation tests

>Mutation testing checks whether the test suite catches removing or inverting a semantic condition. This is a test-evaluation activity, not runtime logic of the analyzer.

## 22. Performance and incremental semantic analysis

Semantic checking may run on large projects or on every keystroke.

### 22.1. Avoid repeated lookup

>Cache symbol resolution or type results per compilation snapshot when possible.

### 22.2. Index by symbol ID

>Referencing symbol IDs directly reduces repeated string lookups.

### 22.3. Dependency invalidation

>When a declaration changes, invalidate only files or passes depending on that symbol if the dependency graph is accurate enough.

### 22.4. Cancellation

>Cancel older analysis when a new source version arrives. Do not let multiple obsolete tasks retain ASTs and symbol graphs simultaneously.

### 22.5. Bounded analysis

>Cap recursion depth, graph traversal, and processing time for untrusted sources.

### 22.6. Determinism

>Caching and parallel passes must not cause diagnostic order or semantic results to vary randomly.

### 22.7. Profile before optimizing

>Measure duration per pass, symbol count, type constraint count, and memory before changing data structures.

## 23. Common mistakes

### 23.1. Putting business validation into the parser

The parser becomes coupled to schemas and runtime context. Keep grammar parsing separate and place domain checks in the semantic phase.

### 23.2. Running checks in the wrong order

Type checking before name resolution produces secondary errors. Declare pass dependencies.

### 23.3. Returning only booleans

A boolean cannot explain an error. Return diagnostics with codes, locations, and related information.

### 23.4. Stopping on the first error

The compiler or IDE loses the ability to report other independent errors. Use ErrorSymbol/ErrorType and continue when safe.

### 23.5. Re-resolving symbols in multiple places

>Scattered resolution logic can produce inconsistent results. Build a shared semantic model.

### 23.6. Hard-coding domain rules

>Rules become hard to change and version. Use schemas or registries when rules are genuinely configurable.

### 23.7. Allowing overly broad implicit conversions

>Type checking becomes unpredictable and can lose precision or units. Restrict conversions and report clearly.

### 23.8. Not keeping source spans

>Diagnostics cannot point to the right locations. Every AST node and symbol declaration needs an accurate source location.

### 23.9. Not handling cancellation

>The language server may accumulate stale semantic jobs. Thread cancellation tokens through every pass.

### 23.10. Testing only the happy path

>Fails to catch duplicates, unknown symbols, type mismatches, cycles, and boundary errors. Use positive, negative, and boundary fixtures.

## 24. Workflow for adding semantic checks to a DSL project

1. **Read the language contract.** Identify relevant constructs, types, scopes, and domain invariants.
2. **Write the rule statement.** Describe valid conditions, error conditions, and applicability scope in clear language.
3. **Identify prerequisites.** Indicate whether AST, symbol resolution, type info, schema, or control-flow graph is needed.
4. **Select the phase.** Place the check in an appropriate pass after required data is ready.
5. **Define diagnostics.** Choose code, severity, primary range, related locations, and remediation hints.
6. **Update the semantic context.** Add metadata or registries if the rule needs them.
7. **Implement the pass.** Keep rules focused, deterministic, and cancellation-aware.
8. **Integrate into pipeline.** Declare pass dependencies and execution conditions.
9. **Create fixtures.** Include valid, invalid, boundary, nested scope, and recovery cases.
10. **Verify downstream.** Ensure code generation or execution halts when mandatory semantic errors exist.
11. **Update tooling.** Surface diagnostics in the editor and support navigation if needed.
12. **Monitor performance.** Measure pass time and memory on representative projects.
13. **Version rules.** If semantics change by language version or schema, tie the rule to the corresponding version.
14. **Document.** Explain the rule, error examples, and fixes.

## 25. Self-check questions

1. How does semantic checking differ from parsing?
2. Which categories of semantic rules typically appear in a DSL?
3. Why must prerequisites and semantic pass ordering be defined?
4. What components should a semantic context contain?
5. How do symbol tables and scopes support name resolution?
6. How are duplicate declarations, shadowing, and unknown symbols detected?
7. How should a type checker handle ErrorType to reduce diagnostic cascades?
8. How do domain invariants differ from type constraints?
9. How can a workflow dependency graph be checked for cycles and output availability?
10. How can control-flow analysis detect unreachable statements and missing returns?
11. How do effect checking and capability checking control side effects?
12. Why do diagnostics need codes, severities, source spans, and related locations?
13. How does error recovery help an IDE continue analysis after semantic errors?
14. What trade-offs exist between visitor and multiple-pass architectures?
15. How can a semantic analyzer connect to a schema or rule registry?
16. What cases do positive, negative, boundary, and recovery fixtures test?
17. What invalidation and cancellation does incremental analysis require?
18. What design mistakes make a semantic analyzer hard to maintain?
19. Describe how to add a rule detecting duplicate task IDs in a workflow DSL.
20. Propose a semantic check for state transitions, including prerequisites, diagnostics, and required fixtures.
