# Callbacks, Inbound Call Flows, and Cross-Environment Error Propagation

A program can call functions in another library, yet the call direction can also reverse: the program registers a function so a library, operating system, plugin host, or another runtime can call back when an event occurs. That mechanism is called a **callback**. When callbacks cross boundaries between modules, processes, or runtimes, the system must agree on function representation, argument passing, result return, memory management, and error handling.

This boundary is typically described by the **ABI (Application Binary Interface)**. An ABI defines how compiled components interact at the binary level, including calling conventions, argument passing, data types, struct layouts, symbols, return rules, and sometimes unwinding or error-handling mechanisms. Two components can use different languages yet still interoperate if they adhere to a shared ABI and data contract.

When a callback travels from a native library into a managed runtime, from a plugin into a host, or from the OS into an application, three flows must be clarified:

- **Inbound call flow (entry/call-in):** who invokes the callback, which thread or execution context it runs on, and which APIs it may call back into.
- **Return path:** under which ABI the callback returns results, and who resumes work once the callback finishes.
- **Error path:** whether errors are returned via status, error objects, exceptions, separate callbacks, or an asynchronous channel.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtime Independent of Programming Language**. Runtime here refers to the runtime of programs and software in general, not specific to any single language. Examples use pseudocode and system concepts; exact rules depend on ABI, OS, runtime, compiler, and library.

## 1. What Is a Callback?

A callback is a function or callable supplied by one component to another so the recipient can call back at an agreed time or under agreed conditions.

Instead of the library dictating all behavior, the caller passes an extension point so the library can report results, request processing, or transfer control back to the application.

Conceptual example:

~~~text
register_callback(on_data, context)

library_receives_data():
    on_data(data, context)
~~~

A callback may be invoked:

- Immediately inside the registration call or current API call.
- Later on the same thread.
- On a library worker thread.
- On an event loop or UI thread.
- Inside an execution context managed by the OS or framework.
- Repeatedly until unregistered or the resource ends.

The word callback merely describes the call-back role; it does not by itself specify synchronous vs. asynchronous, which thread, invocation count, or error propagation. Those must reside in the contract.

## 2. Normal Call Flow vs. Inbound Callback Flow

In a normal call, the application calls the library and waits for the library to return. With callbacks, the library can call back into application code while the library call is running or at a later point.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant L as Library / host
    A->>L: Call API and pass callback
    L-->>A: Store callback/context
    L->>L: Perform work
    L->>A: Invoke callback on result/event
    A->>A: Process callback
    A-->>L: Return status or result
    L-->>A: API continues or completes
~~~

Crucially, a callback creates a control flow running backward across the module boundary. The library must invoke the application's function using the exact ABI agreed upon by both sides, and the application must obey the library's callback rules.

## 3. ABI Is the Binary Contract

The ABI defines binary details that components must agree upon to call functions and exchange data. Typical parts include:

- Calling convention: whether arguments sit in registers or on the stack, who cleans the stack.
- Return value rules: where the return value resides and its structure.
- Register preservation: which registers caller or callee must preserve.
- Stack alignment and layout.
- Data types, sizes, alignment, and struct layout.
- Symbol names, symbol visibility, and linking.
- Rules for passing pointers, strings, arrays, and callbacks.
- Ownership, allocator, and lifetime rules if specified by the API.
- Exception/unwinding and error representation if supported by the ABI.

Functions with the same name and logic can still be binary-incompatible if calling conventions or parameter layouts differ. A callback function pointer must adhere to the exact ABI, not merely have a similar parameter count.

## 4. Callback Signatures and Calling Conventions

A callback signature specifies parameter types, return type, and calling convention. Example abstract contract:

~~~text
Callback(
    event_type,
    payload_pointer,
    payload_size,
    user_context
) -> callback_status
~~~

Both sides must agree on:

- Parameter count and order.
- Type and size of each parameter.
- Alignment and parameter passing method.
- Nullability rules for pointer arguments.
- Return type and meaning of every value.
- Calling convention and ABI version.
- Thread-safety and reentrancy.
- Lifetime of payload and user context.

