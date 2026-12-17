# In-Process Plugins and Out-of-Process Components

Software can be extended by loading extra modules directly into the running process, or by delegating work to components executing in independent processes. Both approaches divide a system into components with distinct responsibilities, yet establish very different execution boundaries.

An **in-process plugin** runs inside the address space and privileges of the host process. The plugin is typically loaded as a dynamic library, receives services provided by the host, and can exchange direct function calls. An **out-of-process component** has its own address space, lifecycle, and often separate OS privileges; the host communicates with it over IPC, RPC, sockets, pipes, message queues, or another protocol.

This choice impacts performance, reliability, security, deployment, versioning, and failure recovery. This lesson belongs to the **Libraries and Dependencies** chapter of **RUNTIME_FUNDAMENTALS**. Runtime within this scope refers to the runtime of **programs and software in general**, not tied to a single programming language. In-process plugins and out-of-process components may be built with different languages, compilers, and runtimes; what matters is the communication contract and resource ownership between components.

## 1. Why split software into components?

A large application often needs features developed, updated, or operated independently:

- Filters or format converters.
- Authentication, encryption, or data-parsing modules.
- UI extension plugins.
- Background job-processing engines.
- Device communication components.
- Workers handling heavy tasks.
- Search, storage, or image-processing services.
- External system integration adapters.

Putting everything into one monolith makes changes, testing, and dependency management harder. Componentization establishes boundaries to define:

- Which component provides a capability.
- Which component invokes or consumes that capability.
- Which data is exchanged.
- Who owns resources.
- Whether a component can be replaced or restarted independently.
- How far a failure in one part can affect the rest.

Two common deployment options are loading a module into the current process or running a component as a separate process/service.

## 2. Plugins do not always run in-process

The word plugin typically describes a component extending host functionality. It does not dictate where the plugin runs.

We can distinguish:

- **In-process plugin:** the host loads the module into the same process. Calls typically pass through function pointers or binary interfaces in the same address space.
- **Out-of-process plugin:** the host manages the plugin as a separate process and communicates over IPC or RPC.
- **Hybrid plugin:** one part runs inside the host for tight integration, while risky or heavy processing is offloaded to a worker process.

In this lesson, the two primary models compared are in-process plugins and out-of-process components. The word plugin denotes an extension module; a separate-process component may also be called a plugin if the product architecture defines it that way.

## 3. How do in-process plugins work?

The host typically defines an extension point and a contract the plugin must implement. At startup or on user request, the host locates the module, maps code into the process, finds the entry point, verifies the interface version, and initializes the plugin.

Conceptual model:

~~~mermaid
flowchart TD
    H["Host application"] --> L["Module loader"]
    L --> P["Plugin code in same process"]
    H --> A["Host API / service table"]
    P --> A
    P --> D["Shared process memory"]
    H --> D
    P --> R["Register extensions / callbacks"]
    R --> H
~~~

Host and plugin share:

- The same process virtual address space.
- The same OS privileges of the process, absent special isolation mechanisms.
- The same process resource limits.
- Shared process state such as file descriptor tables, signal dispositions, or relevant platform runtime environments.
- Direct memory access via pointers when ABI and ownership permit.

Plugin calls can be nearly as cheap as ordinary function calls once loaded. No serialization or IPC round trips are needed per call.

### 3.1. Module loader

The module loader is an OS or runtime component tasked with loading dynamic libraries/modules. It may:

1. Open the module file.
2. Read metadata and object format.
3. Map required sections into the address space.
4. Resolve symbols and relocations.
5. Link dependencies.
6. Set up platform-defined initialization state.
7. Return a handle or entry-point address to the host.

API names and loader mechanics depend on the OS. The host must not assume every module can load if dependencies are missing or architectures are incompatible.

### 3.2. Plugin entry point

Host and plugin must agree on an entry point or registration mechanism. A simple interface may include:

- Plugin initialization function.
- Function returning metadata and version.
- Capability registration function.
- Request execution function.
- Shutdown or resource cleanup function.

Pseudocode example:

~~~c
struct PluginApi {
    unsigned int api_version;
    int (*initialize)(const struct HostApi *host);
    int (*execute)(const unsigned char *input, size_t length);
    void (*shutdown)(void);
};

const struct PluginApi *plugin_get_api(unsigned int host_api_version);
~~~

This is illustrative only. A real ABI must define calling conventions, data types, ownership, error handling, thread safety, and lifetimes. Having a valid function pointer address alone does not guarantee compatibility.

## 4. How do out-of-process components work?

A component running in a separate process may be launched by the host, a service manager, a supervisor, or an orchestrator. The host sends requests over a communication channel and receives responses or events.

~~~mermaid
flowchart LR
    H["Host process"] --> C["IPC / RPC channel"]
    C --> W["Worker process"]
    W --> E["Worker runtime / libraries"]
    W --> C
    C --> H
    S["Supervisor"] -. "start / stop / restart" .-> W
~~~

The two processes have:

- Separate address spaces.
- Separate handle or file descriptor tables.
- Separate heaps and runtime state.
- Independent lifecycles.
- Potentially distinct users, groups, capabilities, or sandboxes.
- Ability to build and deploy independently if the protocol remains compatible.

Data cannot be shared via ordinary raw pointers. Both sides must communicate via an IPC mechanism, explicitly configured shared memory, or serialized messages.

### 4.1. What is IPC?

**IPC (Inter-process communication)** is a set of mechanisms allowing processes to exchange data and synchronize.

Options include:

| Mechanism | How it works | Common use cases |
| --- | --- | --- |
| Pipe | Unidirectional or bidirectional byte stream depending on type | Parent passing data to a child process |
| Unix domain socket | Local socket channel | Communication between processes on the same host |
| TCP socket | Communication via network stack | Local or remote services |
| Named pipe | OS-named communication channel | Same-host inter-process communication |
| Message queue | Unit-based message exchange | Workers receiving jobs or events |
| Shared memory | Processes map the same memory region | Large payloads needing high throughput |
| Memory-mapped file | Multiple processes map the same data region | Exchanging or sharing structured data |
| RPC framework | Remote operation calls over a protocol | Service APIs and worker processes |

Each mechanism differs in buffering, ordering, backpressure, access permissions, durability, and peer-disconnect detection.

### 4.2. IPC does not necessarily involve a network

Two processes on the same host can communicate via pipes, local sockets, or shared memory. RPC can run over local transports or over a network. A process boundary is a memory-protection boundary; it does not equate to a machine boundary.

## 5. Comparing the two models

| Criterion | In-process plugin | Out-of-process component |
| --- | --- | --- |
| Address space | Shared with host | Separate |
| Invocation | Function call or callback | IPC/RPC/message |
| Data transfer | Pointers or direct data per ABI | Messages, serialization, or shared memory |
| Communication cost | Typically low | Incurs IPC, encode/decode, and scheduling costs |
| Fault isolation | Low; crashes can bring down the host | Higher; processes can crash independently |
| Memory isolation | No process boundary | Address-space boundary enforced |
| OS privileges | Typically inherits host privileges | Can run with separate identity/privileges |
| Lifetime management | Tightly coordinated in-process | Dedicated process lifecycle and protocol |
| Upgrades | May require host restart or safe unloading | Can restart/upgrade independently if contract fits |
| Debugging | Single call stack, yet harder to separate blame | Requires tracing across IPC and correlation IDs |
| Deployment | Modules and dependencies in same environment | Can have separate binary, config, and deployment |
| Multi-language support | Requires compatible ABI/FFI | Different languages easily bridged via protocol |
| Security | Plugin usually holds host-level privileges | Can be sandboxed with least privilege |

Neither model is universally superior. Choose based on trust, fault isolation, latency, throughput, updatability, and operational cost.

## 6. Memory boundaries and reliability

The most critical distinction is the process boundary.

### 6.1. In-process plugins

A plugin can read or write any memory reachable by the host if it obtains a pointer and permissions allow. Bugs such as buffer overflows, use-after-free, or invalid pointer writes can corrupt host state.

Plugins can also:

- Overwrite data belonging to other components.
- Corrupt the heap allocator.
- Cause deadlocks by misusing locks.
- Call host functions in invalid states.
- Crash the entire process via native faults.
- Consume excessive process CPU or memory.

No process boundary exists between host and plugin, so a separate library cannot be treated as a sandbox.

### 6.2. Out-of-process components

An ordinary process cannot arbitrarily read or write another process's address space. Memory corruption inside a worker generally stays contained within that worker, unless the worker holds elevated privileges or exploits a kernel or external component vulnerability.

Process isolation helps:

- Limit crash blast radius.
- Separate heaps and runtime state.
- Restrict privileges via users/capabilities/sandboxes.
- Bound CPU, memory, and process counts.
- Restart workers without restarting the host.

However, process isolation does not eliminate all risks. A worker can still emit malformed data, exhaust queues, consume external resources, or perform side effects using granted privileges.

## 7. Trust boundaries and threat modeling

Before selecting a model, assess how trustworthy the plugin/component is.

Questions to ask:

- Is the code written by the same team or supplied by third parties?
- Is it allowed to execute arbitrary code?
- May the component access the filesystem or network?
- Does host memory hold sensitive data?
- Can a component bug disrupt the entire service?
- Must resources be bounded per tenant or plugin?
- Must component actions be audited?

If a plugin is untrusted, loading it directly into the host process creates a dangerously weak security boundary. A sandboxed worker process, container, or restricted execution environment may be required.

### 7.1. Least privilege

**Least privilege** is the principle of granting a component only the permissions strictly necessary for its job.

Examples:

- In-process plugins typically inherit host privileges; weigh carefully before loading third-party code.
- An image-processing worker may need read access to one input file and write access to one output directory.
- A notification sender may only need permission to call one endpoint, with no direct database access.
- A document parser should not hold access to entire user directories when it only needs a file stream sent via IPC.

Separate processes create the opportunity to enforce separate identities and policies, yet must actually be configured. Running a child process under the same user with full filesystem access greatly diminishes isolation benefits.

