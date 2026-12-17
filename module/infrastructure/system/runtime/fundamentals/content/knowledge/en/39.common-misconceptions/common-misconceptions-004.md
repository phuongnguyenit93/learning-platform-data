# GC Does Not Guarantee Eliminating All Forms of Resource Leaks

## 1. Why Does a Program Still Leak Resources Even with Garbage Collection?

Garbage Collection (GC) helps a runtime reclaim managed memory when objects are no longer accessible according to the runtime's rules. That is very useful, yet it does not mean GC automatically frees everything a program has opened, allocated, or registered.

An object may remain referenced even though the application no longer needs it. In that case, GC must treat the object as alive and cannot reclaim it. Conversely, a wrapper object may be collected while the native or external resource it represents requires a separate release operation. File descriptors, sockets, connections, transactions, locks, timers, subscriptions, and GPU resources all have their own lifecycles.

For example, a service opens a database connection and forgets to return it to the pool. The object representing the connection stays held inside a collection or callback. GC sees the object as still reachable and does not reclaim it. Even if the wrapper object eventually becomes unreachable, when GC runs and when a finalizer gets called are not guarantees of timely cleanup.

Therefore, distinguish **reclaiming managed memory**, **releasing off-heap resources**, and **ending resource ownership**. GC assists with the first; programs and runtimes still require ownership design, cleanup, and resource limits for the rest.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the runtime of **programs and software in general**, not tied to any single programming language. This lesson explains the limits of GC in preventing memory leaks and resource leaks, applicable to services, processes, workers, libraries, desktop applications, embedded systems, and distributed software.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain which memory GC reclaims and what conditions mark an object as garbage.
2. Distinguish managed memory leaks, native memory leaks, and resource leaks.
3. Understand why reachable objects can hold resources indefinitely.
4. Understand why finalizers or GC-based cleanup do not guarantee timely release.
5. Identify leaks of files, sockets, connections, locks, timers, subscriptions, and device resources.
6. Design ownership and deterministic cleanup.
7. Distinguish leaks from caches, pools, and intentional resource retention.
8. Monitor resources using metrics, ownership, timeouts, and stress tests.

## 2. What Does GC Actually Do?

GC is an automatic memory management mechanism. Depending on the runtime, a collector may determine whether objects are still in use via reachability, reference counting, tracing, or a combination of techniques.

With common tracing GC, the collector starts from **GC roots** and traverses references to find reachable objects. Objects not marked reachable can be reclaimed during an appropriate cycle.

~~~text
GC roots
   |
   +----> Object A ----> Object B
   |
   +----> Object C

Object D ----> Object E

A, B, C: reachable from roots
D, E: not reachable from roots
~~~

The diagram only illustrates the tracing concept. Different runtimes may use different algorithms and structures.

### 2.1. GC Manages Memory Regions Owned by the Runtime

GC typically manages the managed heap or allocation regions within the collector's scope. It does not automatically manage every byte a process uses.

### 2.2. GC Roots

Roots can include active stacks, runtime-tracked registers, global/static references, runtime-held handles, and special reference tables. If an object has a path from a root, the collector must generally treat it as reachable.

### 2.3. Reachable Does Not Mean Useful

An object may still be referenced by a cache, event listener, global registry, or closure even after the business workflow has finished. GC cannot know whether that object remains useful from a business perspective.

### 2.4. Unreachable Does Not Mean Immediately Freed

Objects no longer reachable may wait for a suitable GC cycle. The collector may defer collection to reduce overhead, optimize throughput, or wait for memory pressure.

### 2.5. GC Does Not Understand Business Ownership

The collector does not know after which request a connection must return to the pool, after which operation a file must close, or when a component stops and must cancel a subscription. Those rules must be expressed in the program's design.

## 3. Distinguishing Memory Leaks and Resource Leaks

The two concepts are related but not synonymous.

| Concept | Description | Example |
| --- | --- | --- |
| Managed memory leak | Unneeded objects remain reachable | A cache holds old objects indefinitely |
| Native memory leak | Off-heap memory is not freed | A native library allocates a buffer and loses the pointer to free it |
| OS resource leak | Operating system handles/resources are not closed | File descriptors or sockets remain held |
| External resource leak | Resources managed by another service are not returned or ended | Database connections or transactions stay open |
| Logical retention | Resources remain held due to unclear policies or ownership | Subscriptions remain registered after a component closes |

