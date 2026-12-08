# Complete Design Process

Designing a Domain-Specific Language (DSL) is an end-to-end endeavor spanning domain research through implementing the compiler, runtime, developer tools, and long-term operations. A successful DSL does more than just have readable syntax. It must accurately represent domain concepts, have consistent semantics, catch errors early, execute safely, integrate with existing systems, and evolve as requirements change.

A **complete design process** is a structured method for organizing the decisions and activities needed to take a DSL from an idea to a usable, maintainable product. This process combines domain analysis, scoping, designing vocabulary, syntax, type system, semantics, grammar, AST, compiler or interpreter, runtime, security, tooling, testing, documentation, release, and governance.

No single process fits every DSL. A small DSL for evaluating expressions may only need a parser, evaluator, and a narrow API. A DSL describing long-running workflows needs state persistence, event handling, retries, observability, and migration. A query DSL needs a logical plan, optimizer, backend, and semantics compatible with data sources. The process must be tailored to the goals, risks, and complexity of the domain.

This lesson presents the full DSL design lifecycle, the decisions at each stage, how to prototype, choose architecture, design the language, implement the toolchain, and handle security, testing, release, and governance. An end-to-end example of an order-processing DSL illustrates how to connect the steps into a practical plan.

## 1. Defining the problem and goals

The starting point is not picking a parser generator or inventing syntax. First, identify what problem needs to be solved and why a DSL is useful.

### 1.1. Describing the current problem

Find out how users currently do the work:
- Writing code in a general-purpose language.
- Using spreadsheets or forms.
- Editing configuration files.
- Writing queries or scripts.
- Entering rules into a separate tool.
- Performing manual operations.
- Coordinating across multiple systems.

Record concrete pain points such as recurring errors, difficulty verifying changes, long turnaround times, dependence on engineering teams, or difficulty auditing.

### 1.2. Identifying users

DSL authors can be:
- Developers.
- Analysts.
- Domain experts.
- Operators.
- Administrators.
- Integration engineers.
- End users with configuration permissions.

Each group has different skills, vocabulary, and needs. Syntax suitable for developers may not be suitable for business specialists.

### 1.3. Defining measurable goals

Examples:
- Reduce the time to create a rule.
- Enable domain experts to modify policies themselves.
- Catch type errors before deployment.
- Reuse workflows across multiple projects.
- Restrict execution permissions.
- Shorten the time to verify changes.
- Improve auditability.

Goals should have metrics or acceptance criteria to evaluate whether the DSL delivers value.

### 1.4. Knowing when a DSL is not needed

If the problem only involves a few simple configurations, a configuration schema or API may suffice. A DSL carries costs for design, parser, diagnostics, tooling, and documentation. Only build one when expressiveness and control bring benefits that outweigh the cost.

### 1.5. Writing a problem statement

A good problem statement specifies:
- Who has the problem.
- What task needs to be performed.
- Current difficulties.
- Desired outcome.
- Constraints and assumptions.
- How success will be measured.

## 2. Surveying the domain and domain experts

A DSL must accurately reflect the domain it serves. If the vocabulary is wrong or the modeling is flawed, attractive syntax cannot save the design.

### 2.1. Collecting terminology

Interview domain experts, read business documentation, observe workflows, and collect real-world examples. Create a glossary for entities, events, states, rules, actions, and terms with specialized meanings.

### 2.2. Distinguishing synonyms

A team may use multiple terms for the same concept. Standardize on official names or explicitly document aliases. Avoid letting one term carry multiple unrelated meanings within the same scope.

### 2.3. Identifying entities and value objects

Entities have identity and a lifecycle. Value objects represent typed values and usually have no separate identity.

Example in the order domain:
- `Order` is an entity.
- `OrderItem` can be a child entity or a value object depending on lifecycle.
- `Money` is a value object.
- `Currency` is a type or enum.
- `Address` can be a value object.

### 2.4. Identifying events and commands

