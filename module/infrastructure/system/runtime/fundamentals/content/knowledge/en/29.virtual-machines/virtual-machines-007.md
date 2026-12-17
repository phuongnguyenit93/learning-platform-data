# The Boundary Between Managed Memory and External Resources

## 1. An Object in Memory Is Not the Resource It Represents

A runtime can automatically manage the lifecycle of objects in the heap: allocating memory, tracking references, reclaiming unused regions, or relocating objects across storage areas. However, an object may merely be a **representative** for a resource residing outside the heap, such as an open file, socket, database connection, GPU buffer, memory mapping, or operating-system-issued handle.

When the wrapper object becomes unreferenced, the runtime may reclaim the wrapper's memory. That does not necessarily close the file, free the GPU allocation, return the connection to a pool, or unmap the memory region. Memory and external resources have separate lifecycles, ownership mechanisms, and release rules.

This is a critical boundary in every software runtime, independent of programming language:

- **Managed memory:** memory whose allocation/lifetime the runtime manages under its model.
- **External resource:** a resource managed by the OS, a device, a native library, or an external service.
- **Wrapper/handle object:** an object in managed memory representing or holding access to an external resource.
- **Deterministic release:** releasing a resource at a time explicitly determined by the program.

This lesson belongs to the **Virtual Machines** chapter of the **RUNTIME_FUNDAMENTALS** module, examining the runtime of programs and software in general, not tied to a specific language. The content focuses on coordinating object lifecycles with external resource lifecycles, why garbage collection does not replace closing resources, and how to design safe ownership.

| Term | Meaning |
|---|---|
| **Managed memory** | Memory tracked and lifecycle-managed by the runtime |
| **Native/unmanaged memory** | Memory allocated outside the runtime's normal heap management mechanism |
| **External resource** | A resource residing outside the managed heap with its own management mechanism |
| **Handle** | An identifier/representative used to operate on a resource |
| **Wrapper** | An object enclosing a handle or native resource |
| **Dispose/close/release** | An operation ending usage and returning the resource |
| **Finalizer** | A cleanup mechanism invoked by the runtime when an object meets finalization conditions |
| **Ownership** | Responsibility for deciding lifetime and releasing the resource |
| **Borrowed reference** | Permission to use a resource without owning responsibility to release it |
| **Reference counting** | Tracking how many holders retain reference/ownership rights |
| **Lease** | Permission to use a resource for a duration or until an expiration condition |
| **Resource leak** | A resource no longer needed that has not yet been returned |

## 2. Where Do Managed Memory and External Resources Differ?

### 2.1. Managed Memory

Managed memory is typically memory where the runtime can:

- Allocate objects and manage the heap.
- Track references or object metadata.
- Reclaim unreachable objects per runtime policies.
- Move objects during heap compaction if supported by GC/runtime.
- Enforce heap limits or memory budgets.
- Provide memory usage info to profilers/diagnostics.

The runtime knows which objects remain referenced under its management model. However, the runtime does not automatically know all external side effects an object has created.

### 2.2. External Resources

An external resource can be:

- A file descriptor or file handle.
- A socket, connection, or pipe.
- A database connection, transaction, or cursor.
- GPU memory, a command queue, or a device context.
- A native heap allocation.
- A memory-mapped file or shared-memory segment.
- A lock, semaphore, event handle, or kernel object.
- A process, thread, or child process.
- A subscription to a service/event source.
- Cloud resources such as reservations, leases, or remote sessions.

These resources are often bounded by the OS, drivers, servers, quotas, or devices. They may need to be released even while the wrapper object still exists.

### 2.3. Comparison Table

