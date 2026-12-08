# Branching, Loops, and Mapping Control Flow to Machine Instructions

A program does not simply compute straight through from the first instruction to the last. It often must choose between multiple actions, repeat a task until a condition changes, skip an iteration, or exit a loop early. In high-level languages, we write familiar constructs such as `if`, `else`, `while`, `for`, `do-while`, `break`, `continue`, and `switch`. A CPU does not directly execute those keywords; the compiler translates them into machine instructions such as comparisons, bit tests, counter updates, conditional branches, and unconditional branches.

Understanding this mapping helps us read assembly, explain why a branch can stall a pipeline, recognize how loops can be optimized, and understand the limits of branch prediction. This lesson uses C and Intel-style x86-64 assembly as examples, while emphasizing that instruction names, registers, flags, and calling conventions depend on the instruction set architecture (ISA), compiler, and ABI.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of the program counter/instruction pointer in controlling execution flow.
2. Distinguish conditional branches, unconditional branches, call, and return.
3. Describe how comparisons update flags and how conditional jump instructions use those flags.
4. Map `if`/`else`, nested `if`, and conditional operators down to machine branches.
5. Map `while`, `for`, `do-while`, `break`, and `continue` into labels, tests, and jump instructions.
6. Explain short-circuit evaluation of logical AND/OR operators.
7. Describe how `switch` can be implemented via comparison chains, decision trees, or jump tables.
8. Recognize loop optimizations such as strength reduction, loop-invariant code motion, unrolling, and vectorization.
9. Explain branch prediction, misprediction, and their impact on the pipeline.
10. Use GCC, `objdump`, and compiler flags to observe the mapping from C to assembly.

## 1. Control Flow and the Program Counter

### 1.1. How does the CPU know the next instruction?

The CPU needs to know the address of the next instruction to fetch and execute. On many architectures, this state is kept in an architectural register called the **program counter (PC)** or **instruction pointer (IP)**. The exact name depends on the ISA; on x86-64 it is commonly called RIP.

In the sequential case, the CPU moves to the following instruction according to architectural rules. With a jump instruction, however, the PC value is updated to the target address instead of continuing to the usual next position.

~~~text
Sequential flow:

PC ──> Instruction 1 ──> Instruction 2 ──> Instruction 3 ──> Instruction 4

Branched flow:

                  ┌── condition true ──> Label A
PC ──> check ─────┤
                  └── condition false ─> Label B
~~~

A program can be viewed as a control-flow graph (CFG). Each basic block is an instruction sequence with one entry point and whose exit flow is determined at the end of the block. The edges of the CFG represent possible transitions from one block to another.

### 1.2. Basic blocks and the control-flow graph

C example:

~~~c
if (x > 0) {
    y = x + 1;
} else {
    y = x - 1;
}
z = y * 2;
~~~

Can be divided into blocks:

- Entry: check condition `x > 0`.
- Then: compute `y = x + 1`.
- Else: compute `y = x - 1`.
- Merge: continue computing `z = y * 2`.

~~~mermaid
flowchart TD
    A["Entry: check x > 0"] --> B{"x > 0?"}
    B -->|True| C["Then: y = x + 1"]
    B -->|False| D["Else: y = x - 1"]
    C --> E["Merge: z = y * 2"]
    D --> E
    E --> F["Exit"]
~~~

The CFG is an important tool in compilers. It supports path analysis, reachability checks, branch optimization, dead-code elimination, and instruction scheduling.

### 1.3. Labels in assembly

Assembly commonly uses labels to name target addresses:

~~~asm
    cmp eax, 0
    jle .Lelse
    ; then branch
    mov ebx, 1
    jmp .Lend
.Lelse:
    ; else branch
    mov ebx, 2
.Lend:
    ; continue
~~~

Labels like `.Lelse` and `.Lend` are names used by the assembler/compiler to represent locations. After assembly and linking, labels are resolved to appropriate addresses or offsets.

## 2. Comparisons, Flags, and Conditional Jumps

### 2.1. Comparisons usually do not store a Boolean result in a register

In C, the expression `x < y` has a logical true or false value. In x86 assembly, the CMP instruction usually performs an internal subtraction to update status flags, without storing the subtraction result in the destination operand.

Example:

~~~asm
cmp eax, ebx
jl  .Lless
~~~

