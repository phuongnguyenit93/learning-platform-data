# Separating Description and Execution

## 1. What Is Separating Description and Execution?

Separating description and execution is a design pattern in which a DSL describes the intent, structure, or rules to be performed, while a separate component interprets that description and executes the corresponding behavior.

The description part is typically written in the DSL and expresses domain-level concepts. The execution part can be an interpreter, compiler, query engine, workflow engine, or an adapter connecting to external systems.

For example, a workflow DSL might declare:

~~~text
workflow approveOrder {
    step validate {
        call orderService.validate(orderId)
    }

    step reserve {
        call inventory.reserve(orderId)
    }

    step confirm {
        call orderService.confirm(orderId)
    }
}
~~~

The source describes the business steps and relationships between them. The workflow engine decides how to schedule steps, persist state, retry, handle timeouts, and call services. Workflow authors do not manually manage threads, queues, or network connections in every line of DSL.

This separation allows the same description to be validated, optimized, simulated, run on multiple runtimes, or moved to another backend. It also creates a clear contract between DSL authors and the execution engine.

## 2. Why Separate Description from Execution?

If a DSL mixes business syntax with execution details, source easily becomes coupled to a specific framework, database, threading model, or API. When infrastructure changes, users may have to modify many programs even though business intent remains unchanged.

Separating description and execution helps:

1. Keep source focused on domain intent and rules.
2. Swap backends without rewriting the entire DSL.
3. Validate syntax, types, and policies before execution.
4. Support multiple execution modes from the same description.
5. Optimize plans without altering source.
6. Simulate and test easily using fake executors.
7. Separate authoring permissions from execution permissions.
8. Store and version definitions independently.
9. Support auditing, explainability, and visualization.
10. Establish a clear boundary between the language model and infrastructure.

For example, the same query DSL can execute against a SQL database in production, an in-memory engine in tests, and a mock repository in unit tests. The source describes what data to retrieve; the executor decides how to access the data.

## 3. Description, Intermediate Model, and Executor

A typical architecture has three parts:

1. **Description:** DSL source or declarative configuration.
2. **Model:** AST, typed AST, IR, or execution plan representing the description structurally.
3. **Execution:** engine or adapter executing the model in the target environment.

~~~mermaid
flowchart TD
    A["DSL source"] --> B["Parser"]
    B --> C["AST"]
    C --> D["Semantic analysis"]
    D --> E["Typed model / IR"]
    E --> F["Planner"]
    F --> G["Execution plan"]
    G --> H["Executor"]
    H --> I["Database / Services / Runtime"]
~~~

Each part has a distinct responsibility:

- The parser determines source structure.
- The semantic analyzer resolves names, types, and constraints.
- The IR stores the normalized model.
- The planner decides how to execute.
- The executor runs the plan.
- Adapters connect to concrete APIs, databases, or runtimes.

Not every DSL needs all layers. A small DSL can interpret the AST directly. When a language grows large or targets multiple backends, an intermediate model reduces coupling between parser and executor.

## 4. Description as a Declarative Contract

The description should state what users want to achieve, constraints, and required data.

For example:

~~~text
query highValueOrders {
    from Orders
    where status == APPROVED
      and total > money(1000000, VND)
    select orderId, total
}
~~~

The description does not necessarily specify:

- SQL dialect.
- Specific indexes.
- Connection pools.
- Which thread or worker runs it.
- Retry implementation.
- Physical data partitioning.

These details belong to the planner, executor, or deployment configuration, unless they are an intentional part of the DSL contract.

### 4.1. Declarative Description

A declarative DSL states the desired result or relationships. The engine is free to choose how to execute as long as semantics are preserved.

For example:

~~~text
from Orders
where total > threshold
order by createdAt descending
limit 100
~~~

The engine can use an index, push filters down to the backend, or choose another execution strategy.

### 4.2. Imperative Description

An imperative DSL describes a sequence of operations:

~~~text
open connection
read records
filter records
write report
close connection
~~~

Even when a DSL is imperative, the description can still be decoupled into a command model while letting the runtime manage scheduling and resources.

### 4.3. Do Not Let Description Masquerade as Execution Configuration

