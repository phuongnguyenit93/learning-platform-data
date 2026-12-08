# Host Integration Testing

## What Is Host Integration Testing in DSLs?

A domain-specific language (DSL) rarely operates in isolation. It is embedded inside a host application to describe business rules, queries, workflows, templates, policies, configurations, or automation actions. The host application is responsible for supplying data, services, access permissions, execution lifecycles, and how results are surfaced.

**Host integration testing** is the practice of testing a DSL when wired into its host application and the real components the DSL depends on. The goal is to confirm the entire integration boundary works properly: the DSL loads, compiles, or interprets correctly; contexts are populated accurately; host APIs are called properly; data maps accurately; errors translate into appropriate outcomes; and security, transaction, and lifecycle rules hold.

For example, an e-commerce application embeds a DSL to specify discount conditions:

~~~text
RULE "VIP discount"
WHEN customer.segment == "VIP"
 AND order.total >= 1000000
THEN
  discount = order.total * 0.10
  APPLY discount
~~~

Interpreter unit tests can prove comparison and multiplication work. Only host integration tests verify issues such as:

- Does the host pass the right `customer` and `order` into the DSL context?
- Are monetary values converted to a `Decimal` type with the right scale?
- Does the DSL see up-to-date data inside the current transaction?
- Does the `APPLY` action call the right discount service?
- Does the host roll back if the action fails?
- Can an unauthorized user execute this rule?
- Does the DSL result map properly into the application's response?

A host integration test typically exercises multiple real components together while optionally replacing certain external dependencies with controlled test doubles. What matters is verifying the real contract between the DSL runtime and the host application.

## Host Application and Integration Boundaries

The host application is the application that owns or embeds the DSL runtime. It may be a web service, desktop application, business backend, automation platform, IDE, reporting system, or orchestration service.

Overall architecture:

~~~text
User / External Client
        |
        v
Host Application
  - Request handling
  - Authentication
  - Domain services
  - Persistence
  - Transactions
        |
        v
DSL Integration Layer
  - DSL loader
  - Compiler / Interpreter
  - Context builder
  - Host API bindings
  - Type conversion
  - Result mapping
        |
        v
DSL Runtime
  - Evaluation
  - Rule / Query / Workflow execution
  - Diagnostics
        |
        v
Host adapters and services
  - Repository
  - Domain API
  - Event publisher
  - Clock
  - Authorization service
~~~

Integration boundaries typically sit between the DSL runtime and host-provided capabilities. Points to test include:

- Loading DSL source and resolving versions.
- Resolving modules, imports, and dependencies.
- Compiling or building execution plans.
- Building contexts from requests and domain objects.
- Type conversion between host and DSL.
- Registering functions, operators, actions, or plugins.
- Accessing repositories and external services.
- Handling transactions and side effects.
- Enforcing execution permissions.
- Returning diagnostics and exceptions to the host.
- Managing caching, reloads, and shutdown.
- Tracking metrics, logs, and traces.

Not every test needs to boot the entire application. A test can use a host test harness to instantiate just the integration layer and relevant real services. Scope should be wide enough to verify the contract of interest while remaining repeatable and easy to diagnose on failure.

## Distinguishing Unit, Host Integration, Contract, and End-to-End Tests

Each testing tier serves a different purpose.

| Test type | Scope | Example |
|---|---|---|
| Unit test | A single function or small component | Evaluator handles an `AND` expression |
| DSL integration test | Internal DSL components working together | Parser, resolver, and interpreter process a file together |
| Host integration test | DSL wired to host services | Rule calls a real repository in a host test application |
| Contract test | Both sides adhere to a defined interface | Host adapter returns expected types and errors per contract |
| End-to-end test | Flow from client to deployed system | Send HTTP request, run DSL, write DB, receive response |
| System test | Full system in a production-like environment | Test application alongside broker, database, and identity provider |

Host integration tests focus on the boundary between the DSL and the host. They may boot part of the host application without deploying every external component like a full end-to-end test.

### When Are Host Integration Tests Needed?

