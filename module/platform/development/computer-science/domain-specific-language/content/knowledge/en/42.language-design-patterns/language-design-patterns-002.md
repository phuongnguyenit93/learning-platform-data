# Layered Design

**Layered design** is a way of organizing a system into layers with distinct responsibilities, where each layer provides services to the layer above it through a clear contract. For a Domain-Specific Language (DSL), layered design helps separate syntax, parsing, semantic checking, program representation, execution, and integration with the host system.

A DSL may start as a simple parser and grow into a compiler, runtime, plugin system, editor tooling, and deployment integration. If all functionality resides in a single component, grammar changes can impact the execution engine, host API changes can break the parser, and testing individual parts becomes difficult.

A typical layered architecture:

~~~text
User / IDE / CLI
       |
       v
Presentation and Tooling
       |
       v
Language Frontend
  Lexer -> Parser -> AST
       |
       v
Semantic Analysis
       |
       v
Intermediate Representation
       |
       v
Execution / Code Generation
       |
       v
Runtime Services
       |
       v
Domain Adapters / Host APIs
       |
       v
External Systems
~~~

This is a conceptual model. A small DSL may merge several layers; a large compiler may split each layer into multiple modules. The goal is to keep responsibilities, dependencies, and contracts clear enough that each part can change, be tested, and expand independently.

## 1. Why Is Layered Design Needed?

A DSL often combines many different kinds of work:

- Reading source text and recognizing tokens.
- Parsing tokens into syntactic structures.
- Checking names, types, scopes, and constraints.
- Transforming the program into an appropriate representation.
- Optimizing or creating an execution plan.
- Executing logic and managing state.
- Calling host application APIs.
- Displaying diagnostics, completion, and documentation.

These tasks have different lifecycles and technical requirements. Layered design helps reduce coupling between parser, compiler, and runtime; keep the grammar independent of execution details; swap execution engines without rewriting the language frontend; reuse the semantic model in IDE and command-line tooling; test each layer with deterministic inputs/outputs; isolate external dependencies behind adapters; manage versions and compatibility clearly; and limit ripple effects when adding features.

### 1.1. Separation of Concerns

Each layer should solve one group of problems. The parser cares whether source matches the grammar; the semantic analyzer cares whether the program has valid meaning; the runtime cares how to execute a verified program.

### 1.2. Independent Evolution

The grammar can add new syntax while keeping semantics unchanged. The runtime can change execution optimizations without changing syntax. Adapters can support new host APIs without modifying the parser.

### 1.3. Testability

With clear contracts, you can test the parser using source and AST, test the semantic analyzer using AST and symbol environment, and test the executor using IR and runtime context.

### 1.4. Team Ownership

Teams can own the language frontend, runtime, domain integration, or developer tooling without editing the same block of code.

## 2. Layer, Module, and Component

Layer, module, and component are related but not synonymous.

| Concept | Meaning |
|---|---|
| Layer | Group of responsibilities at an architectural level |
| Module | Unit for organizing source code, package, or namespace |
| Component | Unit with a relatively independent contract and behavior |
| Service | Functionality exposed through an interface |
| Adapter | Component converting between internal contracts and external systems |

A layer can contain multiple modules and components. One module should not arbitrarily access every module of another layer simply because they reside in the same repository.

### 2.1. Logical Layer and Physical Module

A logical layer describes responsibility. A physical module is how that responsibility is packaged in a project. A layer can be implemented in one module or across multiple packages.

### 2.2. Layer Boundary

A boundary is the border where data and control flow cross a contract. Good boundaries reduce how much one layer knows about the internal details of another.

### 2.3. Public API and Internal Implementation

Each module should expose only the API needed by consumers. Helper classes, caches, or internal representations do not need to be public.

### 2.4. Dependency Direction

Dependency rules determine which layer may call which. If dependency direction is unclear, layers can form circular dependencies and become hard to replace.

## 3. Main Layers of a DSL

A DSL architecture can be divided into the following layers:

| Layer | Responsibility |
|---|---|
| Presentation | CLI, IDE, editor, diagnostics view |
| Language frontend | Lexer, parser, syntax tree |
| Semantic analysis | Name resolution, type checking, validation |
| Intermediate representation | Normalized program model |
| Optimization | Simplification, planning, specialization |
| Execution | Interpreter, VM, or code generator |
| Runtime services | Context, state, scheduling, resource management |
| Domain integration | Adapters and host APIs |
| Infrastructure | Files, network, storage, telemetry, secrets |

It is not mandatory to have a separate module for every row. What matters is that responsibilities and dependencies are delineated.

## 4. Presentation and Tooling Layer

