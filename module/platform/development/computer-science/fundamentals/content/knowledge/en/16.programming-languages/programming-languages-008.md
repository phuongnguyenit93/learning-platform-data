# Compilation, Interpretation, AOT, JIT, and Hybrid Execution Models

> **Chapter:** Programming Languages  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate across operating systems, networks, databases, and real-world problems.

When we write a statement such as `total = price * quantity`, what must a computer actually do for multiplication to happen? Some languages compile into programs running directly on the CPU, others commonly run inside a **virtual machine**, and still others both **interpret** and **emit machine code while the program is running**. The differences affect far more than raw speed: they shape error detection, software distribution, startup latency, memory footprint, security, and hardware-specific optimization.

Two common slogans—"C is a compiled language, Python is an interpreted language"—provide rough intuition yet **easily mislead**. A Python program in standard CPython is **compiled to bytecode** and then executed by an interpreter loop; a Java program can be AOT-compiled into bytecode and then **interpreted or JIT-compiled** into machine code by the JVM. Even the same language can have multiple distinct implementations.

To understand execution accurately, separate three questions:

1. **What representation is the program in?** Source text, syntax tree, intermediate representation, bytecode, or machine code?
2. **What executes it?** Does the CPU execute machine instructions directly, or does another program read the representation step by step?
3. **If compiled to runnable code, when does compilation occur?** Ahead of deployment/execution (**AOT**) or while the program is running (**JIT**)?

This lesson progresses from core concepts to real-world pipelines and analyzes why modern systems combine multiple strategies rather than choosing just one.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **source code**, **AST**, **IR**, **bytecode**, **machine code**, **runtime**, and **virtual machine**.
2. Explain compilation and interpretation as **roles in an execution pipeline**, rather than rigid labels attached to a language.
3. Describe the basic **source → compile → object files → link → executable → load → execute** workflow and simplified variants.
4. Explain **Ahead-of-Time compilation (AOT)**, **Just-in-Time compilation (JIT)**, and how both relate to interpretation.
5. Trace how an **AST interpreter** and a **stack-based bytecode virtual machine** execute the same expression.
6. Describe **tiered execution**, hot-code detection, speculative optimization, **deoptimization**, and AOT/JIT hybrids.
7. Compare impacts on **startup latency**, **warm-up**, **throughput**, **tail latency**, **RAM**, **artifact size**, and portability.
8. Spot false claims like "JIT is always faster", "compilation prevents runtime errors", or "interpretation is automatically safe".
9. Design fair benchmarks and choose an execution pipeline fitting product goals.

## 2. Conceptual Map: Separating Languages from Execution Strategies

### 2.1. A Language Is a Specification; an Implementation Executes It

A **programming language** defines syntax and semantics: keywords, expressions, data types, control flow, and observable outcomes under specified conditions. An **implementation** is the software/system that realizes programs of that language on a concrete platform.

For instance:

- One implementation reads **source code** and executes syntax-tree nodes directly.
- Another compiles source code to **bytecode** and runs a VM over it.
- Another compiles source code to **machine code** ahead of execution.
- Another starts by interpreting, then **JIT-compiles** frequently called paths.

These strategies need not change **language semantics**. By design, valid implementations produce results conforming to language rules despite different internals. However, programs relying on **unspecified behavior**, runtime errors, or runtime-specific extensions can behave differently across implementations.

### 2.2. Compilation Means Transforming Representations

**Compilation** generally means **analyzing and translating one program representation into a target representation**, optionally with verification, optimization, and code generation. The target **does not have to be native machine code**.

Example translations:

| Input | Output | Can this count as compilation? |
| --- | --- | --- |
| C source | Object code for target CPU | Yes |
| Java source | Java Virtual Machine bytecode | Yes |
| Source code | IR for an optimizer | Yes, within a compiler pipeline |
| AST | Custom VM bytecode | Yes |
| Bytecode | Machine code emitted at runtime | Yes — a form of JIT |
| TypeScript | JavaScript | Often called transpilation, a source-to-source compilation |

Steps can be bundled into one tool or split across tools. Not every pipeline writes **public intermediate files** to disk; some keep IR and generated code purely in RAM.

### 2.3. Interpretation Means Executing by Reading a Representation

**Interpretation** is executing a program by having another **running program** read its representation and perform corresponding actions. The representation being read can be:

- Statements or expressions in source text.
- A parsed syntax tree (**AST**).
- A stream of virtual-machine **bytecode**.
- An IR designed for direct execution.

When an interpreter sees `ADD`, it pops two values from a stack and adds them using the **interpreter's own machine instructions**. The CPU does not directly understand arbitrary VM bytecode; the CPU executes the interpreter's native code, which implements bytecode semantics.

**Never define interpretation as "no compilation occurs".** A system can compile source code to bytecode and then interpret that bytecode: **both** occur.

### 2.4. AOT and JIT Answer "When?"

**AOT (Ahead-of-Time compilation):** compiling a program unit into a target representation **before the execution phase under consideration**—usually at build or release time. Many AOT examples emit native machine code, yet **AOT does not require native code output**.

**JIT (Just-in-Time compilation):** generating target code while the program **is starting or executing**, so newly emitted code runs within that same execution. JIT typically compiles bytecode/IR into machine code for the host CPU, though variations exist.

AOT and JIT labels depend on **time boundaries within a specific pipeline**. An app can AOT-compile at build time and JIT parts at runtime. A JIT-capable runtime often includes a **fallback interpreter**.

### 2.5. Matrix of Two Independent Questions

| Strategy | Transformed before run? | Transformed during run? | What executes the code? |
| --- | --- | --- | --- |
| AST interpreter | May parse to AST | Need not emit machine code for program | AST interpreter |
| AOT to native | Yes, to machine code | Optional / none | CPU runs machine code |
| AOT to bytecode, then interpret | Yes, to bytecode | Loads and runs without JIT | Bytecode interpreter |
| AOT to bytecode, then JIT | Yes, to bytecode | Compiles hot parts to native | CPU runs JIT code; may mix with interpreter |
| Interpret then JIT by hotness | Initial parse/compile | JITs after runtime observation | Interpreter and CPU running JIT code |
| AOT native plus runtime/JIT | Native code for parts | May JIT other parts | CPU runs both AOT and JIT code |

These are **possible architectures**, not mutually exclusive buckets. Calling something a "compiled language" usually reflects common toolchain practice, not an inherent rule forcing a single execution mode.

## 3. How Does a Program Travel from Source Code to Behavior?

### 3.1. Key Intermediate Representations

A typical compiler pipeline includes:

~~~mermaid
flowchart TD
    A["Source text"] --> B["Lexical analysis (lexing)"]
    B --> C["Syntactic analysis (parsing)"]
    C --> D["AST: syntax tree"]
    D --> E["Semantic analysis / types / name resolution"]
    E --> F["IR: intermediate representation"]
    F --> G["Optimization and lowering"]
    G --> H["Target code generation"]
    H --> I["Object code / bytecode / machine code"]
~~~

**Lexing** groups characters into tokens; **parsing** builds grammatical structure; **semantic analysis** resolves names, types, and language constraints; **IR (Intermediate Representation)** supports analysis and optimization cleanly; **code generation** produces the target form.

Not every implementation has six strictly separate steps or this exact order. A compiler might mix type checking into AST construction, use multiple IRs, or skip passes for simpler languages. The diagram **separates conceptual roles**, not a single mandatory workflow.

### 3.2. Source Code, AST, and IR Are Not the Same Thing

Source code:

~~~text
(2 + 3) * 4
~~~

An illustrative AST:

~~~text
Multiply
├── Add
│   ├── Integer(2)
│   └── Integer(3)
└── Integer(4)
~~~

The AST captures **syntactic structure**; parentheses may disappear as explicit nodes because parent–child edges already encode evaluation order. IR usually adds structure convenient for **control flow, data flow, optimization, and code generation**; bytecode can be an executable IR, yet **not every IR is bytecode**.

### 3.3. Bytecode Differs from Machine Code

**Machine code** is an instruction stream for a physical CPU ISA such as x86-64 or AArch64, governed by hardware rules. **Bytecode** is typically an instruction set defined by a software runtime, like `PUSH`, `ADD`, `CALL` on a virtual machine.

| Property | VM Bytecode | Native Machine Code |
| --- | --- | --- |
| Instruction set | Defined by VM design | Defined by CPU architecture |
| Execution | VM interprets or JIT/AOT compiles it | CPU executes it directly per target ISA |
| Portability | Runs wherever a compatible VM exists | Tied to target architecture, ABI, and OS |
| Abstraction level | May retain types, object ops, metadata | Lower-level machine instructions and calling conventions |
| Safety guarantees | Depends on verifier, VM, and runtime policy | Depends on language, compiler, OS, and hardware protection |

The name "bytecode" **does not mean every instruction is one byte long**. Many formats pair opcodes with variable-length operands or rich binary structures.

### 3.4. Runtime Libraries Do Not Vanish After Compilation

A native machine-code binary can still depend on **system libraries, runtime libraries, allocators, exception handlers, garbage collectors, or dynamic linkers**. An AOT-compiled native binary may still rely on managed memory and OS services.

Hence, never conclude:

> "Compiled to native" = "no runtime" = "no startup overhead or runtime errors".

A native executable must still be **loaded, memory-mapped, linked, and provisioned** by the OS before application code starts running.

## 4. A Minimal AST Interpreter

### 4.1. Defining a Scoped Expression Language

To see what interpretation does, we do not need all of Python. Restrict our teaching language to three expression kinds:

1. `Literal(n)`: an integer.
2. `Add(left, right)`: sum of two sub-expressions.
3. `Multiply(left, right)`: product of two sub-expressions.

Semantics:

\[
\begin{aligned}
\operatorname{eval}(\operatorname{Literal}(n))&=n,\\
\operatorname{eval}(\operatorname{Add}(a,b))
&=\operatorname{eval}(a)+\operatorname{eval}(b),\\
\operatorname{eval}(\operatorname{Multiply}(a,b))
&=\operatorname{eval}(a)\cdot\operatorname{eval}(b).
\end{aligned}
\]

This defines semantics **recursively over the syntax tree**. We can execute the AST directly without emitting separate machine instructions.

### 4.2. Implementing the AST Interpreter in Python

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Literal:
    value: int


@dataclass(frozen=True)
class Add:
    left: "Expr"
    right: "Expr"


@dataclass(frozen=True)
class Multiply:
    left: "Expr"
    right: "Expr"


Expr = Literal | Add | Multiply


