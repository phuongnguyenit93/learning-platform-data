# Parameter Passing, Return Values, and Register Preservation under the ABI

When one function calls another, both sides must agree on how arguments are passed, where the return value is placed, which registers may be modified, and how the stack is organized. This convention is called a **calling convention**. It is a crucial part of the **Application Binary Interface (ABI)**, enabling code compiled from different files or libraries to call each other properly.

An ABI specifies a binary-level contract. A function may implement the right algorithm and still break the program if it violates the ABI—for instance, by overwriting a callee-saved register, breaking stack alignment, or reading arguments from the wrong register. Therefore, when reading assembly, writing assembly functions, or linking libraries, you must clearly know the ABI of the target platform.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish ISA, ABI, and calling convention.
- Describe the function call cycle, argument passing, stack frame setup, and return.
- Identify argument-passing registers and return-value registers across common ABIs.
- Distinguish caller-saved and callee-saved registers.
- Explain register-preservation responsibilities of caller and callee.
- Apply stack alignment rules and understand the roles of shadow space/red zone.
- Explain how an ABI handles floating-point arguments, stack arguments, variadic functions, and aggregate returns.
- Read x86-64 System V and Windows x64 assembly examples.
- Identify common ABI bugs when writing assembly or calling libraries.
- Use compiler output and a debugger to inspect actual parameter passing.

## 1. ISA, ABI, and calling convention

Three related but non-synonymous concepts:

- **Instruction Set Architecture (ISA):** the instruction set understood by the CPU, architectural registers, data types, addressing modes, and instruction behavior. Examples: x86-64 and AArch64.
- **Application Binary Interface (ABI):** the contract allowing compiled components to interact at the binary level. An ABI can specify the calling convention, data-type sizes/alignment, symbol/linking rules, object format, exception/unwind rules, and certain system rules.
- **Calling convention:** the specific part governing how functions are called: whether arguments pass via registers or the stack, where return values live, which registers the caller/callee must preserve, and how the stack must be aligned.

Two systems sharing the x86-64 ISA can still use different ABIs. For example, Linux and many Unix systems use the System V AMD64 ABI; Windows uses the Microsoft x64 calling convention. An assembly function following Linux rules cannot by default be safely called under the Windows ABI.

### Why is a shared contract needed?

Suppose a C program calls a function written in assembly. The C compiler needs to know where the first argument sits, where to read the return value from, and which registers remain intact after `call`. The assembly function must adhere to those exact rules. If the two sides do not follow the same ABI, the program can fail even if each individual code snippet looks reasonable.

An ABI also allows libraries to be compiled independently from applications. When both use the same ABI and meet other compatibility conditions, the linker can combine object files into an executable program.

## 2. Call and return cycle of a function

A typical function call can be pictured through these steps:

1. The caller prepares arguments according to the calling convention.
2. The caller protects any values in caller-saved registers that it still needs after the call.
3. The caller executes the call instruction, such as `call` on x86-64 or `bl` on AArch64.
4. The callee receives arguments, may save callee-saved registers it plans to use, and allocates required stack space.
5. The callee performs its work and places the result in the ABI-designated location.
6. The callee restores any callee-saved registers it modified and returns control to the caller.
7. The caller reads the result and continues.

```mermaid
sequenceDiagram
    participant Caller
    participant ABI as Calling Convention
    participant Callee
    Caller->>Caller: Prepare arguments
    Caller->>Callee: call / bl
    Note over Caller,Callee: Arguments in registers or stack per ABI
    Callee->>Callee: Prologue, save preserved registers
    Callee->>Callee: Execute function body
    Callee->>Callee: Place return value
    Callee-->>Caller: corresponding ret
    Caller->>Caller: Read result and continue
```

The compiler may optimize away or eliminate some steps. A leaf function that calls no other functions may not need to save the return address onto the stack beyond the call instruction's mechanism; the compiler may also omit the frame pointer or perform a tail call. Even when the implementation changes, the ABI contract must still be upheld.

