# Allocation Failure, Memory Limits, and Program Responses

## 1. When a Memory Request Cannot Be Satisfied

While running, a program continuously needs memory to hold data, create objects, expand buffers, handle requests, or load modules. Most of the time, these requests are fulfilled without the program needing to care how the operating system and runtime manage memory pages underneath. However, memory is a finite resource. An allocation request can fail because there are insufficient resources, limits are exceeded, no suitable region is found, or an environmental policy denies it.

If the program has no explicit response strategy, an allocation failure can cascade into wider failures: data left half-written, the process crashing abruptly, queues continuing to grow, incoming requests worsening the condition, or the system terminating a process to protect the rest of the environment.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the mechanisms and services supporting the execution of **programs and software in general**, independent of any specific programming language. This lesson presents a general view of allocation failures, memory limits, and how programs respond. Exact APIs, exceptions, error codes, and reclamation policies depend on the operating system, runtime, allocator, and deployment environment.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish immediate allocation failure from out-of-memory conditions that surface only when pages are accessed.
2. Explain types of memory limits at the process, container, job, or execution-environment level.
3. Identify root causes such as resource exhaustion, fragmentation, quota limits, retaining data too long, and traffic spikes.
4. Design appropriate responses: releasing resources, bounded retries, load shedding, graceful degradation, or safe shutdown.
5. Distinguish process memory signals from runtime and system memory usage.
6. Test behavior under allocation failure and prevent unbounded memory consumption.

## 2. Memory Allocation Is a Multi-Layer Chain

When a program requests a memory region, the request may pass through an application allocator, a runtime or library allocator, and then the operating system's memory-management mechanism. Not every object creation makes a direct request to the operating system.

A conceptual model:

~~~text
Program / application
        |
        | requests memory region
        v
Application or runtime allocator
        |
        | existing block available?
        +---------------------> Yes: return suitable region
        |
        v
Request additional region from OS
        |
        v
Manage virtual addresses, pages, and limits
        |
        +---- satisfied -------> Provide memory region
        |
        +---- rejected --------> Report error / exception / failure status
~~~

An allocator may hold large regions and subdivide them into smaller blocks for the application. When the application frees a block, the allocator may place it onto a reuse list without returning pages to the OS. Therefore, distinguish:

- **Application-level allocation:** requesting a usable block under the allocator contract.
- **Expanding allocator-managed regions:** acquiring additional address space or pages from the system.
- **Committing or backing physical pages:** the OS promising or supplying resources per platform mechanism.
- **Actual access:** the program reads/writes pages, potentially triggering page faults or lazy allocation.

A successful allocation at the application layer does not necessarily prove all pages are already backed in physical RAM.

## 3. What Is an Allocation Failure?

An **allocation failure** occurs when a memory request cannot be satisfied per the operation's contract. How failure is reported depends on the API and runtime:

- The API returns a failure value or null reference.
- The runtime raises an exception or error condition.
- The allocator invokes a configured failure-handling policy.
- The operating system denies the request to expand or commit pages.
- The process is terminated by the system upon exceeding limits or being unable to continue safely.

Not every system lets the application receive a handleable error result. Some runtimes are configured to abort the process when allocation fails; some APIs allow checking and handling failure; some environments detect memory exhaustion only on a later page access.

### 3.1. Synchronous Failure

Synchronous failure is reported immediately at the allocation call or a nearby checkpoint. The program can recognize that the operation failed and take a recovery branch:

~~~text
buffer = allocateMemory(requiredSize)

if buffer is unavailable:
    reportAllocationFailure()
    return RESOURCE_EXHAUSTED

initialize(buffer)
continueWork()
~~~

This is pseudocode. Status names and failure representations are illustrative only.

### 3.2. Delayed Failure on Memory Access

Some systems use lazy allocation or overcommit. A request to reserve an address range may succeed, yet when the program actually touches the pages, the system must supply backing resources. If it cannot satisfy the demand, failure can occur at the subsequent access.

