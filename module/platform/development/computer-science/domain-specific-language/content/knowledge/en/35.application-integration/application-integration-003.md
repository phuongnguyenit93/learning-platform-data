# Engine Lifecycle

When an application integrates a Domain-Specific Language (DSL), the engine is the component that turns language definitions into executable behavior. Depending on the type of DSL, the engine may parse and evaluate expressions, apply rules, orchestrate workflows, validate schemas, execute queries, or generate output. The engine typically must be initialized alongside the application, load configurations and modules, prepare definitions, serve multiple executions, manage resources, and terminate safely when the application stops.

**Engine lifecycle** describes the phases from creating the engine to closing it, along with the states, responsibilities, and transition conditions in each phase. The lifecycle may include bootstrap, configuration, loading languages/modules/plugins, compiling or validating definitions, publishing/deploying, starting, executing, pausing or reloading, draining, and shutting down. Each phase must define owned resources, error handling, permitted state transitions, and which APIs the application may call.

For example, a Java application embedding a workflow DSL might do:

~~~java
EngineConfig config = EngineConfig.builder()
    .definitionDirectory(Path.of("workflows"))
    .workerCount(8)
    .build();

try (WorkflowEngine engine = WorkflowEngine.create(config)) {
    engine.loadDefinitions();
    engine.start();

    ProcessInstance instance =
        engine.startProcess("OrderFulfillment", input);

    ProcessResult result = engine.await(instance.id());
}
~~~

This is an illustrative API. A real engine may use dependency injection, a service container, asynchronous APIs, or a distributed runtime. What matters is that the application clearly understands when the engine is ready, which definitions are loaded, which instances are running, who owns the resources, and how to stop without losing in-progress work.

The engine lifecycle is not synonymous with the lifecycle of a process instance. An engine can live for days and serve thousands of instances; each instance may finish in milliseconds or wait for external events for hours. The engine lifecycle manages the runtime service and shared resources, whereas the instance lifecycle manages a specific execution. Distinguishing these two levels enables accurate design of integration, shutdown, scaling, and recovery.

## 1. What is an Engine in a DSL Integration Architecture?

An engine is the runtime component that understands the semantics of a DSL and provides operations for the application to use that language. The engine can run in the same process as the application or operate as a separate service.

An engine is typically responsible for:

- Loading language definitions, schemas, rule sets, workflows, or modules.
- Checking syntax, types, references, and constraints.
- Compiling or preparing definitions into an executable form.
- Providing a runtime context and APIs to start execution.
- Orchestrating tasks, evaluating rules, or running an interpreter.
- Managing caches, workers, schedulers, connections, and resources.
- Recording execution state, events, diagnostics, and metrics.
- Supporting reload, version pinning, pause, resume, and recovery if designed to do so.
- Releasing resources upon closing.

### Engine and DSL Definition

A DSL definition is a description of logic or structure. The engine is the component that interprets or executes that description. Definitions may reside in files, databases, registries, or built artifacts.

### Engine and Application

The application is the host system providing authentication, APIs, persistence, domain services, and user interfaces. The engine is typically invoked by the application as a capability. It does not necessarily own all business data or decide every transaction concern.

### Engine and Runtime Instances

One engine can serve multiple execution contexts. For instance, a workflow engine creates process instances; a rule engine creates decision executions; an expression engine creates evaluation sessions. Each execution has its own input, context, state, and result.

### Engine and Compiler

A compiler transforms DSL source into an intermediate representation or executable artifact. The engine may contain the compiler or use a compiler during build/deploy phases. Not every engine compiles; an interpreter can evaluate definitions directly. The lifecycle must specify whether compilation happens at build time, startup, or when a request arrives.

## 2. Engine Deployment Models

There are multiple ways to place an engine in a system. The choice impacts latency, isolation, scaling, deployment, and ownership.

| Model | Characteristics | Suitable when |
|---|---|---|
| Embedded engine | Engine runs inside the application process. | Low latency and direct integration with objects/services are needed. |
| In-process shared engine | One engine instance is shared by multiple components in the application. | Definitions and runtime resources can be safely shared. |
| Per-tenant engine | Each tenant has its own engine or runtime partition. | Strong isolation or heavily customized configuration is needed. |
| Sidecar | Engine runs alongside the application in a separate container/pod. | Process separation is desired while keeping communication close. |
| Remote engine service | Engine runs as an independent service via APIs/messages. | Independent scaling, deployment, and operations are needed. |
| Build-time engine | Compiles DSL into artifacts before the application runs. | Early validation and reduced runtime compilation are needed. |
| Hybrid | Pre-compiles ahead of time; runtime engine executes artifacts and manages state. | Both performance and flexibility are needed. |

### Embedded Engine

An embedded engine allows direct method API calls and sharing of transactions or domain objects when supported by the framework. However, the engine can impact application memory, threads, and shutdown. Errors or memory leaks in the engine also sit within the same process boundary.

### Remote Engine

A remote engine establishes a clearer service boundary. The application sends commands or requests and receives results/events. In return, you must handle network failures, timeouts, authentication, serialization, retries, and distributed tracing.

### Build-Time vs. Runtime

Some DSLs can be compiled in CI into verified artifacts. The runtime only loads published artifacts. This reduces startup compilation costs and prevents untrusted DSL source from going straight to production. Some use cases still require dynamic definitions and runtime compilation, but they need explicit permission checks and limits.

### No Single Model Fits Every DSL

A simple expression evaluator can be embedded in the application; a workflow engine with heavy persistence and schedulers may fit better as a service; a schema validator can be generated as code and run directly at the API boundary. Choose based on lifecycle, isolation, availability, and scaling requirements.

## 3. Overall Lifecycle

A general engine lifecycle can be described as follows:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> INITIALIZING
    INITIALIZING --> CONFIGURED
    CONFIGURED --> LOADING
    LOADING --> READY
    READY --> STARTING
    STARTING --> RUNNING
    RUNNING --> RELOADING
    RELOADING --> RUNNING
    RUNNING --> DRAINING
    DRAINING --> STOPPING
    STOPPING --> TERMINATED
    INITIALIZING --> FAILED
    LOADING --> FAILED
    STARTING --> FAILED
    RUNNING --> FAILED
    FAILED --> STOPPING
    TERMINATED --> [*]
