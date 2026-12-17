# Data Lifetime and Accessibility Scope

## Learning Objectives

In the **Memory Lifecycle** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages**, this lesson helps you:

1. Distinguish data **lifetime** from name scope, visibility, and accessibility.
2. Describe the stages in which data is created, initialized, used, invalidated, and its memory region is reclaimed/reused.
3. Identify common lifetime patterns: per-call, per-task/thread, per-process, per-runtime, and persistent storage.
4. Understand the roles of ownership, references, handles, and memory reclamation mechanisms.
5. Analyze expired-data access bugs, memory leaks, over-retention, and unsafe concurrent access.
6. Design appropriate ownership and lifetime boundaries so data remains accessible while valid and is released when no longer needed.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not tied to a single programming language. Terms such as stack, heap, garbage collection, ownership, or reference are used to describe common mechanisms; it is not assumed that every runtime includes all of those components or uses the same memory management model.

## 1. Why Care About Data Lifetime?

A program does not only need to know where data resides, but also **how long the data remains valid and who is allowed to use it**. An address may still lie within an allocated memory region even after the data there has reached the end of its lifetime; conversely, a value may continue to exist in memory after its original variable name is no longer visible.

For example:

- A temporary variable is needed only while handling a single request.
- A configuration must exist throughout the lifetime of a running process.
- A cache may outlive a single request, but must be removed when it expires.
- Data shared across multiple threads must remain valid until all parties stop accessing it.
- A result that must survive across restarts must be stored in a file or database, rather than kept solely in RAM.

If lifetimes are not clearly defined, a program can encounter the following issues:

- **Use-after-free:** accessing data after the memory region or object has been reclaimed.
- **Dangling reference/pointer:** retaining a reference to an object that is no longer valid.
- **Memory leak:** data is no longer needed, yet its memory region is not reclaimed.
- **Premature release:** releasing data while tasks are still using it.
- **Unbounded retention:** keeping valid data for too long, causing memory usage to grow over time.
- **Race condition:** multiple tasks concurrently accessing or modifying data without appropriate synchronization rules.

To analyze these accurately, four questions must be separated: **does the data exist, is its name visible, can the caller access it, and is that access still valid?**

## 2. Four Commonly Confused Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Lifetime** | During what interval does the data/object remain validly in existence? | An object is created when a session opens and expires when the session closes |
| **Scope** | From which locations in code or program structure can this name be referenced? | A local name can only be used inside a processing block |
| **Visibility** | Which components can observe the name, symbol, or data according to access rules? | A data field is only exposed within a module |
| **Accessibility** | Does a party have a valid mechanism and permission to read/write the data? | A task holds a valid handle and is permitted to read the buffer |

These concepts are related, but they do not replace one another.

### Example: Variable Name Leaves Scope While Data Still Exists

~~~text
function process():
    create data D
    store a valid_reference_to D in a long_lived_ownership_region
    end function
~~~

The local name D may no longer be in scope after the function ends. However, if the memory management mechanism allows the object to continue existing and the reference remains valid, the data can still be accessed through the other reference path.

Conversely, a global name may always be visible in code, yet the object it points to may have already been freed or not yet properly initialized. **A name still being visible does not guarantee the data is still valid.**

### Example: Memory Region Still Exists While Object Has Expired

An allocator may reclaim a memory block without immediately overwriting the old bytes. The old address may still be readable at the hardware level, yet the program no longer has the right to use the old object under the runtime's contract. Accidentally reading the old value **does not prove the reference is still valid**.

## 3. General Data Lifecycle

A commonly used conceptual model:

~~~mermaid
stateDiagram-v2
    [*] --> NonExistent
    NonExistent --> Allocating: request storage region
    Allocating --> Allocated: memory region obtained
    Allocated --> Initialized: set valid value/state
    Initialized --> InUse: read/write per contract
    InUse --> NoLongerNeeded: work/session ends
    NoLongerNeeded --> PendingReclamation: no users remain
    PendingReclamation --> Reclaimed: manager reclaims memory
    Reclaimed --> Reused: allocator reuses region
    Reused --> Allocating
