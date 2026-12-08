# Host API

## 1. What is a Host API in DSL Application Integration?

In an application with an embedded Domain-Specific Language (DSL), the **host** is the application or platform that houses the DSL runtime, compiler, editor, or plugin engine. A host can be an IDE, server, desktop application, workflow platform, or business service.

A **host API** is the set of interfaces, services, contexts, events, and capabilities that the host provides so a DSL program, plugin, or extension can interact with the host application.

For example, a workflow DSL embedded in an order management application may need to:

- Read order information.
- Check user permissions.
- Record a decision in the system.
- Emit events for other components to handle.
- Write logs and report progress.
- Access configurations or resources managed by the host.

Instead of letting DSL code directly access the database, filesystem, or internal application objects, the host exposes controlled capabilities:

~~~text
DSL source
    |
    v
Parser / Compiler
    |
    v
DSL runtime
    |
    v
Host API boundary
    |
    +---- Order service
    +---- Authorization service
    +---- Event publisher
    +---- Audit service
    +---- Resource resolver
~~~

The host API is the contract between the DSL runtime and the host application. It enables the DSL to do work in a real environment while letting the host control permissions, lifecycle, data, and side effects.

## 2. Roles of the Host and the DSL Runtime

The host and the DSL runtime have distinct responsibilities.

| Component | Primary responsibility |
|---|---|
| Host application | Manages users, resources, configuration, and application services |
| DSL compiler | Parses, type-checks, and compiles DSL source |
| DSL runtime | Executes compiled programs or processes |
| Host API | Provides capabilities to the runtime and extensions |
| Adapter | Translates the DSL contract to specific host APIs/services |
| Plugin/extension | Adds permitted syntax, functions, validators, or behaviors |

The host does not necessarily need to know the details of every DSL statement. Likewise, the runtime should not depend on internal implementation details of the host application.

### 2.1 What is the Host Responsible For?

The host is typically responsible for:

- Initializing and shutting down the runtime.
- Providing configuration and services.
- Authenticating identity and checking permissions.
- Managing transactions or resource scopes.
- Providing the clock, logging, and tracing.
- Emitting and receiving events.
- Managing cancellation, timeouts, and quotas.
- Isolating execution contexts across requests or tenants.
- Persisting results and audit records according to application policy.

### 2.2 What is the DSL Runtime Responsible For?

The runtime is responsible for:

- Running the defined semantics of the DSL.
- Managing variables, scopes, and evaluation.
- Calling capabilities through the host API contract.
- Returning results and diagnostics in the published types.
- Respecting cancellation and execution budgets.

The runtime should not infer access permissions solely from function or variable names in the DSL source.

## 3. Defining the Host API Boundary

Before designing interfaces, you need to determine what is allowed to cross the boundary.

Some examples:

| DSL need | Suitable host API |
|---|---|
| Look up an order | OrderReader |
| Update status | OrderCommands |
| Check permissions | Authorization |
| Send notifications | NotificationPublisher |
| Record audit | AuditSink |
| Get current time | Clock |
| Read permitted files | ResourceResolver |
| Emit events | EventPublisher |

### 3.1 Capability-Based APIs

Grant the runtime only the specific capabilities it needs. For example, a policy DSL that only needs to read order information can receive `OrderReader` without receiving `OrderWriter`.

### 3.2 Business-Domain APIs

Interface names should reflect the domain, such as `PaymentService`, `CustomerDirectory`, or `InventoryReservation`. Avoid exposing a catch-all interface like `ApplicationUtils` with hundreds of unrelated methods.

### 3.3 Keep Implementations Behind Interfaces

The host can swap databases, message brokers, or internal frameworks without breaking the DSL contract if the public interfaces preserve their semantics.

### 3.4 Avoid Implementation Leakage

Public APIs should not return ORM entities, servlet requests, UI widgets, or internal framework objects if the DSL runtime does not need those details. Use DTOs or stable domain value objects.

## 4. Designing Host API Interfaces

A host API should be small, strongly typed, accurately describe its behavior, and be easy to mock during testing.

Example:

~~~java
public interface OrderReader {
    Optional<OrderView> findById(OrderId id);
}

