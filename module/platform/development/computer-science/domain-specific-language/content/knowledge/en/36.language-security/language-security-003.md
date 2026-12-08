# Sandbox

A Domain-Specific Language (DSL) may allow users to describe business rules, data queries, workflows, formulas, configurations, or automated actions. When a DSL program executes, it may read data, call services, create files, send messages, or modify system state. If the DSL author is not fully trusted, executing directly inside the application process can create severe risks.

A **sandbox** is a restricted execution environment designed to control which resources a program can access and which actions it is permitted to perform. A sandbox creates a security boundary between DSL code and the host system. The goal is to allow the program to perform its assigned task within a specific permission scope while limiting impact if the program has bugs, is exploited, or intentionally attempts dangerous behavior.

In a DSL ecosystem, sandboxing can live at multiple layers. An interpreter can expose only an allowlisted set of functions; the runtime can limit memory and time; a separate process can isolate filesystem and network access; a container or WebAssembly runtime can add operating-system boundaries. These layers address different types of risks and should not be treated as equivalent.

A sandbox is not a single security switch. It is a combination of mechanisms including a threat model, capabilities, policies, isolation, resource quotas, validation, monitoring, and incident response procedures. The design must be based on the trust level of DSL authors, the data the program processes, the consequences of side effects, and the fault tolerance of the system.

This lesson covers the goals and boundaries of sandboxing, threat models for DSLs, isolation levels, capability-based security, filesystem and network controls, resource limits, data handling, host communication, multi-tenancy, operations, testing, and an example of building a sandbox for a workflow DSL.

## 1. What Is a Sandbox?

A sandbox is an environment that runs a program with restricted permissions and resources. The program can perform certain allowed operations, but cannot freely access the entire system.

For example, a shipping fee calculation DSL might be allowed to:
- Read the provided weight and delivery address.
- Use arithmetic operators and provided distance functions.
- Return a shipping fee result.
- Emit diagnostics if input data is invalid.

That program might not be allowed to:
- Read arbitrary files on the server.
- Open arbitrary network connections.
- Read environment variables containing secrets.
- Spawn child processes.
- Write to the database outside provided APIs.
- Access another tenant's data.
- Run infinitely or consume unbounded memory.

### 1.1. Sandbox vs. Normal Execution Environment

A normal host program can inherit the permissions of the running process. If the process has permission to read config directories, open network connections, and access databases, code executed inside that process can accidentally or intentionally use those permissions.

A sandbox creates a dedicated control layer. Instead of giving the DSL program direct access to all host APIs, the runtime supplies only the capabilities granted for that run.

~~~text
DSL Program
    |
    v
Sandbox Runtime
    |
    +--> Allowed DSL Functions
    +--> Scoped Data Access
    +--> Resource Limits
    +--> Policy Enforcement
    |
    v
Host Services
    |
    +--> Database API
    +--> File Service
    +--> Message Service
    +--> External API
~~~

A DSL program should not directly receive broad-privilege host objects. It interacts with a narrow facade or capability, and that layer checks permissions before performing the operation.

### 1.2. Sandboxing Is More Than Running in a Separate Process

A separate process can help isolate crashes and address spaces, but if that process still runs under an OS user with broad permissions, it can read files or access networks permitted to that user.

Similarly, containers help package and limit certain resources, but a default container is not an absolute boundary. You must configure appropriate users, namespaces, filesystems, syscalls, networks, capabilities, and runtimes.

### 1.3. Sandboxing and Trust Boundaries

A trust boundary is the boundary between trusted components and lower-trust components. For a DSL, boundaries typically lie between:
- DSL source supplied by a user or tenant.
- Parser and compiler controlled by the platform.
- Sandbox runtime.
- Host services with data access permissions.
- Operating system or infrastructure.

The parser and validator must also be included in the threat model because malicious source can exploit parser bugs or consume resources before the sandbox runtime even starts.

## 2. Why Does a DSL Need a Sandbox?

DSLs are often designed so business users can describe behavior without writing a full application. That very expressiveness can create substantial execution power.

### 2.1. User-Supplied DSLs

A platform may allow customers to write custom rules, formulas, or workflows. The provider cannot assume all programs are safe by default.

For example:
- A tenant creates an order-checking rule.
- A user creates a reporting formula.
- An operations team creates an automation workflow.
- A plugin contributes a new action.
- A system receives DSL from an API or file import.

Sandboxing limits a program's impact even when the author writes a buggy expression or has malicious intent.

### 2.2. Accidental Bugs Can Also Cause Incidents

Not every risk comes from an attacker. An infinite loop, overly broad query, or unbounded recursion can exhaust resources.

For example:

~~~text
while true {
  calculateNextValue()
}
~~~

A DSL might disallow infinite loops by design, yet recursion, nested expressions, or querying huge collections can still cause excessive resource consumption.

### 2.3. Protecting Data and Tenants

A rule belonging to tenant A must not read tenant B's data. A formula that only needs a subset of input fields should not be able to query the entire database.

Sandboxing helps restrict data by execution context, tenant, resource, and capability.

### 2.4. Containing Extension Impact

A DSL may allow plugins or custom functions. If a plugin runs with full host permissions, a buggy extension can leak data or disrupt the entire platform.

An extension API with narrow capabilities and a controlled lifecycle reduces the blast radius.