## 3. Passing arguments via registers and the stack

A CPU has a finite number of registers, yet a function can take many arguments. ABIs typically prioritize passing initial arguments through registers to reduce memory accesses. When the count or type of arguments exceeds register capacity, the remainder are placed on the stack or passed via memory according to ABI rules.

C function example:

```c
long combine(long a, long b, long c) {
    return a + 2 * b + 3 * c;
}
```

The compiler must map `a`, `b`, `c` into locations understood by both caller and callee. On x86-64 System V, the first three integer/pointer arguments usually live in `RDI`, `RSI`, `RDX`. On Windows x64, they usually live in `RCX`, `RDX`, `R8`.

Arguments exceeding the designated registers go on the stack. Exact positions, padding, and alignment depend on the ABI; do not deduce them simply by counting `push` instructions in an optimized function.

### Arguments are not necessarily all integers

ABIs typically classify arguments by data type:

- Integer and pointer.
- Floating-point.
- Vector/SIMD.
- Aggregates such as `struct` or `union`.

Some ABIs have separate register groups for floating-point/vector values. Aggregates may be split into parts and placed into multiple registers, or passed via the stack/memory. Exact rules must be checked against the right ABI and data type.

## 4. Caller-saved and callee-saved registers

This is one of the most important rules when calling a function.

### Caller-saved (volatile) registers

Caller-saved registers are registers that **the callee is permitted to overwrite**. If the caller holds a value it needs after the call, the caller must save that value before the call and restore it after the function returns.

Example: the caller keeps a temporary variable in `R10`, then calls another function. If the ABI defines `R10` as caller-saved, the caller cannot assume `R10` remains intact after `call`.

### Callee-saved (non-volatile) registers

Callee-saved registers are registers whose **original values the callee must restore** if the callee uses and modifies them. The caller can rely on these registers remaining intact after the function returns.

If the callee does not use a callee-saved register, it does not need to save or restore it. If it does use one, the common pattern is to save it to the stack in the prologue and restore it in the epilogue.

### Responsibility comparison

| Register Category | Who is responsible for preservation? | What may the caller assume after `call`? |
|---|---|---|
| Caller-saved / volatile | Caller saves if it still needs the value | The value may have changed |
| Callee-saved / non-volatile | Callee restores if it modified it | The original value is preserved |

This rule does not mean some registers are "more important." It splits the cost of state preservation between both sides so the compiler can optimize according to actual usage.

## 5. Caller-saved and callee-saved example on x86-64

Suppose a function needs to keep a temporary value across a call to another function. The compiler may place that value in a callee-saved register, or spill it to the stack if appropriate.

Assembly example under System V AMD64:

```asm
; long wrapper(long x)
; long helper(long x)
;
; SysV: x is passed in RDI, result in RAX.

wrapper:
    push    rbx             ; RBX is callee-saved: save old value
    lea     rbx, [rdi + 1]  ; preserve x + 1 across call to helper
    call    helper          ; helper may overwrite caller-saved regs
    add     rax, rbx        ; helper result + preserved value
    pop     rbx             ; restore caller's RBX
    ret
```

In this example, `wrapper` modifies `RBX`, so it must restore `RBX` before returning. `RDI` is caller-saved, but does not need saving because `wrapper` does not reuse the argument after calling `helper`. `RAX` holds the return value of `helper` and is also caller-saved; `wrapper` uses the result immediately after the call.

`push rbx` decreases the stack pointer by 8 bytes. Upon entering a function under SysV AMD64, `RSP` is normally offset by 8 bytes from a 16-byte boundary because `call` pushed the return address. Pushing another 8 bytes aligns `RSP` to 16 bytes before `call helper`, satisfying the alignment requirement in this example.

If a function saves multiple registers or allocates local variables, the compiler calculates the total prologue size so that the stack remains properly aligned at every required point.

## 6. System V AMD64 ABI on Linux and many Unix systems

