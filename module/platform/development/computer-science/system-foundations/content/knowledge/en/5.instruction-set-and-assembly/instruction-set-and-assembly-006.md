# Function Calls, Stack Frames, and Calling Conventions

When a program calls a function, the CPU must know which instructions to jump to, where arguments are passed, where to save the return address, and how to receive the result. If a function calls another function, and that function calls a third, each call needs its own execution state so that upon returning, the program continues from the exact right point.

Systems use the **call stack** and **stack frames** to manage most of this state. A **calling convention** specifies how the caller and callee exchange arguments, return values, registers, stack space, and how state is preserved. These rules are part of the **Application Binary Interface (ABI)**, enabling code compiled from separate components to call one another properly.

This lesson moves from call and return instructions, stack frame layout, and prologue/epilogue to common conventions on x86-64 System V, Windows x64, and AArch64. Through assembly examples, learners will understand why the same C function can be compiled into different code across platforms, how a debugger traces calls, and what bugs can occur when violating the ABI.

## 1. Why do we need a calling convention?

A program is typically split into functions to reuse code, separate responsibilities, and control complexity. Example:

~~~c
long add(long a, long b) {
    return a + b;
}

int main(void) {
    long result = add(10, 20);
    return (int)result;
}
~~~

When `main` calls `add`, the CPU must perform a sequence of steps:

1. Place arguments where `add` expects them.
2. Save the address of the next instruction in `main`.
3. Transfer control flow to the code of `add`.
4. Allow `add` to use registers and memory according to agreed rules.
5. Place the return value in the designated location.
6. Restore necessary state and return to the saved address.

If the compiler of `main` and the compiler of `add` do not agree on where arguments live or which registers must be preserved, the function may receive wrong data or corrupt the caller's state.

A calling convention solves this problem with a binary contract. It is not merely programming-language syntax; it determines how compiled components communicate at the machine level.

## 2. Call and return instructions

### 2.1. Function calls on x86

On x86 and x86-64, the CALL instruction typically performs two actions:

- Pushes the address of the next instruction (the return address) onto the stack.
- Jumps the instruction pointer to the address of the called function.

The RET instruction pops the return address from the stack and transfers control to that address.

Model:

    Caller                         Callee
      |                               |
      | prepare arguments             |
      | CALL function                 |
      |------------------------------>|
      |     CPU saves return address  |
      |                               | execute function
      |                               |
      |<------------------------------|
      | RET: pop return address       |
      | resume instruction after CALL |

CALL does not understand the meaning or data types of arguments on its own. It only controls execution flow and saves the return address. Passing arguments and returning results are defined by the calling convention.

### 2.2. Function calls on AArch64

On AArch64, the BL (Branch with Link) instruction jumps to the function and saves the return address in the link register x30 (LR). The RET instruction normally uses LR to return.

Because the return address sits in a register rather than being automatically pushed onto the stack like CALL on x86, an AArch64 function that calls another function generally must save LR if it still needs to return to its original caller. Usually LR is saved in the stack frame of a non-leaf function.

This is an important difference between instruction set architectures. The concept of a function call is the same, but the hardware mechanism and ABI rules can differ.

## 3. The call stack and function call order

The **call stack** is the stack region used to manage active function calls. When function A calls B, and B calls C, the state of each call is stacked in nested order:

    main()
      |
      +--> A()
             |
             +--> B()
                    |
                    +--> C()

When C finishes, execution returns to B. When B finishes, execution returns to A. Finally A returns to `main`. This order follows the last-in, first-out (LIFO) principle.

Each function invocation can create an **activation record**, typically represented by a stack frame. The frame contains or references the information needed for that invocation to continue and finish properly.

A stack frame may contain:

- The return address or link information to locate the return address.
- Callee-saved registers that the function uses and must restore.
- Local variables that need to reside on the stack.
- Temporary space (spill slots) when the compiler needs to save register values.
- Arguments passed on the stack if required by the ABI.
- Alignment padding or space for outgoing calls to other functions.

Not every function needs to allocate a frame with all these components. Simple functions may not use an explicit stack frame; the compiler may keep variables in registers or omit the frame pointer as an optimization.

### 3.1. Which direction does the stack usually grow?

On many common architectures such as x86-64 and AArch64, a thread's stack usually grows toward lower addresses: allocating additional stack space decreases the stack pointer. However, this is not a mandatory rule for every architecture.

The stack is a virtual memory region allocated by the operating system for each thread. Each thread typically has its own stack, whereas the heap and global data belong to the process address space and are shared among threads of the same process.