### 2.5. Supporting Safe Execution at Scale

When thousands of programs created by many users run concurrently, each execution needs its own quota, timeout, isolation, and telemetry. Sandboxing provides the foundation for a platform to process heterogeneous programs on shared infrastructure.

## 3. Threat Model for DSL Execution

Before choosing sandboxing technology, identify assets to protect, actors that may pose risks, attack paths, and consequences.

### 3.1. Assets to Protect

- Project source code and artifacts.
- Business data and personal data.
- Credentials, tokens, and secrets.
- Databases and message brokers.
- Host filesystem.
- Internal networks.
- CPU, memory, and storage resources.
- Other tenants.
- Runtime availability and integrity.

### 3.2. Actors and Input Sources

DSL input may originate from:
- End users.
- Tenants or external organizations.
- Imported repositories.
- Plugins or extensions.
- Integration APIs.
- Templates or code generators.
- Another workflow generating DSL.

Trust levels may vary by source. A file signed and approved by an administrator may be permitted different capabilities than an expression entered directly by a user.

### 3.3. Categories of Dangerous Behavior

| Risk category | Examples | Impact |
| --- | --- | --- |
| Resource exhaustion | Large loops, deep recursion, massive collections | CPU or memory exhaustion |
| Unauthorized data access | Reading another tenant or restricted fields | Data leakage |
| Filesystem access | Reading secrets or overwriting files | Credential exposure, data corruption |
| Network access | Calling internal endpoints or exfiltrating data | SSRF, information leakage |
| Host escape | Calling reflection or native APIs | Sandbox bypass |
| Side-effect abuse | Sending messages or creating duplicate transactions | Unintended business mutations |
| Denial of service | Spawning many tasks or requests | Reduced availability |
| Supply-chain risk | Malicious plugins or dependencies | Runtime compromise |

### 3.4. Trust Assumptions

Document explicitly:
- Is DSL source treated as untrusted?
- Are the compiler and runtime part of the trusted computing base?
- Are plugins signed or uploaded by users?
- Do host services check authorization independently?
- Can a worker be compromised?
- Is the sandbox responsible for protecting the kernel?

A good design does not assume every layer is flawless. It reduces privileges, limits blast radius, and detects anomalous behavior.

### 3.5. Security Objectives

Objectives can include:
1. Execute only granted capabilities.
2. Never access out-of-scope data.
3. Never exceed resource quotas.
4. Never escape execution boundaries.
5. Prevent failures in one execution from corrupting others.
6. Support stopping and revoking executions.
7. Maintain sufficient auditing and telemetry for investigation.

## 4. Sandbox and Isolation Layers

No single mechanism fits every DSL. Multiple layers can be combined depending on the risk level.

### 4.1. Language-Level Sandbox

The interpreter supports only an allowlisted set of syntax and functions. There are no APIs to directly invoke reflection, filesystem, or processes.

For example, an expression DSL might support:
- Booleans and arithmetic.
- String manipulation.
- Date operations.
- Collection operations.
- Certain pure domain functions.

The advantage is simplicity and tight control over semantics. The limitation is that if the runtime or a native extension has a bug, language-level restrictions can be bypassed.

### 4.2. API-Level Sandbox

The host provides only a narrow facade or capability object with specific methods. The program does not receive a service locator or container capable of accessing every service.

For example, an order-reading capability might allow only fetching the current order:

~~~text
orderAccess.currentOrder()
orderAccess.getItemSummary(itemId)
~~~

Do not provide a general-purpose database connection.

### 4.3. Process Isolation

Running the DSL in a separate process creates a separate address space and lets a supervisor terminate the process upon timeout or crash.

However, a separate process can still access OS resources under its user's permissions. OS permissions, filesystem restrictions, network policies, and resource limits are still needed.

### 4.4. Container Isolation

Containers can restrict:
- Filesystem mounts.
- Users and groups.
- CPU and memory.
- Process count.
- Network namespaces.
- Linux capabilities.
- Syscalls via seccomp.
- Writable paths.

Containers must be configured securely. Avoid running privileged containers, mounting the Docker socket, or sharing sensitive host directories.

### 4.5. Virtual Machines

VMs provide a separate kernel boundary and stronger isolation than processes/containers under certain threat models. Startup overhead and resource costs are typically higher. VMs can fit untrusted code or workloads requiring strong isolation.

### 4.6. WebAssembly

WebAssembly (Wasm) provides an explicit module and import/export model. A module can only access imported host functions, and the runtime can bound memory, execution fuel, or time.

Wasm is a compelling option for DSLs compiled to modules, though host imports still represent the program's effective privileges. If the host provides overly broad APIs, the sandbox remains weak.

### 4.7. Comparing Isolation Levels

| Mechanism | Primary isolation | Advantages | Limitations to note |
| --- | --- | --- | --- |
| Restricted interpreter | Language and API | Lightweight, clear semantics | Runtime or extension bugs can bypass boundaries |
| Separate process | Address space and lifecycle | Easy to terminate, crash isolation | Does not restrict OS access on its own |
| Container | OS processes and namespaces | Quotas and filesystem/network policies | Shares host kernel |
| WebAssembly runtime | Modules and imported capabilities | Narrow API, memory isolation | Host imports remain a trusted boundary |
| Virtual machine | Guest OS | Stronger isolation in many models | Resource-heavy, complex operations |