| Property | Managed Memory | External Resource |
|---|---|---|
| Management unit | Object/heap allocation | Handle, native allocation, session, or resource ID |
| Reclamation mechanism | GC, reference tracking, or runtime allocator | Close, release, unmap, free, disconnect, or dedicated API |
| Reclamation timing | May be nondeterministic if using GC | Should be explicitly determined by ownership/lifecycle |
| Limits | Heap/runtime memory budget | OS limits, device memory, connection quotas, server quotas |
| Moving/compacting | Can occur inside the managed heap | External resources typically cannot be arbitrarily relocated |
| After wrapper loses references | Wrapper may be reclaimed | Resource may persist if not yet released |
| Leak consequences | Heap growth, GC pressure | Exhausting handles, connections, device memory, or quotas |

An application can use little managed memory yet still exhaust file descriptors or connections. Conversely, a wrapper object may still live in the heap while the external resource has already been closed by another component.

## 3. A Wrapper Object Is Merely a Representative for a Resource

A wrapper can hold a handle:

~~~text
class FileWrapper:
    managed_fields:
        path
        metadata
        closed_flag

    external_state:
        operating_system_file_handle
~~~

The `FileWrapper` object lives in the managed heap. The file handle is managed by the OS. When the wrapper is reclaimed, the wrapper's heap memory can be reused; the handle still needs to be closed via the file API.

~~~mermaid
flowchart TD
    A["Managed heap"] --> B["FileWrapper object"]
    B --> C["Handle value / native pointer"]
    C --> D["Operating system"]
    D --> E["Open file / kernel resource"]
    B -. "GC manages object" .-> A
    D -. "close/release manages handle" .-> E
~~~

This boundary appears in every runtime that wraps OS/native resources, including runtimes with GC, reference counting, or other object management mechanisms.

## 4. Why Does Garbage Collection Not Replace Close/Release?

### 4.1. GC Cares About Object Reachability

A garbage collector typically determines whether an object remains reachable from roots. If a wrapper becomes unreachable, the runtime may reclaim the wrapper's memory. GC does not necessarily track the exact business moment when a file, socket, or connection is no longer needed.

For example:

~~~text
file = open_file("report.bin")
read_some_data(file)
file = null
// The wrapper may become unreachable.
// When GC runs is not guaranteed right here.
~~~

Without explicit cleanup, the file handle may remain open for an indeterminate duration. As many such files accumulate, the process can hit descriptor limits even while plenty of heap memory remains free.

### 4.2. GC Runs Based on Memory Demand, Not Every Resource Quota

GC is usually triggered by heap allocation pressure or runtime policies. A program might open thousands of sockets while each wrapper object is tiny. Heap pressure may not trigger GC yet, while the socket quota is nearly exhausted.

### 4.3. Finalizers Are Not Deterministic Cleanup Timing

Finalizers or GC-triggered cleanup hooks can run late, in unpredictable order, or fail to run during certain process terminations/crashes. They are suitable as a fallback safety net for some resources, not the primary mechanism to ensure timely release.

### 4.4. Cleanup May Require a Specific Thread/Context

Some resources must be closed on the owning thread, event loop, or specific device context. A finalizer running on a runtime-managed context may fail to satisfy that constraint. Releasing can also block, trigger callbacks, or raise errors unsuitable inside a finalizer.

### 4.5. GC and Finalization Can Increase Latency

Finalizer queues or cleanup workloads can back up. If every finalizable object holds an external resource, resources can remain pinned while finalization awaits processing. This creates resource pressure independent of heap usage.

## 5. Deterministic Release: Releasing When Usage Is Known to Be Done

### 5.1. Explicit Close/Dispose/Release

A resource API should provide an explicit termination operation:

~~~text
resource = acquire_resource()
try:
    use(resource)
finally:
    release(resource)
~~~

This is general pseudocode. Runtimes/languages may offer `close`, `dispose`, `release`, scope guards, `defer`, `finally`, or equivalent mechanisms.

What matters is that release executes along every exit path: success, error, timeout, and cancellation.

### 5.2. Scope-Based Cleanup

Some environments support tying resource lifetime to a lexical scope or block. Upon exiting the scope, cleanup executes per contract, even if control flow exits due to an error. This limits how long a resource stays held.