public interface OrderCommands {
    OrderUpdateResult changeStatus(
        OrderId id,
        OrderStatus newStatus,
        CommandContext context
    );
}
~~~

### 4.1 Small, Focused Interfaces

Separating reads and writes helps grant permissions on a least-privilege basis. Small interfaces also simplify test doubles and limit dependencies.

### 4.2 Use Domain Types

`OrderId`, `Money`, `CustomerId`, and `OrderStatus` express meaning more clearly than generic strings or numbers. Domain types help the compiler and API catch mix-ups early.

### 4.3 Return Typed Results

A business operation can return:

~~~java
public sealed interface OrderUpdateResult {
    record Updated(OrderView order) implements OrderUpdateResult {}
    record Rejected(String reasonCode) implements OrderUpdateResult {}
    record NotFound() implements OrderUpdateResult {}
    record Conflict(long currentVersion) implements OrderUpdateResult {}
}
~~~

Explicit result types help the DSL handle known outcomes. Infrastructure errors can be represented by exceptions or error results according to a consistent contract.

### 4.4 Avoid Ambiguous Nulls

If a resource is not found, use `Optional` or a result type. Null should not simultaneously mean not found, unauthorized, missing data, and service error.

### 4.5 Synchronous and Asynchronous APIs

If an operation may wait on long I/O, the host API can use `CompletionStage`, `Future`, or a dedicated async abstraction:

~~~java
CompletionStage<Optional<OrderView>> findById(OrderId id);
~~~

The runtime needs to define how asynchronous calls are awaited, cancelled, and timed out.

## 5. Host Context and Execution Context

The DSL runtime typically needs a context for each execution. The context contains information about the current run and the capabilities permitted for use.

Example:

~~~java
public interface HostContext {
    String executionId();
    String tenantId();
    Principal principal();
    Clock clock();
    CancellationToken cancellation();
    <T> T service(Class<T> serviceType);
}
~~~

This is an illustrative interface; real APIs may use dependency injection instead of service lookup.

### 5.1 Execution Identity

`executionId` identifies a single DSL run. It helps correlate logs, traces, tasks, events, and audit records.

### 5.2 Tenant Context

Multi-tenant applications must preserve tenant identity throughout the execution. The runtime must not use another tenant's context when reusing a worker or thread.

### 5.3 Principal

The principal represents the user or service identity on whose behalf the run is acting. The host must distinguish between the identity that initiated the execution and the identity that handlers use to access resources.

### 5.4 Clock

Injecting a `Clock` gives the DSL consistent and testable time. Do not let individual functions call the system clock directly if results need to be reproducible.

### 5.5 Cancellation Token

The runtime can inspect the token before or during long operations. The host must define which tasks support cancellation and how status is reported when cancelled.

### 5.6 Context Scope

Contexts should have clear scopes: application, tenant, session, process, or request. Never store request-specific data in singleton services.

## 6. Providing Services to the DSL Runtime

The host needs a mechanism for the runtime to discover and invoke services.

### 6.1 Constructor Injection

With a fixed set of services, constructor injection is simple and easy to test:

~~~java
public final class WorkflowRuntime {
    private final OrderReader orders;
    private final Authorization authorization;

    public WorkflowRuntime(
        OrderReader orders,
        Authorization authorization
    ) {
        this.orders = orders;
        this.authorization = authorization;
    }
}
~~~

### 6.2 Service Registry

A registry can register capabilities by type or ID:

~~~java
registry.register(OrderReader.class, orderReader);
registry.register(Authorization.class, authorization);
~~~

A registry is useful when the host allows extensions or services vary by tenant. Service types, scopes, and permissions must be verified before granting access.

### 6.3 Dependency Injection Container

The host can use an existing DI container to instantiate adapters and the runtime. However, the DSL runtime should not depend directly on a specific container if portability is desired.

### 6.4 Avoid Arbitrary Global Service Locators

Global static registries make dependencies hard to see, hard to isolate in tests, and prone to leaking across executions. If a registry is needed, bind it to a context or runtime instance with a clear lifecycle.

### 6.5 Service Scope