### 4.8. Defense in Depth

A system can combine:
- Parser with size and depth limits.
- Interpreter with only safe built-ins.
- Narrow capability APIs.
- Separate worker processes.
- Unprivileged containers.
- Deny-by-default networking.
- CPU, memory, and wall-clock quotas.
- A supervisor empowered to terminate workers.
- Auditing and alerts.

Multiple layers reduce the likelihood that a single bug compromises the entire boundary.

## 5. Capability-Based Security

A capability is a specific permission granted to an execution to perform an operation on a resource. Rather than letting the program look up all available services, the runtime passes in only the required capabilities.

### 5.1. Authority by Capability

A program may receive:
- `ReadOrderCapability` for one order ID.
- `WriteResultCapability` for one output record.
- `SendNotificationCapability` for one specific template.
- `ReadReferenceDataCapability` for a filtered dataset.

The program does not receive permission to read the entire database or send arbitrary messages.

### 5.2. Least Privilege

The principle of least privilege requires each execution to hold only the minimum permissions needed to complete its task.

For example, a rule calculating a discount only needs to read `total`, `customer tier`, and `promotion flags`. It does not need to read email addresses, home addresses, or payment tokens.

### 5.3. Capability Objects

A capability object can encapsulate:
- Resource scope.
- Allowed operations.
- Tenant identity.
- Expiration.
- Quotas.
- Audit context.

Example:

~~~text
ReadOrderCapability {
  tenantId: "tenant-17"
  orderId: "order-42"
  operations: [readSummary, readItems]
  expiresAt: ...
}
~~~

Values in this example are illustrative. Real capabilities should be created on a trusted host and must not be forgeable from DSL data.

### 5.4. Never Pass the Service Container

Never pass the entire dependency injection container, application context, or host object graph into the interpreter. A single object may hold references to many other services and break permission boundaries.

Instead, create small interfaces and adapters that verify permissions on every operation.

### 5.5. Capability Attenuation

A capability can be narrowed when passed to a sub-workflow or function. For example, a parent has permission to read an order; a child receives permission to read only selected fields of that order.

Child permissions must never be broader than parent permissions unless granted by a trusted authority.

### 5.6. Capability Revocation

Capabilities may expire or be revoked when:
- Execution finishes.
- A user's permissions are revoked.
- A tenant is locked.
- A workflow is canceled.
- Policies change.
- Quotas are exceeded.

The runtime must check permissions at operation time, especially for long-running executions.

## 6. Secure API Design for DSLs

Host APIs are the gateway through which DSL programs interact with the system. API design determines most of the attack surface.

### 6.1. Narrow Domain APIs

Prefer APIs expressing specific business operations:

~~~text
inventory.reserve(orderId, itemId, quantity)
payment.request(orderId, amount, idempotencyKey)
notification.send(templateId, recipientRef)
~~~

These APIs can enforce business rules, tenant scoping, quotas, and auditing. They are safer than general-purpose APIs like unrestricted `executeSql` or `httpRequest`.

### 6.2. Avoid `eval` and Dynamic Execution

Do not provide an `eval` function that executes arbitrary host code. If the DSL needs dynamic expressions, parse them into an AST and evaluate them using an evaluator with explicit semantics and an allowlist.

### 6.3. Avoid Unrestricted Reflection

Reflection can expose unexpected methods, fields, or classes. Expose only permitted types and members. Type resolvers should use allowlists or explicit export metadata.

### 6.4. Never Expose Raw Host Objects

A host entity object might have getters that perform lazy database loads or methods that cause side effects. Use immutable data transfer objects or proxies with explicit policies.

### 6.5. Input and Output Checking

Every host API must:
- Check types.
- Check sizes.
- Check tenant and ownership.
- Check values within valid domains.
- Limit element counts.
- Normalize errors.
- Mask data in logs.

Output from the host must also be bounded before returning to the sandbox.

### 6.6. Async APIs

If the DSL invokes asynchronous APIs, the runtime must limit concurrent calls, timeouts, and cancellation. Do not let a single program spawn millions of futures or tasks.

### 6.7. Idempotency

Actions with side effects should support idempotency keys or request identities. When the runtime retries after a timeout, the same action should not create unintended duplicate transactions.

## 7. Filesystem Sandbox

The filesystem is a major source of risk because the host may store source code, secrets, credentials, and data from multiple applications.

### 7.1. Deny by Default

Grant no filesystem access to the DSL by default. If a task must read files, grant only a specific set of resources or directories.

### 7.2. Read-Only Inputs

A sandbox can mount inputs read-only and provide a separate output directory. This reduces the risk of a program overwriting source or system files.

### 7.3. Path Traversal

Do not merely check whether a path string starts with a prefix. Paths containing parent segments, symbolic links, or varying encodings can escape the intended directory.

You must:
- Normalize paths according to the filesystem.
- Resolve symbolic links per policy.
- Use directory handles or APIs capable of enforcing root boundaries.
- Check permissions at file-open time.
- Avoid races between path validation and path usage.

### 7.4. Symlinks and Mounts

A file inside the sandbox may be a symlink pointing outside. A container may accidentally mount sensitive host directories. Policies must control both symlinks and mount configurations.