### 3.1. Memory Leaks May Not Raise RSS Immediately

An allocator may keep freed regions for reuse, or the collector may not collect immediately. Thus, RSS does not necessarily drop right after objects are released.

### 3.2. Resource Leaks Can Happen While the Heap Is Stable

A process can accumulate open sockets, file handles, or connections while its managed heap stays nearly flat.

### 3.3. Memory Leaks Can Indirectly Cause Resource Leaks

If wrapper objects hold connections or file handles, keeping those objects reachable can also keep off-heap resources pinned.

### 3.4. Resource Leaks May Not Be Memory Leaks

A long-open transaction can hold database locks while occupying very little memory in the process. The impact may be contention or connection-pool exhaustion rather than heap exhaustion.

## 4. Misconception: "Once an Object Is No Longer Used, GC Will Collect It"

GC cannot read the programmer's intent. It relies strictly on the runtime's memory-management rules.

### 4.1. Objects Remaining in Global Collections

A global registry holding a reference to an object keeps it reachable. Even if the application stops using it, GC is forbidden from collecting it under reachability rules.

### 4.2. Objects Remaining in Caches

A cache without capacity limits, TTL, or eviction policies can retain every object ever inserted. This is retention by cache design, not a GC bug.

### 4.3. Objects Remaining in Event Listeners

A publisher holds callbacks, and callbacks capture component objects. If the component fails to unsubscribe, the entire object graph can stay reachable.

### 4.4. Objects Remaining in Timers or Scheduler Queues

An uncancelled timer can hold callbacks and associated state. A recurring scheduled task that is no longer needed can still keep objects alive.

### 4.5. Objects Remaining in Thread-Local or Task Contexts

Thread-local storage, execution contexts, or continuations can hold references beyond a request's lifetime if not cleared or terminated properly.

## 5. Misconception: "GC Will Automatically Close Files, Sockets, and Connections"

GC reclaims managed memory. Off-heap resources must be closed or returned according to each resource's API and contract.

### 5.1. File Handles

Closing a file flushes buffered data, frees the handle, and allows other processes to access or replace the file per OS semantics. Dropping the wrapper reference is not a reliable way to close a file.

### 5.2. Sockets

Sockets carry protocol state, buffers, and kernel resources. Close sockets or perform shutdown per contract to free resources and terminate communication cleanly.

### 5.3. Database Connections

Connections usually must be returned to a pool or closed. If forgotten, the pool can exhaust even after requests end and business objects are no longer needed.

### 5.4. Transactions

Long-open transactions can hold locks, snapshots, or database resources. Commit or roll back per contract; GC cannot decide business outcomes for the application.

### 5.5. File Locks and Semaphores

Locks or permits must be released per ownership. Some mechanisms auto-release upon process death, yet normal lifecycle management should never rely on that.

## 6. Misconception: "When a Finalizer Runs, Every Resource Will Be Freed"

Some runtimes support finalizers, collector-invoked destructors, cleanup callbacks, or similar mechanisms. This is a limited fallback, not a substitute for deterministic cleanup.

### 6.1. Finalizer Timing Is Nondeterministic

The collector may run after an unpredictable delay. Finalizers may also be processed on a dedicated queue after an object is discovered unreachable.

### 6.2. Finalizers May Run Very Late

If a process has plenty of memory headroom, GC may not run soon. Resources like file handles or connection pools can exhaust before the collector decides to collect wrapper objects.

### 6.3. Finalizers May Not Run at All

A process may be terminated, crash, or shut down before cleanup callbacks execute. Runtimes may also have shutdown policies that do not guarantee running finalizers for every object.

### 6.4. Finalizers Can Fail or Hang

A finalizer performing slow work, blocking, or raising exceptions can delay cleanup of other objects or cause unpredictable behavior. Never place critical business logic inside finalizers.

### 6.5. Finalizers Do Not Know When Business Workflows End

A connection must return right after a request, a transaction must conclude before sending a response, or a file must flush before reporting success. Finalizers lack the context to judge these boundaries.

### 6.6. Using Finalizers Only as a Safety Net

If a runtime provides a fallback cleanup hook, it can soften the impact when code forgets to release. Still, applications must perform explicit cleanup and monitor for resource leaks.

## 7. Misconception: "GC Collects Object Cycles So Leaks Are Impossible"