Never pass a function pointer with a "close enough" signature hoping the ABI converts it automatically. Wrong calling conventions or parameter types can corrupt registers, stack, or data, with bugs appearing only on specific architectures.

## 5. Function Pointers and Stateful Callables

A native function pointer usually points to executable code with a fixed signature. Yet a callable in a high-level runtime may bundle code with an environment, such as a closure capturing variables.

Thus, a closure cannot necessarily be cast directly to a C or raw ABI function pointer. Some runtimes must synthesize a trampoline or adapter matching the ABI, storing the managed context separately.

Common pattern:

~~~text
native_callback_function(event, context):
    managed_callable = lookup_or_recover(context)
    result = invoke_managed_callable(managed_callable, event)
    return convert_result_to_abi(result)
~~~

A trampoline bridges the runtime's callable representation and the function pointer callable by an external ABI. It is also the right place to validate context, catch exceptions, and convert data types.

## 6. User Context and Opaque Pointers

Callback APIs commonly accept a context/user-data parameter so callers can attach per-registration state. The library need not inspect context contents; it simply passes that value back when invoking the callback.

Example:

~~~text
context = create_application_state()

register_callback(
    callback = on_event,
    user_context = context
)

on_event(event, user_context):
    state = recover_application_state(user_context)
    update_state(state, event)
~~~

The context may be an opaque pointer, integer token, or handle. The contract must determine:

- Who creates and owns the context.
- Until when the context must remain alive.
- Whether the library retains the context after registration returns.
- Whether the same context can be shared across multiple callbacks.
- Who frees the context and when.
- Whether a running callback can access the context during unregistration.

Never pass the address of a stack-local variable if the callback may be invoked after the registration function returns.

## 7. Lifetime: Register, Invoke, Unregister, and Release

Callbacks have their own lifecycle. Unregistering usually prevents future invocations, yet not every API guarantees active invocations have finished when unregister returns.

~~~mermaid
stateDiagram-v2
    [*] --> Unregistered
    Unregistered --> Registered: Register callback
    Registered --> Invoking: Event arrives
    Invoking --> Registered: Callback returns
    Registered --> Unregistering: Unregister
    Invoking --> Unregistering: Unregister while callback in flight
    Unregistering --> Quiescent: No new/in-flight calls
    Quiescent --> Unregistered: Release context
~~~

A safe contract distinguishes:

- **Disable:** stop scheduling new callbacks.
- **Unregister:** detach callback from the event source.
- **Drain/quiesce:** wait for already-started callbacks to finish.
- **Release context:** free user data once no callbacks can access it.
- **Unload module:** unload code containing the callback after all invocations finish.

Freeing context or unloading the module right after unregister while a callback is still running can cause use-after-free or jumps into unloaded code.

## 8. Synchronous vs. Asynchronous Callbacks

A **synchronous callback** is called immediately within the API's execution flow or before the API returns. The caller can observe callback results before the initial call returns.

An **asynchronous callback** is called later, typically on an event loop or worker thread. The API that registers or starts work may return before the callback runs.

| Property | Synchronous Callback | Asynchronous Callback |
| --- | --- | --- |
| Invocation timing | On the current call stack | Later, via scheduler/event source |
| Thread | Usually calling thread unless contract specifies otherwise | May be a worker/event-loop thread |
| Context lifetime | At least until call completes | Must survive until callback and all related operations finish |
| Error propagation | Can return via call stack/status | Needs result callback, future, queue, or error channel |
| Reentrancy | May call right back into current API | May run concurrently or after state has changed |
| Shutdown | API can wait for callback completion | Requires cancel, drain, or join per contract |

Function names like `register` or `start` do not indicate whether callbacks are sync or async. Check the contract, including failure behavior.

## 9. Thread Affinity and Execution Context

Callbacks may execute on the caller's thread, an internal library thread, an OS-managed thread, or a designated event loop. This is a vital part of the ABI/application contract.

Determine:

- Does the callback always run on a fixed thread?
- Can multiple callbacks execute concurrently?
- Is the callback allowed to call host/runtime APIs?
- Must work be dispatched to a UI/main thread?
- Is the thread tied to runtime state, garbage collector, or thread-local storage?
- Can the callback run in a restricted signal/interrupt context?

