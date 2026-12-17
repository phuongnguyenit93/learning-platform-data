# Call Frames, Return Addresses, and Local Call Data

## 1. Why Does a Function Call Need a Call Frame?

When a program calls a function, the CPU transfers control to that function's code. The function needs to know **where to continue upon completion**, needs access to **parameters and local data**, and must preserve state that the calling code will need after the function returns. If a function calls yet another function, each invocation needs isolated state so invocations do not overwrite each other's data.

Many execution systems solve this using a **call stack** and **stack frames / call frames**. Each active call has a frame containing or referencing the information necessary for that call to continue and finish properly. When the function returns, its corresponding frame is reclaimed or execution state is restored.

This lesson belongs to the **Control Flow** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of programming language. Languages, compilers, VMs, and CPU architectures organize details differently, yet issues of calls, local data, continuation addresses, and call lifetimes appear across many execution models.

| Concept | Meaning |
|---|---|
| **Function/procedure call** | Transferring control from the call site to an executable unit of code |
| **Return address** | The location where control flow must continue after the call completes |
| **Call stack** | A stack structure storing active calls according to the execution model |
| **Stack frame/call frame** | State associated with a single call, potentially including parameters, local data, return address, and preserved registers |
| **Stack pointer (SP)** | A register or state indicating the current top of the stack |
| **Frame pointer (FP)** | An optional register/pointer helping locate the current call frame |
| **Local data** | Data tied to a single call, typically with a lifetime ending when the call finishes |

**A call frame is a concept of the execution model/ABI, not a rigid structure identical in every program.** Compilers can omit the frame pointer, keep variables in registers, optimize away unneeded data, or inline functions so no separate physical call frame remains.

## 2. Call Stack: Managing Active Calls

### 2.1. Why Use a Stack Structure?

Normal function calls have a nested relationship: function A calls B, B calls C; C finishes before B, and B finishes before A. This is a **last-in, first-out (LIFO)** order, which matches a stack structure.

~~~text
main()
  └── load_data()
        └── parse_record()
              └── decode_field()
~~~

At the moment `decode_field()` is running, the calls `main`, `load_data`, and `parse_record` are still waiting for results. When `decode_field()` returns, its state ends and control returns to `parse_record`. Then `parse_record` can continue, return to `load_data`, and finally return to `main`.

### 2.2. Illustrating Frames on the Call Stack

~~~mermaid
flowchart TB
    subgraph Stack["Call stack while decode_field is running"]
        F4["Frame decode_field<br/>locals + return address"]
        F3["Frame parse_record<br/>locals + return address"]
        F2["Frame load_data<br/>locals + return address"]
        F1["Frame main<br/>locals + return address"]
    end
    F4 --> F3
    F3 --> F2
    F2 --> F1
    SP["Stack pointer → current frame region"]
~~~

The diagram only illustrates nested relationships. Stack address growth direction, exact SP placement, and field ordering inside each frame depend on architecture and ABI. Many common CPUs grow the stack toward lower addresses, though this should not be taken as a universal rule across all machines.

### 2.3. The Call Stack Is Not All of a Program's Memory

The call stack primarily manages call state. It does not hold all of an application's data:

- **Heap** typically holds objects or allocations with lifetimes more flexible than a single call.
- **Global/static data** persists for the lifetime of the module or process according to the corresponding model.
- **Thread-local storage (TLS)** holds data tied to a thread.
- **Code/text** holds executable instructions.
- **Call stack** holds the state of active calls of a thread or execution unit.

An object created inside a function does not necessarily reside on the stack. It may be allocated on the heap, in static storage, or kept entirely in registers by the compiler.

## 3. What Does a Stack Frame Contain?

A call frame can contain multiple components:

| Component | Purpose | Always mandatory? |
|---|---|---|
| **Return address** | Identifies the continuation position after the call | Equivalent information is required, though it may reside in a register or metadata rather than the stack |
| **Parameters/arguments** | Provides input data for the function | May reside in registers, on the stack, or elsewhere per ABI |
| **Local variables** | Stores call-local data | Does not necessarily have a stack slot; may be in registers or optimized away |
| **Saved registers** | Preserves registers the callee must restore | Only registers required to be preserved per ABI/code generation |
| **Frame pointer / saved FP** | Assists frame addressing and restoring the previous frame | May be unused |
| **Outgoing arguments** | Space for parameters the current function passes to subsequent calls | Depends on ABI and compiler layout |
| **Temporary/spill slots** | Stores intermediate values when registers are scarce or need saving across calls | Only present when needed |
| **Alignment/padding** | Meets stack alignment requirements | May be present per ABI |
| **Related exception/unwind metadata** | Assists state recovery during unwinding | Usually resides outside the frame, in separate metadata |