~~~text
with open_resource() as resource:
    use(resource)
// Scope exits: resource is released
~~~

This is an illustrative model; not every API or runtime provides `with` syntax.

### 5.3. Cleanup Must Execute Exactly Once

Calling release twice can cause double-close, double-free, or returning a connection to a pool twice. Never releasing causes a leak. Wrappers should maintain explicit states like `OPEN`, `CLOSING`, `CLOSED`, and close operations should have idempotent semantics if supported by the API.

### 5.4. Close Can Fail

Some APIs detect errors late during flush/close. Programs must decide:

- Can close be retried?
- Was the resource partially closed?
- Does a close failure affect previously written data?
- Who is responsible for logging/reporting the error result?

Cleanup errors should not be ignored if they risk data loss or hiding inconsistent state.

## 6. Ownership: Who Is Responsible for Releasing?

Every resource needs clear ownership rules. Common models include:

### 6.1. Owned Resource

The component that creates or receives ownership is responsible for releasing it. Callers may use the resource but must not arbitrarily free it unless ownership was transferred.

### 6.2. Borrowed Resource

A component only borrows usage rights for an interval. It must not close or release a resource belonging to the caller. Borrowed handles must not be retained past the agreed lifetime.

### 6.3. Shared Ownership

Multiple components hold usage rights together. The resource is released only when no valid owner remains per policy, typically via reference counting, shared handles, or a central manager.

### 6.4. Ownership Transfer

An API can transfer ownership to a caller or another subsystem. After transfer, the previous party must not continue releasing or using it as owner unless permitted by contract.

| Model | Who Can Use It? | Who Releases It? | Primary Risk |
|---|---|---|---|
| **Owned** | Owner and valid borrowers | Owner | Leak if owner forgets to release |
| **Borrowed** | Borrower within specified lifetime | Original owner | Use-after-close if borrower retains too long |
| **Shared** | Multiple owners | When final ownership ends | Races and reference cycles |
| **Transferred** | Recipient after transfer | Recipient | Double release if transferor retains rights |

## 7. Reference Counting, Leases, and Resource Managers

### 7.1. Reference Counting

Reference counting tracks how many holders retain a reference. When the count reaches 0, the resource can be released. This can make cleanup timing more deterministic than tracing GC in some scenarios, though it adds count-update overhead and reference cycle issues.

A wrapper object's reference count does not automatically equal the number of owners of the external resource. The two concepts must be linked by an explicit contract.

### 7.2. Leases

A lease grants resource usage rights for a duration or until expiration/renewal. For example, a distributed lock or cloud reservation can expire automatically if the owner fails to renew.

Leases help prevent indefinite resource retention when processes crash, yet introduce requirements for handling expiration, clocks/timeouts, fencing tokens, and stale owners. A long-paused process might think its lease remains valid while the resource has already been granted to another owner.

### 7.3. Resource Manager/Pool

A manager can own real resources and grant leases/borrowed handles to callers:

~~~text
ConnectionPool owns connections
    |
    +-- acquire() -> borrowed connection lease
    |
    +-- caller uses connection
    |
    +-- return/dispose lease -> pool regains connection
~~~

Callers do not close the pool's physical socket; callers return the lease so the pool can reuse or discard the connection if broken.

## 8. Common External Resource Types

| Resource | Typical Termination Operation | What to Watch For |
|---|---|---|
| File handle | Close | Buffered writes, flush errors, descriptor limits |
| Socket | Shutdown/close | In-flight data, half-close, peer notifications |
| Database connection | Return to pool/close | Open transactions/cursors, connection state |
| Database transaction | Commit/rollback | Do not hold transactions long, handle uncertain outcomes |
| Cursor/result set | Close/dispose | May retain server-side memory or connections |
| GPU buffer/context | Release/free/destroy | Device synchronization and context/thread affinity |
| Native allocation | Free using matching allocator | Do not mix allocators across modules |
| Memory mapping | Unmap | Pointers/views invalid after unmap |
| Lock/semaphore | Unlock/release | Must release by right owner and matching count |
| Child process | Wait/terminate/close handle | Avoid zombie or orphaned processes |
| Event subscription | Unsubscribe/dispose token | Pending callbacks and handler lifetime |
| Remote lease/session | Release/renew/expire | Network failures and expiration semantics |