The presentation layer provides how users interact with the DSL. It should not contain its own grammar or business semantics.

Common components:

- Command-line interface.
- IDE plugin.
- Language server.
- Editor integration.
- Documentation browser.
- Configuration UI.
- Debugger and execution inspector.

### 4.1. Command-Line Interface

The CLI accepts commands, options, and file paths, then calls the corresponding compiler or runtime service.

~~~text
dsl parse workflow.dsl
dsl check workflow.dsl
dsl run workflow.dsl
dsl explain workflow.dsl
~~~

The CLI should not parse the grammar in its own separate way. It should invoke the same language frontend used by the IDE or build tool.

### 4.2. Language Server

The language server provides diagnostics, completion, hover, symbol navigation, and formatting. It can reuse the parser and semantic model.

### 4.3. Diagnostics Presentation

Core layers produce diagnostics with source spans, codes, and messages. The presentation layer decides whether to render them as terminal text, editor underlines, or reports.

### 4.4. Debugger

The debugger uses execution metadata to display breakpoints, variables, call stacks, and current instructions. The debug UI should not decide runtime semantics on its own.

### 4.5. Dependency Rule

The presentation layer may depend on the core's public API. The core should not depend on CLI or IDE frameworks.

## 5. Language Frontend Layer

The language frontend converts source text into a program structure that downstream layers can process.

~~~text
Source text
    |
    v
Lexer
    |
    v
Token stream
    |
    v
Parser
    |
    v
AST
~~~

### 5.1. Lexer

The lexer recognizes identifiers, keywords, literals, operators, delimiters, and comments. It tracks source positions so the parser and diagnostics can point to exact locations.

### 5.2. Parser

The parser applies the grammar to build an abstract syntax tree. The parser should focus on syntactic structure and not invoke host services or execute expressions.

### 5.3. Abstract Syntax Tree

The AST represents program structure using typed nodes:

~~~text
IfStatement
├── Condition
├── ThenBlock
└── ElseBlock
~~~

The AST should preserve sufficient source spans and node identities to support semantic analysis, diagnostics, and tooling.

### 5.4. Error Recovery

The parser can attempt to continue after errors to report multiple diagnostics in one pass. Recovery must avoid fabricating spurious ASTs that cause the semantic layer to report cascades of confusing errors.

### 5.5. Grammar Ownership

The grammar is the contract of the language. Syntax changes must be versioned and documented.

### 5.6. Frontend Independence

The parser implementation or grammar notation can be replaced as long as the output AST contract is preserved or explicitly versioned.

## 6. Semantic Analysis Layer

A program that parses successfully is not necessarily valid. Semantic analysis checks meaning and constraints beyond the grammar.

Common tasks:

- Name resolution.
- Scope analysis.
- Type checking.
- Overload resolution.
- Constant validation.
- Access control.
- Constraint checking.
- Dependency resolution.
- Import resolution.

### 6.1. Name Resolution

Resolve identifiers to their corresponding declarations, symbols, or host bindings.

### 6.2. Scope Analysis

Verify that variables exist in the current scope, shadowing is valid, and visibility rules are respected.

### 6.3. Type Checking

Check types of expressions, parameters, return values, and assignments.

### 6.4. Constraint Validation

Check conditions such as range, uniqueness, cardinality, or relationships across multiple fields.

### 6.5. Symbol Table

The symbol table stores declarations and metadata shared across name resolution, type checking, and tooling.

### 6.6. Semantic Model

The semantic model can contain resolved symbols, inferred types, constant values, and diagnostics. It is usually richer in information than a purely syntactic AST.

### 6.7. No Execution During Semantic Analysis

Semantic analysis should verify validity. If values depend on runtime or external services, represent those dependencies rather than executing side effects at compile time.

## 7. Intermediate Representation Layer

Intermediate representation (IR) is the intermediate model between the language frontend and execution/code generation.

### 7.1. Why Is IR Needed?

The AST reflects syntax. IR reflects operations or semantics required for execution. IR enables different syntaxes to normalize into the same representation.

### 7.2. AST vs. IR

| AST | IR |
|---|---|
| Close to source syntax | Close to computation |
| Has grammar-based nodes | Has normalized operations |
| Suitable for diagnostics and tooling | Suitable for optimization and execution |
| May retain syntactic sugar | Typically desugared |

### 7.3. Desugaring

Syntactic sugar can be lowered into basic constructs:

~~~text
when condition then action
~~~

This can be lowered into an equivalent conditional IR.

### 7.4. Typed IR

Typed IR attaches types to values and operations. This helps optimizers and code generators select appropriate operations.

### 7.5. Source Mapping

