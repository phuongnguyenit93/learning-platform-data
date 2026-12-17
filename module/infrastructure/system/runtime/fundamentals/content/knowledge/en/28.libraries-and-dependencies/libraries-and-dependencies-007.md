# Thread Safety and Reentrancy When Calling Libraries

A library may work fine when a single thread invokes functions sequentially, yet fail when multiple threads call concurrently or when a call triggers a callback back into the library before the original call finishes. The cause rarely lies in a single line of code; it lies in shared state: global variables, caches, static buffers, shared objects, reference counters, internal locks, or third-party dependencies.

When integrating libraries into the runtime of programs and software in general, you must understand at least three properties:

- **Thread safety:** multiple threads can call APIs concurrently under contract without corrupting internal state.
- **Reentrancy:** an operation can be invoked again before a prior invocation completes while preserving valid state and results.
- **Instance safety:** whether the same object/handle can be used concurrently by multiple threads or only separate instances are safe.

These properties are not synonymous. A library may be safe when multiple threads use separate instances yet unsafe when sharing one instance. An API may be thread-safe via a mutex yet non-reentrant if a callback re-enters while that mutex is still held.

This lesson belongs to the **Libraries and Dependencies** chapter of **RUNTIME_FUNDAMENTALS**. Here runtime refers to the runtime of programs and software in general, not tied to any single programming language. The principles apply to native libraries, managed runtimes, plugins, SDKs, driver interfaces, database clients, codecs, and components accessed by multiple threads or callbacks.

## 1. Why is concurrency safety a property of the API contract?

Callers typically see only the public function:

~~~
result = library_process(input)
~~~

Inside the library, however, the function may:

- Update a global cache or counter.
- Use a static buffer for temporary results.
- Acquire a mutex protecting internal structures.
- Access object state shared across multiple handles.
- Invoke a caller-supplied callback.
- Call further into a dependent library.
- Record error state in a shared region.

If two threads call simultaneously, internal operations can interleave. If a callback calls back into the library, the second call can occur while the first has not yet released its lock or finished updating state.

Therefore, you cannot conclude a library is safe just because a single isolated call works. You must know at what scope callers may invoke concurrently and what is protected.

## 2. What is thread safety?

An API or library is **thread-safe** when concurrent calls from multiple threads conform to its contract without causing data races or breaking internal invariants.

Thread safety may be achieved in several ways:

- Independent functions with no shared mutable state.
- Internal locks protecting shared library state.
- Separate state per thread.
- Separate locks and state per instance.
- Caller-provided synchronization when sharing certain objects or buffers.

A "thread-safe" label at the library level does not necessarily mean every object, operation sequence, and callback can be used concurrently. The exact guarantee scope must be documented.

### 2.1. Common contract levels

| Level | Meaning | Caller responsibility |
| --- | --- | --- |
| Not thread-safe | No guarantee under concurrent calls | Use from a single thread or serialize all access externally |
| Thread-compatible | Can be used across threads if caller supplies external synchronization | Guard shared regions with the same mutex or coordinator |
| Thread-safe API | Supported calls can run concurrently | Obey object, callback, and lifetime constraints |
| Per-instance thread-safe | Multiple threads can use the same instance per contract | Still protect caller data and APIs with specific limits |
| Separate-instance safe | Distinct instances can be used in parallel | Do not share unsafe objects/buffers across instances |

Names and guarantees vary across library documentation. Look for explicit statements about functions, handles, objects, and callbacks rather than relying on a generic label.

## 3. What is reentrancy?

An operation is **reentrant** if it can be invoked again before a previous invocation completes without corrupting state or mixing data across calls.

Reentrancy can occur in scenarios such as:

- A function invokes a caller-supplied callback, and the callback calls back into the library.
- An event handler emits another event that invokes the same API again.
- A recursive function calls itself.
- A signal or notification interrupts execution and calls back into the component.
- A synchronous call triggers a hook/plugin that invokes the original API.

Reentrancy is not solely about multiple threads running simultaneously. It can happen on a single thread whenever a second call begins before the first finishes.

### 3.1. Thread-safe does not automatically mean reentrant

Suppose an API acquires an internal mutex:

~~~
function process():
    lock(internal_mutex)
    update_internal_state()
    invoke_user_callback()
    unlock(internal_mutex)
~~~