A command requests the system to perform an action. An event represents something that has happened. Distinguishing these two helps clarify workflow and integration design.

### 2.5. Identifying states and invariants

State describes the current phase. An invariant is a condition that must always hold true. For example, an order in `PAID` must have a valid payment reference.

### 2.6. Domain workshops

Use concrete examples so experts and developers interpret them together. Ask what happens when data is missing, an actor lacks permission, an event arrives late, or an action fails.

### 2.7. Domain model and ubiquitous language

Create a shared model and use the same vocabulary across the DSL, documentation, code, and discussions. When a domain expert says a term, every component should understand the same meaning.

## 3. Defining DSL scope and boundaries

Do not try to represent the entire domain in the first version.

### 3.1. Choosing core use cases

Choose a set of tasks with high frequency, relatively stable rules, and clear value. Examples:
- Pricing calculation.
- Validation.
- Reporting queries.
- Approval workflows.
- Data mapping.
- Access policies.

### 3.2. Defining non-goals

Explicitly state what the DSL does not solve. For example, a rule DSL is not a general-purpose language, does not allow arbitrary file access, and does not replace the identity system.

### 3.3. Separating capabilities

You can separate:
- Core language.
- Domain library.
- Host API.
- Runtime service.
- IDE tooling.
- Deployment integration.

This separation prevents stuffing every capability into the grammar.

### 3.4. Defining trust boundaries

Who can write source? Who can run it? Which data can be accessed? Are there side effects? What permissions does each user group have? These questions directly shape the architecture and sandbox.

### 3.5. Defining the target environment

Does the DSL run locally, on a server, in a browser, on an embedded device, in the cloud, or across multiple environments? The target affects the runtime, resource model, security, and portability.

### 3.6. Defining the lifecycle

Are programs written once or changed frequently? Do they run for years? Do workflow instances need to survive across multiple releases? Long lifecycles require versioning and migration.

## 4. Building requirements and use cases

Requirements should be concrete and testable.

### 4.1. Functional requirements

Describe what the DSL must express:
- Declare types.
- Write expressions.
- Create rules.
- Query data.
- Declare workflows.
- Invoke actions.
- Generate artifacts.

### 4.2. Non-functional requirements

Include:
- Performance.
- Reliability.
- Security.
- Scalability.
- Portability.
- Usability.
- Observability.
- Maintainability.

### 4.3. Use case specifications

Each use case should include actor, preconditions, inputs, main flow, alternate flows, outputs, and error behavior.

### 4.4. Acceptance criteria

For example: a discount calculation rule must produce deterministic results for boundary values, must not access out-of-scope data, and must emit diagnostics on invalid inputs.

### 4.5. Prioritization

You can categorize into:
- Must have.
- Should have.
- Could have.
- Not in initial release.

Prioritize core semantics and a working vertical slice before expanding syntax.

## 5. Choosing DSL type and execution model

There are many ways to implement a DSL. The choice should be driven by the use cases.

### 5.1. External DSL

An external DSL has its own grammar and source format. It fits when independent syntax, a dedicated parser, and specialized tooling are needed.

### 5.2. Internal DSL

An internal DSL is built on top of a host language. It leverages the host's type system, compiler, and IDE, but its syntax is constrained by the host language.

### 5.3. Declarative DSL

A declarative DSL describes desired results or constraints. The engine decides how to execute them.

### 5.4. Imperative DSL

An imperative DSL describes a sequence of operations or control flow. It fits ordered processes and state mutation.

### 5.5. Hybrid DSL

A DSL can combine domain model declarations, declarative rules, and imperative workflows. Keep boundaries clear so users understand the semantics.

### 5.6. Interpreter

An interpreter directly evaluates the AST or IR. It is easy to start with and flexible, but may incur dispatch overhead.

### 5.7. Compiler

A compiler translates the DSL into bytecode, source code, or target artifacts. It can optimize and catch errors before runtime, but comes with build and compatibility costs.

### 5.8. Hybrid execution

