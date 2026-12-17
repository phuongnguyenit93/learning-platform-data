# Sequence, Branching, Loops, and Control Transfer

When a program executes, the system must determine **which step is executed next**. Sometimes the program moves through operations one after another; sometimes it selects one of several paths; sometimes it repeats a group of operations; and sometimes it transfers control to a function, an event handler, another thread, or another component.

The set of rules that determines the execution path is called **control flow**. Understanding control flow helps explain how a program progresses, why a branch is chosen, when a loop stops, and when execution control is transferred elsewhere.

This lesson belongs to the **Control Flow** chapter of **RUNTIME_FUNDAMENTALS**. Runtime in this lesson refers to the runtime of programs and software in general, not tied to a specific programming language. Sequence, branching, and iteration structures are presented conceptually; they can be represented in source code, intermediate representations, machine code, interpreters, or system orchestration mechanisms.

## 1. What Is Control Flow?

**Control flow** describes the order and conditions a program uses to transition from one execution operation to the next. It answers the questions:

- After the current operation, which step will run?
- Which condition determines which path is chosen?
- How many times does a group of operations repeat, and when does it stop?
- When calling another component, how is control transferred and returned?
- When an error, event, or stop request occurs, how does the execution path change?

At the machine level, the CPU maintains the position of the next instruction (typically described by a **program counter/instruction pointer**). After each instruction, this position usually advances to the next instruction; jump, function call, return, or exception mechanisms can change the continuation position. At the runtime level, an interpreter, virtual machine, event loop, or scheduler also maintains equivalent state to determine which unit of work is processed next.

Therefore, control flow is not merely keywords in source code. It is **how execution actually progresses through operations**.

## 2. The Four Fundamental Structures

Most programs can be described by combining four structures:

1. **Sequence:** executing operations in order.
2. **Selection/branch:** choosing a path based on a condition or result.
3. **Iteration (loop):** repeating a group of operations until a stop condition is met.
4. **Control transfer:** transferring to a function, procedure, handler, task, or another execution context, and then potentially returning or terminating.

These structures can be nested. A branch can contain a loop; a loop can call a function; a function can raise an error causing control to transfer to a handler.

## 3. Sequence: Step-by-Step Execution in Order

**Sequence** is the most basic structure: a subsequent operation executes after the preceding operation completes according to program rules.

```text
read data
validate data
compute result
write result
```

Control flow:

```mermaid
flowchart TD
    A["Start"] --> B["Read data"]
    B --> C["Validate data"]
    C --> D["Compute result"]
    D --> E["Write result"]
    E --> F["Continue / finish"]
```

Sequence helps express dependency order: if the computation step requires the read data, the read step must complete or provide valid data before computation.

However, **order in code does not always equate to completion order of all external activities**. An operation may issue an asynchronous I/O request and return control immediately; the external work completes later. In that case, the program needs callbacks, futures, promises, events, or equivalent mechanisms to determine the next step.

### 3.1. State Determines Progression

Each operation may produce a result or modify state. The next step needs to use that exact result. For example:

| Step | Input | Possible outcomes |
| --- | --- | --- |
| Read file | Path | Data, EOF, or error |
| Parse data | Read content | Valid structure or format error |
| Compute | Valid data | Result or business logic error |
| Write result | Computed result | Success or storage error |

A sequence of operations must define how to handle unexpected outcomes. Ignoring an error state and continuing as if the previous step succeeded can cause the program to produce corrupt data.

## 4. Branching: Choosing a Path by Condition

**Branching** occurs when state or a condition determines that the program continues along one of several paths.

Example:

```text
if balance is sufficient:
    accept transaction
else:
    reject transaction
```

Diagram:

```mermaid
flowchart TD
    A["Receive request"] --> B{"Balance sufficient?"}
    B -->|Yes| C["Accept transaction"]
    B -->|No| D["Reject transaction"]
    C --> E["Return result"]
    D --> E
```

### 4.1. Conditions and Mutually Exclusive Branches

A decision may have two branches or many branches. Conditions need to be evaluated under defined rules; if there are multiple consecutive conditions, the order of checks can affect the outcome.

Example:

```text
if data is invalid:
    return input error
else if user lacks permission:
    return permission error
else if resource is unavailable:
    return temporary error
else:
    perform operation
```

Here, when multiple conditions are simultaneously true, the chosen branch depends on priority order. If permission errors are meant to take precedence over data errors, the checking order must reflect that policy.

### 4.2. Branching Is Not Only True/False Conditions

A program can select a path based on:

- Data values or current state.
- The type of message or event received.
- The result of an I/O operation.
- Error or exception state.
- The state of a state machine or orchestrator.
- A selection result from a routing table or configuration rules.

