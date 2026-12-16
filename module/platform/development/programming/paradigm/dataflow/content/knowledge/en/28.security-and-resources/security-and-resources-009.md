# Isolating Untrusted Transformation Code or Plugins

## 1. Why Dataflows Need Extension Isolation

A dataflow system frequently allows adding processing steps via plugins, scripts, user-defined functions, or transformation code supplied by other teams. These extensions help pipelines adapt to new formats, custom business rules, or specialized integrations.

However, when an extension is not fully trusted, it becomes a security boundary. Such code could read sensitive payloads, access files, open network connections, consume unbounded CPU or memory, spawn infinite threads, hang workers, or intentionally exploit runtime bugs.

If plugins run directly inside the engine's process, they typically inherit most of that process's privileges. A single bug or malicious behavior can impact multiple flows, tenants, and datasets concurrently.

**Isolating untrusted code** means designing an execution boundary so an extension sees only required data and capabilities, consumes only allocated resources, and cannot freely interfere with the host or other workloads.

This lesson belongs to the **Security and Resources** chapter of the **DATAFLOW_PROGRAMMING** module. We focus on threat models, process/runtime boundaries, containers and WebAssembly, communication contracts, resource limits, data protection, and operating sandboxed workers.

After this lesson, you will be able to:

1. Identify assets, trust boundaries, and threats when running plugins.
2. Distinguish interfaces, classloaders, processes, containers, and sandbox runtimes.
3. Select an isolation model suited to trust level and operational cost.
4. Apply least privilege and capability-based access.
5. Bound CPU, memory, execution time, threads, files, and network access.
6. Design IPC contracts with schemas, size limits, and output validation.
7. Safely handle timeouts, crashes, retries, and worker recycling.
8. Test sandboxes, observe behavior, and manage plugin versions.

## 2. Identifying Trust Boundaries

Before choosing sandbox technology, identify who controls each component.

A pipeline may include:
- A dataflow engine operated by the platform team.
- Plugins developed by other internal teams.
- Scripts or transformations supplied by customers.
- Third-party dependencies and libraries.
- Input data from diverse sources.
- Sinks authorized to write business data.

Code from another team can still be untrusted if it runs with broad privileges, pulls unvetted dependencies, or can change after review. Trust levels must reflect provenance, build pipelines, granted permissions, and blast radius.

### 2.1. Assets to Protect

| Asset | Risk if a plugin exceeds authority |
|---|---|
| Payloads and metadata | Reading, copying, or exfiltrating data |
| Credentials/tokens | Accessing out-of-scope databases, brokers, or APIs |
| Filesystem | Reading configs, overwriting files, or filling disks |
| Network | Calling internal endpoints or exfiltrating data |
| CPU and memory | Infinite loops, excessive allocations, OOM |
| Workers and schedulers | Spawning threads, blocking, or exhausting pools |
| Flow state | Corrupting ordering, forging outputs, or breaking invariants |
| Other tenants | Cross-tenant data access or noisy-neighbor disruption |
| Host/runtime | Exploiting library bugs, native code, or sandbox escapes |

### 2.2. Threat Model

Assume a plugin could:
- Intentionally feed crafted inputs to exploit parsers.
- Invoke any API accidentally exposed by the runtime.
- Open network connections to unintended hosts.
- Read environment variables or configuration files.
- Run past timeouts or stop responding.
- Spawn excessive threads, tasks, files, or sockets.
- Return schema-invalid or oversized outputs.
- Throw exceptions, crash the process, or trigger restart loops.
- Behave differently depending on tenant, time, or input data.

This threat model clarifies which boundaries require enforcement. If plugins are uploaded by external users, treat them as adversarial code. Code reviews and artifact signing manage provenance, yet never replace runtime isolation.

## 3. Isolation Levels and Their Limits

Not everything called "plugin isolation" constitutes a security boundary.

| Mechanism | What it isolates | Primary limitation |
|---|---|---|
| Interface/API contract | Input and output structure | Does not restrict process privileges |
| Package/module boundary | Code organization and packaging | Does not stop calls to APIs available to the process |
| Dedicated ClassLoader | Class namespaces and lifecycles | Not a security sandbox |
| Separate JVM process | Heap, threads, and crash boundary | Still shares OS user, filesystem, and network unless locked down |
| Container | OS namespaces and resource controls | Typically still shares the host kernel |
| WebAssembly runtime | Memory and runtime-imported capabilities | Security depends on host functions, runtime, and config |
| VM/microVM or dedicated sandbox runtime | Stronger kernel/guest boundary depending on implementation | Higher startup and operational overhead |