CMP updates the flags in RFLAGS based on comparing `eax` with `ebx`. JL checks the flags to jump if `eax` is less than `ebx` under signed integer interpretation.

Some important flags on x86:

- **ZF (Zero Flag):** set when the operation result equals 0.
- **CF (Carry Flag):** reflects carry/borrow according to unsigned arithmetic rules.
- **SF (Sign Flag):** reflects the sign bit of the result.
- **OF (Overflow Flag):** reflects signed overflow according to architectural rules.
- **PF (Parity Flag):** reflects parity of the low byte in certain operations.

Not every instruction updates all flags. You must check the ISA description of the specific instruction.

### 2.2. Signed and unsigned differ

This is a crucial point when reading jump instructions. The same bit pattern can be interpreted as a signed or unsigned integer. Less-than/greater-than conditions therefore require using the appropriate instruction group.

| Meaning | Signed Comparison | Unsigned Comparison |
| --- | --- | --- |
| Less than | JL | JB |
| Less than or equal | JLE | JBE |
| Greater than | JG | JA |
| Greater than or equal | JGE | JAE |
| Equal | JE / JZ | JE / JZ |
| Not equal | JNE / JNZ | JNE / JNZ |

Example with value `0xFFFFFFFF` in a 32-bit register:

- Signed interpretation: -1.
- Unsigned interpretation: 4,294,967,295.

Thus, the condition "value less than 1" yields different results depending on data type and comparison instruction. The compiler must select the branch matching C semantics.

### 2.3. Common conditional jump instructions

Some common x86 instructions:

| Instruction | Jump Condition |
| --- | --- |
| JE / JZ | Equal / zero result |
| JNE / JNZ | Not equal / non-zero result |
| JL / JNGE | Signed less than |
| JLE / JNG | Signed less than or equal |
| JG / JNLE | Signed greater than |
| JGE / JNL | Signed greater than or equal |
| JB / JC | Unsigned less than / carry |
| JBE | Unsigned less than or equal |
| JA | Unsigned greater than |
| JAE | Unsigned greater than or equal |
| JO / JNO | Overflow / no overflow |
| JS / JNS | Sign / no sign |

The names and semantics in the table are for x86. ARM64, RISC-V, and other ISAs represent conditions differently; for instance, RISC-V typically combines comparison with branch instructions like BEQ, BNE, BLT, and BGE instead of using a single x86-style general flags register.

### 2.4. Comparing with TEST

The TEST instruction on x86 performs a bitwise AND to update flags without writing the result. It is commonly used to check whether a value is zero or whether a bitmask is set.

~~~asm
test eax, eax
jz   .Lzero
~~~

If `eax` equals 0, ANDing `eax` with itself produces zero and ZF is set. If `eax` is non-zero, ZF is cleared.

Testing a single bit:

~~~asm
test eax, 4
jnz  .Lbit_set
~~~

If the bit corresponding to mask 4 is set, the AND result is non-zero and the branch is taken.

## 3. Unconditional Branching and Call/Return

### 3.1. JMP

JMP transfers PC to the target address without checking a condition:

~~~asm
jmp .Lnext
~~~

It is commonly used to:

- Skip an `else` branch after the `then` branch has run.
- Jump back to the top of a loop.
- Jump to a common exit/merge point.
- Implement `break` or `continue`.
- Transfer to another block in the CFG.

### 3.2. CALL and RET

CALL transfers control to a function and saves the information needed to return. On x86, the call instruction typically pushes the address of the next instruction onto the stack and then jumps to the function. RET pops the return address to resume the caller.

~~~asm
call calculate
; resume here after calculate returns
~~~

A function call is unlike an ordinary `if` branch: it establishes a call/return relationship and typically involves argument-passing conventions, register saving, stack frames, and the ABI.

The compiler may inline a function, perform tail-call optimization, or transform the call structure; therefore, not every function call in C still leaves a CALL instruction in the final assembly.

## 4. Mapping if and if-else

### 4.1. Simple if

C code:

~~~c
if (x == 0) {
    result = 10;
}
use(result);
~~~

An illustrative x86-64 assembly mapping:

~~~asm
    test edi, edi
    jne  .Lafter_if
    mov  DWORD PTR [rbp-4], 10