In machine code, branching can be implemented with conditional jump instructions. In an interpreter, it can be a branch selection operation in bytecode or IR. In a workflow engine, it can be transitioning to the next node based on the previous step's result.

## 5. Loops: Repeating Until a Stop Condition

A **loop** allows re-executing a group of operations. It typically has three components:

1. **Initialization:** setting up a counter, state, or data source.
2. **Continuation condition:** deciding whether to perform another iteration.
3. **Update:** modifying state so the next iteration progresses and can eventually stop.

Example iterating over records:

```text
set position = first record
while records remain:
    process current record
    move to next record
```

Diagram:

```mermaid
flowchart TD
    A["Initialize"] --> B{"Records remain?"}
    B -->|Yes| C["Process record"]
    C --> D["Move to next record"]
    D --> B
    B -->|No| E["End loop"]
```

### 5.1. Pre-Condition Loops

The condition is checked before each iteration. If the initial condition is not met, the loop body may not run even once.

### 5.2. Post-Condition Loops

The loop body runs at least once before checking the continuation condition. This style is useful when the program needs to perform an operation before deciding whether to repeat.

### 5.3. Collection Iteration Loops

An iterator or collection traversal mechanism can automatically manage the current position and end-of-data condition. Essentially, there is still fetching an element, processing it, and moving to the next element.

### 5.4. Intentional Infinite Loops

A service or event loop may continue operating until it receives a stop request. This is an intentional loop, yet it still needs an exit condition and a waiting mechanism:

```text
while no stop request:
    event = wait_for_event(timeout)
    if event exists:
        handle(event)
    check control requests
```

An infinite loop is not automatically a bug. It becomes a problem if there is no proper exit path, no waiting when idle, or an inability to respond to control events.

### 5.5. Reasons a Loop Fails to Terminate

- The stop condition is never reached.
- Control variables or state are not updated.
- Input data continually repeats or the data source cannot signal exhaustion.
- A wait operation lacks a timeout or cancellation signal.
- An error branch jumps back to the start of the loop without limiting retry attempts.

To control loops, one must clearly define the **continuation condition, stop condition, per-iteration progress, and behavior on error**.

## 6. Control Transfer via Call and Return

When a code segment needs to perform work encapsulated in a function, procedure, or processing unit, the program **calls** that unit. Control transfers to the starting point of the called unit; when the unit finishes, it can **return** to the caller's continuation position.

```mermaid
sequenceDiagram
    participant C as Calling code
    participant F as Handler function
    C->>F: Call function with parameters
    F->>F: Perform internal steps
    F-->>C: Return result
    C->>C: Continue after call
```

To support calls, the execution environment usually must save certain state:

- The continuation position after the function returns.
- Parameters or how to access parameters.
- Local variables and temporary data.
- Registers or machine state that must be restored according to the calling convention.
- Error handling, access permission, or context information if needed.

This information is typically organized in a **call frame/activation record** or equivalent structure. Many systems use a stack for nested calls, though not every execution model must store all state on a single physical stack.

### 6.1. Nested Calls

If function A calls B, and then B calls C, control flow goes A → B → C. When C returns, execution continues in B; when B returns, it continues in A. This is a structured form of control transfer.

### 6.2. Recursion

Recursion is when an execution unit calls itself, directly or indirectly. Each call typically needs its own state to hold parameters and continuation positions. Without a base case or appropriate limits, recursion can create too many frames and exhaust stack/resources.

### 6.3. Tail Calls and Tail-Call Optimization

If a function calls another function as the final operation before returning a result, some runtimes/compilers can optimize by reusing the call state instead of keeping an extra frame. This is **tail-call optimization** if supported by the platform. One should not assume every call in tail position is optimized; one must rely on the environment's contract and tooling.

## 7. Control Transfer Due to Errors, Exceptions, or Signals

Not every path ends with a normal return. An operation may detect an error and transfer control to an error-handling location.

Common mechanisms:

- **Status codes/error results:** the operation returns a result, and the caller checks it and chooses a branch.
- **Exceptions/exception-like mechanisms:** an error object or state is raised, and the runtime locates an appropriate handler and transfers control to it.
- **Signals/notifications:** the operating system or a runtime component notifies of an event that needs handling.
- **Cancellation:** a task is requested to stop; the runtime transfers to a cancellation check point or cleanup handler.

Example:

```text
try:
    read configuration
    connect to service
    process request
if error:
    record cause
    release opened resources
    return appropriate error
```

When control flow leaves a processing block due to an error, the program must ensure resources are properly released or handed off. One should not swallow all errors and continue as though the work succeeded.

### 7.1. Distinguishing Recoverable Errors from Unrecoverable Errors

