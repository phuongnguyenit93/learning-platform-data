# Embedding a DSL in an Application

A DSL (*Domain-Specific Language*) is typically built to describe a set of tasks within a specific domain: calculation expressions, business rules, workflows, queries, configurations, or policies. Once the DSL has a parser and a runtime, the next step is usually to bring that capability into a larger application so users can write, save, validate, and execute DSL programs directly within the product.

**Embedding a DSL** in an application is the act of integrating the DSL's parser, compiler, or interpreter into a *host application*, while providing a programming interface for the application to control the analysis and execution process. The host application is responsible for user identity, data, request lifecycle, access permissions, and the product interface. The DSL runtime is responsible for understanding and executing the defined language constructs.

For example, an order management platform may allow administrators to write a rule:

```text
rule "free-shipping" {
    when order.total >= 500000
         and customer.membership == "gold"
    then shipping.fee = 0
}
```

The host application loads the rule, checks syntax and types, provides the order/customer data, and then asks the runtime to evaluate it. The result is returned as structured data so the business logic can decide the next step.

Embedding a DSL is not just calling a parser from code. You need to design the boundary between the language and the application: what data is passed into the runtime, which host functions are allowed to be called, how errors are mapped, how long a program lives, and how to limit the impact of a single execution.

## 1. Why Embed a DSL in an Application?

If business users need to change rules frequently, requiring developers to modify source code and re-release the application for every change can slow down the process. A DSL allows configurable logic to be represented as data managed independently of application builds.

Common use cases:

- Pricing engines that allow users to define formulas and discount conditions.
- Workflow platforms that allow configuring processing steps and branches.
- Analytics applications that allow writing queries against the product's data model.
- Policy systems that allow administrators to declare access conditions.
- Reporting tools that allow creating custom calculations and filters.
- Integration platforms that allow describing mappings and transformations.
- Configuration applications that allow declaring resources, dependencies, and deployment rules.

Embedding a DSL can provide:

1. **Extensibility:** add or modify rules without modifying the entire application.
2. **Domain expressiveness:** users work with terms such as Order, Customer, Region, or Approval.
3. **Control:** the application decides which data and operations the DSL is allowed to access.
4. **Reusability:** the same runtime serves multiple workflows or tenants.
5. **UI integration:** editors, validation, and diagnostics can live directly inside the product.
6. **Governance:** DSL programs can be versioned, reviewed, audited, and rolled back.

A DSL should not be added just because a team wants to avoid writing code. If the logic is stable, complex, or requires overly broad access permissions, internal APIs or regular code may be more suitable. A DSL is useful when there is a sufficiently clear set of behaviors to model, constrain, and support for users.

## 2. Host Application and DSL Runtime

The host application and the DSL runtime have different responsibilities.

The **host application** typically manages:

- Users, tenants, and sessions.
- Authentication and authorization.
- Storing DSL source and versions.
- Providing business data.
- Editing and execution interfaces.
- External transactions and workflows.
- Logging, auditing, and observability.
- Usage quotas and billing, if applicable.

The **DSL runtime** typically manages:

- Lexer and parser.
- AST or IR.
- Name resolution and type checking.
- Semantic validation.
- Evaluation or compilation.
- Diagnostics and source locations.
- Runtime context.
- Supported execution limits.
- Results and explanatory information.

An important principle is that the host should not let the DSL directly access all internal objects of the application. Instead, the host exposes a small, typed API with explicit permissions.

```mermaid
flowchart TD
    U["User / API caller"] --> H["Host application"]
    H --> A["Authentication and authorization"]
    A --> S["DSL source repository"]
    A --> C["Execution context"]
    S --> P["Parser and semantic analyzer"]
    C --> R["DSL runtime"]
    P --> R
    R --> F["Host function gateway"]
    F --> D["Domain services"]
    R --> O["Result and diagnostics"]
    O --> H
    H --> U
```

The host orchestrates the execution. The runtime receives the selected source, a constrained context, and granted capabilities. When the DSL needs business data or operations, the runtime calls through a gateway managed by the host.

## 3. Integration Models