~~~

This diagram describes a **conceptual lifecycle**, not a mandatory sequence for every runtime. Some systems allocate and initialize in a single operation; some regions have fixed lifetimes; a GC may reclaim after a delay; an arena may reclaim an entire region at once.

Key milestones:

1. **Allocation:** reserving a storage region or resource for a specific purpose.
2. **Initialization:** establishing values and state so the object can be validly used.
3. **Use:** reading, writing, passing, or sharing data within permitted bounds.
4. **End of lifetime:** the object is no longer used as a valid object under the system's contract.
5. **Reclamation:** the manager returns the memory/resource to a re-allocatable state.
6. **Reuse:** the memory region can be allocated to another object.

**End of lifetime and memory reclamation do not necessarily happen at the same time.** An object may have logically expired while the manager has not yet reclaimed its memory; conversely, once the region has been reclaimed, old references are no longer valid even if the old bytes have not been overwritten.

## 4. Common Lifetime Scopes

Systems typically organize data according to how long it needs to exist:

| Scope | During what interval does the data exist? | Example |
| --- | --- | --- |
| **Per-expression / operation** | During the execution of a short processing step | Intermediate values, temporary buffers |
| **Per-call / stack frame** | From when a call starts until that call ends, if the implementation uses per-call storage | Local variables, computation state |
| **Per-task / request** | From when work is received until it completes or is canceled | Request context, processing buffer |
| **Per-thread** | Tied to the lifecycle or private state of a single thread | Thread-local state |
| **Per-session** | From when a session is created until it closes or expires | User state, transaction data |
| **Per-module / runtime instance** | From when the module/runtime is initialized until it is closed or unloaded | Shared caches, coordination structures |
| **Per-process** | For as long as the process exists | Configuration, process-wide state |
| **Per-system / persistent storage** | Across multiple runs, potentially across restarts | Files, databases, on-device data |

These are design scopes, not a list of standard data types. An object may be created inside a task and have its ownership transferred to a session; a process's data may be written to a file to outlive the process.

### Stack and Heap Are Only Common Implementation Strategies

Two common terms:

- **Stack:** a storage region typically used for call information, execution state, and certain data whose lifetime is tied to a call.
- **Heap:** a storage region typically used for dynamically allocated data whose lifetime does not necessarily match a single function call.

Do not equate:

- Local variables with the stack in all cases; a compiler/runtime may place values in registers, optimize them away completely, or store them differently.
- Heap data with data that lives until process exit; heap memory may be reclaimed via free, GC, reference counting, arenas, or other mechanisms.
- The stack with a logical scope; data can escape a function scope if copied, ownership-transferred, or stored in another region.

What matters is the **lifetime contract**, not the physical region name where the data is stored.

## 5. Scope Alone Does Not Determine Lifetime

Scope usually describes where a name or binding can be referenced. Lifetime describes how long data/an object exists validly. Several relationships exist:

| Situation | Scope | Lifetime |
| --- | --- | --- |
| Regular local variable tied to a call | Narrow within function/block | Typically ends with the call or per runtime rules |
| Object created in a function and ownership transferred outward | Original creation name is narrow | Object may outlive the function |
| Global or module-level data | Name may be visible in many places | Typically lives per module/process, though it can be reset or unloaded |
| Handle existing only within a block | Narrow name scope | The resource represented by the handle may live longer if the handle is copied/delegated |
| Data in a file | No program variable scope | May persist after the process and machine shut down, depending on storage |

For example, a function creates a buffer and returns a handle to the caller:

~~~text
function create_buffer():
    buffer = allocate_memory()
    initialize(buffer)
    return handle(buffer)

function process():
    h = create_buffer()
    use(h)
    transfer_handle_to_new_owner(h)
~~~

