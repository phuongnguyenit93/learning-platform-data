# Java Bytecode and Mapping Back to Source Locations

## Learning Objectives

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, static analysis can operate on Java source code or compiled bytecode. Many warnings are detected at the bytecode level, yet developers have to fix them in `.java` files. Therefore, it is essential to understand how bytecode represents a program and how tools recover the **file, method, and source line**.

After this lesson, you can:

1. Distinguish Java source, class file, bytecode, instruction offset, and debug metadata.
2. Read the basic sections of `javap -c -l` output, especially `Code`, `LineNumberTable`, and `LocalVariableTable`.
3. Trace a warning from a bytecode instruction to the corresponding location in a Java file while understanding mapping limitations.
4. Explain why warning locations drift or lose details when code is generated, transformed, obfuscated, packaged, or compiled without debug metadata.
5. Outline steps to verify matching artifacts and sources across IDEs, builds, and CI to cut warning triage time.

## 1. Three layers to distinguish

A Java program typically passes through the following pipeline:

```mermaid
flowchart LR
    SRC[".java source code"] -->|javac / compiler| CLASS[".class file"]
    CLASS --> BC["Bytecode, constant pool, attributes"]
    BC -->|class loader and JVM| RUN["Execution / JIT"]
    BC -->|static analyzer| FIND["Warning at class, method, instruction"]
    CLASS -->|SourceFile / LineNumberTable| MAP["Location mapping"]
    MAP --> FIND
    FIND --> CODE["Cross-reference to .java source"]
```

| Component | What does it contain? | What is it used for? |
| --- | --- | --- |
| **Java source code** | Class, method, expression, variable, statement declarations, and comments | Authored, reviewed, and fixed by developers |
| **Class file (`.class`)** | Structured binary format: constant pool, field/method declarations, class and code attributes | Input for JVM class loading; also input for bytecode analyzers |
| **Bytecode** | Opcodes with operands, typically stored in the `Code` attribute of non-abstract methods | Describes operations on the operand stack, local variables, control flow, and calls |
| **Debug metadata** | E.g., `SourceFile`, `LineNumberTable`, `LocalVariableTable` | Helps tools, debuggers, and stack traces connect bytecode with source info |
| **Runtime behavior** | Instructions actually executed by the JVM under a specific environment and input set | Testing, monitoring, and reproducing bugs |

**Bytecode analysis is still static analysis** when a tool inspects `.class` structures to reason without running the application. Do not confuse bytecode with CPU machine code: the JVM may interpret or JIT-compile bytecode segments during execution.

## 2. What does bytecode represent?

Java bytecode runs on a **stack-based virtual machine**. Most opcodes pop values from or push values onto an **operand stack**; each method also has a **local variables** region indexed by *slot*. A `.class` file also contains a **constant pool** storing or referencing class names, method names, string constants, type descriptors, and related entries.

Representative instruction groups:

| Instruction | Simplified meaning | Role in static analysis |
| --- | --- | --- |
| `iload_0`, `istore_2` | Read/write an `int` variable at a local slot | Track parameter and variable values |
| `iadd`, `idiv` | Add/divide integers on the stack | Spot potential integer overflow or division by zero |
| `ifge`, `ifeq`, `goto` | Branch or jump to another instruction | Build control-flow graphs (CFG) |
| `getfield`, `putfield` | Read/write an object field | Track state, null dereference, and aliasing |
| `invokevirtual`, `invokestatic`, `invokeinterface` | Call a method with corresponding dispatch mechanism | Build call graphs and interprocedural data flow |
| `invokedynamic` | Call via a dynamic linkage site | Needs dedicated modeling, e.g., for lambdas or string concatenation |
| `new`, `dup`, `athrow` | Instantiate object, duplicate stack entry, throw exception | Track object allocation and exception paths |
| `ireturn`, `areturn`, `return` | Return a value or exit the method | Compute analysis results and post-call states |

Each opcode has a position measured as a **byte offset** in the method's code array; tools often call this *bytecode offset* or *program counter* (PC). For instance, `5: ifge 18` means the instruction starts at byte offset 5 and jumps to offset 18 when the condition holds; **5 is not a Java file line number**.

Bytecode also includes **method descriptors**: e.g., `(II)I` denotes a method taking two `int`s and returning one `int`. Descriptors help tools identify signatures at the JVM level, though they carry neither variable names nor full business contracts.