### 7.5. File Limits

If file writes are permitted, limit:
- Target directory.
- Total storage size.
- Individual file size.
- File count.
- Operation count.
- File types if applicable.
- File retention time.

### 7.6. Temporary Directories

Each execution should have its own temporary directory with restricted permissions and cleanup upon completion. Do not share temporary directories across tenants if there is a risk of guessing names or reading each other's files.

### 7.7. File Handles and Cleanup

On timeout or termination, the runtime must close handles and delete temporary data per policy. Cleanup must be resilient to worker crashes.

## 8. Network Sandbox

Network access can allow a DSL to call internal services, cloud metadata endpoints, or exfiltrate data externally.

### 8.1. Network Deny-by-Default

If the DSL does not need networking, grant no network access. If needed, permit only declared endpoints and operations.

### 8.2. SSRF

A DSL with a URL fetch function can be abused to call:
- Loopback.
- Private networks.
- Cloud metadata endpoints.
- Control planes.
- Internal services not intended for users.

Checking only the initial hostname is insufficient because DNS can change or redirects can point elsewhere. Policies must check resolved addresses, redirects, schemes, ports, and egress routes.

### 8.3. Endpoint Allowlists

A network capability API might allow only:
- Specific hostnames.
- Specific ports.
- Specific HTTP methods.
- Specific path prefixes.
- Request/response size limits.
- Timeouts and rate limits.

### 8.4. Disallow Arbitrary Sensitive Headers

The host should manage authorization headers and credentials itself. The DSL should not arbitrarily set or read internal headers without an explicit capability.

### 8.5. Response Size and Decompression

An endpoint can return huge responses or compressed payloads with high expansion ratios. Limit compressed size, decompressed size, parse depth, and read duration.

### 8.6. Egress Proxies

A centralized egress proxy can inspect destinations, DNS resolution, TLS, and rates. However, a proxy is only effective if the sandbox cannot bypass it via another route.

### 8.7. Network Identity

Each execution or tenant can use a distinct identity for policy and auditing. Avoid sharing broad-privilege credentials across all sandboxes whenever possible.

## 9. CPU, Memory, and Time Limits

Resource exhaustion can impact the entire runtime. Limits must be enforced by a trusted mechanism outside the DSL program.

### 9.1. Wall-Clock Timeouts

A wall-clock timeout limits total execution duration. When time expires, the supervisor requests cancellation and, after a grace period, can terminate the worker.

### 9.2. CPU Budgets

A CPU budget limits CPU time or instructions/fuel. For interpreters, evaluation steps can be counted. For Wasm, the runtime can support fuel or epoch interruption. For containers, cgroups can limit CPU.

### 9.3. Memory Limits

Memory limits prevent oversized collections or object graphs. Define behavior when thresholds are exceeded: return a resource-limit error, terminate execution, or transition the instance to a failed state.

### 9.4. Recursion and Call Depth

Limit:
- Call stack depth.
- AST evaluation depth.
- Recursion count.
- Nested query depth.
- Expression complexity.

A parser can reject overly nested structures before the runtime runs.

### 9.5. Collection and Output Size

Limit element counts, string sizes, record counts, nested projection depth, and output payloads. A program might run quickly yet return gigabytes of data.

### 9.6. Concurrency Quotas

Limit active tasks, async calls, timers, and child workflows. Quotas can be enforced per execution, per tenant, and cluster-wide.

### 9.7. Quotas and Fairness

One tenant should not monopolize workers. Apply:
- Per-tenant concurrency.
- Weighted queues.
- Rate limits.
- Fair scheduling.
- Per-tenant CPU budgets.
- Burst quotas.

### 9.8. Cancellation

Cancellation must propagate to the interpreter, async operations, and host APIs. If code is executing in a non-interruptible native call, the worker process may need to be terminated after timeout.

## 10. Language and AST Controls

A DSL can reduce risk by restricting which constructs are permitted in the grammar and semantic model.

### 10.1. Syntax Allowlists

An expression DSL might allow only:
- Literals.
- Bound variables.
- Arithmetic and Boolean operators.
- Conditional expressions.
- Exported functions.
- Collection operators.

Do not provide arbitrary imports, class loading, native calls, or process execution if business goals do not require them.

### 10.2. AST Validation

After parsing, a validator can walk the AST and reject nodes disallowed by the sandbox profile.

For example, a Formula profile might forbid:
- Loops.
- Recursion.
- Assignments.
- Function definitions.
- File operations.
- Network operations.

A Workflow profile might allow actions, but only through declared capabilities.

### 10.3. Type Safety

The type checker should prevent access to unexported members and prevent passing wrongly typed data to host APIs. Static type checking reduces certain bugs but does not replace authorization or runtime quotas.

### 10.4. Complexity Budgets

Static cost can be estimated from:
- AST node count.
- Tree depth.
- Function call count.
- Branch count.
- Nested query count.
- Literal sizes.

A static budget cannot predict all runtime costs accurately, but it can reject overly complex programs before running.

### 10.5. Recursion Policies

If recursion is unnecessary, forbid it completely. If needed, require declared bounds or enforce runtime depth limits.

### 10.6. Safe Built-ins

Built-ins should have pure semantics, predictable runtime, and bounded inputs. Regexes, JSON parsers, date formatters, and collection operations can all cause resource exhaustion if unbounded.