The System V AMD64 ABI is the common calling convention for x86-64 programs on Linux and many Unix-like systems. The tables below describe baseline rules for ordinary calls; aggregates, vectors, variadics, and special types have additional classification rules.

### Argument-passing registers

| Argument Group | Registers in Order |
|---|---|
| Integer/pointer | `RDI`, `RSI`, `RDX`, `RCX`, `R8`, `R9` |
| Floating-point | `XMM0` through `XMM7` |

The two register groups are allocated independently based on argument classification. Example:

```c
long calculate(long a, double scale, int mode, float bias, long count);
```

For simple scalar types, the mapping is typically:

| Argument | Location |
|---|---|
| `a` (`long`) | `RDI` |
| `scale` (`double`) | `XMM0` |
| `mode` (`int`) | `RSI` |
| `bias` (`float`) | `XMM1` |
| `count` (`long`) | `RDX` |

If suitable registers run out or an aggregate cannot be assigned to registers per ABI rules, arguments may be passed on the stack. You cannot simply look at the first/second position in the parameter list to deduce a single register across all data types.

### Return-value registers

| Common Result Type | Return Location |
|---|---|
| Integer/pointer scalar | `RAX` |
| Certain integer results wider than 64 bits | `RDX:RAX` per type rules |
| `float`/`double` | `XMM0` |
| Certain small aggregates | One or more integer/SSE registers per ABI classification |

Large aggregates or aggregates classified as memory may be returned via a **hidden structure-return pointer**: the caller allocates memory, passes its address as a hidden argument, the callee writes the result into that memory, and normally returns the pointer itself in `RAX`. Whether registers or a hidden pointer are used depends on aggregate size and classification, not merely the `struct` keyword.

### Caller-saved and callee-saved

| Group | Typical Registers |
|---|---|
| Caller-saved | `RAX`, `RCX`, `RDX`, `RSI`, `RDI`, `R8`–`R11` and vector registers per SysV rules |
| Callee-saved | `RBX`, `RBP`, `R12`–`R15`, `RSP` |

Vector registers XMM/YMM/ZMM are normally volatile under SysV AMD64. The ABI also has rules for floating-point control registers, vector state, and special registers; when writing assembly using SIMD or advanced floating-point features, consult the exact ABI version and target ISA.

### Stack alignment

For a standard SysV AMD64 function call:

- The caller aligns `RSP` to a 16-byte boundary before executing `call`.
- The `call` instruction pushes an 8-byte return address.
- When the callee starts, normally `RSP mod 16 = 8`.
- After the prologue, the callee must organize the stack with proper alignment before calling another function or executing instructions requiring alignment.

Some cases passing vectors on the stack may require stricter alignment, such as 32 bytes for stack arguments containing `__m256`. Thus 16 bytes is the baseline rule, not the only alignment ever required.

### Red zone

SysV AMD64 reserves a **128-byte red zone** directly below the current `RSP` address for user-space code. A leaf function can use this region for temporary data without adjusting `RSP`, because the ABI protects this region from being overwritten by user-space signal/interrupt handlers under baseline rules.

The red zone is unsuitable for kernel code or environments that do not follow the user-space ABI. When compiling kernel or special code, compilers are usually configured not to use the red zone.

## 7. Windows x64 calling convention

Windows x64 uses a different rule set from System V AMD64, even on the same x86-64 ISA. This difference matters when calling DLLs, writing assembly on Windows, or linking code across environments.

### First four argument positions

Windows x64 uses four register slots by **parameter position**:

| Parameter Position | Integer/pointer | Floating-point |
|---:|---|---|
| 1 | `RCX` | `XMM0` |
| 2 | `RDX` | `XMM1` |
| 3 | `R8` | `XMM2` |
| 4 | `R9` | `XMM3` |

Unlike SysV, these are positional slots. If the first parameter is an integer and the second is a double, they normally use `RCX` and `XMM1`, not `RCX` and `XMM0`.