You can interpret during development and compile upon deployment, or compile some parts and interpret others.

## 6. Designing vocabulary and conceptual model

Before writing a grammar, identify the concepts users will see.

### 6.1. Choosing keywords

Keywords should reflect domain language. Use common, consistent words that are unlikely to be confused with the host language.

### 6.2. Naming conventions

Define naming conventions for:
- Types.
- Fields.
- Functions.
- Predicates.
- Rules.
- Events.
- States.
- Modules.
- Constants.

### 6.3. Abstraction level

Decide whether users work at the level of domain operations or primitives. A pricing DSL should let users write `calculateDiscount` rather than forcing them to manage memory or database cursors.

### 6.4. Default behavior

Every default needs clear semantics. For example, does an optional field have a null value or get assigned a default? Does a query without `order by` guarantee ordering?

### 6.5. Error vocabulary

Standardize how parse errors, type errors, validation issues, permission denials, and runtime failures are expressed.

### 6.6. Concept map

You can draw relationships:

~~~text
Domain Type
    |
    v
Expression
    |
    v
Function / Predicate
    |
    v
Rule / Policy / Query
    |
    v
Workflow / Application
~~~

The diagram helps identify which constructs are foundational and which are higher-level abstractions.

## 7. Designing the type system and data model

A type system helps programs express data clearly and catch errors early.

### 7.1. Primitive types

Define `Integer`, `Decimal`, `Boolean`, `String`, `Date`, `Instant`, `Duration`, and other needed types.

### 7.2. Domain types

Create dedicated types like `OrderId`, `CustomerId`, `Money`, `EmailAddress`, and `CurrencyCode`. Dedicated types prevent accidentally passing values with the same underlying representation.

### 7.3. Records and entities

Declare fields, nullability, constraints, identity, and relationships.

### 7.4. Enums and unions

Enums represent a finite set of values. Unions represent one of several forms. A policy is needed when encountering unknown values.

### 7.5. Generics

Generics allow functions and collections to operate over multiple types without losing type safety.

### 7.6. Optional and Result

`Optional` represents a value that may be absent. `Result` represents success or failure. They make composition and error handling explicit.

### 7.7. Numeric semantics

Define precision, scale, overflow, rounding, and conversion. For currency, prefer `Decimal` or a `Money` type with explicit semantics.

### 7.8. Type inference

Decide which parts are inferred and which require annotations. Overly aggressive inference can make diagnostics hard to understand or increase compile time.

### 7.9. Null semantics

Define `null` in expressions, comparisons, collections, queries, and serialization. Avoid differing semantics between the compiler and the database.

## 8. Designing syntax and grammar

Syntax is the surface users write. Grammar describes valid structures.

### 8.1. Choosing notation

You can use:
- Block syntax.
- Expression syntax.
- Indentation-based syntax.
- JSON or YAML-like syntax.
- Fluent API.
- Table-oriented syntax.

Choose based on the domain, readability, and tooling.

### 8.2. Operator precedence

Define precedence and associativity. For example, multiplication has higher precedence than addition.

### 8.3. Statements and expressions

Statements perform actions. Expressions produce values. A clear distinction makes the type checker and control flow simpler.

### 8.4. Grammar modularity

Split the grammar by declarations, expressions, queries, workflows, and policies where appropriate. Avoid giant grammars that are hard to maintain.

### 8.5. Error recovery

The parser should continue after an error to find more diagnostics, without producing bogus AST nodes that trigger confusing cascading errors.

### 8.6. Syntax evolution

Define how to add keywords, operators, and syntax versions. Avoid changing the meaning of old syntax without versioning.

### 8.7. Prototyping syntax

Test syntax with users on real examples. Measure readability, writability, and common mistakes before freezing the grammar.

## 9. Building the parser, AST, and source model

The parser transforms source code into a processable structure.

### 9.1. Lexing

The lexer produces tokens from source. It must handle Unicode, comments, string escapes, number literals, and source locations.

### 9.2. Parsing