def interpret_ast(node: Expr) -> int:
    if isinstance(node, Literal):
        return node.value
    if isinstance(node, Add):
        return interpret_ast(node.left) + interpret_ast(node.right)
    if isinstance(node, Multiply):
        return interpret_ast(node.left) * interpret_ast(node.right)
    raise TypeError("Unsupported AST node")


expression = Multiply(
    Add(Literal(2), Literal(3)),
    Literal(4),
)
assert interpret_ast(expression) == 20
assert interpret_ast(Literal(-7)) == -7
~~~

This Python program is an **interpreter for our tiny language**, not a Python compiler or JIT engine. It inspects each AST node and executes operations using Python runtime primitives.

Notably, there is no `eval(user_text)` here. If accepting user strings, use a **safe parser for the defined grammar** with depth and size limits. Never treat Python `eval` or `exec` as a "quick safe mini-language parser".

### 4.3. Tracing Interpretation

For \((2+3)\times4\):

~~~text
interpret_ast(Multiply(...))
  → interpret_ast(Add(...))
      → interpret_ast(Literal(2)) = 2
      → interpret_ast(Literal(3)) = 3
      → 2 + 3 = 5
  → interpret_ast(Literal(4)) = 4
  → 5 * 4 = 20
~~~

One **function call** for `Multiply` triggers recursive calls for children; visited nodes scale with expression size. Assuming constant-time integer arithmetic, runtime is **\(O(m)\)** for `m` AST nodes, and recursion stack depth is **\(O(h)\)** for tree height `h`. For huge bit-length integers, addition/multiplication cost scales with bit width beyond unit-cost models.

### 4.4. Why Not "Interpreters Are Slow Because They Don't Compile"?

This AST example skipped text parsing because we **constructed AST nodes directly**. Real engines may parse/compile upfront. Execution overhead depends on:

- Per-step dispatch branching on node kinds.
- Variable lookups, type checks, or object allocation.
- Pre-execution tree optimization or operation fusion.
- Whether an expression runs once or a million times.

Thus, a **simple AST interpreter** being slower on hot loops does not prove **every interpreter** is slower than every native program, or that **JIT** always wins.

## 5. Compiling to Bytecode and Interpreting on a Stack VM

### 5.1. Replacing the Syntax Tree with a Linear Instruction Stream

Instead of walking `Literal`, `Add`, and `Multiply` objects and branching on node types on every evaluation, we can **compile the AST upfront into an instruction list**:

~~~text
PUSH 2
PUSH 3
ADD
PUSH 4
MUL
~~~

The virtual machine uses a **stack**:

- `PUSH n`: pushes `n` onto the top of the stack.
- `ADD`: pops two top values, adds them, pushes the sum.
- `MUL`: pops two top values, multiplies them, pushes the product.

`ADD` in this mini language is **not a hardware CPU opcode**. It is an opcode we defined, given meaning by our **virtual machine** program.

### 5.2. Mini Compiler: AST to Bytecode

The code below builds on `Literal`, `Add`, `Multiply`, and `Expr` from section 4. For readability, "bytecode" is represented as a list of tuples rather than packed binary bytes.

~~~python
# Runs after AST definitions in section 4.
Instruction = tuple[str, int | None]


def compile_expression(node: Expr) -> list[Instruction]:
    program: list[Instruction] = []

    def emit(current: Expr) -> None:
        if isinstance(current, Literal):
            program.append(("PUSH", current.value))
        elif isinstance(current, Add):
            emit(current.left)
            emit(current.right)
            program.append(("ADD", None))
        elif isinstance(current, Multiply):
            emit(current.left)
            emit(current.right)
            program.append(("MUL", None))
        else:
            raise TypeError("Unsupported AST node")

    emit(node)
    return program


program = compile_expression(expression)
assert program == [
    ("PUSH", 2),
    ("PUSH", 3),
    ("ADD", None),
    ("PUSH", 4),
    ("MUL", None),
]
~~~

This is a **genuine compiler in the sense of translating representations**, even though it emits neither x86-64 nor AArch64. Its output is a VM program ready to be interpreted by another component.

### 5.3. Virtual Machine Executing Bytecode

~~~python
def run_stack_vm(program: list[Instruction]) -> int:
    stack: list[int] = []

    for opcode, argument in program:
        if opcode == "PUSH":
            if type(argument) is not int:
                raise ValueError("PUSH requires an integer argument")
            stack.append(argument)
        elif opcode in ("ADD", "MUL"):
            if len(stack) < 2:
                raise ValueError("Stack underflow")
            right = stack.pop()
            left = stack.pop()
            if opcode == "ADD":
                stack.append(left + right)
            else:
                stack.append(left * right)
        else:
            raise ValueError(f"Invalid opcode: {opcode}")

    if len(stack) != 1:
        raise ValueError("Program must leave exactly one result")
    return stack[0]


assert run_stack_vm(program) == 20
assert run_stack_vm(compile_expression(Literal(9))) == 9
~~~

This executor illustrates the **fetch → decode → execute** loop:

1. **Fetch:** read the next instruction from the list.
2. **Decode:** check whether opcode is `PUSH`, `ADD`, or `MUL`.
3. **Execute:** perform the stack operation.
4. Advance to the next instruction until program end.

Production VMs also include a **program counter**, conditional jumps, function calls, local variables, object operations, exception handling, and more. Those are omitted to keep focus on **compiling to instructions** vs. **interpreting instructions**.

### 5.4. Tracing the Stack Instruction by Instruction

| Executed instruction | Stack afterward (left → right, bottom to top) |
| --- | --- |
| Initial | `[]` |
| `PUSH 2` | `[2]` |
| `PUSH 3` | `[2, 3]` |
| `ADD` | `[5]` |
| `PUSH 4` | `[5, 4]` |
| `MUL` | `[20]` |

We can state a **correctness invariant**: after any valid compiled prefix, the stack holds **uncombined intermediate results** in postfix evaluation order; when the entire program finishes, the stack holds **exactly one value** equal to evaluating the original AST.

To prove generally, use structural induction on the AST: `Literal(n)` pushes one value `n`; compiling two subtrees sequentially and emitting `ADD` or `MUL` combines both results. Because each subtree leaves one value on top without disturbing elements beneath, the final value matches section 4's recursive semantics.

### 5.5. What Can Moving from an AST Interpreter to a Bytecode Interpreter Gain?

**Potential advantages:** parse and analyze tree structure **once** before running; sequential instruction layout is compact and cache-friendly; apply pre-execution optimizations such as **constant folding**; the interpreter loop can dispatch faster than deep recursive tree walks.

**Trade-offs:** upfront time and memory to emit bytecode; storing or loading bytecode; defining, validating, and maintaining an **instruction format**. An expression evaluated only once may see little benefit from pre-compilation.

Crucially: a bytecode interpreter **still performs interpretation**, yet the source program **has been compiled**. Both statements hold simultaneously.

### 5.6. Lesson on Abstraction Layers

~~~mermaid
flowchart LR
    A["Source expression"] --> B["AST"]
    B --> C["compile_expression"]
    C --> D["VM Bytecode"]
    D --> E["run_stack_vm: interpreter loop"]
    E --> F["CPU operations via runtime"]
~~~

Here, the **compiler** translates trees into instructions; the **interpreter** executes instructions; the **language** is defined by expression semantics. We could swap the interpreter for another implementation, or write a native machine-code generator from bytecode, while preserving **expected semantics** for valid expressions.

## 6. AOT: Compiling Before the Program Runs

### 6.1. Typical C Workflow

Consider a simple C program:

~~~c
/* File: sum_example.c */
#include <stdio.h>

static int sum_to_ten(void) {
    int result = 0;
    for (int i = 1; i <= 10; ++i) {
        result += i;
    }
    return result;
}

int main(void) {
    printf("%d\n", sum_to_ten());
    return 0;
}
~~~

In an environment with a C compiler supporting standard `cc`-style CLI flags, one can **illustrate**:

~~~sh
cc -O2 -c sum_example.c -o sum_example.o
cc sum_example.o -o sum_example
./sum_example
~~~

Expected output on a POSIX-style environment:

~~~text
55
~~~

These commands are **illustrative documentation**, not commands executed in this lesson. Compiler name, `-O2` flags, output names, and invocation differ on Windows or other toolchains.

### 6.2. Compile, Assemble, Link, Load, and Execute

A typical native AOT pipeline:

~~~mermaid
flowchart TD
    A["sum_example.c"] --> B["Compiler: analysis and optimization"]
    B --> C["IR / assembly depending on pipeline"]
    C --> D["Codegen backend / assembler if needed"]
    D --> E["Object file and relocation info"]
    E --> F["Linker: combines objects and libraries"]
    F --> G["Native executable / library"]
    G --> H["OS loader: loads, maps, dynamic links"]
    H --> I["CPU runs program's machine instructions"]
~~~

A compiler driver can **bundle** stages—e.g., `cc sum_example.c -o sum_example` invokes multiple tools transparently. Text assembly files need not be written to disk.

**Compiling:** translating individual translation units into object code or target form. **Linking:** combining units, resolving symbol references, and binding libraries. **Loading:** OS creates process context, maps segments, and prepares execution. These are **distinct responsibilities**; invoking them via one CLI command does not merge them into one step.

### 6.3. Object Code Is Not a Complete Executable

An `.o` or `.obj` file holds machine code and linking metadata, yet usually cannot run standalone. It may contain **unresolved symbols**, relocation entries, and library dependencies.

Even a linked native executable may still depend on **dynamic libraries**, loader configuration, and OS libraries. "AOT" does not guarantee a **single self-contained portable file**.

### 6.4. CPU Architecture, ABI, and Portability

Machine code targets a specific CPU architecture, such as **x86-64** or **AArch64**. Writing in standard C does not allow an x86-64 executable to run directly on an AArch64 CPU without compatibility layers or emulation.

Beyond CPU ISA, platforms define an **ABI (Application Binary Interface)**: calling conventions, argument passing, struct layout, binary file format, and linking rules. Two programs sharing a CPU ISA across different OSes or ABIs can still be binary-incompatible.

**Cross-compilation** compiles on a *host* machine to produce binaries for a different *target* platform—essential for firmware, embedded devices, mobile, and environments lacking on-device compilers.

### 6.5. What Can AOT Optimization Achieve?

With source code and target configuration known, a compiler can perform:

- **Constant folding:** precomputing constant expressions.
- **Dead-code elimination:** stripping code proven unreachable or effect-free per language model.
- **Inlining:** replacing function calls with specialized inline bodies.
- **Loop optimization / vectorization:** transforming loops when safety preconditions hold.
- **Register allocation:** assigning hot values to CPU registers.