If the callback invokes `process` again, the nested call waits on `internal_mutex`, which is held by the outer call. Since the callback runs on the same thread and the outer call unlocks only after the callback returns, the program deadlocks.

Mutexes stop multiple threads from modifying state simultaneously, yet do not automatically solve callback reentrancy.

### 3.2. Reentrant does not necessarily mean thread-safe

A function may use strictly local variables and hold no state across calls, making it reentrant. Yet if callers pass the same mutable buffer or object from two threads, data can still race.

Function reentrancy does not protect resources shared by callers outside the function.

## 4. Distinguishing thread safety, reentrancy, and signal safety

These three concepts are related yet solve different contexts:

| Property | Problem addressed | What cannot be inferred |
| --- | --- | --- |
| Thread-safe | Concurrent calls from multiple threads per contract | Does not guarantee nested callbacks are always safe |
| Reentrant | A new call arriving before an active call finishes | Does not automatically protect objects shared across threads |
| Async-signal-safe | Can be called safely from a signal handler per platform guarantees | Not every thread-safe/reentrant function is signal-safe |

A thread-safe API may use a mutex and therefore fail to be async-signal-safe. A reentrant API may also be unsuitable for signal handlers if it allocates memory or calls runtime facilities lacking signal-safety guarantees.

## 5. Hidden shared state in libraries

Sources of races are not limited to explicitly declared global variables. The following can also be shared:

- Static buffers used for temporary output.
- Lazily initialized caches.
- Global singletons or registries.
- Counters, statistics, and random generators.
- Process-wide locale, timezone, or configuration.
- Plugin lists and callback registries.
- Connection pools, object pools, or allocators.
- Shared last-error buffers.
- Global loggers and telemetry queues.
- Third-party dependency state.

### 5.1. Static buffers overwrite results

Consider a function returning a pointer to an internal buffer:

~~~
function get_description():
    static_buffer = format_current_state()
    return pointer_to(static_buffer)
~~~

Two threads calling concurrently can overwrite each other's buffers. Caller A receives a pointer, yet before A finishes reading it, caller B calls the function and overwrites the contents.

Even if the function locks while formatting the string, the lock releases before the caller uses the pointer. Always read the lifetime contract: is the output overwritten on the next call, and must the caller copy immediately?

### 5.2. Lazy initialization

A cache or singleton created on first call:

~~~
if global_cache is not initialized:
    global_cache = create_cache()
~~~

Two threads may both observe uninitialized state and both allocate objects, overwriting pointers or mis-freeing resources. Initialization requires platform-appropriate once/lock/atomic mechanisms.

Never assume a single boolean suffices to synchronize initializing multiple related fields.

### 5.3. Thread-local state also has limits

Thread-local storage isolates state per thread and solves conflicts such as per-thread error or scratch buffers. Yet it does not protect:

- Objects shared across threads.
- Buffers handed off to another worker.
- Callbacks running on a different thread.
- Thread-local pointers retained after a thread exits.
- Process-wide state or shared dependencies.

If an API returns a pointer to a thread-local buffer, callers must know how long the pointer remains valid and whether it can cross threads.

## 6. Library-level vs. instance-level safety

A library may be safe when multiple threads use separate instances yet forbid concurrent calls on the same instance.

Example:

~~~
codec_a = create_codec()
codec_b = create_codec()

Thread 1: codec_process(codec_a, input_a)
Thread 2: codec_process(codec_b, input_b)
~~~

Both calls can be safe if each instance owns independent state and the library supports multiple instances.

However:

~~~
shared_codec = create_codec()

Thread 1: codec_process(shared_codec, input_a)
Thread 2: codec_process(shared_codec, input_b)
~~~

may be unsafe if an instance maintains scratch buffers or mutable state without internal locking.

### 6.1. Read the contract for each object

API documentation should answer:

- Can two distinct instances be called concurrently?
- Can the same instance be called concurrently?
- Can a getter run while a setter is running?
- Can an instance be destroyed while another thread uses it?
- Can callbacks run concurrently on multiple threads?
- Does an instance have thread affinity?

Never infer one function's concurrency guarantees from another function in the same library.

## 7. Inputs, outputs, and shared buffers

Even when a library is thread-safe, callers can introduce races by passing the same mutable buffer to concurrent calls.

Example:

~~~
shared_buffer = allocate_buffer()