Parameters beyond the first four positions are passed on the stack per ABI layout and alignment rules.

### Shadow space (home space)

The caller must reserve **32 bytes of shadow space** on the stack for the four register argument positions before every function call. The callee may use this region to spill register arguments if needed. The caller also allocates stack space for any additional arguments.

At callee entry, the return address sits at `[RSP]`; the shadow space normally starts at `[RSP+8]` and occupies the next 32 bytes. The fifth argument onward follows after that region per ABI stack layout.

### Return and preserved registers

| Category | Common Rule |
|---|---|
| Integer/pointer return | `RAX` |
| Floating-point return | `XMM0` |
| Caller-saved GPR | `RAX`, `RCX`, `RDX`, `R8`–`R11` |
| Callee-saved GPR | `RBX`, `RBP`, `RDI`, `RSI`, `R12`–`R15`, `RSP` |
| Caller-saved vector | `XMM0`–`XMM5` |
| Callee-saved vector | `XMM6`–`XMM15` |

Aggregate and vector return types have their own rules; some structs are returned in `RAX` or a register pair, while others require a hidden return pointer. Consult the Microsoft x64 ABI for specific types.

### Stack alignment and red zone

Windows x64 requires the stack to be 16-byte aligned at call sites per convention. Upon entering the callee after `call`, the return address leaves `RSP` offset by 8 bytes from a 16-byte boundary. The caller must allocate shadow space and stack argument space; the callee structures an appropriate prologue/epilogue.

Windows x64 **does not have a red zone** equivalent to SysV. You must not use the area below `RSP` as temporary local storage without adjusting the stack per the ABI.

### Variadic functions

For variadic functions like `printf`, Windows x64 requires floating-point arguments in the first four positions to be duplicated into the corresponding integer registers to support varargs rules. This is an important difference to remember when writing direct assembly calls.

## 8. Quick comparison: System V AMD64 vs. Windows x64

| Attribute | System V AMD64 | Windows x64 |
|---|---|---|
| First integer/pointer args | `RDI`, `RSI`, `RDX`, `RCX`, `R8`, `R9` | `RCX`, `RDX`, `R8`, `R9` across four positions |
| First FP args | `XMM0`–`XMM7`, allocated independently | `XMM0`–`XMM3` by parameter position |
| Integer return register | `RAX` | `RAX` |
| FP return register | `XMM0` | `XMM0` |
| Shadow space | No Windows-style mandatory 32-byte region | Caller reserves 32 bytes |
| Red zone | 128 bytes in user-space ABI | None |
| Typical callee-saved GPRs | `RBX`, `RBP`, `R12`–`R15`, `RSP` | `RBX`, `RBP`, `RDI`, `RSI`, `R12`–`R15`, `RSP` |
| Typical callee-saved vectors | Vector registers normally volatile | `XMM6`–`XMM15` |

Never mix the two columns. An assembly function expecting its first argument in `RDI` but called under Windows x64 will read wrong data if the caller placed the argument in `RCX`.

## 9. Overview of AArch64 (ARM 64-bit)

On AArch64, AAPCS64 is the standard procedure call convention in the ARM ecosystem. For ordinary scalar arguments:

| Purpose | Registers |
|---|---|
| Integer/pointer arguments | `X0`–`X7` |
| Floating-point/SIMD arguments | `V0`–`V7` |
| Integer return value | `X0` (some wide results also use `X1`) |
| FP/vector return value | `V0` (some results also use `V1`) |
| Typical callee-saved GPRs | `X19`–`X29` and `SP` per AAPCS64 rules |

`X30` is the link register (LR), written with the return address by `BL`. A leaf function can return directly via `RET`; a non-leaf function must preserve the return address if it calls another function that overwrites LR, usually by saving LR onto the stack in the prologue.

The AArch64 stack pointer must maintain 16-byte alignment at public interfaces per AAPCS64. Detailed rules for SIMD, scalable vectors, aggregates, `X18`, and the platform register depend on the ABI/platform; when writing assembly, use the exact AAPCS64 variant of the operating system.