Cycle handling depends on the memory-management mechanism, yet even a tracing GC that collects cycles does not eliminate all leaks.

### 7.1. Cycles Are Not Automatically Leaks

In a tracing GC, two objects referencing each other with no path from a GC root can still be collected.

### 7.2. Cycles Can Still Be Reachable

If any object in a cycle is held by a global registry, event publisher, or cache, the entire cycle stays reachable.

### 7.3. Reference Counting Has Different Characteristics

Some reference-counting memory systems struggle with cycles unless supplemented by cycle detection or weak references. Do not assume tracing-GC guarantees apply to every runtime.

### 7.4. External Resources Still Need Cleanup

Even when the collector reclaims a cycle, collection timing is not a deterministic resource-release boundary. Cycles are not the only issue to solve.

## 8. Native Memory Sits Outside GC's Scope

A process can allocate memory through native allocators, system libraries, drivers, memory mappings, or device APIs.

### 8.1. Native Allocations

A library may allocate buffers on the native heap. The managed object holds only a pointer or handle to that region. If the native allocation is not freed, GC may be unaware of how much off-heap memory is pinned.

### 8.2. Wrapper Objects

A managed wrapper can represent a native object. Collecting the wrapper does not automatically guarantee timely native resource release unless the runtime/API defines explicit ownership and cleanup.

### 8.3. Memory Mapping

Mapped files or shared memory can consume address space and OS resources. Unmap/detach via the corresponding API.

### 8.4. GPUs and Accelerators

GPU buffers, command queues, device contexts, or accelerator handles may be managed outside the managed heap. Release via device APIs and synchronize carefully with in-flight work.

### 8.5. Measure Native Memory Separately

If RSS climbs while the managed heap stays steady, inspect native allocations, mappings, thread stacks, library caches, and process/container memory accounting.

## 9. File, Socket, and Handle Leaks

File descriptors or handles are typically finite resources. Failing to close them on time can cause subsequent open operations to fail.

### 9.1. File Descriptor Leaks

Each open file left unclosed can hold a descriptor. Upon hitting process limits, new file, pipe, or socket opens can fail.

### 9.2. Socket Leaks

Unclosed sockets can hold kernel state, buffers, and connections in undesirable states. The remote peer may also keep holding resources.

### 9.3. Handle Leaks

On OSes with handle models, a process can hold handles to files, processes, events, registry objects, or devices. Track handle counts and creation/closing sites.

### 9.4. Close on Error Paths Too

Cleanup must run across success, failure, timeout, and cancellation. Closing only at the end of the happy path leaks on error paths.

### 9.5. Closing Does Not Necessarily Mean Durability

For files or storage, distinguish closing a handle, flushing buffers, and durability. If the contract demands durable data, invoke the proper synchronization operation before reporting completion.

## 10. Connection, Transaction, and External Service Resource Leaks

Resources managed by databases, brokers, or remote services can outlive objects inside the process.

### 10.1. Connection Pool Exhaustion

If callers borrow connections without returning them, available connections shrink. New requests wait or time out even when the process still has plenty of memory.

### 10.2. Long-Open Transactions

Transactions can hold locks, version snapshots, or log resources. An uncommitted/unrolled-back transaction can impact unrelated workloads.

### 10.3. Message Leases

Consumers holding leases or visibility timeouts without timely acknowledgement or release can leave messages locked, redelivered, or duplicated.

### 10.4. Remote Sessions

Sessions on external services can hold state until closed, logged out, or TTL expires. Losing a client-side reference does not automatically send a session-termination message.

### 10.5. Timeouts Do Not Automatically Free All Resources

Caller timeout only stops waiting at one layer. Underlying operations may keep running and holding connections/sockets/transactions. Propagate cancellation and cleanup across layers.

## 11. Thread, Timer, and Subscription Leaks

Not only memory and file handles can leak. Registrations and background activities also have lifecycles.

### 11.1. Thread Leaks

Threads created without terminating can hold stacks, thread-local data, handles, and execution contexts. Growing thread counts raise memory and scheduler overhead.

### 11.2. Timer Leaks

Timers or recurring scheduled tasks can hold callbacks and object graphs. If a component is destroyed without cancelling its timer, the callback can keep firing or retaining references.

### 11.3. Event Subscription Leaks

Long-lived publishers hold subscribers via callbacks. A subscriber presumed dead yet never unsubscribed keeps its entire object graph reachable.