~~~

States may vary by implementation, but the meaning and valid APIs in each state must be defined.

| State | Meaning |
|---|---|
| NEW | Engine object created, not yet initialized. |
| INITIALIZING | Preparing dependencies and foundational resources. |
| CONFIGURED | Configuration validated and accepted. |
| LOADING | Loading definitions, modules, plugins, or artifacts. |
| READY | Engine finished preparing, not yet accepting new executions. |
| STARTING | Starting workers, schedulers, listeners, or services. |
| RUNNING | Engine is ready to serve operations. |
| RELOADING | Changing configuration or definitions according to policy. |
| DRAINING | Stopped accepting new work and waiting for running work. |
| STOPPING | Shutting down workers and releasing resources. |
| TERMINATED | Engine closed and cannot be reused. |
| FAILED | A lifecycle error prevents the engine from operating normally. |

### Engine State Differs from Instance State

A `RUNNING` engine may serve instances that are `WAITING`, `RUNNING`, `COMPLETED`, or `FAILED`. A `DRAINING` engine may still have running instances while rejecting new ones. These states should not be collapsed into a single `active` flag.

### Terminal State

`TERMINATED` is typically a final state. If a new engine is needed, the application should create a new engine instance rather than reusing a closed object, unless the API explicitly documents restartability.

### Failed Initialization

If initialization fails midway, the engine must roll back resources already created. An engine in `FAILED` must not be returned as though it were ready.

## 4. Bootstrap and Initialization

Bootstrap is the phase in which the application creates the engine and supplies the required dependencies.

Typical tasks include:

1. Reading application or environment configuration.
2. Creating the engine builder/factory.
3. Checking runtime version and compatibility.
4. Preparing classloaders or module resolvers.
5. Initializing dependency injection and service registries.
6. Creating caches, executors, schedulers, or connection providers if owned by the engine.
7. Loading required secret/config references.
8. Registering listeners, metrics, and tracing integrations.
9. Transitioning the engine to configured/ready according to the lifecycle contract.

### Factory and Builder

A factory or builder groups configuration choices and validates them before creating the engine.

~~~java
EngineConfig config = EngineConfig.builder()
    .engineName("orders")
    .workerCount(8)
    .maxConcurrentExecutions(200)
    .definitionSource(new FileDefinitionSource(Path.of("dsl")))
    .build();

RuleEngine engine = RuleEngine.create(config);
~~~

The API above is illustrative. The builder should return structured configuration errors, such as a negative worker count or missing definition source, rather than letting errors surface randomly during the first execution.

### Should Constructors Perform All Startup Work?

Constructors should leave objects in an easy-to-understand state. If initialization requires I/O, networking, or loading many artifacts, an explicit factory or lifecycle method usually makes error handling and startup observation cleaner.

### Idempotent Initialization

If a framework might invoke lifecycle callbacks multiple times, initialization must be guarded so it does not create duplicate schedulers, listeners, or connection pools. Synchronized state transitions and state checks before execution can prevent this.

### Partial Initialization Cleanup

If the fourth step fails after creating an executor and cache, the engine must close the already created resources. Cleanup should run in reverse order of acquisition when dependencies require it.

## 5. Engine Configuration

Engine config defines how the engine operates in a specific environment.

Common configuration groups:

- Engine identity and environment.
- Definition sources and registries.
- Worker count, queue size, and concurrency limits.
- Timeout, retry, and backoff policies.
- Cache size, TTL, and invalidation policies.
- Persistence providers and transaction boundaries.
- Classloader/module/plugin policies.
- Security principals and authorization providers.
- Metrics, logging, and tracing.
- Shutdown timeout and drain behavior.
- Resource quotas and tenant isolation.

### Distinguishing Static and Dynamic Config

Static config is typically read only at startup, such as thread pool topology or storage providers. Dynamic config can be reloaded while the engine is running, such as certain thresholds or feature flags. Every field should be clearly classified.

### Configuration Validation

Check types, value ranges, dependencies, and conflicts. For example, `maxConcurrentExecutions` cannot be less than 1; retry max attempts must be valid; timeouts require units; definition sources must be readable.

### Defaults

Defaults reduce boilerplate but must be documented. A change in a default between engine versions can alter runtime behavior even if the application has not modified its config.

### Externalized Configuration

Do not hardcode credentials or sensitive endpoints. Use a secret manager or config provider, and retain secrets in memory only as long as necessary.

### Configuration Snapshots

Record the applied config version or fingerprint so you can explain which configuration the engine ran with. Do not log secrets in snapshots.

## 6. Loading Languages, Modules, Plugins, and Extensions

The engine may need to load extension components before using the DSL.

For example, modules can provide:
- Grammars/parsers or schema definitions.
- Types and functions.
- Rule/action implementations.
- Workflow task handlers.
- Serializers/deserializers.
- Custom validators.
- Plugins integrating databases or message brokers.

### Module Registry

The registry maps module identity/version to artifacts or implementations. The resolver must determine dependencies and load order.

### Dependency Graph

If module A depends on B, B must be resolved before A is initialized. The resolver must detect missing dependencies, version conflicts, and unsupported cycles.

### Plugin Lifecycle

Plugins may have `initialize`, `start`, `stop`, or `close` hooks. The engine must define the order in which plugins are initialized, which plugins depend on which, and how to handle a plugin failure.

### Classloader Isolation

In Java environments, separate classloaders can help isolate dependency versions or unload plugins. However, classloader leaks can occur if threads, static references, or listeners retain classes from a plugin after unloading.

### Extension Points

Stable extension APIs should be published. Plugins should not depend on internal classes or unsupported lifecycle implementations, as engine upgrades could break integrations.

### Trust Boundary

Plugins execute code in-process if embedded. Only load trusted artifacts with provenance and appropriate permissions. A DSL data file is not the same as a plugin containing arbitrary code.

## 7. Loading and Validating DSL Definitions

Once the engine has its language/runtime modules, it can load definitions.

Definitions can come from:
- Files in a package or repository.
- Databases or configuration stores.
- Schema/rule registries.
- Artifacts built in CI.
- Authenticated administration APIs.
- A source provider implemented by the application.

### Parsing

The parser converts source text into a syntax tree or model. If the DSL is projectional/model-based, loading may deserialize a model rather than parsing text.

