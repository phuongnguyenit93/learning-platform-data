# DSL Runtime Isolation

A DSL (*Domain-Specific Language*) can allow users to describe rules, queries, workflows, automation tasks, or configurations. When the system executes these descriptions, programs may need to read data, call functions, write files, or communicate with services. If every DSL runs directly inside the main process with all permissions of the application, a buggy or malicious rule could affect data and resources beyond its intended scope.

**Runtime isolation** is the practice of restricting the resources, permissions, and blast radius of a DSL execution. The goal is to ensure each program uses only granted capabilities, cannot arbitrarily interfere with the host or other sessions, and allows the system to manage failures and resources cleanly.

For example, a workflow platform lets customers write:

```text
workflow "monthly-report" {
    read dataset "sales"
    filter where region == "north"
    write report "monthly-sales"
}
```

This workflow may need to read one dataset and produce a report. It does not need permission to read arbitrary files on the server, access another customer's database, or connect to arbitrary network addresses. Runtime isolation confines the workflow to its granted datasets, operations, and resources.

Isolation is not merely running inside a container or spawning a separate process. It is a multi-layered design spanning identity, permissions, filesystem, network, resources, lifecycle, and monitoring.

## 1. Why Is Runtime Isolation Needed?

A DSL may be written by internal engineering teams, end users, partners, or automated generation services. Input trustworthiness varies. Even when authors act in good faith, rules can contain infinite loops, oversized queries, or out-of-scope operations.

Isolation helps:

- **Protect data:** workflows read only data belonging to their workspace or tenant.
- **Protect the host:** DSLs cannot arbitrarily read system files, overwrite libraries, or access administrative sockets.
- **Contain failure blast radius:** a hung or crashed worker does not bring down the whole application.
- **Prevent resource abuse:** quotas limit CPU, memory, duration, task counts, and output sizes.
- **Control external access:** rules call only authorized services and destinations.
- **Support multi-tenancy:** one tenant cannot starve resources or read another tenant's data.

## 2. Trust Boundaries and Threat Models

Before selecting sandboxing technologies, determine who can supply DSL code, which assets need protection, and which harms must be prevented.

Design questions:

- Are DSL authors trusted employees or external users?
- Does the DSL permit calling extension functions or plugins?
- Can programs read files, access the network, or query databases?
- Can one run affect another session?
- Does the runtime share a process or OS user account with the main application?
- Do inputs and outputs contain secrets or personal data?
- When a program hangs, who can cancel it and reclaim resources?
- Do we need defense against code actively attempting to escape the sandbox?

A **trust boundary** is a boundary across which data or actions pass from one trust zone to another. User-supplied DSL is untrusted data until parsed and authorized appropriately. Successful parsing does not make a program trustworthy.

A **threat model** describes assets to protect, potential threat actors, attack paths, and mitigations. No single isolation level fits every DSL: a simple internal configuration tool may need a lightweight sandbox, whereas a platform running arbitrary customer rules requires stronger boundaries.

## 3. Isolation Layers

Runtime isolation typically combines multiple layers:

| Layer | Control Scope | Example |
|---|---|---|
| Language/runtime | Expressible DSL capabilities | Expose only registered functions |
| Process | Process memory and lifecycle | Dedicated worker process |
| OS security | Process privileges | Dedicated OS user, syscall policy |
| Filesystem | Readable/writable paths | Isolated workspace, read-only root |
| Network | Permitted connections | Call APIs only through a gateway |
| Resource | CPU, memory, time, I/O | Quotas and timeouts |
| Container/VM | Environment boundary | Container or microVM |
| Application/tenant | Business identity and data | Tenant-scoped credentials |

A container can restrict filesystem and processes yet cannot by itself decide which database tables a DSL is authorized to read. Business authorization must still be enforced at the application layer.

## 4. Restricting Capabilities Directly in the DSL Runtime

The first isolation layer is language and runtime API design. If a DSL does not need arbitrary code execution, those capabilities should not be provided.

A runtime can expose only:

```text
readDataset(name)
writeReport(name, rows)
sendNotification(channel, message)
currentUser()
```

