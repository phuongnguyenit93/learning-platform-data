# Code Editors, IDEs, Compilers, and Debuggers

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish the roles of a **code editor**, an **integrated development environment (IDE)**, a **compiler**, and a **debugger**.
2. Describe the flow from source code to a runnable program: saving files, parsing code, compiling, linking, loading, and executing; explain the differences among ahead-of-time compilation, interpretation, and just-in-time (JIT) compilation.
3. Read compiler error messages and distinguish syntax errors, type errors, linker errors, runtime errors, and logic errors.
4. Use breakpoints, stepping, the call stack, and watch variables to investigate program behavior.
5. Establish a repeatable workflow with appropriate tools, explicit configuration, testing, and environment version management.

This lesson belongs to the **Tools and Environments** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. The topic connects concepts of algorithms, data representation, memory, operating systems, and program structure with the tools programmers use every day.

## 1. How does a program go from an idea to execution?

Imagine needing to write a program to find the maximum value in a sequence of numbers. The programmer writes code into a file; build tools check and transform the code into an executable form; the operating system loads the program; if the result is wrong, the programmer must investigate which statements the program executed and how the data changed.

~~~mermaid
flowchart TD
    A[Idea / requirements] --> B[Write code in an editor or IDE]
    B --> C[Save source code]
    C --> D{Execution model}
    D -->|Ahead-of-time compiled language| E[Compiler and linker]
    D -->|Runtime / interpreter / JIT| F[Language execution system]
    E --> G[Program runs]
    F --> G
    G --> H{Result correct?}
    H -->|Yes| I[Test, package, deploy]
    H -->|No| J[Debugger, logs, tests]
    J --> B
~~~

This is a general model; a compiler may generate intermediate code or bytecode, a runtime may further JIT-compile it, and an IDE may integrate all of these tools into a single interface. What matters is understanding **roles**, rather than confusing one software product with every step of the lifecycle.

| Component | Question it answers | Typical output |
|---|---|---|
| **Code editor** | How to type, view, and edit code conveniently? | Source code files. |
| **IDE** | How to organize writing, building, running, testing, and debugging in one workflow? | Workspace and integrated actions. |
| **Compiler** | How to analyze, check, and translate code from a source language to a target form? | Machine code, object files, bytecode, or intermediate representation. |
| **Linker** | How to combine program units and libraries into a linked output? | Executable file or library. |
| **Debugger** | Which execution path did the program take, what do variables hold, and why is the result wrong? | Runtime state information, not an automatic bug fix. |

An **editor does not turn code into a program by itself**. An **IDE is not synonymous with a compiler**: an IDE typically invokes an installed or bundled compiler, interpreter, build system, or debugger. A **compiler does not guarantee a correct algorithm**: a program that compiles cleanly can still compute the wrong answer.

## 2. Code editors: working with structured text

In essence, source code is text written according to the syntax of a programming language. You could use a plain text editor to write code, but a **code editor** adds many aids to reduce mistakes and speed up reading and editing.

### 2.1. Basic features

- **Syntax highlighting:** colors keywords, strings, comments, numbers, and delimiters to quickly recognize structure.
- **Indentation and formatting:** aligns indentation and formats code consistently; especially useful in languages with blocks or significant whitespace.
- **Find, replace, multiple cursors:** performs repetitive edits within a file or across an entire project.
- **Navigation:** go to definition, find references, list symbols, or switch between files.
- **Autocomplete and diagnostics:** suggests function names and parameters, and warns of errors as you type.
- **Refactoring:** renames a symbol across multiple files or extracts functions based on semantic analysis, unlike plain text search-and-replace.
- **Integrated terminal and Git:** runs commands, views changes, and compares revisions in the same interface.

Example:

~~~python
def area_rectangle(width: float, height: float) -> float:
    return width * height

print(area_rectangle(4, 3))
~~~

An editor can color `def` and `return`, suggest the name `area_rectangle`, or report an error when a `:` is missing. However, the depth of understanding of the program's meaning depends on language support and accompanying analysis tools.

### 2.2. How does an editor understand a language?

There are multiple levels of support:

1. **Lexical recognition:** highlights text based on character patterns or grammar rules.
2. **Syntax parsing:** builds a structural tree of the program, helping identify blocks and symbols.
3. **Semantic analysis:** knows which declaration a variable name refers to, infers types, and detects certain inconsistencies.

Many editors communicate with a **language server** via the *Language Server Protocol (LSP)*. A language server can provide diagnostics, suggestions, go-to-definition, and rename operations. It is a code-analysis service; it is not necessarily the compiler used to produce the final release build.

### 2.3. Small details that directly affect the program

**File names and directory structure:** a project can contain source code, config files, test code, assets, and build outputs. Saving a file in the wrong place, running from another directory, or referencing an incorrect relative path can cause errors.

**Encoding and line endings:** UTF-8 represents Vietnamese text; operating systems and Git may use different line-ending conventions (LF and CRLF). Good tools usually detect and allow adjusting these, whereas changing line endings in bulk can introduce unnecessary diffs in Git.

**Auto-save:** an editor may show new content on screen while the running program was built from an earlier saved version. When results are puzzling, check saved files, run configuration, and the execution path.

**Extensions:** extensions can execute code and may be granted access to files, networks, or terminals. Only install from trusted sources and pay attention to the permissions an extension requests.

## 3. IDEs: connecting multiple tools into one environment

An **Integrated Development Environment (IDE)** typically provides an editor, project manager, code navigation, build/run configurations, testing, debugger integration, and other development tools within a single application.

Common product examples include Visual Studio, IntelliJ IDEA, PyCharm, and Eclipse; Visual Studio Code is an editor with an extension ecosystem that can provide an IDE-like workflow when thoroughly configured. Product boundaries are not absolute: many editors are very powerful, while many IDEs still rely on external tools.

### 3.1. In which situations does an IDE help?

Suppose a project has 200 files, multiple libraries, test suites, and two run configurations:

- The IDE can **index code** to quickly locate where a function is declared and called.
- The IDE can manage **run/debug configurations**, including input files, arguments, environment variables, and working directory.
- The IDE can invoke the build system, run tests, and jump directly to the location of an error in the editor.
- The IDE can set breakpoints by clicking the line gutter, then display variables and the call stack.
- The IDE can leverage knowledge of project structure to support safer refactoring than plain text edits.

An IDE reduces manual steps, but does not replace understanding the program. When an IDE reports `build failed`, you must find out what tool command the IDE ran, the exact error, and which compiler version or dependency caused it.

### 3.2. Distinguishing workspace, project, and toolchain

| Concept | Role |
|---|---|
| **Workspace** | The working area opened by an editor/IDE; may contain one or more project folders. |
| **Project** | The unit of code and configuration used by the development system to organize building/running. |
| **Toolchain** | A set of tools such as compiler, assembler, linker, debugger, runtime, and related libraries. |
| **Build system** | Defines build steps, dependency order, and how tools are invoked; e.g., Make, CMake, Gradle, or MSBuild depending on language. |
| **SDK** | A set of libraries, tools, and documentation for developing for a platform or API. |
| **Runtime** | The environment providing execution capabilities needed when a program runs, such as a language virtual machine or system libraries. |

Many configuration errors happen because the IDE points to a different compiler version than the terminal; the project selects the wrong SDK; the build system uses a different working directory; or the machine has multiple runtime versions installed. In those cases, "the same code" can produce different build outcomes.

## 4. What steps does a compiler perform?

A **compiler** translates a program from a source language into a target form, usually across multiple stages. For a language like C, you can picture it as:

~~~mermaid
flowchart LR
    A[C source files] --> B[Preprocessing]
    B --> C[Syntax and semantic analysis]
    C --> D[Optimization and code generation]
    D --> E[Object files]
    E --> F[Linker + libraries]
    F --> G[Executable file]
    G --> H[OS loads and runs]
~~~

At each stage:

1. **Preprocessing:** expands directives such as `#include` and `#define` in C.
2. **Lexical/syntax analysis:** converts characters into tokens and then a syntax structure; checks statement grammar.
3. **Semantic analysis:** checks types, declarations, name usage, and language constraints.
4. **Intermediate representation / optimization / code generation:** chooses representations and translates to target code suited to the CPU architecture or execution environment.
5. **Linking:** resolves references across object files, libraries, and required symbols to produce the linked output.
6. **Loading and execution:** the operating system, loader, and runtime perform the work required for the program to start running.

