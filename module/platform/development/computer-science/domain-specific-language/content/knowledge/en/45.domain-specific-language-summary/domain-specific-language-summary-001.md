# Concept Map

A **Domain-Specific Language (DSL)** is a language designed to describe a specific domain or group of tasks. A DSL provides vocabulary, structure, and semantics tailored to the domain, helping users express intent at a higher level of abstraction than calling APIs directly or writing general-purpose code.

A **concept map** presents the core concepts and the relationships between them. For a DSL, the map provides a view of the entire ecosystem, from the domain model, syntax, and semantics to the parser, compiler, runtime, host integration, versioning, and tooling.

~~~text
                         DOMAIN
                           |
                           v
                    Domain Model
                           |
                           v
                     DSL Language
                   /       |       \
                  v        v        v
              Syntax   Semantics  Type System
                  \        |        /
                   \       v       /
                    Language Frontend
                    Lexer -> Parser
                           |
                           v
                          AST
                           |
                           v
                   Semantic Analysis
                           |
                           v
                          IR
                           |
                  Optimization / Planning
                           |
                           v
                 Execution / Code Generation
                           |
                           v
                       Runtime
                           |
                           v
                  Domain Adapters / Host
                           |
                           v
                  External Systems

      Tooling <------> Language Core <------> Documentation
                           |
                           v
             Versioning / Migration / Governance
~~~

This map illustrates conceptual relationships; not every DSL is required to have every component or be implemented strictly as a single pipeline. A small configuration DSL may only parse and validate; an executable DSL may need a compiler, IR, and runtime; an integration DSL may need adapters, a workflow engine, and tooling.

## 1. DSL and domain

The domain is the subject area that the DSL aims to describe. A domain can be pricing, order processing, data querying, workflows, infrastructure configuration, testing, or software deployment.

### 1.1. Domain model

The domain model describes concepts, objects, attributes, relationships, and business rules in that domain.

Example commerce domain:

~~~text
Customer
Order
OrderItem
Product
Price
Discount
Payment
Shipment
~~~

An order DSL can use these concepts directly:

~~~text
order "ORD-1001" {
    customer = customer("C-42")
    item("BOOK-1", quantity = 2)
    applyDiscount("MEMBER")
}
~~~

### 1.2. Ubiquitous language

Ubiquitous language is the shared vocabulary among domain experts, developers, and DSL users. Construct names should reflect business language rather than internal technical details.

### 1.3. Domain boundary

The domain boundary defines which parts the DSL is responsible for describing. A pricing DSL may decide prices without necessarily managing payments or shipping.

### 1.4. Abstraction level

A DSL should express intent at an appropriate level. If users have to write too many technical operations, the DSL does not yet provide a sufficiently useful abstraction. If the DSL hides all details and does not allow control over important cases, the abstraction may be too high.

### 1.5. Domain-specific and general-purpose

General-purpose languages have a broad scope of use. A DSL focuses on a single domain and typically has specialized vocabulary, types, and constructs. A DSL can be embedded in a general-purpose language or implemented as a standalone language.

## 2. Goals and types of DSLs

DSLs can be classified by their purpose and execution approach.

| DSL Type | Purpose | Example |
|---|---|---|
| Declarative | Describe the desired state or result | Infrastructure configuration |
| Imperative | Describe execution steps | Workflow script |
| Query | Query and transform data | Data query |
| Rule | Describe conditions and actions | Eligibility rules |
| Configuration | Declare parameters and resources | Service configuration |
| Build | Describe tasks and dependencies | Build pipeline |
| Template | Generate text or documents | Report template |
| Testing | Describe scenarios and assertions | Test specification |

### 2.1. Declarative

The author describes what they want to achieve; the engine decides how to execute it.

~~~text
service "catalog" {
    replicas = 3
    public = true
}
~~~

### 2.2. Imperative

The author describes the sequence of operations:

~~~text
step createDatabase
step migrateSchema
step startService
~~~

### 2.3. Hybrid DSL

A DSL can combine declarations and control flow. It is necessary to clearly define which parts describe state and which parts produce side effects.

### 2.4. Embedded and standalone

An embedded DSL uses the syntax or host language to express the domain. A standalone DSL has its own lexer/parser and tooling. The choice affects compiler complexity, editor experience, and integration capability.