IR should preserve source mappings so runtime errors or debuggers can point back to the original DSL line.

### 7.6. IR Stability

IR is the contract between frontend and backend. If multiple backends share it, IR changes require a compatibility or migration plan.

## 8. Optimization Layer

Optimization improves execution plans or generated code while preserving semantics.

### 8.1. Constant Folding

Compute constant expressions before runtime.

### 8.2. Dead Code Elimination

Remove unreachable branches when the compiler proves it safe.

### 8.3. Common Subexpression Elimination

Reuse results of pure expressions with identical inputs.

### 8.4. Inlining

Replace function calls with expanded bodies where appropriate. Inlining can reduce call overhead but increases code size.

### 8.5. Query Planning

For a query DSL, the optimizer chooses operators, join strategies, filter pushdown, and indexes.

### 8.6. Optimization Correctness

The optimizer must preserve evaluation order, side effects, exceptions, and precision according to DSL semantics.

### 8.7. Optimization Boundary

Optimization should take IR and return optimized IR. It should not mutate the original AST in ways that cause tooling to lose source structure.

## 9. Execution and Code Generation Layer

The execution layer turns IR into runtime behavior.

Options:

- Tree-walking interpreter.
- Bytecode compiler and virtual machine.
- Native code generator.
- Source-to-source compiler.
- Query execution engine.
- Workflow scheduler.

### 9.1. Interpreter

An interpreter evaluates nodes or instructions. It fits DSLs needing flexibility and low compile times.

### 9.2. Bytecode VM

A VM executes standardized instructions. It can cache compiled programs and support multiple runtime backends.

### 9.3. Native Backend

A native backend produces machine code or source code for an external compiler. It can improve throughput but increases build and debugging costs.

### 9.4. Execution Plan

A query or workflow DSL can produce a plan consisting of operators/tasks rather than executing the AST directly.

### 9.5. Execution Result

The execution layer should return results or errors under a clear contract. The presentation layer decides how to display them; domain adapters convert results if needed.

### 9.6. Backend Independence

If the IR is stable, you can replace an interpreter with a VM or add new backends without changing the parser.

## 10. Runtime Services Layer

Runtime services provide shared infrastructure for the execution engine.

Components may include:

- Execution context.
- Variable environment.
- State store.
- Scheduler.
- Cancellation.
- Resource manager.
- Clock and random provider.
- Logging and tracing.
- Quota and execution budget.

### 10.1. Execution Context

The context holds data for a single run such as variables, tenant identity, deadline, correlation ID, and capabilities.

### 10.2. State Management

The state service manages mutable state, transactions, or persistence according to DSL semantics.

### 10.3. Scheduler

The scheduler schedules tasks, parallel execution, and timers. It should not depend on the concrete syntax of a DSL statement.

### 10.4. Cancellation

Cancellation propagates stop requests across execution, host calls, and asynchronous tasks.

### 10.5. Resource Management

The runtime manages lifetimes of connections, streams, files, transactions, and temporary buffers.

### 10.6. Observability

Logging, metrics, and tracing need abstractions so the runtime can work with multiple telemetry backends.

## 11. Domain Integration and Adapter Layer

A DSL typically models a business domain but needs to call existing systems. Adapters convert between the DSL's domain model and host application contracts.

### 11.1. Domain Services

Domain services provide business-meaningful operations such as `calculatePrice`, `approveOrder`, or `reserveInventory`.

### 11.2. Adapters

Adapters convert DSL inputs into host types, call host APIs, and convert outputs or errors back into the DSL.

### 11.3. Anti-Corruption Layer

An anti-corruption layer prevents external system models from leaking into the core domain model. It maps names, types, and errors to DSL semantics.

### 11.4. Port and Adapter

The core defines ports or interfaces. Concrete adapters implement those interfaces for databases, HTTP services, or the host application.

### 11.5. Permission Boundary

Adapters check required capabilities and permissions before performing host operations.

### 11.6. External Failures

Adapters translate timeouts, network failures, or host exceptions into a consistent error model understood by the DSL runtime.

## 12. Infrastructure Layer

Infrastructure contains technical details such as filesystems, network clients, database drivers, secret stores, and telemetry exporters.

### 12.1. Infrastructure Abstraction

The core should use interfaces or ports, without depending directly on a specific database driver or HTTP library.

### 12.2. Configuration

Infrastructure receives configuration from the composition root or host application. Avoid reading global environment variables in every module if that harms testability.

### 12.3. Secret Management

Credentials are resolved from a secret provider and passed only to components that need them.

### 12.4. Observability Backend

Logging or metrics providers can be swapped without modifying the language frontend.

### 12.5. Failure Isolation