If source declares timeout, consistency, or retry, clarify whether it is DSL semantics or a runtime hint. For instance, timeout is an enforceable limit, whereas `preferredWorker` may only be a hint.

Documentation should distinguish mandatory constraints, preferences, and implementation details.

## 5. AST and Intermediate Representation

The AST is the structural model built from source. IR is a normalized or enriched intermediate model designed for convenient processing by compilers and planners.

Example source:

~~~text
from Orders
where status == APPROVED
select orderId, total
~~~

Conceptual AST:

~~~text
Query
  Source(Orders)
  Filter
    Equal
      Field(status)
      EnumValue(APPROVED)
  Projection
    Field(orderId)
    Field(total)
~~~

Typed IR can add:

~~~text
QueryPlanInput
  source: Orders
  filter:
    Equal
      left: Field(status, type=OrderStatus)
      right: EnumValue(APPROVED, type=OrderStatus)
  projection:
    - Field(orderId, type=OrderId)
    - Field(total, type=Money)
~~~

IR retains semantic information needed by the executor while stripping syntactic details such as parentheses or alias phrasing.

### 5.1. Why Is IR Needed?

- The parser does not need to know about backends.
- Multiple executors can share the same model.
- The optimizer can transform typed structures.
- Plans can be serialized or cached.
- Explain outputs and diagnostics are easier to generate.

### 5.2. IR Is Not a Public Source Format

IR can change across compiler versions. If IR is persisted long-term or exchanged across services, version the format and define a compatibility policy. Never assume internal IR is a stable artifact by default.

### 5.3. Preserve Source Mapping

IR nodes should retain source spans or references back to the AST so runtime errors, diagnostics, and debuggers can point to original DSL lines.

## 6. Semantic Analysis Before Execution

Separating description and execution allows validating descriptions before triggering side effects.

Semantic analysis can:

- Resolve symbols and modules.
- Check types.
- Verify fields exist.
- Check functions and capabilities.
- Check permissions on sources.
- Validate workflow constraints.
- Confirm the backend supports required capabilities.
- Detect unexecutable structures.

For example:

~~~text
from Orders
where total > "large"
~~~

If `total` is `Money`, the validator can report a type mismatch before sending a query to the database.

### 6.1. Validation and Execution Occur at Different Times

A valid description can still fail at runtime due to network issues, data, or dependencies. Validation confirms statically checkable conditions; the executor still handles runtime failures.

### 6.2. Validation Creates No Side Effects

Normally, `validate` or `explain` must not invoke side-effecting functions. If a compile-time hook is allowed to run code, treat it as a separate capability and restrict its permissions.

## 7. Planner and Execution Strategy

The planner converts a description or IR into a plan tailored to the execution environment.

Example query plan:

~~~text
Scan Orders
  -> Filter status == APPROVED
  -> Project orderId, total
  -> Return rows
~~~

The planner can consider:

- Backend capabilities.
- Indexes and statistics.
- Cost estimates.
- Data locality.
- Parallelism.
- Memory budgets.
- Security policies.
- Consistency requirements.

A workflow planner can construct a dependency graph, identify parallel steps, and configure queues and retry policies. A compiler planner can select bytecode or native targets.

### 7.1. Logical Plan vs. Physical Plan

A logical plan describes the operations to perform. A physical plan describes how to implement them on a concrete backend.

For example:

~~~text
Logical:
  Filter(Orders, status == APPROVED)

Physical A:
  SQL index scan on orders_status_idx

Physical B:
  Document collection scan with predicate
~~~

Separating the two plans lets the same query logic run across multiple backends.

### 7.2. Explain Plan

The executor or planner can provide an `explain` view showing how a description will run. `explain` helps inspect cost and understand backend choices without running the full query.

## 8. Executor and Adapter

The executor receives a validated plan and coordinates execution. Adapters map DSL operations to concrete APIs or protocols.

For example:

~~~text
QueryExecutor
  execute(plan, context)

SqlAdapter
  executeSql(statement, parameters)

DocumentAdapter
  aggregate(collection, pipeline)

InMemoryAdapter
  evaluate(records, expression)
~~~

The executor should be responsible for:

- Receiving execution context.
- Checking deadlines and cancellation.
- Calling adapters.
- Managing resources.
- Normalizing results and errors.
- Recording traces and metrics.

Adapters should be responsible for mapping operations to backends and handling protocol details.

### 8.1. Adapters Must Not Alter Semantics

If a SQL backend and a document backend treat `null` differently, the adapter must translate or reject non-equivalent operations. Never silently return different results just because a backend has its own default behavior.

### 8.2. Capability Declarations

Backends can declare:

~~~text
SqlAdapter:
  supports:
    joins
    transactions
    windowFunctions

DocumentAdapter:
  supports:
    nestedFields
    aggregation
  doesNotSupport:
    recursiveJoin
~~~

The planner uses capabilities to choose a plan or report unsupported features before execution.

## 9. Ports and Adapters and Dependency Inversion

The Ports and Adapters pattern (Hexagonal Architecture) separates the core language model from infrastructure.

- The core defines the ports or interfaces it requires.
- Adapters implement interfaces for databases, filesystems, queues, or services.
- Dependencies point inward toward abstractions rather than directly toward concrete implementations.

For example:

~~~text
interface OrderRepository {
    findById(orderId): Order
    save(order): Unit
}

Workflow engine depends on OrderRepository

SqlOrderRepository implements OrderRepository
InMemoryOrderRepository implements OrderRepository
~~~

Workflow source or execution logic uses `OrderRepository`. Tests can inject `InMemoryOrderRepository`; production injects the SQL adapter.

### 9.1. Benefits

- Tests do not need a real database.
- Swapping backends minimally impacts the core.
- Adapters can be supplied for multiple environments.
- Domain logic does not depend on frameworks.

### 9.2. Limitations

Overly generic interfaces can hide backend-specific capabilities. If an abstraction pretends all databases are identical, it can limit features or yield inaccurate semantics.

Keep the core contract small and publish capability extensions where needed.

## 10. Command Model and Query Model

Another separation distinguishes descriptions that read data from descriptions that change state:

- Queries describe data to read without altering observable state.
- Commands describe actions or state changes.

For example:

~~~text
query findOrder(orderId) {
    from Orders
    where id == orderId
}

command approveOrder(orderId) {
    update Orders
    set status = APPROVED
    where id == orderId
}
~~~

The query executor can optimize read paths and cache appropriately. The command executor requires authorization, transactions, idempotency, and auditing.

### 10.1. CQRS

Command Query Responsibility Segregation (CQRS) separates the command-handling model from the query-serving model. This is an architectural choice, not a mandatory requirement for every DSL.

If CQRS is used, documentation must describe consistency between the write model and read model, especially when the read model updates asynchronously.

## 11. Separation of Concerns in a Workflow DSL

A workflow description should state:

- Steps and dependencies.
- Conditions and branches.
- Retry/timeout policies.
- Input/output mappings.
- Compensation if applicable.

The workflow engine handles:

- Scheduling.
- Durable state.
- Worker assignment.
- Timers.
- Retries.
- Event correlation.
- Cancellation.
- Recovery.

For example:

~~~text
workflow shipOrder {
    step reserve {
        call inventory.reserve(orderId)
    }

    step arrangeShipment {
        call shipping.createLabel(orderId)
        after reserve
    }

    step notify {
        call notification.send(orderId)
        after arrangeShipment
    }
}
~~~

Source does not need to know about queue implementations, worker threads, or database tables storing workflow state. Those details belong to the runtime.

### 11.1. Workflow Versioning

Definitions can be compiled or stored as artifacts. Running instances need to know which definition version they belong to. When runtime logic changes, the engine needs a policy to continue old instances or migrate in a controlled manner.

### 11.2. Durable Execution

The engine can persist state and event history to recover after restarts. Descriptions should not rely on process-local variables if workflows can be long-lived.

## 12. Separation in a Query DSL

A query DSL describes data and transformations. The query planner/executor decides how to read the data:

~~~text
from Orders
where region == "NORTH"
  and status == APPROVED
select orderId, total
order by total descending
limit 50
~~~

An engine can:

- Translate to SQL.
- Build a document aggregation pipeline.
- Run over an in-memory collection.
- Call a data service with a query API.

### 12.1. Logical Semantics Must Remain Stable

The same query must preserve published semantics across backends. Differences in `null`, collation, timezone, ordering, and numeric precision must be explicitly handled.

### 12.2. Parameter Binding

Parameters are passed separately from query structure. This separates description from input data and lets the executor use prepared statements or equivalents.

### 12.3. Security Policies

The executor or trusted data adapter enforces authorization and row-level policies. Query authors cannot remove mandatory security predicates.

## 13. Separation in Build and Deployment DSLs

A deployment DSL might describe:

~~~text
service pricing {
    image pricing-bundle
    replicas 3
    expose port 8080
}
~~~

The deployment engine decides how to create resources on Kubernetes, VMs, or other environments. The description stays at the level of services, replicas, and ports; adapters map to platform APIs.

Separation helps:

- Review desired state before applying.
- Generate plans/diffs.
- Dry-run.
- Select providers.
- Test with mock infrastructure.
- Store versioned deployment definitions.

However, abstractions must not hide critical differences such as network policies, storage classes, or availability guarantees. Capability-specific settings should be represented explicitly.

## 14. Dry-Run, Simulation, and Preview

When description is separated from execution, the system can support side-effect-free modes:

- Validate: check the description.
- Explain: show the plan.
- Dry-run: simulate changes or verify executability.
- Preview: return sample results or diffs.
- Execute: perform real execution.

For example:

~~~text
deploy plan pricing --dry-run
~~~

Dry-run requires a clear contract. Some systems may read metadata or call verification APIs without committing changes. Never call an operation a dry-run if it still creates irreversible side effects.

## 15. Testability Through Separating Description and Execution

When core logic depends on interfaces rather than real databases or networks, the executor can be swapped in tests.

Test categories:

- Parser tests: source produces the right AST.
- Semantic tests: AST conforms to types and rules.
- Planner tests: logical plans are built properly.
- Executor unit tests: adapters are invoked properly.
- Adapter integration tests: backend protocols work properly.
- End-to-end tests: full source to final result.
- Contract tests: multiple adapters preserve identical semantics.

For example:

~~~text
fakeRepository = InMemoryOrderRepository(fixtures)
executor = WorkflowExecutor(fakeRepository)

result = executor.run(approveOrder(orderId))

assert result.status == APPROVED
~~~

Tests can verify workflow logic without spinning up a production-like database.

### 15.1. Fakes and Mocks

A fake is a simple implementation with real behavior within test scope. A mock verifies interactions or call expectations. Do not mock everything if tests merely confirm mocks were called; integration tests are still needed for real adapters.

### 15.2. Contract Tests

If both a SQL adapter and an in-memory adapter exist, run the same contract suite against both to confirm identical semantics across shared capabilities.

## 16. Security Boundaries and Execution Permissions

Separating description from execution places authorization at a single authoritative boundary.

Key questions:

- Who can create or edit descriptions?
- Who can approve and deploy?
- Which identity does the executor run under?
- Which functions are allowed to be called?
- Which connectors are allowed to be accessed?
- Where are secrets resolved?
- How are resource limits enforced?

For example:

~~~text
workflow refund {
    call payment.refund(orderId)
}
~~~

Just because source parses does not mean the caller is allowed to issue refunds. The executor must check capabilities and policies before side effects occur.

### 16.1. Least Privilege

The parser needs no production credentials. The planner usually needs no data write access. The executor should only receive capabilities needed for the currently running action.

### 16.2. Untrusted Descriptions

User-submitted descriptions must be validated and bounded. Do not deserialize arbitrary objects or run untrusted macros/plugins in a highly privileged process.

### 16.3. Secret References

Source should reference secrets by ID or logical name. The executor fetches secrets from a secret manager according to workload identity instead of embedding literals in the DSL.

## 17. Versioning Descriptions and Execution Engines

Descriptions can outlive a single version of an executor. Therefore, version:

- Language version.
- AST/IR format.
- Workflow/query definition version.
- Adapter contract.
- Runtime API.
- Execution plan format.

For example:

~~~yaml
definition:
  languageVersion: 3
  modelFormat: 2
  executorContract: 5
~~~

When loading a definition, the engine checks versions and either converts or rejects with a clear error. Never silently interpret old source under new semantics if behavior changed.

### 17.1. Recompile or Store Plans?

You can store source and recompile on deploy, or store compiled models/plans. Storing plans reduces startup time but couples artifacts to format and compiler versions. Storing source is more flexible but requires compatible compilers and build reproducibility.

### 17.2. Adapter Contracts

Adapter contracts should be versioned independently if method signatures, error mappings, or capabilities change. Contract tests verify old and new adapters uphold required behavior.

## 18. Serialization and Persistence of Descriptions

Descriptions can be persisted as:

- DSL source.
- AST/IR serialization.
- Workflow definition records.
- Query templates.
- Deployment manifests.

Storing source is usually easier to review and migrate. Storing IR can load faster but requires managing schema versions.

If serialized models cross networks or come from untrusted sources, enforce:

- Schema validation.
- Version checks.
- Size/depth limits.
- Integrity verification where appropriate.
- Avoiding unsafe native object deserialization.

Do not treat a serialized AST as trusted merely because it was produced by a compiler earlier in time.

## 19. Error Handling and Observability

Separation allows classifying errors by layer:

| Layer | Example Errors |
|---|---|
| Parse | Syntax error |
| Semantic analysis | Unknown symbol, type mismatch |
| Planning | Backend does not support capability |
| Authorization | Caller lacks permission |
| Execution | Timeout, database unavailable |
| Adapter | Protocol or serialization error |
| Domain operation | Order cannot be approved |

Diagnostics should clearly identify which layer raised the error and point to the source location whenever possible.

### 19.1. Explainability

The engine can expose:

- Resolved description.
- Logical plan.
- Physical plan.
- Chosen adapter/backend.
- Applied policies.
- Phase timings.

### 19.2. Correlation

Request ID, definition version, plan ID, and execution ID link source code to specific execution runs.

### 19.3. Do Not Leak Secrets

Traces and error messages must not contain credentials or sensitive payloads. Source mapping and observability must follow data classification policies.

## 20. Trade-Offs of Separating Description and Execution

Separation brings extensibility but also introduces extra abstractions.

| Benefit | Cost or Risk |
|---|---|
| Easier backend swapping | Requires adapters and contracts |
| Test core without infrastructure | Still needs integration tests for real adapters |
| Enables plan optimization | More complex planner |
| Descriptions easy to review | Some backend details need expression via extensions |
| Enables dry-run/explain | Must accurately define side-effect-free modes |
| Independent versioning | Requires model and plan migrations |
| Centralized security at executor | Executor becomes a critical asset to protect |
| Reuse same description | Backend capabilities may differ |

### 20.1. Abstraction Leaks

Abstraction leaks occur when backend details affect results despite the DSL trying to hide them. For example, database A distinguishes `null` from missing while database B does not. If the DSL does not define shared semantics, users observe inconsistent behavior.

The solution is to define a portable core and publish extensions or limitations.

### 20.2. Overengineering

A small DSL with a single executor may not need multiple layers of IR, planners, and adapters. Choose a level of separation suited to the number of backends, complexity, and product lifecycle.

### 20.3. Hidden Execution Costs

High-level descriptions can hide expensive operations such as full table scans or workflow fan-out. Provide explain plans, cost budgets, and profiles so users understand impact.

## 21. When to Use This Pattern?

Separating description and execution is especially useful when:

- The same DSL runs across multiple backends.
- Source must be saved, reviewed, and executed later.
- Multiple execution modes exist, such as test, dry-run, and production.
- Validation is needed before side effects occur.
- Plans should be optimized independently of syntax.
- Third parties implement plugins or adapters.
- Workflows or queries require durable execution.
- Auditing and versioning of definitions are required.

It is less necessary when:

- The DSL is only a thin wrapper around one function.
- There is no need to swap backends or test executors separately.
- Intermediate models cost more than they return.
- The language is mainly imperative code with no clear benefit from a declarative model.

Decisions should rest on actual needs, not the belief that more architectural layers are always better.

## 22. Common Design Mistakes