## 4. A stack frame viewed from x86-64

A simple stack frame can be visualized as follows:

    Higher addresses
    +-------------------------------+
    | Arguments passed on stack     |  if any
    +-------------------------------+
    | Return address                |  placed on stack by CALL
    +-------------------------------+
    | Saved frame pointer (RBP)     |  if frame pointer is used
    +-------------------------------+
    | Saved registers               |
    +-------------------------------+
    | Local variables / spill slots |
    +-------------------------------+
    | Alignment / scratch area      |
    +-------------------------------+
    | Current RSP                   |
    +-------------------------------+
    Lower addresses

This is a conceptual diagram, not a mandatory layout. The positions of arguments, saved registers, local variables, and padding vary by ABI, compiler, optimization level, and specific function.

### 4.1. RSP and RBP

On x86-64:

- RSP (Stack Pointer) points to the current top of the stack.
- RBP (Base/Frame Pointer) can be used as a stable anchor for accessing locations within the frame.

When a frame pointer is used, the compiler usually sets RBP at the beginning of the function. Local variables and saved data can be accessed at negative offsets relative to RBP; stack arguments and the return address may lie at positive offsets.

However, RBP is a general-purpose register in x86-64. An optimizing compiler may omit the frame pointer and use RBP for other purposes. Debuggers then rely on unwind/debug information generated by the compiler to trace the stack.

## 5. Function prologue and epilogue

The **function prologue** is the opening part of a function that sets up the necessary state. The **function epilogue** is the closing part that restores state and prepares to return to the caller.

A typical prologue/epilogue on x86-64 might be:

~~~asm
function:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32       ; reserve space for local variables, illustrative example

    ; function body

    mov  rsp, rbp
    pop  rbp
    ret
~~~

Explanation:

1. PUSH RBP saves the caller's old frame pointer.
2. MOV RBP, RSP sets up the frame pointer for the current function.
3. SUB RSP, 32 reserves an additional 32 bytes on the stack.
4. The function body performs its work.
5. MOV RSP, RBP discards the local stack area.
6. POP RBP restores the previous frame pointer.
7. RET pops the return address and returns to the caller.

In real code, the compiler may use LEAVE instead of the two instructions restoring RSP/RBP; it may save additional callee-saved registers or omit creating a frame pointer. If a function needs neither local variables nor saved registers, the prologue can be very short or eliminated.

### 5.1. System V x86-64 function example

Under the System V AMD64 convention, the first three integer or pointer arguments are passed in RDI, RSI, and RDX in order. Integer return values are usually placed in RAX.

C code:

~~~c
long add3(long a, long b, long c) {
    return a + b + c;
}
~~~

Illustrative assembly:

~~~asm
add3:
    push rbp
    mov  rbp, rsp

    lea  rax, [rdi + rsi]
    add  rax, rdx

    pop  rbp
    ret
~~~

When the caller invokes the function:

~~~asm
    mov  edi, 10       ; a
    mov  esi, 20       ; b
    mov  edx, 30       ; c
    call add3
    ; RAX holds 60
~~~

The example omits stack alignment setup and surrounding details of a complete caller function to focus on arguments and return values. In a real program, the caller must strictly follow the full ABI, including stack alignment and register preservation.

## 6. Calling convention and ABI

A **calling convention** governs how functions are called at the machine level. An **ABI** is broader, encompassing the calling convention along with other binary compatibility rules such as:

- Argument placement and passing rules.
- Return value rules.
- Caller-saved and callee-saved registers.
- Stack alignment.
- Data type and data structure layout/representation.
- Symbol naming, library linking, and exception/unwind handling rules.

The ABI is a contract among the compiler, assembler, linker, runtime, and library code. Two components can be compiled separately and still call each other if they use compatible ABIs.

### 6.1. Caller-saved and callee-saved

Registers are typically divided into two groups:

- **Caller-saved (volatile):** the caller must save the value itself if it still needs it after the call. The callee may overwrite these registers.
- **Callee-saved (nonvolatile):** if the callee uses and modifies the register, the callee must restore its original value before returning.

For example, suppose the caller holds an important value in a volatile register before calling a function. If it wants to use that value after the call, the caller must save it on the stack or another safe place per the ABI.

Conversely, the callee only needs to save the nonvolatile registers that it actually uses. This rule avoids having every function save all CPU registers on every call.

### 6.2. Why are rules necessary?