### 10.7. Compile-Time vs. Runtime Policy

Compile-time validators check structure, types, and declared capabilities. Runtime enforcement must still check permissions, quotas, and current state because context can change after compilation.

## 11. Data Isolation and Multi-Tenancy

A multi-tenant DSL platform must protect data between tenants at every layer.

### 11.1. Trusted Tenant Context

Tenant identity must come from the authenticated execution context created by the host. Never trust a `tenantId` self-asserted by DSL source or input payloads.

### 11.2. Scoped Data Access

Repositories or data services receive tenant scope from trusted context:

~~~text
orderAccess.findById(orderId)
~~~

The service automatically applies tenant predicates and authorization. Do not require the DSL to manually add tenant filters to every query.

### 11.3. Database Isolation

Options include:
- Tenant-aware query filters.
- Row-level security.
- Separate schemas/databases.
- Separate credentials.
- Per-tenant or policy-driven connection pools.

Whichever option is chosen, prevent a query DSL from bypassing tenant filters.

### 11.4. Cache Isolation

Cache keys must include tenant or security scope whenever data depends on permissions. Never use global cache objects that could return another tenant's data.

### 11.5. Shared Workers

If multiple tenants share worker processes, avoid mutable global state, unscoped static caches, and thread-local context leaking across requests.

### 11.6. Execution Isolation

For untrusted workloads, use worker pools separated by trust tier or tenant group. High-risk tenants can run in dedicated sandboxes or VMs.

### 11.7. Noisy Neighbors

One tenant can generate many executions or heavy workloads. Per-tenant quotas and fair scheduling help limit impact on other tenants.

## 12. Secrets and Credentials

Secrets should not appear in DSL source, ASTs, debug views, or telemetry unnecessarily.

### 12.1. Secret References

Instead of embedding an API key:

~~~text
call paymentProvider.charge(order)
~~~

The host can resolve credentials from a secret manager according to granted capabilities. The DSL references only the integration identity.

### 12.2. Secret Scopes

Credentials should be scoped by:
- Tenant.
- Environment.
- Service.
- Operation.
- Expiration.
- Resource scope.

### 12.3. Never Expose Secrets to Expressions

If a DSL receives a secret as a `String`, the program could concatenate it into output or logs. Use non-serializable secret handles or allow passing only to approved APIs.

### 12.4. Redaction

Redaction must apply to:
- Logs.
- Trace attributes.
- Exceptions.
- Debugger variable views.
- Pipeline outputs.
- Error messages.
- Support bundles.

Do not rely on DSL authors avoiding logging secrets themselves.

### 12.5. Rotation and Revocation

Long-running executions may span credential rotations. Host APIs should resolve credentials per current policy and support capability revocation.

## 13. Communication Between Sandbox and Host

A sandbox often needs to return results or request the host to perform operations. Communication requires clear protocols and contracts.

### 13.1. Input Boundaries

The host should normalize inputs:
- Validate schemas.
- Enforce size limits.
- Strip disallowed fields.
- Apply tenant scope.
- Freeze or snapshot data if reproducibility is required.

### 13.2. Output Boundaries

Outputs must be validated for:
- Schema and types.
- Size.
- Element count.
- Encoding.
- Allowed fields.
- Absence of internal host handles or objects.

### 13.3. Host Call Protocol

A request may contain:
- Capability ID.
- Operation name.
- Input payload.
- Request ID.
- Deadline.
- Correlation ID.

The host verifies capability, quota, and permissions before executing.

### 13.4. Error Mapping

Host exceptions should not pass raw stack traces or credentials into the sandbox. Convert them into structured error codes and messages. More detailed diagnostics can be reserved for authorized operators.

### 13.5. Re-Entrancy

If a host call invokes back into the sandbox or triggers another execution, avoid re-entrant calls that corrupt state or cause deadlocks. Use message queues or clear async boundaries.

### 13.6. Protocol Versioning

When host APIs change, sandbox artifacts may have been compiled against older versions. Attach API or capability versions to artifacts and check compatibility at startup.

## 14. Plugins and Extensions in the Sandbox

Plugins can extend a DSL with functions, types, actions, or data providers. This is an important attack surface.

### 14.1. Plugin Trust Levels

Classification may include:
- Platform-published built-ins.
- Signed and reviewed plugins.
- Organization-internal plugins.
- Tenant-supplied extensions.
- Completely untrusted code.

Each category can be permitted to run under different isolation profiles.

### 14.2. Extension Contracts

Plugins must declare:
- Exported functions or actions.
- Input/output schemas.
- Required capabilities.
- Resource quotas.
- Version compatibility.
- Side effects.
- Cancellation behavior.

### 14.3. Do Not Run Arbitrary Plugins in the Host Process

If a plugin is untrusted native code or host-language code, running in the same process as the application can break DSL sandbox boundaries. Use separate process or runtime isolation.

### 14.4. Signatures and Provenance

Verify distribution sources, signatures, or checksums where supported by the platform. Record plugin versions in execution records for traceability.

### 14.5. Plugin Dependencies

Pin dependency versions and inspect dependency graphs. Avoid dynamically fetching dependencies from uncontrolled sources while the sandbox is running.

### 14.6. Revocation