The parser checks the grammar and produces a parse tree or AST. Choose a parser generator or hand-written parser based on the grammar and recovery requirements.

### 9.3. AST

The AST should represent language concepts rather than copying the parser framework's raw structure if that creates unnecessary coupling.

### 9.4. Source ranges

Each node should retain a source range so diagnostics, navigation, refactoring, and debuggers can point to the exact location.

### 9.5. Error nodes

The AST can contain error nodes or missing nodes to continue analysis without crashing the entire pipeline.

### 9.6. AST transformations

Optimizers or macro expansion may transform the AST. Source mappings and origin information must be preserved.

### 9.7. Serialization

If the AST or IR is cached, the serialization format needs versioning and validation.

## 10. Semantic analysis and name resolution

Successful parsing does not mean a program is valid.

### 10.1. Symbol table

Create a symbol table for types, variables, functions, modules, rules, and events.

### 10.2. Scope

Define lexical scope, module scope, function scope, and workflow context. Shadowing rules must be clear.

### 10.3. Name resolution

Resolve identifiers to their matching declarations. Diagnostics should point out unresolved or ambiguous names.

### 10.4. Type checking

Check arguments, return types, operators, field access, generic constraints, and conversions.

### 10.5. Semantic validation

Check rules that cannot be fully expressed in the grammar or type system, such as target states existing, transitions being unambiguous, and capabilities being declared.

### 10.6. Dependency analysis

Build a graph across modules, functions, types, rules, and workflows. Detect cycles or invalid dependencies.

### 10.7. Diagnostic model

Diagnostics include a code, severity, message, source range, related locations, and quick fixes if available.

## 11. Defining language semantics

Semantics is the meaning and behavior of programs.

### 11.1. Evaluation order

Specify the evaluation order of expressions, function arguments, branches, and collection operations.

### 11.2. Short-circuiting

Define whether `and`/`or` short-circuit or always evaluate both sides. This matters if expressions can error or have effects.

### 11.3. Function behavior

Define pure functions, async functions, exceptions, and recursion.

### 11.4. Rule behavior

Define first-match, priority, collect-all, or ambiguity errors.

### 11.5. Query semantics

Define null handling, ordering, grouping, collation, pagination, and transaction snapshots.

### 11.6. Workflow semantics

Define event dispatch, guards, transitions, entry/exit actions, timeouts, cancellation, and final states.

### 11.7. Error semantics

Distinguish compile errors, validation errors, business rejections, and technical failures. Determine which errors are recoverable.

### 11.8. Determinism

Identify sources of nondeterminism such as time, randomness, external data, and concurrent execution.

### 11.9. Semantic specification

Write documentation and reference tests for each construct. Avoid letting behavior exist only in the implementation.

## 12. Designing composition and abstraction

Constructs need to compose into larger programs.

### 12.1. Expressions and functions

Build expressions from literals, operators, and functions. Functions have clear input/output types.

### 12.2. Rules and policies

Small rules can be composed into policies with precedence and default behavior.

### 12.3. Queries and pipelines

Sources, filters, joins, grouping, aggregations, and projections form a query plan.

### 12.4. Workflows and sub-workflows

Steps and states can be composed sequentially, in parallel, or conditionally. Parents must receive child completions and failures.

### 12.5. Modules

Modules manage namespaces, public APIs, dependencies, and versions.

### 12.6. Reuse

Create domain-specific libraries while avoiding unnecessary generic abstractions. Components need contracts and examples.

### 12.7. Effect boundaries

Separate pure computation from side-effecting actions. Actions require capabilities, timeouts, retries, and idempotency.

## 13. Designing compiler or interpreter architecture

The execution architecture must support the defined semantics.

### 13.1. Compiler pipeline

A pipeline typically consists of:
1. Load source.
2. Parse.
3. Semantic analysis.
4. Validation.
5. Lower to IR.
6. Optimization.
7. Code generation.
8. Packaging.

### 13.2. Interpreter

