# Call Chains and How the Execution Stack Forms

## 1. Why Does a Program Need an Execution Stack?

A program typically does not perform all of its work in a single block of instructions. An order-processing operation might call a data-validation function, a price-calculation function, a promotion-application function, and then a result-writing function. Each call can continue calling other functions. When a function finishes, the program must know **where to return**, which step to continue from, and which data from the previous call to restore.

The runtime needs a mechanism to remember the state of active calls. A common model is the **execution stack (or call stack)**. Each time a procedure/function is called, the system creates a region of information describing that call; when the function returns, the corresponding region ends and control returns to the call site.

This lesson belongs to the **Control Flow** chapter of **RUNTIME_FUNDAMENTALS** — studying runtime independent of programming language. Within this scope, runtime is the runtime of **programs and software in general**, not belonging to a single programming language. The execution stack may be implemented by the CPU and calling conventions, by a virtual machine/interpreter, or by another execution model.

**Key point:** a call chain describes the path of control between functions; the call stack stores the state of incomplete calls so the system can continue at the right position after each return.

## 2. What Is a Call Chain?

A **call chain** is the sequence of nested call relationships leading to the current execution position. If function A calls B, B calls C, and C is currently running, the current call chain is:

```text
A() → B() → C()
                  ^
                  currently executing
```

When C returns, control returns to B at the position after the call to C. When B returns, control returns to A. The call chain changes over time as the program descends deeper or returns up to earlier calls.

### Business Example

```text
handle_order(order)
    └─ validate_order(order)
         └─ validate_address(order.address)
    └─ calculate_total(order)
         └─ apply_discount(order)
              └─ lookup_discount_rule(order.customer)
```

This is a diagram of possible call structures. At any specific moment, the program is only on one execution branch of that control flow; functions that have been called but not yet finished remain active calls.

Call chains are commonly used to answer:

- Which function led to the current position?
- Why was a function called?
- When the current function returns, where will the program continue?
- Which functions did an error or exception pass through?

## 3. The Call Stack Is a Structure Storing Call State

The **call stack** is a data structure following the **last-in, first-out (LIFO)** principle. The most recent call usually sits at the top of the stack; when that call finishes, its state is removed first, and the system continues with the call that invoked it.

Suppose A calls B, and B calls C:

```text
Stack bottom
┌─────────────────────┐
│ Frame of A          │  ← older call
├─────────────────────┤
│ Frame of B          │
├─────────────────────┤
│ Frame of C          │  ← stack top, newest call
└─────────────────────┘
Stack top
```

This illustrates logical order. On many architectures, the physical stack grows toward lower addresses; thus "top" does not equate to a higher address. What matters is the push/pop order under the stack model.

### Why Does LIFO Fit Nested Calls?

If A calls B and B calls C, C must complete before B can continue at the position after the call to C; B must complete before A continues at the position after the call to B. This nested relationship naturally aligns with LIFO.

Call stacks are usually organized individually for each **execution thread**. Each thread has its own call chain; multiple threads in the same process can execute code concurrently without sharing a call stack by default. Some runtimes maintain separate stacks for coroutines, fibers, or lightweight tasks.

## 4. What Is a Stack Frame / Activation Record?

Each time a function or procedure is activated, the runtime can create an information region called a **stack frame** or **activation record**. The frame stores the data needed for the call to operate and finish properly.

A frame may contain:

| Component | Role |
| --- | --- |
| **Return address / continuation point** | Identifies the position to continue in the caller after the function returns |
| **Parameters or references to parameters** | Input data for the invocation |
| **Local variables** | State belonging to the current invocation |
| **Saved registers** | Restores register state per calling convention |
| **Previous frame info (frame/base pointer or equivalent link)** | Assists locating the prior frame and unwinding the stack if used by the mechanism |
| **Temporary values and spill areas** | Stores intermediate values or registers when there are not enough registers to hold all required data |
| **Exception handling / stack map info** | Assists unwinding, debugging, GC, or runtime mechanisms when needed |

Not every frame has all of these components. Some parameters are passed in registers; some variables are kept entirely in registers; the compiler may eliminate separate frames or reuse memory regions. **A stack frame is the logical model of an activation**, whereas physical layout depends on ABI, compiler, CPU, and runtime.

### Envisioning a Conceptual Frame

```text
┌────────────────────────────────┐
│ Parameters / input data        │
├────────────────────────────────┤
│ Return address / continuation  │
├────────────────────────────────┤
│ Previous frame state           │
├────────────────────────────────┤
│ Local variables                │
├────────────────────────────────┤
│ Temporary values / spill area  │
└────────────────────────────────┘
       An activation record
```