## 3. Language design: syntax, semantics, and types

A DSL is not just a set of keywords. The language needs syntax, semantics, and a type system with consistent relationships.

~~~text
Language Design
├── Syntax
│   ├── Tokens
│   ├── Grammar
│   ├── Statements
│   └── Expressions
├── Semantics
│   ├── Evaluation order
│   ├── Scope
│   ├── State
│   └── Side effects
└── Type System
    ├── Primitive types
    ├── Domain types
    ├── Collections
    └── Conversion rules
~~~

### 3.1. Syntax

Syntax specifies how source code is written: keywords, identifiers, literals, expressions, statements, blocks, and grammar.

### 3.2. Semantics

Semantics specifies what the source code means and what the runtime must do. The same syntax can have different behavior if the semantics differ.

### 3.3. Type system

The type system specifies value types, valid operations, conversions, and how type errors are checked.

### 3.4. Scope and binding

Scope determines where a symbol can be accessed. Binding associates an identifier with a declaration, value, or function.

### 3.5. Evaluation order

Evaluation order specifies the order in which expressions and side effects are evaluated. It needs to be clear so the compiler can optimize without changing behavior.

### 3.6. Error semantics

The language needs to specify how parse errors, type errors, validation errors, and runtime errors are represented and propagated.

## 4. Language frontend

The frontend converts source code into a structured representation.

~~~text
Source
  |
  v
Lexer
  |
  v
Tokens
  |
  v
Parser
  |
  v
AST
~~~

### 4.1. Lexer

The lexer recognizes tokens and source positions.

### 4.2. Parser

The parser applies the grammar to build an AST.

### 4.3. AST

The AST represents the syntactic structure as typed nodes. The AST should preserve source spans so diagnostics and tooling can point to the exact location.

### 4.4. Error recovery

The parser can continue after an error to report multiple diagnostics, especially in an editor.

### 4.5. Parser reuse

The CLI, IDE, and compiler should share the same frontend to avoid syntax discrepancies.

## 5. Semantic analysis

Semantic analysis determines whether a program has valid meaning in its context.

~~~text
AST
 |
 v
Name resolution
 |
 v
Scope analysis
 |
 v
Type checking
 |
 v
Constraint validation
 |
 v
Semantic model
~~~

### 5.1. Name resolution

Find the declaration corresponding to an identifier.

### 5.2. Type checking

Check the types of fields, expressions, function arguments, and return values.

### 5.3. Constraint validation

Check ranges, uniqueness, cardinality, and relationships between fields.

### 5.4. Symbol table

Store symbols, types, visibility, and declaration locations.

### 5.5. Semantic model

The semantic model contains resolved information, supporting lowering, execution, completion, and navigation.

### 5.6. Static and runtime validation

Static validation checks what can be known before running. Runtime validation checks conditions that depend on inputs, the environment, or external systems.

## 6. Intermediate representation and optimization

An IR is an intermediate model used to normalize a program before execution or code generation.

~~~text
AST
 |
 v
Lowering / Desugaring
 |
 v
Typed IR
 |
 v
Optimization
 |
 v
Execution Plan / Bytecode / Native Code
~~~

### 6.1. Desugaring

Convert convenience syntax into core constructs with equivalent semantics.

### 6.2. Typed IR

Attach resolved types and bindings to operations.

### 6.3. Optimization

Constant folding, dead code elimination, common subexpression elimination, inlining, or query planning.

### 6.4. Source mapping

Maintain links between IR/instructions and DSL source so debuggers, diagnostics, and traces can point back to the original location.

### 6.5. IR contract

The IR is the contract between the frontend and backend. If it is stored or passed across processes, versioning is required.

## 7. Execution model and runtime

The runtime executes a program that has been parsed, checked, and prepared.

Common strategies:

- Tree-walking interpreter.
- Bytecode virtual machine.
- Native code generation.
- JIT compilation.
- Query execution engine.
- Workflow scheduler.

### 7.1. Execution context

The context holds variables, tenant, deadline, correlation ID, capabilities, and runtime state.

### 7.2. State and lifecycle

The runtime manages state, transactions, resources, cancellation, and cleanup.

### 7.3. Concurrency

The scheduler may support async, parallel execution, queues, and backpressure.

### 7.4. Resource budget

The execution budget limits time, memory, instruction count, recursion depth, or host calls.