## 9. Memory Leaks and Resource Leaks Are Two Distinct Issues

### 9.1. Memory Leak

A memory leak occurs when memory is no longer needed yet remains reachable or un-reusable by the allocator. In GC runtimes, objects retained by unintended references are not reclaimed.

### 9.2. Resource Leak

A resource leak occurs when external resources remain held after the program no longer needs them. Wrapper objects may still be alive or may have lost references; both situations can occur.

### 9.3. Four Possible States

| Wrapper Object | External Resource | Interpretation |
|---|---|---|
| Alive | Open | Normal state while in use |
| Alive | Closed | Stale/invalid wrapper; requires state checks or ownership protocol |
| Unreachable | Open | Potential resource leak awaiting finalizer or leaked |
| Unreachable | Released | Desired final state |

### 9.4. Resource Leaks Can Happen Even With Stable Memory

A process can keep a steady object count while steadily leaking open sockets, database cursors, or GPU allocations. Heap profilers will not necessarily detect this issue. Dedicated metrics per resource type must be tracked.

## 10. Resource Limits and Exhaustion

External resources usually have finite quotas:

- File descriptors/handles per process.
- Sockets and connections.
- Database connections on server/pool.
- GPU memory and context counts.
- Kernel memory, pinned pages, and locked memory.
- Process/thread or kernel object counts.
- Remote subscriptions, leases, or sessions.

As resource leaks accumulate, the system may experience:

- `EMFILE`/handle limits or equivalent errors.
- Inability to open new sockets/connections.
- Database rejecting connections.
- GPU allocation failures.
- Inability to spawn threads/processes.
- Rising latency due to pool exhaustion causing callers to wait.

Do not simply raise quotas to mask leaks. Measure acquisition/release, lifetimes, peak concurrency, and verify whether resources are returned promptly.

## 11. Pooling and Backpressure

Pools reuse expensive resources such as database connections, threads, GPU contexts, or network connections. Pools typically include:

- Maximum capacity.
- Acquire timeout.
- Idle timeout and max lifetime.
- Validation/health checks.
- Policies for evicting broken resources.
- Metrics for active/idle/waiting counts.

### 11.1. Pools Do Not Eliminate Release Responsibility

Callers must still return leases/connections to the pool. If forgotten, the pool drains even though the connections remain healthy. This is a pool-tier resource leak.

### 11.2. Oversized Pools Are Also Dangerous

An oversized pool can overload downstream databases or services. Capacity should reflect real dependency limits, worker counts, and latency, not merely application thread counts.

### 11.3. Backpressure When the Pool Is Exhausted

When no resources remain, the system can:

- Wait until an acquire deadline.
- Reject new requests.
- Reduce upstream concurrency.
- Use bounded queues.
- Prioritize critical workloads.

Spawning unbounded new resources when a pool empties can turn a bottleneck into lower-tier exhaustion.

## 12. External Memory and Native Allocations

The managed heap is not all the memory a process consumes. An application can use native allocations via libraries, GPU memory, memory mappings, shared memory, or direct buffers.

### 12.1. Native Allocations

A native library may allocate memory outside the managed heap. The runtime may hold only a small wrapper containing a pointer. GC sees the wrapper but not necessarily the entire native allocation that the pointer represents.

If the wrapper is reclaimed without freeing native memory, a memory leak occurs outside the heap. If native memory is freed while the wrapper/view remains in use, use-after-free can occur.

### 12.2. External Memory Accounting