This is not a universal layout for all platforms. Some ABIs place the return address in a link register; some frames lack a frame pointer; parameters may live in registers or stack regions depending on count and data types.

## 5. How Does a Frame Form During a Function Call?

At a high level, a function call can proceed through these steps:

1. **Prepare arguments:** the caller evaluates input values and places them per the calling convention.
2. **Transfer control:** a call instruction or equivalent mechanism transfers execution control to the called function while saving the return point per platform rules.
3. **Set up frame:** the called function creates necessary state storage, saves registers that must be preserved, and reserves space for locals/temporaries if needed.
4. **Execute function body:** code reads parameters, updates variables, calls child functions, or performs other operations.
5. **Prepare result:** results are placed per return conventions; local resources are handled per runtime rules.
6. **Tear down frame:** restore required state, discard the current frame, and transfer control back to the caller's continuation point.

```mermaid
sequenceDiagram
    participant Caller as Calling function
    participant Stack as Call stack
    participant Callee as Called function
    Caller->>Caller: Prepare arguments
    Caller->>Stack: Save continuation point / required state
    Caller->>Callee: Transfer control
    Callee->>Stack: Set up call frame
    Callee->>Callee: Execute function body
    Callee->>Stack: Tear down frame, restore state
    Callee-->>Caller: Return result / continue at return point
```

The diagram illustrates the idea, not exact machine instructions. Some steps can be combined, optimized, or executed by a virtual machine instead of the CPU directly.

## 6. Example Tracing the Stack Through Calls

Suppose a program has the following structure:

```text
function A():
    x = 10
    B(x)
    continue_A()

function B(value):
    y = value + 5
    C(y)
    continue_B()

function C(value):
    z = value * 2
    return z
```

This is illustrative pseudocode, not tied to a specific language.

### While A Is Running

```text
Top → [Frame A: x = 10]
```

### When A Calls B

```text
Top → [Frame B: value = 10, y = 15]
       [Frame A: x = 10, return point after B()]
```

### When B Calls C

```text
Top → [Frame C: value = 15, z = 30]
       [Frame B: value = 10, y = 15, return point after C()]
       [Frame A: x = 10, return point after B()]
```

### When C Returns

Frame C ends; the result 30 is passed to B. B continues from the position after the call to C, and can then return to A. When B finishes, frame B is removed and A continues from the position after the call to B.

Noticeably, A's variable `x` still needs to be retained while B and C are running. Each call has its own state; a child function's frame does not replace its parent function's state.

## 7. Calling Convention

For caller and callee to understand each other, the platform needs a **calling convention**. This convention determines how parameters are passed, results are returned, and machine state is preserved.

A calling convention typically specifies:

- Which parameters pass in registers and which sit on the stack.
- Where the return value resides.
- Which registers the caller must save (*caller-saved*) and which the callee must preserve (*callee-saved*).
- Stack alignment rules.
- Who is responsible for cleaning up argument space on the stack, if applicable.
- How to pass special values like large structures, references, or vector data.

If two components are compiled under incompatible conventions, calls may read wrong parameters, restore wrong registers, or misinterpret results. This is one reason ABI matters when linking libraries or calling code produced by different tools.

### Caller-Saved vs. Callee-Saved

Suppose function A holds a value in a register and then calls B. If B is allowed to overwrite that register, A must save the value before the call if it still needs it afterward. This is the **caller-saved** idea. For **callee-saved** registers, B is responsible for preserving the value A had before B started.

The names and counts of registers in each group depend on the ABI. One should not assume a specific register always belongs to the same group across all CPUs.

## 8. Frame Pointer, Stack Pointer, and Return Address

In some implementations, the CPU or calling convention uses special registers to manage the stack:

- **Stack pointer (SP):** points to the current top of the stack or active stack region per platform convention.
- **Frame pointer (FP/BP):** can serve as a stable anchor for accessing parameters/variables in the frame and walking back to previous frames.
- **Return address:** the code point where the caller continues after the called function completes.

Compilers may omit the frame pointer to use that register for other purposes, alter frame layouts, or optimize saving return addresses. Debuggers can still reconstruct the call stack from unwind information generated in the binary, even without a simple frame pointer chain.

Therefore:

- SP and FP are **implementation concepts**; not every runtime has two registers with these exact names.
- Return addresses may live on the stack, in a link register, or be represented by another mechanism.
- Reliable stack traces depend on debug/unwind info, ABI, optimizations, and symbol retention level.

## 9. Recursion: The Same Function Having Multiple Simultaneous Frames

**Recursion** happens when a function calls itself, directly or through a chain of other functions. Each unfinished call must keep its own state so that when the deepest call returns, prior calls can continue.

Example:

```text
function factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

factorial(4)
```

Call chain:

```text
factorial(4)
  └─ factorial(3)
       └─ factorial(2)
            └─ factorial(1)
```

At the deepest point, the logical stack may hold four frames:

```text
Top → factorial(1)  ← stop condition, returns 1
       factorial(2)
       factorial(3)
       factorial(4)
```

When frame `factorial(1)` returns 1, frame `factorial(2)` continues computing `2 × 1`; then frame `factorial(3)` computes `3 × 2`, and finally frame `factorial(4)` computes `4 × 6`. The result is 24.

Each frame has its own value of `n`. If calls overwrote a shared state area without saving previous values, the algorithm could not continue properly.

### Deep Recursion and Stack Limits

If call depth grows too large, the stack can exceed its allocated limit. Consequences can be stack overflow, memory access faults, exceptions, or process termination by the OS, depending on the runtime and platform.

Recursion is not inherently bad. It suits trees, graphs, or problems that divide naturally. However, one must evaluate maximum depth, frame size, and the possibility of switching to loops or explicit data structures when inputs may be very deep.

## 10. Return, Unwind, and Exception Handling

### Normal Return

When a function completes, the runtime performs the **return** process:

1. Determine the return result (if any).
2. Execute necessary termination steps, such as releasing local resources per environment rules.
3. Restore registers/state needed by the caller.
4. Remove the current frame.
5. Continue at the caller's return point.

Some systems have multiple completion modes: normal return, jumping to another continuation point, coroutine completion, or terminating the entire process. Not all use the same hardware mechanism.

### Stack Unwinding

**Stack unwinding** is the process of skipping past one or more frames when control flow leaves the current call path, such as due to an unhandled exception in the current frame or a controlled cancellation mechanism.

For example, A calls B, B calls C; C raises an error. If C cannot handle it, the runtime may look for a handler in B. If B also cannot handle it, unwinding continues to A or beyond the handling scope.

```mermaid
flowchart TD
    C["C raises exception"] --> HC{"Does C have matching handler?"}
    HC -->|"Yes"| CATCHC["Handle in C"]
    HC -->|"No"| UB["Unwind frame C"]
    UB --> HB{"Does B have matching handler?"}
    HB -->|"Yes"| CATCHB["Handle in B"]
    HB -->|"No"| UA["Unwind frame B"]
    UA --> HA{"Does A have matching handler?"}
    HA -->|"Yes"| CATCHA["Handle in A"]
    HA -->|"No"| UNHANDLED["Unhandled exception"]
```

During unwinding, the runtime may need to run cleanup operations such as closing resources, releasing locks, or invoking cleanup handlers per environment rules. If cleanup is unsafe or raises a second error, handling can become more complex.

**Unwinding is not simply erasing frames from memory.** The system must ensure cleanup actions and control transfer rules are executed properly.

## 11. Call Stack and Stack Traces

A **stack trace** is a description of the frame/call sequence at a point in time, commonly used when debugging or logging errors.

Example:

```text
process_payment
  <- validate_payment
  <- handle_checkout
  <- dispatch_request
  <- server_main
```

The stack trace shows that `process_payment` was called from `validate_payment`, then from `handle_checkout`, and so on. This is useful evidence to identify the path leading to the error location.

However, stack traces do not always show the full picture:

- Compilers may inline functions, so a call no longer has a separate physical frame.
- Optimizations may eliminate frames, reorder execution, or reuse stack space.
- Symbols/debug information may be missing, causing addresses to display only as numbers.
- Asynchronous flows may resume after a callback/event at a later time, so the current call stack lacks the full logical history.
- Some runtimes construct a **logical stack trace** using metadata to supplement inlined frames or async boundaries.

Therefore, when reading a stack trace, one must know whether it is a physical stack, a logical stack, or a hybrid.

## 12. The Execution Stack Does Not Have Only One Physical Form

The call stack is a logical model, yet runtimes can organize call state in various ways:

| Environment | Call management approaches you may encounter |
| --- | --- |
| **Native code** | Calling conventions and thread stack; CPU executes call/return instructions and stack updates |
| **Virtual machine** | Per-method stack frames inside the virtual engine; frames may hold local variables, operand stack, and metadata |
| **Interpreter** | Frame structures or activation objects managed by the interpreter; may reside on the heap or in runtime data regions |
| **Coroutine/fiber** | Each coroutine/fiber has its own stack or continuation state; scheduler switches between contexts |
| **Asynchronous tasks** | Continuation state can be stored as objects/callbacks/state machines instead of keeping frames on a thread stack while waiting |

One should not conclude that every call corresponds to an identical native stack region. For example, an interpreter may hold call frames as data structures; a VM has its own logical stack; a compiler may inline functions and eliminate physical frames.

### Thread Stacks and Coroutine Stacks

In traditional thread models, each thread typically has its own stack. With coroutines/fibers, the runtime may allocate separate stacks for each lightweight unit or use a stackless model where continuation state is stored in another structure.

A coroutine waiting on I/O can yield control without holding a dedicated OS thread. When resumed, the runtime restores the coroutine's state and continues running. This changes how continuations are stored while preserving the idea of remembering **where execution left off and what data must remain**.

## 13. Tail Calls and Stack Optimization

A call at the very end of a function, when the caller has no remaining work after the child function returns, may qualify for **tail call optimization (TCO)**. If supported and applied by the runtime/compiler, the caller's frame may be reused instead of adding a new frame.

Example:

```text
function forward(value):
    return process(value)
```

If calling `process` is truly in tail position and ABI/runtime conditions allow, the system can transfer control without keeping `forward`'s frame in the usual way.

Benefits can include:

- Reducing call stack growth in long tail-call chains.
- Supporting certain forms of tail recursion with constant stack usage.
- Reducing frame creation/teardown overhead where applicable.

Not every runtime guarantees TCO; not every call at the end of a statement qualifies. Additionally, this optimization can make stack traces less able to show the full original call chain.

### Other Optimizations

- **Inlining:** substitutes the called function body at the call site, potentially eliminating separate frames.
- **Register allocation:** keeps variables/temporaries in registers instead of the stack.
- **Frame elimination:** omits a frame when no separate state needs saving.
- **Tail-call reuse:** reuses a frame or forwards control.

These optimizations do not alter observable behavior that programs are permitted to rely on, yet they can make the stack reconstructed by a debugger differ from the visible source code.

## 14. Stack, Heap, and Data Lifetimes

**Stack** and **heap** are two storage regions commonly mentioned when discussing runtimes, yet they serve different purposes:

| Criterion | Stack | Heap |
| --- | --- | --- |
| Typical purpose | Active call state, local variables, and frame-scoped temporaries | Objects/data with flexible lifetimes, able to outlive the creating function |
| Common management | Follows call and return order (LIFO) | Allocated/reclaimed via allocator, garbage collector, or other management mechanism |
| Access | Usually efficient for frame-bound data | More flexible for data structures with independent lifetimes |
| Limits | Stack size is usually bounded; deep recursion can overflow | Depends on memory limits and heap management policies |
| Relationship to functions | Frames usually tie to active calls | Heap objects can be referenced by many frames |

One should not state that **all local variables always live on the stack** or **all objects live on the heap**. Compilers can put values in registers, eliminate variables, or escape analysis can alter storage locations. This is a conceptual model for understanding data lifetimes, not an absolute physical placement rule.

For example, a function creates an object and returns a reference to the caller. The creating function's frame may end, yet the object continues to exist because it is still referenced elsewhere. This demonstrates that data lifetimes do not always match frame lifetimes.

## 15. Stack Overflow and Related Errors

**Stack overflow** occurs when stack demand exceeds the limit allocatable to a thread or runtime. Several causes:

- Recursion lacking a stop condition or with excessive depth.
- Each frame holding overly large local data regions.
- Deeply nested call chains triggered by input data.
- Callbacks or event handlers nesting synchronously unexpectedly.
- Thread/coroutine stack configured too small for the workload.

Error example:

```text
function repeat_forever():
    repeat_forever()

repeat_forever()
```

The function calls itself without a termination condition. Each call may require a new frame; eventually the stack reaches its limit and the runtime/OS detects an access beyond the allowed region.

### Remediation Approaches

1. Identify the call path causing depth growth via stack trace.
2. Check stop conditions and recursion input data.
3. Switch to iteration or an explicit stack if depth can be very large.
4. Reduce the size of large local variables; consider storage regions matching data lifetime.
5. Configure appropriate stack size if the platform allows and measured justification exists.
6. Avoid merely increasing stack limits to mask an infinite call chain or design flaw.