### 7.5. Observability

The runtime emits logs, metrics, traces, and structured errors to investigate behavior.

## 8. Host integration and domain adapter

A DSL rarely operates in isolation. It connects to a host application or external systems through adapters and API contracts.

~~~text
DSL Program
    |
    v
Runtime
    |
    v
Domain Port
    |
    v
Adapter
    |
    v
Host Application / Database / API
~~~

### 8.1. Host application

The host application provides the execution environment, services, lifecycle, configuration, and security context for the DSL.

### 8.2. Domain port

A port defines an operation that the domain needs, such as `reserveInventory` or `calculatePrice`.

### 8.3. Adapter

The adapter converts DSL values into host types, calls the API, and maps results or errors back to the runtime.

### 8.4. Anti-corruption layer

A translation layer that prevents models and naming from external systems from leaking into the DSL domain model.

### 8.5. Capability

The runtime only exposes operations that the program is permitted to use. The adapter is an enforcement point for policy and authorization.

### 8.6. Failure handling

Timeouts, network failures, domain rejections, and permission errors must be clearly classified so the runtime can choose to retry, fall back, or fail.

## 9. Architecture and design

A DSL can use multiple architectural patterns:

~~~text
Presentation
    |
Application services
    |
Core language / domain
    ^
Ports and interfaces
    ^
Infrastructure adapters
~~~

### 9.1. Layered architecture

Separate presentation, application, domain, and infrastructure by responsibility.

### 9.2. Hexagonal architecture

The core communicates with the outside through ports; adapters implement those ports.

### 9.3. Compiler pipeline

Split processing into lexer, parser, semantic analysis, IR, optimization, and backend.

### 9.4. Dependency inversion

The core defines the abstractions it needs. Infrastructure provides implementations without forcing the core to depend on a framework.

### 9.5. Composition root

The composition root wires together the parser, analyzer, runtime, adapters, and infrastructure implementations, while also managing lifecycle.

### 9.6. Design trade-offs

Separating many layers improves independence and testability but increases indirection. Merging layers reduces ceremony but can increase coupling. The number of layers should fit the scale and rate of change.

## 10. Versioning and migration

A DSL and the systems using it change over time. Versioning helps identify which contract is in use and how to transition safely.

### 10.1. Language version

Determines the grammar and semantics applied to the source.

### 10.2. Compiler and runtime version

The compiler/runtime version determines implementation, optimization, and host API behavior.

### 10.3. Module and dependency version

Importing packages or extensions requires clear version constraints and dependency resolution.

### 10.4. Configuration schema version

Configuration schemas may change fields, types, or defaults. A migration path is needed for old configurations.

### 10.5. Deprecation

Deprecated constructs should indicate `since`, `replacement`, and the planned removal version if determined.

### 10.6. Compatibility

A compatibility matrix describes which compiler, runtime, plugin, and module versions can be combined.

### 10.7. Expand-and-contract

Data migration typically adds the new schema first, migrates consumers and data, and only then removes the old schema.

## 11. Feature flags and rollout

Feature flags control behavior at runtime and help decouple deployment from release.

### 11.1. Boolean and multi-variant

A flag can return enabled/disabled or one of several variants.

### 11.2. Targeting

Flags can apply by environment, tenant, user, region, or trusted attributes.

### 11.3. Percentage rollout

Stable identity and deterministic bucketing ensure a subject keeps the same assignment.

### 11.4. Kill switch

A kill switch allows quickly turning off a failing feature or dependency. Safe defaults and a reliable propagation path are needed.

### 11.5. Migration flag

Flags can switch read/write paths between old and new implementations, supporting shadow reads, dual writes, and cutover.

### 11.6. Lifecycle

Flags need an owner, category, review date, audit history, and cleanup after rollout to avoid flag debt.

## 12. Tooling and developer experience

Tooling helps users create, check, understand, and maintain DSL programs.

~~~text
Developer Tooling
├── CLI
├── Syntax highlighting
├── Language server
│   ├── Completion
│   ├── Hover
│   ├── Diagnostics
│   └── Navigation
├── Formatter / Linter
├── Refactoring
├── Debugger
└── Documentation tools
~~~

### 12.1. CLI

The CLI provides parse, check, compile, run, format, and inspect commands with stable exit codes.

### 12.2. Language server