### Name Resolution

The resolver locates types, functions, symbols, imports, and references. Dependencies must be pinned so the same definition does not resolve to different contents across two runs.

### Type Checking

The type checker validates expressions and data relationships. For instance, addition requires compatible operands; actions require matching argument types.

### Semantic Validation

A definition can be syntactically valid yet semantically broken: a workflow with no terminal path, conflicting rule priorities, unresolved schema references, or an action disallowed in a context.

### Static Analysis

The engine or tooling can detect unreachable steps, unused variables, circular dependencies, overlapping rules, or unsafe function calls.

### Diagnostics

Diagnostics should carry a code, severity, source location, and message. Avoid throwing a single generic exception that leaves the author unsure where to fix the issue.

### Keep Broken Definitions Out of the Active Registry

Definitions should only be published/activated after parsing, resolution, and validation meet policy. Broken versions can remain in draft status for authors to fix, while the runtime must not select them as the active version.

## 8. Compiling, Preparing, and Caching Executable Artifacts

Once a definition is valid, the engine can prepare its executable form.

Options:
- An interpreter running the AST/model directly.
- Compiling to bytecode or JVM classes.
- Compiling to an intermediate representation.
- Building an execution plan.
- Precomputing dependency graphs or indexes.
- Generating validators or code adapters.
- Optimizing expressions and rule networks.

### Compile Time vs. Startup Time

Compilation can occur in the build pipeline, at engine startup, or when a definition is published. Compile-time artifacts reduce request latency but require compatibility between compiler and runtime.

### Prepared Definitions

The engine can hold an immutable prepared definition in the registry. New executions obtain a reference to that version, avoiding repeated parsing and compilation.

### Cache Keys

Cache keys should include definition identity/version, compiler version, language version, dependency fingerprints, and config affecting semantics. Omitting a component can cause the engine to accidentally reuse an outdated artifact.

### Cache Invalidation

When a new definition is published, caches for older versions do not necessarily get purged immediately if running instances still need them. Reference counting, TTL, or artifact lifecycles tied to active executions are needed.

### Warm-Up

Some engines require JIT warm-up, class loading, precomputing rule networks, or opening connections. Warm-up can reduce first-request latency, though time and resources must be bounded.

### Compilation Failures

Compilation errors must be linked to the definition version and source location. If replacing a current version, compilation errors in the new version must not wipe out the previously stable active version.

## 9. Ready and Starting the Engine

`READY` can indicate that the engine has finished loading and preparing definitions, while `RUNNING` indicates the engine has started serving operations.

Starting may:
- Launch the worker pool.
- Start the scheduler.
- Subscribe to message brokers.
- Open HTTP/RPC endpoints.
- Recover persisted instances.
- Activate timers and subscriptions.
- Begin health reporting.

### Startup Ordering

Dependencies must be ready before components that use them. For example, the persistence provider must be operational before recovery; recovery must complete or satisfy readiness policy before accepting new requests.

### Readiness and Liveness

Readiness indicates whether the engine can accept workloads. Liveness indicates whether the process/engine is still alive. An engine can be live yet not ready while loading definitions or recovering state.

### Startup Timeout

Startup needs a time limit and should report which component is slow. If the application server considers the engine not ready, new traffic should not be routed to it.

### Startup Recovery

For workflow engines, startup can recover instances, timers, and pending tasks. Care must be taken to avoid re-executing side effects that already completed before a crash.

## 10. Engine Runtime and Execution Context

While the engine is running, the application submits execution requests. Each request needs its own execution context.

An execution context may contain:
- Execution ID.
- Definition ID and version.
- Inputs and variable bindings.
- Tenant/security principal.
- Correlation and trace context.
- Deadline/cancellation token.
- Transaction or unit-of-work reference.
- Resource quota.
- Output, diagnostics, and state references.

### Context Isolation

Never use a mutable shared context across executions. A variable from one request must not leak into another request when the engine serves concurrently.

### Context Propagation

When the engine calls services or spawns child tasks, correlation ID, tenant, security context, and cancellation policy must be propagated by explicit rules. Do not blindly propagate all thread-local state across asynchronous boundaries.

### Input Validation

Validate inputs before executing the DSL. Data from outside the application is untrusted, even when callers use schema-generated SDKs.

### Execution Results

Results must distinguish business outcomes, runtime failures, validation errors, timeouts, cancellations, and pending/waiting states. Do not represent every case with `null` or a boolean.

### Synchronous and Asynchronous APIs

Synchronous calls can return a result immediately upon execution completion. Asynchronous APIs return an execution handle for the caller to query or subscribe to. For long-running workflows, an asynchronous model is generally more suitable than keeping an HTTP request open.

## 11. Managing Workers, Schedulers, and Queues

Engines that execute work via workers or schedulers must manage bounded resources.

### Worker Pools

A worker pool limits the number of concurrently running tasks. Worker count should be sized for CPU-bound or I/O-bound workloads, memory, and downstream capacity.

### Queues

Queues hold waiting tasks. Queues must be bounded or have backpressure to avoid unbounded memory growth when producers outpace consumers.

### Schedulers

Schedulers manage timers, delayed retries, deadlines, and periodic tasks. Timers must be persisted durably if processes must survive restarts.

### Task Dispatch

The dispatcher selects an appropriate worker or executor. Tasks may require specific capabilities, tenants, priorities, or affinity.

### Queue Saturation

When a queue is full, the engine needs a clear policy: reject, block, persist, shed low-priority work, or scale consumers. Never silently accept unbounded work.

### Worker Failures

If a worker dies mid-task, leases/heartbeats or visibility timeouts help detect the failure and reassign work. Tasks with side effects require idempotency or recovery contracts.

### Executor Ownership

If the application passes an executor into the engine, specify whether the engine has the right to shut down that executor. Typically, caller-provided resources remain owned by the caller unless ownership is explicitly transferred.

## 12. Creating and Managing Execution Instances

The engine runtime can create many instances from a single definition.

### Start Operations

A start operation typically needs:
- Definition ID/version or version-selection policy.
- Input payload.
- Caller identity.
- Business key/idempotency key if needed.
- Correlation metadata.
- Deadline or execution options.

### Idempotent Start