After `create_buffer` finishes, the local name `buffer` is no longer in scope. However, if the handle is transferred according to the rules, the data region may still have a valid lifetime. If the handle is merely a borrowed pointer with no authority to extend lifetime, retaining it can become a bug.

## 6. Initialization and Data Validity

Having a memory region allocated does not mean its contents are ready to be read. A memory region may be:

- Uninitialized (no value set).
- Zeroed or set to default values per contract.
- Partially initialized.
- Currently in the middle of initialization.
- Fully initialized and ready for use.
- Closed or expired.

A simple state model:

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: begin setup
    Initializing --> Ready: checks succeed
    Initializing --> Failed: error occurs
    Failed --> Initializing: controlled retry
    Ready --> Expired: end of lifetime
    Expired --> Reclaimed: reclaim storage
~~~

If multiple tasks can observe an object during initialization, reading an incomplete state must be prevented. References can be published only after initialization completes, or explicit synchronization and state tracking can be used.

**Defaulting to zero does not mean an object is business-valid.** A connection structure whose fields are all zero is not necessarily connected; a record with full memory space whose version/length has not been validated cannot yet be used safely.

## 7. Ownership: Who Is Responsible for Keeping and Ending Lifetime?

**Ownership** answers who is responsible for ensuring data/resources remain valid while needed, and who is responsible for ending their lifetime or reclaiming them.

Several common models:

| Model | Lifetime Responsibility | Key Considerations |
| --- | --- | --- |
| **Single owner** | One component holds clear ownership and is responsible for closing/freeing | Simple, easy to trace; transfer rules must be defined |
| **Shared ownership** | Multiple parties jointly hold ownership; reclaimed when no owners remain per rules | Easy to retain data longer than intended; can create reference cycles |
| **Borrowed reference** | User borrows access rights but must not end the data's lifetime itself | Owner must outlive all borrows |
| **Arena/region ownership** | A region or group of objects is reclaimed together | Efficient when lifetimes align in groups; difficult if an object needs to live longer |
| **Runtime-managed / GC** | Runtime determines whether objects remain reachable and reclaims per policy | No manual per-object deallocation needed, yet data can still be retained too long |
| **External owner** | OS, service, device, or data store manages the resource | Application must follow close/release APIs and handle external system errors |

Ownership does not have to be a syntactic language feature. A system can enforce ownership through API conventions, handles, reference counting, object registries, or module design.

### The Owner's Lifetime Must Cover the Usage Period

A safe rule:

> A data user must not continue accessing data after the owner ends its lifetime or reclaims the resource.

If task A borrows a buffer from request R, then R must remain alive for the entire duration A uses the buffer. If A runs asynchronously after the handler finishes, ownership must be transferred, data copied, or a mechanism ensuring a longer lifetime must be used.

## 8. Ways to Manage and Reclaim Memory

There is no single reclamation mechanism for every runtime.

| Mechanism | How It Works | Advantages | Risks / Costs |
| --- | --- | --- | --- |
| **Manual allocation/release** | Component requests allocation and explicitly calls release | Timing control; can suit resource-constrained systems | Forgotten free, double free, premature free |
| **Garbage collection** | Runtime tracks reachability from roots and reclaims unreachable objects | Eliminates many manual deallocation errors | Pause/CPU/memory overhead; data stays alive while reachable |
| **Reference counting** | Tracks number of owners/references; reclaims when count reaches 0 | Lifetime can end relatively early and predictably | Reference cycles, counter update cost, multithreaded contention |
| **Ownership/borrowing discipline** | Design rules or type system restricts who owns and borrows data | Can detect lifetime bugs early | Requires clear design/transfer; may increase model complexity |
| **Arena/region allocator** | Allocates many objects in one region, reclaims entire region at once | Fast allocation, bulk reclamation | Objects outliving the region cannot hold valid references |
| **Pool allocator** | Reuses blocks of matching size/type | Reduces repeated allocation overhead | Must manage block state, double return, and pool limits |

### Reachability and Garbage Collection