Suppose the caller keeps variable `x` in a register. If the callee arbitrarily overwrites that register without following the rule, the caller might use a corrupted value after returning.

The calling convention allows the compiler to decide:

- Which values must be preserved across a call.
- Which values can be placed in volatile registers.
- Which registers the callee must preserve.
- When values need to be spilled onto the stack.

There is no single universal rule across all architectures. You must identify the specific ABI of the program being analyzed.

## 7. System V AMD64 ABI on Linux and many Unix systems

On x86-64 systems using the System V ABI, common basic rules for scalar arguments include:

### 7.1. Integer and pointer arguments

The first six integer/pointer arguments are passed via:

| Order | Register |
|---:|---|
| 1 | RDI |
| 2 | RSI |
| 3 | RDX |
| 4 | RCX |
| 5 | R8 |
| 6 | R9 |

Subsequent arguments are passed on the stack according to ABI rules. For floating-point types, XMM registers are used according to argument classification rules; you cannot merely count argument positions and assume all types share a single register sequence.

### 7.2. Return values

- Simple integer or pointer values are normally returned in RAX.
- Floating-point values are normally returned in XMM0.
- Certain struct types may be returned in one or more registers.
- Large data types or specially classified types are returned via a caller-allocated memory region whose hidden address is passed to the callee.

Struct return rules depend on size and ABI type classification; do not assume every struct is returned in RAX.

### 7.3. Callee-saved and caller-saved registers

For common integer registers:

| Group | Registers |
|---|---|
| Callee-saved | RBX, RBP, R12, R13, R14, R15 |
| Caller-saved | RAX, RCX, RDX, RSI, RDI, R8, R9, R10, R11 |

RSP must be properly restored so the caller can continue using the stack. Vector registers and additional rules have their own sections in the ABI; the table above summarizes only the general-purpose integer registers.

### 7.4. Stack alignment

System V AMD64 requires the stack to be aligned to a 16-byte boundary at the point of a function call under baseline rules. Because CALL pushes an 8-byte return address onto the stack, right when the callee starts, RSP is typically offset by 8 bytes from a 16-byte boundary.

The prologue must account for this state when allocating local space or calling other functions. Certain cases of passing vectors on the stack require stricter alignment; the compiler handles this per ABI and argument type.

### 7.5. Red zone

System V AMD64 defines a 128-byte **red zone** immediately below RSP. User-space code may use this area for temporary data without decrementing RSP, per the ABI contract.

The red zone is not shared between threads and is not a place to store data that must survive across arbitrary calls. Kernel code does not use the red zone under normal rules; other environments may not support this region. You must not assume a red zone exists on Windows x64.

## 8. Windows x64 calling convention

Windows x64 uses its own calling convention. For ordinary arguments, the first four argument positions use registers by position:

| Argument Position | Integer / Pointer | Floating-Point |
|---:|---|---|
| 1 | RCX | XMM0 |
| 2 | RDX | XMM1 |
| 3 | R8 | XMM2 |
| 4 | R9 | XMM3 |

Subsequent arguments are passed on the stack. Actual rules also depend on data types and variadic cases.

### 8.1. Shadow space / home space

The caller must reserve 32 bytes of **shadow space** (also called home space) on the stack for the callee, even when the first four arguments are passed in registers. The callee may use this region to save the register arguments when needed.

Shadow space is part of the call protocol; it is not equivalent to the callee's local variables. The caller must also maintain stack alignment per the ABI.

### 8.2. Preserved registers

Common nonvolatile integer registers include RBX, RBP, RDI, RSI, and R12–R15; RSP must be restored. The volatile group generally includes RAX, RCX, RDX, and R8–R11.

For vector registers, Windows x64 distinguishes XMM0–XMM5 as volatile and XMM6–XMM15 as nonvolatile per ABI rules. Therefore, when writing assembly or native code calling across library boundaries, both integer and vector rules must be respected.

### 8.3. Two x86-64 ABIs cannot be mixed arbitrarily

A function compiled for System V normally expects its first argument in RDI; a function compiled for Windows x64 normally expects its first argument in RCX. If the caller uses one rule and the callee uses the other, the function may receive wrong arguments, corrupt registers, or misalign the stack.

Compilers may support attributes or thunks to bridge calling conventions, but code must declare and link them explicitly. Never call two functions with different ABIs directly as though they share the same contract.

## 9. Calling convention on AArch64

AArch64 (ARM 64-bit) typically uses AAPCS64, part of the Arm Architecture Procedure Call Standard.