A client may retry a timed-out request without knowing whether the engine already created the instance. An idempotency key prevents creating duplicate instances for the same logical request.

### Instance State

The engine stores current state, current step/scope, variables or references, pending waits, and execution history.

### Instance Isolation

An error in one instance should not crash the engine or other instances if execution boundaries are designed properly. Resource quotas help prevent one tenant or process from consuming excessive resources.

### Long-Running Instances

An instance can wait for days. Do not tie up a Java thread or HTTP connection for the duration of the wait. Persist state and resume when an event or timer arrives.

### Instance Termination

Instances can complete, fail, cancel, or time out. The engine needs to store results and release associated resources while retaining history according to the retention policy.

## 13. Definition Versioning and Pinning

A running engine may serve multiple definition versions simultaneously.

For example:
- Instance A starts with Workflow v4.
- Version v5 is published.
- Instance B starts with Workflow v5.
- Instance A continues on v4 unless migration is supported.

### Pin Version at Start

Each instance should store its specific definition version. If it only stores the definition name and always fetches the latest, an instance could change semantics mid-flight.

### Active Version

The registry may mark one version as active for new executions. Active version is selection metadata; it does not necessarily delete older versions.

### Version Retention

Old artifact versions may only be deleted when no instances, replays, audits, or consumers require them under policy. References and retention must be tracked.

### Instance Migration

Migrating a running instance to a new version is complex. It may require mapping old steps to new steps, transforming variables, handling waiting tasks, and defining compensations. Migration should not be treated as merely updating a definition version pointer.

### Reproducibility

Engine version, language version, plugin/dependency fingerprints, and relevant semantic configuration must be recorded to explain or replay historical executions.

## 14. Reloading and Hot Deployment

An application may need to update DSL definitions without restarting the entire engine.

### Reload Strategies

Options include:
- Stop-the-world: stop accepting executions, load the new version, then resume.
- Rolling replacement: create a new runtime generation and shift traffic.
- Versioned registry: publish a new version so new executions use it while old executions keep the old version.
- Dynamic interpreter: update the definition registry without recompiling the entire runtime.

### Atomic Switch

If publishing a group of interdependent definitions, activate them atomically or via a release manifest. Avoid states where one module is updated while its dependent module remains stale.

### In-Flight Executions

A policy must be chosen:
- Current instances continue on the old version.
- Instances are instructed to resume on the new version if compatible.
- Drain instances before switching.
- Migrate only eligible instances.

### Cache Generations

New caches need separate generations or version keys so old executions do not accidentally fetch new artifacts. Old caches are only freed when no references remain.

### Rollback

Rolling back an active definition version can be straightforward if old versions remain stored and the runtime is compatible. However, rolling back code or database schemas can be much harder; compatibility and state migration must be verified.

### Reload Failures

If a new version fails validation or compilation, the engine should retain the old active version and report the deployment failure. Do not leave the registry in a half-updated state.

## 15. Pause, Resume, and Maintenance Mode

An engine may need to temporarily pause accepting or executing workloads.

### Pause Intake

Stop accepting new executions while continuing in-flight work. Useful before deployments or maintenance.

### Pause Scheduling

Hold tasks in the queue without dispatching new ones. Running tasks may continue or be cancelled depending on policy.

### Suspend Instance

A specific instance has its state saved and pauses until resumed. This is an instance-lifecycle action, not an engine-lifecycle action.

### Maintenance Mode

The engine can enter maintenance mode to reject certain operations or permit only read/health endpoints.

### Resume

Resuming must verify dependencies, definition versions, timers, and leases before continuing. Do not resume an instance when runtime artifacts or external operation states are not ready.

### Pause Is Not Shutdown

Pausing preserves resources and state to continue later; shutdown releases resources and ends the lifecycle. APIs should make the distinction explicit.

## 16. Graceful Shutdown and Draining

Shutdown is the phase where the engine ceases operation. For engines serving workloads, stopping immediately can lose tasks or leave side effects in an unknown state.

A safe shutdown typically involves:

1. Transitioning the engine to `DRAINING`.
2. Rejecting or redirecting new executions.
3. Stopping intake of new messages or halting task polling.
4. Waiting for running tasks within a deadline.
5. Persisting state/checkpoints for resumable executions.
6. Cancelling or timing out tasks exceeding the grace period according to policy.
7. Flushing critical events, logs, and telemetry.
8. Closing engine-owned listeners, schedulers, workers, and connections.
9. Transitioning the engine to `TERMINATED`.

### Drain Timeout

The grace period must be bounded. Without a timeout, shutdown could hang indefinitely on a non-terminating task.

### Forced Shutdown

When time expires, the engine may interrupt workers or shut down the process. Tasks require idempotency/recovery so subsequent runs handle them safely.

### Stop Accepting Work

First, stop accepting new work. If work continues arriving while draining, the engine may never empty.

### Persist Pending Work

Pending tasks must be kept durably. If tasks reside solely in an in-memory queue, shutdown will lose them.

### Resource Cleanup

Close resources according to ownership: the engine closes pools it created; it does not close database connections or executors passed in by the application unless ownership was transferred.

### Shutdown Hooks

Application frameworks may invoke lifecycle callbacks when the context closes. Shutdown hooks should be brief, idempotent, and time-bounded; do not rely on hooks as the sole mechanism guaranteeing data durability.

## 17. Close, Dispose, and Resource Ownership

An engine often owns multiple resources with different lifecycles.

| Resource | Can be engine-owned? | How to close |
|---|---|---|
| Worker executor | Yes | Shutdown, await termination, interrupt if needed. |
| Scheduler | Yes | Cancel new timers, flush/persist schedules, shutdown. |
| HTTP/message listener | Yes | Stop accepting requests/messages and close. |
| Connection pool | Depends on config | Close if created by engine or granted ownership. |
| Cache | Yes | Stop new loads, release references. |
| Classloader/plugin | Yes | Unregister listeners, stop threads, clear references. |
| Application service | Usually no | Leave to application/container management. |
| Caller-passed external client | Per ownership contract | Do not close if the caller still uses it. |

### AutoCloseable

In Java, implementing `AutoCloseable` enables `try-with-resources` and makes ownership explicit.