Infrastructure adapters need appropriate timeouts, retries, and circuit breakers so external system failures do not destabilize the runtime.

## 13. Dependency Direction

Layered design must specify dependency direction. A common principle places policies and domain models on the inside, and frameworks and infrastructure on the outside.

~~~text
Presentation
     |
     v
Application services
     |
     v
Core language and domain
     ^
     |
Ports / interfaces
     ^
     |
Infrastructure adapters
~~~

The diagram shows external adapters implementing ports defined by the core. Framework details should not be imported back into the core.

### 13.1. Dependency Rule

Inner layers should not know about outer layers. The core can define interfaces for persistence or host functions; infrastructure supplies implementations.

### 13.2. Compile-Time Dependencies

Dependency direction can be enforced through the module graph and visibility rules. The build system can forbid core modules from importing presentation or infrastructure implementation packages.

### 13.3. Runtime Dependencies

Runtime dependencies can be supplied via constructor injection, registries, or a composition root. Avoid using global service locators everywhere if they hide dependencies.

### 13.4. Circular Dependencies

Circular dependencies between modules usually indicate poorly separated responsibilities. Interfaces can be extracted into a core module or a shared contract module.

### 13.5. Dependency Inversion

High-level modules define the abstractions they need. Low-level modules implement those abstractions. This enables swapping databases, HTTP clients, or host APIs without changing business logic.

## 14. Contracts Between Layers

Layer boundaries need clear contracts regarding inputs, outputs, errors, lifecycle, and ownership.

### 14.1. Data Contracts

For example, the parser returns a `ParseResult` containing an AST and diagnostics. The semantic analyzer takes an AST and compilation context and returns a `SemanticModel`.

~~~text
parse(source) -> ParseResult
analyze(parseResult.ast, context) -> SemanticResult
lower(semanticModel) -> IRModule
execute(irModule, runtimeContext) -> ExecutionResult
~~~

### 14.2. Error Contracts

Each layer should represent errors consistently. Parser errors differ from type errors, runtime errors, and infrastructure errors.

### 14.3. Source Location

Source spans should be preserved across layers so diagnostics, debuggers, and traces can link back to source code.

### 14.4. Versioned Contracts

If layers are developed or deployed independently, contracts need versioning. Even within a single process and repository, API compatibility between modules still needs control.

### 14.5. Ownership and Mutability

Contracts must state whether objects are shared or transferred in ownership, whether they are immutable, and who is allowed to mutate state.

## 15. Composition Root and Dependency Injection

The composition root is where the application constructs the object graph and wires implementations to interfaces.

For example:

~~~text
application startup {
    parser = createParser(grammar)
    analyzer = createSemanticAnalyzer(symbolRegistry)
    executor = createExecutor(runtimeServices)
    hostAdapter = createCatalogAdapter(httpClient)

    runtime = createRuntime(executor, hostAdapter)
    cli = createCli(parser, analyzer, runtime)
}
~~~

### 15.1. Constructor Injection

Passing dependencies through constructors makes each module explicitly declare what it requires.

### 15.2. Interface Binding

The composition root selects concrete implementations for interfaces such as `Clock`, `FileStore`, `SecretProvider`, or `DomainPort`.

### 15.3. Environment-Specific Wiring

Development can use in-memory adapters; production uses database or remote service adapters. Core logic still uses the same interfaces.

### 15.4. Avoid Service Locator Sprawl

A global registry gives quick access but hides dependencies and obscures lifecycles. If a registry is used, restrict it to the composition or plugin boundary.

### 15.5. Lifecycle Management

The composition root is responsible for starting and disposing resources such as thread pools, connection pools, and telemetry exporters.

## 16. Data Flow Across Layers

A single compile-and-execute pass can flow through layers as follows:

~~~text
Source file
   |
   v
Lexer and parser
   |
   v
AST + source spans
   |
   v
Semantic model
   |
   v
Typed IR
   |
   v
Optimized IR
   |
   v
Execution engine
   |
   v
Runtime context
   |
   v
Domain adapter
   |
   v
Host application / external service
~~~

### 16.1. Parse Result

The parser produces an AST and syntax diagnostics. It does not need to know about host databases or HTTP endpoints.

### 16.2. Semantic Result

The semantic analyzer adds types, symbol bindings, and validation results.

### 16.3. IR Result

Lowering transforms the semantic model into a representation executable by backends.

### 16.4. Execution Result

The execution engine returns a value, state transition, or structured error.

### 16.5. Presentation Result

The CLI or IDE turns diagnostics and execution results into user-appropriate output.

## 17. Cross-Layer Error Handling

Errors must be categorized and propagated without losing context.

### 17.1. Syntax Errors