### 11.4. Callbacks and Continuations

Task queues or futures can hold unresolved continuations. If an event never arrives or cancellation fails to drop continuations, associated state can stay pinned long-term.

### 11.5. Listener Registration

Registering handlers multiple times while removing once can leave duplicate callbacks, pin objects, and multiply processing work.

## 12. Why Does GC Not Know When Resources Have Expired in Business Terms?

GC evaluates memory reachability, not the business validity of resource ownership.

### 12.1. Request Ended Yet Object Remains Cached

A request object may lose relevance while a cache keeps it for reuse. GC cannot decide on its own that a cache entry has expired TTL or should be evicted.

### 12.2. Component Closed Yet Publisher Holds Callback

A UI or service component has been removed, yet an event publisher still holds its callback. GC sees the reference and keeps the object alive.

### 12.3. Transaction No Longer Awaited by Caller

The caller timed out, yet the server-side transaction remains open. Client-side GC cannot end a server transaction without sending protocol cleanup.

### 12.4. Locks Lack Simple Object Lifetimes

Locks or leases may belong to another system. Losing a wrapper object does not replace unlock/release calls required by contract.

### 12.5. Resources May Need Cleanup Before References Drop

A file must flush before the app reports success. A connection must return to the pool before a request finishes. These rules require explicit cleanup at exact boundaries.

## 13. Deterministic Cleanup: Releasing Resources on Time

Deterministic cleanup designs resource release at a clear point in control flow instead of waiting for a collector decision.

### 13.1. Acquire and Release in Pairs

Every resource acquisition needs a matching release path. Clearly identify which component owns the resource and who is responsible for ending ownership.

### 13.2. Scope-Bound Lifetimes

Whenever possible, bind resources to a scope: acquired upon entry and released upon exit, including on errors or cancellation.

### 13.3. Cleanup on Every Exit Path

Cleanup must handle success, errors, timeouts, cancellation, and exceptions. Use `finally`, `defer`, RAII, context managers, or equivalent mechanisms depending on runtime/platform.

### 13.4. Idempotent Cleanup

Calling cleanup multiple times should not corrupt state. Idempotent close/release operations make multi-path shutdown and error handling safer where APIs support it.

### 13.5. Ownership Transfer

If a resource transfers from component A to B, specify the exact point ownership shifts. After transfer, A should not keep closing a resource B is using.

### 13.6. Deadlined Cleanup

Closing network connections or dependencies can block. Set clear timeouts and policies so cleanup cannot hang process shutdown indefinitely.

## 14. Scope-Based Resource Management Pattern

A conceptual pattern:

~~~text
resource = acquire()
try:
    use(resource)
finally:
    release(resource)
~~~

Function names are pseudocode only, independent of any specific language.

### 14.1. Why Is `finally` or an Equivalent Mechanism Needed?

If `use(resource)` raises an error, control flow must still pass through cleanup. Releasing only at the end of the success branch leaks on mid-flight errors.

### 14.2. Multiple Resources

When opening multiple resources sequentially, clean them up in proper order—typically reverse acquisition order for nested dependencies.

### 14.3. Cleanup Can Raise Errors

Do not let a cleanup error silently mask the primary error without logging/recording. Record primary and cleanup errors separately depending on contract.

### 14.4. Async Cleanup

Some resources require asynchronous closing. Await cleanup completion or ensure ownership stays preserved until closing finishes.

### 14.5. Process Shutdown

Controlled shutdown should stop accepting new work, drain/cancel active work, release resources in order, and only then exit the process.

## 15. Ownership: Who Is Responsible for Releasing?

Resource leaks often stem from unclear ownership or uncoordinated sharing without a contract.

### 15.1. Single Owner

One component owns the resource and bears responsibility for closing it. Other components only borrow or use it for an allowed duration.

### 15.2. Borrowed References

A borrowing component must not unilaterally free a resource if ownership stays with the caller. Contracts must clarify whether the resource remains valid after the call returns.

### 15.3. Shared Ownership

If multiple components share a resource, establish reference counting, leases, an owner coordinator, or shared lifetime rules. Never let components guess when to close.

### 15.4. Ownership Transfer

APIs accepting resources may take ownership or merely borrow. Function names and docs should clarify this so caller and callee neither double-close nor both assume the other will close.

### 15.5. Ownership of External Resources