Services can be singleton, tenant-scoped, session-scoped, or execution-scoped. Choose a scope that matches the service's state and thread safety.

## 7. Mapping DSL Functions to Host Services

DSLs typically represent host API calls as functions or actions.

Example DSL source:

~~~text
let order = host.orders.find(orderId)

if order.status == "PENDING" {
  host.orders.approve(order.id)
}
~~~

The compiler can resolve `host.orders.find` to a registered function descriptor. The runtime invokes the implementation through an adapter.

~~~text
DSL call
   |
   v
Symbol resolution
   |
   v
Function descriptor
   |
   v
Runtime adapter
   |
   v
Host service
~~~

### 7.1 Function Descriptor

A descriptor may contain:

- Stable name or ID.
- Parameter types.
- Return type.
- Required capabilities.
- Purity or side effects.
- Async/sync behavior.
- Timeout and cancellation support.
- Contract version.

### 7.2 Static Type Checking

If a function expects `OrderId`, the compiler should reject passing `CustomerId`. Checking before execution catches configuration errors early and provides source locations.

### 7.3 Overload Resolution

If multiple functions share a name, the DSL needs unambiguous overload rules. Do not choose based on reflection order or nondeterministic implicit casts.

### 7.4 Host Namespaces

Namespaces like `host.orders` or `app.notifications` distinguish integrated functions from built-in language functions.

### 7.5 Disallow Arbitrary Invocation

Do not let DSL source pass arbitrary class or method names to be called via reflection. Only registered and authorized functions should be resolved.

## 8. Data Crossing the Host API

The host API must define how data is transferred between the DSL type system and the domain model.

### 8.1 DTOs and Domain Objects

DTOs are data structures for exchange. Domain objects may contain behavior, invariants, and internal dependencies. It is usually better to return DTOs or immutable views rather than letting the DSL directly mutate ORM-managed entities.

### 8.2 Mapping

The adapter is responsible for converting:

- DSL primitives to domain types.
- DSL records to request DTOs.
- Host results to DSL values.
- Host errors to runtime error types.

### 8.3 Null and Missing

The contract must distinguish absent fields, null, and default values if they have different semantics.

### 8.4 Decimals and Currency

Do not use floating-point types for monetary calculations requiring exactness. Use `Money` or a decimal type with currency, scale, and a rounding policy.

### 8.5 Date, Time, and Timezone

Distinguish `Instant`, `LocalDate`, `LocalDateTime`, and `ZonedDateTime`. The host API must publish timezone and precision expectations.

### 8.6 Collections and Pagination

Do not return massive datasets in a single call. Use pages/cursors or streams with limits and cancellation.

### 8.7 Immutable Data

Returned values should be immutable or have clear ownership. If the DSL mutates an object shared with the host, it can break invariants and create race conditions.

## 9. Transactions and Side Effects

A host function may only read data or may produce side effects.

| Operation kind | Example | Considerations |
|---|---|---|
| Read-only | Read order | Snapshots, read permissions, caching |
| Pure computation | Calculate fee | Determinism |
| Local write | Update status | Transactions, validation |
| External effect | Send email | Retries, idempotency |
| Event publication | Emit OrderApproved | Outbox, ordering |

### 9.1 Read/Write Separation

Separating queries and commands makes it clear which operations have side effects. CQRS principles can be applied where appropriate, without forcing an overly complex architecture onto every DSL.

### 9.2 Transaction Boundaries

The host must decide whether a transaction wraps a single function, a task, a process step, or an entire execution. A long transaction spanning multiple network calls is usually inappropriate.

### 9.3 Do Not Hold Transactions While Waiting for Users

If a workflow has a long-running approval step, do not hold a database transaction open for the entire wait. Persist state and open a new transaction when resuming.

### 9.4 Idempotency

For commands that may be retried, use an idempotency key tied to the execution or business operation. The host must specify how the same key with a different payload is handled.

### 9.5 Outbox

If updating the database and publishing an event must be consistent, the host can write the event to an outbox within the same transaction and let a publisher emit it afterward.

## 10. Events and Callbacks from the Host

The host can notify the runtime or extensions of changes via events.

Example:

~~~java
public interface HostEventListener {
    void onEvent(HostEvent event);
}
~~~

Events may include:

- `ApplicationStarted`.
- `WorkspaceOpened`.
- `DocumentChanged`.
- `ConfigurationUpdated`.
- `UserSignedOut`.
- `ResourceDeleted`.
- `ExecutionCancelled`.

### 10.1 Event Contract

An event should have an ID, type, timestamp, schema version, source, and typed payload.

### 10.2 Subscribe and Unsubscribe

Extensions must register listeners and unregister them upon disposal. Otherwise, the host may retain references to a closed plugin, causing memory leaks.

### 10.3 Event Ordering

If ordering matters, the contract must specify ordering guarantees and scope, such as per document or per aggregate.

### 10.4 Duplicate Events

Events may be redelivered. Listeners should handle them idempotently or deduplicate when events have side effects.

### 10.5 Do Not Block the Event Thread

Callbacks should not perform long I/O on the UI thread or event dispatch thread. The host must specify which executor callbacks run on.

### 10.6 Backpressure

If events arrive faster than consumers can process them, queue limits, coalescing, dropping policies, or flow control are required.

## 11. Synchronous, Asynchronous, and Concurrency

Host APIs may be called from multiple executions simultaneously.

### 11.1 Thread-Safety Contract

Every service must document whether it is thread-safe. If not, the runtime must serialize calls or create separate instances per execution.

### 11.2 Do Not Share Mutable Contexts

Do not use a single mutable context across processes. Each execution needs its own state or an immutable snapshot.

### 11.3 Async APIs

Async calls prevent the runtime from blocking workers while waiting on I/O:

~~~java
CompletionStage<PaymentResult> charge(
    PaymentRequest request,
    CommandContext context
);
~~~

### 11.4 Executor Ownership

The host should define who manages thread pools and executor lifecycles. Plugins should not spawn unbounded threads on their own.

### 11.5 Cancellation Propagation

If a process is cancelled, the runtime must propagate cancellation to async operations and host services. Services must specify whether cancellation stops the underlying operation or merely stops waiting for the result.

### 11.6 Timeouts

A timeout in the runtime does not guarantee that an external server has stopped processing. Commands with side effects still need idempotency.

### 11.7 Reentrancy

Host callbacks may invoke the runtime again or trigger other events. You must define whether the API supports reentrant calls to avoid deadlocks or unbounded recursion.

## 12. Lifecycle of the Host API and Runtime

Host APIs are typically used across multiple phases:

~~~text
Host startup
    |
    v
Create API services
    |
    v
Create DSL runtime
    |
    v
Register functions / extensions
    |
    v
Execute programs
    |
    v
Cancel / drain executions
    |
    v
Dispose runtime and services
    |
    v
Host shutdown
~~~

### 12.1 Initialization

Services must be initialized before the runtime can call them. If a service depends on configuration or credentials, initialization must fail clearly when they are missing.

### 12.2 Registration

The host registers functions, types, event listeners, and capabilities before compiling or executing programs that require them.

### 12.3 Activation

Extensions may have an activation step after the host verifies dependencies and permissions.

### 12.4 Shutdown

The host should stop accepting new executions, let running executions complete or cancel within a deadline, and then dispose of resources.

### 12.5 Idempotent Disposal

Disposal should be safe to call repeatedly per contract, or the runtime must guarantee it is called exactly once.

### 12.6 Long-Running Processes

A DSL process may outlive a single service version. The host must decide whether running processes continue using an old API snapshot, are migrated, or are safely stopped during deployment.

## 13. Error Handling Across the Host Boundary

Errors from host services must be translated into a form the DSL runtime understands.

### 13.1 Error Categories

Errors can be categorized as:

- Validation error.
- Not found.
- Permission denied.
- Conflict.
- Rate limited.
- Timeout.
- Dependency unavailable.
- Internal host error.

### 13.2 Stable Error Codes

DSLs should rely on stable error codes rather than parsing messages. Messages may be localized or reworded for clarity.

### 13.3 Recoverable vs. Fatal

A validation error may be handled by a business branch. A runtime corruption error may force execution to stop. The contract must distinguish them.

