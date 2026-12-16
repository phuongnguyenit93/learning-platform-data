# Restricting Operators, Extension Functions, and Executor Access Rights

A declarative specification describes what the user wants the system to perform, yet that does not mean the user is permitted to request every computation or every resource the engine can access. A query may be syntactically valid while reading out-of-scope tables; a DSL expression may call an extension function that opens files; a rule may create a CPU-intensive loop; a desired-state manifest may request cluster-admin privileges.

Therefore, the executor needs an explicit security boundary between **untrusted specifications**, **the granted capability set**, and **the resources the execution identity is allowed to use**. This boundary must govern both built-in operators and extension functions, plugins, UDFs, rule actions, and backend connectors. Compile-time checks reject early; runtime enforcement protects against changes in permissions, data, and actual execution paths.

This lesson focuses on designing operator/function allowlists, managing extensions, sandboxing, execution budgets, data permissions, and executor privileges. Examples illustrate internal systems or lab environments; specific API names and mechanisms depend on the engine.

## 1. Threat Model: Declarative Specifications Remain Untrusted Input

Specifications typically arrive from API clients, DSL users, rule repositories, CI pipelines, tenants, or other controllers. Even when source is authored by trusted developers, runtime inputs and parameters can still be controlled by end users.

Assets to protect:

- Other tenants' data or out-of-scope tables/columns.
- Credentials, signing keys, and workload identities.
- CPU, memory, threads, connections, file descriptors, and network bandwidth.
- Internal metadata, schemas, topologies, and execution plans.
- Control planes such as clusters, deployments, IAM, and secret stores.
- Data integrity, transactions, and side effects.
- Availability of the engine and shared tenants.

Common threats:

- Invoking disallowed operators or functions.
- Using deeply nested expressions, recursion, or heavy joins to exhaust resources.
- Extensions running code outside the sandbox or using host process privileges.
- SQL injection, dynamic identifiers, or over-privileged queries.
- Functions reading files, making network calls, or spawning unexpected processes.
- Rule/constraint models creating loops or oversized search spaces.
- Reconcilers applying manifests with privileges beyond tenant scope.
- Replaced plugins, tampered dependencies, or artifacts of unknown provenance.

### 1.1. Distinguishing Bugs, Misuse, and Malicious Input

An expensive query is not necessarily malicious; it may be a legitimate workload requiring a quota. A buggy extension may access the wrong data without malicious intent. Policies must address all three: semantic validation, resource limits, and privilege isolation.

### 1.2. Mapping Trust Boundaries

Trace the path from author/source through parser, validator, planner, scheduler, executor, extension runtime, and sink. Document where data is trusted, where identity is established, where permissions are checked, and where side effects occur. Never consider a parsed AST safe merely because its syntax is valid.

## 2. Operators and Functions Are Capabilities

An engine may provide hundreds of operators and functions, yet each workload needs only a subset. Treat the ability to invoke an operator/function as a capability granted per principal, tenant, environment, or execution profile.

Example capability groups:

| Group | Examples | Risks to Manage |
|---|---|---|
| Pure scalar | `lower`, `abs`, `round` | CPU, input size, overflow |
| Collection | `flatten`, `sort`, `distinct` | Memory and cardinality |
| Relational | `join`, `aggregate`, `window` | Data access and cost |
| File/IO | `readFile`, `writeFile` | Filesystem boundary |
| Network | `httpGet`, `publishMessage` | SSRF, data exfiltration, side effects |
| Reflection/dynamic | `invokeByName`, `loadClass` | Type/policy bypass, arbitrary code |
| Process/system | `exec`, environment access | Host compromise |
| Admin/control plane | `createRole`, `deploy`, `deleteResource` | Privilege escalation |

A reporting query profile might allow scalar, relational read, and aggregate operators; it does not need file writes, arbitrary network egress, or process execution.