The language server supports completion, hover, rename, navigation, and diagnostics.

### 12.3. Formatter and linter

The formatter standardizes presentation. The linter detects style, correctness, performance, or security issues.

### 12.4. Debugger

The debugger uses source maps and execution metadata to display breakpoints, variables, call stacks, and traces.

### 12.5. Shared language core

The CLI, IDE, and compiler should share the same parser and semantic model to preserve consistency.

### 12.6. Incremental analysis

Document versioning, caching, dependency invalidation, and cancellation help tooling respond quickly in large workspaces.

### 12.7. Quality dimensions

Tooling is evaluated across correctness, responsiveness, reliability, discoverability, compatibility, accessibility, and maintainability.

## 13. Documentation and knowledge model

Documentation helps users understand and look up the DSL.

### 13.1. Tutorial

Guides newcomers through completing a task step by step.

### 13.2. How-to

Guides users in solving a specific problem.

### 13.3. Explanation

Explains concepts, rationale, and design trade-offs.

### 13.4. Reference

Precisely describes syntax, fields, types, functions, defaults, constraints, and runtime behavior.

### 13.5. Examples

Examples should be runnable, tagged with the right DSL version, and illustrate a concept clearly.

### 13.6. Documentation as code

Documentation is version-controlled, reviewed, and released alongside compiler/runtime releases.

### 13.7. Generated documentation

Grammar and symbol metadata can generate syntax tables or API signatures; semantics and examples still require editorial content.

## 14. Quality, performance, and operations

A good DSL must be evaluated across its entire lifecycle, not just when parsing succeeds.

### 14.1. Correctness

Syntax, semantics, type checking, and runtime behavior must be consistent.

### 14.2. Performance

Measure parse time, compile time, execution latency, throughput, memory, allocation, and tail latency.

### 14.3. Reliability

Handle errors, timeouts, cancellation, retries, recovery, and dependency failures.

### 14.4. Observability

Structured logs, metrics, traces, source mapping, and correlation IDs help investigate behavior.

### 14.5. Security

Input validation, capability boundaries, authorization, secret handling, plugin trust, and resource quotas protect the host.

### 14.6. Maintainability

Layer boundaries, API contracts, testability, documentation, and versioning help the system evolve sustainably.

### 14.7. Governance

Owners, change approval, deprecation, audits, and compatibility policies help manage the DSL when used by multiple teams.

## 15. Testing and quality gates

Testing verifies each layer and the entire path from source to result.

~~~text
Lexer tests
    |
Parser tests
    |
Semantic tests
    |
IR / optimizer tests
    |
Execution tests
    |
Adapter contract tests
    |
Integration / end-to-end tests
~~~

### 15.1. Lexer and parser tests

Verify tokens, grammar, source spans, valid syntax, and error recovery.

### 15.2. Semantic tests

Verify name resolution, scope, types, constraints, and diagnostics.

### 15.3. IR and optimizer tests

Verify lowering, source mapping, and that optimizations preserve semantics.

### 15.4. Runtime tests

Verify results, state transitions, error propagation, cancellation, and resource cleanup.

### 15.5. Adapter contract tests

Verify type mapping, authorization, timeouts, retries, and external failures.

### 15.6. Tooling tests

Verify completion, formatter, diagnostics, protocol lifecycle, and large workspaces.

### 15.7. Compatibility tests

Verify old source/configs against new compilers/runtimes and migration paths.

### 15.8. Quality gates

CI can run format checks, static analysis, compilation, tests, dependency checks, and policy validation before release.

## 16. An end-to-end example

Suppose we build a DSL for an order approval workflow.

### 16.1. Domain

The domain includes Order, Customer, Item, Amount, RiskLevel, and Approval.

### 16.2. DSL Source

~~~text
workflow ApproveOrder {
    input order: Order

    validate order

    if order.total >= 1000 {
        requireApproval("manager")
    }

    if order.customer.risk == HIGH {
        reject("HIGH_RISK")
    } else {
        reserveInventory(order)
        approve(order)
    }
}
~~~

### 16.3. Frontend

The lexer produces tokens; the parser produces an AST containing `workflow`, `input`, `validate`, `if`, and function calls.

### 16.4. Semantic analysis

The analyzer checks the `Order` type, the `total` field, function signatures, and permission to call `reserveInventory`.

