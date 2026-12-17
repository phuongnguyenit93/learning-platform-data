# Calling Conventions, Register Usage, and Stack Layout

## 1. Why Must Compiled Components Agree on Calling Rules?

When a function is called, the caller must pass arguments to the callee, transfer control, and receive a result when the function returns. A CPU does not inherently know where the first argument resides, which registers may be overwritten, or how the stack must be aligned. Compiled components must follow a shared binary contract to interpret machine state correctly at the call boundary.

That contract is described by the **Application Binary Interface (ABI)**. An ABI specifies binary-level details such as calling conventions, argument classification and passing, registers used for arguments and results, register preservation responsibilities, stack layout, data alignment, and certain rules regarding objects and binaries.

This lesson belongs to the **ABI and Interoperability** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtime independent of programming language. Runtime here refers to the runtime of **programs and software in general**, not specific to any single programming language. These principles apply to native code, shared libraries, plugins, FFI, runtimes, compilers, linkers, and components built with different tools or languages.

**Key takeaway:** caller and callee must obey the same calling convention. If the two sides disagree on registers, the stack, data types, or result-return rules, the program can fail even when each component compiles cleanly on its own.

## 2. What Is an ABI?

An **ABI (Application Binary Interface)** is a set of rules enabling compiled components to interact at the machine/binary level. An ABI may include:

- Calling convention: how functions are called and results returned.
- Register convention: which registers carry arguments, hold return values, and must be preserved.
- Stack convention: how the stack is aligned and used during function calls.
- Data representation/layout: sizes, alignments, and layouts of data types and aggregates.
- Symbol convention: how symbol names are represented and linked.
- Platform-specific object/binary formats and relocations.
- Unwinding, exception, and runtime metadata rules in environments that support them.

An ABI is typically tied to a combination of CPU architecture, operating system, toolchain, and runtime environment. For instance, on the same x86-64 architecture, Windows and Unix-like systems typically use different calling conventions.

### ABI Is Not API

| API | ABI |
| --- | --- |
| Source-level contract: functions, types, behavior, and usage | Binary-level contract: registers, stack, layout, symbols, and linking rules |
| Typically seen by developers in headers, interfaces, and documentation | Must be obeyed by compilers, linkers, runtimes, and binaries |
| Can keep the same API while changing internal implementation | Changing the ABI can break compatibility with existing binaries |

Two libraries can provide similar APIs yet be ABI-incompatible if they differ in calling conventions, struct layouts, or object management.

## 3. What Is a Calling Convention?

A **calling convention** is the portion of an ABI defining how caller and callee coordinate at a function call:

1. Which registers or stack slots hold arguments.
2. How integer, pointer, floating-point, and aggregate arguments are classified and passed.
3. Whether the function returns results in registers or caller-provided memory.
4. Which registers the caller must consider clobbered.
5. Which registers the callee must restore before returning.
6. How the stack must be aligned at the call site.
7. Who is responsible for adjusting the stack space used for stack arguments.

The compiler emits machine code following the chosen calling convention. When caller and callee use two different conventions without an adapter, either side may misread data or corrupt the other's state.

## 4. Caller and Callee

- **Caller:** the code performing the call. It prepares arguments, satisfies ABI preconditions before transferring control, and handles the result when the function returns.
- **Callee:** the called function. It receives arguments according to the ABI, preserves state required by the ABI, and returns results according to the rules.

Conceptual example:

~~~text
caller:
    prepare arguments
    call function
    consume return value

callee:
    receive arguments
    execute function body
    preserve required registers
    return result
~~~

This is a logical model. Compilers can inline functions, eliminate calls, or optimize entire call chains when no physical call boundary needs to be emitted.

## 5. Are Arguments Passed via Registers or the Stack?

ABIs typically prioritize registers for the first few arguments because register access is fast and avoids memory operations. When the count or types of arguments exceed register capacity or per ABI classification rules, some arguments are placed on the stack.

Common categories include:

- Integers and pointers.
- Floating-point values.
- Vector/SIMD values.
- Aggregates such as structs/records.
- Variadic arguments.

Not all ABIs classify arguments the same way. A small struct might be split across multiple registers; a large struct might be passed via memory; certain types might use separate floating-point registers. Rules depend on the ABI, size, alignment, and function declaration.

## 6. Registers Used for Arguments and Results

CPUs have general-purpose registers as well as specialized floating-point/vector registers. An ABI designates registers for:

- Input arguments.
- Return values.
- Return address or control state.
- Stack pointer and frame pointer.
- Scratch/temporary values.

Illustrative example:

~~~text
argument registers:
    arg1, arg2, arg3, ...

return registers:
    result

stack:
    overflow arguments
    saved state
    local storage
~~~

A function may receive integer arguments in general-purpose registers and floating-point arguments in vector registers. The caller must classify arguments according to the ABI rather than simply counting "first, second, third argument."

## 7. Caller-Saved and Callee-Saved Registers

This is one of the most important rules in a calling convention.

- **Caller-saved (volatile):** the callee is permitted to overwrite them. If the caller still needs a value in such a register after the call, the caller must save or recompute it.
- **Callee-saved (non-volatile):** if the callee uses and modifies the register, the callee must restore its original value before returning.

Example:

~~~text
caller:
    value = keep_in_register
    save value if it is in a volatile register
    call callee
    restore/use value

callee:
    save any non-volatile register it will modify
    use registers
    restore non-volatile registers
    return
~~~

### Why Split Into Two Groups?

If the caller does not need values to survive across a call, it can keep them in volatile registers without saving anything. The callee does not need to save every register—only the non-volatile registers it actually modifies.

This division helps compilers optimize state saving/restoration and creates predictable call boundaries.

## 8. Register Convention Example on x86-64 System V

On systems using the **System V AMD64 ABI** (common on Linux and many Unix-like x86-64 systems), typical rules for scalar arguments are:

| Argument Group | First Registers Typically Used |
| --- | --- |
| Integer/pointer | RDI, RSI, RDX, RCX, R8, R9 |
| Floating-point/vector scalar | XMM0 through XMM7 per classification |
| Integer/pointer return | RAX (some aggregates may additionally use RDX) |
| Floating-point return | XMM0 (additional registers may be used depending on result type) |

Common callee-saved registers:

- RBX
- RBP
- R12, R13, R14, R15

Other general-purpose registers among the argument/temporary set are typically caller-saved under this ABI. Additional specific rules apply for vector registers, flags, the stack pointer, and aggregate data types.

**This is a concrete example of one ABI**, not a universal rule for all x86-64 CPUs. Windows x64 uses different argument assignment and register preservation rules.

## 9. Register Convention Example on Windows x64

Under the common Windows x64 calling convention:

| Argument Position | Integer/Pointer | Floating-Point |
| --- | --- | --- |
| First argument | RCX | XMM0 |
| Second argument | RDX | XMM1 |
| Third argument | R8 | XMM2 |
| Fourth argument | R9 | XMM3 |

Register selection is based on **argument position** and argument kind. Subsequent arguments are passed on the stack according to ABI rules.

Common general-purpose non-volatile registers include RBX, RBP, RDI, RSI, RSP, and R12–R15. XMM6–XMM15 have portions of state required to be preserved under Windows x64 rules. Exact details on register classes and prolog/epilog requirements are defined in the platform ABI.

### Shadow Space (Home Space)

The caller typically reserves 32 bytes of shadow/home space on the stack for the first four register argument positions. The callee may use this area per ABI rules to spill register arguments if needed.

This is a notable difference from System V AMD64. A function compiled for one ABI cannot arbitrarily call a function compiled for the other simply because both run on x86-64.

## 10. Register Convention Example on AArch64

Under AAPCS64, common on 64-bit ARM:

| Group | Registers Typically Used |
| --- | --- |
| Integer/pointer arguments | X0–X7 |
| Floating-point/SIMD arguments | V0–V7 |
| Integer/pointer return | X0, possibly also X1 depending on type |
| Floating-point/vector return | V0, possibly additional registers depending on type |
| Frame pointer/link register | X29 / X30 |

Registers X19–X28 are generally callee-saved; X29 is commonly used as the frame pointer when needed; X30 is the link register receiving the return address from a branch-with-link instruction. AAPCS64 also defines detailed rules for SIMD/FP registers, stack, platform registers, and aggregates.

### Quick Comparison

| Characteristic | System V AMD64 | Windows x64 | AAPCS64 |
| --- | --- | --- | --- |
| Architecture | x86-64 | x86-64 | AArch64 |
| First integer args | RDI, RSI, RDX, RCX, R8, R9 | RCX, RDX, R8, R9 | X0–X7 |
| FP args | XMM0–XMM7 by classification | XMM0–XMM3 by position | V0–V7 |
| Stack alignment | 16-byte at call boundary per ABI | 16-byte per ABI rules | 16-byte |
| Notable specific feature | 128-byte red zone in user-space ABI | 32-byte shadow space | Link register X30 |

Do not use this table to infer every detail of aggregates, variadic calls, vector ABIs, or unwinding. Those cases have additional rules.

## 11. Return Address and How Functions Return to the Caller

Once the callee finishes, the CPU must know the address at which to resume execution in the caller. The ABI and architecture specify how this address is stored:

- On x86-64, the CALL instruction typically pushes the return address onto the stack.
- On AArch64, the BL instruction writes the return address into link register X30; the callee may need to save X30 if it calls another function or needs to preserve the address.

This difference affects stack frames and function prologs/epilogs. One should not assume all architectures store the return address on the stack.

## 12. What Is the Stack in a Function Call?

The **call stack** is a memory region used to store the state of active function calls and temporary data according to runtime/ABI conventions.

A stack frame may contain:

- Return address or saved link register.
- Callee-saved registers the function must restore.
- Local variables not kept in registers.
- Spill slots for temporary values.
- Arguments placed on the stack.
- Area reserved for outgoing child function calls.
- Padding to satisfy alignment.
- ABI/runtime-specific metadata or special areas.

Compilers may omit a dedicated frame pointer, keep local variables solely in registers, or optimize a frame nearly out of existence. "One function" does not necessarily correspond to an easily recognizable fixed stack frame in every binary.

## 13. Stack Pointer and Frame Pointer

- **Stack pointer (SP/RSP):** points to the current stack position according to architecture/ABI rules.
- **Frame pointer (FP/RBP/X29):** a register that may serve as a stable anchor for accessing data within a frame.

A frame pointer is useful for debugging, stack walking, and certain local/argument accesses. However, compilers often omit the frame pointer to free a register for computation, relying on SP-relative addressing or unwind metadata instead.

Therefore:

- Not every function has a frame pointer.
- Stack layout should not be inferred from a single FP register alone.
- Stack unwinding may require metadata beyond a frame-pointer chain.

## 14. General Stack Frame Layout

A stack frame on many platforms may contain regions such as:

~~~text
Higher addresses
+-----------------------------+
| Caller frame / arguments    |
+-----------------------------+
| Return address or saved LR  |  (depends on architecture/call path)
+-----------------------------+
| Saved callee-saved registers|
+-----------------------------+
| Local variables             |
| Spill slots                 |
| Temporary storage           |
+-----------------------------+
| Outgoing call area          |
+-----------------------------+
Lower addresses
~~~

This is only a conceptual diagram. Exact ordering, growth direction, placement of arguments, return address, and outgoing-call area vary by architecture and ABI. Many common architectures grow the stack toward lower addresses, but that should not be treated as a universal definition of a stack.

## 15. Stack Alignment

**Alignment** requires an address to be divisible by a specified multiple. ABIs typically require the stack pointer to be aligned at a call boundary to:

- Support load/store instructions with alignment requirements.
- Ensure the callee can construct its frame under uniform assumptions.
- Support SIMD/vector and high-alignment data types.
- Allow compilers and runtimes to emit efficient machine code.