Each function checks identity and permissions within the current context. The DSL never directly receives operating system objects such as `File`, `Process`, `Socket`, or `ClassLoader`.

### Allowlist vs. Denylist

- **Allowlist:** only explicitly listed operations are permitted.
- **Denylist:** allowed by default, blocking specific prohibited operations.

For DSLs accepting untrusted input, allowlists are much easier to govern. A new API gains access only when explicitly added to the runtime contract. Denylists easily miss new capabilities or unexpected bypass paths.

### Capability-Based Design

A **capability** is a specific right represented by an object or handle that a program must possess to perform an operation.

```text
dataset = capabilities.openDataset("sales", mode = READ_ONLY)
rows = dataset.query(...)
```

The DSL does not receive broad database access. It receives only a capability for a specific dataset with specific operations. Capabilities should be narrowly scoped, time-bounded, and incapable of self-escalation.

## 5. Process Isolation

One deployment model runs each task or group of tasks in a separate worker process. The main application sends inputs via IPC or a structured protocol. The worker parses and executes the DSL, then returns the result.

```mermaid
flowchart TD
    A["Main application"] --> B["Authenticate and authorize"]
    B --> C["Create execution context"]
    C --> D["Worker process"]
    D --> E["DSL runtime"]
    E --> F["Result / diagnostics"]
    F --> A
    D --> G["Timeout or crash"]
    G --> H["Terminate worker"]
```

Advantages:

- Native bugs or crashes in a worker normally do not crash the main process.
- Execution time can be capped and the process killed cleanly.
- The OS reclaims worker memory upon process termination.
- Workers can run under a dedicated user or privilege set.
- Worker pools can amortize startup costs.

A separate process is not automatically a secure sandbox. If the worker runs as the same OS user as the main application, it may still read many of the same files or access the same resources. Combine process isolation with a dedicated OS user, filesystem policies, network policies, and resource limits. IPC protocols must also validate and size-limit messages.

## 6. Container Isolation

Containers package an application with its dependencies and provide an execution environment with isolated namespaces, control groups, and filesystem views per platform mechanisms.

Containers can restrict visible processes, network namespaces, mounts, CPU, memory, process counts, user/group IDs, OS capabilities, and allowed syscalls.

Containers usually share the host kernel. Misconfiguration or kernel/runtime vulnerabilities can weaken isolation. Key practices:

- Run as a non-root user whenever possible.
- Do not enable privileged mode without a specialized need.
- Do not mount sensitive host directories.
- Do not expose container management sockets inside workers.
- Use a read-only root filesystem where appropriate.
- Grant only necessary OS capabilities.
- Apply seccomp or equivalent syscall policies.
- Set CPU, memory, PID, and I/O limits.
- Use default-deny or egress-restricted network policies.
- Use minimal images with verified provenance and pinned versions.

Containers should be treated as part of the security boundary, not merely a packaging format.

## 7. Virtual Machines and MicroVMs

VMs provide a separate guest kernel and operating system. A hypervisor manages CPU, memory, and virtual device partitioning. A **microVM** is a stripped-down virtual machine optimized for fast boot and short-lived or per-session workloads.

| Mechanism | Primary Boundary | Relative Cost | Best Fit |
|---|---|---|---|
| Runtime sandbox | API and language semantics | Low | Capability-restricted DSLs |
| Process | Memory space and process lifecycle | Low to moderate | Separated workers |
| Container | Namespaces, cgroups, filesystem, policies | Moderate | Workers sharing a kernel |
| VM/microVM | Guest kernel and hypervisor | Higher | Untrusted code requiring strong boundaries |

VMs still require proper permission, network, and resource configuration. A guest able to reach a metadata service or broad credentials still poses risk. Stronger boundaries do not replace least-privilege design.

If a DSL expresses only pure expressions, an operation-restricted interpreter may suffice. If the DSL allows plugins or native extensions, processes/containers/VMs may be necessary. When executing untrusted customer-supplied code, evaluate sandbox escape risks and platform vulnerabilities.

## 8. WebAssembly and Runtime-Level Sandboxing

WebAssembly (Wasm) offers a module execution model with linear memory and explicitly declared imports/host functions. Modules access only the capabilities the host provides via imports.

