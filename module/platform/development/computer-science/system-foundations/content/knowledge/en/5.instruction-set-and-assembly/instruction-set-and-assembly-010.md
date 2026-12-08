# Reading Simple Assembly from Source Code and Disassembly Output

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect how computers represent data, execute instructions on the CPU, manage memory, and run programs across software layers. This lesson belongs to the **Instruction Sets and Assembly** chapter: the goal is to trace a simple source-code snippet to understand how the compiler turns it into assembly, and then read the disassembly of machine bytes to recognize the instructions the CPU actually executes.

## 1. Three Views of the Same Program

A program can be observed at three closely related levels:

1. **Source code** describes the programmer's intent in a language such as C. Variable names, `if` expressions, loops, and function calls help humans express the problem.
2. **Assembly** represents operations at the instruction-set level of a CPU architecture. It reveals the registers, computations, memory accesses, and branch instructions that the CPU can execute.
3. **Machine code** is the byte sequence encoding the instructions. A disassembler reads bytes in an executable or object file and renders them back as assembly.

For example, the addition `a + b` in C code can become an `add` instruction after the compiler selects appropriate registers. That `add` instruction is in turn encoded into a sequence of bytes per the CPU architecture's rules. Thus, assembly and disassembly output are two more human-readable representations of machine instructions, while source code expresses meaning at a higher level of abstraction.

The usual pipeline for a C program consists of preprocessing, compiling, assembling, and linking. The compiler translates source code into assembly or an intermediate representation and selects machine instructions; the assembler encodes assembly into machine code inside an object file; the linker combines the necessary pieces to produce a loadable, runnable program. A disassembler goes in the reverse direction of observation: taking machine-code bytes and decoding them into assembly instructions. Disassembly does not faithfully reconstruct the original source code, because variable names, comments, and many high-level constructs may have vanished.

## 2. Reading a Line of Assembly

An assembly instruction typically has the form:

```asm
mnemonic operand_1, operand_2
```

`mnemonic` is the operation name, such as `mov`, `add`, `sub`, `cmp`, `test`, `jmp`, or `ret`. Operands can be registers, constants, memory addresses, or labels. In the Intel syntax used in the examples below, the destination operand usually precedes the source operand:

```asm
mov eax, 5                 ; write immediate value 5 into EAX
mov eax, DWORD PTR [rbx+8] ; read 4 bytes from address RBX + 8 into EAX
add eax, esi               ; add ESI into EAX, result stays in EAX
```

Several components to recognize:

| Component | How to Read It | Examples |
|---|---|---|
| Register | Small, high-speed storage area inside the CPU | `eax`, `rdi`, `rsp` |
| Immediate constant | Value encoded directly inside the instruction | `5`, `0x20` |
| Memory operand | Value read or written at the address in square brackets | `[rbx+8]` |
| Label | Name for a location in code, usually a branch target | `.Lloop`, `.Ldone` |
| Mnemonic | Name of the operation the instruction tells the CPU to perform | `mov`, `add`, `jle` |

Register names often hint at data width on x86-64: `rax` is 64 bits, `eax` is 32 bits, `ax` is 16 bits, and `al` is the low 8 bits. Writing to a 32-bit register like `eax` on x86-64 also zeroes the upper 32 bits of `rax`. The qualifiers `BYTE PTR`, `WORD PTR`, `DWORD PTR`, and `QWORD PTR` respectively indicate that the memory operand is 1, 2, 4, and 8 bytes wide.

Not every instruction with an address-looking operand reads memory. For instance, `lea eax, [rdi+4]` computes the address expression `rdi + 4` and writes the result into `eax`; `lea` itself does not load data at that address. By contrast, `mov eax, DWORD PTR [rdi+4]` reads 4 bytes from memory.

## 3. Example: Tracing from C Code to Assembly

Consider the following C function:

```c
int sum_positive(int a, int b) {
    int sum = a + b;
    if (sum <= 0) {
        return 0;
    }
    return sum;
}
```