Host integration tests are needed when:
- The DSL is embedded in an application and relies on domain services.
- The host builds contexts or binds functions into the runtime.
- Type conversions occur between the DSL and host language.
- The DSL reads or writes data via repositories.
- DSL actions trigger side effects in the application.
- Access permissions depend on user, tenant, or request.
- The host supports hot reloads or caches compiled modules.
- DSL errors must map to API errors or domain errors.
- DSL runtime versions may differ from host adapter versions.

If a bug can occur only when two components communicate, unit tests on each component alone will not catch it.

## Defining Test Boundaries and Goals

Before writing a test, identify which boundary is under test and what constitutes correct behavior.

For example, with a DSL rule engine:
- Input boundary: source text, rule ID, and domain context.
- Compilation boundary: parser/compiler takes source and returns compiled artifacts or diagnostics.
- Runtime boundary: host invokes `evaluate` with context and execution options.
- Service boundary: DSL calls host-registered functions or actions.
- Data boundary: host repositories read or write data.
- Output boundary: runtime result is converted by the host into a domain response.
- Security boundary: authorization and capabilities are enforced.

A solid test case specifies:
1. Initial host state.
2. DSL source or compiled definition.
3. Principal and execution context.
4. Participating services or adapters.
5. Action performed.
6. Expected result in the DSL runtime.
7. Expected result at the host, database, or message boundary.

Never assert solely that a method was called. Verify meaningful observable outcomes at the boundary: data persisted properly, events emitted properly, permissions enforced, and host state consistent.

## Designing a Host Test Harness

A test harness initializes the environment needed to run host integration tests. It lets tests share setup patterns and reduces errors from inconsistent configuration.

A harness might provide:

~~~text
HostTestHarness
  startHost()
  configureDslRuntime()
  registerHostBindings()
  createTestPrincipal()
  createTenantContext()
  seedDomainData()
  executeDsl()
  inspectHostState()
  captureEvents()
  stopHost()
~~~

Exact methods are conceptual; real APIs depend on the host framework.

### Booting Enough of the Real Host

If testing dependency injection, configuration binding, or application lifecycle, boot the real application context in tests. If testing only one adapter, construct the adapter via a test fixture and use a test repository.

Avoid making a harness so heavily mocked that it bypasses the very integration layer you intend to test.

### Test Configuration

The host may register the DSL runtime via configuration files, DI modules, or plugin registries. Tests must mirror production configuration on critical points:
- Runtime version.
- Module search paths.
- Function registry.
- Type mappings.
- Security policies.
- Cache options.
- Transaction manager.
- Serialization settings.

External endpoints can be swapped for test endpoints, but never swap binding configurations for an implementation different from production when testing the bindings themselves.

### Lifecycle

The harness must shut down host contexts, thread pools, database connections, file watchers, and executors after tests. Otherwise, tests leak threads or hold ports, breaking subsequent runs.

### Test Isolation

Each test should have its own data and namespace. Options include transaction rollbacks, separate database schemas, separate tenants, or unique test IDs. Choose isolation matching the behavior under test; rollback cannot substitute if the test must observe real commits or post-commit events.

## Testing DSL Loading and Compilation in the Host

The host is usually responsible for locating DSL source, picking versions, loading modules, and invoking the compiler or interpreter.

Cases to test:

- Source is located accurately by module ID.
- Includes/imports resolve inside the module namespace.
- Encoding and newlines are handled consistently.
- The compiler receives the right language version.
- Host schemas and symbol registries are supplied.
- Compile errors turn into diagnostics.
- Compiled artifacts cache against the right dependencies.
- Source edits trigger cache invalidation.
- Invalid modules are kept out of the runtime registry.
- Host shutdown leaves no background compiler tasks running.

Example test:

~~~text
Given:
  Host application has initialized the DSL runtime
  Module "pricing" is registered in the test workspace
  Rule "vip-discount" has valid source

When:
  Host loads module "pricing"

Then:
  Module compiles successfully
  Rule resolves by ID
  Runtime registry holds the right version
  No diagnostic errors are present
~~~

### Startup Compilation vs. On-Demand Compilation

Some hosts compile all DSLs at startup. Others compile lazily when a rule is first invoked. Tests must verify the intended policy:

- Do compile errors fail host startup?
- Does a broken module prevent other modules from working?
- Is lazy compilation synchronized when multiple requests arrive concurrently?
- Are compiled artifacts reused?
- When source changes, do in-flight requests use the old or new version?

### Dependency and Module Resolution

A module can import functions, types, or other modules. The host must register accurate dependency graphs and versions. Tests should cover missing dependencies, incompatible versions, and import cycles if cycles are forbidden.

### Cache Invalidation

If caches key solely by filename, changes to schemas or the host function registry may fail to recompile artifacts. Tests should mutate each relevant dependency and verify cache keys or invalidation trigger properly.

## Testing Context Between Host and DSL

Context holds the data and capabilities the host gives a single DSL execution. It is one of the most critical boundaries.

Example context:

~~~text
ExecutionContext
  principal
  tenant
  request
  domainObjects
  services
  clock
  locale
  cancellationToken
  executionLimits
~~~

### Correct Data and Correct Scope

Tests must verify the context carries the right objects and scopes:
- Current user.
- Current tenant.
- Request or correlation ID.
- Requested entities.
- Permitted services.
- Locale and timezone.
- Clock or timestamp.
- Cancellation and resource limits.

Never pass the whole application container into the DSL context when the DSL only needs specific interfaces. Overly broad contexts increase coupling and expand permissions unintentionally.

### Tenant Isolation

For multi-tenant hosts, tests must prove a rule for tenant A cannot read or modify tenant B's data. Tenant identity must come from the authenticated host context, never from a self-declared field in DSL source.

Create two tenants with similar data and different IDs, run the same rule under each context, and verify results never mix data.

### Context Snapshots

If data mutates while a DSL runs, verify which snapshot evaluation sees. Immutable context snapshots or transaction-bound contexts can be used. Tests should verify a single evaluation never reads half pre-update data and half post-update data.

### Asynchronous Context Propagation

If DSL actions spawn background tasks or call async services, context values such as trace ID, tenant, principal, and cancellation must propagate per contract. Never pass full security tokens into background tasks if the task only requires a narrow capability.

## Testing Host API Bindings and Function Registries

Hosts typically expose functions or actions for the DSL to interact with the application domain.

Example:

~~~text
HOST_FUNCTION customer.isActive(customerId)
HOST_FUNCTION inventory.available(productId)
HOST_ACTION order.reserve(productId, quantity)
~~~

Functions usually return data and should have clear purity semantics. Actions create side effects and need contracts for permissions, transactions, and idempotency.

### Function Resolution

Tests must confirm:
- Function names resolve accurately.
- Overloads are selected by parameter types.
- Return types map properly.
- Optional or nullable values are represented accurately.
- Unregistered functions trigger diagnostics or runtime errors per policy.
- Same-named functions from different modules do not collide unexpectedly.

### Type Conversion

The host language and DSL may use different type models. Examples:
- Wide vs. narrow integers.
- Decimals vs. floating point.
- Timezone-aware vs. naive timestamps.
- Enums vs. strings.
- Optional, nullable, and missing values.
- Mutable vs. immutable collections.
- Domain objects vs. DSL records.

Tests should cover boundary values, overflows, precision, nulls, Unicode, and serialization round-trips where relevant.

Specifically for money, never convert `Decimal` to floating point if precision is lost. For time, verify timezones and daylight saving transitions.

### Exception Mapping

Host functions may throw exceptions. The runtime must convert exceptions into structured DSL errors while retaining causes for logs or debugging.

Never expose stack traces or internal class names to end users when those details are internal. The host can supply error codes, safe messages, and correlation IDs.

### Function Purity and Side Effects

If a function is declared pure, tests must confirm it does not mutate host state. If a function reads external data, metadata should mark it non-deterministic or externally dependent so optimizers/caches do not misuse it.

Actions with side effects must be tested separately for retries, duplicate invocations, and rollbacks.

## Testing Data Access and Transactions

DSLs frequently read or write data via repositories or host services. Tests must confirm data is read and modified in line with the host's transaction model.

### Read Path