These stages are a conceptual model, not a rigid formula for every language or compiler. A compiler may emit **bytecode** for a virtual machine rather than machine code; some stages may be combined, repeated, or handled at runtime.

### 4.1. How does compilation differ from interpretation?

| Execution approach | Typical examples | Key takeaway |
|---|---|---|
| **Ahead-of-time (AOT) compilation** | C, C++ in typical configurations | Produces target artifacts before running; may still require dynamic libraries and a runtime. |
| **Interpretation / runtime execution** | Standard Python (CPython) | Source code is typically compiled to bytecode and executed by a virtual machine; it does not simply read source lines directly in a naive sense. |
| **JIT compilation** | Java HotSpot, .NET in many configurations, modern JavaScript engines | The runtime can compile hot portions of code to machine code during execution to improve performance. |

Do not rigidly classify "language A is compiled, language B is interpreted." That is usually a property of the **implementation and runtime configuration**. A single language can have an interpreter, an AOT compiler, and a JIT compiler.

### 4.2. What can a compiler check and what can it not check?

A compiler can catch syntax errors, type mismatches, or missing declarations within the scope of the language and checking configuration. However:

- `int result = 0` is valid C code even if initializing with 0 breaks a maximum-finding algorithm.
- A program can compile cleanly yet divide by 0, access out-of-bounds memory, or misuse input data.
- A compiler can warn about certain potential defects, but warnings do not replace testing or requirements analysis.

Read the **first meaningful error message** and its location before fixing cascading errors. Later messages are sometimes just side effects of an earlier misplaced bracket or declaration.

## 5. An end-to-end example: valid code with a wrong algorithm

Requirement: find the maximum number in a **non-empty** array. Initial C code:

~~~c
#include <stddef.h>
#include <stdio.h>

int max_value(const int values[], size_t n) {
    int result = 0;  // Wrong when all elements are negative.

    for (size_t i = 0; i < n; ++i) {
        if (values[i] > result) {
            result = values[i];
        }
    }
    return result;
}

int main(void) {
    int numbers[] = {-8, -3, -5};
    size_t n = sizeof numbers / sizeof numbers[0];

    int actual = max_value(numbers, n);
    printf("Gia tri lon nhat: %d\n", actual);
    return actual == -3 ? 0 : 1;
}
~~~

The input `[-8, -3, -5]` has a maximum value of `-3`, yet the function returns `0`. The program **has no syntax errors**. The problem lies in the implicit assumption that the maximum value is at least 0.

### 5.1. Compiling and running from the terminal

With a compatible C compiler such as GCC or Clang installed and in `PATH`, save the code as `main.c` and run:

~~~sh
cc -std=c11 -Wall -Wextra -Wpedantic -g -O0 main.c -o demo
~~~

Meaning of options commonly supported by GCC/Clang:

| Option | Effect |
|---|---|
| `-std=c11` | Selects the C11 language standard. |
| `-Wall -Wextra -Wpedantic` | Enables useful warning groups; does not mean *every* possible warning is enabled. |
| `-g` | Adds debugging information into the build output. |
| `-O0` | Disables typical optimizations so following lines and variables is easier. |
| `-o demo` | Chooses the output file name; on Windows the tool may produce `demo.exe`. |

Run on Linux/macOS:

~~~sh
./demo
~~~

In PowerShell on Windows, if the output is `demo.exe`:

~~~powershell
.\demo.exe
~~~

Expected output:

~~~text
Gia tri lon nhat: 0
~~~

The program returns exit code `1` per the expression in `main` to indicate the check failed. Printing an incorrect answer **does not cause the compiler to report an error**.

Note: `cc` is a common command name on Unix environments and when an appropriate C toolchain is configured; Windows does not include this command by default. If using MSVC, compiler syntax and debugging tools differ. This is a **workflow** example and does not assume the tool is preinstalled on every machine.

### 5.2. Fixing the algorithm

Because the precondition is that the array has at least one element, initialize with the first element:

~~~c
int max_value(const int values[], size_t n) {
    // Precondition: values is valid and n >= 1.
    int result = values[0];

    for (size_t i = 1; i < n; ++i) {
        if (values[i] > result) {
            result = values[i];
        }
    }
    return result;
}
~~~