~~~java
try (RuleEngine engine = RuleEngine.create(config)) {
    engine.start();
    engine.evaluate("Eligibility", input);
}
~~~

### Idempotent Close

Calling `close` multiple times should not fail or double-free resources. State transitions must be synchronized when multiple threads call shutdown concurrently.

### Close Timeout

You can provide `close(Duration timeout)` or `shutdownGracefully(timeout)` so the application can control shutdown duration.

### Leak Detection

Warnings can be logged if an engine is left unclosed or plugin threads remain alive after shutdown. However, warnings do not replace clear ownership.

## 18. Error Handling in the Lifecycle

Errors can occur in any phase and require appropriate handling.

| Phase | Error example | Behavior to define |
|---|---|---|
| Bootstrap | Missing config | Fail fast, report invalid field/path. |
| Module loading | Unresolved dependency | Do not publish broken definitions. |
| Parse/compile | Syntax/type error | Return diagnostics with source locations. |
| Start | Broker/storage unavailable | Bounded retry or fail readiness. |
| Execute | Business/runtime error | Tie error to execution and retry policy. |
| Reload | Invalid artifact | Keep stable active version. |
| Drain | Task does not finish | Apply grace timeout and recovery policy. |
| Close | Resource cleanup error | Continue closing remaining resources, aggregate errors. |

### Fail Fast vs. Retry

Configuration errors or missing dependencies rarely resolve themselves; failing fast surfaces them early. Transient errors like network timeouts can be retried with backoff and jitter.

### Exception Boundaries

Never let a single execution's exception bring down the worker pool or engine process. Workers must catch and classify errors at the appropriate boundary while preserving diagnostics.

### Partial Failures

A distributed engine may have some partitions or workers fail while others remain operational. The health model should represent degraded states rather than only `RUNNING`/`FAILED`.

### Startup Rollback

If startup fails, close already created resources and preserve the original error alongside suppressed cleanup exceptions. Do not mask the root error with a final cleanup exception.

### Close Failures

Shutdown should attempt to close all resources even if one close operation fails. Ultimately, an aggregate exception can be returned or a report logged for operators to address.

## 19. Integrating Lifecycle with Dependency Injection and Application Frameworks

In enterprise applications, the engine is typically managed by a container.

### Dependency Injection

The engine can be registered as a singleton bean/service. Other components receive the engine via constructor injection, keeping dependencies explicit and testable.

~~~java
@Component
final class OrderService {
    private final WorkflowEngine workflowEngine;

    OrderService(WorkflowEngine workflowEngine) {
        this.workflowEngine = workflowEngine;
    }
}
~~~

### Singleton vs. Prototype

A shared engine is typically a singleton because it houses shared worker pools and registries. An execution context or session is typically per-request/per-execution. Do not instantiate a new engine per request if startup is costly and resources should be shared.

### Lifecycle Callbacks

Frameworks may invoke `initialize`, `start`, `stop`, or `destroy`. Map framework callbacks clearly to the engine lifecycle and avoid starting twice.

### Configuration Properties

Bind typed configuration into `EngineConfig` and validate at startup. Do not pass an arbitrary map down to every component when typed configuration can be defined.

### Circular Dependencies

If the engine needs application services while application services also need the engine, a dependency cycle can arise. Use ports/interfaces, lazy providers, or event boundaries to break it.

### Application Readiness

Application readiness may depend on the engine being ready and required definitions being loaded. Health endpoints should distinguish liveness from readiness.

## 20. Integrating an Engine via API or Remote Service

When the engine runs separately, the application interacts across a network contract.

### Client Lifecycle

The client SDK also has a lifecycle: creating connection pools, configuring timeouts, authentication, retries, starting background refreshes, and closing. Closing the client does not mean the remote engine shuts down.

### Request Timeouts

Client-side timeouts do not prove remote execution has stopped. For operations that create instances, the client may not know whether the request was processed; idempotency keys and querying by operation ID solve this.

### Retry Policies

Retries are only safe when operations are idempotent or carry an idempotency key. Do not blindly retry commands with side effects such as charging a payment.

### Connection Management

HTTP/gRPC clients should reuse connections and bound pools. Do not create a new client per request if the library requires explicit closing or thread management.

### Remote Engine Shutdown

Application clients typically do not have permission to shut down the remote engine. That belongs to the deployment/orchestration plane or a separately secured admin API.

### Contract Versioning

Clients and servers may upgrade independently. Version APIs, schema compatibility, and capability negotiation are needed if clients can connect to multiple engine versions.

## 21. Multi-Tenancy and Engine Lifecycle

A shared engine can serve multiple tenants. Lifecycle and resources must be managed along isolation boundaries.

### Shared Engine, Isolated Context

The engine shares code and workers, yet each execution has its own tenant context, quotas, and data scope. Every cache key, query, and event must carry the appropriate tenant identity.

### Per-Tenant Configuration

Tenants may use different rule/schema versions or features. Policies must determine which versions a tenant may choose and who is authorized to change them.

### Per-Tenant Engine

Some cases require a dedicated engine per tenant. This increases isolation at the cost of memory, workers, and startup overhead.

### Fairness

One tenant must not monopolize all workers or queues. Quotas, concurrency limits, and weighted scheduling can be applied.

### Tenant Offboarding

When a tenant is deleted, define how active instances, definitions, caches, event histories, and retention are handled. Do not shut down a shared engine simply because one tenant stops using it.

## 22. Security in the Engine Lifecycle

The engine can load definitions, plugins, and execute logic. Therefore, the lifecycle is part of the security boundary.

### Authentication and Authorization

Only authorized principals may load/publish definitions, start executions, view results, or control the engine. Administrative lifecycle permissions such as reload, drain, and shutdown should be separated from execution permissions.

### Definition Trust

A DSL might be purely data, or it may allow calling functions, plugins, or scripts. Execution capabilities and trust levels must be defined. Never run untrusted source with full process privileges.

### Sandboxing

If user-authored logic is allowed, consider restricting functions, resources, time, memory, and network access. Sandboxes must rely on enforceable runtime mechanisms; checking function names alone is insufficient.

### Resource Exhaustion

Definitions may trigger deep recursion, expensive regexes, complex queries, or long loops. Engines need execution budgets, timeouts, memory/resource quotas, and cancellation.

### Secret Lifecycle