### Mixing Domain Logic with Database APIs

DSL source depends directly on SQL connections or ORMs. Separate the query model from adapters if multiple backends or independent testing are needed.

### Letting Executors Guess Semantics

Each adapter interprets `null`, ordering, or errors differently. Define semantics in the core and require adapters to conform.

### Unversioned IR

Old artifacts fail to load after compiler upgrades. Version serialized models and provide migration or compatibility policies.

### Allowing Side Effects During Validation

Validating source accidentally writes data. Keep validation pure or isolate compile-time capabilities.

### Overly Generic Abstractions

Core APIs fail to express distinct capabilities and force backends to pretend they support them. Use a portable core plus capability extensions.

### Skipping Authorization in the Executor

Source passed validation, yet the caller lacks permission to execute. Enforce policies at the execution boundary.

### Testing Only with Mocks

Mocks pass while real adapters fail protocol checks. Add contract and integration tests.

### Failing to Manage Lifecycle

Connections, transactions, or cancellations are not cleaned up properly. Executors need clear ownership and cleanup contracts.

### Not Observing Physical Plans

Expensive queries or workflows remain hidden. Provide explain views and runtime metrics.

## 23. Design and Implementation Process

A practical process:

1. **Define domain descriptions.** What intents and constraints do users need to express?
2. **Define semantics.** Rules for types, ordering, errors, side effects, and consistency.
3. **Design AST/IR.** Backend-independent structural representations.
4. **Build the validation pipeline.** Parse, resolve, type-check, and authorize.
5. **Build a planner if needed.** Transform logical models into physical plans.
6. **Define executor contracts.** Inputs, outputs, errors, cancellation, and resource ownership.
7. **Build adapters.** Map operations to backends.
8. **Manage capabilities.** Declare what backends support.
9. **Version models and contracts.** Handle older definitions.
10. **Add explain/observability.** Link source, plans, and executions.
11. **Test across layers.** Unit, contract, integration, and end-to-end tests.
12. **Measure overhead.** Retain only abstraction layers that provide proportional value.

## 24. End-to-End Example: Same Query Description, Multiple Executors

Suppose the DSL describes:

~~~text
query activeCustomers {
    from Customers
    where status == ACTIVE
    select customerId, name
}
~~~

### 24.1. Parsing and Typed Model

The parser builds an AST. The semantic analyzer resolves `Customers`, `status`, `ACTIVE`, `customerId`, and `name` against the schema. The typed model confirms `status` is `CustomerStatus` and the projection has two fields.

### 24.2. Logical Plan

~~~text
Scan(Customers)
  -> Filter(status == ACTIVE)
  -> Project(customerId, name)
~~~

### 24.3. SQL Executor

~~~sql
SELECT customer_id, name
FROM customers
WHERE status = :active_status
~~~

### 24.4. In-Memory Executor

~~~text
for customer in customers:
    if customer.status == ACTIVE:
        emit customer.customerId, customer.name
~~~

### 24.5. Contract

Both executors must preserve semantics for:

- `ACTIVE` comparison.
- `Null` status.
- Projection types.
- Ordering if the DSL requires ordering.
- Authorization and tenant policies.

If a backend does not support required semantics, the planner must reject it or choose another verified strategy.

### 24.6. Testing

Run the same fixture through both the SQL adapter and the in-memory adapter and compare results against the contract. Integration tests verify SQL parameter binding and actual schema mapping.

## 25. Conclusion

Separating description and execution is a design pattern that lets a DSL express intent through a stable model while compilers, planners, executors, and adapters translate that description into behavior in concrete environments. It enables multiple backends, dry-runs, explainability, independent testing, centralized authorization, and versioned definitions.

A sound architecture typically includes DSL source, AST/IR, semantic validation, a planner, and execution adapters. Not every DSL requires every layer; the degree of separation should reflect the number of backends, complexity, testing requirements, and definition lifecycle.

Above all, keep semantics in one authoritative place and require all executors to follow the same contract. When capabilities differ, declare limits explicitly instead of hiding differences. Combining contract tests, integration tests, versioning, and observability keeps descriptions readable while allowing execution to evolve with system needs.