Now an all-negative array works too: `result` starts at `-8`, increases to `-3`, and stays unchanged when encountering `-5`.

The problem involves an additional design decision: if empty arrays are allowed, `values[0]` cannot be read. The API must specify how to report "no maximum value," such as returning a success/failure status via a parameter or result struct. Do not arbitrarily pick `0` as a default answer because 0 can also be a valid number.

## 6. Debuggers: observing a running program

A **debugger** lets you pause and resume a program at chosen points, inspect state, and trace control flow. Where supported, the debugger maps machine code addresses back to source files and line numbers using **debug symbols**.

### 6.1. Essential operations to know

| Feature | Purpose |
|---|---|
| **Breakpoint** | Pauses when execution reaches a location, e.g., a line inside `max_value`. |
| **Conditional breakpoint** | Pauses only when a condition is true, e.g., `i == 2`; depends on debugger/language support. |
| **Step over / Next** | Advances to the next step at the same call level; does not enter called functions in normal usage. |
| **Step into / Step** | Enters a called function to inspect statements inside when debug info and source are available. |
| **Step out / Finish** | Continues until the current function returns to its caller. |
| **Continue** | Resumes execution until another breakpoint, stop point, or program termination. |
| **Call stack / Backtrace** | Shows the chain of active function calls, their locations, and each call's context. |
| **Locals / Watch / Evaluate** | Inspects variables in the current frame, watches expressions, or evaluates expressions; note that some evaluations can cause side effects. |
| **Watchpoint / Data breakpoint** | Pauses when a watched memory region or value is accessed/modified, depending on platform support. |

A **breakpoint** is not a program fix; it merely pauses execution for inspection. Running under a debugger can alter execution timing, especially for bugs involving threads or concurrency races.

### 6.2. Tracing the `max_value` bug

If the program is built with GCC/Clang using `-g -O0` and a compatible GDB is installed, you can start with:

~~~sh
gdb ./demo
~~~

In GDB, basic commands:

~~~text
(gdb) break max_value
(gdb) run
(gdb) next
(gdb) print n
(gdb) print result
(gdb) print values[0]
(gdb) next
(gdb) print result
(gdb) backtrace
(gdb) continue
(gdb) quit
~~~

`next` executes one source-level line or statement; you may need to repeat `next` or set a breakpoint directly on the `if` line to follow each loop iteration. Stopping points and variable display depend on the compiler and debugger.

What to observe:

1. Enter `max_value` with the array of three negative numbers.
2. After the initialization statement runs, `result` equals **0**.
3. The condition `values[i] > result` is false for every negative number.
4. No iteration updates `result`; the function returns **0**.

Thus there is sufficient evidence to conclude the bug lies in the **initial value**, not in `printf`, `main`, or the compiler.

In an IDE, these steps typically correspond to clicking the margin next to a line to place a breakpoint, pressing *Start Debugging*, *Step Over*, and inspecting the *Variables* and *Call Stack* panels. Tools may use a protocol such as the **Debug Adapter Protocol (DAP)** to connect the editor UI to a backend debugger; DAP is not a compiler.

### 6.3. Reading the call stack

Example:

~~~text
main()
  -> process_request()
      -> compute_total()
          -> read_item()
~~~

When paused inside `read_item`, the call stack shows **who called it**, from where, and with which arguments. Many bugs originate from data passed by a caller rather than the line where execution happened to stop.

Further distinctions:

- **Stack frame:** the context of a specific function call; may contain parameters, local variables, and the return address.
- **Heap:** dynamically allocated memory with a lifetime independent of stack frames; a pointer in a frame can reference data on the heap.
- **Variable scope:** the visibility range of a variable name according to language rules; some variables appear "unavailable" in a debugger due to scope, optimization, or missing debug symbols.

Understanding program structure and memory models is essential when investigating pointer errors, `null` references, array accesses, or destroyed objects.

## 7. Classifying errors to pick the right tool