```mermaid
flowchart LR
    A[Untrusted specification] --> B[Parse and validate AST]
    B --> C[Capability and type policy]
    C --> D[Plan with effect metadata]
    D --> E[Runtime identity and authorization]
    E --> F[Budgeted isolated executor]
    F --> G[Authorized data and effect boundaries]
    C --> H[Reject]
    E --> H
```

## 3. Policy Allowlists Instead of Blacklists Alone

Blacklists reject only known names. When an engine adds a new function, that function can accidentally become open to every caller. An allowlist explicitly states the permitted capability set and denies everything else by default.

A simple policy:

```yaml
executionProfile: reporting-readonly
operators:
  allow:
    - scan
    - filter
    - project
    - join
    - groupBy
    - aggregate
    - sort
    - limit
functions:
  allow:
    - text.lower
    - text.trim
    - math.abs
    - math.round
    - date.extractYear
effects:
  allow:
    - data.read
  deny:
    - filesystem.write
    - network.egress
    - process.spawn
    - secret.read
```

This is an illustrative configuration. Real policies must be parsed against a versioned schema, validate capability names, and bind to an authenticated principal.

### 3.1. Fail Closed

If a policy does not declare a function, the function does not exist, or the capability is unknown, the engine should reject execution. Never automatically open privileges when encountering an unfamiliar node or a policy read error.

### 3.2. Separate Allowlists by Workload

Do not use one global allowlist for every kind of execution. Reporting, ETL, user-defined workflows, and administrative controllers have different needs. Create per-workload profiles and grant only required capabilities.

### 3.3. Policies Need Versions and Owners

Record policy revisions, approvers, effective timestamps, and scope. Modifying an allowlist is a security change that requires review and auditing just like an access-permission change.

## 4. Validating Operators at Compile Time and Runtime

Compile-time validation checks the AST before the planner builds a plan. It can reject disallowed nodes, invalid types, or functions absent from the registry.

Runtime enforcement re-checks permissions in the actual execution context. This matters because:

- User/tenant context may differ from compile time.
- Credentials may have expired or been revoked.
- Policies may have changed between plan creation and execution.
- Plan caches may be shared across different principals.
- A function may invoke additional capabilities internally.

Never treat compile-time authorization as a substitute for runtime authorization. A plan compiled by an administrator must not automatically be executed by any user with administrator privileges.

### 4.1. Binding Principal to Execution Context

The execution context must hold the authenticated identity, tenant, roles, policy revision, and correlation ID. Never take the principal from a self-declared field sent by the query author and trust it. Identity must originate from a trusted authentication boundary.

### 4.2. Checking Before Every Effect Boundary

When a function is about to read a file, make a network call, access a table, or write data, permissions must be checked at that boundary. A single AST check at the start of the pipeline is insufficient if extension functions can invoke other capabilities.

## 5. Function Registry with Security Metadata

A function registry should store more than names and implementations. Each function needs metadata describing types, effects, costs, and permission requirements.

```java
enum Effect {
    PURE,
    DATA_READ,
    DATA_WRITE,
    NETWORK,
    FILESYSTEM,
    PROCESS,
    ADMIN
}

record FunctionDescriptor(
    String name,
    int version,
    Effect effect,
    String requiredCapability,
    boolean deterministic,
    long maxInputItems
) {}
```

This metadata lets the validator reject functions with disallowed effects, helps the planner avoid invalid rewrites, and allows audits to record capabilities used.

### 5.1. Do Not Infer Purity from Function Names

Names like `lookup`, `resolve`, or `calculate` do not prove a function is pure. A function might query a database or write an audit record even if its name sounds mathematical. Metadata must be declared by the extension owner and verified in reviews/tests.

### 5.2. Effect Propagation Across the Call Graph

If function A calls function B which has a `NETWORK` effect, A must also be treated as having a network effect. Compute effect closure across the dependency graph so wrapper functions cannot hide underlying capabilities.

### 5.3. Function Versioning

Function names and versions should be recorded in the AST/plan. When an implementation changes semantics, old plans should not silently invoke the new implementation if reproducibility is required. Pin function versions or require recompilation.