For instance, several 64-bit ABIs require 16-byte stack alignment at the call site. Certain data types or stack regions may require stricter alignment under specific conditions.

If the caller violates alignment, the callee may execute instructions assuming an aligned address and encounter faults or incorrect behavior on some architectures.

### Alignment at Entry May Differ from Call Site

On x86-64 System V, the stack is aligned according to rules at the CALL instruction; CALL pushes the return address, so the RSP value observed upon entering the callee is offset by 8 bytes relative to the pre-CALL boundary. On other ABIs, entry/call-site rules must be checked in the corresponding documentation.

## 16. Red Zone and Shadow Space

These two concepts belong to specific ABIs:

### System V AMD64 Red Zone

The System V AMD64 user-space ABI defines a 128-byte area directly below the stack pointer that leaf functions can temporarily use without adjusting RSP. This lets certain functions avoid creating a stack frame just for temporary data.

The red zone is not a universal Windows x64 rule, should not be used arbitrarily in kernel code, and does not apply if the execution environment does not follow the corresponding ABI.

### Windows x64 Shadow/Home Space

Windows x64 requires the caller to reserve a 32-byte region for the first four register argument positions. The callee may use that region per ABI rules. It belongs to the call frame and is not like a red zone.

The two mechanisms have different purposes and locations; they are not interchangeable.

## 17. Stack Arguments and Stack Cleanup Responsibility

When arguments do not all fit in registers, some ABIs place the remainder on the stack. Caller and callee must agree on:

- Which offset relative to SP/frame pointer each argument occupies.
- Alignment and padding of each argument.
- Ordering of arguments on the stack.
- Who adjusts the stack space allocated for the call.

In some older 32-bit x86 calling conventions:

- `cdecl` typically had the caller clean up stack arguments.
- `stdcall` typically had the callee clean up stack arguments.

In modern common 64-bit ABIs, rules differ and typically the caller manages its outgoing argument area. Older 32-bit examples must not be generalized to all platforms.

## 18. Floating-Point and Vector Arguments

Floating-point and vector arguments typically have dedicated register classes. ABIs may use XMM/YMM/ZMM on x86 or V-registers on AArch64.

This means two functions with the same number of parameters but different parameter types can use different registers. For example:

~~~text
function f(integer a, floating b, integer c)

ABI may assign:
    a -> general-purpose argument register
    b -> floating-point/vector argument register
    c -> next eligible general-purpose argument register
~~~

Allocation rules may depend on both order and class of parameters, not merely linear position. Large vectors or special types may have additional alignment and register-class rules defined by the ABI.

## 19. Aggregates: Structs, Records, and Large Types

An aggregate can be passed in several ways:

- Split across one or more registers if permitted by the ABI.
- Passed in floating-point/vector registers if its fields qualify.
- Passed via stack memory.
- Passed by address to caller-prepared memory.

Rules depend on size, alignment, field layout, and ABI classification. A small struct may travel in registers; a large struct may be passed indirectly.

### Hidden Return Pointer (sret)

If a result is too large or ineligible for direct register return, the ABI may use a hidden pointer to caller-allocated memory. The callee writes the result into that region.

This pointer is commonly called a **structure return pointer** or `sret`. It may occupy a parameter slot according to ABI rules, shifting the register positions of arguments visible in source code.

This is one reason why inferring registers solely from a source-language signature can be wrong.

## 20. Variadic Functions and Variable Arguments

Variadic functions accept a variable number of arguments, such as `printf`-style functions. Caller and callee must agree on:

- How fixed arguments are passed.
- How variable arguments are classified by type.
- Information needed for the callee to read the right register/stack arguments.
- Language-level type promotion rules, if applicable.

The ABI may require metadata or additional rules so the callee can access variadic arguments distributed across multiple register classes and the stack. One should not read the stack at hardcoded fixed offsets.

### Risks of Prototype Mismatches