| Error category | Example | Symptoms | Useful tools |
|---|---|---|---|
| **Syntax** | Missing `;` in C or `:` in Python | Parser reports an error before or at runtime | Editor diagnostics, compiler/interpreter. |
| **Type / static semantics** | Calling a function with an incompatible argument type | Compiler or type checker reports an error | Compiler, static analyzer, type checker. |
| **Linking** | Function declared but missing definition to link | `undefined reference` or equivalent symbol error | Linker, build config, library manager. |
| **Runtime** | Division by 0; invalid memory access | Exception, crash, invalid result, or undefined behavior | Debugger, logs, sanitizers, tests. |
| **Logic** | Max function returns 0 for an all-negative array | Runs normally but yields wrong answer | Case-based tests, debugger, invariant checks. |
| **Environment** | Wrong SDK version, missing DLL/shared library, wrong `PATH` | Works on one machine, fails on another | Terminal, runtime configuration, dependency management. |
| **Performance** | High latency, excessive CPU usage | Program is correct but slow | Profiler, benchmark, tracing; a debugger only helps partially. |

An error reported at a given line **does not necessarily have its root cause on that line**. For instance, a loader reporting a missing library at runtime is an environment/dependency error, distinct from a compiler error analyzing source code.

For memory errors in C/C++, runtime error detectors such as AddressSanitizer or UndefinedBehaviorSanitizer (when supported by the compiler and platform) can provide additional evidence. They also do not replace data design and testing.

## 8. Practicing similarly with a runtime-based language: Python

Python lets us observe a different workflow. Save `example.py`:

~~~python
def average(values):
    return sum(values) / len(values)

print(average([2, 4, 6]))  # 4.0
print(average([]))         # ZeroDivisionError
~~~

Check syntax (without executing the program body):

~~~sh
python -m py_compile example.py
~~~

With CPython, this compiles the code to bytecode and may create files in a `__pycache__` directory. It catches syntax errors, but **does not** detect the division by 0 that occurs when executing the snippet.

Run under Python's standard debugger:

~~~sh
python -m pdb example.py
~~~

Some commands in `pdb` have names close to GDB:

~~~text
(Pdb) b average
(Pdb) c
(Pdb) p values
(Pdb) n
(Pdb) p len(values)
(Pdb) where
(Pdb) c
~~~

`b` sets a breakpoint, `c` continues, `n` steps to the next statement, `p` prints an expression, and `where` shows the call stack. On the second call to the function, `values` is `[]`, its length is 0, and division raises `ZeroDivisionError`. You can use `breakpoint()` in Python to insert a programmatic pause when debugging is appropriately configured.

This example shows that each environment has its own way of running and investigating, yet the **reasoning process** is the same: construct a minimal reproducing input, pause at the suspected location, inspect data, compare against preconditions, and fix the root cause.

## 9. A methodical debugging workflow

There is no need to guess blindly or edit many lines at once. A steady workflow:

### Step 1: Reproduce

Record the input, expected output, actual output, tool versions, operating system, and launch command. If the bug is intermittent, record load conditions, timing, threads, or triggering data.

Example:

~~~text
Input:  [-8, -3, -5]
Expect: -3
Actual: 0
Build:  cc -std=c11 -g -O0 main.c -o demo
~~~

### Step 2: Narrow the scope

Identify the error category. If the program fails to compile, read compiler errors first. If it computes the wrong value, write a minimal reproducing test and trace the data. If it fails on only one machine, check environment and dependencies.

### Step 3: Form a testable hypothesis

Example: "Initializing `result=0` prevents any negative element from replacing it." The hypothesis predicts what will be observed: the update condition is always false.

### Step 4: Verify with evidence

Use breakpoints, watch variables, logs, or tests to check the hypothesis. Favor actual observed values over guessing from reading code.

### Step 5: Fix the root cause and re-test

Fix the initialization, re-run the failing case, and add edge cases:

| Input | Expected result |
|---|---|
| `[7]` | `7` |
| `[-8, -3, -5]` | `-3` |
| `[0, 0]` | `0` |
| `[4, 10, 2]` | `10` |
| `[-2, -2]` | `-2` |

For empty input, instead of guessing an answer, clarify the function's contract. If the function only accepts non-empty arrays, that condition should be documented and checked at the data-entry boundary.

### Step 6: Prevent regression

Add a regression test reflecting the broken scenario. Keep the smallest input case that demonstrates the bug; do not test only one random dataset that "happens to work."