## 6. Extension Functions, UDFs, and Plugins Are Privileged Code

UDFs/plugins may run in the same process as the engine or in a separate process. If running in-process, an extension can inherit the host's filesystem, environment, network, and memory access. A small Java interface does not create a sandbox by itself.

Before installing an extension, know:

- Who is the publisher and owner?
- How is the artifact signed and verified?
- Have the source/dependencies been reviewed and scanned?
- Which capabilities does the function require?
- Are CPU, memory, thread, and time limits enforced?
- Can the extension be revoked or disabled during an incident?
- Can the extension access classloaders, reflection, or native code?
- Are invocations and running versions audited?

### 6.1. Isolate Extensions from the Core Engine

Extensions should not modify global policies, registries, or the running classpath. Use versioned API/plugin contracts, immutable descriptors, and explicit lifecycles. Incompatible plugins must be rejected at load time.

### 6.2. Do Not Trust a Plugin Merely Because It Is Signed

Signatures verify origin and artifact integrity, not code safety. Reviews, dependency scans, permission declarations, tests, and isolation remain necessary.

### 6.3. Extension Dependencies and Supply Chain

Pin dependencies, record checksums, verify provenance, avoid dynamically downloading dependencies during execution, and monitor CVEs. A trusted plugin can pull in a compromised dependency.

## 7. Sandboxing and Process Isolation

Sandboxing restricts what an extension can do. The level of protection depends on technology and configuration.

Layers that can be combined:

- Dedicated process/container running as an unprivileged user.
- Read-only filesystem and mount allowlist.
- Deny-by-default network egress.
- CPU/memory/process/thread quotas.
- Syscall policies and capability dropping on supported platforms.
- Dedicated runtime with restricted classes/modules/APIs.
- Narrow RPC interface instead of sharing internal objects.
- Timeouts and killing/restarting workers that exceed budgets.

Do not rely on Java's `SecurityManager` as a modern sandboxing solution. It was deprecated for removal in JDK 17 and permanently disabled in JDK 24; select process/container/runtime isolation suited to your platform.

### 7.1. Limitations of In-Process Sandboxes

Separate classloaders or API wrappers help isolate dependencies and reduce accidental access, but they are not strong enough security boundaries against malicious code running in the same process. For untrusted extensions, prefer process isolation.

### 7.2. Worker Processes and RPC

Running plugins in separate workers bounds OS privileges and allows independent restarts. The RPC contract must constrain payload sizes, methods, timeouts, concurrency, and identity; never send credentials or full execution contexts if the worker does not need them.

### 7.3. Containers Are Not Automatic Complete Sandboxes

Containers still share the host kernel. Require non-root users, namespaces/cgroups, seccomp or equivalent policies, read-only filesystems, dropped capabilities, network policies, and runtime patching. Never mount the Docker socket or broad host paths into extension workers.

## 8. Resource Limits: CPU, Memory, and Time

Valid specifications can still exhaust resources. Every execution should have an explicit budget:

| Resource | Example Limit | Goal |
|---|---|---|
| Wall-clock time | Per-request deadline | Prevent executions from hanging forever |
| CPU time | Quota or instruction budget | Guard against heavy computation |
| Memory | Heap/off-heap limit | Prevent unbounded allocation |
| Rows/items | Max output/intermediate rows | Prevent cardinality explosions |
| Recursion/depth | Max AST depth/call depth | Prevent stack overflow and deep nesting |
| Concurrency | Max task/worker count | Protect schedulers and thread pools |
| Network | Egress allowlist, byte/rate limit | Prevent exfiltration and excessive load |
| I/O | Max bytes/file handles/connections | Protect external systems |

Budgets must be checked at runtime. Validating a `limit` number in the AST alone is insufficient if an extension function allocates memory or spawns threads on its own.

### 8.1. Deadline Propagation

Propagate remaining deadlines across operators and remote calls. When the deadline expires, cancel child tasks, close resources, and avoid endless retries. A client timeout does not guarantee the server/worker stops unless cancellation is propagated.