### 3.1. Interfaces Are Not Security Boundaries

A Java interface defines methods the host invokes. A plugin can still invoke system APIs, reflection, filesystem, network, or other libraries when running in the same process where those APIs remain accessible.

Using interfaces to keep APIs small and stable is good engineering, not a way to stop plugins from reaching host resources.

### 3.2. ClassLoaders Are Not Sandboxes

Dedicated `ClassLoader`s are useful to:
- Prevent dependency version conflicts.
- Load and unload plugins dynamically.
- Separate class namespaces.
- Manage extension dependencies.

They do not isolate heaps, process identities, filesystem permissions, or network permissions. Plugins can still call any public Java API accessible to the host process. Never rely on `ClassLoader`s, module layers, or class-name filtering to contain malicious code.

### 3.3. Do Not Rely on Bytecode Denylists

Scanning bytecode to block specific classes or methods can catch misconfigurations and discouraged APIs. However, denylists easily miss indirect calls, reflection, new dependencies, or native code. Treat it as a supplemental check, not a sandbox.

Likewise, do not treat Java `SecurityManager` as a viable sandbox in modern JVMs. It is no longer a supported security boundary in recent JDKs; rely on supported process and OS isolation instead.

## 4. Recommended Architecture: Out-of-Process Plugin Execution

For untrusted plugins, it is easier to enforce boundaries when the engine sends requests over IPC to an isolated sandbox worker. The worker receives only permitted payloads and context; it never receives internal engine objects, connection pools, or credentials.

```mermaid
flowchart LR
    S["Source"] --> V["Validate input"]
    V --> E["Dataflow engine"]
    E --> G["Sandbox gateway"]
    G --> Q["Bounded worker queue"]
    Q --> W["Isolated worker"]
    W --> O["Validate output"]
    O --> D["Next dataflow stage"]
    W -.-> M["Metrics and audit"]
    G -.-> P["Policy and quotas"]
```

Component responsibilities:

- **Dataflow engine:** manages topology, queues, checkpoints, and flow state.
- **Sandbox gateway:** authenticates plugin identity/version, validates requests, enforces policies and quotas.
- **Bounded worker queue:** caps waiting requests; never use unbounded queues.
- **Isolated worker:** executes the plugin under dedicated OS identity, filesystem, network, and resource limits.
- **Output validator:** verifies schema, size, and semantics before admitting outputs back into the graph.
- **Policy/metrics:** manages permissions, emits audits, and tracks resource consumption.

### 4.1. Separating the Control Plane and Data Plane

The control plane manages approved plugins, versions, policies, resource profiles, and worker lifecycles. The data plane transfers requests/responses and executes transformations.

Never let a plugin modify policies, grant itself permissions, or load another binary into a running worker. Installing and upgrading versions must go through a dedicated artifact management workflow.

### 4.2. Matching Isolation to Risk

- Reviewed internal plugins with narrow scope: separate worker processes with dedicated OS users and quotas.
- Multi-team plugins: separate processes/containers with network and filesystem policies.
- Customer- or third-party-supplied plugins: consider stronger sandbox runtimes, microVMs, or dedicated execution services with strict egress controls and quotas.
- Plugins containing native code: treat as higher risk since native code can bypass language-level checks.

No single isolation level fits every environment. Choose based on adversarial risk, data sensitivity, host multi-tenancy, and impact of a sandbox escape.

## 5. Process Isolation: The Minimum Viable Boundary

A dedicated process establishes a clearer boundary than in-JVM execution. Each worker can run with:
- A dedicated OS user, never `root` or administrator.
- A dedicated working directory, writable only in an assigned temp directory.
- A restricted filesystem view.
- Filtered environment variables.
- A network namespace or egress policy.
- CPU, memory, process/thread, and file descriptor limits.
- Timeouts and supervisor kill/restart controls.

If a worker crashes or is killed for exceeding quotas, the engine keeps running other flows unaffected.

### 5.1. Separate Process Under the Same Privileges Is Still Weak

If every worker runs under the same OS user as the engine, plugins can read files readable by that user. If host directories or admin sockets are mounted into the worker, process boundaries fail to block access.

Use distinct OS identities and grant only genuinely needed paths, devices, sockets, and capabilities. Never mount Docker or container runtime sockets into plugin workers.

### 5.2. Supervisor Managing Worker Lifecycles