An optimizing compiler must not **violate behaviors promised by the language**. Yet C/C++ undefined behavior or overly aggressive flags can cause surprising outcomes if code relies on invalid assumptions. Distinguish program bugs from compiler bugs and from language-permitted variations.

### 6.6. AOT and Build Duration

Stronger optimizations can increase **build time** and compile-time RAM while producing faster binaries. For software compiled **once and run millions of times**, build cost amortizes across runs. For workflows building and running per request, compile time matters much more.

Never compare "execution time of an AOT binary" against "compile + run time" of another system without stating **measurement boundaries**. Fair comparisons separate **build, startup, and workload execution**.

### 6.7. AOT Does Not Automatically Eliminate All Runtime Checks

AOT binaries may still check array bounds, handle exceptions, verify null references, allocate heap memory, and call dynamic libraries at runtime. Many conditions depend strictly on runtime inputs from files, networks, and users.

**"Compiled to native" does not mean "all bugs were caught upfront".** Division by zero, missing resources, race conditions, or invalid pointer usage in unsafe languages can still happen per language semantics.

## 7. Bytecode Interpretation and Real-World Language Pipelines

### 7.1. Python and Standard CPython

A conceptual pipeline for **CPython** (one Python implementation):

~~~text
Python source (.py)
  → parsing and compilation passes
  → Python code object / bytecode
  → CPython runtime executes
  → CPU runs machine code of runtime and called libraries
~~~

Example:

~~~python
def add(a: int, b: int) -> int:
    return a + b


assert add(2, 3) == 5

import dis
dis.dis(add)  # Inspects bytecode for the active CPython version.
~~~

Disassembly output **is not guaranteed identical** across CPython versions. Opcode names, execution mechanics, and optimizations evolve. Bytecode caches (often `.pyc` files) **reuse compilation results**, not native machine code; not every run requires or writes cache files.

Key takeaway: **Python source is not re-parsed "line by line as raw text" on every execution**. CPython compiles source to an executable bytecode representation first, then executes it. Specific versions or configurations may add JITs or specialized tiers; never mistake details of **one CPython release** for permanent laws of the Python language.

### 7.2. Java: Source, Class Files, JVM, and JIT

A common Java pipeline:

~~~text
Java source (.java)
  → javac
  → Java bytecode (.class, optionally packaged in .jar)
  → JVM loads and verifies classes per specification
  → JVM interprets, JIT-compiles, and/or applies other execution strategies
  → CPU executes runtime-used/generated machine code
~~~

Example:

~~~java
// File: Hello.java
public class Hello {
    public static int square(int x) {
        return x * x;
    }

    public static void main(String[] args) {
        System.out.println(square(7));
    }
}
~~~

Illustrative commands with a compatible Java toolchain:

~~~sh
javac Hello.java
java Hello
~~~

Output:

~~~text
49
~~~

`javac` **AOT-compiles to bytecode**, yet the JVM runtime can still **JIT-compile hot methods to native machine code**. This proves "compiled" and "interpreted/JIT" are not mutually exclusive choices.

Different JVMs differ in strategies, hotness thresholds, optimizers, and AOT support. Separate **Java language semantics** from a **specific JVM's implementation**.

### 7.3. .NET: Intermediate Language and Runtime

In a typical .NET workflow:

~~~text
C# or other .NET language source
  → compiler
  → Intermediate Language (IL/CIL) plus metadata
  → .NET runtime
  → JIT or precompiled code segments
  → native machine execution
~~~

Strategies like **ReadyToRun** supply precompiled native code for eligible code to reduce early JIT work, while the runtime still uses **tiered compilation/JIT** depending on configuration. **Native AOT** is also an option producing standalone native executables ahead of run for supported workloads, trading off metadata, reflection, dynamic loading, and binary size.

Academic takeaway: **one ecosystem can support multiple execution pipelines**, offering distinct trade-offs in startup, artifact size, reflection/metadata needs, and runtime optimization. Never state "C# always JITs" as an absolute language law.

### 7.4. JavaScript: Multi-Tier Implementations

High-performance JavaScript engines in browsers and server runtimes often combine multiple tiers:

1. Parse and emit internal representation / bytecode.
2. Execute via interpreter or baseline code.
3. Collect runtime feedback such as observed value types and branch frequencies.
4. Emit optimized machine code for worthy hot functions or loops.
5. Fall back to general execution paths when speculative assumptions fail.

Exact tier names, thresholds, strategies, and optimizers **depend on engine and version**. Never assume from an illustrative diagram that every JS engine executes the exact same steps in identical order.

JavaScript is typically **dynamically typed**, yet **dynamic typing does not force pure interpretation**. JITs generate specialized native code using observed runtime type profiles and guard those assumptions at runtime.

### 7.5. One Language Can Follow Multiple Execution Paths

| Language / Ecosystem | Common execution path | Key note |
| --- | --- | --- |
| C/C++ | AOT compile to native, link, execute | Native does not imply zero runtime dependencies |
| Python/CPython | Compile source to bytecode, then runtime executes | Bytecode is not machine code; implementations vary |
| Java/JVM | AOT source to bytecode, VM executes and may JIT | Combines multiple compilation stages |
| C#/.NET | Compile to IL, JIT or AOT/native per config | No single pipeline fits every app |
| JavaScript | Parser/IR/bytecode, interpreter/baseline/optimizing tiers | JIT and tiering are engine choices, not syntax |
| WebAssembly | Binary module validated and run in host runtime | Runtimes may interpret/AOT/JIT; not raw OS binary |

This table is a **conceptual map**, not an exhaustive catalog of compilers or runtimes. Production choices require checking **exact target versions and environments**.

## 8. JIT: Compiling with Information from the Running Program

### 8.1. Motivation for JIT

AOT often compiles without knowing which concrete data shapes flow through functions, which types dominate, or which branches run most often. **JIT** exploits observations gathered **while the program is executing**.

Suppose a function is called:

- Once across the whole run.
- Millions of times with consistent types.
- Thousands of times with varying types.

All three do not warrant the **same optimization budget**. A common design starts executing cheaply, then selects **hot** code for JIT optimization.

### 8.2. What Is "Hot Code"?

**Hot code** is code executed often enough or consuming enough time that the runtime compiler considers optimizing it worthwhile. Signals include:

- Function invocation counts.
- Loop iteration or **back-edge** counts.
- Dominant type profiles.
- Branch taken/not-taken ratios and inline-cache hits.
- Runtime profiling counters.

Hotness thresholds and heuristics vary by runtime. **No single invocation count** applies across all JIT engines.

### 8.3. A Simple JIT Lifecycle

~~~mermaid
flowchart TD
    A["Load program / bytecode"] --> B["Run in interpreter or baseline tier"]
    B --> C["Collect call counts and type feedback"]
    C --> D{"Hot enough to optimize?"}
    D -->|"Not yet"| B
    D -->|"Yes"| E["JIT: emit specialized native code"]
    E --> F["Execute JIT code with guards"]
    F --> G{"Speculative assumptions still hold?"}
    G -->|"Yes"| F
    G -->|"No"| H["Deopt / fallback to general path"]
    H --> B
~~~

This diagram illustrates **one architectural family**, not a claim that every JIT uses interpreters, counters, guards, and deopt identically. Some JITs compile every method before first execution; some use background optimizing compilers; others rely mainly on AOT.

### 8.4. Speculative Optimization

Consider JavaScript:

~~~javascript
function combine(a, b) {
  return a + b;
}

console.log(combine(2, 3));    // 5
console.log(combine("2", 3));  // "23"
~~~

`+` in JavaScript performs either **numeric addition** or **string concatenation** per language rules. If an engine observes `combine` repeatedly receiving small integers at a call site, it can emit a fast integer-addition path.

Yet **optimized code must never alter language semantics**. If a string arrives later, the runtime needs a mechanism detecting that the assumption failed:

~~~text
Optimized fast path for two numbers:
  guard expected types/representations of a, b
  if valid → fast numeric add
  if invalid → fall back to general language semantics
~~~

This is **illustrative pseudocode**; real engines implement guards, inline caches, tagged representations, specialized instructions, and deoptimization plans in varied ways.

### 8.5. Guards and Deoptimization

A **guard** is a check verifying an assumption before running specialized optimized code. **Deoptimization (deopt)** transfers execution from specialized code back to a general execution state with identical semantics when assumptions fail.

For example, a JIT might **inline** a call because profiling shows one target implementation dominating. If a new object type arrives later, a guard triggers fallback per language rules.

Deoptimization may have to **reconstruct logical execution state** such as stack frames, local variables, and bytecode offsets. That is why heavily optimizing JIT engines are **far more complex** than naive 1-to-1 opcode translators.

### 8.6. Runtime Optimization Does Not Mean "Executing User Strings as Code"

JITs inspect **types, counts, and control profiles** to generate fast code. That does not mean the runtime concatenates network strings into source code and executes them like `eval`. **JIT compilation** and **dynamic code evaluation** are separate concepts.

Still, allocating executable memory pages at runtime demands strict write/execute protections, code verification, and memory safety. Real JIT security rests on runtime engineering and OS mitigations, not merely whether JIT is present.

### 8.7. JIT Can Make Performance Vary Over Time

A function's early calls run on a general tier; after enough calls, the compiler emits faster code, lowering per-call duration. This phase is **warm-up**. Yet JIT can also cause occasional latency spikes due to:

- Compiling or installing newly generated code.
- Deoptimization and recompilation.
- Allocating code caches and metadata.
- Garbage collection interacting with managed memory.
- Shifting input types or object shapes invalidating earlier assumptions.

Therefore, benchmarks measuring **only after prolonged runs** hide **cold-start cost**, while benchmarks measuring **only first runs** understate **steady-state throughput** on long-lived workloads.

### 8.8. JIT Can Perform Similar Optimizations to AOT

Inlining, constant propagation, dead-code elimination, loop optimization, and register allocation are not exclusive to AOT or JIT. The difference lies in **what information is available**, **compile-time budget**, and **optimization scope**. AOT can also use profiling logs from prior runs (**PGO — Profile-Guided Optimization**) to exploit runtime behavior without JITing in the same process.

**Never claim JIT is "always better optimized" than AOT** merely because it sees live data. AOT can afford deep whole-program analysis; JIT operates under tight CPU/memory budgets and must emit good code quickly.

## 9. Tiered Compilation, Baseline Code, and Tracing JIT

### 9.1. Why Use Multiple Tiers?

Runtimes balance two competing goals:

- **Fast startup:** begin running before heavy optimizing compilers finish.
- **High steady-state speed:** invest heavier compilation into frequently executed code.