Increasing stack limits can be a reasonable choice for workloads with known depth, yet it is no substitute for controlling call depth and lifetimes.

## 16. Applied Scenario: Tracing a Deep Bug in a Call Chain

A payment request passes through these functions:

```text
receive_request
  -> dispatch
      -> handle_checkout
          -> validate_payment
              -> load_payment_rule
                  -> parse_rule
```

An error occurs inside `parse_rule`. A stack trace can show the call path from `parse_rule` back up to `receive_request`. From there, the investigator can:

1. Identify which input caused the rule parser to fail.
2. Inspect `parse_rule`'s frame and parameters if debug information allows.
3. Check where `load_payment_rule` fetched its data.
4. Verify whether upstream call sites passed correct state.
5. Determine which frame handled the error, or whether it unwound to a higher-level handler.

If `parse_rule` was inlined or executed via a virtual machine, the stack trace might display logical frames instead of physical ones. In that case, combine symbols/debug info, runtime metadata, and logs keyed by request ID.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Every function in source code always has a physical stack frame." | Inlining, optimizations, and VM models can eliminate or alter physical frames. |
| "The call stack stores the entire history of functions ever called." | It primarily describes active calls; returned calls no longer retain frames. |
| "The stack always grows toward higher addresses." | Physical growth direction depends on architecture and platform conventions. |
| "All local variables reside on the stack." | Some sit in registers, get optimized away, or are stored elsewhere. |
| "Each process has only one call stack." | Each thread usually has its own stack; multithreaded processes have multiple stacks. |
| "A coroutine always needs its own OS thread." | Coroutines can be scheduled over a thread pool; continuation state is runtime-managed. |
| "Stack traces always reflect source code line-by-line accurately." | Optimizations, inlining, missing symbols, and async boundaries can make stack traces differ from source structure. |
| "Stack overflow is only caused by recursion." | Large frames, deep nesting, and small stack configurations can also trigger overflow. |
| "Increasing stack size is always the right fix." | One must find why stack grows and verify realistic bounds. |
| "When an exception occurs, the runtime just erases frames." | Unwinding may need to run cleanup and adhere to resource-handling rules. |

## 18. Self-Check

**Question 1.** Function A calls B, B calls C. While C is running, which frame sits near the top of the call stack under the nested call model?

**Question 2.** Why must A still retain its state while B and C are running?

**Question 3.** A recursive function calls itself five times before hitting its stop condition. Why does the runtime need to keep separate state for unfinished calls?

**Question 4.** Two threads in the same process call the same function at the same time. Must they share a single call stack?

**Question 5.** A function is completely inlined into its caller. Must a stack trace contain a separate physical frame for that function?

**Question 6.** An exception is raised in function C, unhandled in C and B, yet handled in A. Which frames may be unwound before the handler in A continues?

**Question 7.** A program overflows the stack traversing an input tree that can be millions of levels deep. Besides increasing stack size, what other design direction exists?

### Answer Hints

1. **C's frame**, because C is the newest and currently active call.
2. When B finishes, A must resume at the exact position after the call to B and needs the values from A's invocation that are still live.
3. Each call has its own parameters, local variables, and continuation point; when deeper calls return, earlier frames must resume calculation.
4. **No.** In standard models, each thread has its own call stack even if calling the same function within the same process.
5. **No.** Inlining can eliminate physical frames; a debugger may construct logical frames from metadata if available.
6. Frames C and B may be unwound to transfer control to the handler in A; required cleanup for each frame runs according to runtime rules.
7. Use a **loop with an explicit stack** or an appropriate queue structure; work can also be chunked or input depth bounded.

## 19. Takeaways

Trace a call with four questions:

1. **Who called the current function?** This is the relationship in the call chain.
2. **Where does the current call's state live?** This is the role of the activation record/stack frame.
3. **Where will execution continue when the function finishes?** This is the return point and state-restoration convention.
4. **What happens if there is an error or deeper call?** This is the role of stack unwinding, handlers, and stack limits.

The call chain describes the path of control; the call stack stores the state of unfinished calls. Each frame represents an activation under the runtime model, though it does not necessarily correspond to a fixed physical stack region in every environment. Grasping the relationships among calls, frames, returns, unwinding, and optimizations helps read stack traces, understand recursion, diagnose stack overflows, and analyze control flow for **programs/software in general**.