**A debugger aids observation; tests verify expected behavior repeatedly.** Seeing a variable hold the right value once in a debugger does not prove all cases are correct.

## 10. Common challenges when using a debugger

### 10.1. Debug builds and release builds are not identical

A debug configuration usually keeps extra symbols and limits optimizations for easier tracing. A release build may apply aggressive optimizations, eliminating, merging, or relocating variables; source statement order no longer corresponds directly to execution order.

When a debugger reports a variable as *optimized out* or stepping "jumps lines," that may be a consequence of optimization or missing debug symbols, not necessarily a debugger bug.

If a bug reproduces only in a release build, you may need to reproduce it with the **same optimization settings** while retaining appropriate symbols. Do not conclude that because a debug build works, the release build is guaranteed to work.

### 10.2. Multithreading and asynchronous execution

When multiple threads or asynchronous tasks access shared state, a breakpoint can alter execution ordering, causing a race bug to disappear or manifest differently (*timing-sensitive bug*).

Identify the paused thread, inspect each thread's call stack, collect timestamps and request IDs via logging/tracing, and use race-detection tools when appropriate. In asynchronous programs, the physical call stack does not always represent the full logical chain of tasks; follow the corresponding context or trace.

### 10.3. Remote debugging and security

In containers, virtual machines, or servers, code may run outside the machine where the editor is open. A **remote debugger** allows connecting to a target process or service, but authentication, authorization, and secure transport must be configured. Avoid leaving debug ports publicly exposed, because a debugger can inspect data and control the process.

Never log passwords, tokens, personal data, or private content into logs/debug snapshots. Before sharing debugger screenshots, inspect the variables pane and connection details.

### 10.4. Bugs that occur only in production-like environments

Some bugs depend on the operating system, CPU architecture, locale, time zone, paths, permissions, libraries, network speed, or production data. In those cases, create a sanitized reproducing dataset, compare configurations, and measure systematically; avoid changing code merely to mask an misunderstood environment difference.

## 11. Building a repeatable development environment

A single "works on my machine" does not guarantee teammates can run it too. Explicitly specify:

1. **Language and runtime/compiler versions**, e.g., a compiler supporting C11 or the Python version the project requires.
2. **Dependencies and versions**, including libraries, SDKs, build packages, and version locking.
3. **Build, test, and run commands**, which should be runnable from the terminal or CI rather than relying exclusively on IDE buttons.
4. **Environment variables and permissions**, e.g., tool paths and config files; access accounts must be managed securely.
5. **Debug/release configurations**, output files, working directory, and target architecture.
6. **Result verification**, including unit tests, integration tests, code formatting, or static analysis where appropriate.

### 11.1. Terminal and executable paths

Before concluding a compiler is broken, confirm the tool is installed and invoked from the right environment. Reference commands, depending on the system:

~~~sh
cc --version
python --version
~~~

These only work when the corresponding command is installed and found in `PATH`. On Windows PowerShell, `Get-Command cc` or `Get-Command python` can help determine where a command resolves; on Unix environments, `command -v cc` or `command -v python` is commonly used.

The `PATH` variable holds directories searched when invoking a command by name; it is not the directory containing source code. The **current working directory** affects relative paths to data files, configuration, and output files. IDEs and terminals may choose different working directories, so inspect run configurations.

### 11.2. Build systems and dependency control

For a single C file, calling `cc` directly is enough for demonstration. For projects with multiple files:

- A build system tracks which files depend on which, which tools to invoke, and when to rebuild.
- A package manager helps declare and fetch needed libraries; lockfiles help reproduce the dependency set.
- CI can run builds and tests automatically in a declared environment to catch errors before integrating changes.

This connects to the concept of a **dependency graph** in computer science: if file B depends on A, changing A may require rebuilding B. Build tools perform this work rather than programmers running each command manually from memory.

## 12. Choosing tools for the task

No single choice is best for all projects.