### 16.5. IR

The workflow is lowered into an operation sequence, branches, and resolved host calls.

### 16.6. Runtime

The runtime creates an execution context, evaluates conditions, and orchestrates operations.

### 16.7. Domain adapter

The adapter calls the inventory service and approval service, mapping responses into DSL values or structured errors.

### 16.8. Tooling

The IDE provides completion for `Order` fields, hover for functions, diagnostics for type mismatches, and navigation to declarations.

### 16.9. Versioning

When the `Order` schema changes, the compiler can support the new version while the adapter or migration layer converts legacy data.

### 16.10. Observability

Traces link source locations, workflow execution IDs, host calls, and error codes to investigate an approval run.

## 17. Concept relationship map

The following table summarizes relationships between groups of concepts.

| Concept A | Relationship | Concept B |
|---|---|---|
| Domain model | Provides vocabulary for | DSL |
| Syntax | Specifies the form of | Source |
| Semantics | Specifies the meaning of | Construct |
| Type system | Constrains values and operations of | Expression |
| Parser | Converts source into | AST |
| Semantic analyzer | Adds types and symbols to | AST |
| Lowering | Converts semantic model into | IR |
| Optimizer | Transforms while preserving semantics | IR |
| Backend | Executes or generates code from | IR |
| Runtime | Manages execution and resources of | Program |
| Adapter | Connects domain contracts to | Host API |
| Tooling | Supports writing and understanding | DSL source |
| Documentation | Explains contracts of | Language/API |
| Versioning | Manages changes to | Syntax/IR/API/config |
| Migration | Transitions from contract or data model | Old to new |
| Governance | Controls changes and responsibilities of | DSL ecosystem |

## 18. Decision map when designing a DSL

When starting or extending a DSL, the following questions can guide architectural decisions:

~~~text
Is the domain clear yet?
      |
      v
Declarative only or executable?
      |
      v
Embedded or standalone?
      |
      v
What are the grammar and type model?
      |
      v
What level of semantic analysis is needed?
      |
      v
Is an AST enough or is an IR needed?
      |
      v
Interpreter, VM, or code generation?
      |
      v
Which adapters for host integration?
      |
      v
Which workflows must tooling support?
      |
      v
How will versioning, migration, and governance work?
~~~

### 18.1. Choosing compiler depth

Small configuration DSLs may only need a parser and validator. DSLs with expressions or control flow need semantic analysis. DSLs with optimizations or multiple backends typically need an IR.

### 18.2. Choosing the runtime

If programs only describe state, a configuration model can be produced. If programs have behavior, an interpreter, VM, or execution engine is needed.

### 18.3. Choosing integration boundaries

If the DSL calls multiple systems, define domain ports and adapters before putting host objects directly into the language core.

### 18.4. Choosing tooling scope

Start with diagnostics, a formatter, and a CLI; expand to a language server, debugger, and refactoring based on user needs.

### 18.5. Choosing a versioning policy

Define language versions, runtime compatibility, deprecation periods, and migration processes before the DSL has many consumers.

## 19. General trade-offs

DSL design always involves trade-offs. A concept map helps show how a decision at one layer can affect other layers.

| Decision | Benefit | Cost or risk |
|---|---|---|
| Simple syntax | Easy to learn and read | May limit expressiveness |
| Strong type system | Catches errors early | Increases compiler complexity |
| Standalone DSL | Full control over syntax/tooling | Must build parser and ecosystem |
| Embedded DSL | Reuses host language | Constrained by host syntax |
| IR | Optimization and multiple backends | Adds representation and maintenance |
| JIT/native backend | Can increase throughput | Compile cost and complex debugging |
| Plugin system | Extends the domain | Trust boundaries and compatibility |
| Remote configuration | Centralized management | Network dependency and latency |
| Rich tooling | Increases productivity | Development and support cost |
| Strict compatibility | Stable behavior | Slows semantic changes |

### 19.1. Simplicity and expressiveness

The more constructs a language has, the more cases it can express, but the harder it becomes to learn, parse, document, and maintain.

### 19.2. Flexibility and safety

Dynamic extensions increase flexibility but can reduce static checking capabilities and expand the attack surface.

### 19.3. Performance and observability

Optimizations can reduce overhead but make traces harder to understand. Source mappings and diagnostic metadata must be preserved.