Basic rules:

- The first integer/pointer arguments normally go through x0 to x7.
- Floating-point and vector arguments are passed via SIMD/floating-point registers v0 to v7 according to type classification.
- Integer return values normally reside in x0; some values may also use x1.
- x19 to x28 are common callee-saved registers.
- x29 is normally used as the frame pointer (FP) when needed.
- x30 is the link register (LR), holding the return address written by BL.
- The stack pointer must satisfy the 16-byte alignment requirement at ABI-specified points.

### 9.1. Why must a non-leaf function save LR?

A **leaf function** is a function that does not call any other function. When called via BL, LR holds the return address to the caller and the function can use RET to return.

If a function calls another function with BL, the new BL instruction overwrites LR. If the function still needs to return to its original caller, it must save LR before performing the nested call, typically by pushing it into its stack frame.

Diagram:

    Caller --BL--> Function A
                     |
                     | save LR
                     |
                     +--BL--> Function B
                     |
                     | restore LR
                     |
    Caller <--RET----+

This is a classic example showing that a stack frame does not only hold local variables; it also protects control state needed across nested calls.

## 10. Arguments, local variables, and memory areas

A function may receive arguments via registers or the stack. Local variables may be placed on the stack, kept in registers, or optimized away by the compiler if physical storage is unnecessary.

You should not assume that every local variable in C code definitely resides on the stack. Example:

~~~c
int square(int x) {
    int y = x * x;
    return y;
}
~~~

The compiler can keep `x` and `y` in registers and return the result without allocating a separate stack frame. When optimization is enabled, the function may even be inlined into the caller and no longer exist as an actual function call.

### 10.1. Register spilling

A CPU has a finite number of registers. If the compiler needs to keep more live values than available registers, it may **spill** some values onto the stack or another memory area. When needed again, the values are loaded back into registers.

Spill slots typically live inside the stack frame, though they do not necessarily correspond to local variables declared by the programmer. A debugger may show a variable's location shifting between registers and the stack over time.

### 10.2. Stack and heap

| Characteristic | Stack | Heap |
|---|---|---|
| Management | Tied to call/thread lifetime, usually coordinated by compiler and runtime | Dynamic allocation/deallocation via allocator or runtime |
| Typical data | Return address, call state, locals/spills | Objects and memory regions with flexible lifetimes |
| Scope | Usually private to each thread | Usually process-wide and shareable across threads |
| Limits | Stack capacity per thread is bounded | Bounded by virtual memory, RAM, policy, and allocator |
| Common bugs | Stack overflow, stack buffer overflow | Memory leak, use-after-free, heap corruption |

The stack is not the only place containing automatic data, and the heap is not automatically safe when accessed concurrently by multiple threads. Both must be managed properly.

## 11. Nested functions and recursion

When a function calls another function, each call maintains its own state. Recursion is the case where a function calls itself, directly or indirectly.

Example:

~~~c
unsigned long factorial(unsigned int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
~~~

For `factorial(3)`, the nested calls are:

    factorial(3)
      -> factorial(2)
           -> factorial(1)
           <- returns 1
      <- returns 2
    <- returns 6

Each call must retain its own value of `n` and return address. Frames are unwound in the reverse order of their creation.

### 11.1. Stack overflow

If recursion lacks a base case or reaches excessive depth, the stack can exceed its limit. The operating system or runtime may detect an access into a guard page and terminate the process or raise an appropriate error.

Recursion does not always cause issues; what matters is maximum depth, frame size, and compiler/runtime optimization capabilities.

## 12. Leaf functions, tail calls, and optimizations

### Leaf function

A leaf function is a function that calls no other functions. It may not need to save an extra return address or allocate a large frame. On AArch64, a leaf function can often keep LR in x30 until RET. On x86-64, CALL has already placed the return address on the stack upon entry.

### Tail call

A **tail call** occurs when a function finishes by calling another function and directly returning that function's result, with no further work needed after the called function returns.

The compiler can optimize a tail call into a JUMP rather than creating a new frame. In that case, the caller's stack frame can be reused and the frame count does not grow across a chain of tail calls.

### Inlining

The compiler can replace a function call with the function's body at the call site. Inlining reduces CALL/RET overhead and opens further optimization opportunities, though it can increase machine code size.

Consequently, when debugging optimized code, the observed call stack may differ from the function structure in source code. Some functions may be inlined, eliminated, or transformed into another form.

## 13. Variadic functions and complex data types

A **variadic** function accepts a variable number of arguments, for example `printf`:

~~~c
printf("%d %s %.2f\n", count, name, ratio);
~~~

The compiler and ABI must define rules for the callee to determine how to retrieve each argument. In C, `va_start`, `va_arg`, and `va_end` provide the interface for accessing a variable argument list; how data is passed via registers and the stack depends on the ABI.

Some ABIs have special rules for variadic functions, especially when floating-point arguments are present. Therefore, you cannot hand-write a variadic callee in assembly simply assuming all arguments lie contiguously on the stack.

### 13.1. Returning a struct

A return value can be a scalar, vector, or struct. The ABI decides which values return via registers and which require caller-allocated memory.

If a struct is returned via hidden memory, the caller may pass an extra pointer to the result buffer. The callee writes the result to that buffer and returns per ABI rules. This hidden argument can shift the positions of the parameters visible in source code.

This is why, when reading compiler-generated assembly, the number of argument registers may not intuitively match the parameter count written in the C/C++ declaration.

## 14. Debuggers, stack traces, and unwinding

A debugger needs to walk the call chain to display a stack trace. It can use:

- The frame pointer if the compiler retains it.
- Debug metadata such as DWARF on many Unix platforms.
- Platform-specific unwind information, such as Windows x64 unwind metadata.
- Register, stack pointer, and state-recovery rules.

Lacking a frame pointer does not mean a stack trace cannot be generated. The compiler can emit metadata allowing the debugger or runtime to reconstruct how to restore each frame.

Unwinding is also used in exception handling, stack traces, profilers, and certain runtime mechanisms. If hand-written assembly violates the ABI or lacks required metadata, debuggers and exception handlers may fail to walk the stack accurately.

### 14.1. Reading a stack trace

A stack trace typically lists the current frame first, followed by its callers:

    crash_here()
    parse_request()
    handle_connection()
    worker_loop()
    main()

This list describes the chain of active calls at the time of collection. Optimizations such as inlining, tail-call elimination, and frame omission can make the stack trace differ from the exact source-code structure.

## 15. Stack protection and common vulnerabilities

A stack frame holds return addresses and control state, so memory-write bugs can have severe consequences.

### 15.1. Stack buffer overflow

If a function writes past the bounds of a local buffer on the stack, adjacent data may be overwritten. Depending on frame layout and protections, the bug can corrupt other variables, saved registers, or control addresses.

### 15.2. Stack canary

A compiler can insert a check value (stack canary) into the frame. Before the function returns, generated code checks whether this value has been altered. If overwritten, the runtime can abort the program rather than continuing with a potentially corrupted stack state.

Canaries help detect certain forms of stack buffer overflow; they do not prevent all memory bugs and do not replace buffer bounds checking.

### 15.3. NX, ASLR, and shadow stack

- **NX/DEP:** marks data regions as non-executable as machine instructions.
- **ASLR:** randomizes the locations of certain memory regions to make predicting addresses difficult.
- **Shadow stack:** stores a protected copy of return addresses in a separately controlled region; hardware or the OS can verify consistency upon return.

These mechanisms complement each other and depend on architecture, operating system, compiler, and deployment configuration. No single mechanism guarantees a program is free of memory bugs.

### 15.4. ABI violations

Common mistakes in assembly or native code:

- Placing arguments in the wrong registers.
- Failing to preserve callee-saved registers.
- Modifying RSP/SP without restoring it before returning.
- Misaligning the stack before calling another function.
- Mixing up the System V ABI and Windows x64 ABI.
- Failing to save LR on AArch64 before a nested call when returning to the original caller is needed.
- Returning results in the wrong register or handling structs/variadics incorrectly.

These errors can cause crashes, corrupted data, or bugs that only surface under certain optimization configurations.

## 16. Distinguishing function calls and system calls

An ordinary function call transfers control between code sections within the program's same privilege context. It follows the ABI's calling convention.

A **system call** is a request for a service from the kernel, such as reading a file or creating a process. It uses a privilege-transition mechanism provided by the architecture and has its own parameter-passing convention.

For example, on Linux x86-64, the SYSCALL instruction uses a dedicated system call convention; the syscall number is normally placed in RAX and arguments use registers per kernel rules. These rules are not identical to the System V function calling convention. Do not confuse CALLing a library function with SYSCALLing into the kernel.

A library function like `read()` may be a wrapper: it prepares parameters and then executes the appropriate system call. Application code calls the library function according to the ABI; the wrapper communicates with the kernel according to the system call ABI.

## 17. Comparison table of common conventions

| Feature | System V AMD64 | Windows x64 | AArch64 AAPCS64 |
|---|---|---|---|
| First integer argument | RDI | RCX | x0 |
| Next integer arguments | RSI, RDX, RCX, R8, R9 | RDX, R8, R9 | x1–x7 |
| Floating-point arguments | XMM0–XMM7 per ABI classification | XMM0–XMM3 by position | v0–v7 |
| Integer return value | RAX | RAX | x0 |
| Return address | CALL pushes onto stack | CALL pushes onto stack | BL writes to LR (x30) |
| Baseline stack alignment | 16 bytes at call site | 16 bytes at call site | SP aligned to 16 bytes per ABI |
| Special call region | 128-byte red zone in user-space ABI | 32-byte shadow space allocated by caller | LR must be saved if nested call overwrites it |

This table summarizes common cases. Complex data types, vectors, variadics, arguments exceeding register counts, and large return values have more detailed rules. When writing binary-compatible code, consult the exact ABI specification for the target platform.

## 18. Procedure for analyzing a function call in assembly

When reading an assembly snippet containing a function call, you can follow these steps:

1. Identify the architecture and ABI: x86-64 System V, Windows x64, or AArch64.
2. Locate call instructions such as CALL or BL.
3. Identify argument registers and stack space prepared before the call.
4. Check stack alignment at the call point.
5. Enter the function and locate the prologue: saving registers, setting up frame pointer, allocating local stack.
6. Track which volatile/nonvolatile registers are used and restored.
7. Identify where the return value is placed.
8. Locate the epilogue and return instruction such as RET.
9. If the function calls another function, verify the return address and preserved registers.

For example, for a System V AMD64 function taking three integers:

- Before CALL, the caller places arguments in RDI, RSI, RDX.
- CALL pushes the return address onto the stack.
- The callee reads the arguments from the registers.
- The callee places the result in RAX.
- RET returns to the caller.
- The caller reads RAX and continues.

This procedure helps separate what CPU instructions perform, what the compiler generates, and what is mandated by the ABI.

## 19. Common misconceptions

- **A stack frame does not have one fixed layout for all functions.** The compiler can omit the frame pointer, keep variables in registers, or optimize variables away.
- **Not all arguments are passed on the stack.** Many ABIs pass the first several arguments in registers.
- **CALL on x86 does not pass arguments automatically.** It saves the return address and transfers control; the calling convention determines argument locations.
- **RET requires a valid stack or return-address register.** Corrupting the return address can cause execution flow to jump astray.
- **Caller-saved does not mean the callee must save it.** The caller protects values it needs preserved across a call.
- **Callee-saved registers only need to be saved if the callee uses and modifies them.** A function does not need to save every register in every function.
- **RBP is not always a frame pointer.** The compiler may use it as a general-purpose register.
- **Stack and heap serve different roles.** Local variables may live in registers; heap data has dynamic lifetimes.
- **System V AMD64 and Windows x64 do not use the same argument convention.** Assembly code must know the target ABI.
- **On AArch64, BL saves the return address in LR.** Non-leaf functions usually must preserve LR before subsequent calls.
- **Multiple functions in source code do not necessarily produce multiple machine calls.** Inlining and tail-call optimization can alter the call stack.
- **Having a stack trace does not mean every frame corresponds to a separate source function.** Optimizations can merge, omit, or transform frames.

## 20. Self-check

1. What actions does the CALL instruction on x86 perform, and what does RET do?
2. On AArch64, how do BL and LR differ from x86's CALL/stack return address mechanism?
3. How are the call stack and stack frames related?
4. What information can a stack frame contain?
5. What are the roles of RSP and RBP? Why might RBP not be used as a frame pointer?
6. What tasks do a function prologue and epilogue perform?
7. How does a calling convention differ in scope from an ABI?
8. How do caller-saved and callee-saved registers differ?
9. Which registers carry the first six integer arguments under System V AMD64?
10. What is Windows x64 shadow space used for?
11. Why must an AArch64 function that calls another function usually save LR?
12. Why do not all local variables reside on the stack?
13. How does recursion create multiple stack frames, and why can it cause a stack overflow?
14. How can tail calls and inlining alter the call stack?
15. Why is a system call not an ordinary function call?

When learners can answer these questions, they can trace a function call from caller to callee and back, read a basic stack frame, explain argument passing and return values, distinguish common calling conventions, and identify frequent ABI errors in machine code.