| Situation | Key criteria | Recommended direction |
|---|---|---|
| Exercise with a few files | Minimal setup, fast feedback, learning basic commands | Editor + terminal + compiler/interpreter. |
| Large project, multiple languages and files | Navigation, refactoring, testing, build management | IDE or editor configured with language servers and build tools. |
| App tied to a specialized framework/SDK | Templates, emulators, integrated debugger, SDK management | Environment/IDE well supported by the platform. |
| Hard-to-reproduce runtime bugs | Call stack, breakpoints, logging, tracing, remote debugging | Platform-appropriate debugger combined with logs/tests. |
| Analyzing a slow program | CPU, memory, I/O, load patterns | Profiler and benchmarks before optimizing. |
| Multi-member team | Repeatability, consistent formatting, clear dependencies | Shared build/test commands, CI, shareable config. |

Questions to ask when choosing a tool: Does it support the target language and platform? Can it use the project's compiler/debugger? Is the build easy to reproduce outside the IDE? Does it support repetitive workflows? Are the learning and maintenance costs reasonable?

## 13. Self-practice exercises

**Exercise 1 — Classifying tools.** You open a C file in an editor, write a function, click *Build* in an IDE, and watch the program pause at a breakpoint. Identify the component primarily responsible for editing text, translating code, linking, and observing running variables.

**Suggested answer:** the editor edits text; the compiler analyzes/translates code; the linker combines object files and libraries; the debugger controls and observes the program; the IDE coordinates these operations.

**Exercise 2 — Finding a logic bug.** With the initial `max_value` code, try `[1, 2, 3]`, `[-1, -2, -3]`, and `[0]`. Which case reveals the bug? Can the compiler reliably warn about this logic bug?

**Suggested answer:** the all-negative case wrongly returns 0; the remaining cases are right in this example. A compiler is not obligated to prove an algorithm meets every requirement; tests and logical analysis are needed.

**Exercise 3 — Setting deliberate breakpoints.** With the array `[-8, -3, -5]`, pause after initializing `result`, after the first loop iteration, and just before `return`. Record `result` and `i` while they are in scope.

**Hint:** check that `result` remains 0 in the buggy version; after fixing, the sequence of updated values should be -8, -3, -3.

**Exercise 4 — Distinguishing error types.** One project reports "library not found" during linking; another builds successfully but fails when reading a relative file in the terminal. Where should you investigate each error?

**Suggested answer:** for the first error, inspect linker config, dependencies, and library paths; for the second, inspect the working directory, file paths, and runtime access permissions.

**Exercise 5 — Consistent environments.** Why can opening the same source code on two machines produce different behavior?

**Suggested answer:** compiler/runtime versions, operating systems, CPU architectures, dependencies, flags, configurations, and input data may differ; lock key parameters and reproduce with explicit commands.

## 14. Takeaways

- **Editors** help write and navigate code; **IDEs** integrate the development workflow; **compilers** translate code and catch a class of errors; **debuggers** help observe execution to identify root causes.
- Execution flows have variants: compilers can produce machine code or bytecode, runtimes can interpret or use JIT; linkers and loaders have distinct roles.
- **Successful compilation does not prove the result is right.** Test edge cases and use a debugger to inspect actual runtime state.
- Know how to reproduce a bug with **specific inputs, launch commands, and configuration**, then form hypotheses, test them, and fix the root cause.
- A repeatable development environment reduces machine-to-machine discrepancies and supports teamwork, CI, and long-term maintenance.

### Glossary

| Term | Meaning |
|---|---|
| Code editor | A text editor with features supporting syntax and code manipulation. |
| IDE | An environment integrating writing, building, running, testing, and debugging steps. |
| Compiler | A tool that analyzes and transforms source code into a target form. |
| Linker | A tool that combines program units and resolves symbol references. |
| Runtime / interpreter | A component providing the execution environment and mechanism for running code at runtime. |
| JIT | Compiling parts of code while the program is running. |
| Toolchain | A collection of tools used to build and execute software. |
| Build system | A tool that organizes build steps and dependency relationships. |
| Breakpoint | An intentional pause point to inspect execution state. |
| Step over / into / out | Stepping past a call, entering a call, or exiting the current function. |
| Call stack | The chain of active function calls at the point of observation. |
| Debug symbols | Information mapping executable code back to symbol names, files, and source lines. |
| LSP / DAP | Protocols supporting language-analysis features / connecting debugging UIs. |
| Reproducible build | The ability to repeat a build process with controlled inputs and environment. |