### 7.2. Validate data at every boundary

Whether communicating in-process or over IPC, validate data arriving from external components:

- Types and sizes.
- Object/handle validity.
- Enum and flag values.
- Character encoding.
- Buffer bounds.
- Permissions and capabilities.
- Protocol/API versions.
- Request state and correlation IDs.

Never trust data solely because it came from a loaded plugin or a worker spawned by the host itself. Logic errors, bugs, and version mismatches can all produce invalid inputs.

## 8. Communication between host and in-process plugins

Because they share an address space, host and plugin exchange calls directly across a binary interface. The contract must specify:

- Symbols and entry points.
- ABI/calling conventions.
- Data structures and layouts.
- Ownership and allocators.
- Error codes and exception boundaries.
- Callbacks and thread contexts.
- Initialization/shutdown.
- Versioning and capabilities.

### 8.1. Host API

Hosts typically expose a set of services to plugins:

- Logging.
- Buffer allocation via the host allocator.
- Configuration access.
- Callback registration.
- Scheduling or task submission.
- Resource access via controlled handles.
- Publishing events or notifications back to the host.

Instead of letting plugins look up unstable internal functions, the host can pass a function-pointer table or interface object. The API table should carry a version/size and clear lifetime rules.

### 8.2. Do not expose internal host structures

If a plugin depends directly on private host layouts, an implementation change breaks plugins. Provide opaque handles and accessor APIs:

~~~c
typedef struct HostContext HostContext;

int host_log(HostContext *context, int level,
             const unsigned char *message, size_t length);
~~~

Plugins interact strictly through the public contract. The host can evolve internal structures without breaking the ABI as long as the contract holds steady.

### 8.3. Never let exceptions cross boundaries arbitrarily

If host and plugin use different runtimes or compilers, exception mechanisms may be incompatible. A robust interface translates errors into status codes or shared-contract error objects while catching exceptions on the originating side.

### 8.4. Thread safety

The host must specify:

- Can the plugin be called concurrently from multiple threads?
- May the plugin spawn its own threads?
- On which thread are callbacks invoked?
- Is the host API thread-safe?
- Must the plugin marshal calls onto a specific thread?
- Does shutdown wait for running callbacks?

Without an explicit contract, both sides make conflicting assumptions, resulting in data races or deadlocks.

## 9. Communication between host and out-of-process components

With separate processes, the interface is expressed as a protocol. Instead of direct function calls, the host sends request messages and receives responses or events.

Request-response example:

~~~text
Host -> Worker:
    request_id: 42
    operation: "convert"
    input: ...
    output_format: "pdf"

Worker -> Host:
    request_id: 42
    status: "success"
    output_reference: ...
~~~

The protocol must define:

- Message framing: boundaries between messages.
- Encoding: JSON, binary, protobuf, or another format.
- Schema: fields, types, and required/optional rules.
- Request IDs and correlation IDs.
- Error representation.
- Timeouts and cancellation.
- Version negotiation.
- Authentication/authorization when crossing trust boundaries.
- Backpressure and maximum message sizes.

### 9.1. Message framing

Pipes and TCP sockets deliver byte streams, never guaranteeing that one read yields one complete message. Applications must define framing, such as:

- Length prefixes.
- Delimiters with escaping.
- Fixed-size records.
- Frame headers carrying message type and payload length.

Never assume one send matches one receive or that a single read captures an entire message. Loop reading until the full frame arrives or the peer closes the connection.

### 9.2. Serialization

Serialization converts logical data into bytes for transport. Formats include JSON, CBOR, Protocol Buffers, or custom binary schemas.

Protocols should specify:

- Field names/numbers.
- Data types and bounds.
- String encodings.
- Optional/default fields.
- Unknown field handling.
- Versioning.
- Maximum payload size.
- Error and null representations.

Serialization establishes a clean boundary between runtimes, yet adds encode/decode and data-copy overhead.

## 10. Request-response and asynchronous messaging

Not all inter-process communication is synchronous call-and-wait.

### 10.1. Request-response

The host sends a request and waits for its matching response. This model is intuitive when operations produce immediate results.

Trade-offs:

- Callers may block or hold waiting tasks.
- Timeouts must be handled.
- If a response is lost, the caller does not know whether the operation executed.
- Concurrent requests require correlation IDs to match responses accurately.

### 10.2. Asynchronous messaging/events

The host enqueues a message and moves on to other work. The worker processes it and emits a completion event or result later.

~~~mermaid
sequenceDiagram
    participant H as Host
    participant Q as Message queue
    participant W as Worker process
    H->>Q: Submit job + request ID
    Q->>W: Deliver job
    W->>W: Process asynchronously
    W-->>Q: Publish completion
    Q-->>H: Deliver result event
    H->>H: Match request ID and update state
~~~

Asynchronous models excel when:

- Work is long-running.
- Jobs can be retried or distributed across multiple workers.
- The host should not hold a waiting request thread.
- Buffering is needed during temporary worker saturation.

However, it requires managing job states, duplicate deliveries, timeouts, cancellations, and late arrivals.