| Situation type | Typical control behavior to consider |
| --- | --- |
| Invalid input | Reject the current request, continue accepting other requests |
| Temporary dependency timeout | Bounded retry, return temporary error, or enqueue |
| Mandatory resource fails to initialize | Halt startup or transition to FAILED state |
| Data error in a single record | Isolate the faulty record, continue other records if contract permits |
| Severe error rendering program state untrustworthy | Controlled shutdown or let supervisor recover |

The choice depends on business semantics and recoverability. **Not every exception requires terminating the process**, and not every error is safe to retry.

## 8. Control Transfer Between Tasks and Execution Threads

In software with multiple tasks, control can transfer from one execution unit to another without being a regular function call.

### 8.1. Yield and Cooperative Scheduling

A task can voluntarily yield control at an appropriate point. The runtime's scheduler selects another task, saves necessary state, and resumes the selected task later.

### 8.2. Preemption and Context Switch

With preemptive scheduling, the operating system can pause a kernel thread to let another thread run. Saving/restoring CPU state and switching the running unit is commonly called a **context switch**.

A context switch differs from a function call:

- A function call transfers control according to program structure and usually returns to the caller.
- A context switch moves the CPU from one execution thread to another by scheduler decision; the paused thread can resume later.
- A user-level scheduler can switch between user threads in user space without needing a kernel thread context switch, depending on the model.

### 8.3. Event Loop and Callbacks

An event loop receives an event, invokes the corresponding handler, and returns to wait for the next event. A handler may finish quickly or initiate an asynchronous operation. When the result completes, a callback or continuation is enqueued to run later.

This means the control path does not necessarily follow a nested call chain from start to finish. It can be broken into multiple execution segments linked by events and state.

### 8.4. Handoff to Another Process

A process can send a message over IPC and continue doing other work; the receiving process handles it independently. This is a handoff of work between components, not a simple context switch within the same process. The operating system schedules each process/thread separately, while the IPC protocol governs the data and results exchanged.

## 9. Control Flow Graph: Viewing Paths as a Graph

In program analysis, control flow can be described using a **control flow graph (CFG)**:

- **Node/basic block:** a group of operations running sequentially, with no jump-in or jump-out points in the middle under the CFG model.
- **Edge:** a possible transition from one block to another.
- **Branch node:** a point with multiple outgoing edges based on conditions.
- **Merge/join:** where multiple paths can reconverge.
- **Loop edge:** an edge returning to an earlier block to form a loop.

Example:

```mermaid
flowchart TD
    A["Entry"] --> B["Read request"]
    B --> C{"Valid?"}
    C -->|No| D["Create input error"]
    C -->|Yes| E["Check permission"]
    E --> F{"Allowed?"}
    F -->|No| G["Create permission error"]
    F -->|Yes| H["Execute transaction"]
    H --> I["Write result"]
    D --> J["Return response"]
    G --> J
    I --> J
    J --> K["Exit"]
```

A CFG is useful to:

- Identify which branches can or cannot be executed.
- Detect paths with no exit or abnormal loops.
- Analyze whether variables are assigned before use.
- Optimize code by removing operations that cannot affect results.
- Construct tests covering statements, branches, or paths.

A CFG typically describes control within a single program unit. For asynchronous, multi-process, or event-driven systems, the model must be extended to represent callbacks, events, and handoffs between components.

## 10. End-to-End Example: Processing a Payment Request

Suppose software receives a payment request. General control flow:

1. Receive request.
2. Validate data structure.
3. Verify identity and permissions.
4. Check business conditions.
5. Call transaction processing component.
6. If successful, record result and send response.
7. If temporary error, decide bounded retry.
8. If unrecoverable error, return error and release resources.

### 10.1. Branching Diagram

```mermaid
flowchart TD
    A["Receive request"] --> B{"Data valid?"}
    B -->|No| X["Return input error"]
    B -->|Yes| C{"Authorized?"}
    C -->|No| Y["Return permission error"]
    C -->|Yes| D["Check payment conditions"]
    D --> E{"Conditions met?"}
    E -->|No| Z["Business rejection"]
    E -->|Yes| F["Call transaction processor"]
    F --> G{"Result"}
    G -->|Success| H["Record and return result"]
    G -->|Temporary error| I{"Retries left?"}
    I -->|Yes| F
    I -->|No| J["Return temporary error"]
    G -->|Critical error| K["Cleanup and transition to error state"]
```

### 10.2. Why Limit Retries?

If temporary errors keep sending the program back to the transaction call step without bounds, a single request could occupy resources indefinitely. Retries need a maximum attempt count, timeout, backoff, and idempotency rules in case the operation actually succeeded on the service side while the response was lost.

### 10.3. Separating Synchronous and Asynchronous Control Flow