Arise in the lexer/parser, such as invalid tokens or missing delimiters.

### 17.2. Semantic Errors

Arise when names, types, scopes, or constraints are invalid.

### 17.3. Compilation Errors

Arise when lowering, optimization, or code generation cannot produce valid output.

### 17.4. Runtime Errors

Arise during execution, such as division by zero, timeouts, or exceeded execution budgets.

### 17.5. Domain Errors

Adapters or domain services may return business errors such as order not eligible. These must be distinguished from technical errors.

### 17.6. Infrastructure Errors

Database unavailability, network timeouts, or credential failures should preserve their error category so callers can retry or report properly.

### 17.7. Error Mapping

Do not collapse all exceptions into a generic message. Mapping must preserve error codes, source locations, correlation IDs, and safe root causes.

## 18. Configuration and Extensions by Layer

Each layer should only receive configuration belonging to its responsibility.

### 18.1. Frontend Configuration

May include language version, grammar options, parser limits, and import paths.

### 18.2. Semantic Configuration

May include strictness, type inference mode, allowed capabilities, and validation policies.

### 18.3. Execution Configuration

May include interpreter mode, instruction budget, optimization level, and concurrency limits.

### 18.4. Runtime Configuration

May include scheduler, cache size, timeout, memory quota, and telemetry.

### 18.5. Infrastructure Configuration

May include endpoints, database connections, credential providers, and network policies.

### 18.6. Extension Points

Extensions should attach to the appropriate layer. Parser extensions add grammar; semantic extensions add types or validation; runtime adapters add host operations.

### 18.7. Plugin Isolation

Plugins should not directly access internal state of every layer. Use an extension API with clear versioning and capabilities.

## 19. Layered Architecture Styles

No single layered diagram fits every DSL. Layered architecture can be combined with hexagonal architecture, clean architecture, or a compiler pipeline.

### 19.1. Traditional Layered Architecture

Layers are stacked by responsibility and typically call the layer directly below:

~~~text
Presentation
    |
Application
    |
Domain
    |
Infrastructure
~~~

This model is easy to understand and suits moderate systems. Avoid letting the domain depend directly on infrastructure if you want to keep the domain independent.

### 19.2. Hexagonal Architecture

The core sits at the center and communicates externally through ports. Adapters implement those ports.

~~~text
        CLI adapter
             |
             v
Database --> Core DSL <-- Host API
             ^
             |
        IDE adapter
~~~

This model suits DSLs with multiple interaction modes or multiple backends.

### 19.3. Clean Architecture

Inner policies do not depend on outer frameworks. Dependency inversion keeps domain and application logic decoupled from databases, web frameworks, or UIs.

### 19.4. Compiler Pipeline

A compiler pipeline models sequential transformation stages:

~~~text
Source
  |
  v
AST
  |
  v
Typed AST
  |
  v
IR
  |
  v
Optimized IR
  |
  v
Backend output
~~~

Pipelines are particularly well suited for language frontends and code generation.

### 19.5. Choosing and Combining Models

You can use a compiler pipeline inside the core, hexagonal boundaries for host integration, and layered presentation for CLI/IDE. Architecture should reflect actual dependencies rather than forcing every component into a single diagram.

## 20. Modularization and Package Structure

Layers are only useful when source code is organized to reflect boundaries.

Example module structure:

~~~text
dsl-platform/
├── language-api/
├── language-frontend/
├── semantic/
├── ir/
├── optimizer/
├── execution/
├── runtime-core/
├── domain-adapters/
├── infrastructure/
├── cli/
└── ide-support/
~~~

### 20.1. Cohesion

A module should focus on a group of related responsibilities. Components that usually change together can belong to the same module.

### 20.2. Coupling

Reduce coupling through interfaces, immutable models, and data contracts. Avoid importing internal classes across modules.

### 20.3. API Surface

A smaller public API is easier to maintain. Only export types and services required by consumers.

### 20.4. Package by Layer vs. Package by Feature

Package by layer groups code by technical role such as parser, runtime, and adapter. Package by feature groups code by domain such as order, pricing, or inventory.

A system can use package by layer for the compiler core and package by feature for domain modules.

### 20.5. Module Ownership

Each module should have an owner, README or API documentation, and rules for contract changes.

## 21. Cross-Cutting Concerns

Some concerns span multiple layers but should not be implemented scattershot.

### 21.1. Logging

The core can emit structured events through a logging abstraction. Adapters select concrete loggers.

### 21.2. Metrics

Metric names and semantics should be stable. Backend exporters belong to infrastructure.

### 21.3. Tracing

Correlation IDs and trace contexts should propagate across parsing, compilation, execution, and host calls when investigation is needed.