Thread A: library_transform(shared_buffer)
Thread B: overwrite(shared_buffer)
~~~

If the library reads the buffer while thread B writes to it, results depend on access ordering. Synchronization is the caller's responsibility unless the API guarantees copying input before returning.

### 7.1. Is input borrowed or copied?

APIs must clarify:

- Does the library read input only during the call?
- Does it retain the pointer after returning?
- Does it copy input immediately upon submission?
- May the caller modify or free input after submitting?

For async APIs, pointers may be retained until completion. Callers must preserve lifetimes and avoid mutating data while consumers read it.

### 7.2. Output buffers

When callers supply output buffers, clarify:

- Does one thread own the buffer during the call?
- Can two calls write to the same buffer?
- Can output be read prior to completion?
- On mid-way failure, can the output buffer contain partial data?
- Who is responsible for resetting or freeing the buffer?

## 8. Callbacks and nested invocations

Callbacks easily induce reentrancy because the library hands control to external code while internal operations may still be unfinished.

Example:

~~~
library_start():
    lock(state_lock)
    state = RUNNING
    callback_started()
    state = READY
    unlock(state_lock)
~~~

If `callback_started` calls `library_stop` or `library_start` again, the API can deadlock or hit invalid state transitions.

### 8.1. Avoid invoking callbacks while holding internal locks

A generally safer pattern:

1. Acquire the lock.
2. Update state and capture any required snapshot.
3. Record which callbacks need invoking.
4. Release the lock.
5. Invoke callbacks outside the lock.
6. After callbacks return, reacquire the lock if needed and re-verify state/version before continuing.

Releasing the lock before callbacks reduces deadlock and lock-inversion risks. However, state may change while callbacks execute; use versions, state machines, or ownership checks to revalidate.

### 8.2. Callbacks can execute synchronously or asynchronously

APIs must document whether callbacks run:

- Immediately during registration if the operation completes synchronously.
- After the registration function returns.
- On an event-loop thread.
- On a worker pool.
- On a library-managed thread.

Callers must never assume callbacks always run after the API returns or always run on the same thread.

### 8.3. Do not hold caller locks across arbitrary library calls

If a caller holds its own mutex while calling a library, the library fires a callback, and the callback tries to acquire the caller's mutex, deadlock can occur. Similarly, two libraries calling each other's callbacks can form a lock cycle.

Contracts should clarify what lock context callbacks run under and which APIs they are allowed to invoke.

## 9. Lock ordering and deadlocks across libraries

Deadlocks can form between application locks and internal library locks:

~~~
Thread A:
    holds AppLock
    calls LibraryFunction
    waits for LibraryLock

Thread B:
    holds LibraryLock
    invokes callback into application
    waits for AppLock
~~~

Both threads wait on each other and cannot make progress.

Mitigations:

- Enforce consistent lock acquisition ordering.
- Avoid invoking external callbacks while holding internal locks where possible.
- Avoid calling external libraries inside long critical sections.
- Use try-lock/timeouts where appropriate, alongside clear recovery rules.
- Keep lock scopes short.
- Record lock owners and wait durations for diagnostics.

### 9.1. Recursive mutexes are not a general solution

A recursive mutex allows the same thread to reacquire the same mutex multiple times. While it handles certain nested calls, it fails to fix:

- Lock inversion across multiple mutexes.
- Callbacks mutating state in invalid sequences.
- Deadlocks between two threads.
- Data races on unprotected data.
- Object lifetime violations when callbacks destroy objects.

Use recursive mutexes only when nested semantics are explicitly designed and verified.

## 10. Thread affinity and executors

Some libraries require all calls to execute on the same thread or a specific executor. Examples:

- GUI APIs requiring execution on the UI thread.
- Certain COM APIs requiring specific apartment/thread models.
- Event loops allowing handle operations only on the owning loop.
- Driver wrappers requiring the context-owning thread.

Thread affinity is not a library defect; it is part of the contract. When invoked from another thread, dispatch work onto the proper executor or owner thread.

### 10.1. Serial executors

If a library is not thread-safe, an application can route all calls through a queue to a single dedicated worker. This serializes access:

~~~
caller threads
    -> command queue
        -> one library worker
            -> library API
            -> result queue/callback
~~~

A serial executor isolates an unsafe library from concurrent callers. The trade-off is single-thread throughput limits and the need for queue backpressure.