Secrets should only be retrieved when needed, with scoped access, and omitted from compiled artifacts or diagnostics unless necessary. When rotating secrets, track which version current executions use.

### Auditing

Record who created engine configurations, who published definitions, who reloaded, who started/cancelled executions, and who shut down the engine. Audit events need identity, timestamp, and target version.

### Plugin Permissions

Plugins may access files, networks, or databases. Explicit allowlists and permissions are needed; plugins should not automatically inherit all application permissions if unnecessary.

## 23. Performance and Capacity Planning

Lifecycle decisions affect throughput and latency.

### Startup Time

Measure bootstrap, module loading, parsing, compilation, warm-up, and recovery times. Slow startup can hinder autoscaling and rolling deployments.

### Execution Latency

Measure queue wait, dispatch, DSL evaluation, external service calls, and persistence separately. Measuring only total latency makes bottlenecks hard to pinpoint.

### Throughput

Measure executions/second, tasks/second, and events/second. Tie measurements to workload mix and definition complexity.

### Memory

Monitor prepared definitions, caches, execution contexts, queues, event buffers, and classloaders. Old definition versions may retain memory if long-lived instances still reference them.

### Concurrency Limits

Increasing worker counts does not always raise throughput; downstream services or databases may become the bottleneck. Apply capacity limits per dependency.

### Backpressure

When producers outpace consumers, the engine needs to throttle intake, queue durably, or reject in a controlled way. Good backpressure protects the system from memory exhaustion.

### Cache Policy

Caching definitions and compiled artifacts can improve latency, but requires bounded size, eviction, and clear invalidation.

### Warm-Up and Readiness

Do not mark the engine ready before mandatory steps finish. If warm-up is optional, traffic can be accepted in a degraded state while monitoring initial latency.

## 24. Health Checks and Readiness

Health endpoints tell orchestrators and operators whether the engine can serve traffic.

### Liveness

Liveness answers whether the process is alive and critical threads/event loops are functioning. Overly deep liveness checks can cause continuous restarts when a dependency is temporarily slow.

### Readiness

Readiness confirms that the engine has loaded required definitions, connected to mandatory dependencies, and can accept workloads.

### Startup Probes

Startup probes give the engine a longer initialization window before liveness checks take effect.

### Dependency Health

An optional dependency failure can degrade a capability without necessarily making the entire engine unready. Health models should be capability-based.

### Health Is Not Execution Progress

Health reports service status; progress reports instance status. A healthy engine can have stuck instances due to business waits; a degraded engine can still complete some executions.

## 25. Observability for the Lifecycle

Lifecycle transitions must be observable, not just the final requests.

### Structured Logs

Logs should include engine ID, runtime generation, definition version, instance ID, lifecycle state, and correlation ID. Avoid logging sensitive payloads or secrets.

### Metrics

Useful metrics:
- Engine startup duration.
- Time spent in each lifecycle state.
- Active execution count.
- Worker utilization.
- Queue depth and wait time.
- Definition load/compile failures.
- Reload success/failure.
- Drain duration and forced termination count.
- Resource pool usage.
- Execution success/failure/timeout rates.
- Event processing lag.

### Distributed Tracing

Traces connect application requests, engine APIs, executions, task dispatches, and external services. Context must propagate across thread pools and message queues.

### Lifecycle Events

Events such as `EngineReady`, `DefinitionPublished`, `EngineDraining`, or `EngineTerminated` can be emitted for control planes and monitoring to react to.

### Correlation

A single start request may lead to many tasks and external calls. Correlation IDs enable tracing the whole flow without relying on message text.

### Alerting

Alerts can be based on the engine not being ready, startup failures, reload failures, queue saturation, overly long drains, or lost worker heartbeats. Avoid alerting simply because an instance is validly `WAITING`.

## 26. Engine Upgrades and Compatibility

Upgrading an engine version can change the parser, interpreter, scheduler, persistence format, or plugin API.

### Engine Version

Every deployment should record the engine build/version. Execution history should reference the engine version that executed it if replay or auditing is needed.

### Language Version

The language version defines DSL semantics. A newer engine version may support multiple language versions; a compatibility matrix is needed.

### Persistence Format

If runtime state serialization changes, the new engine must read old state or provide a migration. Do not deploy a new version before verifying compatibility with persisted instances.

### Plugin Compatibility

Plugins must declare supported API versions or ranges. Load-time checks should reject incompatible plugins with clear diagnostics.

### Rolling Upgrades

During a rolling upgrade, multiple engine versions may run concurrently. Message/event contracts and persisted state must remain compatible during the overlap period.

### Blue-Green Deployment

A new engine generation can be spun up, verified for readiness, shifted traffic, and the old generation drained. Instance ownership must be controlled so two engines do not execute the same task simultaneously.

### Rollback

Rolling back binaries does not automatically roll back persisted state or schemas. Database migrations, event formats, and execution state compatibility must be verified.

## 27. Engine Lifecycle and Transaction Boundaries

The engine may execute DSLs that interact with application transactions.

### Shared Transactions

If the engine and application share a transaction manager, certain operations can commit together. This fits short processing within the same database, though limits apply when external side effects exist.

### Engine-Managed Transactions

The engine can open its own transactions for state updates, event logs, or task claims. Commit boundaries and isolation levels must be defined.

### Long-Running Workflows

Do not keep a database transaction open across a long-running workflow. Each step or state transition typically requires a short transaction and a durable checkpoint.

### Outbox/Inbox

When updating state and emitting events, a transactional outbox prevents cases where the database commits but the event is not published. Consumer inboxes/deduplication handle duplicate events.

### Compensation Instead of Transaction Rollback

With side effects across multiple systems, a distributed transaction cannot be arbitrarily rolled back. Workflows can use sagas/compensation to execute compensating actions.

### Transaction Ownership

The application and engine must agree on who opens, commits, and rolls back transactions. Never leave both ambiguously managing the same transaction.

## 28. DSL-Declarable Lifecycle Policies

An application integration DSL can describe certain lifecycle policies, though declarations must be distinguished from runtime controls.

Illustrative syntax:

~~~text
engine OrdersEngine {
    definitions from registry "commerce-workflows";
    workerPool {
        minWorkers = 4;
        maxWorkers = 16;
        queueCapacity = 500;
    }

    execution {
        defaultTimeout = 30 minutes;
        maxConcurrent = 200;
        retryPolicy = transientFailures;
    }

    lifecycle {
        startup = validateAndWarm;
        reload = versioned;
        shutdown = drain;
        drainTimeout = 45 seconds;
    }
}
~~~

This declaration can compile into an `EngineConfig` or deployment descriptor. Properties such as worker count are runtime config; definition source is deployment config; shutdown policy is applied when the application closes.

### Separating Lifecycle Policy from Process Logic

A process DSL describes business workflows. An engine DSL or application config describes how the runtime is deployed. Do not mix operational details like pool size into individual workflows if they belong to shared operations.

### Policy Precedence

There may be global defaults, environment overrides, and per-engine overrides. Precedence must be defined and tenants/users restricted from overriding security configurations or resource quotas.

### Config Schema

Lifecycle configs should have their own schema, typed fields, defaults, units, validation, and version. This catches configuration errors before the engine starts.

## 29. Designing the Engine Lifecycle API

The lifecycle API should make state transitions and ownership explicit.

An illustrative Java interface:

~~~java
public interface ManagedEngine extends AutoCloseable {
    EngineState state();

    void initialize();

    void loadDefinitions();

    void start();

    CompletionStage<Void> drain(Duration timeout);

    void reload(DefinitionBundle bundle);

    @Override
    void close();
}
~~~

The interface above is illustrative; an engine may merge initialize/load or use asynchronous methods.

### State Queries

`state()` reports the current state. State details such as startup phase, active generation, and readiness reason can also be provided.

### Start

`start` needs clear semantics if called multiple times: no-op, return an error, or await the in-progress start. Never leave behavior up to races.

### Reload

`reload` should return the new version/generation and diagnostics if it fails. The caller needs to know whether the reload activated or merely loaded successfully.

### Drain

`drain` can return a completion stage indicating when the engine has stopped accepting new work and finished running work.

### Close

`close` is a terminal operation and should be idempotent. If waiting is needed, an async close or `awaitTermination` API can be provided.

### Capability Discovery

The engine can advertise capabilities such as hot reload, pause, resume, durable execution, multi-tenancy, or dynamic plugin loading. The application should not assume every implementation supports every feature.

## 30. Testing Engine Lifecycle

The lifecycle must be tested as a state machine and resource-ownership contract, not just by testing a single execution result.

### State Transition Tests

Verify valid transitions, rejection of operations in invalid states, and terminal behavior.

### Initialization Failure Tests

Simulate failures at each bootstrap step and verify already-created resources are cleaned up.

### Start/Stop Idempotency Tests

Call `start` or `close` multiple times and verify no duplicate workers or double-closes occur.

### Reload Tests

Test valid new versions, broken versions, dependency conflicts, in-flight executions, and rolling back the active pointer.

### Drain Tests

Start long executions, call `drain`, and verify new requests are rejected/redirected while current tasks finish or checkpoint per policy.

### Recovery Tests

Restart the engine at various points: before side effects, after side effects but before event commit, after checkpoints, and while awaiting external callbacks.

### Concurrency Tests

Have multiple threads call `start`, `reload`, or `close` concurrently; verify state transitions and resources do not race.

### Resource Leak Tests

Check threads, connections, listeners, classloaders, and temporary files after closing.

### Integration Tests

Run the engine inside a real application context, verifying dependency injection, health/readiness, APIs, and graceful shutdown.

### Compatibility Tests

Read definitions/persisted state created by an earlier engine version and verify migration/compatibility contracts.

## 31. Example: Integrating the Engine in a Spring-Style Application

An application can register the engine as a singleton managed component.

~~~java
@Configuration
class EngineConfiguration {

    @Bean(destroyMethod = "close")
    WorkflowEngine workflowEngine(
            EngineProperties properties,
            DefinitionSource definitionSource) {

        EngineConfig config = EngineConfig.builder()
            .workerCount(properties.workerCount())
            .definitionSource(definitionSource)
            .drainTimeout(properties.drainTimeout())
            .build();

        WorkflowEngine engine = WorkflowEngine.create(config);
        engine.initialize();
        engine.loadDefinitions();
        engine.start();
        return engine;
    }
}
~~~

This example illustrates the lifecycle. In production, you may want to use the framework's lifecycle abstractions so startup failures are handled and shutdown order is deterministic. If a bean factory method throws after creating resources, ensure cleanup is invoked.

A service using the engine:

~~~java
@Service
final class OrderApplicationService {
    private final WorkflowEngine engine;

    OrderApplicationService(WorkflowEngine engine) {
        this.engine = engine;
    }

    ProcessHandle fulfill(Order order) {
        return engine.startProcess(
            "FulfillOrder",
            Map.of("orderId", order.id())
        );
    }
}
~~~

The service does not instantiate an engine per request. It uses the instance managed by the application container. The execution handle identifies the process instance while the engine continues orchestrating tasks asynchronously.

## 32. Example: Lifecycle for a Remote Engine Client

When the engine runs in a separate service, the application only manages the client.

~~~java
public final class EngineClient implements AutoCloseable {
    private final HttpClient httpClient;
    private final URI endpoint;

    public EngineClient(URI endpoint) {
        this.endpoint = endpoint;
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
    }

    public ProcessHandle start(
            String definitionId,
            String idempotencyKey,
            byte[] requestBody) {
        // Send authenticated request and map response.
        throw new UnsupportedOperationException("Illustrative API");
    }

    @Override
    public void close() {
        // Release client-owned resources where applicable.
    }
}
~~~

The client lifecycle includes creating connection infrastructure, configuring auth/timeouts, calling APIs, handling retries, and closing. It must never infer that the remote engine has shut down just because the client closed.

### Client Retries

If a start request times out, the client must query by idempotency key or operation ID before resending. Otherwise, duplicate process instances may be created.

### Client-Side Cancellation

Cancelling an HTTP request does not necessarily cancel a running process. To cancel a process, the client must call a control API with appropriate permissions.

## 33. Common Design Pitfalls

**Instantiating an engine per request.** This repeats startup, creates multiple worker pools/caches, and increases memory usage. A shared engine should normally be managed at the application lifecycle level if the implementation permits.