Verify:
- Queries apply the right tenant and authorization filters.
- Field mappings are accurate.
- Null and missing are distinguished.
- Lazy-loaded data does not fail after transactions close.
- Pagination or streaming does not drop records.
- Results maintain required ordering when specified by contract.

### Write Path

Verify:
- Pre-write validation.
- Permitted mutable fields.
- Entity versions and optimistic locking.
- Constraint violations.
- Duplicate requests.
- Rollbacks on action failures.
- Audit metadata.
- Events emitted per commit semantics.

### Transaction Boundaries

An execution may run inside a host transaction or manage its own. Contracts must specify:
- Does one DSL invocation get its own transaction?
- Do multiple actions share one transaction?
- Are nested transactions or savepoints used?
- Are external API calls inside the transaction?
- When evaluation fails, what does the host roll back?
- Are events published before or after commit?

Example test:

~~~text
Given:
  Order is in Draft status
  Host transaction is active

When:
  DSL reserves inventory and then updates the order
  The second action fails

Then:
  Order remains in Draft status
  Inventory reservation is rolled back
  No OrderConfirmed event is published
~~~

If external services do not share a transaction, test compensation or the outbox pattern instead of assuming database rollback undoes external side effects.

### Isolation Levels and Concurrency

Two DSL executions may update the same entity concurrently. Tests should simulate concurrent invocations and confirm:
- Optimistic locking detects conflicts.
- No lost updates occur.
- Domain invariants hold.
- Retries do not duplicate side effects.
- Each invocation's result reflects the right data version.

## Testing Events, Messages, and Callbacks

DSLs can emit events or receive messages from the host. Event integration requires defining delivery semantics, ordering, correlation, and duplicate handling.

### Outgoing Events

When a DSL completes an action, the host may publish an event:

~~~text
ON OrderApproved
  PUBLISH "order.approved" {
    orderId = order.id
    approvedBy = actor.id
  }
~~~

Tests must verify:
- Right event type.
- Payload matches schema.
- Tenant and correlation metadata are attached properly.
- Events publish only per commit policy.
- Nothing publishes when transactions roll back.
- Duplicate events follow the idempotency contract.

### Incoming Events

The host may receive messages that trigger the DSL. Tests must verify:
- Messages are validated.
- Events correlate to the right process or entity.
- Messages from other tenants are rejected.
- Duplicate and out-of-order events follow policy.
- Poison messages do not loop workers infinitely.
- Retries and dead-letter behaviors work properly.

### Callbacks and Async Completion

If the DSL invokes async host APIs, tests should await completion deterministically via futures, latches, or test schedulers. Avoid fixed `sleep` calls, which make tests slow and flaky.

## Testing DSL Runtime Lifecycle and Concurrency

Hosts often manage a shared runtime serving multiple requests. Confirm that lifecycle and concurrency never leak state across runs.

### Runtime Startup and Shutdown

Verify:
- Registries initialize before accepting requests.
- Plugins and host bindings register in the proper order.
- Shutdown stops accepting new executions.
- In-flight executions complete or cancel per policy.
- Caches and resources are released.
- Thread pools and schedulers close.
- No stray tasks or file watchers linger after shutdown.

### Shared Runtime and Per-Execution State

Runtimes can be shared, yet per-execution contexts and mutable state must be isolated. Tests should run concurrent invocations across different users, tenants, and inputs and confirm zero data leakage.

### Thread Safety

If function registries, module caches, or compiled plans update concurrently, test for race conditions. A reloading module must never let requests observe a half-old, half-new state.

### Cancellation and Timeouts

When host requests cancel or time out, cancellation must propagate to the interpreter, host functions, and background tasks per contract. Tests must verify:
- Executions halt within reasonable bounds.
- Side effects do not continue after cancellation unless allowed by policy.
- Resources are released.
- Returned results carry proper cancellation/timeout statuses.
- Host threads are not held indefinitely.

## Testing Security and Authorization at the Host Boundary

DSLs may be authored by developers, operators, or end users. Never assume all DSL source is trustworthy.

### Principal Propagation

The host must supply the authenticated identity to the execution context. Tests should attempt tampering with principal fields in DSL input and confirm the runtime rejects forged identities.

### Per-Function/Action Permissions