### 10.2. Thread pools do not guarantee thread affinity

A thread pool may pick a different worker for each task. If a library requires the same thread, submitting tasks to a generic pool is insufficient; use a dedicated thread or affinity-aware executor.

## 11. Concurrent initialization and shutdown

Libraries typically expose initialize/shutdown steps for global state, threads, caches, workers, and OS resources.

Questions to clarify:

- Can initialize be called concurrently?
- Can initialize be called multiple times?
- Is there reference counting or singleton state?
- Can APIs be invoked during shutdown?
- Does shutdown wait for running callbacks/tasks?
- Can the library be re-initialized after shutdown?

### 11.1. One-time initialization

If multiple threads initialize a library concurrently, use a synchronized once or state-machine mechanism. Never let another thread observe an "initialized" state before all fields and workers are ready.

### 11.2. Shutdown requires quiescence

Before destroying global state or an instance:

1. Stop accepting new calls.
2. Mark state as closing.
3. Cancel or drain in-flight work per contract.
4. Wait until no callbacks/operations still use the object.
5. Free resources and locks.
6. Mark closed.

Destroying an instance while another thread still uses it causes use-after-free or crashes.

### 11.3. Do not call shutdown from a callback unless supported

A callback may execute inside an operation that shutdown waits on. If the callback calls synchronous shutdown, it can wait on itself. Use asynchronous shutdown requests or dispatch onto the owner thread.

## 12. Reference counting and concurrent lifetimes

Reference counts track object owners/consumers, yet remain safe only when count updates are properly synchronized.

Common bugs:

- Two threads decrementing simultaneously, corrupting the count.
- A thread grabbing a pointer without retaining before another thread drops the final reference.
- Callbacks retaining objects after the owner destroyed them.
- Thread-safe reference count while internal object fields are mutated concurrently.
- Reference cycles preventing objects from ever being freed.

Atomic reference counts protect increment/decrement semantics, yet do not automatically make all operations on the object thread-safe. Acquiring a reference must coordinate with mechanisms ensuring the object has not already been freed.

## 13. Error state and concurrent call outcomes

A library may report errors via:

- Thread-local error state.
- Directly returned error objects.
- Per-instance error buffers.
- A global last-error field.

A global last-error field can be overwritten by another thread before the caller reads it. Even with thread-local state, callers must read errors on the right thread and at the right time per contract.

### 13.1. Prefer error results bound to the operation

A clean API typically returns a status/result object or attaches errors directly to the operation. This avoids relying on a shared "last error" area.

If an API uses an internal error buffer, check:

- Can the next call overwrite it?
- Is it scoped to a thread or an instance?
- Must the caller copy it immediately?
- Can the pointer be retained after the call returns?

## 14. Third-party dependencies and end-to-end thread safety

A library may lock its own code properly yet call a non-thread-safe dependency. The overall call remains unsafe.

Inspect the entire call chain:

~~~
Application
    -> Library A
        -> Library B
            -> Global allocator / crypto provider / driver
~~~

Risks:

- Library B uses unsynchronized global state.
- One dependency version has a race bug fixed in another version.
- Two versions of the same dependency are loaded in one process.
- A plugin registers callbacks with conflicting thread affinity.
- Shutting down Library A while Library B still has active callbacks.

### 14.1. Thread safety is a property of the running combination

Inspecting Library A alone is insufficient. Know the versions and configurations of dependencies, runtimes, allocators, plugins, and the OS in the real deployment.

If a dependency is not thread-safe, serialize calls along the affected path or use independent instances/contexts if documented.

## 15. Protecting against non-thread-safe libraries

When replacing the library is infeasible, callers can enforce synchronization boundaries:

### 15.1. External mutex

All calls to the library are guarded by one shared mutex:

~~~
lock(library_mutex)
try:
    result = library_call(input)
finally:
    unlock(library_mutex)
~~~

This works only if every caller uses the exact same lock and callbacks do not re-enter and deadlock. Avoid holding external locks across callbacks or uncontrolled code whenever possible.

### 15.2. Dedicated worker/actor

All commands are dispatched to a single worker. That worker owns the library instance and executes calls sequentially. Callers receive results via futures or response queues.

The benefit is centralizing state/lifetime management. The trade-off is queueing delay, throughput limits, and needing backpressure policies.