In a runtime with tracing GC, an object is typically considered still needed if it can be reached from **roots** such as active stacks, runtime-recognized registers, global variables, or registered handles. The GC can reclaim objects that are no longer reachable.

That does not mean the GC knows whether data is still useful for business logic. For example, if a cache still keeps all objects in a global map, they remain reachable even when no request needs them anymore. This is **retention** or a logical leak; the GC cannot guess that the application wants to clear the cache.

### Reference Counting and Cycles

If A holds a reference to B and B holds a reference to A, both can keep each other's reference counts above 0 even when no external party needs them. Pure reference counting systems may fail to reclaim such cycles. Some runtimes combine cycle collectors, weak references, or ownership rules to address this.

## 9. References, Handles, and Pointers Are Not Lifetimes

A **reference**, **pointer**, or **handle** is a way to locate or access an object/resource. It does not automatically prove that the object is still alive.

| Mechanism | What It Provides | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Raw pointer/address** | Memory region address | Object still exists, valid access rights, not reused |
| **Managed/checked reference** | Access following runtime/language rules | All non-memory resources have been closed on time |
| **Handle/ID** | Indirect identifier for system resource lookup | Handle is not stale or ID not reused if lacking generation/check |
| **Weak reference** | Observes object without keeping it alive under shared ownership/GC rules | Object still exists at time of use; must check/upgrade to strong reference |
| **Borrowed view/slice** | Access to part of data owned by another party | Owner lives long enough or buffer is not modified/moved |

### Dangling Reference

A reference becomes **dangling** when the object has reached the end of its lifetime or the memory has been reclaimed/reused while the reference is still retained. Dereferencing it can cause crashes, reading unrelated data, or corrupting program state.

### Handle Reuse and Generation

A system managing objects by ID may reuse IDs after old resources are closed. If a party keeps an old ID and that ID is assigned to a new resource, accessing the wrong resource can occur. One way to reduce this risk is using a **generation counter**: the handle contains both slot and generation; when a slot is reused, the generation increments so old handles are detected as stale.

## 10. Common Lifetime Bugs

| Bug | Description | Possible Consequences |
| --- | --- | --- |
| **Use-after-free** | Accessing an object after it has been freed | Crash, reading/writing wrong memory, security vulnerabilities |
| **Dangling pointer/reference** | Reference remains while object is no longer valid | Undefined behavior or access faults depending on platform |
| **Double free / double release** | Reclaiming the same resource multiple times | Allocator corruption, crash, or corrupting other resources |
| **Memory leak** | Memory no longer useful is not reclaimed | Memory growth, eventual resource exhaustion |
| **Retention leak** | Object stays reachable via cache/list/registry though no longer needed | GC does not reclaim; memory grows steadily |
| **Premature release** | Owner closes data while another party is still using it | Race, crash, wrong results |
| **Uninitialized read** | Reading data before a valid value is set | Undefined results, leaking old data, or logic bugs |
| **Stale handle** | Handle points to a closed resource or a reused slot | Operating on the wrong resource |
| **Data race** | Multiple tasks access shared data with writes lacking required synchronization | Inconsistent results, hard-to-reproduce bugs |

### Use-After-Free Example

~~~text
buffer = allocate()
initialize(buffer)
free(buffer)
read(buffer)  // wrong: lifetime has ended
~~~

The buffer address may still remain in the variable, but that address value no longer carries permission to access the old object. Setting it to null after freeing can prevent some accidental uses through that same variable, but it does not fix other aliases that still hold the old address.

### Premature Release Example with Asynchronous Work

~~~text
handle_request(request):
    buffer = read_data(request)
    submit_background_task(buffer)
    end_request()
    free(buffer)

background_task(buffer):
    process(buffer)  // may access buffer after it has been freed
~~~

The bug lies in the background task borrowing `buffer` without a lifetime guarantee after the request ends. Fixes depend on the system:

- Copy the needed data for the background task.
- Transfer ownership of `buffer` to the background task.
- Use shared ownership or a handle with an explicit lifetime.
- Wait for the task to complete before freeing, if requirements permit.

## 11. Lifetime in a Multithreaded Environment

In a multithreaded system, data can be accessed by multiple tasks simultaneously. Two concerns must be handled separately:

1. **Lifetime safety:** does the object stay alive throughout the entire duration of use?
2. **Concurrency safety:** do concurrent reads/writes obey synchronization and consistency rules?

Keeping an object alive long enough does not automatically prevent data races. Holding a lock while freeing an object that another thread is still using is also unsafe.

~~~mermaid
flowchart TD
    A["Owner creates data D"] --> B["Publish D to Thread 1 and Thread 2"]
    B --> C["Thread 1 reads/writes D"]
    B --> E["Thread 2 reads/writes D"]
    C --> F["Both confirm end of use"]
    E --> F
    F --> G["Owner reclaims D"]
~~~

The diagram shows the desired lifetime ordering: the owner only reclaims after all users have finished. In practice, the system needs a protocol to know that moment, such as thread join, reference count, lock, barrier, task completion, or epoch-based reclamation.

### Common Coordination Mechanisms

- **Join/wait:** wait for a thread or task to complete before reclaiming the data it uses.
- **Reference counting:** each party holds an ownership reference; reclaim when no owners remain per rules.
- **Lock/mutex:** protects access and can also protect checking a handle then using it; avoid returning pointers outside the lock scope if lifetime is not preserved.
- **Read-copy-update (RCU)/epoch:** defers reclamation until no readers from the old phase remain.
- **Hazard pointer:** readers publish which object they are using so the reclaimer knows not to free it yet.
- **Message passing:** transfers a copy or ownership via messages instead of sharing mutable state.

These mechanisms carry different costs and limitations. Do not choose by technique name alone; evaluate workload, reader/writer ratio, latency requirements, and recoverability.

## 12. Data Lifetime In-Process and Out-of-Process

Not all data resides in the RAM of a single process:

| Storage Location | Typical Lifetime | Access Mechanism |
| --- | --- | --- |
| Process stack/heap | Tied to thread, owner, runtime, or process rules | Virtual addresses inside the process |
| Shared memory / file mapping | Can be mapped by multiple processes; object exists per shared region/file and OS mechanisms | Mapping address/offset and synchronization protocol |
| Files on a filesystem | Can survive after the process terminates | File handle/path and access permissions |
| Databases | Per transaction, record, and retention policy | Query/API/connection |
| External services | Tied to that service's lifecycle and state | Network/API/identifier |
| Device / firmware storage | Tied to device storage mechanisms and power | Driver, register, protocol, or dedicated API |

**Lifetime in RAM does not equal the lifetime of information.** When a process exits, the OS may reclaim the process's private memory, while data already written to a file or successfully sent to an external service may still persist. Conversely, a process keeping a copy in RAM does not guarantee the data will survive a restart.

### Shared Memory Does Not Automatically Have System-Wide Lifetime

A shared memory region can be mapped by multiple processes, but it is necessary to know:

- Who creates and who has authority to delete the shared object?
- What condition indicates no processes are using it anymore?
- If the process that created the region crashes, who cleans up?
- Does the data structure have versioning and recovery rules?
- Do handles or offsets remain valid after remapping?

Without an ownership protocol, a shared region may be deleted too early or persist indefinitely after no users remain.

## 13. Resource Lifetime Differs from Memory Lifetime

An in-memory object can represent an external resource: a file handle, socket, system lock, GPU buffer, device, transaction, or connection. Reclaiming the object's memory does not always mean the external resource is properly closed.

For example:

- A socket wrapper's memory is reclaimed by GC, yet the socket still needs to be closed via its API.
- A file handle remains open even though the object holding it is no longer used.
- A GPU buffer has its own lifecycle and synchronization mechanism.
- A transaction needs commit/rollback before ending.