**Not distinguishing engine from instance.** Shutting down the engine does not mean all instances have completed; instances may need to persist and resume.

**Marking ready too early.** The engine may not have loaded definitions, recovered state, or connected to mandatory dependencies yet. Readiness must reflect actual capability.

**Letting constructors perform uncontrolled I/O.** Errors become hard to observe and cleanup becomes harder. Have an explicit lifecycle/bootstrap contract.

**Not cleaning up on initialization errors.** Partial startups leave behind threads, listeners, or connections and make restarts unstable.

**Loading new definitions directly onto the active registry.** If compilation fails midway, the engine can end up half-new and half-old. Prepare first, then atomically activate.

**Not pinning definition versions for executions.** Running instances can change semantics after a reload. Use version pinning or intentional migration.

**Closing immediately upon receiving a shutdown signal.** Running tasks or pending work can be lost. Drain, checkpoint, and enforce shutdown timeouts.

**Not distinguishing resource ownership.** The engine may close an executor or client owned by the application, breaking other components.

**Retrying every operation.** Retrying non-idempotent side effects can create duplicate transactions or processes. Use idempotency and retry classification.

**Using an unbounded pool.** Queues and memory can grow indefinitely when downstream services slow down. Use bounded queues and backpressure.

**Not managing plugin classloaders.** Threads or static references can retain old classloaders and cause memory leaks after reloads.

**Not controlling dynamic DSL execution.** User-authored definitions can exhaust CPU/memory or call unauthorized capabilities. Use sandboxes and execution budgets.

**Using liveness instead of readiness.** Unready dependencies can cause requests to fail even while the process is alive. Use health probes for their intended purpose.

**Not testing shutdown/recovery.** The system may work well under normal conditions yet lose tasks on deploy or crash. Test at real failure points.

## 34. Engine Lifecycle Design Process

An implementation process may consist of:

1. **Define engine responsibilities:** whether the engine parses, compiles, evaluates, orchestrates, or validates which kind of DSL.
2. **Choose a deployment model:** embedded, shared, per-tenant, sidecar, remote, or hybrid.
3. **Define the state machine:** engine states, valid transitions, failures, and terminal states.
4. **Design bootstrap:** factories, config binding, dependencies, and partial cleanup.
5. **Design module loading:** registries, dependency resolution, plugin trust, and classloaders.
6. **Define the definition pipeline:** parse, resolve, type-check, semantic validation, and compilation.
7. **Design the active registry:** immutable versions, atomic activation, caching, and rollback.
8. **Define the runtime context:** execution identity, input, tenant, security, deadline, and cancellation.
9. **Manage workers/resources:** bounded pools, schedulers, queues, backpressure, and ownership.
10. **Design execution persistence:** state, events, checkpoints, idempotency, and recovery.
11. **Define reload/migration:** in-flight policies, version pinning, and compatibility.
12. **Design shutdown:** drain, grace timeouts, persisting pending work, and close order.
13. **Integrate with the application framework:** DI, readiness, health, transactions, and configuration.
14. **Design security/observability:** permissions, sandboxes, audits, metrics, logs, and traces.
15. **Test the lifecycle:** startup failures, concurrency, reload, drain, recovery, and resource leaks.

## 35. Engine Operations Checklist

Before putting an engine into production, confirm:

- Does the engine have a clear owner and deployment model?
- Does the state machine define transitions and terminal states?
- Is configuration validated before starting?
- Do dependencies/modules/plugins have version and trust policies?
- Are definitions parsed, resolved, type-checked, and validated before activation?
- Do compiled artifact cache keys contain sufficient versions/fingerprints?
- Can the active version be switched atomically and rolled back?
- Do executions have context isolation, tenant, and security principal?
- Do workers, queues, and schedulers have resource limits?
- Do retries classify transient/permanent failures and use idempotency?
- Do persisted instances have checkpoint and recovery contracts?
- How are in-flight executions handled during reload?
- Does shutdown stop intake, drain, and enforce a timeout?
- Is resource ownership between the engine and application clear?
- Are readiness and liveness separated?
- Do logs, metrics, and traces carry correlation IDs?
- Do plugins and user-authored DSLs have appropriate sandboxes/permissions?
- Do lifecycle APIs have authorization and auditing?
- Have startup, reload, shutdown, and recovery been integration-tested?
- Are startup duration, queue depth, execution latency, and drain time measured?

## 36. Expected Deliverables After Designing the Engine Lifecycle

A complete engine lifecycle design for application integration typically provides:

- **Deployment model:** embedded, remote, sidecar, per-tenant, or hybrid.
- **Lifecycle state machine:** bootstrap, configured, loading, ready, running, reloading, draining, stopping, and terminated.
- **Bootstrap contract:** factory, configuration validation, dependency initialization, and partial cleanup.
- **Module/plugin lifecycle:** registry, dependency graph, trust, classloaders, and extension APIs.
- **Definition pipeline:** parse, resolve, validate, compile, prepare, and atomic activation.
- **Version/cache policy:** immutable artifacts, cache keys, invalidation, pinning, rollback, and migration.
- **Runtime context:** execution identity, inputs, tenant, security, deadlines, and cancellation.
- **Resource management:** workers, schedulers, queues, connections, ownership, backpressure, and close.
- **Execution persistence:** instance state, events, checkpoints, idempotency, and recovery.
- **Operational lifecycle:** readiness, pause, resume, reload, drain, and graceful shutdown.
- **Integration contract:** dependency injection, remote clients, transaction boundaries, and control APIs.
- **Security/observability:** authorization, sandboxes, audits, logs, metrics, tracing, and health.
- **Validation strategy:** startup, concurrency, reload, shutdown, recovery, compatibility, and resource leak tests.

The engine lifecycle is the operational contract between a DSL runtime and the application integrating it. A good design makes explicit how the engine is created, configured, loads modules, validates definitions, prepares, and enters service; while managing execution contexts, workers, caches, versions, and resources under clear ownership. During reload, the engine must maintain consistency between active definitions and running executions; during shutdown, it must stop accepting new work, drain or persist in-progress work, and then release resources in a controlled manner. Combining a clear state machine, version pinning, idempotency, recovery, readiness, observability, and lifecycle testing enables the engine to integrate reliably in an application rather than working only in simple trial runs.