### 15.3. One instance per worker

If the library supports independent instances, each worker owns a dedicated instance. This increases concurrency at the cost of memory/resources and still requires checking for global state shared across instances.

### 15.4. Immutable snapshots

If configuration data can be constructed immutably and shared read-only, multiple threads can read without write locks. On updates, build a new snapshot and publish it via proper synchronization.

## 16. Example: multi-worker image-processing library

A service receives images and uses a native library to decode, resize, and encode.

### 16.1. Risks

- Decoder uses a global scratch buffer.
- A codec instance holds per-frame state.
- Progress callbacks execute while the codec mutex is held.
- Output pointers remain valid only until the next call.
- The library retains input pointers for async tasks.
- SIMD or color-management dependencies use global caches.

### 16.2. Control design

1. Verify whether the library supports multiple instances or concurrent use of one instance.
2. Create one codec instance per worker if the contract allows.
3. Keep input/output buffers alive until operations complete.
4. Do not make nested API calls from callbacks unless documented safe.
5. Enqueue progress callbacks if calling back into the application is needed.
6. Use an external mutex or dedicated worker if the library only allows sequential access.
7. Wait for all operations and callbacks to finish before destroying instances.

```mermaid
flowchart TD
    A["Request queue"] --> B["Worker scheduler"]
    B --> C["Worker 1 + Codec instance 1"]
    B --> D["Worker 2 + Codec instance 2"]
    B --> E["Worker N + Codec instance N"]
    C --> F["Result / callback queue"]
    D --> F
    E --> F
    F --> G["Application response handler"]
    G --> H["Release buffers and instances after completion"]
```

If a codec is safe only when a single instance is invoked sequentially, instead of sharing one instance across workers, use a dedicated codec worker or guard the full operation with a lock. Choose based on contracts and throughput metrics.

## 17. Measurement and diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Concurrent calls | Library calls executing simultaneously |
| Per-instance concurrency | Threads currently accessing the same instance |
| Lock wait/hold duration | Time spent waiting on and holding locks |
| Callback reentry count | Frequency of callbacks re-entering the API |
| Deadlock/watchdog events | Detected lack-of-progress incidents |
| Queue depth | Commands awaiting a serial worker |
| Worker utilization | Worker load while calling the library |
| Init/shutdown duration | Time to initialize and close the library |
| Outstanding operations | Non-terminal operations/callbacks remaining |
| Buffer lifetime violations | Use-after-free, premature reuse, or leaks |
| Error by thread/instance | Error distribution across threads and instances |
| Dependency version/configuration | Actual deployed dependency versions and config |

### 17.1. Symptoms and likely causes

| Symptom | Possible cause | Investigation direction |
| --- | --- | --- |
| Output mixed between two requests | Static/shared buffer or unprotected instance state | Check ownership and per-instance contracts |
| Crashes only when adding workers | Data race or non-thread-safe dependency | Stress testing, race detectors, and dependency versions |
| Deadlock when callback calls API | Callback runs while internal lock is held | Check callback lock context and reentrancy |
| Error occurs on another thread | Unexpected thread affinity or callback dispatch | Log thread IDs and executors |
| Output pointer contents mutate | Internal buffer overwritten by next call | Check output lifetime and copy requirements |
| Crash during shutdown | Destroyed while operations/callbacks remain active | Check outstanding operation counts and quiescence |
| Last error mismatches call | Global error state overwritten by another thread | Check error storage scope |
| Worker queue grows continuously | Library serialized or slow dependency | Inspect queue depth, lock wait, and throughput |
| Memory grows per request | Reference/retain leaked or retained by callbacks | Track ownership and outstanding references |

### 17.2. Investigation workflow

1. Identify the library version and all related dependencies.
2. Read thread-safety contracts at function, instance, callback, and lifecycle levels.
3. Log thread ID, instance ID, and operation ID for each call.
4. Inspect global/static state, caches, buffers, and error storage.
5. Reproduce using multiple threads on a single instance; compare against separate instances.
6. Check whether callbacks re-enter or execute synchronously.
7. Record lock order, lock waits, and hold durations.
8. Inspect init/shutdown and object lifetimes while operations are active.
9. Use race detectors or suitable verification tools where available.
10. Benchmark throughput across external locks, serial workers, and per-worker instances.