An interpreter evaluates the AST or IR directly. It suits prototypes or runtimes that need flexibility.

### 13.3. Intermediate representation

An IR decouples the frontend from the backend, supporting optimization and multiple targets.

### 13.4. Code generation

Targets can be bytecode, host code, SQL, JSON Schema, or workflow definitions. Each target needs semantic mapping and diagnostics when features are unsupported.

### 13.5. Incremental compilation

Cache results by source and dependency versions. Invalidation must be accurate when declarations or dependencies change.

### 13.6. Reproducibility

The same source, compiler, dependencies, and configuration should produce equivalent artifacts according to contract.

### 13.7. Compiler API

Expose a stable API so the CLI, IDE, build plugins, and runtime share the same compiler core.

## 14. Runtime and host integration

The runtime provides context and execution capabilities.

### 14.1. Execution context

The context can contain tenant, actor, locale, clock, correlation ID, and resource budget. Values must come from trusted sources.

### 14.2. Host API

Expose domain-oriented APIs rather than passing the entire service container into the DSL.

### 14.3. Capabilities

Grant specific permissions per execution. The host checks permissions at the time an action executes.

### 14.4. Async and events

Define await, event subscriptions, cancellation, timeouts, and correlation.

### 14.5. Persistence

Long-running workflows need to persist state, context, timers, and retry metadata.

### 14.6. Error mapping

Host exceptions are translated into a safe error model with codes and context.

### 14.7. Runtime versioning

Artifacts must record runtime compatibility. The runtime must know how to load older artifact and context versions.

## 15. Security and sandboxing

Security must be designed from the start if the DSL can run user-supplied code or rules.

### 15.1. Threat model

Identify assets, actors, untrusted inputs, attack paths, and consequences.

### 15.2. Least privilege

Each execution receives only the capabilities it needs.

### 15.3. Sandbox

Restrict filesystem, network, process, CPU, memory, recursion, and output size.

### 15.4. Tenant isolation

Tenant context is provided by the host. Data services enforce tenant scoping and authorization.

### 15.5. Secret handling

Do not expose credentials in DSL source or context unless necessary. Use secret references and host adapters.

### 15.6. Input and output validation

Validate schemas, sizes, ranges, encodings, and invariants at boundaries.

### 15.7. Audit

Log actor, policy version, capability operation, and outcome for sensitive operations.

### 15.8. Supply chain

Pin dependencies, scan for vulnerabilities, and verify licenses and provenance.

## 16. Error handling, observability, and operations

A DSL may compile cleanly and still require tools to investigate runtime failures.

### 16.1. Diagnostics

Diagnostics must have stable codes, source locations, and remediation guidance.

### 16.2. Structured logging

Logs include run ID, stage, component, severity, and correlation context.

### 16.3. Metrics

Measure compile duration, runtime latency, throughput, memory, retries, error rate, and queue depth.

### 16.4. Distributed tracing

Traces link the compiler, host services, databases, and workflow engine.

### 16.5. State dashboards

Workflows should display state, duration, pending events, and failures.

### 16.6. Alerts

Alert on symptoms and impact, with an owner and runbook.

### 16.7. Incident recovery

Define retries, replay, compensation, manual intervention, and recovery.

## 17. Tooling and user experience

Tooling determines whether a DSL is actually pleasant to use.

### 17.1. CLI

The CLI supports `init`, `parse`, `validate`, `format`, `compile`, `test`, `package`, and `deploy`.

### 17.2. IDE integration

Syntax highlighting, completion, navigation, diagnostics, refactoring, and a debugger.

### 17.3. Language Server

A language server enables language intelligence across multiple editors.

### 17.4. Formatter

A formatter standardizes style to reduce debates and diff noise.

### 17.5. Linter

A linter warns about unreadable patterns, deprecated features, and risky configurations.

### 17.6. Debugger

A debugger supports breakpoints, stepping, inspecting values, states, and traces.

### 17.7. Documentation tooling