### 8.2. Cooperative Cancellation and Forced Termination

Trusted code can poll cancellation tokens. Untrusted or hung code needs separate worker processes so it can be terminated. Never attempt to kill arbitrary threads in the same JVM using unsafe mechanisms.

### 8.3. Budgets Must Be Shared Across Nodes

If each node has a 5-second budget but a query has 100 nodes, total time can far exceed the request limit. Use an execution-wide budget and allocate remaining slices by policy; track cumulative consumption.

## 9. Limiting AST and DSL Complexity

Parsers/validators must reject overloading structures before execution:

- Overly deep ASTs or excessive node counts.
- Deeply nested function calls.
- Regexes prone to catastrophic backtracking.
- Overly broad patterns or globs.
- Recursive rules without termination bounds.
- Unconstrained joins over large datasets.
- Accidental Cartesian products.
- Constraint models with too many variables/constraints.
- Disallowed dynamic dispatch or reflection.

Set limits on node count, depth, literal size, function argument count, regex complexity, recursion depth, and compile time. These limits must be evaluated on the representation after macro/template expansion to prevent bypass via expansion.

### 9.1. Validate Before Optimization and After Rewrites

The validator must inspect the source AST and the post-rewrite plan. The optimizer must not introduce operators outside the allowlist or drop security predicates. Every rewrite must preserve policy annotations and effect metadata.

### 9.2. Do Not Use Cost Estimates as the Sole Security Boundary

Cardinality estimates can be inaccurate due to stale statistics or data skew. Cost models guide plan selection, yet runtime quotas are still required to cap actual rows, memory, time, and I/O.

## 10. Data Access Permissions: Executor Identity and Data Policies

Executors often access databases, object stores, message brokers, or APIs on behalf of callers. Decide which identity they run under:

- **User passthrough:** use the caller's identity to check permissions at the source.
- **Workload identity:** use the service/job's identity with restricted privileges.
- **Delegated identity:** delegation tokens with specific audience, scope, and TTL.

Never use a shared admin credential for all queries. When using a service identity, the engine must enforce tenant/row/column policies so callers cannot read unauthorized data.

### 10.1. Row-Level and Column-Level Security

Policies can restrict rows by tenant or user and hide sensitive columns. Security predicates should be enforced at a trusted source or enforcement-capable backend, rather than relying solely on filters written by query authors.

### 10.2. Never Let Query Authors Choose Tenant Identity

A tenant ID inside a query can act as a business filter, yet tenant authorization must come from the authenticated context. If a caller alters `tenantId` in the DSL, the executor must still enforce the authenticated tenant scope.

### 10.3. Check Permissions After Plan Cache Lookup

A plan cache may be shared across multiple principals. The cache stores only plan structure; access permissions must be checked for the current principal at execution time. Never cache authorization decisions tied to another user unless cache keys/policies reflect identity and policy revisions.

## 11. Operator Permissions by Data Classification

An operator may be valid on public data yet invalid on restricted data. For instance, `export`, `join`, `groupBy`, or `debugSample` can leak information when applied to sensitive columns.

Data catalogs/schemas should attach classifications to tables, columns, and derived values. Planners/validators can use label propagation to determine whether outputs contain sensitive data.

### 11.1. Taint Propagation

If an expression combines a `Sensitive` column with a public value, the output may remain sensitive. Do not automatically downgrade classification merely because an expression hashes or concatenates values; require an explicit policy defining which transformations may declassify data.

### 11.2. Controlled Declassification

An aggregate might be safe to publish if group sizes are sufficiently large and policy permits it. Declassification requires explicit rules, thresholds, and audits; never allow UDFs to self-label output as public.

### 11.3. Export Boundary

Writing data to files, object stores, or APIs is a distinct capability. Check destination, data classification, tenant ownership, and encryption before writing.

## 12. SQL Engines: Database Permissions Remain the Final Enforcement Layer