If a plugin is found to have a security vulnerability, the system must have a way to block new executions, revoke capabilities, and identify which instances used that plugin.

## 15. Determinism and Reproducibility

Some DSLs require reproducible results, such as rule engines, pricing, compliance, and decision workflows.

### 15.1. Sources of Non-Determinism

Results may depend on:
- Current time.
- Random numbers.
- Network responses.
- Database state.
- Locale.
- Timezone.
- Environment variables.
- Unstable iteration order.

### 15.2. Explicit Inputs

Pass clocks, random seeds, and external data through an execution context instead of letting the program access global host state.

~~~text
executionContext {
  now: fixedInstant
  randomSeed: 48291
  locale: "vi-VN"
  timezone: "Asia/Ho_Chi_Minh"
}
~~~

### 15.3. Pure Functions

Pure functions return results solely from inputs and have no side effects. They are easier to sandbox, cache, and test.

### 15.4. Recording External Results

If an action calls an external API, store request identity and response metadata for auditing or replay. Replay must not re-trigger side effects when the goal is reconstructing historical results.

### 15.5. Deterministic Execution Does Not Replace Security

A deterministic program can still access data unlawfully if capabilities are overly broad. Reproducibility and security are separate goals.

## 16. Lifecycle and Supervisor

Sandbox execution must be managed by a trusted component outside the program.

### 16.1. Lifecycle

An execution may transition through:

~~~text
CREATED
   |
   v
POLICY_CHECK
   |
   v
STARTING
   |
   v
RUNNING
   |
   +--> SUCCEEDED
   +--> FAILED
   +--> TIMED_OUT
   +--> CANCELLED
   +--> RESOURCE_LIMIT
~~~

### 16.2. Supervisor

The supervisor is responsible for:
- Creating worker or runtime instances.
- Supplying inputs and capabilities.
- Applying quotas.
- Monitoring heartbeats.
- Receiving results.
- Canceling or terminating executions.
- Collecting telemetry.
- Cleaning up resources.
- Storing state and audit logs.

### 16.3. Watchdog

A watchdog can detect unresponsive workers, missed heartbeats, or executions exceeding deadlines. It must distinguish slow workers from dead workers.

### 16.4. Graceful Cancellation

Before forceful termination, the supervisor can send a cancellation signal and allow a grace period for cleanup, then terminate the process or runtime if unresponsive.

### 16.5. Worker Recycling

Workers can be reused to reduce startup costs. However, all state must be reset between executions, temporary data deleted, and no objects, threads, or caches from a prior tenant allowed to leak into a subsequent tenant.

### 16.6. Crash Recovery

If a worker crashes, the supervisor records the outcome and decides on retries per policy. Never blindly retry side effects; use idempotency and reconciliation.

## 17. Observability and Auditing in the Sandbox

A sandbox needs sufficient telemetry to detect abuse and investigate incidents without leaking data.

### 17.1. Execution Records

A record may include:
- Execution ID.
- Tenant ID or scoped tenant reference.
- DSL artifact version.
- Sandbox profile.
- Runtime version.
- Start/end times.
- Outcome.
- CPU and memory usage.
- Capability calls.
- Resource-limit events.
- Error code.

### 17.2. Security Events

Record events such as:
- Capability denied.
- Path access denied.
- Network destination blocked.
- Quota exceeded.
- Invalid host call.
- Worker terminated.
- Policy version changed.
- Plugin rejected.

### 17.3. Audit Trail

Audit records should be immutable or tamper-protected per system requirements. They show who triggered an execution, which policy was applied, and which operations were accepted.

### 17.4. Never Log Arbitrary Payloads

Logging entire DSL inputs or host responses can expose data. Log only required metadata, IDs, and error codes; sensitive contents must be masked or omitted.

### 17.5. Alerts

Alerts can be based on:
- Unusual spikes in capability-denied rates.
- Tenants repeatedly exceeding CPU quotas.
- Worker crash counts.
- Increases in network-deny events.
- Multiple execution timeouts.
- Attempts to access out-of-scope resources.

A single denial may be a normal configuration mistake; alerts should consider frequency, severity, and context.

## 18. Sandbox Profiles by DSL Type

Not every DSL needs the same privilege level. Profiles can be defined by use case.

### 18.1. Formula Profile

Used for formulas or expressions:
- Only arithmetic, Boolean, string, and date operations.
- No filesystem.
- No network.
- No processes.
- No mutation.
- Limits on AST size, depth, and evaluation fuel.
- Output is a scalar or small record.

### 18.2. Query Profile

Used for query DSLs:
- Read-only via query capabilities.
- Mandatory tenant scope.
- Entity and field allowlists.
- Limits on row count, query duration, and nesting depth.
- No arbitrary SQL or raw connections.
- Sensitive field masking.

### 18.3. Workflow Profile

Used for workflows:
- Actions permitted via registry.
- Capabilities scoped per action and instance.
- Timeouts, retries, and concurrency quotas.
- Idempotency for side effects.
- Event correlation.
- State persistence.
- No general-purpose host APIs.

### 18.4. Template Profile

Used for templates or document generation:
- Reads only provided data.
- No filesystem access outside the output area.
- No arbitrary network calls.
- Limits on output size and render time.
- Context-aware output escaping to prevent injection.

### 18.5. Plugin Profile