Generate references from schemas or API metadata where possible. Examples must be re-runnable and tagged with version.

### 17.8. Migration tooling

Provide commands to validate schemas, plan migrations, dry-run, and report results.

## 18. Testing strategy

Tests need to cover the language, compiler, runtime, and integration.

### 18.1. Lexer and parser tests

Test tokens, grammar, precedence, malformed inputs, and error recovery.

### 18.2. Golden tests

Store expected AST, IR, generated code, or diagnostics.

### 18.3. Type checker tests

Test type inference, overloads, generics, nullability, and invalid combinations.

### 18.4. Semantic tests

Test rule precedence, query semantics, workflow transitions, and error behavior.

### 18.5. Property-based tests

Generate inputs to verify invariants and general properties.

### 18.6. Integration tests

Test databases, host APIs, message brokers, identity, and sandboxing.

### 18.7. Conformance tests

If there are multiple backends or runtimes, run the same suite to verify semantics.

### 18.8. Performance tests

Benchmark parsing, compilation, incremental compilation, runtime, queries, and memory.

### 18.9. Security tests

Test capability denials, path traversal, SSRF, resource exhaustion, tenant isolation, and plugin boundaries.

### 18.10. Recovery tests

Test crashes, restarts, retries, duplicate events, timeouts, and instance migration.

## 19. Documentation and developer experience

Documentation is part of language design.

### 19.1. Language reference

Describe grammar, types, operators, scope, evaluation order, and error semantics.

### 19.2. Getting started

Guide installing the toolchain, creating a project, running an example, and debugging the first error.

### 19.3. Domain guide

Explain vocabulary, models, and how to map business requirements into the DSL.

### 19.4. Example library

Include small per-feature examples and complete scenario examples. Each example has inputs and expected outputs.

### 19.5. API reference

Document host functions, capabilities, extensions, and version compatibility.

### 19.6. Troubleshooting

Explain diagnostic codes, common runtime failures, and how to collect logs.

### 19.7. Migration guide

Describe breaking changes, schema mappings, deprecated features, and upgrade paths.

### 19.8. Documentation quality

Examples should be run in CI when possible. Broken docs or outdated syntax can erode user trust.

## 20. Versioning and compatibility

A DSL needs to evolve without unexpectedly breaking users.

### 20.1. Language version

Each artifact or project can declare a language version.

### 20.2. Compiler version

The compiler version is separate from the language version. Multiple compilers can implement the same language specification.

### 20.3. Runtime compatibility

Artifacts must declare runtime requirements or target ABI.

### 20.4. Deprecation

Mark features as deprecated, emit warnings, provide a transition period, and offer migration tools.

### 20.5. Breaking changes

Breaking changes require a new major version or language version, compatibility notes, and tests.

### 20.6. Schema migration

Changes to records, events, APIs, and workflow contexts need migration paths.

### 20.7. Long-running instances

Running instances can pin the old definition or be migrated at safe checkpoints.

### 20.8. Reproducible artifacts

Record dependency versions, compiler version, schema version, and configuration for reproducibility.

## 21. Release and deployment

Releases need to deliver the right artifact to the target environment while maintaining traceability.

### 21.1. Artifact package

Packages contain compiled output, manifest, dependency metadata, source maps, and signatures if needed.

### 21.2. Pre-release validation

Run the parser, type checker, validator, tests, and policy checks.

### 21.3. Environment configuration

Separate DSL source from secrets and environment-specific configuration.

### 21.4. Staged rollout

Deploy to dev, staging, canary, and then production according to policy.

### 21.5. Rollback

Identify the previous artifact, database compatibility, and state recovery. Rolling back an application does not automatically reverse a data migration.

### 21.6. Provenance

Record source revision, build identity, compiler, dependencies, and artifact checksums.

### 21.7. Release notes

Record new features, breaking changes, deprecations, security fixes, and migration instructions.

## 22. Governance and DSL management

When multiple teams use a DSL, a change management process is needed.

### 22.1. Ownership