### 21.4. Security

Authentication can sit at the presentation or host boundary; authorization and capabilities must be checked where actions are executed.

### 21.5. Validation

Validation can occur at syntax, semantic, configuration, and runtime layers. Each layer checks conditions suited to the information it owns.

### 21.6. Caching

Caches should have clear owners and scopes: parse cache, compiled program cache, metadata cache, or domain cache. Avoid a single global cache without clear invalidation.

### 21.7. Localization

The core should generate diagnostic codes and structured arguments; the presentation layer selects the language and renders messages.

## 22. Testing by Layer

Layered design makes it practical to test individual parts and verify contracts between them.

### 22.1. Lexer Tests

Test tokens, literals, comments, source positions, and lexical errors.

### 22.2. Parser Tests

Verify valid source produces the expected AST; invalid source produces appropriate diagnostics.

### 22.3. Semantic Tests

Use AST or source fixtures to test types, scopes, resolution, and constraints.

### 22.4. IR Tests

Verify lowering generates correct operations and source mappings.

### 22.5. Optimizer Tests

Compare semantics before and after optimization, including side effects and error behavior.

### 22.6. Execution Tests

Run IR with controlled runtime contexts and check results, state transitions, or errors.

### 22.7. Adapter Contract Tests

Verify adapters implement interfaces properly, convert types, and map errors accurately.

### 22.8. Integration Tests

Test the full flow from source to host APIs using test dependencies or sandboxes.

### 22.9. Architecture Tests

Check module dependencies to prevent presentation from importing infrastructure implementations or core from depending on frameworks.

## 23. End-to-End Example: Order Processing DSL

Suppose a DSL describes an order processing workflow:

~~~text
workflow ApproveOrder {
    input order: Order

    validate order

    if order.total >= 1000 {
        requireApproval("manager")
    }

    reserveInventory(order)
    createShipment(order)
}
~~~

A layered architecture processing this program:

### 23.1. Presentation

The CLI or IDE receives the workflow file and displays diagnostics.

### 23.2. Frontend

The lexer and parser turn source into an AST containing the workflow, `validate`, `if`, and function calls.

### 23.3. Semantic Analysis

The analyzer checks the `Order` type, the `total` field, function signatures, and permission to call `reserveInventory`.

### 23.4. IR

The workflow is lowered into sequence operations, branches, and resolved host calls.

### 23.5. Execution

The runtime evaluates conditions and orchestrates each step according to workflow semantics.

### 23.6. Domain Adapter

Adapters invoke the order service, inventory service, and shipping service.

### 23.7. Infrastructure

HTTP clients, databases, credentials, logging, and tracing are supplied through infrastructure adapters.

### 23.8. Error Path

If the inventory service times out, the adapter returns a structured error. The runtime applies retry or failure policies. Presentation displays the error code alongside the source location of the corresponding call.

## 24. Example Contracts Between Modules

A semantic analyzer interface might accept an AST and compilation context:

~~~text
interface SemanticAnalyzer {
    analyze(
        ast: ProgramNode,
        context: CompilationContext
    ) -> SemanticResult
}
~~~

An execution backend accepts IR:

~~~text
interface ExecutionBackend {
    execute(
        module: IRModule,
        context: RuntimeContext
    ) -> ExecutionResult
}
~~~

Domain port:

~~~text
interface InventoryPort {
    reserve(orderId: OrderId, items: List<Item>)
        -> ReservationResult
}
~~~

Concrete adapters may use HTTP or a database, yet the DSL runtime depends only on the `InventoryPort` contract.

## 25. Layered Design and Versioning

Layers can evolve at different speeds. Versioning preserves compatibility when contracts change.

### 25.1. Language Version

The language version defines the grammar and semantics DSL source adheres to.

### 25.2. IR Version

If IR is persisted as an artifact or sent across process boundaries, schema versioning and migration are required.

### 25.3. Runtime API Version

Host bindings and extension APIs require versioning so plugins know which contracts are supported.

### 25.4. Configuration Schema Version

Configuration may need migration when fields, defaults, or types change.

### 25.5. Compatibility Adapters

Adapters can translate old contracts to new contracts during migration, reducing simultaneous changes across all consumers.

### 25.6. Deprecation

Old APIs should be marked deprecated, provide replacements, and have a clear removal plan.

## 26. Performance in Layered Architecture

Each layer adds a boundary and can introduce overhead. Layering should retain useful abstractions without creating excessive conversions.

### 26.1. Avoid Excessive Copying

AST, semantic model, and IR can share immutable metadata or source buffers instead of copying all data.

### 26.2. Batch Boundary Calls