~~~text
region = reserveLargeRegion(size)  # may succeed

for each page in region:
    writeTo(page)                  # may fail when backing the page
~~~

Therefore, **allocation success is not always a guarantee that the entire capacity is already in RAM or committed in the way the application expects**. Understand the policy of the OS and API in use.

### 3.3. The Process May Be Terminated Before Handling the Error

If the OS or a supervisor detects a severe memory-limit breach, it may choose to terminate a process. In that case, application code may never get a chance to catch errors, write logs, or run cleanup.

Consequently, a memory strategy must include:

- Handling errors observable by the application.
- Environment-level limits and monitoring.
- Data and workflow designs that can recover if the process terminates abruptly.

## 4. Where Do Memory Limits Come From?

A machine may still have free RAM yet a process is still disallowed from using more. Memory is often constrained by several simultaneous limits:

| Limit Scope | Example | Who or What Enforces It? |
| --- | --- | --- |
| **Address space** | Process runs out of suitable address space or is constrained by architecture | Architecture, OS, and loader |
| **Process limits** | Commit limit, working-set limit, or per-process resource limits | OS / system policy |
| **User or group limits** | Total resources for an account or group of processes | OS or resource manager |
| **Container / cgroup** | Maximum memory for a group of processes inside a container | Container runtime and OS |
| **Job / process group** | Memory limit or policy for a process group | Job manager or platform mechanism |
| **Runtime / VM** | Maximum heap, region limits, object quotas, or memory budgets | Virtual machine or runtime |
| **Application** | Cache caps, concurrency limits, upload size limits | Application logic and config |
| **External services** | Memory or resource quotas granted via API | Service or hosting platform |

Limits can apply simultaneously. For example, a container has a total memory limit; inside the container, the runtime sets a max heap; the application further caps concurrent requests. An allocation request can fail upon hitting any of those limits.

### 4.1. Address Limits Differ from RAM Limits

A 32-bit process can run out of virtual address space far below a host's physical RAM capacity. Conversely, a 64-bit process has a vast address space yet can still be constrained by quotas, commit limits, containers, or runtime policies.

Do not conclude "the machine still has RAM" means "the process can allocate more." Identify which limit layer is actually taking effect.

### 4.2. Runtime Heap Limits

A virtual machine may impose a heap size limit to control memory used by program objects. The heap limit does not necessarily equal total process memory:

- The runtime and native libraries also need memory.
- Thread stacks may reside outside the object heap.
- I/O buffers, JIT code, metadata, and mapped regions may be accounted elsewhere.
- Some native memory is allocated outside the VM's heap manager.

Thus, a process can be killed by the OS even before the heap reaches its configured limit, or the heap can report exhaustion while the machine still has free RAM.

### 4.3. Container and Process-Group Quotas

In containerized or job-based deployments, limits usually apply to the **combined usage of the group**, which may include multiple child processes. An individual process may appear to use little memory while the sum across processes in the group hits the quota.

During investigation, inspect usage of the main process, child processes, and the group/container together. Do not look at a single PID and jump to conclusions.

## 5. Common Causes of Allocation Failure

| Cause | Mechanism | Potential Symptoms |
| --- | --- | --- |
| **Exhausted available memory** | System or runtime cannot satisfy further requests | Allocation errors, unrecoverable page faults, or process termination |
| **Exceeded limit** | Request or total usage exceeds quota | Fails even while the host has free resources elsewhere |
| **Fragmented address space** | No span fits a contiguous request | Large-region requests fail despite seemingly ample free space |
| **Retaining data too long** | Objects, caches, or references are not released | Usage climbs over time |
| **Traffic spike** | Many requests simultaneously create buffers, objects, or tasks | Memory spikes rapidly with concurrent request count |
| **Incorrect size math** | Size addition/multiplication overflows or unit mismatch | Allocates too little, too much, or gets rejected |
| **Unbounded input** | Data larger than expected or sent repeatedly | Memory consumed by one request or group of requests |
| **Allocator fragmentation** | Free blocks do not match requested sizes | Large block allocation fails despite substantial total free bytes |
| **Internal runtime limit** | Heap, pool, or arena hits threshold | Runtime reports exhaustion before OS runs out |
| **Permission or policy error** | Environment forbids growing or mapping a region | Request rejected by the system |