A callback running on a thread not attached to a managed runtime may not be allowed to access managed objects directly. The host may need thread attach/detach APIs or to dispatch work onto a suitable runtime thread.

Never assume a callback runs on the thread that registered it.

## 10. Reentrancy: Callbacks Calling Back Into the Library

Reentrancy occurs when a running API invokes a callback, and that callback invokes an API on the same library or a related component before the original call finishes.

Example:

~~~text
library_operation():
    lock(internal_mutex)
    invoke_callback()
    continue_operation()
    unlock(internal_mutex)

application_callback():
    library_query()  # may attempt to re-acquire internal_mutex
~~~

If the library holds a non-recursive lock while invoking a callback and the callback calls an API needing that lock, the system can deadlock. Even without deadlocking, the callback might observe state mid-transaction or with broken invariants.

The contract should state whether callbacks may make reentrant API calls, whether the library holds locks during callbacks, which state is already committed, and which APIs are safe to call back into. Good designs avoid invoking external code while holding internal locks.

## 11. Concurrent Callbacks and Shared State

If a library invokes callbacks on multiple worker threads, multiple invocations may access application context or state concurrently.

Choose an explicit model:

- Serialize all callbacks onto a single executor.
- Allow concurrent callbacks and require callbacks to be thread-safe.
- Partition callbacks by key or resource.
- Use a queue so callbacks only enqueue lightweight work for dedicated workers.
- Use locks/atomics to protect shared state.

If an API guarantees sequential callbacks, state the scope clearly: per registration, per object, per connection, or process-wide. Two distinct registrations may still run concurrently.

## 12. Callbacks on Event Loops and Non-Blocking Rules

An event loop typically handles many event sources on one thread or a small thread pool. A slow callback blocks other callbacks, increasing latency and building backlogs.

Event-loop callbacks should:

- Perform short, bounded work.
- Avoid blocking on network/disk if the runtime requires nonblocking behavior.
- Avoid holding locks for long periods.
- Offload heavy work to worker pools.
- Return control to the event loop promptly.
- Handle cancellation and shutdown per contract.

If a callback must wait on an async operation, submit the operation and continue upon completion rather than blocking the dispatch thread.

## 13. Callbacks Across Runtime Boundaries

A callback may cross from native code into a managed runtime, from a plugin into a host, or from an embedded runtime into the host application.

Differences to handle include:

- Function/callable representation.
- Thread attachment to the runtime.
- Garbage collectors and object handles.
- String encoding and string lifetime.
- Exception models.
- Memory allocators.
- Thread-local state and runtime initialization.
- Shutdown ordering across host, plugin, and runtime.

Do not hold raw pointers to managed objects if the runtime requires handles/roots to stop the garbage collector from moving or collecting them. Adapters must use runtime-supported interop mechanisms.

## 14. Cross-Process or Network Callbacks Are Not Direct Function Pointers

Function pointers only make sense within the right address space and ABI. They cannot be sent over a network for another process or machine to call directly.

When a callback crosses a process boundary, the system typically translates it into an IPC message, RPC request, event subscription, or protocol command. The receiver uses a registration ID, endpoint, or routing key to find a local handler.

~~~mermaid
flowchart LR
    A["Process A: callback registration"]
    A --> B["IPC / RPC message"]
    B --> C["Process B: dispatch table"]
    C --> D["Local handler"]
    D --> E["Response / error message"]
    E --> A
~~~

In this model, a callback is a logical concept. The underlying mechanism is message exchange; timeouts, retries, authentication, correlation IDs, and serialization are needed. Never pass raw pointers or code addresses between processes.

## 15. Data and Argument Types Across the ABI

Both sides must agree on the layout and semantics of callback data:

- Integer width and signedness.
- Floating-point representation.
- Boolean representation.
- Enum width and valid values.
- Struct field order, size, alignment, and padding.
- Pointer width and null representation.
- Array length and ownership.
- String encoding, terminator, and length.
- Payload versioning.

Types with the same name in two runtimes do not necessarily share binary layouts. For instance, booleans, enums, or strings may have different representations. Using stable ABI types like fixed-width integers and sized/versioned structs is usually safer for long-term interop.