Patterns such as **RAII**, scope guards, `defer`, `using`, or `try/finally` are common ways to tie resource closing to a lifetime boundary. Exact names and semantics depend on the language/runtime.

A useful principle: **manage external resource lifetimes explicitly**, rather than relying on when GC runs. If closing a resource can fail, handle the close error and record the appropriate state.

## 14. Data Living Too Short or Too Long

### Too Short (Lifetime Shorter Than Needed)

Data is freed or expires before all users finish. Examples:

- A background task holds a reference to a buffer belonging to a completed request.
- A callback is registered, yet the owner object has been unloaded.
- A thread keeps using data after its thread-local context has been cleaned up.

**How to handle:** extend the lifetime to the proper scope, transfer ownership, copy the data, or synchronize work completion before reclamation.

### Too Long (Lifetime Longer Than Needed)

Data continues to be retained even though nobody needs it anymore. Examples:

- A cache without a capacity limit or eviction policy.
- A listener/callback holds a strong reference to an object that has already left the screen.
- A registry retains completed tasks or sessions.
- A thread-local cache retains data after the workload changes.

**How to handle:** define the owner, expiration, capacity limit, eviction policy, and cleanup step. Weak references can help avoid keeping certain objects alive, but object existence must be checked before use.

### Lifetime and Caching

Caches often require multiple policies at once:

- **Expiration/TTL:** data is considered expired after a duration.
- **Eviction:** selecting data to remove when reaching capacity limits.
- **Invalidation:** removing or updating entries when the source data changes.
- **Ownership:** who has authority to close or clear the cache.
- **Concurrency:** handling when one task reads while another deletes/refreshes.

TTL expiration does not necessarily free memory immediately; a cache might only mark entries stale and wait for the next access or cleanup cycle. Distinguish **logical expiration** from **physical reclamation**.

## 15. A Method for Designing Clear Lifetimes

For each important kind of data, answer:

1. **Who creates the data?** Which component is responsible for allocation and initialization?
2. **Who owns the data?** A single owner, multiple owners, the runtime, or an external system?
3. **Who can access it?** Which threads, tasks, modules, processes, or services hold valid handles?
4. **What is the usage scope?** An expression, request, session, process, or long-term?
5. **What is the termination condition?** Task completion, session close, timeout, module unload, or process exit?
6. **How do we know no readers remain?** Join, reference count, lock, epoch, completion signal, or another mechanism?
7. **Who reclaims it?** Owner, allocator, GC, OS, service, or device?
8. **What happens on a crash?** Should data be recovered, partially deleted, or reconciled?

### Lifetime Contract Table

| Data | Owner | Users | Desired Lifetime | Termination Mechanism |
| --- | --- | --- | --- | --- |
| Temporary request buffer | Handler or task | Request processing steps | From creation until final step completes | Reclaim after no borrowing tasks remain |
| Shared configuration | Process/runtime | Many requests | From startup to shutdown or reload | Replace by version, wait for old readers to finish |
| Session cache | Session/cache manager | Requests within session | Until TTL, logout, or eviction | Invalidate and reclaim when safe |
| Thread-local state | Thread/runtime | Owning thread | Tied to thread or context lifecycle | Cleanup on thread reset/exit |
| Shared memory | IPC manager | Multiple processes | Tied to sharing session and IPC contract | Delete after no users remain |
| Persistent transaction data | Database/storage | Multiple runs | Per retention policy | Commit, archive, or delete per business rules |

### The "Enclosing Lifetime" Rule

If B borrows data from A, A's lifetime must encompass the entire period during which B might access it. If that cannot be guaranteed, you must:

- Transfer ownership from A to B.
- Create an independent copy.
- Use controlled shared ownership/reference.
- Wait for B to complete before A reclaims.
- Change the design so B obtains data from a source with a longer lifetime.

Do not solve lifetime bugs by keeping everything alive until process exit. That approach may hide premature-access bugs, but turns them into retention and unnecessary memory growth.