### 10.3. At-most-once, at-least-once, and exactly-once

Delivery guarantees must be explicitly stated:

- **At-most-once:** messages may be dropped yet are never redelivered under contract.
- **At-least-once:** messages retry until acknowledged per policy, risking duplicate delivery.
- **Exactly-once processing:** goal where each operation takes effect once; typically requires idempotency, deduplication, and coordinated transactions rather than relying on the queue alone.

If a worker receives a request, executes a side effect, and crashes before replying, the host may retry without knowing the prior attempt succeeded. Request IDs/idempotency keys and persisted operation state prevent duplicate side effects.

## 11. Timeouts, cancellation, and indeterminate outcomes

Across separate processes, the host can disconnect or time out while the worker keeps running.

A timeout only means the host did not receive a result within the allotted window. It does not prove the worker stopped or the operation failed.

Useful states:

- **QUEUED:** request accepted into queue.
- **RUNNING:** worker started processing.
- **CANCEL_REQUESTED:** host requested cancellation.
- **COMPLETED:** operation finished.
- **CANCELLED:** worker confirmed cancellation.
- **FAILED:** operation failed.
- **UNKNOWN:** host cannot determine outcome.

### 11.1. Cancellation protocol

A cancellation protocol may:

1. Host sends a cancel request with the request ID.
2. Worker checks job state.
3. If still stoppable, worker reaches a safe cancellation point.
4. Worker cleans up local resources.
5. Worker sends cancellation acknowledgment.
6. Host frees associated state only once it knows the request no longer uses it.

If the operation finishes before cancellation arrives, the worker may return completed instead of cancelled. The host must handle this race per contract.

### 11.2. Do not kill workers on every timeout

Killing a process lets the OS reclaim local address space and handles, yet external side effects may already have occurred. Before retrying, the host must assess whether the operation may have committed.

For untrusted or hung workers, a supervisor can terminate the process after a deadline; the job must then be marked failed or unknown and routed through recovery/reconciliation.

## 12. Fault isolation and recovery

A primary reason to use separate processes is containing failure impact.

### 12.1. In-process plugins

If a plugin triggers a segmentation fault, heap corruption, or severe deadlock, the host can crash or hang with it. Exceptions might be caught where contracts allow, yet native memory corruption cannot reliably be recovered safely.

Reduce risk by:

- Loading only trusted plugins.
- Restricting exposed APIs.
- Testing plugins thoroughly.
- Using watchdogs for long-running tasks.
- Offloading risky work to worker processes.
- Keeping host state consistent before calling plugins.

### 12.2. Separate worker processes

If a worker crashes:

- The OS reclaims most local worker resources.
- The host detects closed pipes/sockets or missed heartbeats.
- A supervisor can restart the worker.
- In-flight jobs must be re-evaluated.
- The host keeps running if not synchronously tied to the dead worker.

~~~mermaid
flowchart TD
    A["Host submits job"] --> B["Worker process"]
    B --> C{"Worker healthy?"}
    C -- "Yes" --> D["Process and return result"]
    C -- "No" --> E["Host detects crash / timeout"]
    E --> F["Mark job UNKNOWN or FAILED"]
    F --> G["Restart worker per policy"]
    G --> H["Retry / reconcile job if safe"]
~~~

Separate processes enable independent recovery yet do not guarantee correct self-healing automatically. Supervisors, health checks, job states, and retry policies remain essential.

### 12.3. Crash-only design

Some architectures treat worker processes as disposable and restartable, storing durable state outside the process. When a worker fails, the supervisor terminates and spawns a fresh worker rather than trying to repair a corrupted heap.

This model demands:

- Fast, repeatable startup.
- Critical state persisted externally or reconstructible.
- Request IDs and retry semantics.
- Bounded shutdown timeouts.
- Zero reliance on worker RAM-only state.

## 13. Managing plugin and worker lifecycles

### 13.1. In-process plugin lifecycle

A typical lifecycle:

1. Discover module.
2. Load module.
3. Resolve entry points and dependencies.
4. Verify API/ABI version.
5. Initialize plugin.
6. Register extension points.
7. Activate and serve requests.
8. Stop accepting new requests.
9. Unregister callbacks/subscriptions.
10. Wait for in-flight calls to complete.
11. Shut down plugin.
12. Unload module if runtime/OS and contract permit.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> LOADED
    LOADED --> VALIDATED
    VALIDATED --> INITIALIZED
    INITIALIZED --> ACTIVE
    ACTIVE --> STOPPING
    STOPPING --> QUIESCENT
    QUIESCENT --> SHUTDOWN
    SHUTDOWN --> UNLOADED
    LOADED --> FAILED
    VALIDATED --> FAILED
    INITIALIZED --> FAILED
~~~

Not every module can be safely unloaded. If function pointers, callbacks, threads, object vtables, or code addresses still reference the module, unloading crashes the process. Some runtimes do not support unloading individual modules once loaded.

### 13.2. Worker process lifecycle

Worker processes follow their own lifecycle:

1. Host or supervisor spawns the process.
2. Establish IPC channel and identity.
3. Worker initializes runtime and dependencies.
4. Worker reports READY.
5. Host dispatches jobs.
6. Worker sends heartbeats/health updates if needed.
7. Host requests graceful shutdown.
8. Worker stops accepting jobs, drains/cancels running jobs.
9. Worker closes resources and exits.
10. Supervisor reaps the process or restarts per policy.

A RUNNING state does not automatically mean the worker is ready to receive requests. Distinguish process creation from completed service initialization.

### 13.3. Graceful shutdown

A host should not slam the IPC channel shut upon requesting worker stop if jobs remain in flight. The protocol can support:

- Stop accepting new jobs.
- Drain queue.
- Cancel jobs past a deadline.
- Return final completions.
- Send shutdown acknowledgment.
- Close channel and exit.

If the worker becomes unresponsive, the supervisor can force-terminate per policy and mark in-flight jobs indeterminate.

## 14. Dependencies and runtime compatibility

In-process plugins typically depend directly on:

- Host API/ABI.
- Shared library versions.
- Runtime libraries.
- Compiler ABI.
- Global state or services provided by the host.
- Other modules inside the same process.

A single dependency conflict can impact the entire host. For example, two plugins requiring incompatible versions of the same shared library may fail to coexist depending on symbol namespaces and runtime rules.

Out-of-process components can bundle separate dependencies and run different runtimes. This eliminates library clashes in the host address space, yet introduces requirements for:

- Protocol compatibility.
- Process deployment.
- Runtime startup.
- IPC availability.
- Version negotiation.
- Configuration and secret management.

### 14.1. Language does not dictate the boundary

An in-process plugin can be written in a different language if FFI/ABI compatibility holds and both runtimes coexist safely. However, integration can be tricky due to GCs, exceptions, threading models, or allocators.

Separate processes let host and worker use completely different languages/runtimes without sharing heaps or native ABIs directly. Both sides still need a stable protocol to understand messages.

## 15. Versioning and compatibility

### 15.1. In-process API versioning

The host can advertise an API table version or size. Plugins check compatibility before initializing:

~~~text
plugin_api = get_plugin_api(host_api_version)

if plugin_api.version is unsupported:
    reject_plugin()

initialize_plugin(plugin_api)
~~~

A durable interface should:

- Maintain ABI stability across promised versions.
- Add new functions rather than changing existing function semantics whenever possible.
- Support capability detection.
- Avoid exposing internal structs.
- Specify ownership and callback lifetimes.
- Reject incompatible versions cleanly.

### 15.2. Out-of-process protocol versioning

The host-worker protocol can employ:

- Protocol version in the handshake.
- Schema versions.
- Feature/capability negotiation.
- Optional and default fields.
- Unknown field handling.
- Compatibility windows across older and newer hosts/workers.

A newer worker should handle messages from an older host when backward compatibility is required; a newer host may need to support older workers during rolling deployments.

### 15.3. Expand-contract deployment

A safe rollout approach:

1. Expand the protocol so newer hosts and workers understand both old and new formats.
2. Deploy newer workers.
3. Verify newer workers operate properly.
4. Deploy hosts that begin emitting new fields or operations.
5. Once all components are upgraded, drop the old format in a future release.

Never deploy breaking one-sided changes without version negotiation while the peer remains un-upgraded.

## 16. Performance and latency

### 16.1. In-process calls

In-process calls typically avoid:

- Cross-process context switches.
- IPC framing.
- Serialization/deserialization.
- Copying data across transports.
- Queueing and network stacks.

Hence, in-process fits small, high-frequency, low-latency operations. Still, overhead can become significant if plugins allocate heavily, contend on locks, miss caches, or run expensive computations.

### 16.2. Out-of-process calls

An IPC/RPC call may involve:

- Encoding the message.
- Copying or mapping buffers.
- Kernel IPC transfer.
- Waking the peer.
- Scheduling the other process.
- Decoding the message.
- Executing the operation.
- Sending the response.
- Decoding the response.

Per-call overhead rises compared to direct function calls, yet can be offset by:

- Batching multiple operations per request.
- Asynchronous execution.
- Worker pools.
- Shared memory for large payloads.
- Distributing work across CPU cores.
- Worker-side caching.

### 16.3. Throughput depends on more than IPC

A worker process can actually boost throughput if the host was previously bottlenecked by locks or a single-runtime constraint. Conversely, excessive processes introduce context switches, memory overhead, and IPC queue contention.

Measure:

- End-to-end latency p50/p95/p99.
- Throughput.
- Queue wait times.
- Serialization time.
- Per-process CPU and memory.
- IPC bytes/messages.
- Restart frequency.
- Error and timeout rates.

### 16.4. Batching and coarse-grained interfaces

If every record costs an IPC round trip, overhead dominates. Design batched APIs:

~~~text
process_batch(records[0..N])
~~~

Batching cuts round trips yet increases latency for the first record, memory footprint, and partial-error reporting complexity. Measure and cap batch sizes.

## 17. Shared memory across processes