There are several ways to embed a DSL. Choosing a model depends on program trustworthiness, performance requirements, isolation capabilities, and runtime technology.

### In-Process Library

The parser and interpreter are embedded directly as a library inside the application.

Advantages:

- Fast function calls without IPC.
- Controlled sharing of data types and object models.
- Easy integration with transaction contexts and tracing.
- Simple when deploying a single service.

Limitations:

- Runtime errors or memory leaks can affect the host process.
- Resource isolation is harder.
- DSL programs must not be allowed direct access to host internals.
- Thread safety and shared state must be managed.

This model is suitable when the DSL is tightly constrained, the runtime is trusted, and host functions are designed safely.

### Separate Worker Process

The host application sends source or IR to a worker process via IPC, and then receives the result.

Advantages:

- Crashes in the worker have less impact on the host process.
- Timeouts can be enforced and the worker can be terminated.
- Separate OS user or filesystem policies can be used.
- Workers can scale independently.

Limitations:

- Input and output must be serialized.
- IPC overhead.
- Worker pools and protocol versions must be managed.
- Worker crashes and ambiguous result states must be handled.

### Dedicated Runtime Service

The DSL is executed by a dedicated service. The host sends requests over HTTP, gRPC, or a message broker.

This model is suitable when multiple applications share the DSL, need independent scaling, or want to decouple the runtime lifecycle from the host. Service-to-service authentication, tenant isolation, timeouts, retries, and version compatibility must be designed.

### WebAssembly or Sandbox Runtime

If the DSL is compiled to a sandboxed module format, the host can provide restricted import functions. The module only has the capabilities the host allows.

This approach is useful for plugins or less-trusted logic, though host functions must still check permissions and resources.

### Compile Ahead of Time

The host can compile the DSL into bytecode, normalized IR, or an executable artifact before execution. This reduces repeated parsing and semantic analysis costs, but the artifact must be tied to the compiler version, schema version, and policy version.

## 4. Choosing an Integration Model by Requirements

| Criterion | In-process library | Process worker | Runtime service | Sandbox module |
|---|---|---|---|---|
| Call latency | Low | Has IPC | Has network | Low to medium |
| Process isolation | Low | Yes | Yes | Depends on runtime |
| Sharing host objects | Controlled | Via serialization | Via protocol | Via imports |
| Independent scaling | Limited | Yes | Yes | Follows host |
| Operations | Simpler | Needs worker lifecycle | Needs service operations | Needs runtime policy |
| Suitable for | Restricted internal DSL | Workloads needing process boundary | Multiple hosts/clients | Plugins or untrusted code |

There is no single right choice. An application can use an in-process parser and validator while offloading execution to a separate worker. Or it can use a dedicated service for execution while embedding the editor and diagnostics into the host.

Responsibility boundaries should be clearly defined for each step rather than just picking a packaging technology.

## 5. Designing the Embedding API

The host typically needs a stable API to use the DSL runtime. This API should reflect distinct phases.

A conceptual interface might include:

```java
public interface DslEngine {
    ParsedProgram parse(String source, SourceInfo sourceInfo);

    ValidationResult validate(
        ParsedProgram program,
        DslContext context
    );

    ExecutionResult execute(
        ValidatedProgram program,
        DslContext context,
        ExecutionOptions options
    );
}
```

This is a design example, not the API of a specific library.

Separating parse, validate, and execute has several benefits:

- Syntax errors can be displayed before running.
- Source can be validated when the user saves it.
- Analyzed artifacts can be cached.
- Permissions can be checked before execution.
- The same AST can be used by both the editor and the runtime.
- Program state can be inspected without causing side effects.

If the API only provides a single `execute(source)` function, it is difficult for the host to control error details, per-phase timing, and reuse of parse results.

## 6. Building a Facade and Keeping Internal Boundaries

The host should provide a facade rather than letting every module call the parser, interpreter, or evaluator directly.

The facade can be responsible for:

1. Authenticating the caller.
2. Finding the right DSL artifact and version.
3. Checking read and execute permissions.
4. Creating the execution context.
5. Selecting the runtime version.
6. Parsing or retrieving the parsed artifact from cache.
7. Validating against the current schema and policy.
8. Executing with resource limits.
9. Collecting results, diagnostics, and traces.
10. Recording audit logs and returning the response.