The supervisor is responsible for:
- Launching workers from verified artifacts.
- Assigning request IDs and execution deadlines.
- Monitoring CPU, memory, processes, and heartbeats.
- Terminating workers on timeouts or policy violations.
- Reclaiming temp files and IPC resources.
- Restarting subject to circuit breakers and retry budgets.
- Marking workers/plugins unhealthy after repeated failures.

Workers must never extend their own deadlines or spawn child workers outside quotas.

## 6. Containers, microVMs, and WebAssembly

### 6.1. Containers

Containers offer practical control layers:
- Namespaces to isolate processes, networking, mounts, and select resources.
- Cgroups to bound CPU, memory, and PIDs.
- Linux capabilities to drop unnecessary kernel privileges.
- Seccomp to filter syscalls.
- Read-only root filesystems and minimal mounts.
- User namespaces or non-privileged accounts.
- Network policies for egress control.

Containers are not automatically an absolute boundary. Standard containers share the host kernel; privileged flags, host path mounts, excess capabilities, or exposed runtime sockets undermine isolation.

A worker configuration should start from least privilege: non-privileged account, unneeded capabilities dropped, privilege escalation blocked, read-only root filesystem, dedicated scratch directory, CPU/memory/PID limits, and deny-by-default networking. Verify actual configuration against the target runtime and OS.

### 6.2. MicroVMs and Dedicated Sandbox Runtimes

MicroVMs or specialized sandbox runtimes establish stronger boundaries in certain threat models by adding kernel/guest isolation or syscall mediation. They suit running untrusted tenant code or high-impact workloads.

In trade-off, evaluate startup time, memory overhead, image management, patching, orchestration, and worker density. Pre-warmed pools help latency, provided state and permissions are never shared across tenants.

### 6.3. WebAssembly

WebAssembly (Wasm) runs modules inside a runtime with isolated linear memory. Modules access only host capabilities explicitly imported and granted by the runtime. With WASI or narrow host APIs, you can expose only specific actions such as reading inputs, writing outputs, or accessing a designated directory.

Advantages:
- Compact ABI and artifacts.
- Module memory bounded by the runtime.
- No default arbitrary filesystem or network access like native processes.
- Instruction/fuel and execution-time metering when supported by the runtime.
- Multi-language compilation targets to Wasm.

However, Wasm does not guard against dangerous host functions. If the host imports functions to read arbitrary files, fetch arbitrary URLs, or return credentials, modules can abuse them. Bound imports, memory, tables, stacks, fuel, time, and permissions per invocation.

### 6.4. Selecting a Runtime by Threat Model

| Scenario | Options to consider |
|---|---|
| Reviewed internal code, non-sensitive data | Separate process with narrow permissions and quotas |
| Multi-team plugins, independent dependencies | Separate container/process with network/filesystem policies |
| Customer-submitted transformations | Capability-restricted Wasm runtime or microVM |
| Plugins with native code or broad OS APIs | VM/microVM or dedicated sandbox with dedicated security review |
| Pure data transforms, small ABI | Wasm or worker process with fixed IPC schema |

These are architectural guidelines, not guarantees that any technology is safe out of the box. Assess runtime versions, host configs, known vulnerabilities, and patching workflows.

## 7. Least Privilege and Capability-Based Access

Least privilege requires plugins to hold only the permissions needed to perform transformations. An effective approach denies direct access to external systems; the host retains credentials and exposes narrow capabilities only when strictly necessary.

For example, a plugin looking up country codes receives a read-only, rate-limited lookup API. It needs neither database passwords nor full database access nor arbitrary socket creation.

### 7.1. Narrow Capabilities

Each capability should specify:
- Permitted action.
- Permitted resource or dataset.
- Tenant scope.
- Call count or rate limit.
- Validity duration.
- Audit conditions.

Never pass multi-method host objects or broad credentials into plugins. Every capability is an explicit, revocable grant.

### 7.2. Never Pass Host Secrets

Never place platform credentials inside:
- Plugin environment variables.
- System properties or JVM arguments.
- Mounted configuration files.
- FlowFile attributes.
- Unbounded request contexts.
- Logs, exceptions, or provenance.

When a plugin must call a service, the host can expose a broker/proxy for permitted operations. The broker authenticates requests, checks tenant and resource policies, and applies its own server-side credentials. The plugin receives only the required result.

### 7.3. Data Access Scope

Send only fields needed for transformation. If a plugin only needs country code and amount, omit customer profiles, tokens, addresses, and transaction history.

Apply data minimization, masking, or tokenization before dispatching payloads into the sandbox. Outputs must also pass classification checks before entering downstream stages.

## 8. Resource Limits and Exhaustion Prevention