Assign owners for the language core, domain library, runtime, toolchain, and documentation.

### 22.2. Proposal process

Syntax or semantics changes need a proposal with motivation, alternatives, compatibility, and migration impact.

### 22.3. Review

Domain experts review vocabulary and business meaning. Compiler engineers review grammar and semantics. Security and operations review capabilities and runtime impact.

### 22.4. Extension policy

Specify who is allowed to add functions, plugins, types, and target backends.

### 22.5. Compatibility policy

Define version support windows, deprecation windows, and migration support.

### 22.6. Release cadence

Choose a release schedule and hotfix policy. Avoid changing semantics outside the versioning process.

### 22.7. Telemetry and feedback

Collect feature usage, diagnostic frequencies, and performance data in accordance with privacy policies to prioritize improvements.

## 23. End-to-end example: designing an order-processing DSL

Suppose an organization wants domain experts to declare order-processing rules and workflows without modifying application code every time a policy changes.

### 23.1. Problem statement

Currently, pricing rules, inventory checks, and approvals live across multiple services. Policy changes require code releases and are hard to audit. The goal is to put rules and workflows into a DSL with type safety, versioning, and permission controls.

### 23.2. Domain vocabulary

Key concepts:
- `Order`.
- `Customer`.
- `OrderItem`.
- `Money`.
- `Inventory`.
- `Payment`.
- `Shipment`.
- `Approval`.
- `OrderSubmitted`.
- `PaymentAccepted`.

### 23.3. Data model

~~~text
record Order {
  id: OrderId
  customerId: CustomerId
  items: List<OrderItem>
  total: Money
  status: OrderStatus
}

record OrderItem {
  sku: Sku
  quantity: PositiveInteger
  unitPrice: Money
}
~~~

### 23.4. Pricing function

~~~text
function calculateSubtotal(order: Order): Money {
  return order.items.sum(
    item => item.unitPrice * item.quantity
  )
}
~~~

### 23.5. Validation rules

~~~text
rule orderHasItems {
  require order.items.count() > 0
}

rule orderTotalIsValid {
  require order.total == calculateSubtotal(order)
}
~~~

### 23.6. Workflow

~~~text
workflow orderFulfillment(order: Order) {
  initial state SUBMITTED

  transition SUBMITTED -> VALIDATED
    on validationPassed

  transition VALIDATED -> RESERVED
    on inventoryReserved

  transition RESERVED -> PAYMENT_PENDING
    on paymentRequested

  transition PAYMENT_PENDING -> PAID
    on payment.accepted

  transition PAID -> SHIPPED
    on shipment.dispatched
}
~~~

### 23.7. Host capabilities

The DSL is granted:
- `ReadOrderCapability`.
- `ReserveInventoryCapability`.
- `RequestPaymentCapability`.
- `DispatchShipmentCapability`.

There is no raw database or arbitrary network API.

### 23.8. Compiler pipeline

Source is parsed, symbols are resolved, type-checked, state transitions are validated, lowered to IR, and packaged into a workflow artifact.

### 23.9. Runtime

The runtime receives events, loads instances, evaluates guards, invokes actions via capabilities, persists state, and emits telemetry.

### 23.10. Tooling

Domain experts use an editor with completion, diagnostics, and preview. Developers use the CLI and CI to validate, test, and package.

### 23.11. Testing

Test pricing functions, validation rules, state transitions, duplicate events, payment timeouts, inventory failures, and tenant isolation.

### 23.12. Release

Artifacts record language version, compiler version, schema version, and capability requirements. Deploy to staging, check telemetry, and then roll out to production.

### 23.13. Evolution

When `Order` adds currency and shipping address, create a new schema version, migration plan, and compatibility window. Existing workflow instances continue on their pinned definition or migrate at checkpoints.

## 24. Deliverables to expect after each stage