A facade also allows changing the runtime implementation without forcing every host module to change.

Business services should not construct an `ExecutionContext` with arbitrary permissions on their own. The context should be created by a central component capable of authenticating the principal and granting capabilities.

## 7. Managing DSL Source and Program Lifecycle

The host needs to decide where DSL source is stored and which business objects it is attached to.

A program record may contain:

- Program ID.
- Tenant or workspace ID.
- Name and description.
- DSL source.
- Language version.
- Compiler/runtime compatibility.
- Schema version or dependency references.
- Creator and last editor.
- Update timestamp.
- Status: draft, validated, published, or disabled.
- Version number or immutable revision.

You should not store only a single source record that is continuously overwritten if auditing or rollback is needed. An immutable versioning model makes it possible to determine the exact program that was executed.

### Draft and Published Versions

Users can edit a draft while production continues using the published version. Upon publishing, the host can:

1. Parse and validate.
2. Run tests or simulations.
3. Check policies.
4. Require approval if needed.
5. Create an immutable revision.
6. Switch the active pointer to the new revision.

In-flight executions should continue using the version resolved when they started, without switching to new source mid-execution.

## 8. Parsing and Validation in the Host Application

The host can invoke the parser as the user types, upon saving, upon publishing, or before execution.

These points serve different purposes:

- **Editor feedback:** fast parsing to display syntax errors.
- **Save validation:** confirming that the source can be saved and references are valid.
- **Publish validation:** full checking of schema, permissions, and dependencies.
- **Execution validation:** confirming that the current context and policy are still valid.

Validation at publish time does not replace validation at execution time. Schemas, permissions, or data may change after publishing.

### Diagnostic Contract

The runtime should return structured diagnostics instead of just a message string:

```json
{
  "severity": "error",
  "code": "DSL-TYPE-012",
  "message": "Expected Decimal but found String",
  "source": "discount.dsl",
  "range": {
    "startLine": 8,
    "startColumn": 14,
    "endLine": 8,
    "endColumn": 25
  }
}
```

The host can use the same diagnostics to display in the editor, API responses, logs, or review workflows. Source ranges must follow the encoding conventions agreed upon by the parser and editor.

## 9. Execution Context – Runtime Data and Identity

The execution context is the set of information the DSL is permitted to use during a single execution.

It may contain:

- Principal or service identity.
- Tenant ID.
- Program ID and revision.
- Validated input data.
- Environment and locale.
- Clock or timestamp.
- Correlation ID.
- Granted capabilities.
- Deadline and resource budget.
- Schema and policy versions.

Conceptual example:

```java
ExecutionContext context = ExecutionContext.builder()
    .principal(authenticatedUser)
    .tenantId(currentTenant.id())
    .programRevision(program.revision())
    .input("order", orderSnapshot)
    .capability(orderReadCapability)
    .deadline(deadline)
    .correlationId(requestId)
    .build();
```

The context should be created per execution and treated as immutable once started. This prevents one request from altering the permissions or data of another request.

You should not pass the entire HTTP request, session object, or application dependency container into the DSL. Only pass the values the program needs.

## 10. Passing Data Between Host and DSL

There are several ways to exchange data:

- Schema-backed maps or objects.
- Typed input/output models.
- JSON or a wire format.
- Host functions accepting arguments.
- Capability handles to domain services.
- Events or messages.

### Typed Data Transfer

For data with a stable structure, typed models enable type checking at compile time or validation time.

For example, the host passes an `OrderSnapshot` into the context. The DSL only reads exposed fields such as `id`, `total`, and `customerTier`.

### Serialization Boundary

If the runtime resides in another process or a separate service, data must be serialized. The contract must define:

- Field names and types.
- Optional and nullable semantics.
- Decimal precision.
- Date/time timezones.
- Enum representations.
- Binary encoding.
- Version compatibility.
- Payload size limits.

You should not arbitrarily serialize the entire host object graph. It may contain cycles, lazy proxies, database connections, or internal data that should not appear in the runtime.