Query validators in the application do not replace database permissions. Apply **least privilege**: create dedicated database roles for workloads and grant only exact required permissions.

PostgreSQL illustration of a read-only role:

```sql
CREATE ROLE reporting_reader LOGIN;
GRANT CONNECT ON DATABASE analytics TO reporting_reader;
GRANT USAGE ON SCHEMA reporting TO reporting_reader;
GRANT SELECT ON TABLE reporting.orders TO reporting_reader;
REVOKE CREATE ON SCHEMA reporting FROM reporting_reader;
```

Role/schema/table names are illustrative. Verify permissions inherited via role membership, default privileges, view/function security modes, and permissions in other schemas. Never grant `SUPERUSER` or DDL rights to ordinary query executors.

### 12.1. Prepared Statements Do Not Replace Authorization

Parameter binding mitigates SQL injection, but it does not restrict which tables/columns a user can read. Combine allowlisted schemas/identifiers, database grants, row-level security, and query policies.

```java
String sql = "SELECT order_id, total FROM reporting.orders WHERE tenant_id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, authenticatedTenantId);
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            consume(rows.getLong("order_id"), rows.getBigDecimal("total"));
        }
    }
}
```

`authenticatedTenantId` must come from an authenticated identity context, not a free-form DSL field. Database roles and row-level policies must still constrain tenants at the data source; bind parameters handle only safe value passing into SQL.

### 12.2. Functions and Stored Procedures

Stored functions may execute with owner privileges depending on security mode. A `SELECT`-only query can still invoke a function with side effects or elevated privileges. The registry must classify functions; database roles must restrict `EXECUTE` rights on unnecessary routines.

### 12.3. Query Timeouts and Resource Groups

Set statement timeouts, memory/workload groups, connection pool limits, and read-replica policies. Cancel statements when callers disconnect or cancel if supported by the driver/backend, then verify the server stopped work.

## 13. Java Stream and Function Purity

Java Stream pipelines can invoke application-supplied lambdas. Lambdas can read files, mutate state, make network calls, or access global singletons. Using the Stream API does not automatically make lambdas pure functions.

In user-facing DSLs, avoid accepting arbitrary Java lambdas or `Class` names from input. Instead, map allowlisted function names to registered implementations carrying effect metadata.

### 13.1. Pure Functions Are Easier to Optimize and Control

Pure functions yield the same output for the same input without reading/writing external state. Engines can cache or reorder them according to contract. Effectful functions must preserve sequencing and permissions; never rewrite them as though they were pure.

### 13.2. Parallel Streams and Shared Mutable State

Never allow user expressions to write to shared collections or global state inside parallel pipelines. Use properly designed collectors or run inside worker isolation. Limit common pool usage if multi-tenant workloads could cause starvation.

### 13.3. Reflection and Class Loading

Disallow arbitrary `Class.forName`, reflection, or native methods from DSLs. When extensions are needed, load only registry-approved artifacts and run them with dedicated isolation/capabilities.

## 14. Logic/Rule Engines: Bounding Recursion and Rule Firing

Rule engines can assert new facts that trigger further rules. Uncontrolled rule sets can create cycles, fact explosions, or infinite firing loops.

Policies should limit:

- Number of rule firings per execution.
- Fact count and fact store size.
- Recursion/agenda depth or cycle detection.
- Time and memory.
- Rule actions with side effects.
- Read/write permissions across fact namespaces.
- Permissions to call external functions.

### 14.1. Separate Rule Evaluation from Effectful Actions

Compute pure facts/decisions first; execute actions only at a boundary enforcing authorization, idempotency, and auditing. Retrying rule evaluation must not resend payments or notifications unintentionally.

### 14.2. Conflict Resolution Is Not a Security Policy

Priority or salience decides which rule runs first, not whether the rule is authorized to run. Every action still requires independent authorization.

## 15. Constraint Solvers: Bounding Search and Solver Access

Solvers can consume large amounts of CPU/memory even on valid models. Limit:

- Variable count, domain sizes, and constraint count.
- Search nodes/branches and propagation iterations.
- Wall-clock/CPU deadlines.
- Memory and native memory if the solver uses native libraries.
- Number of returned solutions and output size.
- Access to models/data sources and external callbacks.

### 15.1. Timeouts Must Have a Distinct Status

Never turn a timeout into `UNSAT`. Return statuses such as `UNKNOWN`, `TIME_LIMIT`, or the solver's corresponding status. Callers must know whether feasibility/infeasibility remains unproven.

### 15.2. Solver Callbacks Are Also Extensions

Heuristics, objective callbacks, or constraint callbacks may run inside tight search loops repeatedly. They must be pure, cheap, and bounded. Never perform network calls or write data from callbacks unless the solver provides an explicit effect contract.

## 16. Desired-State Controllers: Restricting Control-Plane Write Privileges

Controllers can create, modify, or delete resources. A declarative manifest must not grant privileges to itself. The API server or policy engine must authenticate workload identities and authorize each resource/action.

Controls:

- Namespace/resource/verb-scoped RBAC.
- Admission policies checking fields, image sources, privileges, and network policies.
- Allowlist of API groups/kinds the controller may manage.
- Separate controller identities by function.
- Caps on resource counts, replicas, and quotas.
- Allow only images/artifacts from trusted registries.
- Audit changes and maintain clear owner references.

### 16.1. Desired State Is Not Execution Permission

A manifest requesting `privileged: true` or host path mounts does not mean the controller should accept it. Admission policies must evaluate requests against security baselines and caller permissions.

### 16.2. Reconciliation Loops and API Rate Limits

A buggy controller can update resources in a tight loop. Limit retries, apply exponential backoff, cap queue depth, limit API QPS/burst, and bound concurrent reconciles. Detect non-converging loops or repeated no-op updates.

### 16.3. Finalizers and Deletion Permissions

Finalizers can hold resources in a terminating state; controllers need scoped permissions and timeouts for cleanup. Never grant deletion rights wider than the resource owner's scope. Audit deletions and orphan behavior alike.

## 17. Network Egress and SSRF via Extension Functions

Functions like `httpGet(url)` or connectors can be abused to reach metadata endpoints, control planes, or internal services if callers control the URL.

Controls should include:

- Egress allowlist by hostname/service identity.
- Blocking loopback, link-local, and private control-plane ranges unless needed.
- Resolving DNS and validating destination IPs after redirects/re-resolution.
- Bounding redirects, response sizes, timeouts, and concurrency.
- Never forwarding ambient credentials or caller headers.
- TLS verification and hostname validation.
- Policy-enforcing and audited proxies/egress gateways.

Checking only the URL string prior to DNS resolution can be bypassed via DNS rebinding or redirects. Enforce policies at the network boundary, not solely in the parser.

## 18. Filesystem, Process, and Environment Capabilities

If an extension needs file access, grant a specific directory and separate read/write rights. Prevent arbitrary paths from traversing `../`, symlinks, or out-of-scope mounts. Resolve canonical paths and enforce checks at the filesystem boundary to prevent time-of-check/time-of-use races.

Do not expose process spawning or shell execution to user-defined DSLs without an approved use case. Where required, use a dedicated job runner with command allowlists, structured argument models, unprivileged users, timeouts, and output limits. Never concatenate input into shell strings.

Environment variables can hold credentials or runtime metadata. Extensions should receive only an allowlist of necessary environment variables, never inheriting the entire host environment.

## 19. Secrets and Credential Delegation in Executors

Executors must never place secrets into ASTs, plans, or visible function arguments. Connectors obtain credentials via workload identity at the exact boundary of use. Functions receive only authorized handles or clients, never shared root credentials.

If an extension requires delegated credentials, tokens must have:

- Exact target dependency audience.
- Minimal scope.
- Short TTL.
- Tenant/workload binding.
- No logging or serialization into plans.
- Revocability and auditing.