Used for extensions:
- Pre-declared capabilities.
- Version pinning.
- Process or Wasm isolation depending on trust.
- Resource quotas.
- Signature/provenance.
- Auditing and revocation.

### 18.6. Profile Composition

An execution may combine profiles, but effective permissions must be the intersection of permitted policies unless a trusted authority explicitly grants more. Never accidentally union permissions.

## 19. Example: Sandbox for a Shipping Pricing DSL

Suppose a platform lets each store write rules to calculate shipping fees:

~~~text
rule shippingFee(order: Order): Decimal {
  let base = 20000
  let distanceFee = order.distanceKm * 1500

  if order.total >= 1000000 {
    return 0
  }

  return base + distanceFee
}
~~~

The rule only needs to read a few fields of `Order` and return a `Decimal`.

### 19.1. Input Contract

The host constructs an immutable input DTO:

~~~text
ShippingInput {
  orderId: OrderId
  total: Decimal
  distanceKm: Decimal
  destinationZone: ZoneCode
}
~~~

Do not pass the entire `Order` entity, which might contain customer emails, payment tokens, or lazy service references.

### 19.2. Language Profile

Permitted:
- Variable declarations.
- Decimal arithmetic.
- Comparisons.
- `if` expressions.
- `return`.
- Certain pure built-ins.

Forbidden:
- Network calls.
- File access.
- Reflection.
- Dynamic class loading.
- Process execution.
- Arbitrary recursion.

### 19.3. Resource Policy

Example policy:
- Short wall-clock timeout.
- Evaluation step limit.
- AST node count limit.
- Output size limit.
- No async tasks.
- No filesystem or network capabilities.

Specific quota values must be tuned according to the runtime and real workload.

### 19.4. Execution Flow

~~~text
Trusted Host
    |
    +--> Validate input
    +--> Resolve tenant rule version
    +--> Create sandbox context
             |
             v
        Parse / Validate
             |
             v
        Evaluate Rule
             |
             v
        Check Output Type
             |
             v
        Return Decimal
~~~

### 19.5. Output Verification

The host verifies that the output is a valid `Decimal`, within the allowed fee range, and not `NaN` or out-of-bounds. Even though the rule is type-checked, the host still checks the contract at the boundary.

### 19.6. Execution Investigation

If a rule times out, the execution record stores rule version, runtime version, AST complexity, elapsed time, and quota outcome. There is no need to log full customer data.

## 20. Example: Sandbox for a Workflow DSL with Actions

A workflow DSL might be permitted to call certain business actions:

~~~text
workflow confirmOrder(orderId) {
  let order = orderAccess.getSummary(orderId)

  if order.status != PENDING {
    reject("Order is not pending")
  }

  let reservation = inventory.reserve(
    order.id,
    order.items
  )

  payment.request(
    order.id,
    order.total,
    reservation.idempotencyKey
  )

  wait for payment.accepted
}
~~~

### 20.1. Capability Registry

The runtime exposes only:
- `orderAccess.getSummary`.
- `inventory.reserve`.
- `payment.request`.
- Event subscription `payment.accepted`.

Do not expose raw databases, arbitrary HTTP clients, or the filesystem.

### 20.2. Capability Scope

`orderAccess` reads only orders belonging to the current tenant. `inventory.reserve` may only be called for granted warehouses and items. `payment.request` accepts only valid amounts and idempotency keys.

### 20.3. Action Policy

Each action has:
- Timeout.
- Retry policy.
- Idempotency.
- Input/output schema.
- Audit event.
- Permission check.
- Cancellation semantics.

### 20.4. State and Recovery

Workflow state is persisted durably before waiting for the payment event. When a worker restarts, the supervisor recovers the instance and subscription. Do not re-invoke `payment.request` if the action was already confirmed as successfully sent.

### 20.5. Tenant Isolation

Tenant context is attached to the execution by the host. The DSL cannot switch tenants by modifying `orderId` or passing a different `tenantId`.

## 21. Common Design Mistakes

**Blocking only a few dangerous keywords.** A program can access the host through other functions or objects. Design API and capability boundaries and control all call paths.

**Running untrusted code in the host process.** An interpreter or extension bug can affect the application. Choose appropriate isolation and reduce host privileges.

**Sharing database credentials with the sandbox.** A query could cross tenant scopes. Use data services with authorization or scoped credentials and policies.

**Allowing arbitrary networking.** The DSL can access metadata endpoints or internal services. Deny by default and inspect destinations at the egress boundary.

**Checking paths via string prefix.** Symlinks and path normalization can escape directories. Use safe filesystem APIs and enforce policies at file-open time.

**Omitting CPU and memory limits.** Loops or huge collections can exhaust workers. Enforce quotas via the supervisor or runtime.

**Using UI timeouts only.** Closing a user screen does not stop the worker. Let the supervisor enforce deadlines and terminate executions.

**Exposing the entire service container.** The DSL may reach unintended APIs. Pass narrow task-specific capabilities.

**Trusting tenant IDs from source or input.** Programs can spoof tenants. Derive tenant context from the authenticated host.

**Running native plugins in the same process.** Plugins can wield host-level privileges. Isolate untrusted plugins and verify provenance.

**Failing to reset shared workers.** State or caches from previous executions can leak into subsequent ones. Clean up and test worker reuse.