.Lafter_if:
    ; call use or continue
~~~

If `x` is non-zero, JNE jumps past the body. If `x` equals 0, the CPU executes the assignment and continues.

The compiler may use another approach, such as a conditional move or optimizing the entire computation, if the result is equivalent.

### 4.2. If-else

C code:

~~~c
if (x >= 0) {
    y = x + 1;
} else {
    y = x - 1;
}
~~~

Illustrative assembly:

~~~asm
    test edi, edi
    js   .Lnegative
    lea  eax, [rdi+1]
    jmp  .Ldone
.Lnegative:
    lea  eax, [rdi-1]
.Ldone:
~~~

Explanation:

1. TEST updates flags according to `x`.
2. JS jumps to the negative branch if SF is set.
3. If `x` is non-negative, compute `x + 1`.
4. JMP skips the negative branch.
5. Label `.Ldone` is the merge point of the two control paths.

This is a conceptual example. The compiler may choose CMP/JGE, use different registers, invert branch order, or use branchless instructions.

### 4.3. Nested if

C code:

~~~c
if (account_ok) {
    if (balance >= amount) {
        transfer();
    } else {
        report_insufficient();
    }
} else {
    report_invalid_account();
}
~~~

Conditions are checked in order. If `account_ok` is false, the program can completely skip checking `balance`. Only if true does it check the second condition.

~~~mermaid
flowchart TD
    A["Check account_ok"] --> B{"Valid?"}
    B -->|No| C["report_invalid_account"]
    B -->|Yes| D["Check balance >= amount"]
    D --> E{"Sufficient funds?"}
    E -->|Yes| F["transfer"]
    E -->|No| G["report_insufficient"]
    C --> H["Continue"]
    F --> H
    G --> H
~~~

The compiler may generate chained branches or restructure them to reduce branch count. The choice depends on branch probabilities, code size, predictability, and other optimizations.

### 4.4. Conditional moves and branchless code

A value-selection expression:

~~~c
max_value = (a > b) ? a : b;
~~~

Can be implemented with a branch:

~~~asm
    cmp eax, ebx
    jge .La
    mov eax, ebx
.La:
~~~

Or with a conditional move instruction such as CMOVG/CMOVL on x86 when conditions permit. Conditional moves avoid altering control flow, yet still introduce data dependencies and are not always faster than well-predicted branches.

The compiler decides based on the target CPU and optimizations. You should not hand-write assembly solely to eliminate every branch; a predictable branch can be cheaper than a sequence of data-selection instructions.

## 5. Short-Circuit Evaluation of AND and OR

### 5.1. Logical AND

In C, the expression `a && b` evaluates `b` only if `a` is non-zero. If `a` is 0, the result is already guaranteed false so `b` does not run.

~~~c
if (ptr != NULL && ptr->value > 0) {
    process(ptr);
}
~~~

The condition `ptr != NULL` is checked first. If false, dereferencing `ptr->value` is not performed.

Control flow can be:

~~~text
Check ptr != NULL
       │
   ┌───┴────┐
   │        │
 False     True
   │        │
   ▼        ▼
 Skip     Read ptr->value
  b         │
            ▼
       Check > 0
~~~

Compilers normally implement this using branches to preserve not evaluating the second operand when the first operand already determines the result.

### 5.2. Logical OR

For `a || b`, if `a` is non-zero, the result is already true and `b` is not evaluated. Only when `a` equals 0 is `b` evaluated.

~~~c
if (cache_hit() || fetch_from_disk()) {
    use_data();
}
~~~

If `cache_hit` returns true, `fetch_from_disk` is not called. This is not merely a performance optimization; it is language semantics because functions can have side effects.

### 5.3. Short-circuit vs. bitwise operations

You must distinguish:

- `&&` and `||`: logical operators with short-circuiting, producing 0 or 1 in C.
- `&` and `|`: bitwise operators that evaluate both operands and operate bit by bit.

Replacing `&&` with `&` can cause the program to dereference a null pointer or invoke an unwanted function. Never substitute one just to get "fewer branches" without proving equivalence.

## 6. Mapping while Loops

### 6.1. while checks the condition beforehand

C code:

~~~c
int i = 0;
while (i < n) {
    sum += a[i];
    i++;
}
~~~

Control flow:

~~~mermaid
flowchart TD
    A["Initialize i = 0"] --> B{"i < n?"}
    B -->|True| C["sum += a[i]"]
    C --> D["i++"]
    D --> B
    B -->|False| E["Exit loop"]
~~~

A conceptual assembly implementation:

~~~asm
    xor  ecx, ecx
.Lwhile_test:
    cmp  ecx, esi
    jge  .Lwhile_end
    ; read a[i], add to sum
    inc  ecx
    jmp  .Lwhile_test
.Lwhile_end:
~~~

The condition is checked before each iteration. If `n <= 0` in this signed integer example, the loop body does not execute.

### 6.2. A loop may execute zero times

Unlike `do-while`, `while` can skip executing the loop body if the initial condition is false. This is important when mapping to assembly: the first branch may jump straight to the end label.

### 6.3. Loop back-edge

A control edge from the end of a loop body returning to the condition check or loop header is called a back-edge. Compilers and CPUs pay special attention to back-edges because loops typically execute many times, and branch predictors can learn repeated branch patterns.

## 7. Mapping for Loops

### 7.1. Structure of for

In C:

~~~c
for (init; condition; update) {
    body;
}
~~~

Logical order:

1. `init` runs once before the loop.
2. `condition` is checked before each iteration.
3. If `condition` is true, `body` runs.
4. `update` runs after `body`.
5. Return to `condition`.

Example:

~~~c
for (int i = 0; i < 5; ++i) {
    print_value(i);
}
~~~

Equivalent in control flow to:

~~~c
int i = 0;
while (i < 5) {
    print_value(i);
    ++i;
}
~~~

This equivalence assumes `init`, `condition`, and `update` preserve their evaluation order; with expressions having side effects, semantics must be preserved.

### 7.2. Assembly mapping

~~~asm
    mov  ecx, 0
.Lfor_test:
    cmp  ecx, 5
    jge  .Lfor_end
    ; body: print_value(i)
    inc  ecx
    jmp  .Lfor_test
.Lfor_end:
~~~

INC updates the counter. CMP tests the condition. JGE jumps to the end when `i >= 5` under signed comparison. In real code, the compiler may use different registers or eliminate the counter variable if storing it is unnecessary.

### 7.3. for with multiple expressions

C allows multiple expressions in `init` and `update`, separated by commas. The expressions are evaluated in the specified order. The compiler may split them into multiple instructions or optimize where valid.

A `for` loop does not have to be a counting loop; it can iterate until a condition changes, just like `while`.

## 8. do-while: Checking the Condition After the Body

### 8.1. Structure and control flow

C code:

~~~c
do {
    read_input();
    process_input();
} while (more_data());
~~~

The loop body runs at least once because the condition is checked only after the body.

~~~mermaid
flowchart TD
    A["Enter loop body"] --> B["read_input / process_input"]
    B --> C{"more_data()?"}
    C -->|Yes| A
    C -->|No| D["Exit"]
~~~

### 8.2. Conceptual assembly

~~~asm
.Ldo_body:
    ; loop body
    call read_input
    call process_input
    call more_data
    test eax, eax
    jne .Ldo_body
~~~

The difference from `while` is that there is no check branch before the body. Therefore, even if the condition might initially be false, the body executes once before being tested.

## 9. break and continue

### 9.1. break exits the loop

`break` transfers control to the point immediately after the innermost enclosing loop.

~~~c
for (int i = 0; i < n; ++i) {
    if (a[i] == target) {
        found = 1;
        break;
    }
    inspect(a[i]);
}
~~~

The compiler can implement `break` via an unconditional branch to the loop-exit label:

~~~asm
    ; check a[i] == target
    jne .Lnot_found
    mov found, 1
    jmp .Lloop_end
.Lnot_found:
    ; inspect(a[i])
    ; update and back-edge
.Lloop_end:
~~~

### 9.2. continue skips the rest of the current iteration

`continue` jumps to the start of the next iteration. The target location depends on the loop kind:

- For `while`: returns to checking `condition`.
- For `do-while`: goes to checking `condition` at the end.
- For `for`: goes to the `update` expression, then checks `condition`.

Example:

~~~c
for (int i = 0; i < n; ++i) {
    if (a[i] < 0) {
        continue;
    }
    sum += a[i];
}
~~~