Shared memory allows multiple processes to map the same physical or OS-managed memory region into their respective address spaces. Both sides read/write data without copying everything over sockets.

Advantages:

- High throughput for large payloads.
- Eliminates inter-process copies.
- Enables shared buffer pools.
- Suits multimedia, data processing, or high-performance IPC.

Trade-offs:

- Requires cross-process synchronization.
- Requires ownership and lifetime rules.
- Internal pointers are invalid across processes if mapping base addresses differ.
- Requires managing layout, versioning, and alignment.
- Crashes can leave shared memory in an inconsistent state.
- Requires controlling mapping permissions and region bounds.

~~~mermaid
flowchart TD
    H["Host address space"] --> M["Shared memory region"]
    W["Worker address space"] --> M
    M --> D["Shared data / ring buffer"]
    H --> S["IPC control channel"]
    W --> S
    S --> N["Notify / synchronize"]
~~~

A common pattern uses sockets or pipes for control messages and shared memory for bulk payloads. Never treat shared memory as automatically safe; it requires dedicated synchronization and crash-recovery protocols.

## 18. Backpressure and resource limits

If the host submits jobs faster than workers can process them, queues grow. Without bounds, the system can exhaust memory or accumulate unacceptable latency.

Backpressure can be enforced via:

- Bounded queue lengths.
- In-flight request caps.
- Rejecting requests under overload.
- Blocking or throttling producers.
- Slowing data ingestion.
- Prioritizing or shedding jobs per policy.
- Deadlines and expiration for stale jobs.

### 18.1. Worker limits

A supervisor can bound:

- Worker process count.
- CPU quotas.
- Memory limits.
- Open file/socket handle counts.
- Per-job execution duration.
- Input/output sizes.
- Restart counts within a time window.

Limits stop a single worker or tenant from exhausting system capacity. However, overly tight quotas can cause continuous kills or job timeouts.

### 18.2. Retry storms

If many workers crash simultaneously, the host might restart them all at once and retry every job, overloading downstream dependencies further.

Use:

- Exponential backoff.
- Jitter.
- Restart rate limits.
- Circuit breakers.
- Bounded retries.
- Dead-letter queues or states flagging manual intervention.
- Health checks before returning workers to the pool.

## 19. Security of IPC and separate processes

Separate processes improve security only when boundaries are properly configured and protocols are validated.

Defense layers:

- Authenticate peers or verify identity via the OS.
- Authorize operations and resources.
- Bind sockets/pipes strictly to the required scope.
- Never expose IPC endpoints more broadly than needed.
- Validate message sizes, types, and fields.
- Rate-limit requests and submission rates.
- Run workers with least-privilege users/capabilities.
- Apply sandboxes or namespaces where appropriate.
- Omit secrets the worker does not need.
- Protect transport data when crossing networks.

### 19.1. An IPC endpoint is a security API

Even a local socket can be connected to by other local processes if permissions and namespaces allow. Never assume "local-only" proves an endpoint is safe.

Determine:

- Who can open connections?
- Are clients authenticated?
- Which operations are permitted?
- Which files can requests access?
- Are payloads and concurrency bounded?
- Can callers be audited?

### 19.2. Worker processes should not accept arbitrary paths

If the host forwards user-supplied paths, the worker may inadvertently read files outside intended directories. Prefer passing controlled handles, input streams, or files staged inside a sandbox directory. If paths must be passed, validate namespaces and permissions under a trusted contract.

## 20. Deployment and discovery

### 20.1. In-process plugin deployment

Plugins may be deployed as:

- Shared libraries bundled with the application.
- Separately installed modules.
- Plugin packages with manifests.
- Extensions loaded from a configured directory.

The host must know:

- Module paths and trusted provenance.
- Architecture and object format.
- Dependencies.
- API/ABI versions.
- Signatures or integrity proofs if required.
- Granted permissions and policies.
- How to disable or roll back a plugin.

### 20.2. Out-of-process deployment

Separate workers/services additionally require:

- Binaries or container images.
- Runtimes and dependencies.
- Endpoint configuration.
- Identities and secrets.
- Startup order.
- Health/readiness checks.
- Restart policies.
- Upgrades/rollbacks.
- Logs, metrics, and traces.

Workers may run on the same host, in a separate container, or on another host. Over a network, account for latency, network partitions, TLS, service discovery, and compatibility.

### 20.3. Discovery and health

The host can locate workers via:

- Configured executable paths.
- Service managers.
- Registries or service discovery.
- Container orchestration.
- Registered IPC endpoints.

An existing process does not guarantee a ready service. Health checks should distinguish:

- **Started:** process has launched.
- **Ready:** dependencies initialized and ready to accept work.
- **Healthy:** meeting operational criteria.
- **Degraded:** running with reduced capabilities.
- **Unhealthy:** needs restart or removal from the pool.

## 21. Observability across component boundaries

Both in-process plugins and separate processes require observability, yet separate processes require linking traces across IPC.

Track:

- Plugin/component name and version.
- Host version and protocol/API version.
- Process ID or instance ID.
- Request ID/correlation ID.
- Job state and attempt number.
- Queue depth and in-flight counts.
- Latency per stage.
- Worker restart/crash counts.
- Plugin load/initialize/unload failures.
- Resource usage per component.
- Error codes and cleanup outcomes.

### 21.1. Correlation IDs

The host generates a correlation ID for each request and propagates it across all related messages, logs, and traces. The worker logs the same ID so operators can correlate:

~~~text
Host:
    request_id = 7f...
    send to worker

Worker:
    receive request_id = 7f...
    process
    log completion request_id = 7f...

Host:
    receive result request_id = 7f...
~~~

If the worker calls downstream services, propagate correlation context through the protocol for end-to-end tracing.

### 21.2. Do not log full payloads by default

Messages may carry personal data, tokens, or sensitive documents. Log metadata, request IDs, sizes, statuses, and error classes; log payloads only under explicit policies with sensitive data redacted.

## 22. Example: image processor

Suppose an application must support multiple image formats.

### 22.1. In-process plugin

The host loads JPEG/PNG plugins in-process. Plugins expose decode/encode functions operating on host-allocated buffers.

Advantages:

- Direct calls, low latency.
- Easy sharing of large buffers via pointers.
- No IPC overhead per image.
- Simple deployment when dependencies align.

Risks:

- A decoder bug can crash the host.
- Plugins can read/write wrong memory.
- Native dependencies can clash.
- Malicious inputs can exploit plugin bugs with host privileges.
- Unloading is tricky if callbacks or threads remain.

### 22.2. Separate worker process

The host sends images to a worker over IPC or passes handles to input files. The worker decodes and returns output or output references.

Advantages:

- Decoder crashes do not kill the host.
- Workers can run sandboxed.
- Memory and CPU can be capped.
- Workers can restart independently.
- Can use runtimes or libraries incompatible with the host.

Trade-offs:

- IPC and serialization incur overhead.
- Requires timeouts, cancellation, and job tracking.
- Requires managing file/buffer lifetimes.
- Must handle worker crashes mid-write.
- Requires deploying and supervising workers.

### 22.3. Choosing by risk and workload

If plugins are highly trusted, process small data, and demand low latency, in-process may fit. If parsers/decoders process untrusted input, consume heavy memory, or risk crashing, separate workers offer stronger fault isolation. A hybrid architecture can keep integration APIs in the host while offloading actual decoding into a sandboxed worker.

## 23. Example: plugin and worker sharing one contract

The host can define a single logical contract:

~~~text
Operation:
    AnalyzeDocument

Input:
    document bytes or input handle
    options
    request ID

Output:
    status
    extracted metadata
    warnings
    output reference
~~~

An in-process plugin implements the contract via function calls. An out-of-process worker implements the same contract via a message protocol.

This lets the host swap implementations with minimal business-logic changes, provided the contract hides transport details and memory layouts.

However, you cannot reuse the exact same native struct verbatim across both boundaries. You may need:

- Native ABI structs for the in-process adapter.
- Serialized message schemas for separate processes.
- Adapters translating between the logical model and each representation.

## 24. Hybrid architectures

Some systems combine multiple boundaries:

- Host process runs trusted plugins and lightweight extensions.
- Worker processes run risky parsers or decoders.
- Sidecar processes handle logging, proxying, or telemetry.
- Remote services handle independently scalable workloads.

~~~mermaid
flowchart TD
    U["Application host"] --> P["Trusted in-process plugins"]
    U --> G["Worker manager"]
    G --> W1["Sandboxed parser worker"]
    G --> W2["Image worker"]
    U --> S["Remote service"]
    W1 --> IPC["IPC / RPC"]
    W2 --> IPC
    IPC --> G
~~~

Hybrid architectures place boundaries according to trust and workload rather than forcing one model everywhere. The trade-off is managing multiple lifecycles, protocols, and observability pipelines.

## 25. When to choose an in-process plugin?

In-process typically fits when:

- Plugins are controlled by the same organization and trusted.
- Very low latency and frequent calls are required.
- Large data must be shared directly.
- Plugins require deep integration with the host object model.
- APIs/ABIs can be kept stable.
- Plugins do not need independent deployment or scaling.
- The host accepts shared crash risk.

Avoid or weigh carefully when:

- Plugins come from untrusted third parties.
- Processing potentially malicious input.
- Plugins bring conflicting native dependencies.
- Independent restarts are required.
- Separate privilege or resource caps are needed.
- Plugins may block host threads for long durations.

## 26. When to choose a separate process?

Out-of-process typically fits when:

- Fault isolation is required.
- Components are not fully trusted.
- Sandboxing or privileges differing from the host are needed.
- Components carry separate dependencies/runtimes.
- Independent deployment or restarts are desired.
- Heavy workloads need scaling across worker pools.
- IPC latency and overhead are acceptable.
- The host must be shielded from native memory corruption.

Weigh the costs:

- Protocols and serialization.
- Process supervision.
- Health checks.
- Timeouts/cancellation.
- Retries and idempotency.
- Deployment and configuration.
- Cross-boundary observability.
- IPC/network failure modes.