Never pass ambient authority: a function should not be able to read any secret simply because the host process holds that privilege.

## 20. Multi-Tenant Isolation and Fairness

In shared engines, one tenant must not consume all resources or read another tenant's data.

Required layers:

- Tenant identity derived from authenticated context.
- Data partitioning and row/column policies.
- Per-tenant CPU/memory/concurrency quotas.
- Queue fairness and admission control.
- Cache namespaces/authorization boundaries.
- Per-tenant auditing and rate limits.
- Output and export destination restrictions.

### 20.1. Fair Scheduling

One tenant submitting many large queries must not starve all workers. Use per-tenant queues, weighted fair scheduling, or concurrency caps. Quotas must account for both running and queued jobs.

### 20.2. Cache Isolation

Cache keys must include dimensions affecting permissions and semantics such as tenant, principal scope, and schema/policy revisions. Never share cached results across tenants simply because query text matches.

### 20.3. Noisy Neighbors and Quota Exhaustion

Track quota rejections, queue wait times, resource consumption, and skew. Overly generous quotas let one tenant impact others; overly tight quotas break legitimate workloads. Review quotas against SLOs and actual usage.

## 21. Auditing and Observability of Capabilities

Audit events should record:

- Principal, tenant, and execution ID.
- Specification/plan revision.
- Operator/function name and version.
- Requested capability and allow/deny decision.
- Resource alias or data object accessed.
- Consumed budget and quota rejections.
- Extension artifact digest/signature identity.
- Error code, duration, and outcome.

Never write secrets or sensitive raw payloads to audits. Use stable identifiers and classified metadata.

### 21.1. Distinguishing Denied, Failed, and Exhausted

`ACCESS_DENIED` differs from `FUNCTION_NOT_FOUND`, `BUDGET_EXCEEDED`, and `DEPENDENCY_UNAVAILABLE`. Clear error codes aid operations without revealing overly detailed internal policies to unauthorized callers.

### 21.2. Tracking Capability Drift

When policies or extension registries change, record revisions and observe which executions are denied under the new capabilities. Never relax policies automatically to make old queries pass; require owner approval for permission changes.

## 22. Security Testing for Operators and Extensions

Tests must verify both allowed and denied paths.

| Scenario | Expected Outcome |
|---|---|
| Function in allowlist | Executes successfully within budget |
| Unknown function | Rejected prior to execution |
| Known function without grant | `ACCESS_DENIED` |
| AST contains unfamiliar node | Fail closed |
| Extension requests capabilities above manifest | Not loaded or not executed |
| Invalid plugin signature/checksum | Artifact rejected |
| Plugin accesses filesystem outside mount | Blocked by OS/sandbox |
| Plugin makes network calls outside allowlist | Blocked by egress policy |
| Overly deep AST / too many nodes | Rejected by validator |
| Execution exceeds CPU/time/memory budget | Cancelled/terminated per policy |
| Query accesses another tenant | Rejected by data policy |
| Plan cache accessed by different principal | Authorization re-checked |
| Function timeout | Worker stopped, resources cleaned up |
| Unbounded rule recursion | Blocked by execution budget/cycle guard |
| Solver search exceeds deadline | Returns timeout/unknown, not UNSAT |
| Controller requests admin privileges | Rejected by admission/RBAC |
| Retry after partial failure | Side effects deduplicated or explicitly recorded |

### 22.1. Negative Authorization Tests

Do not test only authorized users. Create principals missing individual capabilities and verify every entry point rejects them, including via cached plans, nested functions, or extension wrappers.

### 22.2. Fuzzing Parsers and AST Validators

Generate deep ASTs, repeated nodes, unknown identifiers, type mismatches, huge literals, and nested functions. Goals: no process crashes, no policy bypasses, and no out-of-budget resource usage.

### 22.3. Testing Real Isolation

Run extensions inside the actual sandbox/container profile and attempt out-of-scope file/network/process access using a controlled test harness. Unit testing policy objects does not prove OS boundaries work.