If a caller declares the wrong signature or parameter types, the callee may read the wrong registers, wrong sizes, or misinterpret the data. Bugs might not appear immediately and may only surface under a different combination of arguments.

## 21. Stack Frames When a Function Calls Another Function

When a callee calls another function, it may need to:

- Preserve the current return address.
- Save callee-saved registers that it will modify.
- Prepare outgoing arguments for the child call.
- Maintain stack alignment prior to the call.
- Ensure live local values are not overwritten.

A leaf function (one that calls no other functions) may need less stack setup. Compilers can optimize prologs/epilogs, perform tail-call optimization, or inline calls to reduce overhead.

### Tail Calls

A tail call occurs when a function finishes by transferring control to another function with no further work after the call returns. If the ABI and optimization conditions permit, the compiler may reuse the frame instead of allocating a new one. This affects stack traces and the number of observed frames.

## 22. Prolog and Epilog

- **Prolog:** the function's entry code that sets up required state, such as adjusting the stack, saving registers, and establishing a frame pointer.
- **Epilog:** the function's exit code that restores registers, adjusts the stack, and returns control.

Conceptual example:

~~~text
function entry:
    save required registers
    allocate local stack space
    align stack if needed
    execute body
    restore registers
    release stack space
    return
~~~

Compilers may omit steps when unnecessary. A simple function may execute just a return instruction; another may have a complex prolog/epilog due to stack allocations, exception handling, or register pressure.

## 23. Stack Unwinding and Debugging

**Stack unwinding** is the process of walking backward through call frames to determine the call path or restore state when exceptions, signals, debuggers, or profilers need to traverse the stack.

Unwinding may rely on:

- Frame pointer chains, if present.
- Unwind metadata emitted by the compiler/linker.
- ABI rules and register/stack conventions.
- Runtime-specific metadata for exception handling.

If a binary lacks unwind metadata or has incorrect metadata, stack traces may be truncated, debuggers may fail to walk frames, or exception propagation may fail.

### ABI and Cross-Boundary Exceptions

Compatible calling conventions do not guarantee an exception can be thrown from one runtime/language into another. Exception ABIs, personality routines, object lifetimes, and cleanup behavior must also be compatible. At C/FFI boundaries, it is generally best to catch exceptions on the source side and translate them into error codes/results per the contract rather than letting exceptions arbitrarily cross the ABI boundary.

## 24. What Bugs Does an ABI Mismatch Cause?

If caller and callee disagree on the calling convention, failures may include:

- The callee reads the wrong registers and receives incorrect arguments.
- The return value is read from the wrong register or memory region.
- The callee overwrites registers the caller expects preserved.
- The stack pointer becomes misaligned or incorrectly restored.
- Misalignment causes load/store faults.
- The stack is cleaned up twice or not cleaned up at all.
- Aggregates/variadic arguments are decoded incorrectly.
- Unwinding/debugging cannot reconstruct the call stack.

These errors can cause crashes, memory corruption, or silent data corruption with no clear diagnostic message.

## 25. Why Must the ABI Be Unified at FFI Boundaries?

A **Foreign Function Interface (FFI)** allows components written or compiled in different environments to call each other. When crossing FFI, both sides must agree on:

- Calling convention.
- Data sizes and layouts.
- Alignment and ownership.
- How strings, buffers, callbacks, and handles are passed.
- How errors are represented.
- Memory allocation and deallocation rules.
- Threading and callback lifetimes.

A wrapper can bridge two different ABIs. For example, an adapter receives arguments in ABI A, rearranges registers/stack and translates data into ABI B. The adapter must handle data types, not just the call instruction.

## 26. The C ABI Is Often Used as an Interoperability Boundary

The C ABI is commonly chosen as a boundary between languages because many compilers and runtimes support calling functions under a C-compatible ABI. However, "the C ABI" still depends on platform and toolchain.

When designing an interoperable interface:

- Use data types with explicit sizes and meanings.
- Avoid exposing structs with uncontrolled compiler-dependent layouts.
- Provide object create/destroy functions instead of having callers free memory with a different allocator.
- Use opaque handles when internal layout should not be published.
- Explicitly define buffer ownership and lifetimes.
- Return error codes/results instead of letting exceptions cross incompatible boundaries.

An identical C header is not sufficient to guarantee a stable ABI if layout, packing, calling conventions, or compiler flags change.

## 27. Symbol Naming and Name Mangling

A compiler may transform a source-level function name into a different symbol name in the binary to encode namespaces, overloads, parameter types, or other metadata. This mechanism is commonly called **name mangling**.

If two components do not agree on symbol naming, the linker may fail to find the function or bind to the wrong symbol. Some languages offer a way to declare symbols with C linkage to use naming rules compatible with the C ABI.

Name mangling is part of binary interoperability, but it is not the entire ABI. Matching symbol names still do not guarantee matching calling conventions, data layouts, and ownership.

## 28. Inspecting ABIs in Practice

When investigating a bug appearing only at a library/plugin/FFI boundary:

1. Identify the architecture, OS, compiler, and ABI each binary was built with.
2. Compare the calling conventions of the declaration and the implementation.
3. Check parameter/return types, sizes, and alignments.
4. Check caller-saved/callee-saved register usage.
5. Check stack alignment and shadow/red zones if defined by the ABI.
6. Check struct packing, enum sizes, pointer widths, and hidden parameters.
7. Check symbol names and linkage.
8. Check unwind metadata and exception boundaries.
9. Use a disassembler/debugger to inspect registers/stack at the call site and function entry.
10. Write a minimal test calling across the exact boundary with various argument and return types.

One should not conclude an ABI matches just by looking at source prototypes. Inspect the actual binaries and compiler targets.

## 29. Illustrative Example of a Call with Arguments and Result

Suppose a conceptual function:

~~~text
long combine(long a, double b, long c)
~~~

Depending on the ABI:

- `a` may go into the first general-purpose argument register.
- `b` may go into a floating-point/vector argument register.
- `c` may go into the next general-purpose register per classification rules.
- The `long` result may be returned in an integer return register.
- The caller must preserve live values kept in caller-saved registers.
- The callee must restore callee-saved registers that it modifies.
- The stack must obey ABI alignment at the call site.

There is no single register assignment valid for all platforms. This example shows that even with the same logical signature, the ABI defines the concrete passing mechanism.

## 30. Checklist for Designing an ABI Boundary

- [ ] Caller and callee are built for compatible ABIs.
- [ ] Calling convention is explicitly declared on both sides.
- [ ] Parameter/return types have consistent layout and sizes.
- [ ] Aggregates, variadics, and hidden return parameters are handled correctly.
- [ ] Caller-saved/callee-saved register conventions are respected.
- [ ] Stack alignment and stack argument area match the ABI.
- [ ] Red zone/shadow space are used only when allowed by the target ABI.
- [ ] Object/buffer ownership and lifetimes are defined.
- [ ] Memory allocation/deallocation does not mix incompatible allocators.
- [ ] Errors/exceptions do not cross boundaries outside the contract.
- [ ] Symbol naming/linkage and versioning are compatible.
- [ ] Unwind/debug metadata are appropriate if stack traces or exceptions are needed.
- [ ] Integration tests exist using real binaries on the target platform.