### 5.1. Memory Leaks vs. Intentional Memory Growth

A **memory leak** occurs when memory is no longer needed yet remains retained or unreclaimed. However, rising memory is not always a leak:

- Caches may grow up to a cap and then reuse entries.
- Allocators may retain free regions for future allocations.
- Runtimes may expand the heap to reduce collection frequency.
- Queues may grow because arrival rate exceeds processing rate.

To confirm a leak, track trends, still-referenced objects, allocation counts, and growth under identical load. A single point-in-time snapshot is usually insufficient.

### 5.2. Memory Fragmentation

Fragmentation can cause large requests to fail even when total free capacity looks sufficient. This matters especially for allocators requiring contiguous regions or data structures with strict alignment requirements.

Techniques like pools, arenas, size classes, reusing uniform blocks, or splitting requests can reduce fragmentation. However, they do not eliminate overall memory limits.

### 5.3. Concurrent Load and Memory Amplification

A single request may require multiple temporary copies of data: input bytes, decoded representation, processing structures, intermediate results, and output buffers. If every concurrent request creates these copies, memory usage scales as:

\[
M_{\text{total}} \approx M_{\text{base}} +
N_{\text{active}} \times M_{\text{per-request}}
\]

This is a simple estimation model. It illustrates that bounding active request concurrency can matter as much as optimizing individual object sizes.

## 6. Limits Are Not Just Configuration Numbers

A useful memory limit requires knowing how and where it is measured. The same number can mean different things across tools:

- **Virtual size:** virtual address range used or reserved.
- **RSS / working set:** pages currently resident in RAM per platform definition.
- **Committed memory:** memory committed or promised by the system under a specific mechanism.
- **Heap used:** memory considered in use by the runtime/allocator.
- **Heap committed / reserved:** heap capacity set aside or obtained from the system.
- **Native memory:** off-heap memory allocated by the runtime, libraries, or application.
- **Container / job usage:** total usage billed to the process group per policy.

Never add overlapping metrics together and treat the sum as true total memory. For example, heap used is normally a subset of process memory; adding it to RSS double-counts.

### 6.1. Soft Limits and Hard Limits

Some environments distinguish:

- **Soft limit:** warning threshold, advisory limit, or point where the system begins applying reclamation pressure.
- **Hard limit:** threshold beyond which allocation requests are denied or the process is terminated.

Exact names and behaviors vary by platform. Do not assume every OS has exactly two thresholds or identical enforcement behavior.

### 6.2. Reserving a Budget Share for Essential Operations

An application may set an internal budget below the system limit to leave headroom for:

- Thread stacks and thread execution.
- Logging and diagnostics.
- Cleanup and shutdown handling.
- Runtime, libraries, and native regions.
- Essential requests that must complete under rising load.

This headroom must be measured under realistic workloads and deployment limits. Do not pick an arbitrary percentage and assume it works in every environment.

## 7. Initial Response When Allocation Fails

When an allocation request fails, the response must depend on **that region's role** and **the current state of work**.

A general decision flow:

~~~text
Allocation request
       |
       v
   Satisfied?
   | Yes                   | No
   v                       v
Continue work          Classify failure
                           |
                           v
                   Can unneeded resources
                   be released?
                      | Yes      | No
                      v          v
                   Reclaim    Assess
                   safely     criticality
                      |          |
                      v          v
                   Bounded    Degrade gracefully,
                   retry      reject load, or
                              shut down safely
~~~

Key principles:

1. **Never use a memory region that was not successfully allocated.**
2. **Do not proceed with half-built data state** unless the program can prove that state is valid.
3. **Release unneeded resources** when releasing does not corrupt active data.
4. **Retry only with good reason**, and always with bounds.
5. **Preserve the ability to report errors and shut down cleanly** if sufficient resources remain.

## 8. Reclaiming Memory and Freeing Reusable Resources

Several responses can relieve memory pressure:

- Free temporary buffers after processing.
- Evict reconstructible caches.
- Shrink or drain queues according to policy.
- Close resources and destroy unused objects.
- Finish or cancel non-essential tasks.
- Return memory regions to the allocator or runtime for reuse.

However, **freeing in the application does not guarantee RSS drops immediately**. Allocators may keep pages for reuse; runtimes may hold committed heaps; the OS may not reclaim pages right away. The immediate goal is typically enabling internal memory reuse within the process and halting further growth.

### 8.1. Do Not Free Data Still Referenced

When multiple threads or tasks exist, a region may still be in use elsewhere. Unsynchronized reclamation can create use-after-free, race conditions, or data corruption far worse than the original allocation failure.

Know who owns the region, who still holds references, and when freeing is safe. Use ownership rules, reference counting, locks, epoch mechanisms, or garbage collection depending on the runtime model.

### 8.2. Cleanup Also Requires Memory

A common mistake is assuming that when out of memory, the program can still allocate more memory to format error messages, build stack traces, or construct cleanup objects. Under severe memory exhaustion, the error-handling path itself can fail.

For critical components, pre-allocate a small emergency reserve or use low-allocation error paths. Keep such reserves intentionally and release them at the right time so the program can perform minimal steps like logging an error code, closing resources, and stopping new work.

## 9. When Should You Retry?

Retrying can help if the failure is transient and conditions are likely to change. However, **memory exhaustion rarely disappears simply by waiting a short moment**.

| Situation | Is Retrying Appropriate? | Conditions |
| --- | --- | --- |
| Allocator just freed a sufficiently large block | Possibly | Confirm the region returned to a reusable list. |
| Runtime just finished a collection cycle | Possibly | Retry within strict bounds and assess remaining pressure. |
| Another task is about to release resources | Possibly | Use event waiting or an explicit deadline. |
| Input exceeds allowed limits | No | Reject or process via valid chunking. |
| Container hit its hard limit | Usually no | Reduce usage or adjust capacity/config at the ops layer. |
| Size calculation overflowed | No | Fix calculation bug and validate bounds before allocating. |
| Unresolvable fragmentation in current allocator | Do not loop indefinitely | Change allocation strategy or requested size. |

### 9.1. Bounded Retries

If retrying is justified, specify:

- Maximum attempt count.
- Total wait budget.
- Condition allowing a retry.
- Which resources are freed before the next attempt.
- Fallback behavior when all attempts fail.

Never loop indefinitely calling the same allocation request. That burns CPU and makes recovery harder.

### 9.2. Garbage Collection Is Not a Universal Rescue Button

In runtimes with a garbage collector, a collection cycle can free unreferenced objects. However:

- Still-referenced objects will not be reclaimed merely because the program is low on memory.
- GC itself may require time and resources to run.
- Native off-heap memory may not be directly managed by GC.
- GC does not automatically release non-memory resources if the application fails to manage them properly.

Thus, triggering GC and retrying makes sense only when the runtime supports it and there is reason to expect unneeded objects will be reclaimed.

## 10. Load Shedding and Backpressure

When memory approaches thresholds, the program must avoid accepting new work faster than it can process it. **Backpressure** matches intake speed to consumption capacity.

Common mechanisms:

- Cap concurrent requests.
- Cap input and output sizes.
- Use bounded queues instead of unbounded queues.
- Pause accepting new requests when queues are full.
- Return busy or retry-later responses.
- Stream data rather than buffering everything in RAM.
- Spill a bounded portion of work to temporary storage when appropriate.