## 3. Example: from Java source to bytecode and source lines

Create `BytecodeMapDemo.java` with the contents below. Line numbers in the subsequent table count from the first line of this code block:

```java
public final class BytecodeMapDemo {
    public static int sumPositive(int a, int b) {
        int total = a + b;
        if (total < 0) {
            throw new IllegalArgumentException("negative");
        }
        return total;
    }
}
```

Compile with debug information for source file, lines, and local variables, then inspect bytecode:

```bash
javac -g:lines,source,vars BytecodeMapDemo.java
javap -c -l -p BytecodeMapDemo
```

The condensed illustrative output below captures the main idea; **constant pool indices and some details may vary by JDK/compiler**:

```text
public static int sumPositive(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: iadd
     3: istore_2
     4: iload_2
     5: ifge          18
     8: new           #7   // class java/lang/IllegalArgumentException
    11: dup
    12: ldc           #9   // String negative
    14: invokespecial #11  // IllegalArgumentException.<init>
    17: athrow
    18: iload_2
    19: ireturn

  LineNumberTable:
    line 3: 0
    line 4: 4
    line 5: 8
    line 7: 18

  LocalVariableTable:
    Start  Length  Slot  Name   Signature
        0      20     0  a      I
        0      20     1  b      I
        4      16     2  total  I
```

Interpreting the `Code` section:

1. At offsets **0–3**, the JVM loads `a`, loads `b`, adds them, and stores into slot 2 (`total`).
2. Offsets **4–5** check `total`: `ifge 18` jumps to offset 18 when `total >= 0`.
3. If `total < 0`, offsets **8–17** allocate and throw `IllegalArgumentException`.
4. Offsets **18–19** load `total` and return normally.

`LineNumberTable` shows which source line each starting offset corresponds to:

| Bytecode address (PC) | Assigned Java line | Java statement | Meaning |
| ---: | ---: | --- | --- |
| 0–3 | 3 | `int total = a + b;` | Load, add, store variable |
| 4–7 | 4 | `if (total < 0)` | Test and branch |
| 8–17 | 5 | `throw new IllegalArgumentException(...)` | Instantiate and throw exception |
| 18–19 | 7 | `return total;` | Return `int` |

This is a convenient reading convention for the example: each entry records the **starting offset** of a line-mapped region; the mapping applies to subsequent instructions until the next entry starts. The line table does not list every opcode individually. With complex code transformations, boundaries and compiler line assignments can differ substantially from this example.

### 3.1. CFG at the bytecode level

```mermaid
flowchart TD
    A["PC 0–3: total = a + b"] --> B{"PC 4–5: total >= 0?"}
    B -- "True" --> C["PC 18–19: return total"]
    B -- "False" --> D["PC 8–17: allocate and throw exception"]
    C --> E["Normal exit"]
    D --> F["Abnormal exit"]
```

At the source level we see `if` and `throw`; at the bytecode level, an analyzer builds edges from jump instruction `ifge` and exit instructions `athrow`/`ireturn`. A data-flow analyzer can then infer the condition `total < 0` along the exception-throwing path.

**Note on addition:** `iadd` follows Java `int` rules, where overflow wraps under 32-bit integer arithmetic. Thus the name `sumPositive` does not by itself prove the addition cannot overflow; an analyzer still needs bytecode semantics and input constraints.

## 4. Attributes that help map bytecode back to source

Not all information in a class file exists for debugging. Distinguish the roles of these attributes:

| Attribute | Typical storage level | Primary information | Used to identify Java line? |
| --- | --- | --- | --- |
| `SourceFile` | Class | Source filename, e.g., `BytecodeMapDemo.java` | **Yes**, but only the filename; no full path or line numbers |
| `LineNumberTable` | Inside method `Code` | Pairs `start_pc` with `line_number` | **Yes**, primary component for line positions |
| `LocalVariableTable` | Inside `Code` | Variable name, slot, live range, and descriptor | **Not directly**; helps explain variables involved in warnings |
| `LocalVariableTypeTable` | Inside `Code` when applicable | Generic type signature of local variables | Not directly |
| `MethodParameters` | Method | Parameter names/flags if emitted by compiler | Not directly; helpful when displaying parameter names |
| `StackMapTable` | Inside `Code` in applicable class files | Type frames supporting bytecode verification | **Not** a source map; does not replace `LineNumberTable` |
| `SourceDebugExtension` | Class, when present | Extended debug info, e.g., SMAP linking generated source files | **Possibly**, if the tool understands the format and compiler/framework emits it |