If the transaction processor returns a result immediately, the caller can proceed along the success/error branch. If the processor accepts the request and returns a tracking code, the control path may end temporarily; the result will arrive later via callback, event, or message. In that case, the program must save the request state and correlate the completion event back to the original transaction.

## 11. Common Issues in Control Flow

| Symptom | Possible cause | Analysis direction |
| --- | --- | --- |
| Branch never runs | Unreachable condition or incorrectly updated state | Check data, condition order, and branch logs |
| Loop does not stop | Wrong stop condition, variable not updated, source does not report EOF | Trace state per iteration and locate exit point |
| Loop consumes CPU while idle | Busy waiting or excessively tight polling | Use waiting mechanisms, event notification, or backoff |
| Function calls nested too deeply | Recursion missing base case, abnormal data | Inspect call stack, input limits, and iterative conversion |
| Other tasks do not run | Handler too long, missing yields, or unfair scheduler | Time handlers, split tasks, inspect scheduling |
| Errors hidden | Handler catches errors but ignores them or returns fake results | Trace root error and define recovery branches |
| Async result attached to wrong request | Missing correlation ID or request state | Track IDs, callback lifecycle, and event ordering |
| Program does not shut down | Missing cancellation checks or waiting indefinitely | Add stop signals, timeouts, and cleanup procedures |

### Diagnostic Procedure

1. Identify the expected start and end points of the operation.
2. Diagram or record the nodes, branches, and loops traversed.
3. Record conditions at each branch point, not just final result values.
4. Check whether control variables/state are updated on every path.
5. For asynchronous tasks, correlate outgoing events with callbacks/results using identifiers.
6. For multiple threads, inspect context switches, blocking, locks, and the scheduler.
7. Verify error, cancellation, and cleanup paths can complete without leaking resources.

## 12. Testing Control Flow

Testing needs to verify not just output results, but also critical execution paths:

- **Statement coverage:** are statements executed at least once?
- **Branch coverage:** is every outcome of a branching point tested?
- **Condition coverage:** can each sub-condition take true and false values?
- **Path coverage:** to what extent are possible paths tested? With loops and large condition combinations, path counts can grow rapidly.
- **Boundary tests:** test 0 iterations, 1 iteration, exact threshold, above threshold, and empty sources.
- **Failure-path tests:** timeouts, I/O errors, cancellation, dependency failures, and cleanup.

Not every path can be exhaustively tested in a complex system. Prioritize branches affecting data, permissions, money, security, resources, and program termination.

## 13. Common Misconceptions

**"Control flow is the line order in source code."** Not entirely. Branches, loops, calls, exceptions, and events can make execution order differ from textual order.

**"Every function call is a new thread."** Incorrect. A function call usually transfers control within the same execution thread; creating a thread is a separate operation.

**"Context switches and function calls are the same."** Incorrect. A function call transfers control per caller/callee structure; a context switch transfers the CPU to another thread per scheduler decision.

**"Infinite loops are always bugs."** Incorrect. Services, event loops, or firmware may need long-lived loops, provided there are proper waiting, progress, and exit mechanisms.

**"Async means running in parallel."** Incorrect. Async can simply mean pausing a task and resuming when an event arrives; parallelism requires multiple execution units actually running at the same time.

**"Catching an error means the error is handled."** Incorrect. The handler must decide whether to continue, retry, reject, recover, or terminate; ignoring errors can let corrupt state spread.

## 14. Self-Check

**Question 1.** Which structure does a sequence of operations read → validate → write result belong to?

**Answer:** Sequence, because the steps execute in order and each step depends on the result of the previous step.

**Question 2.** A program chooses one of two paths based on whether the user has permission. Which structure is this?

**Answer:** Branching, because the permission condition determines the next execution path.

**Question 3.** Why does a loop need to update its control state?

**Answer:** So each iteration makes progress and the stop condition can be reached. If the state does not change appropriately, the loop may run indefinitely.

**Question 4.** When function B returns to function A, what tells A where to continue?

**Answer:** The continuation position and call state stored in the call frame or equivalent mechanism according to execution conventions.

**Question 5.** An event loop calls a handler and then returns to wait for events. Is this a kernel thread context switch every time?

**Answer:** Not necessarily. An event loop can switch between handlers within the same thread; a kernel context switch only occurs when the scheduler switches to a different kernel thread.

**Question 6.** An asynchronous operation finishes after the initiating function has already returned. How does the program know to run the next step?

**Answer:** Through callbacks, events, futures/promises, or equivalent continuation mechanisms; task state and identifiers must be retained to tie the result back to the right business flow.

**Takeaway:** **Sequence** determines order; **branching** selects a path; **loops** repeat until a stop condition; **control transfer** moves execution to another function, handler, task, or thread. Analyzing control flow requires tracking state, conditions, continuation positions, and error-handling paths to understand how a program truly progresses in software runtime in general.