Some runtimes allow informing GC that a wrapper holds substantial external memory so GC accounts for overall pressure. Exact mechanics depend on runtime. Reporting accounting does not replace explicit release; it only helps the runtime estimate memory pressure.

### 12.3. Direct/Off-Heap Buffers

Direct buffers can reduce copying between managed memory and native I/O buffers. However, their allocation and lifetime can lie outside the normal heap. Monitor both heap usage and native/off-heap usage, and know when buffers are released.

## 13. Pinning, Zero-Copy, and Memory Mapping

### 13.1. Pinning

Pinning holds a managed memory region at a stable address so native code or devices can access it. This can be needed for DMA, FFI, or I/O APIs requiring stable pointers.

Pinning for too long can prevent GC from compacting/moving objects, increasing fragmentation or hurting heap management efficiency. Limit pinning duration and pinned memory size.

### 13.2. Zero-Copy

Zero-copy attempts to reduce data copying across user space, kernel, devices, or processes. It can improve throughput and CPU usage, yet typically complicates ownership/lifetime:

- Buffers must remain valid while I/O is in progress.
- Buffers must not be reused or modified before completion if prohibited by the API.
- Resources may remain held longer because downstream has not finished.
- Cancellation must define who is responsible for release.

### 13.3. Memory Mapping

Memory-mapped files map file regions into the address space. Pointers/views into the mapped region are valid only within the mapping's lifetime. Once unmapped or closed per platform semantics, subsequent accesses via the view may fail or become invalid.

File mappings can also retain file handles, mapping objects, or page cache resources. Views and mappings must be released in the exact order required by the API.

## 14. FFI and Allocator Boundaries

When a managed runtime invokes a native library, both sides must agree on:

- Who allocates memory?
- Who frees it?
- Which allocator is used?
- How long are pointers valid?
- Can buffers be retained after the function returns?
- Can callbacks fire after the caller has finished?
- How are exceptions/errors translated across the boundary?
- Do native resources require a specific thread/context for release?

### 14.1. Do Not Free With a Different Allocator

Memory allocated by allocator A must not be freed by allocator B unless permitted by contract. Two runtimes may use different heaps, metadata, and alignment rules.

### 14.2. Create/Destroy APIs from the Same Module

A safe pattern is for the module creating an object to also provide its destroy function:

~~~text
handle = native_create(options)
if handle is valid:
    native_use(handle)
    native_destroy(handle)
~~~

The caller does not free pointers with its own allocator. The module owning the allocation performs cleanup consistent with how it was created.

### 14.3. Callback Lifetime

If a native library retains a callback pointer and context after the registration function returns, the managed object holding the context must stay alive until unregistration/completion. Unsubscribing does not necessarily cancel running or queued callbacks; an explicit contract is needed.

## 15. Concurrency and Races When Closing Resources

A resource can be shared across multiple tasks/threads. If one thread closes while another performs I/O, issues can happen:

- In-flight operations fail because the handle closed.
- A handle is reused for another resource and stale code operates on the wrong target.
- A buffer is freed while I/O has not yet finished.
- Two threads close/release simultaneously.
- A lock or permit is released twice.

### 15.1. State Machine for Resources

A wrapper can manage state:

~~~text
OPEN
  |
  v
CLOSING
  |
  +--> wait/cancel in-flight operations
  |
  v
CLOSED
~~~

New operations should not start once the resource enters `CLOSING`. Synchronization is needed so state transitions and handle checks occur consistently.

### 15.2. In-Flight Operations

Close may:

- Wait for all running operations to finish.
- Request cancellation and await completion.
- Close immediately and let operations receive errors.
- Transfer ownership to a shutdown management task.

The choice depends on APIs and latency requirements. Crucially, do not free buffers/contexts while native/OS code can still access them.

### 15.3. Idempotent Release

If multiple code paths can request close concurrently, the wrapper should guarantee only one path executes the actual release. Other paths observe the closed state or matching result, avoiding double-free/double-close.

## 16. Async I/O and Buffer/Resource Lifetimes