Untrusted code can exhaust resources even without reading sensitive data. Sandboxes require finite quotas.

| Resource | Limits to enforce | Behavior on breach |
|---|---|---|
| CPU | CPU quota or execution fuel | Throttle or terminate |
| Memory | Memory limit / linear memory cap | Trap or kill worker |
| Wall-clock time | Per-invocation deadline | Cancel and terminate |
| Threads/processes | PID/thread limit | Reject further creation |
| File descriptors | Open file limit | Controlled error |
| Temporary storage | Scratch quota | Reject or terminate |
| Request size | Max input bytes/records | Reject before running |
| Response size | Max output bytes/records | Truncate/abort response and fail |
| Network | Egress allowlist, rate, and byte quotas | Block or throttle |
| Concurrency | Max active invocations | Bounded queue or reject |

### 8.1. Multi-Layered Quotas

Configure quotas at:
- Per-invocation: prevent one request from hogging resources.
- Per-worker: prevent unbounded process growth.
- Per-plugin-version: prevent one buggy plugin from affecting the platform.
- Per-tenant: prevent noisy-neighbor impact.
- Cluster-wide: protect total capacity.

Per-invocation quotas do not replace per-tenant quotas. One tenant can launch thousands of valid invocations concurrently and exhaust the worker pool.

### 8.2. Bounded Queues and Admission Control

The sandbox gateway must cap both waiting and running requests. When capacity is exhausted, the gateway must:
- Apply upstream backpressure if supported by sources.
- Reject in a controlled way so upstream retries per policy.
- Spill to durable queues if required by semantics.
- Emit metrics and alerts on admission rejections.

Never place an unbounded queue ahead of sandbox workers. Unbounded queues simply turn resource exhaustion into latency and memory growth.

### 8.3. Fairness

When multiple plugins or tenants share a worker pool, use fair quotas and scheduling. One plugin must not starve others by flooding requests. Cap concurrent invocations per plugin/tenant, use isolated queues, or apply weighted scheduling.

## 9. Filesystem and Network Containment

### 9.1. Filesystem

By default, plugins need no host filesystem access. If temporary files or input resources are required, grant only:
- A dedicated scratch directory per invocation or worker.
- Maximum disk capacity and retention duration.
- Write permission restricted to that scratch directory; any other paths read-only only if required.
- Explicitly vetted and host-provided input files.

Never mount home directories, config directories, credential folders, admin sockets, or full workspaces into sandboxes. Never rely on naive string path checks against path traversal; canonicalize paths, control symlinks, and enforce sandbox root containment.

Clean scratch directories when invocations finish or workers recycle. Cleanup must handle hidden files, symlinks, and lingering child processes within the worker scope.

### 9.2. Network Egress

Deny outbound networking by default when transformations do not call external services. When needed, allow access only via an egress proxy or broker enforcing:
- Hostname and port allowlists.
- Permitted protocols and methods.
- Request/response byte and rate limits.
- TLS verification.
- Re-validation after DNS resolution and every redirect.
- Blocking loopback, link-local, private/internal ranges, and metadata endpoints unless explicitly granted.

Checking hostnames at the application layer while letting workers open raw sockets can be bypassed via DNS rebinding, redirects, or alternate IP formats. Enforce controls at the network namespace, firewall, or policy-enforcing egress proxy.

Never let plugins pick database, broker, or control-plane URLs. If plugins need data access, expose narrow host capabilities instead of broad network access.

### 9.3. Closing Side-Channel Exfiltration Paths

A sandbox with network egress blocked can still exfiltrate data if it can write to host-monitored files or leak data through logs, metric labels, or error messages. Audit every output channel: stdout/stderr, files, IPC, metrics, tracing, and crash dumps.

## 10. IPC Contract Between Engine and Plugin

When plugins run out of process, engine and worker need an explicit protocol. This protocol forms the data and privilege boundary between both sides.

Requests should carry:
- Unique request ID.
- Pinned plugin ID and version.
- Host-authenticated tenant/context.
- Schema version.
- Size-bounded payload.
- Only permitted attributes.
- Execution deadline or budget.
- Correlation ID for tracing.

Responses should include:
- Request ID to correlate responses.
- Schema version.
- Output payload and metadata.
- Success/failure status from a fixed enum.
- Standardized error code.
- Usage summary if workers report resource metrics.

### 10.1. Schema-Based Serialization

Use schema-driven protocols like Protocol Buffers, Avro, or schema-validated JSON. Choose according to compatibility, size, performance, and validation needs.