**Skipping output checks.** Outputs can be oversized or violate contracts. Validate schemas, sizes, and value ranges at boundaries.

**Logging all data for debugging.** Telemetry can expose secrets and personal data. Mask, minimize data, and restrict access.

**Allowing direct state or database mutations.** Programs can bypass transitions and invariants. Route through controlled domain APIs.

## 22. Testing the Sandbox

A sandbox must be tested as a security boundary. Ordinary functional testing is insufficient to prove isolation.

### 22.1. Policy Tests

Verify:
- Granted capabilities work properly.
- Ungranted capabilities are denied.
- Expired capabilities are denied.
- Tenant scope cannot be changed.
- Operations exceeding quotas are blocked.
- Policy versions are recorded in executions.

### 22.2. Language Escape Tests

Attempt:
- Reflection.
- Dynamic imports.
- Native calls.
- Class loading.
- Access to host objects.
- Overly deep recursive calls.
- Oversized ASTs.
- Overly deep parser nesting.

The goal is to confirm all access paths outside the allowlist are rejected.

### 22.3. Filesystem Tests

Attempt:
- Path traversal.
- Symlink escapes.
- Reading files outside the root.
- Writing files outside the output directory.
- Oversized files.
- Creating too many files.
- Cleanup after timeouts.

### 22.4. Network Tests

Attempt:
- Loopback.
- Private IPs.
- Cloud metadata endpoints.
- DNS rebinding scenarios.
- Redirects to forbidden addresses.
- Disallowed ports.
- Oversized responses.
- Timeouts and slow responses.

Tests must run in an isolated environment without accessing production systems.

### 22.5. Resource Exhaustion Tests

Create workloads with:
- Infinite loops.
- Deep recursion.
- Expensive regexes.
- Large collections.
- Large strings.
- Many async tasks.
- Nested queries.
- Oversized outputs.

Verify quotas stop execution and workers remain available for other workloads.

### 22.6. Isolation Tests

Run two tenants concurrently and verify:
- No cross-tenant data reads.
- No shared mutable state.
- No reading each other's temp files.
- No wrong credential usage.
- No cross-tenant quota interference outside policy.

### 22.7. Supervisor Tests

Test:
- Worker crashes.
- Timeouts.
- Cancellation.
- Missed heartbeats.
- Process termination.
- Post-crash cleanup.
- Retries with idempotency.
- Worker reuse without state leakage.

### 22.8. Fuzzing

Fuzz the parser, AST validator, protocol decoder, and host-call boundary with malformed inputs and extreme structures. Monitor for crashes, hangs, memory growth, and policy bypasses.

### 22.9. Penetration Testing

For sandboxes running untrusted code, conduct independent security assessments against the real threat model. Specifically inspect container/VM configurations, syscall boundaries, network egress, and host APIs.

## 23. Process for Building a DSL Sandbox

Implementation can follow these steps:

### Step 1: Determine Trust Levels

Classify DSL sources, plugins, tenants, and execution environments. Identify assets and consequences if a program exceeds its authority.

### Step 2: Select a Language Subset

Support only syntax required for the task. Disable or remove dynamic execution, reflection, and native access if unneeded.

### Step 3: Design the Capability API

Enumerate allowed business operations. Each API has a scope, schema, quota, timeout, audit trail, and cancellation behavior.

### Step 4: Build the Policy Engine

Define profiles by DSL type, tenant, environment, and trust level. Policies must be versioned and recorded in execution records.

### Step 5: Choose Isolation Mechanisms

Select interpreter boundaries, processes, containers, Wasm, or VMs based on the threat model. Do not assume a single layer covers every risk.

### Step 6: Enforce Resource Quotas

Limit CPU, memory, wall-clock time, recursion, AST size, output size, files, networking, and concurrency.

### Step 7: Protect Data Boundaries

Use DTOs, tenant-aware services, field-level authorization, redaction, and output validation. Never pass raw host objects or secrets.

### Step 8: Build the Supervisor

Manage lifecycle, heartbeats, cancellation, termination, cleanup, crash recovery, and worker recycling.

### Step 9: Instrument and Audit

Record execution identity, policy, capability calls, denied operations, quota events, and outcomes. Limit sensitive data in telemetry.

### Step 10: Run Adversarial and Operational Testing

Execute policy tests, escape tests, resource exhaustion tests, network/filesystem tests, multi-tenant isolation tests, fuzzing, and penetration testing.

## 24. Conclusion

A sandbox is a restricted execution environment that ensures a DSL uses only granted resources and actions. A secure design starts from a threat model and trust boundaries, then combines language restrictions, capability-based APIs, process or runtime isolation, resource quotas, filesystem/network controls, and tenant data protection.

Narrow capabilities ensure programs perform only assigned tasks. The supervisor guarantees timeouts, cancellation, termination, and cleanup. Policies must be enforced at runtime and in host services, not only in the parser or UI. For high-risk workloads, containers, WebAssembly, or VMs can be combined with appropriate OS-level controls.

Sandboxing cannot replace every security layer in a system. It must be tested against escape, resource exhaustion, path traversal, SSRF, concurrency, and multi-tenant isolation scenarios. When permission boundaries are explicit, quotas are enforced, and every execution is observable, a DSL platform can let users extend behavior while keeping system impact under control.