A host function may require specific permissions. Tests must verify:
- Permitted principals can invoke the function.
- Unauthorized principals are denied.
- Resource scopes are checked.
- Tenant boundaries hold.
- Revoked permissions take effect per policy.
- Errors never leak sensitive data.

### Sandboxes

If a DSL can run commands, plugins, or scripts, tests must verify the sandbox limits filesystem, network, process, and resource usage. Test path traversal, symlinks, network egress, and host credential access in dedicated safe environments.

### Secret Handling

Confirm secrets are injected only into authorized executions and never appear in source snapshots, results, diagnostics, logs, or unprotected caches. Use synthetic marker secrets to verify redaction.

### Policy Failures

If the authorization service is unavailable, the host must fail closed for sensitive actions. Tests should distinguish intentional denials from indeterminate failures caused by dependency outages.

## Testing Results and Error Mapping

The DSL runtime can return results, diagnostics, warnings, or exceptions. The host must map these states into appropriate responses.

A result model might include:

~~~text
HostDslResult
  status
  value
  diagnostics
  executionId
  duration
  sourceVersion
  correlationId
~~~

Cases to test:
- Successful evaluation.
- Null or empty result.
- Compile error.
- Type error.
- Runtime exception.
- Host service unavailable.
- Authorization denied.
- Timeout.
- Cancellation.
- Resource limit exceeded.
- Partial results if supported by the DSL.
- Warnings that do not fail execution.

### Error Taxonomy

Classify errors by origin:
- DSL syntax/semantic errors.
- Host integration errors.
- Domain validation errors.
- External dependency errors.
- Security errors.
- Runtime infrastructure errors.

The host can translate categories into HTTP statuses, domain error codes, or workflow states. Never map every error to 500 or return raw exception messages.

### Source Locations

When errors occur inside function bindings or actions, the runtime should retain the call site's source span. The host can return diagnostics pointing to the offending DSL line alongside the execution ID for investigation.

### Partial Side Effects

A DSL execution may complete several actions before failing. The host must know whether execution is atomic, and results must reflect partial/compensated status if contracted. Never report success merely because the interpreter produced a final value when a mandatory side effect failed.

## Testing Serialization and Boundary Data

DSLs often receive input from JSON, database records, API requests, or messages. Data must cross boundaries without losing information.

### Serialization Formats

Verify:
- Field name mapping.
- Nested objects.
- Arrays and maps.
- Enums.
- Date/time.
- Decimals.
- Binary data.
- Unicode.
- Null vs. missing.
- Unknown field policies.

### Round-Trips

If the host serializes domain objects into DSL values and converts results back into host objects, round-trip tests expose precision loss, dropped fields, or unwanted defaults.

Not every domain object requires full round-trips. Contracts may allow only a field subset or an immutable projection.

### Version Compatibility

DSL source, host API schemas, and serialized payloads may version independently. Tests should cover:
- Old DSL with new host API.
- New DSL with compatible schema.
- Migrated old payloads.
- Unknown or deprecated fields.
- Runtime rejecting incompatible versions with clear diagnostics.

### Boundary Values

Values like negative numbers, huge numbers, empty strings, Unicode supplementary characters, timezone boundary timestamps, and empty collections frequently expose mapping bugs.

## Testing Host Plugins and Extensions

Some DSLs allow the host to register plugins, custom functions, type providers, or connectors.

### Plugin Discovery

Verify:
- Plugins are discovered properly.
- Versions and dependencies resolve.
- Broken plugins do not leave the registry half-initialized.
- Disabled plugins are not loaded.
- Same-ID plugins with differing versions follow policy.

### Registration Contracts

Plugins may declare:
- Function names and signatures.
- Input/output types.
- Required permissions.
- Side-effect metadata.
- Version compatibility.
- Lifecycle callbacks.
- Configuration schemas.

The host must validate manifests before admitting plugins to the runtime.

### Plugin Isolation

For untrusted plugins, process isolation or sandboxing may be required. Tests must verify plugins cannot access APIs or resources beyond granted capabilities.

### Extension Lifecycle

Test register, activate, deactivate, reload, and shutdown. Unloaded plugins must stop receiving requests and release threads/resources.