## 10. Stack arguments and stack frames

When the number of arguments exceeds available registers, the ABI places the rest on the stack. The stack usually grows downward toward lower addresses on x86-64 and AArch64, while argument layout, padding, and alignment are specified by the ABI.

A function's stack frame may contain:

- Return address (saved by the call instruction or stored in the link register depending on ISA).
- Callee-saved registers that must be restored.
- Local variables and temporary values.
- Spill slots when the compiler moves values from registers to the stack.
- Outgoing arguments area for functions the callee will call.
- Shadow/home space under the Windows x64 ABI.

```text
High addresses
┌──────────────────────────────┐
│ Arguments passed on stack    │
├──────────────────────────────┤
│ Return address / saved LR    │
├──────────────────────────────┤
│ Saved callee-saved registers │
├──────────────────────────────┤
│ Local variables              │
├──────────────────────────────┤
│ Spill slots / outgoing args  │
└──────────────────────────────┘
Low addresses (stack usually grows down)
```

This is an illustration, not a fixed layout for every function. Compilers may omit the frame pointer, keep local variables in registers, or reuse stack space when variable lifetimes do not overlap.

### Frame pointer is not mandatory in every function

`RBP` on x86-64 or `X29` on AArch64 can often serve as a frame pointer, yet compilers may use that register for other purposes when optimizing frame-pointer omission. Debuggers can still unwind the stack using unwind metadata or ABI rules if properly generated.

## 11. Stack alignment and hard-to-find bugs

Certain SIMD instructions or library routines assume the stack is aligned per the ABI. If an assembly function misaligns `RSP`, subsequent calls may crash or read/write wrong memory locations.

Common bug example on SysV AMD64:

```asm
bad_function:
    sub     rsp, 16
    call    helper          ; may call helper with misaligned stack
    add     rsp, 16
    ret
```

At a standard SysV AMD64 entry, `RSP mod 16 = 8`. Subtracting 16 does not change the remainder, so `RSP` remains 8 bytes off immediately before `call`; this is an alignment bug. If only 8 bytes were needed at standard entry, `sub rsp, 8` would bring `RSP` to a multiple of 16. However, you must account for all pushes and allocations in the prologue rather than blindly copying a stack-adjustment snippet without checking the current state.

Practical rule: determine alignment at entry, sum all bytes pushed/allocated, and ensure `RSP` achieves the required alignment immediately before every `call` instruction. Restore the stack accurately before returning.

## 12. Variadic functions and default argument promotions

Variadic functions accept a variable number of arguments, for example:

```c
printf("count=%d value=%.2f\n", count, value);
```

The compiler and callee must follow ABI rules for both fixed and variable arguments. In C, default argument promotions apply to arguments after `...`: `float` is promoted to `double`, and narrow integer types undergo integer promotion, typically to `int` or `unsigned int`.

On SysV AMD64, `%al` passes an **upper bound** on the number of vector registers used to pass arguments for a variadic call per ABI rules. On Windows x64, floating-point arguments in the first register slots are duplicated into corresponding integer registers for variadic calls. This is why you should not hand-write a `printf` call in assembly without knowing the specific ABI.

Variadic arguments must match the format string and types read by the callee. If the format string expects a `double` while the caller passes the wrong type, behavior can be undefined or produce corrupted data.

## 13. Aggregates, structs, and hidden return pointers

For functions returning scalars, the result location is straightforward, such as `RAX` or `XMM0`. For `struct`, `union`, or large vectors, the ABI specifies how results are classified and returned.

Example:

```c
struct Pair {
    long first;
    long second;
};

struct Pair make_pair(long a, long b);
```

Under one ABI, a small `Pair` may be returned across two registers. For larger aggregates or those classified as memory, the caller may allocate memory and pass a hidden pointer for the callee to write the result. This hidden pointer can shift the positions of explicit arguments.