`continue` in a `for` loop must not jump straight back to the condition header if doing so would skip `i++`. It must preserve executing the `update` expression before the next iteration.

### 9.3. break and continue in nested loops

`break` and `continue` affect only the innermost loop enclosing them, unless another mechanism such as `goto` or a control flag is used. In nested loops, `break` in the inner loop does not automatically exit the outer loop.

~~~c
for (int row = 0; row < rows; ++row) {
    for (int col = 0; col < cols; ++col) {
        if (grid[row][col] == target) {
            break;  /* exits only the col loop */
        }
    }
}
~~~

If exiting multiple levels is needed, a flag variable, extracting a helper function, or another control structure can keep the code clear.

## 10. switch and Multi-Way Branching

### 10.1. Comparison chain

C code:

~~~c
switch (command) {
case 1:
    start();
    break;
case 2:
    stop();
    break;
case 3:
    pause_job();
    break;
default:
    invalid_command();
}
~~~

With few cases or sparse values, the compiler may emit a chain of comparisons and jumps:

~~~asm
    cmp edi, 1
    je  .Lcase1
    cmp edi, 2
    je  .Lcase2
    cmp edi, 3
    je  .Lcase3
    jmp .Ldefault
~~~

### 10.2. Jump table

If case values are dense and lie within a small range, the compiler may build a **jump table**: a table containing addresses or offsets of target blocks. The program checks that the index lies within bounds and then uses the index to select the jump target.

~~~text
command
   │
   ▼
Check min <= command <= max
   │
   ├── out of range ──> default
   │
   ▼
index = command - min
   │
   ▼
jump_table[index]
   │
   ├──> case 0
   ├──> case 1
   ├──> case 2
   └──> case 3
~~~

A jump table can reduce the number of comparisons when there are many contiguous cases, at the cost of table storage and a bounds check. With sparse values or few cases, a branch chain or decision tree may be better.

### 10.3. Fall-through

In C, without `break` or another control transfer, execution flows directly from one case into the next. This is called fall-through.

~~~c
switch (mode) {
case 1:
case 2:
    handle_basic();
    break;
case 3:
    handle_advanced();
    break;
default:
    handle_default();
}
~~~

Here `case 1` and `case 2` share the same body. Fall-through can be used intentionally, yet easily causes bugs when `break` is forgotten. In modern C, an appropriate comment or compiler-supported attribute can indicate intentional fall-through; syntax depends on the standard/language.

### 10.4. switch is not always a jump table

The compiler selects an implementation strategy based on case count, value density, code size, profiles, and target architecture. Reading source code alone is not enough to conclude with certainty that the assembly will contain a jump table.

## 11. Short-Circuiting, Compound Conditions, and CFGs

### 11.1. AND conditions can create multiple blocks

Example:

~~~c
if (user != NULL && user->enabled && quota > 0) {
    serve_request(user);
}
~~~

The compiler may emit a sequence of checks:

1. If `user == NULL`, jump to the skip block.
2. If `user->enabled` is false, jump to the skip block.
3. If `quota <= 0`, jump to the skip block.
4. Only when all conditions are true, call `serve_request`.

This guarantees `user->enabled` is not accessed when `user` is null and preserves short-circuit semantics.

### 11.2. OR conditions

With:

~~~c
if (is_cached() || fetch_remote()) {
    use_result();
}
~~~

If `is_cached` returns true, `fetch_remote` is not called. The compiler can jump straight to the body. If false, it calls `fetch_remote` and checks its result.

### 11.3. SSA form and phi nodes

Compilers commonly lower code into an intermediate representation such as Static Single Assignment (SSA), where each variable is assigned once. When two branches assign different values and merge, the compiler uses a phi node to select the value based on the predecessor block.

Example:

~~~c
if (condition) {
    value = left;
} else {
    value = right;
}
use(value);
~~~

Conceptually in IR:

~~~text
then_block:
    goto merge

else_block:
    goto merge

merge:
    value_merged = phi(left from then_block,
                       right from else_block)
    call use(value_merged)
~~~

A phi node is an IR construct, not a required CPU instruction. When generating machine code, the compiler may use registers, moves, conditional moves, or branches to implement value selection.

## 12. Loop Optimizations

### 12.1. Loop-invariant code motion