A connection pool may own physical connections while requests hold temporary leases. Requests must return leases rather than closing physical connections if the contract mandates return-to-pool.

## 16. Connection Pools and Resource Pools Do Not Automatically Eliminate Leaks

Pools reuse resources to cut creation/teardown overhead, yet pools must manage leases and capacity.

### 16.1. Borrow/Return

Each borrow must return exactly once. If a caller forgets to return, the pool loses capacity even while physical connections remain open.

### 16.2. Pool Size Is Not Active Usage

Distinguish total resources in the pool, active leases, idle resources, pending borrowers, and resources being created or destroyed.

### 16.3. Leak Detection

Pools can record lease durations and warn when borrowers hold leases unusually long. Combine with stack/operation IDs to locate unreturned borrows.

### 16.4. Pools Can Mask Leaks

If a pool spawns extra connections when borrowers fail to return them, leaks may appear as rising connection counts rather than immediate pool exhaustion. Capping pool size and tracking active counts helps expose leaks.

### 16.5. Eviction and Idle Timeouts

A pool can close idle resources after long inactivity, yet eviction cannot safely reclaim a lease marked active unless ownership is handled safely.

## 17. Caches and Object Retention

Caches intentionally keep objects reachable, yet require policies to avoid unbounded growth.

### 17.1. Capacity

Cap by entry count, estimated bytes, or resource cost. Capping entry count alone may be insufficient if entry sizes vary widely.

### 17.2. TTL

Time-to-live defines how long an entry remains valid. Know whether TTL is checked on read, via background eviction, or both.

### 17.3. Eviction

Eviction removes entries by policies such as LRU, LFU, or custom rules. Balance memory, hit rate, and recomputation cost.

### 17.4. Weak References

Weak references allow GC to collect objects when no strong references remain. Useful for certain caches/registries, yet no replacement for capacity caps, TTL, or external resource cleanup.

### 17.5. Weak References Do Not Guarantee Immediate Resource Release

Objects may be collected at nondeterministic times. If objects own files, sockets, or connections, deterministic cleanup is still required.

### 17.6. Key Cardinality

Cache keys generated from user IDs, URLs, or unbounded inputs can grow cardinality endlessly. Monitor new key rates and entry age distributions.

## 18. Cancellation, Timeouts, and Cleanup

Timeouts and cancellation take effect only if execution layers cooperate to handle them.

### 18.1. Caller Timeout Does Not Stop Operations Automatically

The caller may stop waiting while workers or remote services keep running. Propagate cancellation tokens, cancel messages, or corresponding protocol signals.

### 18.2. Cancellation Must Cross Dependencies

If a task waits on a database or network, cancellation must abort/cancel the underlying operation and release connections/leases. Merely flagging a task cancelled in memory may not suffice.

### 18.3. Cleanup on Cancellation

When cancellation occurs, release locks, permits, buffers, subscriptions, and temporary files per contract. Do not free resources while child operations still access them.

### 18.4. Timeouts and Leases

Expiring leases let resources return to allocatable state when an owner loses contact. However, the old owner might still be running; use fencing tokens or generations to block stale writes.

### 18.5. Retries Do Not Replace Cleanup

Retrying an operation without releasing resources from the prior attempt can multiply connections, buffers, or transactions. Each attempt needs its own clean lifecycle.

## 19. GC Pauses, Memory Pressure, and Resource Leaks Are Three Different Issues

GC and resource leaks can interact, yet should not be collapsed into one concept.

### 19.1. GC Pauses

The collector pauses or slows part of execution to manage the heap. Signs include pause times, allocation stalls, or latency spikes.

### 19.2. Memory Pressure

The OS or runtime experiences tight memory, leading to reclaim, paging, frequent GC, or allocation failures.

### 19.3. Resource Leaks

A resource leak is a resource not released per its lifecycle. It can exist even with near-zero GC pauses.

### 19.4. GC Can Expose Resource Leaks

When wrapper objects stay held long-term or finalizer backlogs grow, external resources can accumulate. Yet raising GC frequency does not fix flawed ownership or cleanup.

### 19.5. Forcing GC Is Not a Leak Fix

Forcing GC can shrink the heap if garbage exists, yet cannot collect reachable objects or replace explicit close/rollback/unsubscribe calls. Using forced GC as remediation usually only masks symptoms.

## 20. Signs of Resource Leaks

Trends worth investigating:

- File descriptor/handle counts rising over time.
- Active connections climbing while concurrent requests do not rise correspondingly.
- Pending pool borrowers increasing while connections go unreturned.
- Thread/timer/subscription counts climbing after component creation and destruction cycles.
- Native memory/RSS climbing while the managed heap stays steady.
- Transaction or lock ages growing abnormally.
- Resource usage failing to drop after workloads or components finish.

### 20.1. Compare Against Baselines

Record resource usage at idle, post-startup, under steady load, and post-load. Baselines distinguish normal pools/caches from abnormal accumulation.

### 20.2. Measure Creation and Release

Where possible, count resource creations, acquisitions, releases, and closes. A widening gap between acquire and release is a direct clue.

### 20.3. Measure Resource Age

Long-lived resources can be valid, such as idle pooled connections. Classify by state and lease duration rather than alerting purely on absolute age.

### 20.4. Correlate with Workload

Compare resource counts against request rate, active jobs, cache entries, process uptime, and deployment events.

## 21. Observability and Investigation Tools

Each resource class needs suitable metrics or tools.

| Resource | What to observe | Deeper evidence |
| --- | --- | --- |
| Managed heap | Heap size, allocation rate, GC activity | Heap snapshots, object retention paths |
| Native memory | RSS, private bytes, allocator statistics | Native allocation profiles, memory maps |
| Files/handles | Open descriptor/handle counts | Handle inventories, open/close traces |
| Sockets | Connection states/counts, socket ages | Network socket tables, connection traces |
| Database connections | Active/idle/pending counts, lease durations | Pool diagnostics, borrower stacks |
| Threads | Thread counts, creation rates, states | Thread dumps, creation stacks |
| Timers/subscriptions | Registered/active counts | Registration ownership and lifecycle logs |
| Transactions/locks | Active counts, ages, waiters | Database/session diagnostics, lock graphs |
| GPU/device resources | Device memory and active handles | Device/runtime profilers |

### 21.1. Heap Snapshots

Heap snapshots reveal growing object types and retaining reference paths. They do not by themselves explain native allocations or external server resources.

### 21.2. Native Memory Profiles

Native profilers or allocator statistics help locate off-heap allocation sites. Match symbols and builds accurately.

### 21.3. Open-Handle Inventories

Listings of open files/sockets/handles reveal repeating patterns or unclosed files.

### 21.4. Ownership Tracing

Recording operation IDs, owner IDs, acquire times, and release times pinpoints which component holds resources too long.

### 21.5. Telemetry Overhead

Overly detailed instrumentation can add allocations, locks, or I/O. Choose sampling and cardinality carefully.

## 22. Designing APIs So Cleanup Is Hard to Forget

Good APIs clarify ownership and help callers use resources safely.

### 22.1. Clear Resource Scopes

APIs can return scopes or leases that callers must close. Documentation should state whether resources close or return to a pool when the scope exits.

### 22.2. Clear Naming

Names like acquire/borrow/open and release/return/close should reflect semantics. Closing a physical connection differs from returning a pooled connection.

### 22.3. Do Not Hide Ownership

Functions accepting resources must specify whether they take ownership, borrow temporarily, or copy. Ambiguous ownership often causes double-closes or leaks.

### 22.4. Structured Concurrency

Grouping child tasks inside a scope lets parents know when work finishes or cancels. When the scope exits, child tasks must join/cancel per policy before related resources are freed.

### 22.5. Automatic Scope-Based Cleanup

Context managers, RAII, `defer`, or structured resource scopes automatically invoke cleanup upon leaving scope. This is control-flow deterministic cleanup, unlike waiting for GC.

## 23. When Can You Rely on GC?

GC fits managed memory for objects that do not require a business-timed release action.

### 23.1. Pure Data Objects

Objects holding application data without owning off-heap resources generally fit automatic memory management well.

### 23.2. Short-Lived Object Graphs

Temporary objects used inside a single computation without long-lived references can be reclaimed by GC once unreachable.

### 23.3. GC Does Not Replace Ownership for Resource-Owning Objects

If an object owns files, sockets, native buffers, or external sessions, define explicit cleanup. GC is only an added memory-management layer.

### 23.4. Finalizers Are Only Fallbacks

If the runtime has finalizers or fallback cleanup hooks, use them as safety nets for occasional missed cleanups, never as the primary path.

### 23.5. Read Runtime/API Contracts