Because aggregate rules differ across SysV, Windows, and AArch64, do not write assembly based on guesswork about struct size. Check the ABI and compiler output for your exact target.

## 14. What do caller and callee need to do?

### Caller responsibilities

1. Place arguments into registers or stack in the proper ABI order/classification.
2. Allocate shadow space or required stack area if mandated by the ABI.
3. Align the stack properly before the call instruction.
4. Save values in caller-saved registers if still needed after the call.
5. Assume caller-saved registers may change across the call.
6. Read the result from the proper return register or memory area.

### Callee responsibilities

1. Read arguments according to the ABI.
2. If using callee-saved registers, save old values and restore them before returning.
3. Maintain stack alignment and stack pointer per ABI rules.
4. Place the result in the proper register or memory location.
5. Restore the stack frame and all preserved state.
6. Return control properly.

### Why doesn't the callee save all registers?

If the callee had to save every register, every call would incur many unnecessary memory operations. If the caller had to save every register, overhead would likewise rise. ABIs choose a split of volatile and non-volatile registers so each side pays only for the state it actually needs to keep.

## 15. Calling functions from C and inspecting assembly

Create `abi_demo.c`:

```c
long add3(long a, long b, long c) {
    return a + b + c;
}

double scale_value(double value, double factor) {
    return value * factor;
}

int main(void) {
    long total = add3(10, 20, 30);
    double scaled = scale_value(1.5, 4.0);
    return (total == 60 && scaled == 6.0) ? 0 : 1;
}
```

On Linux x86-64, compile to assembly to inspect:

```bash
gcc -O0 -S -masm=intel abi_demo.c -o abi_demo.s
gcc -O2 -S -masm=intel abi_demo.c -o abi_demo_opt.s
```

At `-O0`, the compiler usually produces a stack frame that is easier to observe. At `-O2`, the compiler may inline functions, keep values in registers, or eliminate calls if it can prove the result. Thus the two assembly files can differ significantly despite identical C source.

To inspect a linked binary:

```bash
objdump -d -Mintel ./abi_demo
readelf -Ws ./abi_demo
```

`objdump` displays machine instructions; `readelf` displays symbols and ELF metadata. On Windows, you can use the Visual Studio Developer Command Prompt with `dumpbin /DISASM` or the corresponding debugger.

## 16. Observing registers with a debugger

With GDB on Linux:

```bash
gcc -g -O0 abi_demo.c -o abi_demo
gdb ./abi_demo
```

Inside GDB:

```text
break add3
run
info registers rdi rsi rdx rax rsp rbp
disassemble /m add3
```

When stopped at the start of `add3` under SysV AMD64, you can observe the three arguments in `RDI`, `RSI`, `RDX`. After stepping to `ret` or setting a breakpoint in the caller after the call, inspect `RAX` to see the result. Compiler optimizations can change register locations and instruction ordering; use `-O0` for initial observation.

## 17. Function call ABI vs. system call ABI

Function calls within the same process use the language/platform calling convention ABI. System calls transition from user mode to kernel mode and use an operating-system-specific convention.

Example on Linux x86-64:

- System call number goes in `RAX`.
- Arguments normally go through `RDI`, `RSI`, `RDX`, `R10`, `R8`, `R9`.
- The `syscall` instruction overwrites `RCX` and `R11` per architectural rules.
- The result or error code is returned in `RAX` per the Linux syscall ABI.

A notable difference is that the fourth argument of a Linux x86-64 syscall resides in `R10`, whereas a regular System V AMD64 function call uses `RCX` for the fourth integer argument. Never use the function-call register table to write direct syscalls by hand.

## 18. Common ABI mistakes

**Reading arguments from the wrong registers.** Assembly written for SysV reads `RDI`, while a Windows caller placed the first argument in `RCX`.

**Failing to restore callee-saved registers.** An assembly function modifies `RBX` or `R12` and returns without restoring it, corrupting the caller's state.

