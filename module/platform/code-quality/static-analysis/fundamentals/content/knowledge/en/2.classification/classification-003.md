# Source Code, Bytecode, and Intermediate Representation Analysis

In Java static analysis, the same program can be viewed through **source code** (`.java`), **JVM bytecode** (`.class`), or an **intermediate representation** (IR) constructed by the analyzer. Each representation highlights different information and directly affects which rules can be implemented, warning accuracy, and analysis cost.

This lesson belongs to the **Classification** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The goal is to understand the path from Java syntax to control flow, data flow, and bug/security checks; thereby knowing how to choose tools, read warnings, and explain why two tools can produce different results on the same code snippet.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the contents and limitations of AST/semantic models from source code, JVM bytecode, and IR used for analysis.
2. Read simple examples at all three levels, recognizing conditional branches, method calls, and control-flow merge points.
3. Explain how CFG, data flow, and SSA support null checking, execution paths, and source–sink tracking of untrusted data.
4. Choose an appropriate approach for code-style, latent-bug, and security rules; evaluate the limitations of warnings.

## 1. Three Views of a Program

A common workflow:

```text
Source code (.java)
   │  parse + resolve symbol/type
   ▼
AST + semantic model ──────────► Direct analysis on source code
   │
   └── javac / compiler ───────► JVM bytecode (.class, .jar)
                                  │
                                  ├────────► Direct bytecode analysis
                                  │
                                  └── build CFG, IR, SSA, call graph
                                                │
                                                ▼
                                      Data-flow analysis,
                                      abstract interpretation, taint

AST + semantic model ──────► build CFG/IR ──────┘
```

The diagram illustrates **options**, not a mandatory pipeline: a tool can generate IR from source code or from bytecode. An AST is also an intermediate representation in the broad sense, and bytecode is an intermediate representation of Java compilation. In this lesson, **IR** is used in the narrow sense: an internal normalized form used by a tool to reason about control flow, values, and program state.

| View | Primary observation units | Highlighted information | Things to note |
|---|---|---|---|
| **Source code** | Tokens, AST, expressions, declarations, types, and symbols | Variable names, author-written structure, comments, exact source locations | Requires parsing and sometimes classpath/build info to resolve types and calls |
| **Bytecode** | Classes, fields, methods, JVM instructions, constant pool, jump targets | Compiled behavior, including library code or other JVM languages | Many source details are lost or transformed; source line mappings may be missing |
| **IR for analysis** | Basic blocks, CFG edges, assignments, def–use chains, SSA values | Explicit control and data relationships, convenient for reasoning | It is an abstract model; accuracy depends on how CFG, call graph, and tool assumptions are built |

Do not infer that a bytecode tool is always more accurate than a source-code tool, or that using SSA automatically catches every bug. **Rules, library models, interprocedural analysis, and branch-tracking precision** determine most of the outcome.

## 2. Analysis on Java Source Code

### From Text to a Meaningful Model

A source-code analyzer typically performs these steps:

1. **Lexing/parsing:** turns text into tokens and then into an **abstract syntax tree** (AST).
2. **Semantic resolution:** binds names to declarations (symbol resolution), determines types, selected overloads, and variable scopes; may require dependencies on the classpath.
3. **Rule application:** traverses the tree and matches structures; for complex bugs, additionally builds a CFG or runs data-flow analysis from the AST.
4. **Reporting:** attaches findings to files, lines/columns, and fixes recognizable to the developer.

Example:

```java
class Example {
    int total(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

The AST may contain nodes such as `MethodDeclaration`, `IfStatement`, `BinaryExpression`, `ReturnStatement`, and `MethodInvocation` (exact node names depend on the library). The type resolver knows `value` is `String` and `value.length()` is a call to `String.length()`. A syntactic rule can find an unbraced `if`; concluding that `return value.length()` is null-safe requires reasoning about **conditions and paths**, going beyond pure AST pattern matching.

**Strengths:** close to what the author wrote, error locations and suggested fixes are usually clear; well-suited for conventions, API misuse, comments/annotations, conditional structures, and certain compile-time bugs. **Limitations:** resolving a real Java program may require modules, dependencies, annotation-processor-generated code, and the exact build configuration. Looking only at text without type resolution easily confuses methods with the same name across different classes.

Typical tool groups include **Checkstyle** (conventions and source structure), **PMD** (source-code rules, including some deeper checks), and **Error Prone** (checks during Java compilation, leveraging `javac` semantics). Not every rule within these tools uses the same technique.

## 3. Analysis on JVM Bytecode

### What Does Bytecode Preserve and Lose?

After compilation, Java produces `.class` files containing class metadata, method signatures, the constant pool, and sequences of JVM instructions. The JVM is an **operand-stack-based** virtual machine: `aload` pushes a reference onto the stack, `invokevirtual` pops the receiver/arguments to invoke a method, and `ireturn` returns an integer. Branching structures appear as jump instructions like `ifeq` and `goto`.

Bytecode allows inspecting `.jar` libraries even without `.java` source, and reflects what the compiler actually generated: bridge/synthetic methods, generated code, initializers, and syntactic desugaring. However, local variable names and source line numbers remain only if corresponding debug attributes are present; comments are generally lost, and generics undergo **type erasure** at the JVM descriptor level, although partial generic information may remain in the `Signature` attribute. Newer Java features can also compile into bytecode structures that look quite different from the original syntax.

For example, using an installed JDK and a class named `Example`:

```bash
javac -g Example.java
javap -c -l -p Example
```

`-c` prints bytecode instructions, `-l` prints line number and local variable tables if present, and `-p` shows non-public members as well. The output is a **disassembly of compiled bytecode**, not a decompilation that preserves source structure.

A bytecode analyzer can construct jump edges from instruction offsets, simulate the operand stack, track local variable slots, and resolve calls. It still needs the classpath or assumptions about missing classes for reliable interprocedural analysis. **SpotBugs** is an example of a tool that detects bug patterns in Java bytecode; **ASM** is a library for reading/transforming class files, commonly used to build tools rather than being a complete bug-rule suite itself.

### Common Pitfalls When Reading Bytecode Warnings

- **Reported line does not match the source expression:** one Java line can compile to many instructions; generated code may have no corresponding source line.
- **Author intent is not fully visible:** local names and source comments may be lost, so messages focus on methods, fields, and opcodes.
- **Not limited to handwritten Java:** Kotlin/Scala or tool-generated code also produces JVM bytecode; bytecode analysis sees all those compiled structures as well.
- **Not the same as running the program:** reading `.class` files and reasoning statically differs from attaching a runtime agent, instrumenting bytecode, or observing a live application.

## 4. Intermediate Representation: CFG, Three-Address Code, and SSA

Running deep checks directly on an AST or the JVM operand stack is often complex. Tools therefore translate the program into an IR so assignments, branches, and dependencies become explicit.

### Control-Flow Graph (CFG)

A **basic block** is a sequence of instructions with a single entry point and a single normal control exit. A **CFG** connects blocks with feasible execution edges: true/false branches, jumps to other blocks, returns; if detailed enough, it also includes exception edges. For instance:

```text
          [B0: check normalize]
                   /       \
               true         false
                |             |
       [B1: call trim()]    [B2: keep raw]
                \             /
                 [B3: call length()]
                           |
                        [Return]