The function computes the sum of two integers. If the sum is non-positive, it returns 0; if positive, it returns the sum. Assume the addition does not cause signed integer overflow, and the program is compiled for x86-64 under the System V ABI commonly used on Linux. Under this calling convention, the first two integer parameters are passed in `edi` and `esi`, and the integer return value resides in `eax`.

An illustrative assembly form can be:

```asm
sum_positive:
    mov eax, edi        ; EAX = a
    add eax, esi        ; EAX = a + b
    test eax, eax       ; check whether sum equals 0
    jle .Lzero          ; if sum <= 0, jump to .Lzero
    ret                 ; return value currently in EAX
.Lzero:
    xor eax, eax        ; set EAX = 0
    ret                 ; return 0
```

We can read each step in execution order:

- `mov eax, edi` copies parameter `a` from `edi` into `eax`. Variable `sum` in source code does not necessarily have its own memory cell; the compiler can keep its value in a register.
- `add eax, esi` adds parameter `b` into `eax`. After this instruction, `eax` holds the sum.
- `test eax, eax` performs a bitwise AND of `eax` with itself solely to update CPU status flags. It does not store the AND result into an operand. Used this way, the ZF flag indicates whether the sum is zero (and SF/OF indicate sign/overflow).
- `jle .Lzero` is a conditional jump instruction. `jle` checks less-than-or-equal under signed comparison; if true, the CPU jumps to label `.Lzero`. The status flags were set by the immediately preceding `test` instruction.
- If the condition is false, the CPU falls through to `ret`. This instruction ends the function and returns the value in the return register.
- If the condition is true, execution flows to `.Lzero`. `xor eax, eax` XORs the register with itself to produce 0, and then `ret` returns 0.

This example shows how an `if` construct in C can become flag checks and a jump instruction. Another compiler or another optimization level might emit a different instruction sequence while preserving the program's observable behavior.

## 4. Reading Disassembly Output

When decoding machine code, tools usually display addresses or offsets, encoding bytes, and the corresponding assembly instructions. For the example above, an illustrative disassembly snippet might look like this:

```text
offset    machine bytes instruction
0000      89 f8         mov eax, edi
0002      01 f0         add eax, esi
0004      85 c0         test eax, eax
0006      7e 01         jle 0009
0008      c3            ret
0009      31 c0         xor eax, eax
000b      c3            ret
```

Each line pairs three different pieces of information:

- **Offset** indicates the position of the first byte of the instruction within the displayed code section. Actual runtime addresses may differ depending on program loading and tooling.
- **Machine bytes** are the architectural encoding of the instruction. For example, `89 f8` decodes to `mov eax, edi` in this x86-64 context.
- **Assembly instruction** is how the tool presents the meaning of those bytes. Labels may be displayed by the tool as target addresses rather than the original `.Lzero` name.

On the `jle` line, byte `7e` encodes the short conditional jump form `jle`, while byte `01` is the relative displacement. For this relative jump, the CPU adds the displacement to the address of the next instruction: the instruction begins at offset `0006` and is 2 bytes long, so the next address is `0008`; adding `1` lands at `0009`, right at `xor eax, eax`. That is why jump targets in disassembly can appear as computed addresses or synthesized labels.

Addresses, label naming, byte formatting, and column layout depend on the tool and input file. The important thing is to read them relationally: at which address the CPU starts, which bytes form an instruction, which operands that instruction acts upon, and where execution continues next.

## 5. Recognizing Arithmetic, Conditions, and Loops

Several common instruction patterns help connect assembly to source-code constructs:

| Intent in Source Code | Common Instructions | Meaning When Reading |
|---|---|---|
| Assign or copy a value | `mov` | Transfer data between registers, constants, and memory |
| Add or subtract | `add`, `sub`, `inc`, `dec` | Arithmetic computation; some instructions also update flags |
| Compare | `cmp` | Update flags as if subtracting without keeping the difference |
| Test bits or zero | `test` | Update flags per bitwise AND without saving the result |
| Unconditional jump | `jmp` | Transfer execution flow to a target address or label |
| Conditional jump | `je`, `jne`, `jl`, `jle`, `jg`, `jge` | Transfer flow depending on status flags |
| Function call and return | `call`, `ret` | Transfer to another function and return after the call site |