One should not envision every frame always having all fields in the same order. A minimal frame may not need a frame pointer or local stack slots; a complex frame might contain register save areas, local variables, temporary data, a stack guard canary, and argument space for downstream calls.

### 3.1. Hypothetical Layout Example

~~~text
Higher addresses
+------------------------------+
| Arguments passed on stack    |  (if required by ABI)
+------------------------------+
| Return address               |  (if saved on stack)
+------------------------------+
| Saved frame pointer          |  (if present)
+------------------------------+
| Saved registers              |
+------------------------------+
| Local variable: count        |
+------------------------------+
| Local variable: buffer       |
+------------------------------+
| Temporary / spill slots      |
+------------------------------+
| Padding for alignment        |
+------------------------------+
Lower addresses
~~~

This is an **illustrative layout**, not a universal standard. On some ABIs, parameters are passed primarily in registers; the return address lives in a link register; the frame pointer is unused; or parameter and save regions are ordered completely differently. Use a debugger or platform ABI documentation to determine the actual layout.

## 4. Return Address: Where to Continue After Function Completion

### 4.1. What Does the Return Address Mean?

When making a call, the system must preserve the continuation position in control flow. Once the function finishes, the CPU needs to know **which instruction will execute next**. That position is the return address.

Pseudocode example:

~~~text
1. prepare_input()
2. result = calculate(input)
3. save_result(result)
~~~

When `calculate(input)` is called at step 2, the return address typically points to the position after the call instruction. When the function returns, the CPU continues at the code assigning or processing the result and then executes `save_result`.

### 4.2. Where Is the Return Address Stored?

This depends on the ISA and calling convention:

- On **x86/x86-64**, a standard `call` instruction pushes the address of the next instruction onto the stack and jumps to the call target; the `ret` instruction pops the return address from the stack according to architectural rules.
- On **AArch64**, the `BL` instruction typically writes the return address into link register `x30` (LR). If the function needs `x30` for a subsequent call or must preserve it, the compiler can save LR onto the stack in the prologue.
- On some other architectures, link register mechanisms, register windows, or calling conventions may differ.

Thus, the statement "the return address is always on the stack" is inaccurate. **Return information must be preserved**, yet its storage location can be the stack, a register, or a combination of both.

### 4.3. Example Call and Return Instructions

~~~asm
; x86-64 illustration, Intel syntax
call calculate      ; pushes return address onto stack and jumps to calculate
; continues here after calculate executes ret

calculate:
    ; perform work
    ret              ; pops return address per x86 rules
~~~

This is a simple assembly example. A real function may need a prologue/epilogue to save registers, set up a frame, adjust the stack, and return results. Some optimized functions may not create an explicit frame.

## 5. Stack Pointer and Frame Pointer

### 5.1. Stack Pointer (SP)

The **stack pointer** is an architectural register or state indicating the top of the stack. When allocating more stack space, the function or runtime adjusts SP; when reclaiming that space, SP is restored.

Hypothetical example on a stack growing toward lower addresses:

~~~asm
sub rsp, 32     ; reserve 32 bytes on the stack
...
add rsp, 32     ; reclaim 32 bytes
~~~

This snippet illustrates one way to adjust the stack on x86-64; actual sizes and layouts are decided by the compiler/ABI. Not every architecture uses the same stack growth direction or instructions.

### 5.2. Frame Pointer (FP)

The **frame pointer** provides a relatively stable anchor for accessing components within the current frame. In some ABIs, FP may be a dedicated register; in others, a general-purpose register is used by convention.

If FP is used, the compiler can access local variables and parameters using relative offsets, for example:

~~~text
FP + offset  → parameters or data above the frame
FP - offset  → local/spill area below the frame
~~~

Specific offset directions and layouts depend on the architecture. **FP does not necessarily exist in every function.** When optimizing, the compiler can use SP directly, free the FP register for other uses, or omit the frame pointer.