```

The CFG answers **"which statements can be reached from which statements?"**, but by itself does not answer **"can the value there be null?"**. That second question requires data-flow analysis.

### Three-Address Code and SSA

**Three-address code** breaks complex expressions into simple assignment steps like `t1 = call trim(raw)` or `t2 = length(value)`. **Static single assignment** (SSA) requires every variable version to be assigned exactly once. When two branches assign different values and then merge, SSA represents the selection using a **φ (phi)** function: choosing the value coming from whichever control-flow branch was actually taken.

SSA makes **definition → use** (def–use) relationships explicit, simplifying constant propagation, nullness analysis, or taint analysis. Not all tools use SSA; some use stack IR, register IR, augmented ASTs, or specialized representations. **Converting to SSA does not automatically guarantee path-sensitive analysis**: branch conditions still must be tracked/recovered to rule out infeasible paths.

### Abstract Data Running on IR

For example, a null check can assign each value a state in the domain `{NULL, NON_NULL, MAYBE_NULL}`. Checking `x == null` narrows the state separately along each branch; a `join` operation at merge points combines incoming states. A loop typically requires iterating to a **fixpoint**; large-scale analyses may use approximation techniques to ensure convergence.

Similarly, **taint** analysis marks data originating from untrusted sources and tracks it across assignments, branches, and calls to a dangerous **sink**, such as an unparameterized string-concatenated SQL query. Accuracy depends on models for sanitizers, libraries, dynamic calls, and how paths are combined. These principles apply regardless of whether the initial IR was built from AST or bytecode.

## 5. Walking Through a Java Example

Consider the following method:

```java
static int lengthOf(String raw, boolean normalize) {
    String value = raw;
    if (normalize) {
        value = raw.trim();
    }
    return value.length();
}
```

At the **source code** level, we see an `if`, two assignments to `value`, and two method calls. No input contract here guarantees `raw != null`.

The **illustrative bytecode** below shows only the main structure (omitting instruction offsets and constant pool details; exact instructions can vary by compiler):

```text
aload_0                 ; push raw onto stack
astore_2                ; value = raw
iload_1                 ; push normalize onto stack
ifeq L_join             ; if false, skip trim
aload_0
invokevirtual String.trim:()Ljava/lang/String;
astore_2                ; value = result of trim
L_join:
aload_2
invokevirtual String.length:()I
ireturn
```

Converted to **SSA pseudocode**:

```text
B0:
  v0 = raw
  if normalize goto B1 else B2

B1:
  v1 = call String.trim(v0)   // may throw NPE if v0 == null
  goto B3

B2:
  v2 = v0
  goto B3

B3:
  v3 = phi(B1: v1, B2: v2)
  result = call String.length(v3) // may throw NPE if v3 == null
  return result