## 18. Safe design principles

- **Read exact guarantee scopes:** distinguish library-wide, per-function, and per-instance thread safety.
- **Do not infer reentrancy from thread safety:** callbacks or hooks may re-enter while state is incomplete.
- **Inventory shared state:** including caches, static buffers, singletons, allocators, and dependencies.
- **Clarify buffer contracts:** borrowed, copied, retained, or transferred, and exact lifetimes.
- **Avoid callbacks under locks:** update state, release locks, then invoke callbacks where design permits.
- **Enforce lock ordering:** prevent lock inversion between callers and libraries.
- **Respect thread affinity:** dispatch to the required executor/thread when APIs demand it.
- **Manage init/shutdown:** never destroy while calls or callbacks are active.
- **Protect object lifetimes:** atomic reference counts do not replace ownership protocols.
- **Scope errors to operations:** avoid shared global last-error buffers.
- **Include dependencies:** call-chain thread safety depends on every component.
- **Serialize deliberately:** use external mutexes, serial workers, or per-worker instances based on contracts and data.

## 19. Common misconceptions

**“A thread-safe library means all objects can be shared freely.”** False. Only separate instances may support parallel calls; sharing one instance may require external synchronization.

**“Thread-safe means reentrant.”** False. Internal mutexes protect across threads yet deadlock if a callback calls back into the API before the outer call releases the lock.

**“Reentrant means no synchronization is needed.”** False. Caller data shared across threads can still suffer data races.

**“Read-only functions are always thread-safe.”** Not necessarily. They may update caches, run lazy initialization, or touch last-access state.

**“Thread-local storage eliminates all shared state.”** False. Objects, buffers, callbacks, and dependencies may still be shared.

**“Recursive mutexes solve all callback reentrancy.”** False. They do not fix lock inversion, invalid state transitions, or lifetime bugs.

**“An instance can be destroyed as soon as new requests stop arriving.”** False if active operations/callbacks still reference the instance.

**“Atomic reference counting makes an object thread-safe.”** False. It only protects the count per semantics without synchronizing internal fields or ensuring safe retain before final release.

**“Only check the main library, not its dependencies.”** False. One unsafe dependency can make the entire call chain unsafe.

## 20. Self-check

**Question 1.** How do thread safety and reentrancy differ?

**Answer:** Thread safety handles concurrent calls from multiple threads under contract. Reentrancy handles a new invocation arriving before a previous invocation finishes, including on the same thread.

**Question 2.** What problem can arise in a thread-safe library that holds a mutex across a callback?

**Answer:** A callback re-entering the library may block on the mutex that the outer call releases only after the callback returns, causing deadlock.

**Question 3.** Can separate instances be safe while sharing one instance is unsafe?

**Answer:** Yes. State may reside per instance; the library may support parallelism only when each worker owns its own instance.

**Question 4.** Why might a getter function not be thread-safe even without modifying business data?

**Answer:** It may use a static scratch buffer, update a cache, perform lazy initialization, or touch global last-error state.

**Question 5.** When a library is not thread-safe, how does a dedicated worker help?

**Answer:** It serializes all calls through a single owner thread so the library is accessed from one control flow; the trade-off is needing a queue and backpressure.

**Question 6.** Why must shutdown wait for running callbacks and operations?

**Answer:** They may still reference the instance, buffers, or global state. Early destruction can trigger use-after-free or crashes.

**Question 7.** Can a thread-local error buffer be retained and read from another thread?

**Answer:** Do not assume so. The pointer may be valid only on the originating thread and within API-defined lifetimes; copy errors to caller-owned memory before crossing threads.

**Question 8.** If a library is thread-safe yet its dependency is not, what is the result?

**Answer:** The entire call chain can remain unsafe. Upgrade, isolate, or serialize calls to the dependency per contract.

**Key takeaway:** When using libraries concurrently, identify thread safety at the function, instance, callback, and lifecycle levels, and evaluate reentrancy separately. Shared state can hide in static buffers, caches, singletons, error states, or dependencies. Callbacks firing while locks are held can deadlock; shutdown before operations finish can break lifetimes. If a library lacks concurrency support, serialize via external mutexes/dedicated workers or use separate instances if guaranteed. Every decision must rest on ABI/API contracts and the entire dependency set in the runtime of programs and software in general, independent of any specific programming language.