### Backward Compatibility

Host API changes can break older plugins. Contract tests or compatibility suites confirm extension APIs honor published commitments.

## Integration Testing with Real Databases and Services

Host integration tests can run real databases in containers or test instances to verify drivers, transactions, and mappings. External services can be replaced by test servers when verifying protocols and adapters.

### When to Use a Real Database

Use a real database engine when verifying:
- SQL dialects or query mappings.
- Constraints and index behavior.
- Transaction isolation.
- Locking.
- Type mappings.
- Migrations.
- Driver-specific behavior.

In-memory databases may behave differently from production engines, especially around SQL dialects, collations, locking, and transactions. If a test only needs repository contracts, test doubles may suffice.

### External Service Test Doubles

A test server can simulate success responses, timeouts, retryable errors, and malformed payloads. It tests real adapters without depending on production services.

Test doubles should simulate the real contract, not invent a different protocol from the actual service.

### Containerized Dependencies

Databases, brokers, or supporting services can run in containers during CI. Pin versions, use health checks, isolate ports, and clean up. Avoid sharing one container across parallel tests if data can collide.

### Test Data

Fixtures should build data through controlled APIs or builders. Avoid relying on fixed auto-increment IDs or uncontracted return orders.

## Testing Performance and Resource Usage at Host Boundaries

Host integration tests do not replace dedicated benchmarks, yet they can catch obvious regressions in lifecycles and adapters.

Points to measure:
- Host startup time with the DSL registry.
- Module load/compile time.
- Context construction time.
- Host function invocation latency.
- Database query counts.
- Number of remote calls.
- Per-execution memory allocation.
- Cache hit/miss rates.
- Concurrent execution throughput.
- Cancellation completion time.

### Avoid Overly Tight Timing Assertions

CI runners run under varying loads. Instead of asserting an execution always finishes in a few milliseconds, check for zero N+1 queries, bounded remote call counts, or run dedicated benchmarks in stable environments.

### Checking for Resource Leaks

After many executions, confirm thread counts, connections, file handles, and cache entries do not grow unboundedly. Run multiple iterations and inspect trends rather than relying on a single invocation.

### Load and Stress Tests

Separate stress tests from fast suites when time and resource costs are high. Run concurrent host requests, mixed tenants, module reloads, and external dependency failures to observe system behavior.

## Fixtures, Test Data, and Deterministic Execution

Good integration tests must be reproducible. Outcomes should never depend on wall-clock time, test execution order, or leftover data from earlier runs.

### Fixture Builders

Create builders for domain objects:

~~~text
order = OrderFixture()
  .withCustomer(activeCustomer)
  .withItems(itemA, itemB)
  .withTotal(1500000)
  .build()
~~~

Fixtures should produce valid objects obeying domain invariants, avoiding arbitrary data that fails before the DSL is even invoked.

### Fake Clocks

Time-dependent guards or functions should use controllable clocks. Tests can set fixed timestamps, advance time, and test deadlines without sleeping.

### Deterministic IDs and Random Sources

If the DSL generates IDs or uses randomness, inject generators so tests control outcomes. Never rely on unseeded environment randomness.

### Test Isolation

Parallel tests need isolated namespaces across databases, files, queues, and caches. Use unique execution IDs or tenant fixtures to avoid collisions.

### Cleanup

Cleanup must run even when assertions fail. Test harnesses can use lifecycle hooks or resource scopes to close contexts and delete fixtures.

## Testing Reloads and DSL Changes While the Host Is Running

Hosts may allow editing rules or workflows without restarting the application. This is a boundary full of race conditions.

### Reload Behavior

Verify:
- New source parses and compiles.
- Diagnostics for the new version are published.
- Broken modules do not replace working ones when atomic reload is required.
- Affected caches are invalidated.
- New requests use the new version after publish.
- In-flight requests finish on the old version or cancel per contract.

### Atomic Registry Swaps

One pattern is building the entire new registry and swapping references atomically. Never mutate individual functions or rules in place inside a registry actively read by requests if doing so creates partial state.

### Version Pinning

Each execution can be pinned to a DSL definition version. Results and audits must record that version to reproduce behavior.