```

Here, the notation `call String.trim(v0)` is a simplified IR for a call with a receiver; in the real JVM, the receiver sits on the operand stack during the call. `phi` is not a JVM bytecode instruction, but a value-selection operation introduced by the tool into the IR at merge points.

| Path | Input | What can happen |
|---|---|---|
| `normalize = true` | `raw = null` | `raw.trim()` throws `NullPointerException` before reaching `length()` |
| `normalize = false` | `raw = null` | `value` remains null; `value.length()` throws `NullPointerException` |
| Either branch | `raw != null` | Calls operate on a valid string; method returns the corresponding length |

The fix depends on the intended contract. If **null means an empty string**, handle it directly at entry:

```java
static int lengthOf(String raw, boolean normalize) {
    if (raw == null) {
        return 0;
    }
    String value = normalize ? raw.trim() : raw;
    return value.length();
}
```

If `null` is a caller error, you can enforce `Objects.requireNonNull(raw, "raw")` at the start of the method to fail fast and clearly; that **asserts an input contract**, rather than accepting null values. AST analysis can recognize the guard, and CFG/IR analysis can deduce `raw` is non-null along subsequent branches. A rule that merely searches for the pattern `x.length()` cannot reliably distinguish the two versions.

## 6. Choosing the Analysis View by Problem Type

| Need | Suitable starting view | Rationale and limitations |
|---|---|---|
| Naming, imports, formatting, syntactic structure | Source code / AST | Needs to see how the developer wrote the code; bytecode usually drops these details |
| Detecting API misuse during compilation | Source code + types/symbols | Has type context, overload resolution, and fix locations; requires proper compilation environment |
| Scanning libraries with only `.class`/`.jar` | Bytecode | Can analyze compiled artifacts without source; needs dependencies to understand calls |
| Null dereferences, dead branches, unclosed resources | CFG + data-flow analysis on source IR or bytecode IR | Must consider paths and state; calls with unknown behavior reduce certainty |
| Untrusted data flowing to SQL/command sinks | IR + taint/interprocedural analysis | Needs sources, sinks, sanitizers, and cross-method models; cannot just grep for API names |
| Bugs introduced by the compiler or generated classes | Bytecode and/or comparing two levels | Bytecode shows what was actually generated, but lacks author context |

In the Java ecosystem, **SpotBugs** is typically placed after compilation to scan class files; **PMD/Checkstyle** primarily inspect source code; **Error Prone** runs inside `javac`. Frameworks such as **Soot** and **WALA** provide program representations and analysis infrastructure for building complex checks. These are **examples of starting points**, not rigid rules locking each product into a single box.

When integrating tools into the IDE/build/CI, verify **when they run** and **their input data**: source-based tools should run with the right source sets and classpath; bytecode tools must be given compiled classes and required dependencies. A warning appearing only in CI and not in the IDE can stem from differing JDKs, classpaths, generated code, or rule versions—even before considering false positives.

## 7. Reading Results and Recognizing Limitations

When facing a SAST warning, verify in order:

1. **What is the input?** Does the rule run on `.java`, `.class`, or an IR built from them? Are dependencies, generated code, and annotations complete?
2. **What is the reported location?** Does the source line map accurately to the instruction? Are there bridge/synthetic methods or transformed code?
3. **What level is the evidence?** Is it just a syntactic pattern match, or has it resolved types, paths, data state, and cross-method calls?
4. **What are the conditions for the bug to occur?** Can the variable actually be null, or is it merely marked unknown? Is there a guard or sanitizer the tool's model missed?
5. **How should it be handled?** If the bug is feasible, fix the contract and re-test; if it is a false positive, record clear evidence about the path/condition, configuration, or missing model before suppressing.

For example, a null warning at `value.length()` in the first version is reasonable if callers are allowed to pass null. Conversely, the same warning in the version that checks `raw == null` and returns early may indicate the analyzer failed to track the condition or build the CFG properly. **A questionable warning is not automatically a false positive:** you must prove the faulty path cannot occur under realistic input assumptions.

For security warnings, you must also check whether the data source is genuinely untrusted, whether the path to the sink is feasible, and whether sanitization or type constraints take effect on the **exact path**. Knowing whether an analyzer uses source, bytecode, or IR explains gaps, but does not replace inspecting each finding's evidence.

## 8. Self-Check Questions

1. Why should a rule forbidding wildcard imports check source/AST instead of bytecode?
2. If you only have a library's `.jar`, what information can you inspect to analyze defects, and what source details risk being lost?
3. In the `lengthOf` example, which value does `phi` select when `normalize = false`? Is it a JVM instruction?
4. Is a CFG without data-flow analysis enough to assert that the `length()` call is null-safe? Why or why not?
5. Why can two null-detection tools report different numbers of warnings even when scanning the same project?

**Suggested answers:** (1) `import` is a syntactic detail not preserved as-is in class files; (2) you can read instructions, methods, fields, and retained metadata, but comments are missing and variable names/source lines may be missing; (3) the value from branch `B2`, and `phi` exists only in IR; (4) no, null state must be tracked along the edges; (5) they differ in representation, classpath, rules, library models, path sensitivity, and configuration.

**Key takeaways:** source code reflects intent and syntax, bytecode reflects the compiled program, and IR makes control/data relationships easier to reason about. In a practical Java analyzer, these levels are often **combined** to both detect defects on a solid basis and report actionable fix locations.