Never use Java native serialization to receive arbitrary objects from plugins. Deserializing untrusted objects can trigger gadget chains in dependencies and lead to unintended code execution.

### 10.2. Frame and Payload Limits

Before parsing messages:
- Cap frame size.
- Cap field count, nesting depth, and element counts.
- Cap string and binary lengths.
- Reject unsupported schema versions.
- Enforce read/write deadlines and in-flight request caps.
- Handle truncated, malformed, or flooding messages safely.

Do not measure size only after buffering the entire payload in memory. The IPC layer must check frame lengths before allocating large buffers.

### 10.3. Peer Authentication and Transport Security

With Unix domain sockets, place sockets in permission-restricted directories and verify OS peer identity. Over TCP, use mTLS or equivalent authentication, restrict network paths, and verify worker identity.

Never let arbitrary processes connect to the gateway merely by knowing a port. Bind every request to host-authenticated plugin identity, version, tenant, and policy.

## 11. Validating Outputs as Untrusted Data

Plugins can return invalid payloads, malicious metadata, or oversized outputs. Never forward responses straight to sinks.

The output validator must:
- Verify request ID and plugin version match the pending invocation.
- Validate schemas and data types.
- Bound payload bytes, record counts, and attribute counts.
- Allowlist attribute names and bound value lengths.
- Validate routing keys and destinations against policies.
- Reject arbitrary paths, URLs, commands, or headers unless permitted by contract.
- Enforce classification and sensitive-data rules.
- Verify required business invariants before committing.

If a plugin is only authorized to transform payloads, never let it choose downstream processors, arbitrary topics, database tables, or filesystem paths. The host retains routing and side-effect authority.

### 11.1. Do Not Trust Error Messages

Plugin error messages can contain payloads, tokens, stack traces, or personal data. Standardize error codes, bound lengths, and redact before logging or returning to callers.

### 11.2. Do Not Trust Metric Labels

Plugins must not inject arbitrary metric labels such as record IDs, customer IDs, or unbounded strings. The gateway exports only allowlisted labels like plugin ID/version, stage, and outcome, keeping cardinality bounded.

### 11.3. Validate Outputs Before Checkpointing

If output validation fails, never commit state as if the transformation succeeded. Route the record to an error path or dead-letter queue per policy, preserving request ID and sanitized failure reasons for investigation.

## 12. Java Worker Contract Example

The following snippet illustrates a host API dispatching requests to a sandbox worker. This interface is a host-side IPC contract, not an isolation mechanism. Plugin execution still runs inside an isolated process/runtime configured with OS policies.

```java
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.CompletionStage;

record TransformRequest(
    String requestId,
    String pluginId,
    String pluginVersion,
    int schemaVersion,
    Map<String, String> attributes,
    byte[] payload
) {}

record TransformResult(
    String requestId,
    int schemaVersion,
    Map<String, String> attributes,
    byte[] payload,
    String outcome,
    String errorCode
) {}

interface SandboxClient {
    CompletionStage<TransformResult> transform(
        String workerId,
        TransformRequest request,
        Duration deadline
    );

    void terminateInvocation(String workerId, String requestId);
}

final class TransformGateway {
    private static final int MAX_INPUT_BYTES = 1_048_576;
    private static final int MAX_OUTPUT_BYTES = 1_048_576;

    private final SandboxClient client;

    TransformGateway(SandboxClient client) {
        this.client = client;
    }

    CompletionStage<TransformResult> invoke(
        String workerId,
        TransformRequest request,
        Duration deadline
    ) {
        validateRequest(request);

        return client.transform(workerId, request, deadline)
            .thenApply(result -> validateResult(request, result));
    }

    private void validateRequest(TransformRequest request) {
        if (request == null || request.payload() == null || request.attributes() == null) {
            throw new IllegalArgumentException("Incomplete request");
        }
        if (request.payload().length > MAX_INPUT_BYTES) {
            throw new IllegalArgumentException("Input too large");
        }
        if (request.attributes().size() > 32) {
            throw new IllegalArgumentException("Too many attributes");
        }
        if (request.requestId() == null || request.requestId().isBlank()) {
            throw new IllegalArgumentException("Missing request ID");
        }
    }

    private TransformResult validateResult(
        TransformRequest request,
        TransformResult result
    ) {
        if (result == null || result.payload() == null || result.attributes() == null) {
            throw new SecurityException("Incomplete worker response");
        }
        if (!request.requestId().equals(result.requestId())) {
            throw new SecurityException("Response correlation mismatch");
        }
        if (result.payload().length > MAX_OUTPUT_BYTES) {
            throw new SecurityException("Output too large");
        }
        if (result.schemaVersion() != request.schemaVersion()) {
            throw new SecurityException("Unsupported output schema");
        }
        if (!"SUCCESS".equals(result.outcome())) {
            throw new IllegalStateException("Worker transformation failed");
        }
        return result;
    }
}
```