## 27. Decision process

When designing an extension point, answer in order:

1. **Trust:** is the component as trustworthy as host code?
2. **Fault impact:** if the component crashes or hangs, may the host stop with it?
3. **Security:** what privileges does the component need, and can they be isolated separately?
4. **Latency:** how fast must each invocation be?
5. **Data volume:** are payloads small or large; can batching or shared memory help?
6. **Runtime compatibility:** can both sides share ABI/allocator/GC/threading models?
7. **Deployment:** are independent upgrades or rollbacks needed?
8. **Scaling:** must the component scale independently of the host?
9. **Lifecycle:** who starts, stops, restarts, drains, and cleans up?
10. **Failure semantics:** how are timeouts, crashes, and indeterminate results handled?
11. **Observability:** are correlation IDs, metrics, and health states in place?
12. **Operational cost:** can the team operate separate processes/services?

When trust and fault isolation outweigh IPC costs, separate processes are strong candidates. When latency and direct data sharing dominate and trust/ABI are controlled, in-process plugins fit well.

## 28. Common misconceptions

**“Plugins always run inside the host process.”** False. A plugin may be host-managed yet run inside a separate worker process.

**“Loading a separate library creates a sandbox.”** False. In-process plugins typically share the host's privileges and address space.

**“Separate processes are automatically secure.”** False. Identity, sandboxing, authorization, input validation, and resource limits are still required.

**“IPC is just sending a struct over a socket.”** False. Framing, serialization, versioning, error handling, timeouts, and message lifecycles are needed.

**“One send equals one receive.”** False. Stream transports can split or coalesce bytes; protocols must define framing.

**“A timeout means the worker stopped.”** False. The worker may keep running and commit side effects after the host times out.

**“Restarting a worker means any job can be retried.”** False. The job may have committed side effects prior to crashing; idempotency or reconciliation is required.

**“Shared memory needs no synchronization.”** False. Processes can still race on shared memory regions.

**“Process boundaries eliminate all bugs.”** False. They contain certain memory faults and crashes, yet do not eliminate protocol errors, bad data, resource exhaustion, or business side effects.

**“In-process is always faster system-wide.”** False. Direct calls have low overhead, yet contention, locks, GC, and heavy work can dominate overall performance.

**“Out-of-process always requires a network.”** False. Local IPC can use pipes, domain sockets, queues, or shared memory.

**“Same contract means same representation.”** False. Logical contracts may match while ABI structs and wire messages remain distinct representations.

## 29. Self-check questions

**Scenario 1.** An in-process plugin overflows a host buffer. Why does process isolation fail to protect the host?

Because plugin and host share an address space. A plugin bug can overwrite host memory; a module boundary is not a memory-protection boundary.

**Scenario 2.** A worker process crashes mid-job. Can the host keep running?

Potentially yes, if the host detects the disconnected worker, isolates the in-flight job, and has a supervisor. However, job status may be unknown if the worker committed side effects before crashing.

**Scenario 3.** Two components use different runtimes. Why is a separate process usually easier to integrate?

They avoid sharing heaps, allocators, GCs, or exception ABIs directly, communicating instead via a schema-defined protocol. Even so, the protocol needs versioning, data ownership, and error semantics.

**Scenario 4.** The host times out an RPC and retries the same request. What is the risk?

The worker may have completed the first request while the response was lost. Retrying may repeat side effects. Request IDs, idempotency keys, or status lookups are needed.

**Scenario 5.** Why doesn't a separate process automatically form a strong security boundary?

The worker might run as the same user, hold full filesystem access, or accept unauthenticated IPC. Least privilege, sandboxing, and request validation are required.

**Scenario 6.** A plugin needs unloading, yet the host still holds one of its callbacks. What can happen?

The host might invoke a function pointer pointing to unmapped code, crashing the process. Unregister callbacks, wait for active calls, and ensure zero module references remain before unloading.

**Scenario 7.** A worker receives messages over a TCP socket. Can it assume each read yields one exact message?

No. TCP provides a byte stream. The protocol requires framing and loop-reading logic for complete frames, alongside handling partial reads/writes and peer disconnects.

**Scenario 8.** A worker uses shared memory for large payloads. What else is needed besides the shared region?

Synchronization, ownership, layout/version contracts, size bounds, lifetimes, and recovery procedures if a process crashes mid-update.

## Summary

In-process plugins and out-of-process components represent two ways to implement an extension boundary. In-process plugins enable direct calls and low-overhead data sharing, yet typically carry the same privileges and can corrupt or crash the host. Components running in separate processes have independent address spaces and lifecycles, enabling fault isolation, privilege restriction, and independent deployment; in return, the host must manage IPC/RPC, protocols, timeouts, cancellation, retries, and observability.

A single logical contract can be implemented as an in-process function call or an IPC message, yet representations and failure semantics must be defined separately. **The process boundary is a decision about trust, fault isolation, and operations—not merely how functions are called.** Choose boundaries based on trust levels, failure blast radius, performance needs, ownership, deployability, and system-wide observability.