Important point: **`SourceFile` does not point to a globally unique file across the filesystem**. It usually stores only a short filename. The analyzer must combine class/package paths, source roots, build artifacts, and version info to locate the right source file. Two different modules can contain two files with the same name.

### 4.1. Which way does LineNumberTable map?

In a class file, `LineNumberTable` typically stores `(start_pc, line_number)` pairs. Given an instruction offset, a tool can look up the matching entry to find the source line. However, a single source line can generate **many opcodes**, and multiple source lines can contribute to a single sequence of operations or a compiler-transformed construct.

There is no **one-to-one** guarantee:

- One Java statement can generate multiple instructions.
- Multiple consecutive instructions can point to the same line.
- One line containing multiple expressions can produce different execution paths.
- The compiler may attach synthesized instructions to the nearest line or map them incompletely.
- When line attributes are absent, a tool may know the method without pinpointing the exact source line.

Therefore, **the reported line is an investigation starting point**, not always the entire location of the buggy expression. A data-flow warning may require inspecting multiple lines and multiple methods.

### 4.2. How does LocalVariableTable help?

In the example, `istore_2` writes to slot 2; thanks to `LocalVariableTable`, a tool can show the variable name `total` instead of just `local slot 2`. The `Start` and `Length` ranges specify the scope tying that name to the slot, because compilers can **reuse slots** across disjoint live ranges.

An analyzer can still reason from types and opcodes even when variable names are stripped. Missing `LocalVariableTable` mainly makes **messages harder to read**; it does not mean all data-flow analysis stops.

### 4.3. Debug settings during compilation

With `javac`, typical options are:

```bash
javac -g BytecodeMapDemo.java
javac -g:lines,source,vars BytecodeMapDemo.java
javac -g:none BytecodeMapDemo.java
```

- `-g`: generates all debugging information supported by `javac`'s options.
- `-g:lines,source,vars`: explicitly requests line numbers, source filename, and local variable info.
- `-g:none`: generates none of that debugging information, potentially removing line and variable-name attribution.

Under common `javac` defaults, **line and source file** info are generated, while **local variable** info requires appropriate configuration. Other compilers or bytecode processors may use their own defaults; it is best to **verify the final class file with `javap`**.

## 5. From a static analysis warning to the fix location

Suppose a bytecode analyzer reports:

```text
Class:   com.example.billing.InvoiceService
Method:  calculate(Ljava/lang/String;)I
PC:      42
Rule:    Possible null dereference
Source:  InvoiceService.java:87
```

This is a **hypothetical message template**, not a fixed format of a specific product. It can be read as:

1. The analyzer inspected an instruction at offset **42** inside a method with descriptor `(Ljava/lang/String;)I`.
2. The tool knows class/method from the class file structure; line **87** comes from `LineNumberTable` and filename from metadata/source lookup.
3. The engineer opens `InvoiceService.java` at the exact version matching the artifact, inspects the expression at or near line 87, and traces backward to see where the value can be `null`.
4. If line 87 only holds a helper call, the engineer must trace the data path or call chain. The mapped report site is **not necessarily where the bad data originated**.

```mermaid
flowchart LR
    BYTE["Instruction PC 42"] --> META["LineNumberTable: line 87"]
    META --> FILE["SourceFile + source roots"]
    FILE --> SRC["InvoiceService.java line 87"]
    BYTE --> DATA["Data flow / CFG"]
    DATA --> WHY["Condition where null is possible"]
    SRC --> REVIEW["Inspect expression"]
    WHY --> REVIEW
```

In practice, **location** and **cause** are two separate dimensions. An accurate `LineNumberTable` only answers which line the compiler attached to that bytecode; it does not prove the warning is a *true positive*. Path feasibility still requires control-flow analysis, data-flow analysis, library contracts, and input conditions.

### 5.1. Stack traces use the same kind of information

When an exception occurs, a stack trace typically looks like:

```text
java.lang.IllegalArgumentException: negative
    at BytecodeMapDemo.sumPositive(BytecodeMapDemo.java:5)
```