Example:

~~~text
function acceptRequest(request):
    if request.size > MAX_REQUEST_SIZE:
        return REJECT_TOO_LARGE

    if activeRequests >= MAX_CONCURRENCY:
        return RETRY_LATER

    if memoryPressureIsHigh():
        return SERVICE_BUSY

    enqueueWithinBound(request)
    return ACCEPTED
~~~

This is illustrative pseudocode. The memory-pressure check must rely on metrics and thresholds suited to the system; do not assume a single measurement accurately predicts whether the next allocation will succeed.

### 10.1. Unbounded Queues Turn Slow Processing into Memory Exhaustion

If arrival rate exceeds processing rate, queues grow. Each queued element can retain payloads, metadata, buffer references, or related objects. Even if each item is small, total retained memory can grow without bound.

Bounded queues create an explicit control point: when full, the system must block, reject, shed load, or persist durably per designed policy.

### 10.2. Streaming and Chunked Processing

For large data, instead of reading everything into memory, a program can:

1. Read a small chunk.
2. Process that chunk.
3. Write the result or forward it to the next stage.
4. Reuse the buffer for the next chunk.

This reduces peak memory, though it requires handling mid-stream errors and ensuring outputs distinguish complete from partial results.

## 11. Graceful Degradation and Prioritizing Essential Work

Not all memory usage carries equal importance. When memory is constrained, a program can preserve core functionality by suspending or shrinking optional features.

Examples:

- Shrink cache sizes.
- Temporarily disable detailed metrics or sample logs.
- Reduce parallel worker count.
- Reject heavy report-generation tasks while keeping small operations running.
- Retain critical data and discard reconstructible copies.
- Switch to read-only mode if updates needing extra memory are no longer viable.

A degradation policy must be designed ahead of time. Do not silently drop data or ignore allocation errors if doing so corrupts business results or violates integrity.

### 11.1. Classifying Resources

| Tier | Role | Potential Response |
| --- | --- | --- |
| **Essential** | Required to maintain correctness or finish committed operations | Protect budget; if allocation fails, reject operation or shut down safely |
| **Important but deferrable** | Needed for work yet can be processed later | Place in bounded queue or wait with timeout |
| **Optional** | Enhances UX or performance yet unnecessary for core output | Disable, lower quality, or skip with notice |
| **Reconstructible** | Caches, temporary indexes, or derived data | Evict and rebuild when resources return |

### 11.2. Do Not Cause Secondary Failures While Degrading

When the system is already short on memory, routing every request onto a fallback path can allocate extra buffers, data copies, or new queues. Verify that the degradation policy genuinely lowers memory usage rather than shifting pressure to another structure.

## 12. When Must the Process Terminate?

There are situations where a program cannot continue while guaranteeing correctness:

- Failing to allocate essential memory needed to maintain consistent state.
- Critical data structures are corrupted or unverifiable.
- The runtime reports an unrecoverable state.
- The process exceeds quota and the OS is about to terminate it.
- The program cannot free or shed enough load to return to a safe state.

In such cases, a **controlled stop** can be safer than continuing in an undefined state.

A shutdown path should attempt to:

1. Stop accepting new work.
2. Persist or finalize critical durable state if still possible.
3. Emit minimal diagnostics using low-allocation mechanisms.
4. Close resources that can be closed safely.
5. Return an appropriate exit code or let an external supervisor handle restart.

However, if the system already killed the process due to OOM or a fatal error, application cleanup may not run. Data guarantees must rely on transactions, checkpoints, write-ahead/temp files, and external recovery mechanisms.

## 13. Preventing Unbounded Memory Consumption

Prevention is usually more effective than handling failure only after allocation fails.

### 13.1. Enforce Bounds on External Inputs

Every size supplied by users, files, networks, or external services must be validated:

- Maximum file size.
- Element or record counts.
- Nesting depth of structures.
- Decompressed/expanded size.
- Concurrent task or connection counts.
- String lengths and decoded byte counts.

Never allocate directly from an unvalidated number taken from input.

### 13.2. Check for Overflow Before Size Computation

A dangerous bug is computing size with overflowing multiplication or addition:

~~~text
totalBytes = itemCount * bytesPerItem
buffer = allocateMemory(totalBytes)
~~~

If multiplication overflows, `totalBytes` can end up far smaller than actually required. The program may allocate an undersized region and then write out of bounds.

Before allocating, verify:

\[
itemCount \leq \left\lfloor
\frac{MAX\_SIZE}{bytesPerItem}
\right\rfloor
\]

assuming `bytesPerItem` is greater than 0 and `MAX_SIZE` is a valid system or application bound.

### 13.3. Avoid Unnecessary Data Copies

An operation can produce multiple copies of the same payload. When handling large data, consider:

- Passing references or views when lifetimes allow.
- Using reusable buffers.
- Processing in chunks or streams.
- Transferring ownership instead of copying.
- Limiting concurrent copy count.

These techniques require considering ownership and synchronization. Avoiding copies does not mean sharing references recklessly.

### 13.4. Bound Caches and Pools

Caches can improve speed yet require limits on capacity, item count, time-to-live, or eviction policies. Pools can cut allocation overhead yet also hold memory longer than expected.

Monitor both:

- Capacity currently used by the application.
- Capacity reserved yet unused.
- Item counts inside caches/pools.
- Reuse rates and eviction rates.

## 14. Observing and Diagnosing Memory Pressure

When allocation fails, identify **which limit layer** and **which component is consuming memory**. Useful metrics include:

| Metric | Question to Answer |
| --- | --- |
| RSS / working set | How many pages does the process currently have resident in RAM? |
| Virtual size | How large is the used or reserved virtual address space? |
| Committed memory | How much resource has the system committed per platform definition? |
| Heap used | How much memory does the runtime/allocator report as in use? |
| Heap reserved / committed | How much heap has been set aside or acquired from the system? |
| Native memory | Is off-heap memory used by libraries or the runtime? |
| Thread count and stacks | Do thread stacks contribute significantly? |
| Mapped regions | Are there many files, libraries, or large mapped regions? |
| Container / job usage | Has the process group hit its quota? |
| Allocation rate | Did the allocation rate spike abruptly? |

Not every runtime exposes every metric. Use tools appropriate to the OS and deployment environment.

### 14.1. Recording Failure Context

When the application observes an allocation error, useful context includes:

- Requested size and resource type, if known.
- Allocating component or operation.
- Concurrent request count and load at failure time.
- Heap/allocator usage and configured limits.
- Status of caches, queues, and large buffers.
- Error code or exception type supplied by the runtime.
- Whether the process/container/job experienced an OOM event.

Avoid logging sensitive data or entire payloads solely for diagnostics. If the system may OOM-kill the process before logs flush, also rely on out-of-process monitoring and platform logs.

### 14.2. Do Not Confuse Reserved Memory with In-Use Memory

Allocators may retain pages for reuse; runtimes may hold an expanded heap; the OS may account for mapped regions in specific ways. A high number does not necessarily mean all of that space holds active live data.

Conversely, low heap usage does not guarantee the process is safe from termination: stacks, native allocations, mappings, or child processes can push total usage past limits.

## 15. Testing Responses Under Constrained Memory

Do not test only the happy path. Actively test how the program handles low memory and heavy load.

A test suite can include:

1. Successful allocation under normal load.
2. Input exceeding allowed limits.
3. Many concurrent requests all needing large buffers.
4. Queues reaching maximum capacity.
5. The allocator rejecting a specific request via fault injection.
6. GC runtime collecting yet still lacking sufficient memory.
7. Container/job hitting its aggregate limit.
8. Native memory growing while runtime heap stays low.
9. Size calculations near bounds and at risk of overflow.
10. A child process consuming memory and pushing the whole group to quota.
11. Cleanup running after an allocation step fails.
12. Sudden process termination followed by running the recovery procedure.