### Concurrent Reloads

Run concurrent requests while repeatedly reloading. Verify no class cast errors, missing bindings, mixed schemas, or indeterminate-version results occur.

## Observability and Diagnosing Test Failures

When a test fails, enough information must be available to tell whether the bug lies in the DSL, host adapter, or dependency.

Record:
- Test case ID.
- Execution ID.
- DSL module/version.
- Host application version.
- Runtime version.
- Correlation ID.
- Source span.
- Authorization decision ID.
- Database transaction ID or test fixture key.
- External request stub history.

### Structured Logs

Test logs should have stable events and fields. Never print secrets, credentials, or full domain payloads containing sensitive data.

### Traces

Traces can link:
- Host request.
- Context construction.
- DSL compile/evaluate.
- Host functions.
- Repository calls.
- External services.
- Result mapping.

Traces reveal whether time was spent in the interpreter or host dependencies.

### Assertion Messages

Assertions should state expected conditions and actual states, such as `expected order state Paid but actual state Approved`, paired with the execution ID. Avoid bare assertions like `expected true but was false` without context.

### Failure Artifacts

CI can save diagnostics, sanitized execution traces, and test reports. DSL source or payloads should only be archived when policy permits and data is non-sensitive.

## Organizing the Host Integration Test Suite

A suite can be organized by boundary for easy execution and diagnosis:

| Test group | Contents |
|---|---|
| Runtime bootstrap | Loading runtime, registering functions, configuration |
| Compilation integration | Module resolution, compiler, caching |
| Context mapping | Principal, tenant, domain objects, clock |
| Host bindings | Functions/actions, type conversion, exceptions |
| Persistence | Repositories, transactions, rollback, concurrency |
| Messaging | Events, callbacks, retries, idempotency |
| Security | Authorization, tenant isolation, sandboxing |
| Lifecycle | Startup, shutdown, reload, cancellation |
| Extensions | Plugin discovery, registration, compatibility |
| API mapping | Results, diagnostics, error responses |
| Performance smoke | Query counts, resource leaks, basic latency |

### Test Naming

Test names should describe behavior and conditions, for example:
- `evaluating_rule_uses_authenticated_tenant_context`
- `host_action_failure_rolls_back_domain_transaction`
- `reload_keeps_previous_module_when_new_source_is_invalid`
- `unauthorized_execution_does_not_call_host_service`
- `duplicate_event_does_not_repeat_external_action`

Names stating expected outcomes let readers grasp contracts without reading implementations.

### Running by Profile

Profiles can include:
- Fast integration: lightweight database and host test harness.
- Full integration: real databases/brokers in containers.
- Security integration: sandboxes and permission boundaries.
- Compatibility: multiple runtime/host versions.
- Performance smoke: baseline metrics, not full benchmarks.

Each profile needs clear dependencies and execution conditions.

## Integrating Host Tests into CI

Host integration tests must run automatically in pipelines to catch binding and behavioral bugs before release.

Illustrative pipeline:

~~~text
Checkout
   |
   v
Compile host application
   |
   v
Run DSL unit tests
   |
   v
Start test dependencies
   |
   v
Run host integration tests
   |
   v
Collect diagnostics and reports
   |
   v
Run security / compatibility suites
   |
   v
Build release artifact
~~~

### Dependency Setup

CI must boot databases, brokers, or mock services at pinned versions. Use health checks and timeouts so tests never run before dependencies are ready.

### Parallel Execution

If tests run in parallel, each test or worker needs its own namespace. Avoid sharing database rows, queue names, or fixed ports.

### Flaky Tests

Flaky tests usually stem from sleeps, wall-clock time, test ordering, shared state, or unstable networks. Reduce flakiness with fake clocks, deterministic schedulers, isolated fixtures, and local test servers.

Never auto-retry failing tests just to turn the pipeline green. Retries can mask race conditions or real bugs. Track retries and investigate root causes.

### Test Reports

Reports should distinguish:
- Setup failures.
- Test assertion failures.
- Dependency unavailability.
- Timeouts.
- Infrastructure failures.
- Skipped tests by configuration.