**Tiered execution / tiered compilation** resolves this by letting a code unit progress through execution tiers over time.

| Illustrative tier | Preparation cost | Potential runtime speed | Role |
| --- | --- | --- | --- |
| Interpreter | Low per code block | Dispatch/runtime overhead | Fast startup, handles cold code |
| Baseline compiler | Fast codegen, light opts | Eliminates dispatch loop overhead | Bridge between interpreter and optimizer |
| Optimizing JIT | Higher compile cost | Specialized native fast paths | Optimizes hot paths |
| AOT image/native | Paid before run | Starts immediately with prepared code | Optimizes startup/deployment per config |

Not every runtime includes all four tiers. Some run pure AOT; some only interpret; some define custom intermediate tiers. **Tiered** captures the principle of matching compilation investment to execution frequency.

### 9.2. Baseline Compilers vs. Optimizing Compilers

A **baseline compiler** translates bytecode directly into native instructions with minimal analysis, keeping compilation **fast and low-CPU**. It retains general runtime checks while removing bytecode-fetch dispatch overhead.

An **optimizing compiler** performs data-flow analysis, inlining, type specialization, and loop transformations. Its higher cost makes it wasteful for functions called only once.

Consider a massive file containing a function **never called**: spending startup CPU and RAM optimizing it deeply would be wasted. Tiered compilation avoids optimizing cold code.

### 9.3. Method-Based JIT vs. Tracing JIT

Two compilation granularities:

- **Method/function-based JIT:** compiles an entire function, method, or compilation unit.
- **Tracing JIT:** observes a **hot execution path**—typically through a loop—and records a linear *trace* of executed operations and taken branches, optimizing that frequent trace.

Consider a loop:

~~~python
def sum_nonnegative(values: list[int]) -> int:
    total = 0
    for x in values:
        if x >= 0:
            total += x
    return total
~~~

If most `x` in a workload are non-negative, a tracing JIT observes `x >= 0` succeeding consistently and compiles a specialized trace with a side-exit guard for negative values. This is a **theoretical illustration**, not a claim that a specific Python runtime automatically tracing-JITs this function.

If input distributions shift and negative values become common, trace performance drops; the runtime must **side-exit, record new traces, or switch strategies**. Tracing JITs are not automatically faster across all data distributions.

### 9.4. Optimization Timing and Background Compilation

A runtime can continue executing older-tier code while **compiling optimized code on a background thread**, swapping in new code safely once ready. When benchmarking, ask:

- Do background compiler threads share CPU cores with the main workload?
- Does wall-clock measurement include warm-up?
- On which iteration did optimized code become active?
- Did deopts or recompilations occur mid-run?

JIT pays off only when runtime speedups **outweigh compilation, code-management, and resource contention costs** for the target metric.

### 9.5. Language Details Shape Optimization Opportunities

When a compiler knows **fixed types, side effects, and aliasing bounds** upfront, it proves many transformations safely. In dynamically typed languages, JITs observe runtime types and guard specializations. Still, **dynamic typing does not forbid AOT**, and **static typing does not require JIT**.

Keep these orthogonal axes distinct:

| Axis | Example options | What it does NOT determine |
| --- | --- | --- |
| Type system | Static / dynamic | Does not force AOT or JIT |
| Translation | Source → native, source → IR/bytecode | Does not dictate whether an interpreter exists |
| Codegen timing | AOT / JIT / hybrid | Does not dictate whether GC is used |
| Memory management | GC / ownership / manual / hybrid | Does not dictate interpreted vs. compiled |
| Packaging | Executable / bytecode / script / bundle | Does not independently determine speed or safety |

Debates claiming "language A beats language B because A is compiled" usually overlook these dimensions. Real speed depends on **algorithms, runtimes, compilers, data layout, and workloads**.

## 10. Hybrid Pipelines Combining AOT, Interpretation, and JIT

### 10.1. Why Combine Instead of Picking Just One?

A modern runtime might:

1. **Precompile** source to bytecode to avoid re-parsing every run.
2. **Interpret** bytecode for rarely executed paths.
3. **Baseline-JIT** warm methods to shed dispatch overhead.
4. **Optimizing-JIT** hot methods and loops.
5. **Deopt** back to general paths if assumptions break.
6. **Cache** selected code or metadata per deployment policy.

Each technique addresses a distinct cost: initial parse/compile time, hot-loop speed, code memory, and runtime complexity. Combining them is **context-driven architecture**, not redundant double work.

### 10.2. Java: AOT to Bytecode, Runtime Interpretation and JIT

When running a `.class` file, bytecode was compiled from Java source **before JVM startup**. At runtime, hot methods can be **JIT-compiled to native**. Some deployments also include **precompiled AOT artifacts**.

~~~mermaid
flowchart TD
    A["Java source"] --> B["javac: AOT"]
    B --> C["JVM bytecode"]
    C --> D["JVM: load, verify, prepare"]
    D --> E["Interpreter or baseline code"]
    D --> F["AOT code if pipeline supplies"]
    E --> G["Profiling + JIT hot paths"]
    G --> H["Native code executed"]
    F --> H
~~~

This diagram summarizes **available ecosystem options**, not a claim that every JVM enables every branch simultaneously.

### 10.3. .NET: IL, ReadyToRun, Tiering, and Native AOT

The .NET ecosystem shows these combinations clearly:

- **IL and JIT:** compiler emits IL; runtime emits native code on demand.
- **ReadyToRun:** precompiles native code for eligible paths to reduce startup JIT work while still allowing tiered re-JIT optimization.
- **Tiered compilation:** starts with quick baseline code, then recompiles hot paths with profile feedback.
- **Native AOT:** compiles directly to native executables ahead of deployment for supported scenarios, trading off metadata, reflection, dynamic loading, and binary size.

Do not describe Native AOT as "identical to IL+JIT minus JIT CPU". Supported features and deployment behavior differ; check platform constraints.

### 10.4. WebAssembly: Cross-Platform Intermediate Binary Format

**WebAssembly (Wasm)** defines a portable binary module format with deterministic execution semantics. Source languages can compile AOT into Wasm before deployment:

~~~text
Source language
  → AOT compiler produces Wasm module
  → Wasm runtime loads and validates
  → interpreter / baseline compiler / optimizing compiler / AOT cache
  → executes on target device CPU
~~~

A Wasm runtime chooses JIT or AOT depending on host policy and hardware constraints. Wasm **is not directly equivalent to a native OS executable**. File, network, or host access requires **host-provided APIs and permissions**. Passing Wasm structural validation does not prove business logic is bug-free or immune to resource exhaustion.

### 10.5. Running an Interpreter Inside an AOT-Compiled Binary

An **interpreter's** own machine code can be AOT-compiled. When that interpreter executes a script, the script is **interpreted** even though the interpreter binary itself is native AOT code.

For instance, compiling `run_stack_vm` (or rewriting it in C and compiling it) lets the CPU run native interpreter code, while `PUSH` and `ADD` remain **VM opcodes** interpreted by software.

This clears up the confusion "since my interpreter was compiled, my script isn't interpreted". Always specify **what is being compiled** versus **what is being executed by another program**.

### 10.6. Compiling Individual Expressions Just Before Use

A query engine, expression evaluator, or specialized app can compile a **runtime-constructed expression** into runnable code on demand rather than interpreting it repeatedly. Relative to execution timing, that acts as **expression-level JIT**.

Similarly, a graphics engine compiles **shaders/kernels** at load time or first use, or loads precompiled caches. AOT/JIT concepts extend well beyond general-purpose languages into **databases, graphics, and accelerated computing**.

### 10.7. Bytecode Caches vs. JIT Code Caches

Two distinct caches:

| Cache | What it stores | What it saves | Risks / Considerations |
| --- | --- | --- | --- |
| Bytecode/IR cache | Parsed or initial compile output | Avoids re-parsing/compiling source | Version coupling, freshness, matching source |
| Native/JIT code cache | Generated native code or images | Avoids re-emitting machine code | CPU, ABI, runtime version, W^X permissions, env drift |

Never assume every runtime **persists JIT code to disk** across runs. Many JITs keep generated code strictly in **process memory**; persistent code caches require strict versioning, validation, and security checks.

## 11. Performance Trade-Offs: Startup, Warm-Up, Throughput, and Compile Cost

### 11.1. Separating Time Metrics

Evaluating a pipeline requires separating at least:

| Phase / Metric | Question | Typical impact |
| --- | --- | --- |
| **Build/compile time** | How long to produce artifacts before run? | Dev iteration, CI/CD, installation |
| **Startup time** | From launch request until app is ready? | CLIs, serverless, restarting services |
| **Warm-up time** | How long until runtime stabilizes at peak speed? | Benchmarks, long-lived services |
| **Throughput** | Operations completed per second under load? | High-volume services, batch jobs |
| **Latency / P95 / P99** | How fast and consistent is each request? | User-facing APIs with SLOs |
| **Compiler CPU** | Does background JIT compete with request work? | Tail latency and CPU contention |
| **Memory footprint** | How much RAM do bytecode, JIT cache, metadata, heap, stack take? | Memory-constrained environments |

A JIT runtime can achieve **high throughput** after warm-up yet have **slower startup** due to runtime initialization and compilation. An AOT binary can begin computing early yet have **larger artifact size** or miss runtime-type specializations. Never boil every scenario down to one "total runtime" number.

### 11.2. Break-Even Model Between Interpretation and JIT

Suppose an operation executes \(N\) times, ignoring shared I/O setup. Let:

- \(c_I\): average cost per interpreted execution.
- \(c_J\): average cost per optimized JIT execution.
- \(C\): total JIT compilation cost.
- \(h\): number of interpreted calls before JIT code takes over.

For \(N\ge h\):

\[
\begin{aligned}
T_{\mathrm{interp}}(N)&\approx N c_I,\\
T_{\mathrm{JIT}}(N)
&\approx h c_I+C+(N-h)c_J.
\end{aligned}
\]

When \(c_I>c_J\), JIT saves total time in this model if:

\[
C<(N-h)(c_I-c_J)
\quad\Longleftrightarrow\quad
N>h+\frac{C}{c_I-c_J}.
\]

This is a **conditional break-even point**. If JIT code is no faster than interpreted code (\(c_I\le c_J\)), JIT yields no execution gain here. In real systems, \(C\), \(c_I\), and \(c_J\) vary with input size, cache state, CPU frequency, and deoptimizations.

### 11.3. Illustrative Numeric Example

Purely illustrative assumptions:

- Interpretation takes \(5\ \mu s\) per call.
- JIT code takes \(2\ \mu s\) per call.
- JIT compilation costs **120 ms** = \(120{,}000\ \mu s\).
- Runtime switches to JIT after \(h=1{,}000\) calls.

Then we need:

\[
N>1000+\frac{120000}{5-2}=41000.
\]

At **N = 10,000**, compile overhead is not yet amortized in this model, so JIT takes longer overall. At **N = 1,000,000**, saving \(3\ \mu s\) across nearly a million calls easily outweighs compile cost.

These numbers **are not real benchmarks of Java/Python/JavaScript**. They illustrate the principle: JIT pays off when code is **reused heavily enough**, and net benefit depends on the fraction of time spent in optimized code.

### 11.4. Amortizing AOT Build Cost Across Many Runs

Suppose an AOT binary takes \(B\) seconds to compile and runs \(R\) times, each startup taking \(S\) and processing \(n\) operations at cost \(c\):

\[
T_{\mathrm{lifecycle}}
\approx B+R(S+nc).
\]

When software is prebuilt and shipped, users measure only **per-run time**, keeping \(B\) **outside** user latency. If a system **compiles per user request**, \(B\) sits inside request latency. Always state whose perspective you are measuring from.

Hence "AOT is slower than JIT because you compile upfront" is meaningless without specifying **who pays build cost, how many runs occur, and at which stage**.

### 11.5. Warm-Up Can Bias Benchmarks

In a tiered runtime:

~~~text
Call 1 → parse/resolve/load classes, possible init overhead.
Calls 2–1000 → interpreter or baseline.
Calls past threshold → compile/install JIT code.
Later calls → optimized fast path, barring deopt/GC/contention.
~~~

Running twice and discarding the first run may **not warm up enough**. Conversely, extending warm-up arbitrarily until desired numbers appear **biases** results. Define the **target scenario** beforehand: cold start, first 10 seconds total, or documented steady-state throughput.

### 11.6. Worst-Case Behavior and Tail Latency

In SLO-governed services, a JIT compilation pause, GC cycle, or class load coinciding with a sensitive request spikes P99 latency. Background compilation reduces direct stalls yet still consumes CPU and memory.

Conversely, native AOT apps can still hit page faults, I/O stalls, paging, and allocator pauses spiking tail latency. **AOT does not guarantee flat latency**, nor does JIT make every request pay compile overhead.

### 11.7. Fair Comparisons Must Hold the Problem Constant

Do not compare an interpreter **processing every record** against a native binary **processing a sample**, then credit native compilation for the speedup. Differences in algorithms, precision, libraries, memory layout, and I/O often dwarf compile-vs-interpret differences.

To isolate execution-engine effects, keep **specifications, inputs, algorithms, optimization levels, and outputs** equivalent; otherwise disclose differences and qualify conclusions.

## 12. Memory, Artifact Size, and Deployment Trade-Offs

### 12.1. Process Memory Includes More Than Program Variables

Total process RAM breaks down across multiple contributors:

\[
S_{\mathrm{process}}
\approx
S_{\mathrm{runtime}}
+S_{\mathrm{code}}
+S_{\mathrm{heap}}
+S_{\mathrm{stack}}
+S_{\mathrm{metadata}}
+S_{\mathrm{buffers}}.
\]

This is a **decomposition model**, not independent byte counters: shared mappings, file-backed pages, OS page cache, and allocator behavior make RSS, private memory, and virtual memory differ.

An interpreter keeps **bytecode/AST and dispatch tables**; a JIT runtime keeps **bytecode, native code cache, profiling counters, deopt metadata**, and GC structures; an AOT binary carries **embedded native code and static data** plus runtime libraries.

No universal law says "interpreters always use less RAM" or "AOT always uses less than JIT". Footprint depends on packaging, libraries, loaded modules, workload, and memory policy.

### 12.2. JIT Code Cache

Emitting native instructions for many functions/loops requires **executable code memory**. If the code cache hits a limit, the runtime must evict code, drop optimizations, or stop JITing new code.

Beyond executable bytes, JITs store metadata mapping **machine addresses back to bytecode locations** for deoptimization, stack unwinding, and debugging. This overhead pays off on long-running services yet weighs heavily on tiny short-lived scripts.

### 12.3. Distribution Size Differs from Runtime RAM

An AOT executable bundles native code up front, enlarging the binary. A tiny bytecode package may require a **large preinstalled runtime** on the host. A JIT app may start small on disk yet generate megabytes of native code in RAM.

Distinguish clearly:

- **Download size:** bytes transferred over the network.
- **Installed size:** total disk space including runtimes/dependencies.
- **Startup memory:** RAM immediately after launch.
- **Peak memory:** maximum RAM during the workload.
- **Steady-state memory:** RAM after warm-up in stable operation.

Shrinking one metric does not automatically shrink the others.

### 12.4. Portability: One Bytecode Binary, Many Platforms?

Hardware-neutral bytecode/IR lets you **ship one artifact** across CPU types wherever a compatible runtime is installed. Still, portability depends on:

- OS APIs invoked.
- Native extensions or FFI libraries.
- Bytecode/VM format versions.
- Encoding, locale, path, and permission conventions.
- Memory ceilings and runtime feature profiles.

Bytecode running fine on a desktop **does not guarantee** native dependencies or OS calls work on embedded hardware.

### 12.5. Native Executables and Cross-Compilation

Native AOT requires **building artifacts for each target**. Projects may emit separate binaries per OS/CPU/ABI tuple. In return, target devices avoid shipping compiler runtimes or runtime codegen machinery.

On firmware or locked-down devices forbidding runtime-executable memory pages, AOT works cleanly because all code is generated and verified pre-deployment. Yet AOT binaries still require **security patching, compatibility management, and runtime error handling**.

### 12.6. Reflection, Dynamic Loading, and Code Generation

Systems relying on **dynamic plugins**, runtime type creation, heavy reflection, or dynamic codegen thrive in environments with full metadata and runtime compilation. AOT can still support **subsets** of these features via ahead-of-time registration, retained metadata, or constrained modes.

Conversely, services prioritizing **tiny images, instant startup, and fixed features** benefit from AOT with **trimming** of unused code. The trade-off pits **runtime dynamism** against **ahead-of-time predictability**.

### 12.7. Platform Restrictions on JIT

Some platforms enforce strict security policies restricting **allocating writable+executable memory pages at runtime**. JITs there require special entitlements, code signing, sandboxes, or fallback to interpreters/AOT.

This does not mean JIT is **inherently insecure**; it means execution pipelines must match the **target OS and device security model**, not merely developer speed expectations.

## 13. Correctness, Type Checking, Runtime Errors, and Safety

### 13.1. Error Detection Timing Depends on Error Kind

Some bugs surface during parsing or compilation:

~~~python
# Syntax error (illustrative only, not executable):
# if x >
#     print(x)
~~~

Others appear only when a specific execution path runs:

~~~python
def inverse(x: float) -> float:
    return 1.0 / x


assert inverse(2.0) == 0.5
# inverse(0.0) raises ZeroDivisionError in Python.
~~~

Compiling to bytecode or native code **does not prove** every runtime `x` is nonzero. Conditions driven by files, networks, or user inputs still require **runtime checks**.

### 13.2. Static vs. Dynamic Typing Is an Orthogonal Axis

**Static typing** checks type constraints before running; **dynamic typing** checks type operations at runtime. However:

- Compilers for statically typed languages can emit bytecode for interpreters/JITs.
- Compilers for dynamically typed languages can emit AOT/JIT native code.
- Statically typed programs can still throw exceptions, exhaust memory, race, or hit bounds errors.
- Dynamically typed runtimes use type specialization to emit fast JIT code.

Never reason:

> "Compiled" ⇒ "all types verified" ⇒ "runtime errors impossible".

Even strongly statically typed systems still need specs and reasoning covering **input domains, state, side effects, termination, and resources**.

### 13.3. Arithmetic Semantics Must Not Be Altered Arbitrarily

Addition in C `int`, Python `int`, and JavaScript `number` has **distinct semantics on huge values**:

- Python `int` grows dynamically up to memory limits.
- Fixed-width C/C++ integers have bounded range; **signed overflow** can trigger undefined behavior.
- JavaScript `number` uses binary64 floating-point, unable to represent huge integers exactly.

These are **language and runtime semantic rules**, not AOT vs. JIT choices. Optimizing JITs must preserve exact overflow, coercion, and exception outcomes mandated by the language.

### 13.4. Bytecode Verifiers and Their Limits

Many VMs run **bytecode verification** before or during loading to check structural rules:

- Valid opcodes and jump targets.
- Stack discipline and type safety invariants of the VM.
- Access control and control-flow rules.

Verification eliminates malformed bytecode classes and shrinks attack surfaces, yet **does not prove business logic correct**. Perfectly verified bytecode can still compute taxes wrongly or loop forever.

### 13.5. Interpreters Do Not Automatically Sandbox Untrusted Code

Feeding a script to an interpreter **does not make it safe**. If the runtime exposes file I/O, network sockets, unbounded allocation, or native calls, scripts can abuse every granted capability.

Running untrusted code requires **isolation, least privilege, CPU/RAM/time quotas, syscall/API filtering, and host protection**. Interpreters can also harbor vulnerabilities; never treat "doesn't emit native machine code" as proof of safety.

### 13.6. JITs and Executable Memory in RAM

Because JITs write native instructions into RAM at runtime, they require:

- Strict page-permission discipline (e.g., **W^X**—avoiding writable and executable simultaneously).
- Correctness of emitted machine code.
- Protecting metadata, jump targets, and guard/deopt tables.
- Sandboxing, isolation, and timely runtime security updates.

A buggy JIT can miscompile or introduce exploitable flaws, yet **AOT compilers can have codegen bugs too**; security depends on **threat models, language, runtime, OS, and testing**, not the AOT/JIT label alone.

### 13.7. Translation Must Preserve Promised Behavior

For a precisely specified computation, a correct interpreter and correct AOT/JIT compilation must satisfy the **same postconditions** on valid inputs. Cross-checking execution modes helps catch bugs:

\[
\forall x\in D,\quad
\operatorname{Result}_{\mathrm{interp}}(x)
=\operatorname{Result}_{\mathrm{compiled}}(x),
\]

where \(D\) is the input domain and `Result` covers all contractually observable outputs, errors, and side effects.

Since finite tests cannot verify \(\forall x\), combine **differential testing**, property-based tests, compiler verification, static analysis, and conformance test suites.

Note that some languages/configs permit narrow variations such as floating-point contraction or unspecified evaluation order; compare against **committed language semantics**, not assuming bitwise identity unless required.