Not every runtime shares identical semantics for finalizers, weak references, deterministic disposal, or shutdown. Rely on the specific platform contract.

## 24. Workflow for Investigating a Resource Leak

An applicable workflow:

1. Identify which resource is growing or exhausting.
2. Record baselines and resource limits.
3. Measure creation/acquisition and release/close rates.
4. Reproduce with a defined workload.
5. Wait for the workload to finish and check whether resources return to baseline.
6. Classify whether the resource is managed by the managed heap, native allocator, OS, or external service.
7. Locate the owner, allocation site, or reference path.
8. Inspect error, timeout, cancellation, and shutdown paths.
9. Identify the proper release API/contract.
10. Fix ownership or cleanup.
11. Re-run across multiple cycles and verify trends.
12. Add metrics/alerts to catch regressions.

### 24.1. Do Not Just Raise Limits

Increasing file descriptor limits or connection pool sizes delays failure without fixing the leak. Raise capacity only when legitimate workloads truly need more resources.

### 24.2. Do Not Just Trigger GC More Often

If objects stay reachable or resources need explicit closing, forcing GC fixes nothing. Focus on ownership and release.

### 24.3. Do Not Just Restart Periodically

Restarts release process-lifetime resources yet can hide leaks and disrupt in-flight work. Identify root causes and recovery semantics.

## 25. Example: Leaked File Handles

A worker reads many files yet closes a file only when processing succeeds.

### 25.1. Symptoms

After several batches, open handle counts climb. Opening new files begins failing even though the managed heap barely grows.

### 25.2. Why Does GC Not Solve It?

File wrappers may stay reachable in error collections or depend on finalizers for cleanup. Even when wrappers become unreachable, finalizers are not guaranteed to run before handle limits hit.

### 25.3. Fix

Place files inside resource scopes and guarantee closing across success, error, and cancellation paths. If durability is needed, flush per contract before reporting completion.

### 25.4. Verification

Run workloads mixing valid and failing files. Open handle counts must return to baseline after each batch without climbing across repetitions.

## 26. Example: Database Connections Held Too Long

A service borrows a pooled connection per request, yet one exception branch forgets to return the lease.

### 26.1. Symptoms

Active connections climb, idle connections fall, and pending borrowers plus request latencies rise. The process stays alive and the heap may stay flat.

### 26.2. Why Does GC Not Solve It?

The pool can track connections and lease state; request wrappers may stay reachable through tasks or logging contexts. Even if objects get collected, return-to-pool does not necessarily happen on time.

### 26.3. Fix

Manage leases by scope, return on every exit path, cap lease duration, and log borrower identities. Distinguish returning to the pool from closing physical connections.

### 26.4. Verification

Inject errors mid-request and inspect active/idle/pending counts afterward. The pool must recover capacity after errors and cancellations.

## 27. Example: Event Subscriptions Keeping Objects Alive

A component registers a callback with a long-lived publisher. The component closes without unsubscribing.

### 27.1. Symptoms

Callback counts grow, stale components keep receiving events, or object counts fail to drop after repeatedly opening/closing screens.

### 27.2. Why Does GC Not Solve It?

The publisher holds the callback; the callback holds the component. The object graph stays reachable from the publisher so GC cannot collect it.

### 27.3. Fix

Store registration handles and unsubscribe when components terminate. If subscriptions belong to a scope, scope disposal should automatically cancel registrations.

### 27.4. Verification

Repeat many component create/destroy cycles. Subscriber counts and retained objects must return to baseline; closed components receive no callbacks.

## 28. Common Misconceptions

**Misconception 1 — "With GC, memory leaks are impossible."**  
Objects no longer needed yet still reachable can be held indefinitely.

**Misconception 2 — "GC will close all files and sockets."**  
Files/sockets require API cleanup; collecting wrappers is not timely closing.

**Misconception 3 — "Finalizers always run before process exit."**  
Crashes, forced termination, and shutdown policies can skip cleanup hooks.

**Misconception 4 — "Once an object is unreachable, its resources release immediately."**  
GC and finalizers can be deferred; resources can exhaust before cleanup runs.

**Misconception 5 — "A stable heap means no leaks."**  
Native memory, handles, sockets, threads, and external resources can leak outside the managed heap.

**Misconception 6 — "Tracing GC cannot collect object cycles."**  
Tracing GC can collect unreachable cycles; cycles still leak if connected to a root.