| Stage | Deliverables |
| --- | --- |
| Discovery | Problem statement, personas, success metrics |
| Domain analysis | Glossary, domain model, workflow map |
| Scope | Use cases, non-goals, trust boundaries |
| Language design | Vocabulary, syntax proposal, semantics |
| Type design | Type catalog, null and numeric rules |
| Compiler design | Grammar, AST, IR, pipeline architecture |
| Runtime design | Execution model, host API, persistence |
| Security | Threat model, capability model, sandbox policy |
| Tooling | CLI, IDE integration, formatter, debugger |
| Testing | Parser, semantic, integration, performance, security suites |
| Documentation | Tutorial, reference, examples, migration guide |
| Release | Artifact manifest, release notes, deployment plan |
| Governance | Ownership, proposal process, compatibility policy |

Deliverables help the team know which decisions are finalized and which parts still need experimentation.

## 25. Implementation roadmap by maturity level

Not every component needs to be implemented at once. You can develop across stages.

### 25.1. Prototype

- One use case.
- Small vocabulary.
- Simple parser.
- Basic type checking.
- Interpreter.
- A runnable set of examples.

The goal is to test whether the DSL solves the problem better than the current approach.

### 25.2. MVP

- Documented grammar and semantics.
- Stable diagnostics.
- CLI.
- Test suite.
- Constrained host API.
- Basic versioning.
- One real integration.

### 25.3. Production-ready

- Security model.
- Resource limits.
- Runtime recovery.
- Observability.
- Artifact provenance.
- Compatibility policy.
- Documentation and support process.
- CI/CD integration.

### 25.4. Mature platform

- Incremental compilation.
- Full IDE and debugger.
- Plugin ecosystem.
- Multiple backends.
- Schema migration tooling.
- Performance regression tracking.
- Governance and release cadence.

### 25.5. Evaluating before expanding

Only add capabilities when there is clear demand and an owner. Every new feature increases grammar, semantics, testing, and maintenance surface area.

## 26. Common mistakes across the entire process

**Starting with syntax.** Syntax designed before the domain can reflect developer thinking rather than user thinking. Survey the domain first.

**Too broad a scope.** Trying to build a general-purpose language drives up complexity. Pick one valuable vertical slice.

**Not specifying semantics.** Syntax may parse, yet behavior remains unclear. Define evaluation, types, errors, and effects.

**Using overly weak types.** Many `String` fields lose domain meaning and push validation to runtime. Create appropriate domain types.

**Lacking good diagnostics.** Users know the program failed but do not know where to fix it. Preserve source mappings and diagnostic codes.

**Mixing domain with framework.** Domain logic depends directly on a specific tool's API. Establish clear boundaries.

**Ignoring security.** User-supplied DSLs can access unintended resources. Build a threat model and capabilities from the start.

**Not testing migrations.** Long-running schemas and workflows can become incompatible. Version and test legacy instances.

**Not measuring performance.** Optimizing on gut feeling can make the system more complex. Benchmark and profile representative workloads.

**Missing tooling.** A language with good semantics but no formatter, completion, or debugger is hard to use. Treat tooling as part of the product.

**No ownership.** Nobody is responsible for language evolution or runtime support. Define owners and governance.

## 27. Conclusion

A complete design process takes a DSL from a specific business problem to a language that can be used, deployed, and evolved. The work begins with discovery and domain modeling, continues through scope, vocabulary, type system, syntax, grammar, and semantics, and then proceeds to the parser, AST, compiler or interpreter, runtime, host integration, security, tooling, testing, documentation, release, and governance.

A good DSL balances expressiveness with simplicity, flexibility with safety, portability with performance, and development speed with maintenance cost. Important decisions must have contracts and be verified through examples, tests, benchmarks, and user experience. Versioning, migration, observability, and ownership keep the language working as data, systems, and requirements change.

Start with a high-value use case, build a complete vertical slice, and validate it with real users. Then expand layer by layer based on evidence, keep semantics consistent, and manage dependencies intentionally. When the language, compiler, runtime, and tools are designed as one cohesive product, a DSL can become a durable part of the software architecture.