`BytecodeMapDemo.java:5` is usually constructed from file/line metadata in the executed class. If that metadata is absent or unrecognizable, stack traces may show `Unknown Source` or a method name without a useful line number.

A stack trace is proof of **an execution that actually threw an exception**; a static analysis warning describes **a modeled possibility**. Both can share the same line-mapping mechanism while carrying completely different evidentiary weight.

## 6. Why can mappings become inaccurate or disappear?

### 6.1. Compilers lower language constructs

A lambda expression, `try-with-resources`, `switch`, `record`, `assert`, or string manipulation can be compiled into multiple instructions, synthetic methods, or auxiliary branches. For instance, `try-with-resources` generates resource-closing and *suppressed exception* logic. When a warning involves resource closure paths, the mapped line may be the `try` statement rather than an explicit `close()` call visible in source.

Similar situations occur with `synthetic` or `bridge` methods (for example, to preserve type compatibility after generic type erasure). Tools aware of compiler patterns can map warnings back to a sensible source location; pattern-unaware tools may display compiler-generated method names.

### 6.2. Generated or transformed code

Annotation processors, code generators, JSP compilers, or bytecode transformers can emit classes without a direct one-to-one mapping to a developer-written Java file. When **SMAP/JSR-45** data or custom mapping tables exist, some tools can project locations back to the original file; do not assume every analyzer reads or understands them.

Instrumentation/coverage tools can insert instructions post-compile. Some tools preserve or adjust line tables; others blur locations. If an analyzer scans transformed classes, identify **which exact build step** produced that artifact.

### 6.3. Obfuscation, shading, and packaging

Minifiers/obfuscators can rename classes/methods, strip line tables, or reorder members. In obfuscated systems, keep the **exact-version mapping file** (if emitted by the tool) to de-obfuscate names and potentially locations. Shading/fat-JAR packaging or duplicate dependency versions can also point an analyzer to a same-named class from a different artifact than the open source file.

### 6.4. Source version mismatch against class files

This is a very common practical mistake:

- A developer checks out a new Git branch while CI scans artifacts from an older commit.
- A build reuses cached classes or a previously published dependency `jar`.
- A module contains multiple classes with identical names across packages or versions.
- A *multi-release JAR* holds override classes in a versioned directory, causing analyzed bytecode to differ from expectations.

Even an accurate `LineNumberTable` points to the "wrong" line when the inspected file is not the source that produced the class. **Source and bytecode must come from the exact same build/revision** before concluding a mapping genuinely drifted.

## 7. Workflow for investigating a bytecode warning

1. **Confirm the artifact.** Record the JAR or classes directory scanned, commit/build ID, compiler version, dependencies, and bytecode transformation configuration.
2. **Identify the real class and method.** Verify fully qualified class name, method name, and descriptor. For overloads, method name alone is insufficient to select the right body.
3. **Inspect disassembly.** Run `javap -c -l -p` on the target class; if detailed constant pool and attributes are needed, use `javap -v`.
4. **Examine instruction/PC and paths.** Inspect opcodes right before/after the offset, jump edges, exception handlers, and related calls.
5. **Look up line metadata.** Use `LineNumberTable` for assigned lines, `SourceFile` for source filename, and `LocalVariableTable` if present for slot names. If the report omits PC, locate the site by method, rule, and data flow.
6. **Verify same-revision source.** Check classpath, source roots, Git revision, and generation/transformation steps. Do not assume the file open in your IDE matches the scanned build.
7. **Evaluate the rule.** Reconstruct the data path to distinguish warnings with feasible execution paths from false positives caused by over-approximation or missing context.
8. **Respond with evidence.** Fix code, add tests, and re-run through the same pipeline; if metadata is missing, adjust build settings / retain mappings rather than suppressing purely because location mapping was unclear.

Example hands-on commands against artifacts:

```bash
# Example when classes exist under build/classes:
javap -classpath build/classes -c -l -p com.example.billing.InvoiceService

# Inspect class attributes and constant pool in fuller detail:
javap -classpath build/classes -v com.example.billing.InvoiceService

# Read a class directly inside an exact-version JAR:
javap -classpath app.jar -c -l -p com.example.billing.InvoiceService
```

These commands work only when the classpath and artifact exist in the target project. `javap` **helps inspect bytecode representations**; it does not automatically evaluate data-flow or security bugs like a dedicated analyzer.