With asynchronous I/O, the submit call can return before the OS/device completes. Resources and buffers must remain valid throughout the entire in-flight operation.

~~~text
buffer = allocate_buffer()
operation = submit_async_read(handle, buffer)

// Do not arbitrarily free/reuse buffer here
await operation

process_result(buffer)
release_buffer(buffer)
~~~

This is pseudocode. One API may copy data on submit, while another keeps the pointer until completion. Read the contract to know ownership/lifetime.

### 16.1. Cancellation Does Not Automatically Free Everything

Canceling an awaiting task does not necessarily cancel I/O in the kernel or device. The operation may still complete and write into the buffer. Callers must await cancellation/completion per API before releasing buffers.

### 16.2. Completion and Release

A completion event is usually a safe milestone to reuse or free certain buffers. However, the main handle may stay alive for other operations. Distinguish lifetimes of the operation, buffer, handle, and wrapper.

## 17. Process Exit and Crashes

When a process exits normally, the OS typically reclaims many process-scoped resources such as file descriptors, address space, and certain kernel objects. However, that does not mean all external effects are undone:

- Committed transactions persist.
- Requests already sent to servers may still be processed.
- Remote leases may stay valid until expiration.
- Child processes may keep running if unmanaged.
- GPU/device work may have distinct semantics.
- Unflushed/unsynced file data may lack required durability.

Crashes or abrupt kills can skip cleanup code, finalizers, and shutdown handlers. Systems must rely on OS reclamation, remote timeouts/leases, transaction recovery, and startup cleanup rather than counting solely on destructors.

### 17.1. Shutdown Cleanup Is Best Effort

Shutdown handlers help close connections, flush logs, and return resources when time permits. However, they cannot run in all failure modes, such as power loss, kernel panics, or uncatchable kills. External resources need timeouts, lease expiry, or recovery protocols.

### 17.2. Startup Reconciliation

Applications can inspect and clean up orphaned resources upon restart, such as old temp files, stale locks, expired sessions, or incomplete jobs. Cleanup must verify ownership/versions so active resources from other running instances are not accidentally deleted.

## 18. Designing Resource-Safe APIs

A good API should clearly state:

1. Who creates the resource and who owns it after the function returns?
2. Is the return value owned or borrowed?
3. Who calls close/destroy/release?
4. Is release idempotent?
5. Can the resource be used concurrently?
6. Are there thread affinity or execution context requirements?
7. Which completion do async operations retain buffers/handles until?
8. Does close wait, cancel, or abort in-flight work?
9. Where are close errors reported?
10. Can the resource be returned to a pool rather than truly closed?
11. Are there quotas, timeouts, or lease expirations?
12. Does the wrapper have a fallback finalizer and what does it guarantee?

### 18.1. Separating Ownership from Access

A component may be allowed to read/write a resource without permission to close it. APIs should explicitly express borrowed views or capabilities rather than handing an ownership-ambiguous handle to every caller.

### 18.2. Opaque Handles

Opaque handles hide native details inside the owning module. Callers use only published APIs without reading layouts or freeing memory themselves. This lets implementations and allocators evolve with minimal consumer impact.

### 18.3. Short Scopes, Clear Lifetimes

Hold resources for the smallest scope possible. Do not hold connections, cursors, locks, or pins across unnecessary code sections. Short lifetimes lower peak usage and simplify cleanup.

## 19. Observing and Diagnosing External Resources

Heap size alone is insufficient to diagnose resource usage. Monitor separately:

| Metric | Meaning |
|---|---|
| **Open file handles** | Number of currently open files/descriptors |
| **Active/idle connections** | Connections in use and sitting in pools |
| **Pool waiters / acquire latency** | Waiting callers and resource wait times |
| **Native/off-heap memory** | Memory outside the managed heap |
| **GPU memory/context count** | Device memory and contexts |
| **Pinned memory** | Memory regions currently pinned |
| **Active mappings** | Number of active memory-mapped regions |
| **In-flight I/O** | Unfinished operations and retained buffers |
| **Resource lifetime** | Duration from acquire to release |
| **Acquire/release balance** | Imbalance between resource creations and returns |
| **Cleanup failures** | Errors during close/free/unmap |