This is a minimal contract illustration and does not replace schema validators, attribute allowlists, peer authentication, or supervisor enforcement. Production implementations must also handle malformed responses, worker crashes, deadlines, and cancellation.

Deadlines must be enforced by the supervisor/runtime. Timing out a `CompletableFuture` on the host does not guarantee the plugin process stopped. On expiration, the supervisor must cancel the invocation, terminate the worker if needed, and verify resources are reclaimed.

## 13. Timeouts, Crashes, Retries, and Worker Lifecycles

Untrusted plugins can hang, crash, or miss deadlines. The engine must treat these as independent stage failures.

### 13.1. End-to-End Deadlines

Propagate deadlines from the flow context to the gateway and worker. No stage may set a timeout longer than the remaining deadline.

Account for distinct phases:
- Queue wait before the worker receives the request.
- Worker startup or warm-up.
- Plugin execution time.
- IPC read/write time.
- Output validation time.

If queue waiting already exhausted the deadline, do not launch the plugin only to have it run after the caller expired. Reject early or return a timeout status per contract.

### 13.2. Cancellation Is Not Termination

Cancelling a future or sending an interrupt is merely a cooperative signal. Plugins can ignore interrupts, block inside native calls, or fail to respond over IPC.

The supervisor needs hard deadlines and the ability to terminate the entire process group, cgroup, or sandbox instance. After termination, verify the worker and any child processes stopped, file/IPC handles were released, and concurrency slots are freed.

### 13.3. Retries and Idempotency

Retry only when errors are recoverable and semantics allow re-execution. Before retrying, check:
- Did the plugin perform an external side effect?
- Did the worker return a response before the gateway lost connection?
- Did the sink already commit output?
- Are request IDs and idempotency keys stable?
- Are retry budgets and backoffs bounded?

Ideally, sandbox transformations are pure functions: deterministic output for the same input and version, without directly writing databases or triggering side effects. The host performs side effects only after validating outputs, using idempotency keys at sinks.

If a plugin needs side effects, route operations through an idempotent, audited host broker. Never blindly retry a request that may have already triggered a side effect.

### 13.4. Worker Pools and State Leakage

Worker pools reduce startup overhead yet risk leaking state across invocations. Plugins may store data in static fields, caches, temp files, thread locals, or background threads.

Options:
- One process per invocation: strongest state isolation, higher startup overhead.
- One process per plugin version: lower resource footprint, must prevent cross-tenant state leaks.
- Dedicated pools per plugin and tenant: balances performance and isolation at higher worker count.
- Periodic recycling after N requests or duration: curbs state accumulation and memory leaks.

When pooling workers, never share a worker across tenants outside the same trust boundary. Clear context between requests, cap invocations per worker, and recycle upon anomalies.

### 13.5. Circuit Breakers and Poison Requests

If a plugin repeatedly times out or crashes, pause dispatching and mark that version unhealthy. Avoid infinite restarts that trigger restart storms.

If a specific input consistently crashes a plugin, identify it by request ID and protected payload hash, route it to quarantine/dead-letter storage, and handle separately. Never loop endlessly on a poison record.

## 14. Plugin Governance and Software Supply Chain

Runtime isolation limits damage from misbehaving plugins, yet does not replace artifact provenance controls.

A plugin governance workflow should include:
- Immutable plugin IDs and versions.
- Artifact checksums and signatures where appropriate.
- Build provenance, dependency locks, and lineage.
- Pre-publish dependency and vulnerability scanning.
- Review of requested permissions and capabilities.
- Sandbox testing before promotion.
- Version pinning in flow definitions or deployment configs.
- Rapid disable/revoke procedures during incidents.
- Rollback plans to verified versions.

Never auto-download `latest` plugins on every worker startup. If an artifact changes without changing its version, reproducibility and auditability are lost.

### 14.1. Dependencies and Native Libraries

Plugins can bundle vulnerable dependencies or native libraries with raw process memory access. Lock dependency versions, generate SBOMs where supported, and patch runtimes on a security cadence.

For native code, process/container boundaries are essential because language-runtime checks cease to apply.

### 14.2. Approving Permissions Before Execution

Each plugin version should declare required capabilities, such as:
- Receive payloads and return outputs only.
- Read a specific host-granted dataset.
- Call a specific API through a broker.
- Write to a dedicated granted output area.