For example, `if (x == 0)` is often implemented with `cmp` or `test`, followed by a branch such as `je` or `jne`. Loops commonly have a label marking the start or end of the loop, a condition-check instruction, and a jump back. When reading a loop, look for both the exit branch and the backward branch; looking at a single `jmp` instruction in isolation is rarely enough to understand the structure.

Conditional jump suffixes must be read correctly according to comparison signedness. `jl` and `jle` are for signed number comparison; `jb` and `jbe` are generally for unsigned comparison. These two groups cannot be swapped arbitrarily because the same bit pattern can represent a negative number when signed yet a large positive value when unsigned.

## 6. Recognizing Memory Accesses

Consider a function reading an element from an integer array:

```c
int get_element(const int *items, int index) {
    return items[index];
}
```

On x86-64 under the System V ABI, an illustrative assembly form is:

```asm
get_element:
    movsxd rsi, esi
    mov eax, DWORD PTR [rdi + rsi*4]
    ret
```

`rdi` holds the starting address of the array and `esi` holds the 32-bit integer index. `movsxd` sign-extends the index to 64 bits for use in address calculation. The operand `[rdi + rsi*4]` expresses the element address: the array's base address plus the index multiplied by 4, because each `int` element in this example is 4 bytes. `DWORD PTR` indicates the CPU reads 4 bytes from that address; the result is placed in `eax` and returned.

When seeing an operand of the form `[base + index*scale + displacement]`, you can break it into four parts: base address (`base`), index (`index`), scale factor (`scale`, typically 1, 2, 4, or 8 on x86), and fixed offset (`displacement`). This notation helps recognize array accesses, struct fields, and local variables on the stack. Remember that computing an address does not by itself prove data was read; check whether the instruction is `lea` or a load/store instruction like `mov`.

## 7. Registers, the Stack, and Function Calls

Registers hold values the CPU currently needs to process. The compiler can place parameters, intermediate results, loop counters, or addresses into registers. When registers run short or when the calling convention requires it, some values may be saved temporarily on the stack.

On x86-64, `rsp` normally points to the top of the stack. `push` and `pop` modify the stack; `call` saves the return address and jumps to the called function; `ret` pops the return address to resume execution. Some functions build a stack frame by adjusting `rsp` or saving `rbp`, yet optimizing compilers can omit a separate frame pointer. Therefore, not every function exhibits the `push rbp; mov rbp, rsp` prologue pattern.

The calling convention determines how parameters are passed, results are received, and registers are preserved. The examples above use the System V ABI: the first integer or pointer parameters typically pass through `rdi`, `rsi`, `rdx`, `rcx`, `r8`, `r9`; integer return values typically sit in `eax` or `rax`. Windows x64 uses a different set of initial parameter registers (`rcx`, `rdx`, `r8`, `r9`). Thus, before concluding which parameter a register represents, you must know the program's architecture and ABI.

## 8. Why Does Assembly Not Match Source Code Line for Line?

You should not expect each line of C to correspond to exactly one line of assembly. A compiler can:

- Keep variables in registers and completely eliminate variable names at the machine-code level.
- Combine multiple expressions into one instruction, or split one expression into multiple instructions.
- Eliminate computations that do not affect the result, propagate constants directly, or replace operations with equivalent forms.
- Replace conditional constructs with different branches, conditional-select instructions, or different basic-block layouts.
- Unroll loops, reorder instructions, or use vector instructions when optimization is enabled.

Consequently, the same source code can yield different assembly depending on CPU architecture, compiler, compiler version, optimization flags, ABI, and linking context. When comparing, focus on behavior and data flow rather than expecting assembly text to match an example verbatim.

## 9. Generating and Inspecting Assembly and Machine Code

If you have GCC and binutils on an x86 environment, you can try the following workflow with `example.c`:

```bash
# Emit Intel-syntax assembly without producing an executable
gcc -S -O0 -masm=intel example.c -o example.s

# Produce an object file with debug information
gcc -g -O0 -c example.c -o example.o

# Disassemble instructions in the object file
objdump -d -Mintel example.o

# Attempt to interleave source code with assembly when debug info is present
objdump -d -S -Mintel example.o
```