Adapters should support batching when host APIs can process multiple items in a single request.

### 26.3. Cache Prepared Artifacts

Compiled IR or execution plans can be cached by source and compiler version.

### 26.4. Avoid Repeated Resolution

Name resolution and host function binding should be done ahead of hot execution paths whenever possible.

### 26.5. Profile Before Flattening

Do not merge layers merely because of predicted overhead. Measure latency, allocations, and call frequency before altering boundaries.

### 26.6. Inline Stable Hot Paths

Small, stable calls can be inlined or specialized by the compiler while keeping layer APIs clean.

## 27. Security Boundaries in Layered Architecture

Layering helps isolate permissions and reduce attack surfaces.

### 27.1. Untrusted Source

DSL source is untrusted input if users can upload or edit it. The parser and semantic analyzer must limit size, nesting, and resource usage.

### 27.2. Capability Model

The runtime only provides host operations the program is allowed to use. Do not expose the entire host object graph.

### 27.3. Adapter Authorization

Adapters verify tenant, principal, and capability at the point an action is executed.

### 27.4. Secret Boundary

Secret providers supply credentials only to adapters that need them. The parser, AST, and diagnostics must never hold or print secrets.

### 27.5. Resource Limits

Execution budgets, memory quotas, timeouts, and concurrency limits protect the host application from resource-exhausting programs.

### 27.6. Plugin Trust

Plugins must have verified origins, versions, and permissions. Do not grant plugins default access to internal APIs.

## 28. When to Merge or Split Layers?

Not every DSL needs many modules or multiple processes. The number of layers should match complexity and rate of change.

### 28.1. Small DSL

A simple configuration DSL can keep parser, validator, and configuration model inside one library. Clear internal interfaces should still be maintained.

### 28.2. DSL with Its Own Runtime

When a DSL has state, function calls, concurrency, or resource management, separate the language frontend from the runtime.

### 28.3. DSL with Multiple Hosts

If the same language core runs across multiple host applications, domain adapters and infrastructure should be separated from the core.

### 28.4. DSL with IDE and Tooling

The parser, semantic model, and diagnostics need reusable APIs shared across CLI, IDE, and documentation generators.

### 28.5. Splitting Modules by Change Frequency

If two groups of components usually change independently, have stable contracts, and have different owners, consider splitting modules.

### 28.6. Avoid Over-Layering

Do not create interfaces and modules for every tiny class if they provide no useful boundary. Unnecessary abstraction increases indirection and makes execution flows hard to trace.

## 29. Anti-Patterns in Layered Design

### 29.1. Big Ball of Mud

Parser, semantic analysis, runtime, and host calls sit in one block of code with bidirectional dependencies. Small changes easily cause regressions elsewhere.

### 29.2. Layer Skipping

A presentation component calls a database driver directly, or a parser calls a host API. This bypasses boundaries and mixes responsibilities.

### 29.3. Leaky Abstraction

A higher layer's API forces consumers to understand internal implementation details of a lower layer. The contract fails to hide the complexity it should conceal.

### 29.4. Anemic Core

The core only holds data objects while all policies live in infrastructure or presentation. Business semantics become scattered.

### 29.5. God Service

A single service manages parsing, caching, execution, host integration, and diagnostics. It holds too many responsibilities and becomes a central bottleneck for changes.

### 29.6. Circular Imports

Two modules import each other, making build order, testing, and deployment hard to control.

### 29.7. Shared Mutable Global State

Multiple layers mutate a global registry or singleton state. This causes race conditions and test-order dependencies.

### 29.8. Framework Leakage

The core model contains annotations or types directly tied to a web framework, database driver, or IDE SDK.

### 29.9. Duplicate Semantics

Parser, CLI, and runtime each interpret a rule independently. The same source can be understood differently between tooling and execution.

### 29.10. Abstraction Without Contract

An interface does not specify errors, lifecycle, ownership, or versioning. Consumers still have to know implementation details.

## 30. Principles of Layered Design

When building a DSL, you can apply the following principles:

1. Each layer has an easily explainable group of responsibilities.
2. Public contracts are small and strongly typed.
3. Dependency direction is specified and enforced.
4. The core does not depend on concrete frameworks or infrastructure.
5. The parser does not execute business side effects.
6. Semantic analysis does not call external systems to perform actions.
7. IR is normalized and preserves source mappings.
8. The runtime does not depend on presentation.
9. Host integration goes through adapters and capability boundaries.
10. The error model preserves source locations and necessary causes.
11. Configuration and lifecycle are wired at the composition root.
12. Each layer has appropriate unit tests and contract tests.
13. Contracts are versioned when consumers can update independently.
14. Modules are split only when boundaries yield real benefits.
15. Performance is measured before merging or removing abstractions.