The policy engine compares declared capabilities against approved grants. If a newer plugin version requests broader permissions, require re-review before deployment.

## 15. Logging, Metrics, and Auditing

Maintain enough visibility to investigate incidents without turning telemetry into a data leak channel.

Metrics should include:
- Invocation counts by outcome.
- Execution duration histograms.
- Queue wait and worker startup durations.
- CPU time and peak memory.
- Timeout, crash, trap, and forced termination counts.
- Input/output bytes.
- Active workers and queue depth.
- Retry, rejection, and quarantine counts.
- Worker recycle and unhealthy durations.

Audit events should record:
- Plugin ID/version and artifact digest.
- Host-authenticated tenant or security principal.
- Request ID and correlation ID.
- Applied capability/policy.
- Start/end timestamps and outcome.
- Reason for termination or rejection.
- Worker identity and sandbox profile.

Never write raw payloads, secrets, full environments, or stack traces holding sensitive data into default logs. Enforce redaction, retention, and access controls. Bound metric label cardinality; keep detailed invocation IDs inside properly restricted traces/logs.

### 15.1. Actionable Alerts

Configure alerts for:
- Timeout/crash rates exceeding thresholds.
- Spikes in forced terminations.
- Frequent CPU or memory quota saturation.
- Rising queue wait times or oldest request age.
- Sustained admission rejections.
- A plugin version failing across multiple tenants.
- Worker pools running out of spare capacity.

Tag alerts with plugin version and worker pool so operators can disable or roll back the exact offender.

## 16. Testing Sandboxes and Security Boundaries

Test sandboxes as independent security components. Transformation unit tests verify logic; they do not prove processes, containers, or runtimes block unauthorized access.

### 16.1. Filesystem Permission Tests

In an isolated test environment, verify:
- Plugins can read only provided inputs.
- Plugins can write only within scratch directories.
- Plugins cannot read config files, credentials, or host directories.
- Path traversal and symlinks cannot escape the granted root.
- Temp files are cleaned up after success, failure, timeout, and worker crashes.
- Disk quotas stop runaway writes.

### 16.2. Network Tests

Verify:
- Egress is blocked when plugins lack network capabilities.
- Only allowlisted hostnames/ports are reachable.
- Loopback, link-local, private/internal, and metadata endpoints are blocked per policy.
- Redirects and DNS resolution cannot bypass allowlists.
- Rate limits and byte quotas are enforced.
- Plugins cannot reach the control plane or sibling workers.

### 16.3. Resource Exhaustion Tests

Use test plugins that intentionally:
- Run infinite CPU loops.
- Continuously allocate memory.
- Spawn threads/processes.
- Exhaust file descriptors.
- Write files until hitting quotas.
- Hang without responding.
- Emit oversized outputs.

Verify the supervisor terminates offending workers, reclaims resources, keeps queues bounded, and leaves other flows/tenants unaffected.

### 16.4. IPC and Output Validation Tests

Fuzz or craft requests/responses with:
- Invalid schema versions.
- Truncated frames or bogus declared lengths.
- Deeply nested payloads.
- Duplicate or non-allowlisted attributes.
- Mismatched request IDs.
- Oversized output bytes.
- Overlong error messages or embedded secrets.
- Multiple responses sent for one request.

The gateway must reject safely without crashing the engine or committing invalid outputs.

### 16.5. Tenant Isolation Tests

Run two tenants with separate plugins or requests. Verify:
- Neither can read the other's payloads, temp files, or state.
- One tenant's load cannot exhaust the entire worker pool.
- Worker recycling leaves no cached data or thread locals from the prior tenant.
- Logs, traces, and metrics do not leak cross-tenant data.
- Disabling a plugin for one tenant does not alter policies for other tenants.

### 16.6. Crash and Recovery Tests

Kill workers mid-invocation, drop gateway connections, or restart the sandbox runtime. Verify:
- In-flight requests resolve to explicit outcomes.
- Accepted records are never silently lost.
- Retries preserve idempotency.
- New workers run the pinned artifact digest and policy.
- Old child processes, sockets, and scratch files are reclaimed.
- Circuit breakers prevent restart storms.

Testing that a worker restarts is not enough. Verify dataflow state, checkpoints, and side effects after recovery.

## 17. Practice Lab: Isolating a Record-Normalization Plugin

### Scenario

A platform ingests JSON events from multiple customers and lets customers supply transformations to normalize fields before entering the main graph. A faulty or malicious plugin could read another tenant's data, call internal endpoints, or exhaust unbounded resources.