### 19.1. Common Warning Signs

- Stable heap yet rising open handles: suspect resource leak.
- Frequent GC yet connection pool still exhausted: wrapper reclamation does not mean leases are returned.
- Native memory rising while managed heap stays low: check native allocations/direct buffers/GPU.
- Process exited yet remote sessions remain alive: check leases/timeouts and shutdown protocols.
- Random async I/O crashes: check buffer lifetimes and cancellation races.
- Stale handles or double-close: check ownership transfer and concurrent releases.

### 19.2. Resource Ledger

For critical resources, record:

~~~text
resource_id
resource_type
owner/component
acquired_at
last_used_at
released_at
close_result
correlation_id
~~~

Do not log secrets or raw credentials. A ledger helps identify long-held resources, unclear owners, or imbalanced acquire/release counts.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "When GC reclaims a wrapper, the file/socket closes immediately." | Managed objects and OS resources have separate lifetimes; explicit close/release is required. |
| "Finalizers guarantee timely cleanup." | Finalization can be delayed, nondeterministic, or skipped in some failure modes. |
| "Low heap means the process is not running out of memory/resources." | Native memory, handles, GPUs, and connections have separate limits. |
| "A borrowed handle can be closed once done using it." | Only the owner has release authority under the ownership contract. |
| "Object reference count equals resource reference count." | The two correspond only if the wrapper/API is explicitly designed that way. |
| "Closing twice is always safe." | Some APIs are idempotent, others throw errors or double-free; follow the contract. |
| "Canceling an async task means I/O has stopped." | I/O may still be in-flight and accessing the buffer. |
| "Process exit undoes all external effects." | Remote requests, committed transactions, and leases may persist. |
| "Pools manage resources so callers need not release." | Callers must return leases/connections to the pool. |
| "Increasing pool size always solves connection exhaustion." | Oversized pools can overload dependencies; find leaks and set sensible limits. |
| "Zero-copy simplifies lifetimes." | Buffers often must live longer with stricter ownership rules. |
| "Unmap only frees the wrapper." | Unmap terminates the mapping; associated views/pointers become invalid. |
| "Any allocator can free a pointer." | Allocations must be freed per the matching allocator/module contract. |
| "Shutdown handlers always run." | Crashes, power loss, or forced termination can bypass cleanup code. |

## 21. How to Think About Managed Memory and External Resources

~~~text
             PROGRAM USES RESOURCE
                      |
              ACQUIRE EXTERNAL RESOURCE
                      |
             CREATE MANAGED WRAPPER
                      |
              USE THROUGH HANDLE
                      |
             +--------+---------+
             |                  |
        OBJECT LIFETIME     RESOURCE LIFETIME
             |                  |
       GC / RUNTIME         CLOSE / RELEASE
       MEMORY RECLAIM       OS / DEVICE / SERVICE
             |                  |
             +--------+---------+
                      |
              VERIFY CLEANUP RESULT
                      |
             RESOURCE AVAILABLE AGAIN
~~~

Managed memory and external resources are two distinct lifetime layers. The runtime can reclaim wrapper objects based on reachability, whereas file handles, sockets, native allocations, GPU buffers, or remote leases must be released per their own contracts. GC/finalizers can serve only as a safety net; ownership and deterministic cleanup are the primary mechanisms for controlling resources.

When designing a runtime or application, identify **where the resource lives, whether the wrapper owns or borrows it, who is allowed to release it, how long async operations retain buffers, whether close can fail or run concurrently, which tier enforces quotas, and what happens if the process crashes**. Clarifying this boundary prevents resource leaks, use-after-close, double-free, and exhaustion across all software runtimes, independent of any specific programming language.