### Data Snapshots

If the program reads multiple fields, the host can create a consistent snapshot before execution. This prevents predicates from reading different versions of data during the same run.

## 11. Host Functions and Extension APIs

DSLs often need to call functions provided by the host application. For example, looking up region information, checking quotas, or calculating tax.

Host functions are APIs registered with the runtime:

```text
function taxFor(region: Region, amount: Decimal): Decimal
function isPreferredCustomer(customerId: UUID): Boolean
function lookupShippingZone(postalCode: String): ShippingZone
```

A function registry may contain:

- Name and signature.
- Argument and return types.
- Description.
- Required permissions.
- Cost or budget.
- Contexts in which it is allowed to be called.
- Error behavior.
- Whether it is pure or has side effects.
- Whether it is cacheable.

### Pure Functions

Pure functions do not modify external state and produce the same output for the same input. They are easy to test, cache, and replay.

For example, calculating a discount percentage from tier and total can be a pure function.

### Functions with Side Effects

Sending emails, creating payments, or writing to a database are side effects. Consider separating them into commands or actions executed by the host after the DSL returns a decision. If the DSL is allowed to call them directly, clear idempotency, authorization, audit, and retry semantics are needed.

## 12. Capability-Based Integration

Instead of giving the DSL a service object with broad permissions, the host can grant capabilities representing specific permissions.

For example:

```text
capabilities = [
    ReadOrder(orderId),
    ReadCustomerProfile(customerId),
    CalculateShipping()
]
```

The DSL can only use the capabilities granted to the current execution.

Capabilities can restrict:

- Specific resources.
- Allowed operations.
- Tenant.
- Expiration time.
- Call count.
- Data size.
- Field scope.

This design reduces the confused deputy risk: the host service has high privileges, yet it must still verify the caller and resource scope before performing an action.

## 13. Error Handling and Exception Boundaries

Errors from a DSL can appear at multiple stages:

| Error type | Example | How the host handles it |
|---|---|---|
| Parse error | Missing block closing brace | Return diagnostic to editor |
| Semantic error | Symbol not found | Disallow publish or execution |
| Type error | String used as Decimal | Report location and expected type |
| Runtime error | Division by zero | Terminate execution with diagnostic |
| Host function error | Domain service rejects request | Map to an error with code |
| Authorization error | Missing capability | Deny operation and audit |
| Resource limit | Deadline or memory exceeded | Cancel execution |
| Infrastructure error | Worker lost connection | Classify as retry or failed |

Internal exceptions, SQL messages, or stack traces containing secrets should never be exposed directly to users. The host must map errors to stable codes, appropriate messages, and correlation IDs.

### Do Not Swallow Errors

If a host function encounters an error but the runtime converts it into a default value without an explicit rule, the program may make wrong decisions. Errors must be propagated according to defined semantics: failing execution, returning a `Result` type, or using an explicit error branch.

## 14. Timeouts, Cancellation, and Resource Limits

User-provided DSLs may contain long loops, recursive expressions, or oversized queries. The host must enforce limits per run.

Common limits include:

- Wall-clock deadline.
- CPU time or instruction budget.
- Memory and heap.
- Number of host function calls.
- Number of records read or processed.
- Input and output size.
- Number of tasks or recursion depth.
- Network request count and timeout.

### Cancellation

When a user cancels a request or an HTTP client disconnects, the host can pass a cancellation token to the runtime. The runtime needs to check the token at safe points.

If the interpreter cannot stop in the middle of a loop, an instruction budget mechanism or execution in a terminable process is needed.

### Cleanup

After execution finishes or is cancelled, the host must release contexts, temporary files, handles, and quotas. With worker pools, state must be reset before reusing the worker.

## 15. Security and Sandboxing

Embedding an interpreter in the host process does not automatically create a sandbox. If the DSL can invoke Java reflection, read the filesystem, or open arbitrary sockets, it can access resources outside the intended scope.

A secure design typically combines:

- The DSL only provides the necessary constructs.
- Do not expose reflection or arbitrary class loading to untrusted programs.
- Allowlisted host functions.
- Capabilities restricting resources and operations.
- Execution context bound to principal and tenant.
- Filesystem/network policies if the runtime performs I/O.
- Process/container/VM boundaries when needed.
- Resource quotas and deadlines.
- Auditing for sensitive operations.

### Trust Levels

Not all DSL programs have the same trust level. Some are written by internal developers; some are created by tenant administrators; some come from external users.

They can be classified by source and granted different permissions. However, you should not rely solely on the creator's name to bypass runtime controls. Every execution needs a clearly defined policy.

### Defense in Depth

If one layer is misconfigured, other layers can still limit the impact. For example, combining a host function allowlist with a separate worker process and default-deny networking creates multiple independent boundaries.

## 16. Multi-Tenancy and Data Isolation

If a host application serves multiple tenants, every execution must be bound to a tenant identity.

Points to control:

- Which tenant owns the program revision.
- Whether the user has permission to execute the program.
- Which tenant owns the input data.
- Capabilities only access authorized tenant resources.
- Cache keys do not unintentionally share private data.
- Execution results are only returned to the right caller.
- Logs and traces do not leak data across tenants.

Do not trust a tenant ID declared inside the DSL source or by the client. The host obtains the tenant from the authenticated security context and passes it into the execution context.

If using a shared runtime or worker pool, the previous tenant's state must be cleared before the worker serves another tenant. Caches containing sensitive data must be keyed by tenant or not shared.

## 17. Thread Safety and Concurrency

An application may execute multiple DSL programs concurrently. Shared state and per-execution state must be separated.

Typically, they can be divided as follows:

- Engine configuration: immutable and shared.
- Compiled program: immutable if supported by the runtime.
- Execution context: per run.
- Variable environment: per run.
- Host services: thread-safe or accessed through a gateway.
- Diagnostics/result builder: per run.

Do not store program variables or the current user in a mutable singleton of the runtime. Two concurrent requests could overwrite each other's context.

### Compile Cache and Execution Cache

Compiled artifacts can be shared if the key contains the source, compiler version, schema, and options. Execution results should only be cached when semantics allow, inputs are complete, and there are no side effects.

### Backpressure

If the number of executions exceeds worker capacity, the host needs queuing, concurrency limits, or early rejection. Do not spawn an unlimited number of threads per request.

## 18. Transactions and Side Effects

A DSL may request updates to business data. The transaction boundary between host and runtime must be defined.

A safe approach is:

1. The host reads data and creates an input snapshot.
2. The runtime evaluates the DSL without writing data directly.
3. The runtime returns a structured decision or command.
4. The host re-verifies authorization and data state.
5. The host executes the command within an appropriate transaction.
6. The host records an audit log and returns the result.

This approach separates decision-making from state mutation. It makes dry runs, replays, and testing easier.

If the DSL needs multiple operations with side effects, a command plan or saga can be used. Idempotency keys, execution order, retries, and compensation must be defined. Do not hold a database transaction open for the duration of a long-running interpreter or while waiting for external services.

## 19. Configuration and Dependency Injection

The runtime needs configuration such as grammar version, built-in functions, type registry, limits, and logging. The host can construct the engine via dependency injection.

Conceptual example:

```java
DslEngine engine = DslEngine.builder()
    .languageVersion("2")
    .functionRegistry(functionRegistry)
    .typeRegistry(typeRegistry)
    .limits(defaultLimits)
    .diagnosticListener(diagnosticListener)
    .build();
```

The engine can be initialized once if its configuration is immutable and thread-safe. Request-scoped dependencies such as principal, tenant, input data, and deadline must be passed via the execution context, not stored in the engine singleton.

Engine configuration must be distinguished from per-execution configuration. Engine config defines general capabilities; execution config defines the limits and permissions for a specific run.

## 20. Integrating with Editors and Application UI

An application can provide a DSL editor directly inside the product. The editor can use a language service for:

- Syntax highlighting.
- Completion.
- Hover documentation.
- Diagnostics.
- Go to definition.
- Formatting.
- Validation on save.
- Result preview.