### 19.4. Compatibility and evolution

Keeping legacy syntax makes upgrades easier for consumers but creates technical debt. Deprecation and migration need planning.

## 20. Glossary of key concepts

| Term | Brief meaning |
|---|---|
| DSL | Domain-Specific Language |
| Domain model | Conceptual model of the business domain |
| Syntax | Formal rules for source code |
| Semantics | Meaning and behavior of constructs |
| Grammar | Rules for building syntactic structures |
| Lexer | Component that recognizes tokens |
| Parser | Component that builds syntactic structures |
| AST | Abstract Syntax Tree |
| Symbol | Identifier for a declaration or member |
| Scope | Accessibility range of a symbol |
| Type system | Rules for types and operations |
| Semantic analysis | Checking meaning and constraints |
| IR | Intermediate Representation |
| Lowering | Translating a representation to a lower level |
| Optimization | Semantics-preserving transformation |
| Backend | Component that executes or generates code |
| Runtime | Execution environment for programs |
| Adapter | Bridge between contracts and external systems |
| Port | Interface required by the core |
| Tooling | Set of tools supporting development |
| Language server | Language service for editors |
| Diagnostics | Error, warning, and source location information |
| Feature flag | Flag controlling runtime behavior |
| Artifact | Output produced by building or packaging |
| Provenance | Origin and build history of an artifact |
| Migration | Process of transitioning schemas, code, or data |
| Compatibility | Ability of versions to work together |
| Governance | Management of changes and responsibilities |

## 21. Mental checklist when reading a DSL

When encountering a new DSL, you can identify in order:

1. Which domain is being modeled?
2. Who are the DSL users and what tasks do they want to accomplish?
3. How is source organized into files, modules, or projects?
4. What are the main constructs in the syntax and grammar?
5. How are semantics, types, and scope defined?
6. Through what steps does the compiler or interpreter process source?
7. How does the runtime manage state, errors, and resources?
8. How does the DSL call host applications or external systems?
9. How far does tooling support writing, checking, and debugging?
10. How are documentation and references versioned?
11. How are language/API/data changes migrated?
12. Who is responsible for governance, releases, and compatibility?

## 22. Key takeaways

- A DSL is built around the domain model and vocabulary of a specific domain.
- A language requires consistent syntax, semantics, and a type system.
- The frontend converts source into an AST; semantic analysis adds symbols, types, and validation.
- An IR normalizes computation for the optimizer and backend to use.
- The runtime manages execution context, state, concurrency, resources, and errors.
- Adapters connect the DSL domain to the host application and external systems.
- Layered, hexagonal, and compiler pipeline views are architectural perspectives that can be combined.
- Versioning, deprecation, and migration manage changes to the language, runtime, modules, and data.
- Feature flags support controlled rollouts, experiments, kill switches, and migrations.
- Tooling and documentation are part of the ecosystem, not an afterthought after the compiler.
- Testing, performance, security, observability, and governance determine whether a DSL can operate long-term.
- Trade-offs between simplicity, expressiveness, safety, performance, and compatibility must be decided intentionally.

## 23. Self-check questions

1. What is a DSL, and what role does the domain model play in designing its vocabulary?
2. Distinguish between syntax, semantics, and type system.
3. Describe the pipeline from source text through lexer, parser, and AST.
4. What information does semantic analysis add to the AST?
5. Why are an IR and optimization layer needed?
6. How do an interpreter, bytecode VM, JIT, and native backend differ?
7. What roles do runtime context, state, and resource lifecycle play?
8. How do domain ports and adapters connect a DSL to a host application?
9. How can layered architecture and hexagonal architecture be combined?
10. How do language version, runtime version, and module version differ?
11. How do feature flags support rollout and migration?
12. Why should the CLI, IDE, and compiler share the same language core?
13. How does reference documentation differ from tutorials and explanations?
14. What are the important quality dimensions of tooling?
15. How does layered testing help isolate bugs?
16. What security risks need to be controlled in a DSL runtime and plugin system?
17. Describe the relationship between AST, semantic model, IR, and execution backend.
18. Draw a concept map for a workflow DSL with a domain model, compiler, runtime, adapters, and tooling.
19. State the trade-offs between choosing an embedded DSL versus a standalone DSL.
20. Explain how a language version change can impact documentation, tooling, runtime, and migration.