## 16. Measurement and Diagnostics

Several metrics help reveal where data is living and why:

| Metric | Meaning |
| --- | --- |
| **Allocated bytes / allocation rate** | Total currently allocated memory and rate of new allocations |
| **Live objects / live bytes** | Objects currently considered alive by the runtime at measurement time |
| **Retained size** | Amount of memory kept alive because of an object/reference path |
| **Heap size / RSS** | Runtime heap size versus OS resident RAM; two distinct metrics |
| **Allocation lifetime distribution** | Distribution of how long data is held before reclamation |
| **Handle/resource count** | Number of open files, sockets, connections, GPU resources, or handles |
| **Task/thread references** | Number of tasks/threads holding or using the data |
| **Cache size/eviction/TTL** | Data held by cache and rate of removal |

When investigating:

1. Identify the data type and expected owner.
2. Record where work begins and ends.
3. Trace reference paths or handles keeping the data alive.
4. Compare live bytes against allocated bytes; high allocation with low live bytes may indicate churn, while steadily increasing live bytes may indicate retention.
5. Inspect which objects hold references to data that is no longer needed.
6. Cross-check running tasks/threads with retained buffers/connections.
7. Check resource handles and dedicated cleanup, not just the heap.
8. Repeat measurements after changes to confirm lifetimes were adjusted.

Do not conclude "memory leak" solely because a process does not immediately return RAM after freeing objects. The allocator may keep arenas/pages for reuse; the OS may not have reclaimed physical pages yet. Distinguish live objects, allocator-retained regions, and process RSS.

## 17. Self-Check Exercises

**Question 1.** A variable name leaves scope after a function finishes. Does that prove the object it once referenced has been reclaimed?

**Suggested answer:** No. The object may still be held by another owner or reference; a name's scope and an object's lifetime are two separate concepts.

**Question 2.** An address is still readable after being freed. Can it continue to be used?

**Suggested answer:** No. The memory region may not have been overwritten yet, but the old object's lifetime has ended; accessing it is use-after-free.

**Question 3.** Does GC automatically reclaim an object that is no longer useful yet still held in a global cache?

**Suggested answer:** Usually not. Because the object remains reachable from a root, GC considers it still retained; the application must invalidate or evict cache entries.

**Question 4.** A request submits a background task to process a buffer and then finishes. Can the handler free the buffer immediately?

**Suggested answer:** Only if the background task has already completed or has an independent copy/ownership. If the task still borrows the buffer, its lifetime must be extended or ownership transferred.

**Question 5.** Does reference counting always solve every memory leak?

**Suggested answer:** No. Reference cycles can keep counts greater than 0 even when no external party needs the objects; logical retention can also continue to happen.

**Question 6.** If two threads use a lock when accessing data, can lifetime be ignored?

**Suggested answer:** No. A lock can protect concurrent access, yet the data must still stay alive for the entire duration of locking/use; reclamation must coordinate with readers.

**Question 7.** Does a file handle wrapper being reclaimed by GC guarantee the file was closed on time?

**Suggested answer:** Do not rely on GC timing. External resources must be explicitly closed according to the system's API and contract.

**Question 8.** Why can data in a file survive after a process exits, while process heap data is no longer accessible?

**Suggested answer:** Files are out-of-process storage with their own lifecycle; the heap belongs to the process address space and is typically reclaimed by the OS when the process terminates.

## 18. Key Takeaways

**Lifetime** describes the period during which data/an object validly exists; **scope** describes where a name can be used; **visibility** and **accessibility** address whether other components can see or access data under the rules. A name still being visible does not guarantee the object is alive, and an object may continue existing after the name that created it leaves scope.

To manage memory safely, clearly define **who creates, who owns, who borrows, who uses, and who reclaims**. Data lifetime must cover every access; finishing work, reclaiming memory, and persisting data are distinct milestones. When these boundaries are designed properly, programs reduce use-after-free, dangling references, leaks, and concurrent access bugs.