## 31. Example Package Structure and Dependency Rules

A DSL project can be organized as:

~~~text
com.example.dsl
├── api
│   ├── LanguageService
│   ├── CompilationResult
│   └── ExecutionRequest
├── frontend
│   ├── lexer
│   ├── parser
│   └── ast
├── semantic
│   ├── resolver
│   ├── typecheck
│   └── validation
├── ir
│   ├── model
│   └── lowering
├── optimizer
├── runtime
│   ├── interpreter
│   ├── context
│   └── scheduler
├── domain
│   └── ports
├── adapters
│   ├── http
│   └── database
├── infrastructure
└── cli
~~~

Conceptual dependency rules:

~~~text
cli -> api
api -> frontend, semantic, runtime
frontend -> language model
semantic -> language model
runtime -> ir, domain ports
adapters -> domain ports
infrastructure -> adapters
~~~

Actual details may vary. What matters is that the frontend does not need to import database adapters and domain ports do not depend on concrete implementations.

## 32. Process for Designing a Layered Architecture

A process can follow these steps:

1. Identify DSL use cases and consumer types.
2. List responsibilities from source parsing to host integration.
3. Define data models flowing through each stage.
4. Draw the dependency graph and mark boundaries.
5. Define public contracts for each boundary.
6. Decide where to place domain policies and infrastructure details.
7. Design the composition root and lifecycle.
8. Create tests for each layer and contract.
9. Enforce module dependencies with tooling.
10. Measure performance on realistic flows.
11. Adjust the number of layers based on change frequency and operational cost.

### 32.1. Start from Data Flow

Tracing a DSL file from source to result usually reveals natural boundaries better than starting by creating packages.

### 32.2. Start from Dependencies

List which components need to call which. If a core component must import a framework, check whether you can invert the dependency via an interface.

### 32.3. Test Typical Changes

Simulate common changes: adding syntax, adding a type, replacing the interpreter, adding a host adapter, or changing the database. A good architecture keeps changes localized to the relevant layer.

### 32.4. Check Failure Paths

Trace the path of parse errors, type errors, runtime errors, and host failures. If errors lose source locations or turn into generic exceptions, the contract needs improvement.

## 33. Key Takeaways

- Layered design separates a DSL into layers with clear responsibilities and contracts.
- Common layers include presentation, frontend, semantic analysis, IR, optimization, execution, runtime services, domain adapters, and infrastructure.
- AST reflects syntax; semantic model adds symbols/types; IR normalizes computation for backends.
- Presentation depends on the core API; the core should not depend on CLI, IDE, or frameworks.
- Domain adapters convert between DSL models and host contracts.
- Dependency inversion lets the core define ports while infrastructure supplies implementations.
- The composition root wires dependencies and manages lifecycles.
- Source locations and structured errors must be preserved across layers.
- Layer boundaries must specify data contracts, error contracts, ownership, and versioning.
- Testing can be divided into lexer, parser, semantic, IR, optimizer, execution, adapter, and integration tests.
- Layered, hexagonal, clean architecture, and compiler pipeline styles can be combined.
- Over-layering creates indirection; under-layering creates coupling.
- Security boundaries must restrict host capabilities, secrets, and resource usage.
- Architecture should be verified through data flow, dependency graphs, and realistic changes.

## 34. Self-Check Questions

1. What is layered design, and what problems does it solve when building a DSL?
2. Distinguish between layer, module, component, service, and adapter.
3. What are the main layers typically found in a DSL compiler/runtime?
4. Why should the presentation layer not depend directly on infrastructure?
5. What are the responsibilities of the lexer, parser, and AST?
6. How does semantic analysis differ from parsing?
7. How do AST and IR differ in purpose and level of abstraction?
8. Why should an optimizer operate on IR rather than mutating the original AST?
9. What functions do runtime services provide to the execution engine?
10. How do domain adapters and an anti-corruption layer isolate host APIs?
11. How are dependency inversion and dependency direction applied?
12. What role does the composition root play in dependency injection and lifecycle?
13. How should a layer contract describe inputs, outputs, errors, and ownership?
14. How do you preserve source locations across lowering and execution?
15. Distinguish between layered architecture, hexagonal architecture, and a compiler pipeline.
16. What anti-patterns commonly appear when designing a layered DSL?
17. How do you test each layer individually and verify dependency rules?
18. When should layers be merged, and when should modules be split?
19. Describe the data flow from a DSL file to a host API call.
20. Propose a layered architecture for a workflow DSL with CLI, IDE, runtime, and multiple domain adapters.