For example, the host provides only:

```text
imports:
  read_record(record_id)
  emit_result(value)
  log_message(message)
```

If a module does not import filesystem or network functions, it cannot invoke those capabilities directly through the defined host interface.

Advantages of Wasm include a clean module and import/export model, configurable memory and fuel/instruction limits where supported by the runtime, embeddable runtimes across host applications, and portability for plugins.

Wasm does not automatically make host functions safe. If the host exposes overly broad file or network functions, the module can abuse those privileges. The host must still enforce tenant, resource, and operation checks on every call.

## 9. Filesystem Isolation

A DSL may need to read configuration files, templates, or uploaded data. It must be defined precisely which directories are accessible and which operations are allowed.

### Dedicated Workspaces

Each execution can receive its own working directory:

```text
/workspaces/
    execution-1001/
        input/
        temp/
        output/
    execution-1002/
        input/
        temp/
        output/
```

The worker sees only its assigned workspace. `input/` can be read-only, `output/` writes to a dedicated area, and system directories remain unmounted unless required.

### Path Traversal

Do not validate paths merely by checking whether a string starts with the workspace path prefix. Paths containing `..`, symbolic links, or normalization discrepancies can escape permitted directories.

Canonicalize and resolve paths using OS-safe mechanisms, check permissions after resolution, and avoid TOCTOU race conditions between check time and file-open time. When possible, use APIs that open files relative to an already-acquired directory handle.

### Read-Only and Writable Mounts

- Inputs containing DSL code and data can be mounted read-only.
- Outputs can be mounted separately with quotas.
- Temporary directories must be cleaned up upon completion.
- The root filesystem can be read-only.
- Do not share temporary directories across tenants.

Workers should never write directly into host source or operational configuration directories.

## 10. Network Isolation

Network access significantly expands the attack surface: programs could exfiltrate data, scan internal networks, or call unintended endpoints.

### Default Deny and Egress Control

A secure policy typically starts by blocking undeclared connections. Permit only required destinations, protocols, and operations.

For example, instead of exposing raw sockets, the runtime grants capabilities:

```text
currency = services.currencyRates()
notify = services.sendNotification("ops-channel", message)
```

The host handles authentication, authorization, and service invocation. The DSL cannot pick arbitrary IP addresses.

Considerations:

- Allow only approved hostnames or services.
- Block access to metadata endpoints and management networks.
- Validate DNS resolution and resolved IP addresses.
- Block loopback, link-local, or private IP ranges unless required.
- Control redirects so requests cannot bounce to prohibited destinations.
- Cap request sizes, call counts, and timeouts.
- Route through a proxy or gateway for centralized policy enforcement and logging.

Checking a hostname once is insufficient if DNS can rebind or HTTP redirects occur. Policies must be enforced at the actual connection layer.

Workers usually do not need listening ports exposed to external networks. If callbacks are needed, use an authenticated broker or gateway rather than exposing workers directly.

## 11. Managing Credentials and Secrets

Never embed secrets directly in DSL code or pass all host application environment variables into workers.

Management principles:

- Issue distinct credentials per execution or tenant.
- Grant only necessary permissions with short lifetimes.
- Avoid putting secrets into source text, AST dumps, or error messages.
- Never log secrets.
- Revoke credentials when an execution finishes or is cancelled.
- Do not reuse administrative application tokens for workers.
- Access secrets through controlled brokers or host capabilities.

Rather than letting a DSL read an environment variable holding a database password, the runtime can supply a database capability scoped to specific schemas and operations. The worker never sees raw passwords.

If executions are long-running, credentials may expire or be revoked. The runtime must define behavior on token expiry, controlled refresh, and stopping executions if permissions become invalid. Avoid issuing long-lived credentials simply to skip token lifecycle handling.

## 12. Limiting CPU, Memory, and Time

A syntactically valid program can still consume unbounded resources.

```text
while true {
    total = total + 1
}
```

Common limits:

| Resource | Limiting Mechanism |
|---|---|
| Wall-clock time | Deadline or timeout |
| CPU time | CPU quota or execution budget |
| Memory | Heap limit or container memory limit |
| Process/thread count | PID/thread quota |
| Host function call count | Call budget |
| Output size | Output size limit |
| Temporary file size | Workspace quota |
| Network | Request count, bandwidth, timeout |
| Recursion depth | Recursion limit |

**Wall-clock timeout** measures elapsed real time from start to finish, including I/O wait. **CPU time** measures actual CPU consumption. A task may use little CPU while waiting indefinitely on the network, so both limits address different failure modes.

When a deadline expires, the runtime needs a way to stop the worker. If an interpreter runs in the same thread and never checks cancellation, cancellation signals have no effect. Design explicit cancellation points or run in a terminable process.

After cancellation, the system must release file handles, sockets, temporary data, and held quotas.

## 13. Limiting DSL Program Complexity

Beyond OS resources, the runtime can cap:

- AST node or instruction counts.
- Nesting and recursion depth.
- Loop or iteration counts.
- Database query counts.
- Processed record counts.
- Collection sizes.
- Emitted event or message counts.

A DSL can use **fuel** or an instruction budget: each operation consumes budget; when budget hits zero, execution stops.

```text
ExecutionContext {
    deadline: 10 seconds
    instructionBudget: 1000000
    maxOutputBytes: 2 MB
    maxQueryRows: 50000
}
```

Numbers above are illustrative. Real limits should reflect workloads, target latency, and infrastructure cost.

## 14. Multi-Tenancy and Data Isolation

In multi-tenant platforms, runtime isolation must tie directly to tenant identity.

An execution context should carry tenant identity, user or service account, capability list, and quotas. Every data read/write must verify permissions inside the data-owning service. Do not rely solely on table names or paths supplied by the DSL to determine access rights.

Example:

```text
ExecutionContext {
    tenantId: "tenant-42"
    executionId: "run-1001"
    principal: "user-18"
    capabilities: [
        ReadDataset("sales-west"),
        WriteReport("monthly-sales")
    ]
}
```

The runtime passes this context to host services. Services validate both capability and tenant before returning data or mutating state.

### Confused Deputy

A **confused deputy** occurs when a privileged component acts on behalf of a caller without checking whether the caller is authorized.

For example, a worker calls a host function holding administrative database credentials. If the host function checks only that it holds valid credentials without checking the execution's tenant, the worker can trick the service into reading out-of-scope data using host privileges.

Every host function must verify both principal and resource scope from the execution context.

## 15. Isolating State and Temporary Data

An execution can create variables, caches, temporary files, connections, or stateful objects. Distinguish ephemeral run state from durable state.

- **Ephemeral state:** runtime variables, temporary files, local caches, buffers, and intermediate results. When the execution ends, these resources must be freed.
- **Persistent state:** data persisting across runs, stored via APIs or storage services with authorization, transactions, and auditing.

When using worker pools, reset contexts, globals, caches, and handles before assigning a worker to the next execution. If complete reset cannot be guaranteed, terminate and replace the worker after every execution or after a controlled number of runs.

## 16. Deterministic Execution and Reproducibility

DSL outcomes can depend on runtime and library versions, timezones and locales, current time, random seeds, environment variables, dataset snapshots, network responses, concurrency order, and schema/policy versions.

If reproducibility is needed, the runtime should supply these inputs via the execution context rather than letting programs read arbitrary host state.

For example, instead of reading system time directly, the runtime can expose a clock:

```text
now = context.clock.currentTime()
```

In replay mode, the clock can be pinned. Randomness can accept a deterministic seed. External requests can be recorded or replaced with fixtures per policy.

Not every DSL requires absolute determinism. Yet knowing which factors are controlled helps explain why two runs produced different outcomes.

## 17. Runtime Architecture and Execution Lifecycle

A practical architecture can separate:

- **Control plane:** authenticates users, checks permissions, creates executions, selects workers, enforces policies, and tracks status.
- **Execution plane:** runs the parser/runtime inside an isolated environment and returns results.
- **Data/service plane:** provides capabilities to access data and business services.