### 13.4 Do Not Swallow Errors

Adapters should not catch all exceptions and return null or a default success. Errors must be intentionally translated while preserving cause and correlation.

### 13.5 Error Isolation

A failure in one extension should not bring down the entire host if the extension is designed to run isolated. The host must define which errors are allowed to propagate.

### 13.6 Diagnostics

Diagnostics should link a function call to its source location in the DSL, function ID, error code, and execution ID.

## 14. Security and Capability Control

The host API is a critical security boundary because a DSL may execute source provided by users or tenants.

### 14.1 Least Privilege

Grant only necessary capabilities. A DSL used for pricing does not need permission to delete customers or read system files.

### 14.2 Authentication and Authorization

The host identifies the principal and checks permissions for each resource/action. Checks can occur at compile time to catch errors early and again at execution time to protect resources.

### 14.3 Capability Allowlist

An execution may receive a list of permitted functions:

~~~text
allowedCapabilities:
  - orders.read
  - pricing.calculate
  - audit.write
~~~

The compiler can report an error if the source references a function outside the allowlist; the runtime must still enforce permissions to prevent bypasses.

### 14.4 Tenant Isolation

All queries must be scoped by tenant context. Never trust a `tenantId` passed directly by DSL source; the host must verify the tenant from the execution identity.

### 14.5 Resource Limits

Limit execution time, API call counts, records read, payload sizes, memory, and concurrency to prevent abuse.

### 14.6 Secret Handling

Do not expose secrets as ordinary DSL variables. The host should provide dedicated references or operations, redact values in logs, and restrict scope.

### 14.7 Sandboxing

Host API capability control does not replace a sandbox if the DSL permits running scripts or native code. Process/runtime isolation is needed when the threat model demands it.

### 14.8 Auditing

Record who or which service initiated the execution, which functions/capabilities were called, affected resources, and outcomes at the necessary level. Avoid logging unnecessary secrets or sensitive payloads.

## 15. APIs for Editors and Language Servers

In an IDE application, the host API can provide features for the DSL editor.

For example:

- Retrieving document content and URI.
- Accessing workspace/project.
- Publishing diagnostics.
- Providing completion items.
- Showing hovers and code actions.
- Reading configuration.
- Watching document changes.
- Resolving symbols and navigation.

### 15.1 Editor Context

The API should provide versioned document snapshots. When processing asynchronously, the server must check the document version before publishing diagnostics so stale results do not overwrite newer ones.

### 15.2 UI Thread

UI update operations must run on the UI thread according to the host's contract. Heavy parsing and semantic analysis should run off the UI thread.

### 15.3 Workspace Scope

An editor may have multiple projects open. Services should receive an explicit workspace/project context rather than relying on a global active project.

### 15.4 Capability Negotiation

A Language Server should only use extension methods advertised by the client. The host API can provide a common abstraction so the runtime does not depend on a specific editor.

## 16. APIs for Server Applications and Workflow Platforms

On servers, host APIs typically connect the DSL to domain services and infrastructure.

### 16.1 Request-Scoped Context

An execution may receive a request ID, tenant, principal, locale, deadline, and correlation ID.

### 16.2 Service Identity

Background executions may run after the initial HTTP request has finished. The host must establish a service identity or time-bounded delegation token rather than holding onto an invalid session object.

### 16.3 Transaction and Workflow Boundaries

The host must coordinate transactions with process steps. Do not hold a transaction open throughout a long-running workflow.

### 16.4 Queues and Background Execution

The host API can allow the runtime to enqueue tasks, persist execution state, and resume after a worker restart.

### 16.5 Multi-Instance Deployment

If multiple host instances process work, contexts and service registries must support distributed environments. Do not assume in-memory singletons are shared across the cluster.

## 17. APIs for Desktop and Embedded Applications

Desktop applications can provide APIs for a DSL to control documents, projects, or peripheral devices.

### 17.1 Native Resource Wrappers

Do not expose arbitrary native handles to the DSL. Use wrappers with clear ownership and lifecycles.

### 17.2 UI Actions

A DSL may ask the host to open dialogs or notifications, but you must define whether the action is blocking or async and whether it can run while the application is in the background.