**Misconception 7 — "Weak references solve all cache leaks."**  
Weak references do not replace capacity caps, TTL, eviction, or deterministic resource cleanup.

**Misconception 8 — "Caller timeout means the operation stopped."**  
Workers or remote services can keep running and holding resources unless cancellation propagates.

**Misconception 9 — "Connection pools handle all connection leaks automatically."**  
Pools cannot safely reclaim leases still marked active; ownership and leak detection are required.

**Misconception 10 — "Raising resource limits fixes leaks."**  
Raising limits only postpones exhaustion if resources continue accumulating.

**Misconception 11 — "Running GC more frequently fixes resource leaks."**  
GC cannot free reachable objects and does not replace close/rollback/unsubscribe operations.

**Misconception 12 — "Periodic restarts are enough."**  
Restarts mask leaks without fixing ownership and can interrupt active work.

## 29. Knowledge Self-Check

### Scenario A: Stable Heap, Rising File Handles

A process has a nearly flat heap, yet file descriptor counts rise with every batch. Can GC solve this?

**Hint:** Do not rely on GC. Inspect open/close pairs, error paths, and file resource scopes.

### Scenario B: Unused Object Held by Cache

An object is no longer used yet sits inside a global cache. Can GC collect it?

**Hint:** No, if the object remains reachable. Apply appropriate capacity, TTL, or eviction.

### Scenario C: Finalizer Runs Late

A socket wrapper is unreachable, yet socket counts hit the limit before the finalizer runs. What is the lesson?

**Hint:** Finalizers do not guarantee timely cleanup; close sockets explicitly at ownership boundaries.

### Scenario D: Native Memory Grows

The managed heap stays flat while RSS climbs steadily. What should be inspected?

**Hint:** Native allocations, memory mappings, buffers, thread stacks, drivers, or off-heap memory accounting.

### Scenario E: Connection Pool Exhausted

Requests time out, active leases climb, and idle connections fall. The process stays live. What are possible causes?

**Hint:** Connection leases are not returned, transactions stay open too long, or dependencies fail to finish. Inspect acquire/release pairs and borrower ages.

### Scenario F: Event Subscribers Grow

Each component open adds a new subscriber; on close, the count stays unchanged. What is retained?

**Hint:** The publisher holds callbacks and object graphs. Unsubscribe when the component terminates.

### Scenario G: Timeout Yet Worker Keeps Running

The caller times out while the underlying operation keeps running. How should resources be handled?

**Hint:** Propagate cancellation to dependencies, wait for or confirm operation termination, then clean up resources per ownership.

### Scenario H: Pool Auto-Expands Capacity

The pool creates extra physical connections to compensate for unreturned leases. Can this be considered normal?

**Hint:** No, if active leases rise abnormally. The pool may be masking a leak; cap capacity and monitor lease durations.

## 30. Core Takeaways

**GC manages memory according to runtime rules; it does not understand all resource lifecycles and does not replace explicit ownership or cleanup.**

- GC typically reclaims managed objects once unreachable; objects still referenced despite losing usefulness can remain pinned.
- Unreachable does not mean immediately collected; GC timing depends on the runtime and memory pressure.
- Managed memory leaks, native memory leaks, OS resource leaks, and external resource leaks are distinct problems.
- Files, sockets, connections, transactions, locks, timers, subscriptions, and device resources require release per their own contracts.
- Finalizers or GC-driven cleanup callbacks are not guaranteed to run on time, succeed, or execute before process termination.
- Tracing GC can collect unreachable cycles, yet cycles remain pinned if any reference path reaches a root.
- Native memory and off-heap resources require dedicated observability tools.
- Deterministic cleanup uses clear ownership, paired acquire/release, scopes, `finally`/RAII/`defer`, or equivalent mechanisms.
- Connection pools, caches, weak references, timeouts, and cancellation all require policies; no single mechanism eliminates all leaks automatically.
- Monitor resource creation/release, counts, ages, owners, and post-workload trends to confirm leaks.
- GC pauses, memory pressure, and resource leaks are related yet not synonymous.
- Restarts or raising limits can soften immediate impact, yet root ownership and cleanup bugs must be fixed.

Reliable runtime design must answer **who owns each resource, when ownership ends, and which operation releases it**. GC assists with memory management, while programs must manage other resource lifecycles according to their contracts. This principle applies to programs and software runtimes in general, independent of programming language.