`-S` tells GCC to stop at the assembly-generation step; `-c` produces an object file without linking into a complete executable; `-g` adds debugging information; `objdump -d` disassembles code sections; `-Mintel` selects Intel syntax for displaying operands. You can change `-O0` to `-O2` to observe differences caused by optimization. Actual output depends on tool versions and target environment.

A disassembler must know the right architecture and decoding mode. If the wrong architecture is chosen or decoding starts at the wrong offset, bytes can be decoded into nonsensical instructions. Moreover, object files can contain data sections, unlinked symbols, or addresses requiring linker/loader relocation; not every byte in a file is an instruction the CPU will execute.

## 10. Procedure for Reading a Disassembly Snippet

When encountering an unfamiliar assembly or disassembly snippet, read it in the following sequence:

1. **Identify the environment:** CPU architecture, 32/64-bit mode, Intel vs. AT&T syntax, ABI, and the tool that generated the output.
2. **Locate function boundaries:** identify labels or symbols, entry points, `call` instructions, and `ret` instructions.
3. **Identify data:** determine which registers likely hold parameters, where the return value goes, and which registers serve as addresses or counters.
4. **Trace each instruction:** note which registers are read, which registers/memory are written, and which status flags may change.
5. **Follow control flow:** trace conditional branches, unconditional branches, and target labels to reconstruct `if`, `else`, or loops.
6. **Check memory operands:** analyze bracketed operands, data sizes, and address calculations.
7. **Verify results:** use source code, debug info, or test runs with small inputs to verify whether your interpretation matches program behavior.

A short trace table often helps avoid confusion:

| Location | Instruction | Values Before Instruction | Effect After Instruction |
|---|---|---|---|
| 0000 | `mov eax, edi` | `edi = a` | `eax = a` |
| 0002 | `add eax, esi` | `eax = a`, `esi = b` | `eax = a + b` |
| 0004 | `test eax, eax` | `eax = a + b` | Updates flags to check sum |
| 0006 | `jle 0009` | Flags from `test` | Jumps to 0009 if sum is non-positive |

## 11. Common Misconceptions

- **Assuming C variable names still exist in machine code:** variable names usually remain only in debug info; machine code operates on registers and addresses.
- **Assuming `mov` is always a variable assignment:** `mov` merely transfers data between operands; program-level meaning depends on what the data represents.
- **Assuming `cmp` stores the subtraction result:** `cmp` updates status flags for subsequent jump instructions to check, without writing the difference to an operand.
- **Confusing signed and unsigned comparisons:** `jl`/`jle` differ from `jb`/`jbe`; data type and value interpretation must be considered.
- **Assuming `lea` reads memory:** `lea` computes an effective address without loading contents from that address.
- **Assuming displayed bytes are a single integer:** they are encodings of instructions whose boundaries and lengths depend on the architecture. On x86, instructions have variable length.
- **Assuming disassembly exactly restores source code:** much high-level information is lost and optimizations can alter structure.

## 12. Self-Check Reading Exercise

Given the following snippet:

```asm
mov eax, edi
cmp eax, 10
jle .Lsmall
mov eax, 10
.Lsmall:
ret
```

Answer for yourself:

1. After `mov eax, edi`, what value is copied and where does it reside?
2. Does `cmp eax, 10` write `eax - 10` into `eax`?
3. When the `jle` condition is true, does the CPU execute `mov eax, 10` or skip it?
4. For inputs 7 and 15, what values does the function return?

**Hint:** `cmp` only updates flags; `jle` jumps when the compared value is less than or equal under signed comparison. For input 7, the branch to `.Lsmall` is taken and 7 is preserved. For input 15, the CPU executes `mov eax, 10`, so the return value is 10.

Once you can read registers, memory operands, flags, and branches, you can explain where a simple machine-code snippet gets its data, how it transforms that data, and how it decides the next execution step. This is the foundation for connecting CPU operation with source code, compilers, and the remaining layers of computer systems.