### 5.3. Prologue and Epilogue

The **prologue** is the code at the start of a function preparing necessary state, such as saving registers, adjusting the stack, and setting up FP. The **epilogue** is the ending section restoring state and preparing to return.

~~~asm
; x86-64-style pseudocode, not a mandatory prologue
push rbp
mov  rbp, rsp
sub  rsp, 32

; function body

mov  rsp, rbp
pop  rbp
ret
~~~

This snippet illustrates a frame using RBP as the frame pointer. Compilers can emit different prologues/epilogues, especially when optimizing, using a red zone, needing no local stack, or adhering to a different ABI.

## 6. Where Do Parameters and Return Values Go?

### 6.1. Function Parameters

When calling a function, the caller passes data according to the ABI's **calling convention**. Parameters can be passed via:

- General-purpose registers.
- Floating-point/vector registers.
- The stack.
- Separate data regions or pointers to prepared structures.

Many ABIs pass the first few parameters in registers to reduce memory access; remaining parameters may reside on the stack. Specific rules depend on OS/ABI/ISA, data types, and parameter counts.

### 6.2. Return Values

Return values can be passed via:

- A register designated by the ABI.
- A pair or group of registers for wide/vector values.
- Memory prepared by the caller whose address is passed to the callee (hidden return pointer/`sret`) for certain data types.

A function does not necessarily write results into a local variable on the stack. After returning, the caller continues using the value per ABI conventions.

### 6.3. Caller-Saved and Callee-Saved Registers

Calling conventions specify register preservation responsibilities:

- **Caller-saved/volatile registers:** the caller must save them itself if it still needs their values after calling another function.
- **Callee-saved/non-volatile registers:** the callee must restore their original values if it uses these registers.

Conceptual example:

~~~text
Caller:
    retain values needed after the call
    save necessary caller-saved registers
    call function
    resume using values after restoring if needed

Callee:
    if using callee-saved registers:
        save old values
    perform work
    restore old values
    return
~~~

The exact categorization of each register depends on the ABI. This is a key element allowing independently compiled modules to call one another safely.

## 7. Local Data and Call Lifetime

### 7.1. What Is a Local Variable?

A **local variable** is data tied to a specific scope or invocation. If the same function is called multiple times, each call generally needs independent local values.

~~~text
function calculate(value):
    temporary = value * 2
    result = temporary + 1
    return result
~~~

When the function is called concurrently from two threads, each invocation has its own `temporary` and `result` semantically. If the compiler stores them on the stack, each invocation gets its own slot in the frame; if kept in registers, each thread/call's register state is still preserved by the execution mechanism.

### 7.2. Local Variables Do Not Necessarily Reside on the Stack

The compiler may:

- Keep variables in registers whenever possible.
- Use stack slots when an address is needed or registers run short (**register spilling**).
- Eliminate variables if unnecessary (**dead code elimination**).
- Recompute values instead of storing them.
- Coalesce multiple variables used at non-overlapping times into the same location.
- Inline the function so local variables merge into the caller's frame.

Consequently, debug builds and optimized builds can display very different local variables. Debuggers sometimes report "optimized out" because the value no longer has a fixed storage location to inspect.

### 7.3. Addresses of Local Variables and Escape

If a program takes the address of a local variable and stores that reference for use after the function finishes, it must ensure the data region still exists. A regular stack local ends its lifetime when the call finishes; holding a pointer to that region can create a **dangling pointer**.

If data must outlive the call, systems typically allocate it on the heap, transfer ownership to another object, or store it in a longer-lived region. One should not assume a variable "declared in a function" is definitely on the stack or definitely destroyed immediately at the closing brace; one must consider the environment's memory model and optimizations.

## 8. Nested Functions, Recursion, and Multiple Frames

### 8.1. Functions Calling Functions

Each unfinished call must retain enough state to continue. When A calls B, B creates or uses its own frame state. When B calls C, B's state remains preserved so that after C returns, B continues.

~~~mermaid
sequenceDiagram
    participant A as caller A
    participant B as function B
    participant C as function C
    A->>B: call B
    B->>C: call C
    C-->>B: return result
    B-->>A: return result
~~~

C's return address leads to the continuation point in B; B's return address leads to the continuation point in A. Frames may be kept on the call stack in nested order.