### 15.1. Fault Injection

**Fault injection** is a technique that deliberately makes an operation fail in a controlled scenario to test error-handling paths. For memory allocation, one can simulate:

- Failure on the N-th allocation.
- Failure on requests above a threshold size.
- Capping total allocated capacity during a test.
- Preventing an allocator/pool from expanding further.

Fault injection must be confined to test environments so it does not corrupt real data or disrupt live services.

### 15.2. Test Criteria

A good response is not merely "did not crash." Verify:

- No unallocated memory is accessed.
- No partial data state is published as a complete result.
- No infinite retries occur.
- Load exceeding capacity is not accepted continuously.
- Opened resources are released per rules.
- Failures are classified and observable.
- Exit codes or service statuses accurately reflect outcomes.
- Work can recover or rerun safely if the process is terminated.

## 16. Comprehensive Example: Large-File Processing Service

Suppose a service receives requests to process a large file, decode its contents, generate a result, and return it to the caller. An unbounded design might read the entire file into RAM, create a decoded copy, and keep all results in a queue. When many requests arrive together, memory usage climbs rapidly.

### 16.1. Bounded Design

| Component | Policy |
| --- | --- |
| Input file size | Reject if exceeding published limit |
| Decoding | Process in chunks and cap expanded size |
| Buffers | Reuse bounded-size buffers |
| Concurrent tasks | Capped according to memory budget |
| Wait queue | Finite capacity; return busy when full |
| Output | Write temporarily or stream; publish only when complete per contract |
| Memory pressure | Shed incoming load, drop reconstructible caches, enter degraded mode |

### 16.2. Controlled-Processing Pseudocode

~~~text
function handleFileRequest(request):
    if request.declaredSize > MAX_INPUT_SIZE:
        return REJECT_TOO_LARGE

    if not acquireBoundedWorkSlot():
        return SERVICE_BUSY

    temporaryOutput = null

    try:
        temporaryOutput = createBoundedTemporaryOutput()
        buffer = acquireReusableBuffer(BLOCK_SIZE)

        while data = readNextBlock(request):
            if decodedSizeWouldExceedLimit(data):
                return REJECT_EXPANDED_SIZE

            processBlock(data, buffer, temporaryOutput)

        finalizeOutput(temporaryOutput)
        publishCompletedResult(temporaryOutput)
        temporaryOutput = null
        return SUCCESS

    catch allocationFailure:
        releaseOptionalCachesIfSafe()
        recordLowAllocationDiagnostic()
        return RESOURCE_EXHAUSTED

    finally:
        releaseBufferIfAcquired()
        discardTemporaryOutputIfUnpublished(temporaryOutput)
        releaseWorkSlot()
~~~

This is pseudocode, not a specific language's API. In real implementations, ensure cleanup handles partially initialized steps safely; avoid allocating inside error-reporting paths; and decide whether temporary results can be deleted or must be retained for recovery.

### 16.3. When Load Exceeds Capacity

If active requests hit the cap, the service rejects or defers new requests. If memory pressure rises, the service can shrink caches, lower concurrency, or disable optional features. If an essential region still cannot be allocated, the service rejects the current task and reports an appropriate status.

This design prevents a single oversized request or traffic burst from easily exhausting memory across the entire service.

## 17. Common Misconceptions

**Misconception 1 — "If the machine still has RAM, allocation will definitely succeed."**  
A process can be constrained by address space, quotas, commit limits, containers, or runtime heap limits.

**Misconception 2 — "Successful allocation means all pages are already in RAM."**  
Some systems use lazy allocation or overcommit; failures may surface only when pages are touched.

**Misconception 3 — "Allocation failure always returns a null value."**  
The runtime may throw an exception, abort the process, or the OS may terminate the process before the application handles it.