## 16. Ownership of Parameters and Return Values

Callbacks may receive pointers to payloads or return pointers to results. The contract must identify who owns memory and who is responsible for freeing it.

Common models:

- **Borrowed input:** callback may only read/use during callback execution.
- **Transferred ownership:** ownership transfers to callback or caller.
- **Copied data:** recipient receives an independent copy.
- **Opaque handle:** data is managed by the API; must be released via matching functions.
- **Caller-provided buffer:** caller allocates the buffer and states capacity.

Do not free memory allocated by another runtime using your own allocator unless the contract guarantees compatible allocators. Safely, the module creating data also supplies the matching destroy/release function.

## 17. Exceptions Should Not Arbitrarily Cross an ABI Boundary

One runtime's exceptions may rely on unwind metadata, stack frame layouts, personality routines, or runtime-specific state. Another runtime may neither understand nor support that mechanism.

If an exception crosses an incompatible boundary, consequences can include:

- Stack failing to unwind properly.
- Destructors/finalizers failing to run as expected.
- Corrupted runtime state.
- Unrecognized exception types.
- Process termination or ABI-undefined behavior.

The safe rule is catching exceptions on the originating runtime side, then translating them into status codes, error objects, or error callbacks per the ABI. Only allow exceptions across boundaries when both sides explicitly share a compatible unwind contract.

## 18. Propagating Errors via Status Codes

A simple ABI commonly returns a status code:

~~~text
status = perform_operation(input, output)

if status != SUCCESS:
    handle_status(status)
~~~

Status codes fit when a stable binary interface with minimal runtime coupling and multi-language reach is needed.

Specify:

- Success value and each error category.
- Whether status is a fixed-width enum.
- Whether unknown/future-version error codes exist.
- Whether outputs are valid when status fails.
- Whether partial results are possible.
- Whether callers may retry.
- Which API retrieves error details.

Do not use ambiguous numeric values without an error domain or documentation. If multiple modules can return the same number, callers need to know which error namespace it belongs to.

## 19. Error Objects and Error Domains

When richer details are needed, an API may return an error object or a result struct carrying status and details.

An error record may contain:

~~~text
domain:
code:
message:
cause:
operation:
resource:
retryable:
correlation_id:
detail_handle:
~~~

An **error domain** identifies the source/namespace of an error code, such as OS, transport, protocol, database, or application. Code 5 in one domain may differ from code 5 in another.

Human-readable messages should not be the sole basis for machine logic decisions. Callers should branch on domain + code or typed statuses; messages may be localized or change.

Error objects also require explicit ownership/lifetime rules: must the caller release it, is the message borrowed, what is the maximum cause-chain depth, and can the object be retained after the callback?

## 20. Propagating Errors via Asynchronous Callbacks

In asynchronous callbacks, errors occur after the initiating API has already returned. Hence, the initiating function's return value can only report whether registration/submission succeeded, not subsequent operational errors.

An API may use a completion callback:

~~~text
start_operation(input, on_complete, context)

on_complete(status, result, error, context):
    if status == SUCCESS:
        consume(result)
    else:
        record(error)
~~~

Alternatively, use futures/promises, event queues, or error channels. The contract must clarify whether the completion callback is invoked exactly once, can be canceled, may be skipped if submit fails, or has a separate cancellation callback.

If the completion callback itself can fail, define whether callback errors are logged, where they are routed, or whether they affect the original operation. Errors cannot propagate back up a call stack that has already exited.

## 21. Error Propagation Across Multiple Layers

An operation may traverse several layers: application, adapter, native library, OS, and remote service. Each layer may translate errors.

~~~mermaid
flowchart TD
    A["Application"]
    B["Interop adapter"]
    C["Native library"]
    D["OS / transport"]
    E["Remote service"]
    A --> B --> C --> D --> E
    E -.->|"Error at source"| D
    D -.->|"Map / wrap"| C
    C -.->|"Preserve cause"| B
    B -.->|"Stable API error"| A
~~~

A well-formed error preserves:

- Original error domain and code.
- Operation in progress.
- Associated resource or endpoint.
- Cause chain across translations.
- Retryability and transient/permanent classification.
- Correlation/request ID.
- Partial progress if the operation is non-atomic.

Do not flatten every error into a generic message like "operation failed." Nor let callers depend on internal OS or library error message strings.

## 22. Thread-Local Last-Error and Easily Overwritten Errors

Some OS or library APIs provide a last-error mechanism, such as thread-attached error state. Callers must read the error immediately after a failed call per contract.

If another API is called before retrieving the error, the value may be overwritten or no longer correspond to the original call. Last-error also does not automatically propagate across threads or into async callbacks.

Safe pattern:

~~~text
result = system_call()

if result indicates failure:
    error_code = get_last_error_immediately()
    translate_and_record(error_code)
~~~

Never store last-error globally across multiple threads. When moving an error to another thread, copy code/domain/details into an independently owned error object or message.

## 23. Callback Errors vs. Original Operation Errors

There are at least two distinct kinds of errors:

1. **Operation error:** work performed by the library or runtime failed.
2. **Callback error:** the application handler failed while processing a notification or result.

Both can happen together. For instance, the operation succeeded yet the callback failed to update state; or the operation failed and then the callback errored while logging.

The contract must define whether the library interprets callback return values, catches callback exceptions, whether callback errors cancel other operations, and which error is primary/cause.

Do not silently replace an operation error with a callback error or vice versa. Store both in an error aggregate or log separately with the same correlation ID.

## 24. Cancellation and Errors While Callbacks Run

Cancellation is a control request, not necessarily an error. A callback may receive a cancellation notification or a completion with canceled status.

Distinguish:

- Cancel requested.
- Cancel accepted.
- Operation actually stopped.
- Callback already started and cannot stop instantaneously.
- Side effects already committed before cancellation arrived.
- Resources released after callback completes.

If unregistering a callback while an invocation is running, the API must define whether it waits for that callback. If canceling from inside the callback, avoid deadlocks caused by waiting for the current invocation itself to end.

## 25. Versioning and ABI Stability

Callback APIs are often shared across multiple versions of libraries or plugins. They need ways to evolve without breaking older binaries.

Common techniques:

- Version numbers on APIs or callback tables.
- Structs with size/version fields.
- Reserved fields for future expansion.
- Opaque handles instead of exposing internal layout.
- Fixed-width integers and clear enum representations.
- Symbol versioning or versioned entry points.
- Feature negotiation/capability queries.
- Backward compatibility and deprecation rules.

Never add fields to public structs without checking alignment, size, and how old callers allocate buffers. A callback table can be passed alongside struct size so the host reads only fields the plugin actually supports.

## 26. Shutdown Order Across Host, Plugin, and Callbacks

A common failure happens when a host unloads a plugin or shuts down a runtime while callbacks can still be invoked.

A safe shutdown generally follows:

1. Stop accepting new work.
2. Prevent event sources from emitting new callbacks.
3. Unregister callbacks.
4. Cancel pending operations if permitted by contract.
5. Drain in-flight callbacks/invocations.
6. Release user contexts and object handles.
7. Detach threads from runtime if needed.
8. Unload modules or destroy the runtime last.

Exact order depends on the host and API. The rule is that code and data needed by callbacks must remain alive until no call can possibly access them.

## 27. Security at the Callback Boundary

A callback is a call-in point to another component's code. If untrusted plugins or modules can register callbacks, the host must control permissions and passed data.

Considerations:

- Authenticate registration source and granted permissions.
- Avoid passing sensitive pointers unnecessarily.
- Validate lengths, counts, enums, and pointers before use.
- Bound callback execution time and resource usage.
- Avoid running callbacks in privileged contexts unnecessarily.
- Prevent callbacks from corrupting internal state while invariants are unprotected.
- Enforce timeouts/cancellation for callbacks from external processes or services.
- Isolate plugin crashes if high reliability is required.

Do not treat a function pointer or registration token as sufficient proof of identity or authority. Permissions must be enforced by the host/security model.

## 28. Testing and Diagnosing Callback Boundaries

An ABI/callback test suite should cover:

- Normal callback calls and argument/return checks.
- Callbacks receiving null, empty payloads, or boundary sizes per contract.
- Sync and async callbacks.
- Callbacks on different threads or multiple concurrent threads.
- Reentrant callbacks calling back into APIs.
- Callbacks throwing exceptions or returning errors.
- Unregistering while callbacks are running.
- Shutdown/unloading with in-flight operations.
- Expired or prematurely freed contexts.
- ABI mismatches, version mismatches, and differing struct sizes.
- Error codes/domains preserved across layers.
- Cancellation and timeouts at every stage.

Logs/traces should record registration ID, callback ID, thread ID, operation ID, correlation ID, call/start/end timestamps, status, and error domain/code. Avoid logging raw pointers or sensitive data unnecessarily.

## 29. Checklist for Designing Callback and Error Contracts

- [ ] ABI and calling convention explicitly specified.
- [ ] Callback signature, parameter layout, and return type stable.
- [ ] Callables/closures adapted with appropriate trampolines if needed.
- [ ] User context has explicit ownership and lifetime.
- [ ] Sync vs. async callback execution defined.
- [ ] Thread affinity and concurrency defined.
- [ ] Reentrancy and lock policies defined.
- [ ] Unregister, cancel, drain, and shutdown semantics clear.
- [ ] Payloads, strings, buffers, and error objects have clear ownership.
- [ ] Exceptions handled at boundary or ABI unwind explicitly compatible.
- [ ] Error domain/code and cause chains preserved.
- [ ] Callback errors separated from operation errors.
- [ ] Last-error read at the right time and on the right thread.
- [ ] API includes versioning and compatibility rules.
- [ ] Tested for crashes, races, duplicate invocations, and unloading.

## 30. Misconceptions to Avoid

**"A callback is just passing a function pointer."** No. It also involves calling conventions, contexts, lifetimes, threading, reentrancy, and error contracts.

**"Functions with matching signatures are ABI-compatible."** No. Calling conventions, layouts, alignments, and return conventions must also match.

**"Closures can be passed directly as function pointers."** Not necessarily. Closures carry captured environments; trampolines and contexts are usually needed.

**"Unregister means no callbacks are running anymore."** Not necessarily. In-flight invocations may remain; drain/quiesce is required per contract.

**"Callbacks always run on the registering thread."** No. They may run on worker, event-loop, or OS-managed threads.

**"Async callbacks can return errors from the start function."** No. The start function has already returned before errors occur; a separate completion/error channel is needed.

**"Exceptions can cross any ABI."** No. Unwind/runtime models must match; otherwise, catch and translate at the boundary.

**"All error codes with the same number mean the same thing."** No. Error domains and per-API contracts are needed.

**"Last-error is process-wide state."** No. Many APIs attach it per thread and require reading immediately after a failed call.

**"Closing a plugin automatically stops callbacks."** No. New callbacks must be blocked and active invocations drained before unloading code/contexts.

**"Callback success means the operation succeeded."** No. Callbacks may only report status; check operation status and callback status separately.

## 31. Takeaways

Callbacks allow a component to call back into another component that registered a handler. When callbacks cross an ABI or runtime boundary, both sides need an explicit binary and lifecycle contract.

Remember:

1. **ABI is the contract:** calling conventions, signatures, layouts, returns, and error representations must match.
2. **Entry flow must be clear:** when callbacks run, on which thread, and in which execution context.
3. **Contexts must outlive invocations:** unregister does not by itself prove invocations have finished.
4. **Reentrancy and concurrency must be defined:** avoid deadlocks, races, and inconsistent state.
5. **Exceptions do not cross boundaries automatically:** catch and translate into statuses/error objects if unwinding is incompatible.
6. **Errors have domains and origins:** preserve original codes, causes, operations, and correlation IDs.
7. **Async errors need dedicated channels:** completion callbacks, futures, queues, or error events.
8. **Shutdown must drain:** release contexts or unload modules only when no callback can possibly execute.

A reliable callback boundary does more than transfer control. It defines who owns data, who finishes calls, under what conditions callbacks run, and where errors propagate. When these rules are specified in the ABI and honored by runtimes and integrated components, programs can interoperate safely across diverse modules and execution environments, independent of programming language.