### 8.2. Recursion

A function can call itself:

~~~text
function factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)
~~~

For each unfinished call, the program must retain the value of `n` and its corresponding continuation state. When `factorial(4)` calls `factorial(3)`, then `factorial(2)`, each invocation has its own state. When the base case returns, prior invocations continue in reverse order.

~~~mermaid
flowchart TD
    A["factorial(4)"] --> B["factorial(3)"]
    B --> C["factorial(2)"]
    C --> D["factorial(1)"]
    D --> E["Return 1"]
    E --> F["factorial(2) continues"]
    F --> G["factorial(3) continues"]
    G --> H["factorial(4) continues"]
~~~

If recursion is too deep, the required stack space may exceed limits. The system may encounter a **stack overflow** or memory access fault depending on OS/runtime. Not all forms of recursion create additional frames: compilers can optimize tail calls under appropriate conditions.

## 9. Tail Calls, Inlining, and Optimizations That Alter Call Frames

### 9.1. Tail Call Optimization

A call is a **tail call** when its result is returned directly without the caller needing to perform any more work after the callee finishes:

~~~text
function forward(value):
    return transform(value)
~~~

If the ABI and optimization conditions permit, the compiler can replace call/return with a form of jump, reusing the current frame rather than creating a new one. This is **tail call optimization (TCO)**.

TCO can reduce stack growth in certain forms of recursion or call chains. However, not every compiler/runtime guarantees TCO; conditions like exception handling, cleanup, ABI, or debug mode can prevent optimization.

### 9.2. Function Inlining

A compiler may **inline** a function body directly at the call site. In that case, there is no longer necessarily a call/return instruction or a separate frame for the inlined function. This can reduce call overhead and open further optimization opportunities, though it enlarges machine code and can make stack traces/debugging more complex.

### 9.3. Frame Pointer Omission

A compiler may omit a dedicated frame pointer if it can access data via SP or other unwind metadata. This frees a register and can improve optimization. However, debugging/profiling tools need appropriate unwind information to reliably reconstruct the call stack.

| Optimization | Observable effect |
|---|---|
| **Tail call optimization** | Reuses frame, reduces call stack depth |
| **Inlining** | No separate physical frame for the inlined function |
| **Register allocation** | Locals/parameters reside in registers instead of stack |
| **Spill/reload** | Some values temporarily written to stack when registers run out |
| **Frame pointer omission** | No traditional FP chain to walk backward through frames |
| **Dead code elimination** | Unneeded locals or operations may vanish |

Therefore, the call stack displayed in a debugger may be a **reconstructed logical stack**, not a one-to-one mirror of physical frames always present in memory.

## 10. Stack Overflow and Stack Protection

### 10.1. Causes of Stack Overflow

The stack has finite capacity. Limits can be exceeded when:

- Recursion is too deep or lacks a termination condition.
- A function creates overly large local arrays or stack data regions.
- A call chain is deep, with each frame using substantial stack space.
- Many threads are created with total stack reservation/commit too large, putting pressure on virtual address space or memory.
- A coroutine/fiber has a small stack yet a deep call chain.

Stack overflow can manifest as a runtime error, exception, signal, or process termination. Specific behavior depends on the OS, runtime, and how the stack is allocated/guarded.

### 10.2. Guard Pages and Stack Probing

Some OSs/runtimes place a **guard page** or boundary-detection mechanism on the stack. When an access goes past the allocated region, the system can detect and report an error rather than silently overwriting other memory.

For large stack allocations, compilers/runtimes may use **stack probing**: touching each page region according to rules to ensure the guard mechanism triggers and detects overflow more safely. This mechanism depends on ABI/compiler/OS.

### 10.3. Stack Canaries

Some compilers place a **stack canary** in the frame to detect certain types of overflows past local regions that overwrite control data. Before returning, code checks whether the canary was altered. This is a risk-mitigation measure; it does not guard against all memory errors and does not replace bounds checking or safe design.

## 11. Unwinding: Walking Back the Call Stack on Return or Error

### 11.1. What Is Unwinding?

**Stack unwinding** is the process of exiting active frames, typically when a function returns, an exception is thrown, or the runtime needs to restore control flow. During unwinding, the system may:

- Identify the current frame and the next frame.
- Restore necessary registers/state.
- Run cleanup handlers or destructors according to runtime rules.
- Find an appropriate handler for an exception.
- Continue at the handling point or terminate the thread/process if unhandled.

A normal return may simply restore the current frame. Unwinding due to an exception may skip over multiple frames and requires metadata to know how to restore each frame's state.

### 11.2. Unwind Metadata

With optimized machine code, it is not always possible to walk frames by reading a frame pointer chain. Compilers can emit **unwind metadata** describing how to restore state across instruction regions. Common formats include DWARF call frame information on many Unix-like systems and unwind information in the PE/Windows format.

This metadata assists debuggers, profilers, exception runtimes, and crash reporters in reconstructing call stacks. Missing or corrupt metadata can result in incomplete stack traces or failed unwinding, especially under optimization.

### 11.3. Exceptions and Cleanup

An exception can originate from a deep frame and be handled in an upper frame. The runtime walks back up the call stack, finds a compatible handler, and performs cleanup per the platform's contract.

~~~text
main()
  └── process()
        └── parse()
              └── decode()  ← raises error

Unwind:
    exit decode
    cleanup parse if needed
    find handler in process
    if handled: continue at handler
~~~

Not every system uses exceptions or automatic cleanup. Some runtimes use error returns, status codes, or cancellation. Regardless of mechanism, terminating a call must ensure related state and resources are handled properly.

## 12. The Call Stack and Different Execution Units

### 12.1. Each OS Thread Typically Has Its Own Stack

In the standard OS thread model, each thread has its own stack to hold active calls for that thread. Two threads running the same function have two independent frame chains:

~~~mermaid
flowchart TD
    P["Process: shared code / heap / globals"]
    P --> T1["OS thread A"]
    P --> T2["OS thread B"]
    T1 --> S1["Call stack A<br/>main → handle → parse"]
    T2 --> S2["Call stack B<br/>main → worker → encode"]
~~~

This prevents calls on thread A from overwriting thread B's locals. However, if both threads access the same global/heap object, synchronization is still required.

### 12.2. Fibers/Coroutines Can Use Separate Stacks or Continuations

Runtime-managed units can organize call state in two ways:

- **Stackful fiber/coroutine:** has its own stack or managed stack region, capable of keeping a call chain across suspension.
- **Stackless coroutine/task:** the compiler/runtime saves state/continuation at suspend points; does not necessarily maintain a complete independent call stack.

When a task migrates to another worker thread, the runtime must preserve locals and continuation state according to its model. Therefore, **OS thread TLS does not automatically follow the task**; the runtime may provide separate task-local context.

### 12.3. Async Stack Traces May Not Resemble Synchronous Call Stacks

In asynchronous programs, a function can initiate a task and return before the task completes. Later, the task continues from a callback/coroutine on another worker. The physical call stack at that moment may not contain the original caller, even though logically an async relationship exists.

Runtime-aware debuggers can reconstruct an **async call chain** using continuation/task metadata, unlike walking the synchronous stack frames of an OS thread.

## 13. End-to-End Example: Nested Calls and Local Data

Suppose a program processes a record:

~~~text
function handle_record(record):
    normalized = normalize(record)
    result = calculate_score(normalized)
    return format_result(result)

function calculate_score(value):
    subtotal = value.base + value.adjustment
    return subtotal * value.factor
~~~

When `handle_record` calls `normalize`, `handle_record`'s frame must keep state to resume after `normalize` returns. When calling `calculate_score`, that function has parameter `value`, local `subtotal`, and a return address back to the call site in `handle_record`. When `calculate_score` finishes, it returns the result per ABI; the caller proceeds with `format_result`.

~~~mermaid
sequenceDiagram
    participant H as handle_record
    participant N as normalize
    participant C as calculate_score
    participant F as format_result
    H->>N: call normalize(record)
    N-->>H: return normalized
    H->>C: call calculate_score(normalized)
    C-->>H: return result
    H->>F: call format_result(result)
    F-->>H: return formatted
    H-->>H: return result to caller
~~~

### 13.1. Which State Belongs to Each Call?

| Call | Parameters | Locals/intermediate values | Return address leads to |
|---|---|---|---|
| `handle_record` | `record` | `normalized`, `result` if needing storage | Caller of `handle_record` |
| `normalize` | `record` | Temporary normalized data | Position after call in `handle_record` |
| `calculate_score` | `value` | `subtotal` | Position after call in `handle_record` |
| `format_result` | `result` | Formatting buffer/string if needed | Position after call in `handle_record` |