**Misconception 4 — "Calling garbage collection guarantees enough memory is freed."**  
Still-referenced objects are not reclaimed; native memory and off-heap resources may lie outside GC.

**Misconception 5 — "Freeing memory must make RSS drop immediately."**  
Allocators or runtimes may retain granted regions for reuse.

**Misconception 6 — "Retrying continuously resolves temporary errors."**  
Infinite retries can exhaust resources and cannot fix quota breaches or over-limit inputs.

**Misconception 7 — "Only the heap can make a process run out of memory."**  
Stacks, native allocations, libraries, mapped regions, buffers, and child processes all contribute to total usage.

**Misconception 8 — "Rejecting requests is a service bug."**  
Controlled rejection at limits can be essential behavior to protect stability and quality of service.

**Misconception 9 — "Cleanup always runs when out of memory."**  
If the OS kills the process or the runtime encounters a fatal error, application cleanup may never execute.

**Misconception 10 — "Memory limits only need to be configured at the host level."**  
Applications still need limits on inputs, caches, queues, and concurrency to control internal consumption.

## 18. Self-Check Knowledge Questions

### Scenario A: Host Has RAM Yet Allocation Fails

A process reports an allocation failure while the host still has plenty of free RAM. Which limits should be checked?

**Hint:** Check address space, commit limits, process quotas, container/job limits, runtime heap limit, fragmentation, and native memory. Host-wide free RAM is not the only condition.

### Scenario B: Allocation Succeeds Yet Writing Fails

An application successfully reserves a large region, yet when writing to its pages the system terminates it. How can both events occur?

**Hint:** The system may use overcommit or lazy page allocation. Reserving the address range succeeded, while supplying resources when pages were touched failed.

### Scenario C: Retry After GC

The runtime runs garbage collection yet the allocation request still fails. Can we conclude GC is broken?

**Hint:** No. Data may still be referenced, the heap may have hit its limit, native memory may be driving the pressure, or the total budget may simply be insufficient.

### Scenario D: Continuously Growing Queue

A service has no obvious memory leak, yet memory usage climbs over time under heavy load. Its request queue is unbounded. Could this be the cause?

**Hint:** Yes. Queues hold payloads and references; if arrival rate exceeds processing rate, memory usage climbs. Bound the queue and apply backpressure.

### Scenario E: Cleanup After OOM

A process is terminated by the OOM killer. Can application cleanup blocks be relied upon to guarantee temporary files are always deleted?

**Hint:** No. The process may not run cleanup. Design temporary filenames, transaction states, and cleanup/recovery procedures handled by an external component.

### Scenario F: Size Calculation

An application computes allocation bytes as element count multiplied by per-element size. Why must overflow be checked before multiplying?

**Hint:** If multiplication overflows, the program may allocate less than required and then write out of bounds. Validate bounds before multiplying or use checked arithmetic.

## 19. Core Takeaways

**Allocation failure is a normal operational condition that programs must have a strategy to handle**, because memory is finite and subject to multiple layers of limits.

- Failures can occur immediately at the allocation request or lazily when pages are accessed.
- Limits can stem from the process, OS, container/job, runtime, or application itself.
- Causes include resource exhaustion, fragmentation, leaks, concurrent load, wrong size math, and unbounded inputs.
- Safe reclamation, bounded retries, backpressure, load shedding, and graceful degradation are composable responses.
- When correct state cannot be maintained, the program must stop or reject work in an observable and recoverable way.
- Queues, caches, buffers, stacks, native memory, and child processes must all fit inside the memory budget.
- Testing should include fault injection, low limits, high load, and abrupt process termination scenarios.

Sound design never assumes memory is always available. It defines budgets, bounds inputs, controls load, and prepares failure paths when allocation requests cannot be met. This is a foundational principle of **the runtime of programs and software in general**, independent of programming language.