```mermaid
flowchart TD
    A["Client submits DSL"] --> B["Control plane"]
    B --> C["Parse + validate + authorize"]
    C --> D["Create execution context"]
    D --> E["Scheduler"]
    E --> F["Isolated worker"]
    F --> G["DSL interpreter"]
    G --> H["Capability gateway"]
    H --> I["Data / business services"]
    G --> J["Output + diagnostics"]
    J --> B
    B --> K["Client"]
```

The gateway holds credentials and service access on the host side. The worker receives only outcomes of authorized operations.

A single run typically transitions through:

1. **Submitted:** receives DSL and metadata.
2. **Validated:** parsing, semantic checks, and authorization complete.
3. **Queued:** waiting for worker resources.
4. **Starting:** provisioning sandbox and injecting context.
5. **Running:** executing DSL.
6. **Completed/Failed/Cancelled/Timed out:** terminating with corresponding status.
7. **Cleanup:** revoking credentials, closing handles, deleting temporary data, and releasing quotas.

Cleanup must happen even on exceptions, timeouts, or worker crashes. Use `finally` blocks at the application layer alongside out-of-band reclamation in the scheduler/orchestrator to avoid orphaned resources.

## 18. Observing and Auditing Executions

Isolation also helps track what happened during a run. Recorded data can include:

- Execution ID and tenant ID.
- DSL and runtime versions.
- Start/end timestamps.
- CPU, memory, and output sizes.
- Capabilities exercised.
- Service call counts.
- Completion, failure, or cancellation status.
- Relevant diagnostics and source locations.

Avoid logging full source texts or sensitive data unnecessarily. Audit events should describe actions and identities per policy while protecting secret values.

An execution ID can propagate across worker, gateway, and services to correlate logs for a single run. DSLs can emit excessive log volume or untrusted text into logs; cap log size, rate, and retention, and escape untrusted data before display.

## 19. Error Handling and Recovery

An execution can fail due to DSL errors, service errors, quota exhaustion, or infrastructure failures. Distinguish categories to decide retries or error reporting.

| Error Kind | Example | Typically Appropriate Behavior |
|---|---|---|
| DSL error | Type mismatch, undefined field | Do not retry; return diagnostic |
| Policy violation | Ungranted capability | Reject operation and audit |
| Resource limit | Out of memory or deadline exceeded | Terminate execution |
| External transient error | Service temporarily unavailable | Bounded retry if operation is safe |
| Worker crash | Process exits abnormally | Mark failed, spawn fresh worker |
| Host failure | Node or scheduler error | Recover per orchestration state |

Never automatically retry every operation. If a DSL sent an email or created a transaction before the worker crashed prior to recording success, retrying can repeat the action. Host services need idempotency keys or transaction semantics for side-effecting operations.

## 20. Isolating Plugins and Host Functions

Plugins extend DSL capabilities while also expanding trust boundaries. A plugin can execute custom code, hold state, or call APIs.

Options include:

- Allow only reviewed and signed plugins.
- Run plugins in separate processes or sandboxes if code is untrusted.
- Grant capabilities per plugin.
- Cap duration, memory, and call counts.
- Version APIs and schemas.
- Control dependencies and plugin download sources.
- Never share global secrets across plugins.
- Revoke plugins or capabilities when risks emerge.

Host functions must also be treated as public runtime APIs. A convenient helper with overly broad privileges can invalidate underlying sandbox boundaries.

## 21. Selecting an Appropriate Isolation Level

| Scenario | Common Approach |
|---|---|
| Pure expressions, no I/O | Operation-restricted interpreter |
| Internal rules, controlled sources | Runtime capabilities + worker process |
| Plugins from multiple engineering teams | Separate processes/containers and restricted APIs |
| Customer-supplied DSL | Containers/VMs or Wasm combined with strict policies |
| Untrusted native extensions | Strong OS/VM boundaries, never inside host process |
| Workloads needing consistent environments | Immutable images/containers or VM templates |

These are reference guidelines. Final decisions must rest on the threat model, deployment platform, and required assurance levels.

### Defense in Depth

A secure architecture typically combines:

1. Restricting capabilities within the DSL.
2. Enforcing permissions at host APIs.
3. Running workers under dedicated identities.
4. Restricting filesystem and network access.
5. Setting quotas and deadlines.
6. Monitoring and auditing.
7. Maintaining cancellation, cleanup, and runtime patching procedures.

If one layer is misconfigured, remaining layers can still limit impact.

## 22. Common Mistakes

**Running a separate process and assuming it is already secure.** A process can still share the host's user, credentials, and filesystem. Pair with OS policies and capabilities.

**Using default container configurations.** Privileged containers, broad host mounts, or open networking break boundaries. Configure least privilege.

**Giving DSLs arbitrary filesystem access.** Path traversal or symlinks can escape the workspace. Canonicalize and validate paths safely.

**Allowing outbound network access by default.** DSLs can exfiltrate data or probe internal networks. Use default-deny and gateways/capabilities.

**Forwarding all environment variables.** Workers can read application secrets or credentials. Pass only needed config and issue dedicated credentials.

**Limiting only wall-clock timeout.** A task can allocate excessive memory or files before timing out. Enforce multiple independent quotas.

**Reusing workers without resetting state.** Globals, caches, or handles can leak across executions. Use verifiable resets or replace workers.

**Retrying side-effecting operations without idempotency.** Can send duplicate alerts or create duplicate transactions. Use idempotency keys or transaction rules.

**Giving host functions overly broad permissions.** Sandboxes cannot compensate for host APIs lacking authorization checks. Scope each capability narrowly.

**Failing to clean up resources after crashes.** Temporary files, credentials, and quotas remain held. Cleanup must run on error paths and via out-of-band orchestrator recovery.

**Confusing isolation with authorization.** Containers isolate environments yet do not know which datasets a user may read. Business authorization must be verified separately.

## 23. Runtime Isolation Design Process

When deploying a DSL execution system, follow this sequence:

1. Identify all DSL sources and the trust level of each source.
2. List data, resources, and services requiring protection.
3. Determine actual operations the DSL needs and build capability allowlists.
4. Choose the execution model: interpreter, process, container, VM, or Wasm.
5. Construct execution contexts bound to tenant, principal, deadline, and quotas.
6. Provision dedicated filesystem workspaces with read/write and size limits.
7. Design default-deny network policies, opening only required destinations.
8. Issue dedicated, short-lived, least-privilege credentials.
9. Set CPU, memory, wall-clock, instruction, and output limits.
10. Build cancellation, worker termination, and cleanup.
11. Enforce capability and tenant checks in every host function.
12. Record execution metadata and audits without leaking secrets.
13. Define retries, idempotency, and error states.
14. Manage versions of runtimes, images, plugins, and schemas.
15. Re-evaluate the threat model whenever adding new DSL capabilities.

## 24. Self-Assessment Questions

1. What is runtime isolation and why do DSLs need isolated execution environments?
2. How do trust boundaries and threat models guide choosing isolation levels?
3. Distinguish isolation at language runtime, process, container, and VM levels.
4. Why is a separate process alone insufficient to protect the host?
5. Which mechanisms do containers use to restrict processes, filesystems, and resources?
6. When might VMs or microVMs be more suitable than containers?
7. How does WebAssembly restrict module capabilities and what risks do host functions pose?
8. How does capability-based design differ from granting a broadly privileged account?
9. How can you restrict filesystem access and prevent path traversal?
10. Why does network egress require default-deny and redirect/DNS validation?
11. Which credential management practices prevent leaking secrets across executions?
12. Distinguish wall-clock timeout, CPU limit, and instruction budget.
13. How do you prevent one tenant from accessing another tenant's data?
14. What is a confused deputy and what must host functions verify?
15. Why must worker pools reset state or replace workers?
16. How does deterministic execution support replay and bug investigation?
17. What must be done when a worker crashes after performing a side-effecting operation?
18. Design a runtime for a customer-supplied workflow DSL, specifying capabilities, filesystem, network, quotas, and cleanup.

Runtime isolation keeps DSLs executing within defined permission and resource boundaries. Combining controls across language, operating system, filesystem, network, tenant, and lifecycle layers enables systems to support many executions while maintaining control over data, resources, and the effects of every run.