### Design Requirements

Build a worker sandbox that:
- Accepts host-size-bounded JSON payloads.
- Receives verified plugin ID/version and schema version.
- Reads only granted fields.
- Executes within finite CPU, memory, and deadlines.
- Has no outbound networking by default.
- Returns only schema-compliant payloads and attributes.
- Has no direct access to databases, brokers, or engine credentials.

### Implementation Steps

1. Draw the graph: `source → input validator → sandbox gateway → bounded queue → isolated worker → output validator → next stage`.
2. Define request/response schemas and versioning.
3. Assign a dedicated OS identity or runtime profile for workers.
4. Configure read-only filesystems and isolated scratch directories.
5. Configure deny-by-default networking; route required APIs through an allowlisted broker.
6. Set quotas for CPU, memory, PIDs, file descriptors, payloads, outputs, and concurrency.
7. Propagate deadlines and request IDs over IPC.
8. Verify plugins receive only needed fields; strip secrets before dispatch.
9. Validate output schemas, attribute allowlists, and routing policies.
10. Test infinite loops, memory exhaustion, out-of-sandbox file reads, and unauthorized URL calls.
11. Test killing workers mid-invocation and observe retries, checkpoints, and duplicates.
12. Test two concurrent tenants and verify isolation.
13. Emit metrics, audit events, and alerts for timeouts, crashes, quota breaches, and rejections.

### Acceptance Criteria

- Plugins run outside the engine process or inside an evaluated sandbox runtime.
- Plugins hold no host credentials or direct database/broker access.
- Filesystem and network allow only granted capabilities.
- CPU, memory, time, PIDs, disk, payloads, and concurrency are all bounded.
- IPC enforces schema versions, frame limits, and peer authentication.
- Outputs are validated before entering the graph.
- Timeouts trigger real worker termination, not merely host-side future timeouts.
- Retries produce no duplicate side effects.
- One tenant cannot read or starve another tenant's resources.
- Plugin artifacts are version-pinned with digests and support disabling/rollback.
- Metrics and audits never leak payloads or secrets.

## 18. Pre-Production Plugin Checklist

1. **Trust boundary:** Are plugin provenance and adversarial risk classified?
2. **Execution boundary:** Do plugins run out-of-process or in an evaluated sandbox?
3. **ClassLoader:** Do you avoid treating classloaders or interfaces as security boundaries?
4. **Identity:** Do workers run under dedicated non-privileged OS identities?
5. **Capabilities:** Are only required actions, resources, and tenants granted?
6. **Secrets:** Are host credentials kept out of plugins?
7. **Data minimization:** Do payloads contain only fields needed for transformation?
8. **Filesystem:** Is root read-only, scratch isolated, and quota enforced?
9. **Network:** Is egress deny-by-default with network-layer allowlists?
10. **Containers:** Are privileged mode, host sockets, and sensitive mounts disabled?
11. **Wasm/runtime:** Are host imports, memory, fuel, and time bounded?
12. **Resources:** Are CPU, memory, PIDs, file descriptors, disk, and concurrency capped?
13. **Admission:** Are worker queues bounded with backpressure/rejection policies?
14. **IPC:** Are schemas, frame limits, peer identities, and deadlines checked?
15. **Outputs:** Are responses validated before routing or committing?
16. **Timeouts:** Can the supervisor genuinely terminate runaway processes?
17. **Retries:** Are retry budgets, idempotency, and poison record policies clear?
18. **Worker reuse:** Do pools avoid sharing state across tenants of different trust boundaries?
19. **Supply chain:** Are artifact digests, versions, dependencies, and permissions reviewed?
20. **Observability:** Are metrics, audits, and alerts informative without leaking payloads/secrets?
21. **Isolation testing:** Have filesystem, network, exhaustion, and tenant isolation been tested?
22. **Recovery:** Do crashes/restarts preserve accepted data without duplicate side effects?
23. **Operations:** Are disable, revoke, and rollback procedures in place for plugin versions?

Isolating untrusted transformation code or plugins is integral to dataflow design because plugins sit directly in the data path and can affect workers, tenants, checkpoints, and sinks. Interfaces and classloaders organize code structure; security boundaries must be enforced at the process/runtime and OS permission layers. Workers should receive minimized data, run within finite quotas, hold no host credentials, and hold only approved capabilities. IPC and outputs must be validated as untrusted data. Timeouts, retries, worker recycling, auditing, and sandbox testing complete a secure lifecycle from plugin loading until disabling or version replacement.