## 14. Fair Benchmarking Across Interpreters, AOT, and JIT

### 14.1. Start from Identical Specifications and Workloads

Before starting a timer when comparing execution modes on an integer summation task, clarify:

- How many elements are in the input, what numeric domain, and where are they stored?
- Are **parsing/compilation, loading, and runtime startup** included, or only post-init computation?
- Does the program run **once**, 1,000 times, or continuously for hours?
- Are outputs and side effects identical?
- Are CPU, RAM, OS, and power-throttling settings identical?
- Are different libraries, SIMD, or multithreading used?

If the AOT build uses an \(O(n)\) algorithm and the interpreter uses \(O(n^2)\), timing differences prove algorithmic advantage, **not compilation superiority**. Algorithms and data structures dominate execution-engine effects.

### 14.2. Separate Measurement Scenarios

| Scenario | Timer starts | Timer stops | What it measures |
| --- | --- | --- | --- |
| **Build** | Compiler starts | Valid artifact emitted | Pre-run compile and optimization cost |
| **Cold start** | Launch requested | App ready or first result returned | Runtime load, init, initial compile |
| **First request** | First request sent | First response received | Initial user-perceived latency |
| **Warm steady-state** | After predefined warm-up | Fixed request batch completed | Post-optimization throughput/latency |
| **Full lifecycle** | Build or deploy (per goal) | Full batch/journey done | End-to-end cost from chosen viewpoint |
| **Mixed workload** | Load begins | Measurement window ends | Balance of hot/cold code, I/O, and GC |

Never compare **compile + run** of one option against **run-only** of another and label it "language speed". Nor report **peak post-warm-up throughput** for a CLI that exits in 200 ms.

### 14.3. Document JIT Warm-Up Explicitly

For a JIT runtime, an experiment can:

1. Generate inputs and verify against a reference oracle.
2. Run a **predetermined warm-up count**—never tune warm-up afterward to cherry-pick numbers.
3. Measure multiple independent trials, excluding input generation if isolating processing.
4. Report median, P95/P99, or spread rather than just best run.
5. Record compiler/GC activity if observable.
6. Run separate **no-warm-up** trials for cold-start cost.

No universal warm-up duration fits all runtimes. Plotting latency versus iteration count reveals stabilization curves, yet stabilizing on one dataset does not guarantee stability across all inputs.

### 14.4. Sample Python Timing Code

This snippet illustrates **repeated timing** inside Python; it **does not compare AOT vs. JIT by itself**:

~~~python
from statistics import median
from time import perf_counter
from collections.abc import Callable


def measure_median(
    operation: Callable[[], object],
    repeats: int = 9
) -> float:
    if repeats <= 0:
        raise ValueError("repeats must be positive")

    operation()  # One unmeasured call to shed simple cold overhead.
    samples: list[float] = []

    for _ in range(repeats):
        start = perf_counter()
        operation()
        samples.append(perf_counter() - start)

    return median(samples)


def example_work() -> int:
    return sum(range(10_000))


assert example_work() == 49_995_000
print(measure_median(example_work))
~~~

This is **learner practice code**, not reported measurements. For microbenchmarks, timer resolution and call overhead matter; `timeit` or dedicated harnesses are more suitable. One initial call **does not guarantee full warm-up** on JVM/JS/.NET.

### 14.5. Prevent Compilers from Eliminating Measured Work

In optimizing compilers, if a calculation's result **is unused**, dead-code elimination can delete the entire loop, measuring almost zero work.

Example:

~~~c
/* Illustrates work an optimizer may eliminate entirely. */
void benchmark_body(void) {
    long total = 0;
    for (int i = 0; i < 100000; ++i) {
        total += i;
    }
    /* total is unused: compiler may optimize the loop away. */
}
~~~

Serious benchmarks use a **harness consuming results safely** without skewing timings. Avoid printing inside every loop iteration because I/O overwhelms CPU work. Use established harnesses appropriate to JVM, C/C++, or your target runtime.

### 14.6. Input Distributions Affect JIT Optimizations

Test the same function across:

- A single consistent data type.
- Alternating data types.
- Highly predictable branches.
- 50/50 unpredictable branches.
- Cache-fitting vs. cache-exceeding inputs.

A JIT tuned to the first case may deopt heavily on mixed inputs. Evaluate **representative production distributions** and adversarial inputs, not only best-case inputs.

### 14.7. Always Report Memory, Compiler CPU, and P99

"JIT achieved 20% higher throughput" is incomplete if it used **3× the RAM**, spiked P99 from deopts/GC, or starved co-located services via background compiler threads.

A sound report covers:

~~~text
Runtime and version:
CPU, RAM, OS, power profile:
Output spec and test datasets:
Build time (if counted):
Cold start:
Warm-up:
Post-warm-up throughput:
P50 / P95 / P99 latency:
Peak RSS / code-cache or total RAM measured:
Error, timeout, and OOM rates:
Compiler flags and reproducibility notes:
~~~

Under **concurrent requests**, queueing and CPU contention dominate. Strong single-threaded speed does not guarantee the lowest P99 at 90–100% CPU utilization.

### 14.8. Summary on Benchmarking

**No single number answers "which language is fastest".** Specify compiler/runtime, algorithm, data, call frequency, warm-up state, and latency/throughput goals. Claims about AOT vs. JIT must be **conditional conclusions** tied to documented, reproducible experiments.

## 15. Choosing a Pipeline for Different Workloads

### 15.1. Short-Lived CLI Tools

A small CLI typically:

1. Starts up.
2. Parses a few arguments.
3. Processes modest data.
4. Prints output and exits.

When total runtime is tens of milliseconds, **runtime loading and JIT warm-up** loom large relative to work done. An AOT executable with fast startup is attractive, though binary size, dynamic libraries, and I/O still require measurement. A script running on a preinstalled interpreter can still win when **rapid iteration and internal distribution** matter; never assume AOT always wins.

### 15.2. Long-Running Services

A server handling millions of requests reuses hot paths continuously. JIT/tiered compilation **amortizes compile costs across many runs** and specializes to live traffic.

Still consider:

- Startup time during deploys or autoscaling.
- Replica count: each instance pays its own JIT cost.
- Code cache and heap RAM per instance.
- Restart and rollout frequency.
- P99 stability under load.

**AOT or AOT+JIT hybrids** can still win on startup and operational predictability even if raw peak throughput trails pure JIT slightly.

### 15.3. Serverless and Scale-to-Zero

For on-demand functions spun down when idle:

- **Cold-start latency** is critical.
- Loading the VM, framework, and JITing code can dominate short invocations.
- Build time shifts into CI/CD out of user latency.
- Snapshotting/pre-initialization runtimes can alter trade-offs.

Cloud providers also keep warm instances differently; never assume every call cold-starts or every JIT runtime fails in serverless.

### 15.4. Embedded Devices and Constrained Environments

For firmware or devices with scarce RAM, slow CPUs, and forbidden dynamic code execution:

- AOT avoids shipping compiler runtimes and JIT code caches.
- Binaries target the **exact hardware architecture** upfront.
- Account for binary size, stack, heap, libraries, and firmware updates.
- A tiny interpreter can still fit **lightweight control scripts** needing updates without reflashing firmware.

Simple interpreters use less native code than full JIT runtimes, yet pay dispatch overhead in tight math loops. Base choices on **actual operational constraints**.

### 15.5. IDEs, REPLs, and Educational Environments

In a **REPL (Read–Eval–Print Loop)** or notebook, users type code and expect instant feedback while editing. Interpreters or incremental compilers give **fast feedback cycles** without full rebuilds.

REPL runtimes may still JIT hot loops; AOT compilers may support incremental compilation. Interactivity **does not force** AST interpretation for every operation.

### 15.6. Plugin-Extensible Applications

An app supporting user plugins may choose:

- Sandboxed interpreted scripts with explicit permissions.
- Bytecode run on an embedded VM.
- Native plugins adhering to strict ABIs and permissions.
- Wasm modules hosted in a controlled runtime.

Key criteria include **compatibility, versioning, permission enforcement, isolation, load cost, execution latency, and update policy**. No plugin format is **automatically safe** if the host exposes overly broad APIs or vulnerabilities.

### 15.7. Preliminary Selection Table

| Context | Priorities | Pipelines to consider | What to measure/verify |
| --- | --- | --- | --- |
| Short CLI | Cold start, package size | AOT or lightweight runtime | End-to-end startup, I/O, binary size |
| Long-lived server | Throughput, P99, RAM | JIT/tiered, AOT+JIT, or AOT | Warm-up, GC, code cache, tail latency |
| Serverless | Cold start + scale-out | AOT, precompiled images, fast-start runtimes | Cold-start rate, time to ready |
| Low-RAM device | RAM, exec permissions, deadlines | AOT or tiny interpreter per workload | Peak RAM, code size, worst-case latency |
| REPL / notebook | Edit–run turnaround | Interpreter, incremental compiler, optional JIT | Interactive latency and session stability |
| Config / plugins | Portability, isolation, caps | VM/interpreter/Wasm/native plugin per threat model | Permission bounds, ABI/API, timeouts, updates |
| Heavy batch | Total CPU and I/O | AOT, optimizing JIT, or vectorized engines | Throughput, algorithms, memory bandwidth |

These are **directions for evaluation**, not rankings or guarantees. Decide after pinning down specs, deployment target, correctness bounds, and workload metrics.

### 15.8. Practical Selection Workflow

1. **Define correctness requirements** and unacceptable failure modes.
2. **Characterize workload:** call counts, loops, input sizes, hot/cold ratio.
3. **Characterize environment:** CPU ISA, OS, allowed runtimes, JIT permissions, RAM.
4. **Separate costs:** build, startup, warm-up, hot loops, I/O, GC.
5. **List viable candidates:** interpreter, native AOT, bytecode VM, JIT, or hybrid.
6. **Build a baseline prototype** holding algorithms and outputs constant.
7. **Benchmark fairly** across cold and warm runs, tracking P95/P99/RAM.
8. **Check operability:** updates, debugging, monitoring, security, resource limits.
9. **Select the candidate meeting constraints** at reasonable total cost, not just peak benchmark speed.

## 16. Connections to OS, Networks, Databases, and Hardware

### 16.1. Operating Systems Load Processes, Not "Understand Languages"

When launching a native executable, the OS typically:

1. Validates executable format and permissions.
2. Creates a process context and virtual address space.
3. Maps code, data, and shared libraries.
4. Sets up the stack and startup environment.
5. Jumps to the entry point per ABI.