If an expression does not change across iterations, the compiler can hoist the computation outside the loop.

~~~c
for (int i = 0; i < n; ++i) {
    out[i] = in[i] * (width * scale);
}
~~~

If `width` and `scale` do not change inside the loop, `width * scale` can be computed once before the loop:

~~~c
int factor = width * scale;
for (int i = 0; i < n; ++i) {
    out[i] = in[i] * factor;
}
~~~

This transformation is valid only if it does not alter semantics, including side effects, language overflow rules, `volatile`, and other observable rules.

### 12.2. Strength reduction

Strength reduction replaces a relatively expensive operation with a simpler one when possible. For example, replacing the address calculation `i * 4` on each iteration with advancing a pointer by 4 bytes.

~~~c
for (int i = 0; i < n; ++i) {
    sum += a[i];
}
~~~

The compiler may use a scaled addressing mode or maintain an incrementing pointer. Do not assume multiplication is always slow; modern CPUs have fast multipliers and the compiler chooses per target.

### 12.3. Loop unrolling

Loop unrolling expands the loop body to execute multiple iterations per pass:

~~~c
for (int i = 0; i < n; i += 4) {
    sum += a[i];
    sum += a[i + 1];
    sum += a[i + 2];
    sum += a[i + 3];
}
~~~

Benefits can include reduced branch-check overhead and greater ILP/vectorization opportunities. Costs can include increased code size, register pressure, and more complex remainder handling.

### 12.4. Vectorization and reductions

A loop with independent iterations per element can be vectorized. A summation loop with a reduction must combine partial sums across lanes or accumulators.

~~~c
long sum = 0;
for (int i = 0; i < n; ++i) {
    sum += values[i];
}
~~~

The compiler may use multiple accumulators or vector instructions followed by a horizontal reduction. For floating-point numbers, changing summation order can change results because floating-point addition is not strictly associative. The compiler must obey enabled floating-point flags and rules.

### 12.5. Loop interchange and locality

For nested loops over a two-dimensional array, traversal order affects locality. In C, 2D arrays are row-major, so elements in the same row are contiguous.

~~~c
for (int row = 0; row < rows; ++row) {
    for (int col = 0; col < cols; ++col) {
        sum += matrix[row][col];
    }
}
~~~

Traversing by row generally exploits spatial locality better than traversing by column on a row-major layout. Loop interchange swaps loop nesting order to improve cache behavior if doing so preserves semantics and dependencies.

## 13. Branch Prediction and Branch Cost

### 13.1. Why must the CPU predict?

In a deep pipeline, the CPU wants to continue fetching and decoding instructions before knowing for sure whether a branch is taken. The branch predictor predicts the direction to keep the pipeline busy.

If the prediction is right, the CPU continues with the speculative work. If wrong, instructions along the wrong path are discarded and the CPU must fetch the correct path. This incurs a branch misprediction penalty.

### 13.2. Predictable vs. hard-to-predict branches

Example of a branch in a loop:

~~~c
for (int i = 0; i < n; ++i) {
    if (i < n - 1) {
        process(a[i]);
    }
}
~~~

The condition is almost always true and turns false only on the final iteration, forming an easily predictable pattern.

Conversely:

~~~c
if (random_data[i] & 1) {
    sum_a += values[i];
} else {
    sum_b += values[i];
}
~~~

If the bits are nearly random, branch direction is much harder to predict. Still, the compiler may convert certain forms into branchless operations or vector masks; results depend on workload and target.

### 13.3. Branchless is not always better

Bitmask operations or conditional moves can avoid branches. However, branchless code may perform more operations, create longer dependency chains, or increase register pressure. A well-predicted branch can be faster.

Benchmark on representative data and inspect performance counters for branch instructions, branch misses, and cycles if the platform supports them.

### 13.4. Branch hints and profile-guided optimization

Some compilers support builtins or attributes to hint likely branches, though wrong hints can hurt code efficiency. Profile-guided optimization (PGO) uses actual runtime data so the compiler can optimize hot paths, block layout, and inline/vectorization decisions.

PGO requires profiles representative of production workloads; if training data differs markedly from real data, optimization results may suffer.

## 14. Observing What Instructions the Compiler Generates

### 14.1. Combined C example

Save as `control_flow.c`:

~~~c
#include <stddef.h>

int classify_and_sum(const int *values, size_t n, int limit) {
    int sum = 0;

    for (size_t i = 0; i < n; ++i) {
        int value = values[i];

        if (value < 0) {
            continue;
        }

        if (value > limit) {
            break;
        }

        sum += value;
    }

    return sum;
}
~~~

This function includes:

- A `for` loop with condition `i < n`.
- `continue` to skip negative numbers and move to incrementing `i`.
- `break` to exit when a value exceeds `limit`.
- `if` branches to select control paths.
- Cumulative addition.

### 14.2. Generating assembly and inspecting disassembly

With GCC on x86-64:

~~~sh
gcc -O0 -S -masm=intel control_flow.c -o control_flow_O0.s
gcc -O2 -S -masm=intel control_flow.c -o control_flow_O2.s

gcc -O2 -c control_flow.c -o control_flow.o
objdump -drwC -Mintel control_flow.o
~~~

- `-O0` minimizes optimization so structure remains closer to source.
- `-O2` enables common optimizations.
- `-S` stops at assembly output.
- `-masm=intel` selects Intel syntax for GCC on x86.
- `objdump -d/-r` displays instructions and relocation info.

`-O0` assembly typically has many stack loads/stores and explicit branches. `-O2` may keep values in registers, reorder checks, merge branches, or replace the loop with another structure.

### 14.3. Viewing optimization reports

GCC can emit vectorization or optimization reports via flags:

~~~sh
gcc -O2 -fopt-info-optimized -c control_flow.c
gcc -O2 -fdump-tree-cfg -c control_flow.c
~~~

Depending on GCC version, dump filenames and report details may vary. Clang also provides optimization remark options to inspect the loop vectorizer or transformations.

Do not rely on a fixed assembly snippet in study materials because compiler version, flags, architecture, and ABI change the output. The goal is to recognize instruction patterns and understand semantics.

## 15. Differences Across ISAs

### 15.1. x86-64

x86 has instruction groups:

- CMP/TEST to update flags.
- Jcc for conditional jumps.
- JMP for unconditional jumps.
- CALL/RET for calls and returns.
- CMOVcc for conditional value selection.

Example:

~~~asm
cmp eax, ebx
jl  .Lless
~~~

### 15.2. ARM64/AArch64

AArch64 has comparison and conditional branch instructions such as CMP (an alias of SUBS discarding the result), B.cond, CBZ/CBNZ, and TBZ/TBNZ.

Illustrative example:

~~~asm
cmp w0, #0
b.lt .Lnegative
~~~

CBZ can branch if a register equals zero; TBZ tests a specific bit. AArch64 uses condition flags for some branches, while adding branch forms that test registers or bits directly.

### 15.3. RISC-V

RISC-V does not use a general condition-flags register like x86. Branch instructions usually compare two registers directly:

~~~asm
beq  a0, zero, .Lzero
blt  a0, a1, .Lless
bge  a0, a1, .Ldone
~~~

This illustrates why high-level concepts like `if` remain the same while machine instruction sequences depend on the ISA.

## 16. Common Mistakes When Reading Assembly

| Misconception | Accurate Understanding |
| --- | --- |
| CMP stores the subtraction result in the destination register | CMP updates flags; it does not write the result to an operand |
| JL and JB are the same | JL is for signed comparison; JB is for unsigned comparison |
| Every `if` always creates one conditional jump | The compiler may use multiple branches, conditional moves, masks, or eliminate branches |
| Every `for` loop has a fixed JMP instruction | The compiler can transform, unroll, vectorize, or eliminate loops |
| `continue` always jumps to the condition | For `for`, `continue` must go through the update part before re-checking |
| `switch` always uses a jump table | It can use a comparison chain, decision tree, or jump table |
| Branchless is always faster | Performance depends on predictor, dependencies, and instruction count |
| One C statement corresponds to one machine instruction | The compiler may emit many instructions or optimize it away completely |
| Interrupt and branch are the same thing | An interrupt is an asynchronous event; a branch is a control-flow instruction |
| One compiler's assembly is the rule of the ISA | Assembly is compiler output; the ISA defines instruction semantics |

## 17. Self-Check Exercises

### Exercise 1: Flags after CMP