The table describes **logical state**, without asserting all locals are assigned stack slots. The compiler might hold `result` in a register, inline `normalize` or `format_result`, or optimize expressions so no physical `subtotal` variable is created.

## 14. Observing the Call Stack During Debugging and Profiling

The call stack helps answer the question **which calls did execution flow through to reach the current position**.

### 14.1. Stack Traces

A stack trace typically displays a sequence of frames, function names, addresses, and potentially source files/line numbers. When crashing, it helps determine:

- The function where the error was detected.
- The chain of callers leading to that function.
- The path through libraries or the runtime.
- Which thread encountered the error.
- Where the stack or state might have been corrupted earlier.

Stack traces are not always complete. Inlining, tail calls, stripped symbols, missing unwind metadata, stack corruption, or async continuations can cause results to differ from source code structure.

### 14.2. Debuggers and Profilers

A debugger can display a **backtrace/call stack**, select frames, inspect parameters/locals if information remains, and switch between threads. Profilers can sample PCs and unwind to identify which functions consume CPU.

When a variable is reported as `optimized out`, the debugger is not necessarily broken; the compiler may have eliminated the variable or not kept it in an inspectable location. When a frame does not appear, the function may have been inlined or tail-call optimized.

### 14.3. When Are Stack Traces Unreliable?

- The stack pointer or return address was overwritten by a memory bug.
- Unwind metadata is absent, mismatches the binary, or was stripped unexpectedly.
- JIT-generated code has not had corresponding metadata registered with tools.
- Stack frames were optimized away or inlined.
- A task suspended/resumed and the logical call chain no longer matches one physical stack.

When investigating, combine stack traces with matching symbols, debug metadata, logs, crash dumps, thread states, and exact build info.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Every function has an identical frame." | Layout depends on ISA, ABI, compiler, and optimizations; some functions need no separate stack frame. |
| "The return address is always on the stack." | Some architectures use link registers or other mechanisms; return info must be preserved, not necessarily on the stack. |
| "The frame pointer always exists." | Compilers can omit FP and use SP or unwind metadata. |
| "All local variables reside on the stack." | Locals can sit in registers, be optimized away, or be stored elsewhere. |
| "The call stack holds all data of a function." | It only holds necessary call state; heap/global/TLS and other regions have separate lifetimes. |
| "Every function call must allocate a new frame." | Inlining, tail calls, or other optimizations can eliminate separate physical frames. |
| "Stack overflow is only caused by recursion." | Large stack locals, deep call chains, small stacks, or too many frames can also cause overflow. |
| "Interrupts or system calls always create normal function frames." | Kernel entries and interrupt frames follow separate architectural/OS conventions. |
| "Stack traces always reflect the exact function tree in source." | Optimizations, async, JIT, and missing metadata can make stack traces differ from source structure. |
| "Coroutine locals are always bound to one OS thread." | Coroutine state can be saved in continuations and resumed on another worker. |

## 16. Summary of How a Call Is Managed

~~~mermaid
flowchart TD
    A["Caller prepares arguments"] --> B["Call: transfer to callee"]
    B --> C["Preserve return address / state"]
    C --> D["Set up frame and local state if needed"]
    D --> E["Execute function body"]
    E --> F["Prepare return value"]
    F --> G["Restore registers / stack state"]
    G --> H["Return to continuation address"]
    H --> I["Caller continues"]
~~~

This is a conceptual sequence. Some steps are combined or optimized away; how parameters are passed, return addresses saved, and stacks restored are decided by ISA/ABI and compiler.

A single call must preserve the **return address**, **parameters**, **needed local data**, and **state that caller/callee are responsible for keeping**. The call stack is a natural LIFO model for nested calls; stack frames represent each call's state. However, physical frames do not always exist in full: register allocation, inlining, tail calls, and optimizations can alter storage methods.

Understanding call frames, return addresses, and local data helps explain how the CPU moves between functions, why recursion uses the stack, why stack overflows happen, how exceptions unwind, and why debuggers need metadata to reconstruct call stacks. These are foundational mechanisms of software runtime in general, independent of any specific programming language.