### 17.3 File Access

File APIs should use permitted URIs or resource handles instead of arbitrary absolute paths.

### 17.4 Device Access

If the host integrates printers, cameras, or devices, permissions, timeouts, resource cleanup, and handling of device disconnects are required.

## 18. Host API and Plugin Architecture

The host can extend its API using plugins:

~~~text
Host
 |
 +-- Core services
 |
 +-- Plugin registry
       |
       +-- Finance extension
       +-- Reporting extension
       +-- Editor extension
~~~

### 18.1 Extension Descriptor

A plugin descriptor can declare ID, version, API compatibility range, dependencies, capabilities, and configuration schema.

### 18.2 Registration Contract

Plugins register functions, types, event listeners, or services via APIs provided by the host.

### 18.3 Dependency Resolution

The host must verify plugin dependencies and version ranges before activation. Do not activate a plugin if required capabilities are absent.

### 18.4 Failure Isolation

The host must decide whether a plugin failing during initialization prevents the application from starting or merely disables that extension.

### 18.5 Unloading

When unloading a plugin, listeners, tasks, threads, caches, and references must be cleaned up. If the plugin has running executions, the host must drain or cancel them according to policy.

## 19. Versioning the Host API

The host API may be used by multiple versions of runtimes and plugins. Therefore, a clear versioning policy is needed.

### 19.1 Separate API Version

The host API version does not have to match the application version. A separate API level or capability set can be published.

### 19.2 Semantic Versioning

If using SemVer:

- MAJOR for breaking changes.
- MINOR for backward-compatible new capabilities.
- PATCH for bug fixes that do not alter the contract.

The public API surface must be defined so it is clear which parts are guaranteed.

### 19.3 Capability Negotiation

Instead of checking only a version number, a runtime/plugin can ask the host which capabilities it supports:

~~~java
if (host.supports("orders.read.v2")) {
    // Use the newer contract.
}
~~~

Capabilities should have stable IDs and documented semantics.

### 19.4 Deprecation

When changing an API:

1. Introduce the new API.
2. Maintain the old API during a support window.
3. Mark it deprecated and provide an adapter.
4. Track usage.
5. Remove it in a major release or on a published schedule.

### 19.5 Long-Lived Executions

Already-started processes may reference old function descriptors. The host needs to keep compatible implementations, snapshot contracts, or migrate executions at safe checkpoints.

## 20. Adapters and Anti-Corruption Layers

The host API does not necessarily mirror the APIs of external systems directly. Adapters translate between the two models.

~~~text
DSL runtime
    |
    v
Stable host API
    |
    v
Adapter
    |
    v
External system API
~~~

For example, the DSL calls `OrderReader.findById`. An adapter can fetch data from a REST service today and a database repository tomorrow without the DSL needing to change.

### 20.1 Mapping Types

The adapter converts domain values, DTOs, and errors between the two contracts.

### 20.2 Mapping Errors

HTTP 404 can map to `NotFound`; HTTP 429 to `RateLimited`; timeouts to `DependencyUnavailable` or `Timeout` according to the contract.

### 20.3 Retries and Circuit Breakers

Adapters can apply selective retries, timeouts, and circuit breakers. Do not blindly retry business errors or non-idempotent commands.

### 20.4 Anti-Corruption Layer

If an external system uses a different data model or terminology, the adapter keeps those differences out of the DSL domain model.

### 20.5 Avoid Adapters That Lose Semantics

Do not convert all errors to `false` or all missing values to empty strings. Preserve important distinctions from the source.

## 21. Host API Configuration

The host API may depend on endpoints, timeouts, quotas, or feature flags.

### 21.1 Configuration Model

~~~java
public record HostApiConfiguration(
    Duration requestTimeout,
    int maximumCallsPerExecution,
    URI serviceEndpoint
) {}
~~~

### 21.2 Configuration Scope

Distinguish application-wide, tenant-specific, and execution-specific configuration. Do not put secrets or user context into global configuration.

### 21.3 Immutable Snapshots

Each execution can use a configuration snapshot so behavior remains consistent throughout the run.

### 21.4 Dynamic Updates