The host can call a separate language server or use the same parser library to produce diagnostics. If the editor and runtime use two different grammar versions, users may see code accepted by the editor but rejected by the runtime.

The language version and contract should be shared between the editor service and the execution service. Diagnostics should have stable source ranges, severities, and codes so the UI can display them consistently.

### Preview and Dry Run

Before publishing, users can test against sample data or permitted snapshots. Previews should clearly distinguish simulated results from actual side effects. Host functions that cause side effects must be disabled or replaced with mocks during a dry run.

## 21. Synchronous and Asynchronous APIs

A short execution can run synchronously and return results immediately. A long or resource-intensive program should run asynchronously.

### Synchronous Execution

The client calls the API, the host executes the DSL, and returns the result in the same request. This approach is simple but requires an appropriate deadline and payload limits.

### Asynchronous Execution

The host creates an execution ID, enqueues the job, and returns an accepted status. The client polls for status or receives an event upon completion.

A lifecycle might look like:

```text
SUBMITTED -> QUEUED -> RUNNING -> COMPLETED
                              -> FAILED
                              -> CANCELLED
                              -> TIMED_OUT
```

The execution record needs to store the program revision, input reference, context metadata, status, timestamps, and result. Do not retain all sensitive input in logs or status APIs when only a safe reference is needed.

### Retries and Duplicate Requests

If the client does not receive a response and resends the request, the host needs to know whether this is a new execution or a retry of the same request. An idempotency key or request ID helps avoid creating two executions and repeating side effects.

## 22. Observability and Auditing

When a DSL is embedded in an application, both host requests and individual runtime phases need to be monitored.

Useful information:

- Execution ID and correlation ID.
- Tenant and principal according to masking policy.
- Program ID and revision.
- Language/compiler/runtime version.
- Parse, validation, and execution durations.
- CPU, memory, and instruction usage.
- Host function calls.
- Record count or output bytes.
- Final status and error code.
- Cache hit/miss, if applicable.

### Structured Logs

Logs should have stable fields for filtering and correlation. Avoid logging full DSL source or sensitive input data unnecessarily.

### Tracing

If the host calls a runtime service or worker, trace context should be propagated across IPC or network boundaries. Spans can represent parsing, validation, execution, and host function invocations.

### Decision Trace

For rule or decision DSLs, you can record which predicates were evaluated and which branches were taken. Logged data and access to traces must be restricted.

## 23. Versioning and Compatibility

The host and the DSL runtime may be released independently. Compatibility must be defined between:

- DSL language version.
- Parser/compiler version.
- Runtime version.
- Host API version.
- Built-in function registry version.
- Schema version.
- Program revision.

A program created under an older language version may not behave identically on a new runtime if semantics change. Program metadata should store the language version and host API contract it depends on.

### Migration

When upgrading the runtime:

1. List the program revisions currently in use.
2. Check syntax and semantic compatibility.
3. Run tests or replays on representative inputs.
4. Record new diagnostics.
5. Optionally migrate source using tools with review.
6. Keep the ability to roll back to the previous runtime/version if needed.

Never silently change the semantics of a running program without a versioning plan.

## 24. Caching and Performance Optimization

Parsing and compilation can be costly if the same program is executed many times. The host can cache the AST, validated program, or compiled artifact.

The cache key typically needs to include:

- Source content or immutable program revision.
- Language/compiler version.
- Schema version.
- Built-in function registry version.
- Compilation options.
- Target runtime.
- Policy metadata affecting compilation.

Do not cache execution results if the program depends on changing data, time, randomness, or side effects.

### Pooling

If using worker processes, a pool can be used to reduce startup overhead. Workers need to reset state and be replaced periodically or upon error. If safe reset cannot be proven, destroy the worker after each execution or after a limited number of runs.

### Measure Before Optimizing

Measure parse, validation, compilation, execution, and host function call times separately. The bottleneck may lie in the database or network rather than the interpreter.

## 25. Data Management and Schema Evolution

DSLs often access the host's domain model. When the schema changes, older DSL programs may become invalid.

You need to manage:

- Added, renamed, or removed fields.
- Changed types and nullability.
- New enum values.
- Changed permission rules.
- Changed built-in function signatures.
- Mapping from DSL types to host types.

Versioned schemas or compatibility adapters can be used to keep old programs working during migration.

Do not allow the DSL to directly access ORM persistence entities. Entities may contain lazy loading, proxies, internal fields, or circular relationships. Using DTOs/snapshots with a public schema is more stable and secure.

## 26. Testing When Embedding a DSL

Tests must cover both the language runtime and its integration with the host.

### Unit Tests for the DSL

Verify the parser, type checker, evaluator, built-in functions, and diagnostics using small inputs with expected results.

### Host Integration Tests

Verify that the host creates the context, grants capabilities, invokes the runtime, and handles results properly.

### Contract Tests

Confirm that the host function registry, input schema, and output schema are compatible with DSL programs.

### Security Tests

Verify that programs cannot read unauthorized fields, call unregistered functions, access other tenants, or cross filesystem/network boundaries.

### Concurrency Tests

Run multiple concurrent executions with different principals and tenants to detect state leakage.

### Cancellation and Recovery Tests

Cancel executions, crash workers, restart services, and confirm that state is persisted or recovered properly.

### Deterministic Tests

The same source, context snapshot, and runtime version must produce deterministic results if the DSL and host functions are designed to be pure.

## 27. End-to-End Example: Embedding a DSL in a Java Application

Suppose a Java application has a shipping fee calculation service. Administrators save a DSL program defining fee rates by region and membership tier.

DSL:

```text
decision "shipping-fee" {
    when customer.membership == "gold":
        outcome 0

    when order.total >= 1000000:
        outcome 0

    when destination.region == "remote":
        outcome 50000

    otherwise:
        outcome 20000
}
```

The host service might implement:

```java
public final class ShippingQuoteService {
    private final DslEngine engine;
    private final ProgramRepository programs;

    public ShippingQuoteService(
        DslEngine engine,
        ProgramRepository programs
    ) {
        this.engine = engine;
        this.programs = programs;
    }

    public Money quote(
        Principal principal,
        OrderSnapshot order,
        CustomerSnapshot customer,
        Destination destination
    ) {
        ProgramRevision program =
            programs.getActive("shipping-fee", principal.tenantId());

        DslContext context = DslContext.builder()
            .principal(principal)
            .tenantId(principal.tenantId())
            .input("order", order)
            .input("customer", customer)
            .input("destination", destination)
            .build();

        ValidationResult validation =
            engine.validate(program, context);

        if (!validation.isValid()) {
            throw new InvalidProgramException(validation.diagnostics());
        }

        ExecutionResult result =
            engine.execute(program, context, ExecutionOptions.defaults());

        return result.requireValue(Money.class);
    }
}
```

This example illustrates how the host locates the program revision, creates a context with tenant and inputs, validates, and then executes. A production implementation also needs execute permission checks, deadlines, resource limits, error mapping, auditing, caching, and transaction boundaries.

The key point is that `ShippingQuoteService` does not pass the repository or the entire application context into the DSL. It only provides the necessary data and receives a typed result.

## 28. Deployment and Operations

Embedding a DSL affects build, deployment, and runtime operations.

Components to package:

- Parser/compiler/runtime library or worker image.
- Grammar and language version.
- Built-in function registry.
- Schema metadata.
- Program storage migrations.
- Host API contract.
- Configuration and resource limits.
- Monitoring and audit integration.

If the runtime runs in-process, version upgrades are usually tied to host application deployments. If the runtime is a separate service, protocol compatibility and independent rollouts must be managed.

### Rollout

You can deploy the new runtime to a subset of executions first, compare latency and results on tests or shadow traffic, and then gradually expand. For critical business decisions, do not automatically switch all programs to a new runtime without compatibility testing.

### Rollback

You need to know whether rolling back to a previous runtime version is possible and which program revisions are compatible. Rolling back the runtime does not automatically reverse side effects that have already occurred; business actions need separate compensation mechanisms.

## 29. Common Integration Pitfalls

**Exposing entire host objects to the DSL.** Programs can access unintended data or methods. Use DTOs and narrow host APIs.