In x86, `CMP eax, ebx` is followed by `JL`. Under what condition is the branch taken?

**Hint:** JL jumps when `eax` is less than `ebx` under signed integer interpretation, based on the relationship between SF and OF.

### Exercise 2: Signed and unsigned

A 32-bit register holds `0xFFFFFFFF`. How is this value interpreted under signed and unsigned comparisons?

**Hint:** Signed is -1; unsigned is 4,294,967,295. Therefore JL and JB can yield different outcomes.

### Exercise 3: Short-circuiting

For `ptr != NULL && ptr->value > 0`, why must the compiler preserve the appropriate check order?

**Hint:** If `ptr` is null, the right-hand operand must not be evaluated. Reordering could dereference an invalid pointer.

### Exercise 4: while and do-while

If the initial condition is false, how many times do `while` and `do-while` execute their body?

**Hint:** `while` executes 0 times; `do-while` executes at least 1 time before checking the condition.

### Exercise 5: continue in for

In `for (i = 0; i < n; ++i)`, where does `continue` jump?

**Hint:** To the update part `++i`, then back to checking `i < n`.

### Exercise 6: break in nested loops

A `break` sits inside an inner `for` loop. How many loops does it exit?

**Hint:** It exits only the innermost enclosing loop; the outer loop continues if control remains inside it.

### Exercise 7: switch and jump table

A `switch` has 100 consecutive cases from 0 to 99. Why might the compiler choose a jump table?

**Hint:** Dense, contiguous values allow mapping the index directly to target addresses, requiring a bounds check and accepting table storage cost.

### Exercise 8: Branch prediction

A loop runs 10,000 times and the condition is false only on the final iteration. Why does the predictor generally handle this better than a branch with random data?

**Hint:** A pattern that is almost always true and false once is repetitive and easy to learn; a random branch is harder to predict.

### Exercise 9: Reading assembly

An x86 snippet has CMP, JNE, a body, and a JMP back to the test label. Which high-level construct could produce this pattern?

**Hint:** A loop such as `while` or `for`, where CMP checks the condition, JNE selects the exit/continue path, and JMP creates the back-edge.

### Exercise 10: Loop optimization

A constant multiplication is performed on every iteration even though its operands never change. Which optimization can the compiler apply?

**Hint:** Loop-invariant code motion can hoist the computation out of the loop; strength reduction can also replace certain operations with simpler updates if equivalent.

## 18. Core Terminology

| Term | Meaning |
| --- | --- |
| **Program counter / instruction pointer** | State specifying the address of the next instruction |
| **Control-flow graph (CFG)** | Graph representing basic blocks and control transition paths |
| **Basic block** | Instruction sequence with a single entry point and defined exit flow |
| **CMP / TEST** | x86 instructions that update flags to support condition checks |
| **Condition flags** | Status flags such as ZF, CF, SF, OF |
| **Conditional jump** | Jump taken if flag/register conditions are met |
| **Unconditional jump** | Jump executed without checking a condition |
| **CALL / RET** | Call a function and return to the caller |
| **Short-circuit** | Stop evaluating logical operands once the result is determined |
| **Back-edge** | CFG edge jumping back to an earlier block, typically forming a loop |
| **Loop invariant** | Expression/value unchanged across loop iterations |
| **Loop unrolling** | Expanding a loop body to process multiple iterations per pass |
| **Strength reduction** | Replacing an operation with a simpler equivalent operation |
| **Jump table** | Table of addresses/offsets used to select a branch target |
| **Fall-through** | Execution continuing directly into the next `switch` case |
| **Branch predictor** | Hardware that predicts branch direction |
| **Misprediction** | Incorrect prediction forcing the CPU to discard speculative work |
| **Conditional move** | Selecting a value based on a condition without changing control flow |
| **SSA / phi node** | IR form where each variable is assigned once / node merging values from multiple predecessors |

Branching and loops are how programs express choice and repetition; at the machine level, they become updates to PC, flag or register checks, and jumps to other labels. The compiler may restructure code while preserving semantics, including evaluation order, short-circuiting, and the effects of `break`/`continue`. When reading assembly, trace **check points, jump conditions, target labels, and back-edges**; when optimizing, measure branch misses, locality, and instruction costs rather than assuming fewer branches or fewer assembly lines are always faster.