For a script `app.py`, the OS **does not directly understand Python statements**. It launches the **native interpreter/runtime executable**, which then reads and runs the script. Running `python app.py` asks the OS to execute the **Python executable** with the script path as an argument.

~~~mermaid
flowchart TD
    A["Request to run script"] --> B["OS loads Python runtime executable"]
    B --> C["Runtime reads source / bytecode"]
    C --> D["Runtime interpreter / compiler executes program"]
    D --> E["CPU runs runtime's or generated native code"]
    E --> F["OS services: files, network, memory, scheduling"]
~~~

Even AOT binaries still depend on **system calls**, memory allocation, I/O, and OS scheduling. Compiling to native code never "bypasses" the operating system.

### 16.2. CPUs and Bytecode VMs Operate at Different Layers

x86-64/AArch64 instructions are decoded by silicon CPU hardware. Custom opcodes like `PUSH 2` in section 5 are **read and executed by interpreter software**. The JVM or WebAssembly runtime is a software execution model.

Meanwhile, **virtual machine** also refers to system-level virtual machines running guest operating systems over hypervisors. **Bytecode/language VMs and guest-OS VMs are completely different things** despite sharing the word "VM".

Never assume running Java bytecode on a JVM requires installing a full Linux virtual machine; nor confuse **CPU emulators**, **hypervisors**, and **bytecode interpreters**.

### 16.3. Memory Hierarchy and CPU Cache Interactions

Latency depends on far more than whether instructions are interpreted or compiled:

- CPUs feature multi-level caches, branch predictors, and out-of-order execution.
- Working sets spilling out of cache incur high RAM latency.
- Managed runtimes use **garbage collection** and object layouts differing from flat C structs.
- JITs can specialize code to observed access patterns and types.
- AOT compilers apply vectorization, link-time optimization, and PGO.

Two programs executing the same number of additions can run at wildly different speeds if one scatters boxed heap objects while the other scans contiguous arrays. **Data representation and algorithms** frequently matter at least as much as AOT vs. JIT.

### 16.4. Networks: Shipping Source, Bytecode, or Native Artifacts?

Software distributed over networks can ship:

- **Source code:** targets need parsers/compilers or interpreters.
- **Bytecode/IR:** targets need compatible VMs/runtimes.
- **Native binaries:** targets must match OS/CPU/ABI or run compatibility layers.
- **Container images:** package user-space filesystems and runtime dependencies, yet **do not make machine code for one CPU ISA run natively on another**.

Distribution format affects **download size, updates, caching, signature checks, compatibility, and startup**. Portable bytecode reduces per-target builds only once a compatible runtime is present.

### 16.5. Database Query Engines Have Compiler-Like Stages Too

A typical SQL query flows through:

~~~mermaid
flowchart LR
    A["SQL query"] --> B["Parser / binder / name checks"]
    B --> C["Logical query representation"]
    C --> D["Query optimizer"]
    D --> E["Physical execution plan"]
    E --> F["Executor: operators / vectorization / codegen"]
    F --> G["Read data and return rows"]
~~~

A **query optimizer** mirrors a compiler by lowering a logical plan into an execution plan. A DBMS may **interpret the physical plan** via precompiled native operators, process vectorized batches, or **JIT-compile expressions/queries**.

Still, "compiling SQL to a query plan" does not automatically imply **generating native CPU machine code for the whole query**. Distinguish:

- **Logical plan:** relational transformations.
- **Physical plan:** concrete operators like scan, join, index lookup.
- **Generated code:** optional native codegen for expressions or pipelines if supported.

Plan caching saves optimization work yet risks **stale plans if data distributions shift**. Query performance still hinges on indexes, statistics, memory, I/O, and selectivity—not just "query compilation".

### 16.6. Multiple Execution Loops Inside One Web Application

In a typical web stack:

~~~text
Browser:
  JavaScript / Wasm runtime
        ↓ HTTP
Server:
  service running under AOT/JIT/interpreter
        ↓ SQL
Database:
  parser + optimizer + executor
        ↓
OS disk / memory / network stack
~~~

All of these can run together simultaneously:

- JavaScript JIT in the browser.
- Native executable or .NET/JVM on the server.
- SQL query optimizer planning and executing operators.
- Native libraries handling compression, TLS, or cryptography.

End-to-end HTTP latency cannot be reduced to "does the backend use JIT?": networks, connection pools, I/O, DB locks, and round-trip counts often dominate.

### 16.7. GPUs, Shaders, and Domain Compilers

Graphics and ML apps often describe shaders/kernels in an intermediate language. Drivers and runtimes **compile for the concrete GPU** at build time, shader load, or first launch—another real-world instance of **separating program representation from final hardware instructions**.

A blazing-fast GPU kernel still yields slow end-to-end throughput if **CPU↔GPU data transfers**, launches, or synchronization dominate. Always measure the **full pipeline** and verify which steps execute on which device.

### 16.8. Security and Trust Boundaries Across Multi-Runtime Systems

Every tier exposes a trust surface:

- Compilers/assemblers/linkers consume build inputs.
- Interpreters/JITs consume bytecode, metadata, and runtime inputs.
- The OS enforces process privileges.
- Browsers/hosts control capabilities granted to Wasm, scripts, or extensions.
- Databases enforce query permissions and transaction constraints.

A **VM or verifier** provides one helpful layer, yet cannot replace **authentication, authorization, input validation, CPU/RAM quotas, and security updates**. Valid syntax and verified bytecode can still exfiltrate data or exhaust resources if granted excessive permissions.

## 17. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Compilation always outputs native machine code." | Compilers can output IR, bytecode, or another source language. |
| "Interpretation means zero compilation happens." | Programs often compile to bytecode first, then interpret the bytecode. |
| "AOT and JIT are language categories." | They describe **when code generation happens** inside a pipeline. |
| "A language can only be compiled or interpreted." | Implementations and pipelines freely combine both. |
| "Python is read line-by-line from raw text at runtime." | CPython compiles source to bytecode before runtime execution. |
| "Java bytecode is CPU machine code." | Bytecode targets the JVM, which interprets or JIT/AOT compiles it. |
| "Bytecode opcodes are strictly one byte long." | Formats often use multi-byte operands or rich binary encodings. |
| "JIT is always faster than AOT." | JIT pays warm-up/compile costs; AOT supports deep optimization, PGO, and fast startup. |
| "AOT is always faster than interpretation." | Must compare matching algorithms, data, runtimes, I/O, and metrics; short runs can differ. |
| "Optimized JIT code never drops back to the interpreter." | Guards trigger deopt/fallback whenever speculative assumptions break. |
| "Statically typed languages are always AOT." | Static typing and compilation timing are independent axes. |
| "Dynamically typed languages cannot emit machine code." | JITs and AOT compilers can emit native code for dynamic languages. |
| "Compiled code has no runtime errors." | Bad data, I/O faults, logic bugs, OOM, and races still occur. |
| "Native binaries need no runtime." | They often need runtime libraries, allocators, GC, loaders, and OS services. |
| "AOT ensures code runs everywhere." | Native binaries depend on ISA, OS, ABI, and libraries; bytecode needs matching VMs. |
| "Running a JIT program once makes it warm." | Warm-up depends on runtime thresholds, hotness, inputs, and compiler tiers. |
| "JIT code always caches to disk between runs." | Many JITs store code only in process memory without persistent caches. |
| "Interpreters automatically sandbox untrusted code." | Sandboxing and permissions require separate isolation controls. |
| "Verified bytecode cannot have logic bugs." | Verifiers check structural invariants, not business formulas. |
| "AOT has zero latency spikes." | I/O, page faults, GC, allocators, locks, and OS load still cause tail latency. |
| "JIT profiling predicts all future inputs." | Profiling reflects **observed history**; future traffic can shift and trigger deopts. |
| "Compiled SQL means the whole query turns into CPU machine code." | Many DBMSs compile SQL to plans executed by native operators. |
| "One benchmark defines a language's speed." | Results depend on workload, algorithm, runtime, compiler flags, cold/warm state, and hardware. |
| "AOT/JIT decides GC or memory safety." | Language semantics and runtime design govern those guarantees, not compile timing. |

### 17.1. Five Concept Pairs to Separate When Reading Documentation

**Compiler vs. interpreter:** translating a program representation **versus** executing a representation via software.

**AOT vs. JIT:** compiling **ahead of the execution phase** versus **during execution**.

**Bytecode vs. native code:** VM instruction set **versus** physical CPU architecture instructions.

**Static vs. dynamic typing:** when and how type rules are checked, **orthogonal to** execution pipelines.

**Cold start vs. steady-state throughput:** initial readiness/first-call latency **versus** sustained post-warm-up processing rate.

Whenever an explanation conflates both halves of any pair, ask: **"Are we talking about representation, timing, execution mechanism, or user-observed behavior?"**

## 18. Practice Exercises, Comprehension Checks, and Summary

### Exercise 1 — Identify Pipeline Layers

**Prompt:** A tool translates language X source into bytecode Y before release. At runtime, a VM reads bytecode Y and executes each instruction. Answer:

1. Is compilation occurring?
2. Is interpretation occurring?
3. Is JIT occurring?
4. Is bytecode Y CPU machine code?

**Guided answer:** (1) Yes, source X to Y before running—**AOT to bytecode** relative to runtime. (2) Yes, the VM **interprets bytecode**. (3) No evidence shows native code generation at runtime, so **we cannot conclude JIT is present**. (4) Not necessarily; if Y is a VM-defined instruction set, it **differs from native machine code**.

Always specify **what is compiled** and **what is interpreted** rather than stamping one label on the entire system.

### Exercise 2 — Hand-Compile Bytecode for an Expression

**Prompt:** Using the mini language from sections 4–5, write stack/postfix bytecode for \(2\times(3+4)\) and trace the stack.

**Suggested answer:**

~~~text
PUSH 2    stack = [2]
PUSH 3    stack = [2, 3]
PUSH 4    stack = [2, 3, 4]
ADD       stack = [2, 7]
MUL       stack = [14]
~~~

Because the final result is 14 with one value remaining on the stack, it matches the expression's semantics. Check it with `compile_expression(Multiply(Literal(2), Add(Literal(3), Literal(4))))`.

### Exercise 3 — Adding `SUB` to the VM

**Prompt:** Extend the AST language and stack VM to support `Subtract(left,right)` representing **left − right**. Why does pop order matter?

**Hint:** for `SUB`, pop in this order:

~~~python
right = stack.pop()
left = stack.pop()
stack.append(left - right)
~~~

Popping `left` first and doing `left-right` reverses operands and flips the sign. For example, `PUSH 10; PUSH 3; SUB` must evaluate to **7**, not −7. In `compile_expression`, emit the left subtree, then the right subtree, then `SUB`. Also verify **at least two items exist on the stack** before popping.