**Mixing engine configuration with execution context.** Data or permissions from a previous request can leak into the next request. Create a separate context for each execution.

**Parsing only at execution time.** Users discover errors too late, and the host struggles to distinguish publish errors from runtime errors. Separate parse/validate and execute.

**Trusting stale validation.** Schemas or policies may change after publishing. Re-check context-dependent conditions at execution time.

**Giving host functions overly broad permissions.** A sandbox cannot protect the system if the host API allows access to any resource. Use capabilities and per-call authorization.

**Not limiting resources.** Loops or large queries can exhaust the host. Set deadlines, instruction budgets, and quotas.

**Sharing mutable state across executions.** Multiple requests can read/write each other's variables. Keep execution environments separate and engine configuration immutable.

**Letting the DSL perform arbitrary side effects.** Retries or replays can send duplicate actions. Separate decisions from commands or use idempotency.

**Not handling cancellation.** The client disconnects, yet the worker keeps running and consuming resources. Propagate cancellation and have a termination mechanism.

**Not versioning programs and runtime.** Old results are hard to reproduce after upgrades. Record language/runtime/schema versions.

**Caches missing dependencies.** ASTs or compiled artifacts can become stale after schema/function registry changes. Include relevant versions in the cache key.

**Logging entire sources and inputs.** Can expose sensitive data. Use structured metadata, masking, and retention policies.

## 30. Process for Designing DSL Embedding in an Application

Implementation can follow this sequence:

1. Identify the business problem and the logic suitable for representation in a DSL.
2. Identify program authors and their level of trust.
3. Choose an integration model: library, process worker, service, or sandbox.
4. Define the host API facade and the parse/validate/execute lifecycle.
5. Design program storage, immutable revisions, and language versioning.
6. Build an execution context containing principal, tenant, input, and deadline.
7. Transfer data through typed DTOs or explicit schemas.
8. Register host functions via allowlists and capabilities.
9. Establish error mapping, diagnostics, and cancellation.
10. Set resource limits and isolation appropriate to the threat model.
11. Define transaction boundaries and how side effects are handled.
12. Design concurrency, worker pools, and caching.
13. Integrate an editor, preview, and dry run if needed by the product.
14. Add logging, tracing, auditing, and metrics.
15. Test security, tenant isolation, concurrency, and recovery.
16. Manage versions, migrations, rollouts, and rollbacks.
17. Monitor performance and update the host API according to a compatibility policy.

## 31. Self-Check Questions

1. What is embedding a DSL in an application, and what problem does it solve?
2. How do the responsibilities of a host application and a DSL runtime differ?
3. Compare in-process libraries, process workers, runtime services, and sandbox modules.
4. Why should a host provide a facade instead of letting every module call the interpreter directly?
5. How should parse, validate, and execute be separated?
6. How do a program definition, an immutable revision, and an execution instance differ?
7. What information should an execution context contain, and why should it be immutable?
8. What risks do typed DTOs and serialization boundaries help prevent?
9. What metadata should a host function registry describe?
10. How does capability-based integration restrict access permissions?
11. How do you distinguish parse errors, semantic errors, runtime errors, and host function errors?
12. How do timeouts, cancellation, and resource limits protect the host?
13. Why is an in-process interpreter not automatically a sandbox?
14. How must multi-tenancy be controlled across programs, inputs, capabilities, caches, and outputs?
15. How do you prevent mutable state leakage between concurrent executions?
16. Why should decision results be separated from side effects?
17. Which types of workloads are synchronous and asynchronous APIs suited for?
18. What metadata must be recorded to observe and reproduce an execution?
19. When schema or runtime versions change, what migrations and compatibility checks are needed?
20. Design an architecture for embedding a pricing DSL into an e-commerce application, specifying the host API, context, capabilities, error handling, and execution limits.

Embedding a DSL brings domain-specific rule and behavior expression inside an application while keeping data, permissions, and lifecycle under the host's control. When API boundaries are clear, contexts are constrained, executions are cancellable, and every capability is checked, the DSL becomes a governed extension of the product rather than an uncontrolled execution path.