If the host supports reloading, specify whether in-flight executions use the old snapshot or pick up new changes.

### 21.5 Secret Providers

Credentials should be resolved from a secret manager using the required service identity and scope. Do not store raw credentials in DSL source or plugin descriptors.

## 22. Observability and Diagnostics

The host API must help operators understand which services the runtime called and what the outcomes were.

### 22.1 Structured Logs

Logs may include:

- `executionId`.
- `tenantId`.
- `functionId`.
- `serviceName`.
- `duration`.
- `result category`.
- `errorCode`.
- `correlationId`.

Do not log full arguments if they contain sensitive information.

### 22.2 Metrics

Useful metrics include call counts per function, latency, error rate, timeouts, retries, quota rejections, active executions, and queue depth.

### 22.3 Distributed Tracing

A trace can connect the DSL execution, host adapter, and external service calls. Propagate trace context across async boundaries.

### 22.4 Source Mapping

When a host call fails, the diagnostic should point back to the function call in the DSL source using source ranges preserved by the compiler.

### 22.5 Audit Trail

For sensitive commands, record who called it, which function, which resource, the outcome, and the execution identity. Keep audit payloads to the minimum required.

## 23. Testing the Host API

The host API should be tested at the interface level, adapter level, and runtime integration level.

### 23.1 Adapter Unit Tests

Verify request/response mapping, type conversion, error conversion, timeouts, and cancellation.

### 23.2 Contract Tests

Verify that implementations adhere to the interface contract: types, outcomes, error codes, thread-safety assumptions, and idempotency behavior.

### 23.3 Runtime Integration Tests

Run a DSL program that calls host functions and verify:

- Functions resolve correctly.
- Inputs are type-checked.
- Capabilities are checked.
- Outputs map back to DSL values.
- Source locations appear in diagnostics.

### 23.4 Security Tests

Verify permission denials, tenant isolation, disallowed functions, secret redaction, and resource limits.

### 23.5 Concurrency Tests

Run multiple concurrent executions to detect context leakage, shared mutable state, and race conditions.

### 23.6 Lifecycle Tests

Verify startup, partial initialization failures, cancellation, shutdown, and plugin unloading.

### 23.7 Compatibility Tests

Run older plugin/runtime versions against newer host APIs across the supported version matrix.

## 24. Common Mistakes

### Exposing the Entire Application Object

The DSL gains access to too many internal details and becomes locked to the host's framework.

**Fix:** expose small interfaces organized by capability and domain.

### Using Global Mutable Context

Executions belonging to one tenant or user can see data from another execution.

**Fix:** create scoped contexts and pass them explicitly.

### Using Reflection to Call Arbitrary Methods

DSL source can invoke internal or unsafe methods.

**Fix:** function registries, descriptors, and allowlists.

### Not Defining Lifecycle

Services are disposed of too early, or listeners/plugins remain retained after shutdown.

**Fix:** publish clear initialization, activation, drain, and disposal semantics.

### Not Defining a Threading Model

Callbacks update the UI from a background thread, or non-thread-safe services are called concurrently.

**Fix:** define executors, thread safety, and async contracts.

### Returning Null or Unstructured Exceptions

The DSL cannot distinguish not found, permission denied, and service unavailable.

**Fix:** typed results and stable error codes.

### Not Limiting Capabilities

A script or plugin can access resources beyond its business scope.

**Fix:** least privilege, capability allowlists, and tenant isolation.

### Adapters Hiding Errors

Adapters return default values when external services fail, leading to wrong business decisions.

**Fix:** explicit error mapping and never turning errors into fake successes.

### Not Versioning the API

Old plugins break after the host is upgraded.

**Fix:** API versioning, capability negotiation, compatibility matrices, and deprecation policies.

## 25. Host API Design Process

When integrating a DSL into an application, you can follow these steps:

1. **Identify use cases:** what does the DSL need to read, write, or trigger?
2. **Identify trust boundaries:** who writes the source, who triggers execution, and what data is untrusted?
3. **Select capabilities:** expose only the required services.
4. **Design contracts:** types, inputs/outputs, errors, nullability, and semantics.
5. **Define contexts:** execution, tenant, principal, clock, deadline, and cancellation.
6. **Choose service scopes:** singleton, tenant, session, or execution.
7. **Design the function registry:** IDs, type signatures, permissions, and side-effect metadata.
8. **Define transactions:** command boundaries, idempotency, and event publication.
9. **Define the async/threading model:** executors, timeouts, cancellation, and backpressure.
10. **Design the lifecycle:** startup, registration, activation, drain, and disposal.
11. **Protect the API:** authentication, authorization, allowlists, quotas, and secret handling.
12. **Version:** API levels, capability negotiation, and deprecation.
13. **Add observability:** logs, metrics, traces, diagnostics, and auditing.
14. **Test:** adapters, contracts, runtime, security, concurrency, and compatibility.

## 26. Comprehensive Example: Host API for an Order Processing DSL

An e-commerce application embeds a DSL to describe approval policies.

### 26.1 Host Contracts

~~~java
public interface OrderReader {
    Optional<OrderView> find(OrderId id);
}

public interface OrderCommands {
    ApprovalResult approve(
        OrderId id,
        ApprovalContext context
    );
}

public interface AuditSink {
    void record(AuditEvent event);
}
~~~

The host only grants `OrderReader`, `OrderCommands`, and `AuditSink` to the policy runtime.

### 26.2 DSL Source

~~~text
let order = host.orders.find(input.orderId)

if order.isEmpty {
  return decision.reject("ORDER_NOT_FOUND")
}

if order.value.total > 10000000 {
  return decision.requireReview("HIGH_VALUE_ORDER")
}

host.orders.approve(order.value.id)
host.audit.record("ORDER_APPROVED")
return decision.approve()
~~~

This is illustrative syntax. The compiler must resolve the host functions and type-check before execution.

### 26.3 Runtime Flow

~~~text
User submits order
       |
       v
Host authenticates principal
       |
       v
Host creates execution context
       |
       v
DSL runtime evaluates policy
       |
       +---- OrderReader
       |
       +---- Authorization check
       |
       +---- OrderCommands
       |
       +---- AuditSink
       |
       v
Host records decision and result
~~~

### 26.4 Security

The host verifies that the principal has permission to read and approve the corresponding order. The DSL cannot switch to another tenant by passing an arbitrary `tenantId`.

### 26.5 Transactions

The approval command and audit record require consistency according to business rules. The host can write the decision and an outbox event within a single transaction; the DSL should not open database connections on its own.

### 26.6 Failure Handling

If `OrderReader` is unavailable, the runtime returns `DependencyUnavailable`. It must not treat that error as the order not existing or automatically approve it.

### 26.7 Observability

Logs and traces link `executionId`, `orderId`, `principal`, `functionId`, and `correlationId`. Auditing records the outcome without storing all sensitive inputs.

## 27. Self-Check Questions

1. How do the responsibilities of the host and the DSL runtime differ?
2. Which components is the host API a contract between?
3. Why should small capability-based interfaces be exposed instead of the entire application object?
4. What are the pros and cons of constructor injection versus a service registry?
5. What information does an execution context need?
6. How do function descriptors support the compiler and runtime?
7. Why should a DSL not be allowed to call arbitrary methods via reflection?
8. How should DTOs and domain entities be used across the boundary?
9. How does a host API need to handle null, money, time, and pagination?
10. What roles do transaction boundaries and idempotency play?
11. When do event listeners need to unsubscribe?
12. How should thread safety, executor ownership, and cancellation be defined?
13. In what order should a host runtime shut down?
14. How do stable error codes help a DSL handle errors?
15. How do capability allowlists and tenant isolation protect the host?
16. In what ways does a host API for an editor differ from a host API for a server?
17. What lifecycles and capabilities should a plugin API expose?
18. How do versioning and capability negotiation help support older plugins?
19. What is the purpose of adapters and anti-corruption layers?
20. What kinds of tests are needed to verify a host API?

The host API is a controlled bridge between the DSL and the host application. When capabilities, contexts, data, lifecycles, errors, concurrency, security, and versioning are clearly defined, a DSL can integrate deeply with an application while maintaining a stable, testable, and evolvable boundary.