If the host fails to start due to missing config, classify it as a setup or integration bootstrap failure, not a DSL evaluation failure.

## Common Pitfalls in Host Integration Testing

### Testing Only the Interpreter Without Booting Host Adapters

The interpreter may pass in isolation while the host function registry is missing or mis-mapped. Include at least one test running through the real host initialization path.

### Mocking the Very Boundary Under Test

Replacing the entire host repository with a mock fails to test transactions, query mapping, or dependency injection. Choose test doubles by goal and keep real implementations at the boundary being verified.

### Using Overly Broad Contexts

Passing the entire host container exposes far more capabilities to the DSL than intended. Tests should verify contexts expose only needed interfaces with proper permissions.

### Skipping Tenant and Principal Checks

A rule executing does not prove it ran in the right security context. Test unauthorized users, other tenants, and tampered contexts.

### Ignoring Side Effects and Rollbacks

Asserting only the interpreter's return value misses partially executed actions. Verify both host state and external boundaries.

### Relying on Sleep in Async Tests

Sleeps cause races and slow down suites. Use futures, latches, deterministic schedulers, or event probes.

### Substituting In-Memory Databases for Production Engines When Needed

In-memory engines may miss production transaction behavior, collations, or SQL dialects. Use real databases whenever that behavior is part of the verified contract.

### Failing to Isolate Caches and Registries

Leftover state from an earlier test causes false passes or random failures in later tests. Reset or namespace module caches, plugin registries, and result caches.

### Skipping Reload and Shutdown

A host may boot cleanly yet break on reload or shutdown. Give lifecycles dedicated tests.

### Logging Sensitive Data on Failure

Test reports and CI artifacts may be retained long-term or viewed broadly. Sanitize payloads, secrets, and tokens before exporting.

## Process for Building Host Integration Tests for a DSL

A practical workflow can follow these steps:

1. **Identify host boundaries:** list runtime, context builders, bindings, repositories, events, authorization, and result mapping.
2. **Write expected contracts:** specify inputs, outputs, side effects, transactions, and errors at each boundary.
3. **Choose a test harness:** instantiate the exact host configuration and DSL runtime under test.
4. **Design fixtures:** build deterministic principals, tenants, domain data, clocks, and external dependencies.
5. **Test bootstrap and compilation:** module loading, registration, versions, and caching.
6. **Test context and type mapping:** identity, scope, null, `Decimal`, time, and collections.
7. **Test host APIs:** functions/actions, exception mapping, permissions, and idempotency.
8. **Test persistence:** reads/writes, transactions, rollbacks, locking, and event consistency.
9. **Test lifecycle:** concurrent executions, cancellation, reloads, and shutdown.
10. **Test security:** tenant isolation, authorization, sandboxing, and secret handling.
11. **Test outputs:** results, diagnostics, error taxonomy, and source locations.
12. **Integrate into CI:** dependency versions, parallel isolation, reporting, and timeouts.
13. **Monitor stability:** eliminate sleeps, shared state, and nondeterminism.
14. **Expand by risk:** add compatibility, stress, or security suites when corresponding boundaries change.

Every test should make clear which parts are real implementations and which are test doubles. That tells readers what the test actually proves and prevents mistaking an isolated test for end-to-end proof of the whole system.

## Conclusion

Host integration testing confirms that a DSL behaves properly when embedded in a real application and wired into the host's context, domain services, repositories, event systems, authorization, and lifecycle. It focuses on the contracts between the DSL runtime and the host application: loading modules, compiling, resolving bindings, converting types, executing actions, managing transactions, and mapping results or errors.

A valuable test suite relies on an appropriate host test harness, deterministic fixtures, and clear test boundaries. Test both happy paths and error paths, tenant isolation, execution permissions, rollbacks, duplicate events, concurrency, cancellation, reloads, and shutdowns. Use real databases or services when their behavior belongs to the verified contract; use test doubles for external dependencies when controlled responses are needed.

When organized by boundary and automated in CI, host integration tests catch failures invisible to isolated DSL or host unit tests. They ensure a DSL not only evaluates expressions properly, but also interacts accurately, safely, and consistently with the application that owns it.