## 8. Bringing reliable mapping into IDEs, builds, and CI

For common Java tooling:

- **IDEs** typically display warnings pinned to source using compilation outputs or indexing. When locations drift, check module setup, source roots, annotation processing, and build caches first.
- **Builds** should produce artifacts with debug metadata suited to analysis goals while ensuring bytecode analyzers and source code derive from the same build pass. When releases include optimization/obfuscation, decide whether scanning happens before or after that step.
- **CI** should retain build ID/commit, JDK version, classpath sources, analyzer/rule versions, reports, and any required mappings for reproducibility; report paths should resolve cleanly against the source repository.

For example, a **SpotBugs** rule can detect an issue from bytecode, whereas **Error Prone** operates during Java source compilation. Different integration points lead to different reported locations and debug-info needs. Do not equate "the tool ran" with "reports always have exact source locations in every scenario."

Some report formats like **SARIF** can carry file paths, line/column spans, and sequences of related steps for review UIs to display; the actual richness available still depends on the analyzer and input metadata. For interprocedural bugs, prefer displaying the full source → sink path or call chain when supported rather than only a final line.

## 9. Common misconceptions

| Claim | Why is it inaccurate? | Accurate understanding |
| --- | --- | --- |
| "Offset 42 is line 42." | Offsets count bytes within the method's code array. | Look up `LineNumberTable` to find line numbers. |
| "Having `SourceFile` gives the exact source path." | The attribute usually holds only a short filename, without Git revision or absolute path. | Combine package, source roots, and artifact/version. |
| "One Java line equals one bytecode instruction." | One line can emit many opcodes, branches, or synthetic methods. | Many-to-one mapping that can be incomplete. |
| "Without `LocalVariableTable`, analysis is impossible." | Opcodes and slots still exist; mainly variable names and scopes are lost. | Tools can still analyze, though diagnostics are less readable. |
| "`StackMapTable` is a line table." | It stores type frame info for bytecode verification. | The line table is `LineNumberTable`. |
| "A bytecode warning means a bug already occurred at runtime." | Static analysis reasons about possibilities without needing execution. | Use tests/logs to compare against observed runtime behavior. |
| "Wrong displayed line is an analyzer bug." | It may stem from missing metadata, compiler-generated code, stale artifacts, or transformations. | Check bytecode, line tables, and source version first. |

## 10. Self-check

**Q1.** In `javap` output, what does `5: ifge 18` indicate?

**Answer:** The `ifge` instruction starts at byte offset 5 and can transfer control to byte offset 18. This is an instruction address, not a Java line number.

**Q2.** How does a tool know `athrow` at offset 17 belongs to `throw` on line 5 in the example?

**Answer:** `LineNumberTable` has the entry `line 5: 8`; instructions from offset 8 up to before the `line 7: 18` entry map to line 5, including `athrow` at offset 17.

**Q3.** With `javac -g:none`, what information can bytecode warnings lose?

**Answer:** Debug attributes for source filename, line numbers, and local variables may be omitted; the analyzer can still see class/method/opcodes, but mapping back to source lines and variable names becomes difficult.

**Q4.** Why might an IDE open an unrelated line for the same class and PC?

**Answer:** Check whether the IDE is viewing source from the matching artifact/revision, whether classes were generated or transformed, and whether the class file contains an appropriate `LineNumberTable`.

**Q5.** Does a warning accurately pinned to `InvoiceService.java:87` prove a real bug exists?

**Answer:** No. Metadata only maps location; warning feasibility must be verified using path conditions, data flow, API contracts, and supporting evidence.

## Key Takeaways

- **Java bytecode** is a sequence of instructions and structures inside a class file, not a line-by-line mirror of source.
- **`SourceFile` + `LineNumberTable`** support resolving filenames and lines; **`LocalVariableTable`** helps explain variable names and scopes; **`StackMapTable`** serves type verification.
- **PC/bytecode offset differs from line number**; mappings are typically many-to-one, and can be missing or non-obvious for compiler-generated code.
- **Static warnings** hit exact locations only when bytecode, metadata, and source correspond to the same revision; even an exact location does not by itself prove reproducibility.
- When configuring Java analysis in **IDEs, builds, and CI**, verify actual artifacts, retain needed metadata/mappings, and trace data flow to make well-founded fix decisions.