### 22.4. Testing Quotas Under Concurrency

Send concurrent executions across multiple tenants. Verify total CPU/memory/concurrency stay bounded, quota-exceeding tenants do not stall the scheduler, and other tenants continue making progress.

## 23. Incident Response When an Extension or Executor Escalates Privileges

When discovering an extension invoked an unauthorized capability or an executor accessed out-of-scope data:

1. Disable/revoke the relevant extension or execution profile.
2. Stop running executions and isolate workers if needed.
3. Revoke delegated credentials/tokens that may have been exposed or abused.
4. Identify execution IDs, tenants, function versions, and accessed resources.
5. Inspect audits, network egress, database access, and artifacts.
6. Assess read/modified/exported data and committed side effects.
7. Restore state via backups or business compensation workflows.
8. Patch policies/extensions, add regression tests, and perform a controlled rollout.
9. Document the incident per organizational procedures.

Do not merely remove a plugin from the registry if worker processes are still executing code or holding credentials. Terminate/rotate/revoke according to the real runtime lifecycle.

## 24. Common Anti-Patterns

- Allowing every function because the engine runs in an internal backend.
- Using blacklists and forgetting new functions added in later versions.
- Assuming parse/compile success means the caller is authorized.
- Caching authorization inside plans shared across principals.
- Running untrusted plugins in-process with host privileges.
- Treating plugin signatures as proof of safe code.
- Letting UDFs use arbitrary reflection, class loading, or native code.
- Relying solely on estimated cost without runtime budgets.
- Using one admin database credential for every query.
- Letting queries self-declare tenant IDs and trusting them for authorization.
- Filtering tenants only in the application layer, skipping source policies.
- Letting network functions take arbitrary URLs without egress controls.
- Using client timeouts without cancelling workers/remote calls.
- Letting rules/solvers run unbounded iterations/searches.
- Letting controllers apply arbitrary resource kinds and verbs.
- Logging raw extension inputs, function arguments, or exception payloads.

## 25. Execution Engine Privilege Design Checklist

1. Which principal does the specification come from, and where are the trust boundaries?
2. Are operators/functions allowlisted per execution profile?
3. Does the function registry carry types, versions, effects, costs, and capability metadata?
4. Are effects propagated across call graphs and wrappers?
5. Are ASTs validated both before and after optimizer rewrites?
6. Is authorization re-checked for the principal at runtime?
7. Do plan caches isolate tenant/policy revisions and avoid caching out-of-scope permissions?
8. Do extension artifacts have provenance, signatures, dependency reviews, and revocation paths?
9. Do untrusted extensions have sufficiently strong process/container isolation?
10. Are filesystem, network, process, and environment access deny-by-default?
11. Do CPU, memory, rows, recursion, concurrency, I/O, and wall-clock time have budgets?
12. Are budgets shared execution-wide and enforced at runtime?
13. Do database roles have least privilege, with RLS/CLS enforced at the source?
14. Is tenant identity derived from authenticated context?
15. Is data classification propagated across operators and export boundaries?
16. Do rule engines and solvers bound iterations/searches and return distinct timeout statuses?
17. Do desired-state controllers have scoped RBAC, admission policies, and quotas?
18. Do audits log principal, capability, extension version, and resource without secrets?
19. Do tests cover deny paths, nested functions, cached plans, concurrency, and real sandboxes?
20. Is there a procedure to revoke extensions, stop executions, rotate credentials, and investigate side effects?

Restricting operators, extension functions, and executor access rights is central to security in declarative programming. Specifications express intent; the engine must decide which intents are permitted in a given execution context. Capability allowlists, function metadata, runtime authorization, sandboxes, and execution budgets form defense in depth. Data permissions must be enforced at the source, tenant identity must come from authenticated context, and untrusted extensions need process- or platform-level isolation. Combining auditing, negative testing, quota testing, and revocation workflows lets an engine execute valid specifications while preventing privilege escalation and resource exhaustion.