## 31. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "ABI and API are the same." | API is the source/behavioral contract; ABI is the binary contract. |
| "Same CPU architecture means same calling convention." | The same architecture can have different ABIs by OS/toolchain, like System V vs. Windows x64. |
| "Arguments are always passed sequentially on the stack." | Many ABIs use registers for integers, pointers, and floating-point; aggregates follow specific rules. |
| "The callee is allowed to clobber any register." | The callee must restore any callee-saved registers it modifies. |
| "The caller must save all registers before calling." | The caller only needs to preserve live values held in volatile registers per the ABI. |
| "All architectures push the return address onto the stack." | x86 CALL usually pushes the return address; AArch64 uses link register X30. |
| "Every function has a frame pointer." | Compilers can omit the frame pointer and use unwind metadata. |
| "The stack always grows toward lower addresses." | This is common on many platforms, not a universal architectural definition. |
| "16-byte alignment applies to every ABI." | Alignment depends on the ABI, data types, and call boundary. |
| "Red zone and shadow space are the same region." | Red zone belongs to System V AMD64; shadow space belongs to Windows x64 with a different purpose. |
| "Structs are always passed by copying everything onto the stack." | Aggregates can be split into registers, passed indirectly, or placed on the stack depending on the ABI. |
| "Matching symbol names means ABI compatibility." | Calling conventions, layouts, registers, stack, and ownership must also match. |
| "Exceptions can be thrown across any FFI boundary." | Exception/unwind runtimes must be compatible; errors usually must be converted to results/error codes at the boundary. |

## 32. Self-Check

**Question 1.** How does an ABI differ from an API?

**Question 2.** What does a calling convention specify between caller and callee?

**Question 3.** How do caller-saved and callee-saved registers differ?

**Question 4.** Why must the caller preserve a live value if it resides in a volatile register?

**Question 5.** Why can System V AMD64 and Windows x64 not arbitrarily cross-call even though both run on x86-64?

**Question 6.** What does stack alignment ensure?

**Question 7.** How does the red zone differ from shadow space?

**Question 8.** Why might a function receive a hidden return pointer even if the source signature does not show it?

**Question 9.** Why can stack traces still work when the compiler omits the frame pointer?

**Question 10.** Why should exceptions not arbitrarily cross a C ABI boundary?

### Suggested Answers

1. An API describes the interface and behavior at the source-code level; an ABI describes how binaries interact at the register, stack, layout, and linkage level.
2. How arguments are passed, results returned, registers preserved, stack aligned, and who manages stack argument space.
3. Caller-saved registers may be overwritten by the callee; callee-saved registers must be restored by the callee if modified.
4. Because the callee is permitted to use volatile registers; if the caller needs the value after the call, the caller must save or recompute it.
5. Because the two ABIs differ in argument registers, stack layout, register preservation, and call frame areas.
6. Ensures stack addresses satisfy ABI requirements and alignment constraints of load/store instructions or data types.
7. The red zone is a 128-byte area below RSP in the System V AMD64 user-space ABI; shadow space is 32 bytes reserved by the caller for the callee in Windows x64.
8. Because the ABI may require the caller to allocate storage for a large aggregate return and pass that address as a hidden parameter.
9. Compilers can emit unwind metadata allowing debuggers/runtimes to reconstruct frames without a frame-pointer chain.
10. Because exception objects, unwinding, cleanup, and runtime ABIs may be incompatible; the boundary should catch and translate them into a stable error contract.

## 33. Takeaways

When a function or library is called across a binary boundary, ask:

1. **Which ABI do both sides use?** Are the architecture, OS, and toolchain compatible?
2. **Where are arguments located?** General-purpose registers, FP/vector registers, or stack?
3. **How are results returned?** Return registers or caller-allocated memory?
4. **Which registers must be preserved?** Are caller-saved and callee-saved rules obeyed?
5. **Does the stack have the right layout and alignment?** Are shadow space, red zone, outgoing arguments, or saved state handled properly?
6. **Does the boundary have additional rules?** Aggregates, variadic arguments, unwinding, symbol naming, ownership, and exception handling?

An ABI is the binary contract enabling caller and callee to agree on argument passing, return values, register usage, and stack organization. Callers must preserve live values in volatile registers; callees must restore non-volatile registers they modify; both must obey ABI stack alignment and layout. Details such as register maps, red zones, shadow space, return addresses, and aggregate classification differ across System V AMD64, Windows x64, AAPCS64, and other ABIs.

For **the runtime of programs and software in general**, understanding calling conventions and stack layouts helps safely integrate libraries, plugins, and FFI, diagnose binary mismatch bugs, build compatible adapters, and maintain interoperability across independently compiled components.