**Assuming caller-saved registers stay intact.** The caller holds data in `R10`, calls a function, then reuses `R10` without saving it; the callee is allowed to overwrite it.

**Misaligned stack.** A prologue pushes/allocates an inappropriate number of bytes, causing subsequent calls to violate the ABI or SIMD instructions to fault.

**Forgetting shadow space on Windows x64.** A caller hand-written in assembly calls a function without reserving 32 bytes of home space.

**Using the red zone on Windows or in kernel code.** The 128-byte red zone is a SysV AMD64 user-space rule, not a universal rule across environments.

**Mixing up FP argument slots between ABIs.** SysV allocates integer and FP groups independently; Windows x64 uses positional slots.

**Returning structs incorrectly.** The callee places a result in `RAX` even though the ABI requires a hidden return pointer or multiple registers.

**Writing variadic calls incorrectly.** The caller omits default promotions or register metadata required by the ABI.

**Using the function ABI for system calls.** Argument registers and clobber rules can differ.

## 19. Procedure for reading an assembly function

When analyzing a function, step through:

1. Identify the target ISA and ABI from the OS, compiler target, or binary format.
2. Read the C/C++ prototype if available to know argument counts and types.
3. Map each argument to registers/stack per the proper ABI.
4. Identify which registers are caller-saved and callee-saved.
5. Read the prologue: pushes, stack pointer subtraction, saving frame pointer or preserved registers.
6. Track values through instructions and nested function calls.
7. Identify the location of the return value.
8. Read the epilogue: restoring registers, stack pointer, and return instruction.
9. Check alignment at every call instruction.
10. If aggregates, vectors, or variadics appear, consult the specific classification rules.

## Self-Check Questions

1. How do ISA and ABI differ?
2. Does a caller-saved register mean the callee is required to save it?
3. If a callee modifies `RBX` under SysV AMD64, what must it do before returning?
4. In which registers are the first three integer arguments passed under SysV AMD64?
5. Which integer/FP register pairs do the first four argument slots on Windows x64 use?
6. What is Windows x64 shadow space used for?
7. Why does stack alignment matter before a `call` instruction?
8. Why might a function returning a `struct` receive an extra hidden pointer?
9. How does the fourth argument of a Linux x86-64 syscall differ from a SysV function call?
10. Why can Windows x64 argument-passing rules not be applied to Linux x86-64?

### Answer Hints

- The ISA specifies the instruction set and architectural state; the ABI specifies the binary contract between components, including the calling convention.
- Caller-saved means the callee is permitted to overwrite it; the caller saves it if it still needs the value.
- The callee must save the old `RBX` value and restore it before returning.
- SysV AMD64 uses `RDI`, `RSI`, `RDX` for the first three integer/pointer arguments.
- Windows x64 uses the slots `RCX/XMM0`, `RDX/XMM1`, `R8/XMM2`, `R9/XMM3` by position.
- Shadow space is 32 bytes reserved by the caller so the callee can spill/home the four register arguments.
- Stack alignment satisfies callee assumptions and data-access instructions that require alignment.
- Large aggregates or memory-classified aggregates may be returned via caller-allocated memory whose address is passed invisibly.
- Linux x86-64 syscalls use `R10` for the fourth argument; SysV function calls use `RCX`.
- Both environments share the same ISA yet have different ABIs, so argument locations, register preservation, and stack layout differ.

## Key Takeaways

The ABI is a binary contract enabling caller and callee to coordinate arguments, return values, registers, and the stack. Caller-saved registers may be overwritten by the callee, so the caller must save them if still needed; callee-saved registers must be restored by the callee if modified. System V AMD64 and Windows x64 both run on x86-64 yet differ in argument passing, shadow space, red zone, and preserved register sets. AArch64 uses AAPCS64 with its own register groups. Stack alignment, aggregate returns, and variadic calls also obey specific ABI rules. When reading or writing assembly, identify the right ABI first, then check each argument, register clobber, stack frame, and return path.