### Exercise 4 — Catching Invalid Bytecode

**Prompt:** What happens if the VM receives `[("ADD", None)]` or `[("PUSH", 5), ("PUSH", 7)]`?

**Answer:** The first **lacks two operands** and must raise an error; the second finishes with **two items** on the stack, violating the contract that an expression yields one result. Production VMs use verifiers to check stack discipline and control flow pre-run, yet verifiers **never replace** runtime checks or business-logic verification.

### Exercise 5 — Explaining C Compilation Steps Accurately

**Prompt:** Given `hello.c` and `cc hello.c -o hello`, explain the roles of compile, link, load, and execute. Will `hello` necessarily run on every CPU/OS?

**Hint:** The compiler driver orchestrates **compiling source to object code**, linking symbols/libraries into an executable; when launched, the OS **loads** it and the CPU executes machine instructions. The binary depends on **ISA, ABI, OS, and libraries**; "written in C" does not make a compiled binary portable across platforms.

### Exercise 6 — Why Does Compiled Java Still JIT?

**Prompt:** A student says: "`javac` already compiled to `.class`, so the JVM has no reason to JIT." Refute this.

**Answer:** `javac` produces **Java bytecode**, not native machine instructions for the host CPU. The JVM can interpret bytecode or **JIT** hot paths into native code, leveraging runtime profiles and removing dispatch overhead. These are **two compilation stages with different targets and timing**.

### Exercise 7 — Computing the JIT Break-Even Point

**Prompt:** Code runs in an interpreter at \(8\ \mu s\) per call. JIT code takes \(3\ \mu s\) per call; JIT compilation costs 50 ms. Assuming JIT happens immediately (\(h=0\)) and ignoring other overhead, how many calls are needed for JIT to **strictly save total time**?

**Solution:**

\[
N>\frac{50{,}000}{8-3}=10{,}000.
\]

For **strictly less time**, the minimum integer call count is **10,001**. At exactly 10,000 calls, both break even. If the runtime only JITs after 2,000 calls, the threshold rises to \(N>12{,}000\) assuming other costs remain fixed.

### Exercise 8 — Cold Start vs. Throughput

**Prompt:** Two systems produce identical correct outputs:

| Option | Startup per process | Time per request after startup |
| --- | ---: | ---: |
| A | 30 ms | 2 ms |
| B | 5 ms | 3 ms |

Suppose one process handles N requests **sequentially**, with no warm-up or extra I/O. For which N does A have lower total time than B?

**Solution:**

\[
30+2N<5+3N
\quad\Longleftrightarrow\quad N>25.
\]

A wins for **N ≥ 26**, B wins for **N ≤ 24**, and they tie at N = 25. This is an illustrative model: frequent process restarts or JIT warm-up alter total times.

### Exercise 9 — JIT Must Not Alter JavaScript Addition Semantics

**Prompt:** A JIT sees `combine(a,b)` always called with numbers and emits native integer addition. Later, code calls `combine("2",3)`. What invariant must hold?

**Hint:** under standard JavaScript semantics, the result must be `"23"`. The number-specialized fast path must include a **guard and fallback** instead of wrongly returning 5. Speculative optimizations are valid only when every path **honors language contracts**.

### Exercise 10 — What Is Wrong with This Benchmark?

**Prompt:** Person A runs a Python program reading and parsing 10 million CSV lines, timing from process launch until output finishes printing. Person B runs a C++ executable on **numbers already parsed in RAM**, timing only a warmed-up summation loop. B claims C++ beats Python "because of AOT".

**Hint:** the two measurements **are not comparable**: A includes startup, I/O, parsing, and summation; B measures only summation on prepared RAM data. Keep datasets, processing steps, outputs, timer boundaries, and environments aligned; then separate **algorithm, library, data layout, compiler, and runtime** effects. This test does not prove the claimed cause.

### Exercise 11 — Prioritizing Startup vs. Throughput

**Prompt:** A scale-to-zero serverless function receives one request, processes 3 ms, then shuts down. A long-lived server handles one million identical requests per hour. How should you evaluate AOT vs. JIT for each?

**Hint:** serverless emphasizes **cold start and single-invocation latency**; AOT or low-startup runtimes may excel. Long-lived servers **amortize JIT costs**, so measure throughput, RAM, P99, and response to shifting data shapes. Never pick solely from AOT/JIT labels; benchmark actual runtimes and workloads.

### Exercise 12 — Does a Bytecode VM Secure Data Automatically?

**Prompt:** A user plugin loads into a bytecode interpreter with host APIs to read files and make network calls. Does using bytecode instead of native plugins protect data?

**Answer:** No. If the host grants broad file and network APIs, plugins can still abuse them **through valid API calls**. Enforce **least privilege, sandboxing/isolation, CPU/RAM/time limits, module checks, and API controls**. A bytecode verifier checks structural constraints, not authorization policies.

### Exercise 13 — Is SQL "Compiled"?

**Prompt:** A DBMS parses SQL into a logical plan, optimizes to a physical plan, then runs operators built from precompiled native engine code. Can we say SQL was compiled? Can we say the DB JIT-compiled the query into machine code?

**Hint:** translating SQL to an execution plan can be called **query compilation/optimization** in the sense of representation lowering. Yet there is no basis to claim it **JIT-emitted new machine code**: the engine may simply be **interpreting/executing a plan** over existing native operators. Check whether the engine actually performs runtime code generation.

### Exercise 14 — Same Language, Two Implementations

**Prompt:** Language X has both an AOT native compiler and an AST interpreter. Can both be correct? When could outputs diverge?

**Hint:** if both conform to X's specification, they should yield **identical promised behavior** on valid inputs. Outputs diverge only on undefined/implementation-defined behavior, resource limits, runtime faults, or implementation bugs. Being "compiled" does not invent new semantics for X.

### Exercise 15 — AOT Does Not Eliminate the Runtime

**Prompt:** An AOT binary uses a TLS library, garbage collector, and log file I/O. Someone claims "there is no runtime anymore because it is native". Point out what is missing.

**Hint:** native code still relies on **runtime libraries**, memory managers/GC, dynamic loaders, TLS implementations, and OS syscalls. AOT decides **when code is generated**, without removing runtime libraries and services needed at execution time.

### Exercise 16 — Designing a Benchmark Report

**Prompt:** Plan a comparison between an app running on a bytecode interpreter and the same app JIT-optimized. Describe the experiment design only.

**Hint:** specify compiler/runtime versions, CPU/OS, datasets, algorithms, and reference outputs. Measure **startup**, **warm-up**, **throughput**, **P50/P95/P99**, **compiler CPU**, **RAM/code cache**, and error counts. Run multiple trials with **stable and mixed data types**, logging deopts if observable. Report both short and long runs to isolate where JIT amortization kicks in.

### 18.1. Quick Self-Check Questions

**1. Does compilation always emit native machine code?**  
No. It can emit bytecode, IR, or another target form.

**2. Can a program compiled to bytecode still be interpreted?**  
Yes. A runtime can fetch and execute each bytecode opcode sequentially.

**3. What is the core difference between AOT and JIT?**  
**When target code generation occurs** relative to the execution phase being examined.

**4. Must a JIT wait for a function to become "hot" before compiling?**  
No. Some pipelines JIT on first method invocation; hotness-based tiering is a common strategy, not the definition of JIT.

**5. Why do JITs need guards and deoptimization?**  
To ensure code specialized under runtime assumptions never violates language semantics when inputs or conditions change.

**6. Does Python ever compile code?**  
Yes. Standard CPython compiles source into bytecode/code objects before runtime executes them.

**7. Are Java `.class` files native CPU machine code?**  
No. They normally contain JVM bytecode, which the runtime may interpret, JIT, or AOT-compile.

**8. Does a compiled binary automatically run on every OS?**  
No. It depends on ISA, ABI, OS, libraries, and executable format.

**9. Does static typing imply AOT compilation?**  
No. Static/dynamic typing is an orthogonal axis to AOT/JIT.

**10. Does JIT make a program faster on its very first call?**  
Not guaranteed. Compilation, warm-up, and runtime setup may outweigh early gains.

**11. Does interpretation guarantee safety against untrusted code?**  
No. Sandboxing, access control, and resource limits are needed per threat model.

**12. What must be measured when comparing AOT vs. JIT for a service?**  
At minimum, clearly separate build/startup/warm-up/run boundaries, verify correctness, and measure throughput, percentile latencies, and memory under realistic workloads.

### 18.2. Summary Diagram of Execution Paths

~~~mermaid
flowchart TD
    A["Source code"] --> B["Parser / AST / IR"]
    B --> C["AOT compiler → native"]
    B --> D["Compiler → bytecode"]
    B --> E["AST interpreter"]
    C --> Z["CPU executes native code"]
    D --> F["Bytecode VM / interpreter"]
    D --> G["JIT compiler → native"]
    F --> H["Profiling / hot code"]
    H --> G
    G --> Z
    E --> I["CPU runs interpreter's native code"]
    F --> I
~~~

This diagram aggregates **architectural options** across different pipelines; it does not imply one program traverses every branch. AOT to bytecode and JIT from bytecode frequently coexist; a simple interpreter can run without JIT; a native AOT executable can run without a compiler runtime.

### 18.3. Conclusion

**Compilation** transforms a program's representation; **interpretation** executes a representation via software; **AOT** and **JIT** describe when compilation occurs relative to execution. **Bytecode/IR**, **machine code**, and **runtimes** sit at distinct layers, making it impossible to divide languages cleanly into rigid "compiled" vs. "interpreted" boxes and deduce everything else from that label.

Modern systems routinely **combine** strategies: AOT-compiling source to bytecode, interpreting or running baseline code initially, JIT-optimizing hot paths, and falling back when speculative assumptions break. Conversely, native AOT prioritizes startup speed and predictable deployment while still depending on hardware, ABIs, and runtime services.

Sound engineering choices start not with **AOT/JIT** slogans, but with **correctness specifications, algorithms, data, and operational goals**. Measure **build, startup, warm-up, throughput, tail latency, RAM, and artifact size** separately; weigh portability, security, I/O, and OS constraints; then choose the pipeline delivering real value while preserving every behavioral promise.

Understanding these layers connects **programming languages** to **logic and correctness**, **algorithms and data structures**, **cost analysis**, and execution across **CPUs, virtual machines, operating systems, networks, and databases**. Well-engineered software does not merely "run"—it **executes with exact semantics, within the resource budget and environment it serves**.
