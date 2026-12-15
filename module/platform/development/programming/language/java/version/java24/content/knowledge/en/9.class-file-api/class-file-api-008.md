# Managing Labels, Control-Flow Branches, Stack Maps, and Exception Handlers with the Class-File API

## 1. Why Must These Four Concepts Be Handled Together?

When a tool generates or transforms bytecode, merely changing a jump instruction, inserting instructions mid-method, or moving an exception-handling site can render a `.class` file invalid. The code might still have valid bytecode syntax, yet the JVM refuses to load it because the **operand stack**, **local variable types**, **jump targets**, or **stack map frames** are no longer consistent.

Starting in **JDK 24**, [JEP 484 — Class-File API](https://openjdk.org/jeps/484) became an **official** feature of Java SE. The `java.lang.classfile` API enables parsing, generating, and transforming `.class` files by working with strongly typed models and builders instead of manually calculating offsets and rewriting entire byte-level structural tables.

Scope of this lesson in the **Class-File API** chapter of `JAVA_VERSION_JAVA24`: **managing `Label`, control-flow branches, `StackMapTable`, and exception handlers**. Verified as of **29/11/2026**: the Class-File API **remains a standard API in JDK 25 LTS, 26, and 27**. The Java examples below use only APIs available since JDK 24 and **do not require `--enable-preview`**. New projects should choose a vendor-supported JDK, such as JDK 25 LTS, and verify target class versions and related libraries.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **label** (a logical position in bytecode) from a **BCI** (integer bytecode index/offset).
2. Create conditional and unconditional branches with `CodeBuilder`; bind each label at the right position and exactly once.
3. Understand why the JVM needs `StackMapTable` at control-flow merge/target points, and when to let the Class-File API regenerate or reuse frames.
4. Create protected regions `[tryStart, tryEnd)` and exception handlers, managing the operand stack upon entering a handler.
5. Use `ClassFile.verify`, `javap -v`, and runtime execution checks to validate bytecode after generation or transformation.
6. Avoid common errors when inserting/deleting instructions, changing targets, or transforming code containing `try/catch`.

## 2. Foundational Model: Class, Method, Code, and Pseudo-Instructions

Commonly encountered API types:

| Java Type | Role |
| --- | --- |
| `ClassFile` | Entry point to create a `ClassModel` from bytes, build/transform classes, and verify results. |
| `ClassModel` | Structural model of a `.class` file. |
| `MethodModel` | Method model; can read the `Code` attribute when the method has a body. |
| `CodeModel` / `CodeAttribute` | Models elements of a method body and the bytecode attribute. |
| `CodeBuilder` | Builder that emits instructions, labels, branches, exception handlers, and code-associated info. |
| `Label` | Position marker in an instruction stream, used as jump targets and region boundaries. |
| `LabelTarget` | Pseudo-instruction representing a label binding point when reading/transforming a `CodeModel`. |
| `BranchInstruction` | Jump instruction referencing a target label. |
| `ExceptionCatch` | Pseudo-instruction describing an entry in `exception_table`. |
| `StackMapTableAttribute` | Attribute describing type state at control points for JVM verifier checking. |

**Pseudo-instructions** such as `LabelTarget` and `ExceptionCatch` are elements modeling bytecode/metadata information; **they do not mean the JVM executes opcodes named `LabelTarget` or `ExceptionCatch`**. They save programmers from manually manipulating numeric offsets.

```mermaid
flowchart TD
    A["ClassFile"] --> B["ClassModel / ClassBuilder"]
    B --> C["MethodModel / MethodBuilder"]
    C --> D["CodeModel / CodeBuilder"]
    D --> E["Bytecode instructions and BranchInstruction"]
    D --> F["Label / LabelTarget"]
    D --> G["ExceptionCatch (exception_table)"]
    D --> H["StackMapTable (verification frames)"]
    F --> E
    F --> G
    F --> H
```

A control-flow mistake often affects **all three relationships**: branch targets, exception-handling ranges, and corresponding frames. Therefore, never edit one piece in isolation without re-checking the entire method.

## 3. Label: Logical Positions Instead of Fixed Offsets

### 3.1. Creating and Binding Labels

A `Label` represents **a position between instructions**. When building code:

- `code.newLabel()` creates an **unbound** label.
- `code.labelBinding(label)` binds the label to the **current position**.
- `code.newBoundLabel()` creates and binds a label at the current position.
- `code.startLabel()` and `code.endLabel()` represent the start/end points of the corresponding block.
- `BlockCodeBuilder.breakLabel()` provides the end boundary of a block when using structured helpers.

Core syntax:

```java
Label nonNegative = code.newLabel();

code.iload(0);
code.ifge(nonNegative);     // if local slot 0 >= 0, jump to label
code.iconst_0();
code.ireturn();

code.labelBinding(nonNegative); // target of the ifge branch
code.iload(0);
code.ireturn();
```

**Each label must be bound exactly once in the `CodeBuilder` where it is used**. Leaving a target unbound causes an error by default during class generation (see `DeadLabelsOption`); binding twice also makes the construction invalid. A label obtained from a parsed model **is not automatically bound in another builder**; when copying or transforming, you must handle `LabelTarget` and corresponding targets appropriately.

### 3.2. A Label Is Not a Bytecode Index

When a `.class` file is generated, a label maps to a BCI (*bytecode index*); in a parsed file, `CodeAttribute.labelToBci(label)` lets you inspect the position. However, before the builder finishes, **do not manually calculate BCIs**.

For example, inserting an `ldc`, `invokestatic`, or check block at the start of a method shifts all subsequent instructions. Labels preserve the intent "jump to block X" without manually adjusting numeric offsets.

| Property | `Label` | BCI / Offset |
| --- | --- | --- |
| Nature | Logical position identifier | Byte index inside serialized `code` |
| At build time | Exists before final code size is known | Stable only once instruction layout finishes |
| API usage | `ifge(label)`, `goto_(label)`, `exceptionCatch(...)` | Mainly for analyzing/displaying parsed bytecode |
| When inserting instructions | Preserves target relationships if bound/copied properly | Shifts as instruction lengths change |

Do not attempt to fabricate a `Label` from an assumed integer offset; always use the factories and model elements provided by the Class-File API.

## 4. Control-Flow Branches and Operand Stack Discipline

### 4.1. Conditions Consume Data from the Stack

Many conditional jump instructions **pop operands from the operand stack**, rather than reading source-level Java variables directly:

| Builder Instruction | Condition and Pre-Instruction Stack | Effect |
| --- | --- | --- |
| `ifeq(target)` | One `int` on top of stack equals 0 | Pops one `int`, jumps if true |
| `ifne(target)` | One `int` is non-zero | Pops one `int` |
| `ifge(target)` | One `int` is greater than or equal to 0 | Pops one `int` |
| `if_icmplt(target)` | Two `int`s, testing if the first operand is less than the second | Pops two `int`s |
| `ifnull(target)` | One reference is `null` | Pops one reference |
| `goto_(target)` | No condition operand | Unconditional jump |
| `tableswitch(...)` / `lookupswitch(...)` | One `int` key | Selects target from lookup table or default branch |

Example:

```java
code.iload(0);        // push local slot 0 (int) onto operand stack
code.ifge(nonNegative);// pop int; jump if >= 0
```

When multiple branches merge at the same point, all control paths must carry **compatible** stack and local variable type states. If one path leaves an `int` while another leaves a reference, or one path leaves an extra value on the stack, the JVM can throw `VerifyError` even when the target label is bound.

### 4.2. Not Every Branch Requires Manual Target Placement

In addition to `ifge`, `ifeq`, and `goto_`, `CodeBuilder` supports **structured** helpers such as `ifThen`, `ifThenElse`, `block`, and `trying`. These helpers are helpful for reducing target and exception-table mistakes; they handle part of block boundaries automatically.

For tools reading and transforming existing bytecode, manipulating `CodeModel` often requires understanding explicit target labels, so creating and binding labels directly remains essential.

## 5. Complete Example: Generating a Class with Branches and an Exception Handler

The following program **creates a class file using the standard API**, without ASM/internal JDK APIs and without preview. It generates class `demo.GeneratedOps` with two `static` methods:

- `nonNegative(int value)`: returns `0` if `value < 0`, otherwise returns `value` itself. This demonstrates conditional branching.
- `divideOrMinusOne(int left, int right)`: performs integer division; if `right == 0` and division throws `ArithmeticException`, returns `-1` from the handler. This demonstrates the exception table.

Save **`GenerateOps.java`**:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.Label;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GenerateOps {
    private static final int PUBLIC_STATIC =
            ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC;

    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of(
                ClassFile.StackMapsOption.GENERATE_STACK_MAPS);

        byte[] bytes = cf.build(
                ClassDesc.of("demo.GeneratedOps"),
                classBuilder -> {
                    classBuilder.withFlags(
                            ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER);

                    // public static int nonNegative(int value)
                    classBuilder.withMethodBody(
                            "nonNegative",
                            MethodTypeDesc.of(
                                    ConstantDescs.CD_int,
                                    ConstantDescs.CD_int),
                            PUBLIC_STATIC,
                            code -> {
                                Label nonNegative = code.newLabel();

                                code.iload(0);             // int value
                                code.ifge(nonNegative);    // value >= 0
                                code.iconst_0().ireturn(); // negative value

                                code.labelBinding(nonNegative);
                                code.iload(0).ireturn();    // non-negative value
                            });

                    // public static int divideOrMinusOne(int left, int right)
                    classBuilder.withMethodBody(
                            "divideOrMinusOne",
                            MethodTypeDesc.of(
                                    ConstantDescs.CD_int,
                                    ConstantDescs.CD_int,
                                    ConstantDescs.CD_int),
                            PUBLIC_STATIC,
                            code -> {
                                Label start = code.newLabel();
                                Label end = code.newLabel();
                                Label handler = code.newLabel();

                                code.labelBinding(start);
                                code.iload(0);   // left
                                code.iload(1);   // right
                                code.idiv();     // may throw ArithmeticException
                                code.ireturn();
                                code.labelBinding(end);

                                code.labelBinding(handler);
                                code.pop();      // discard exception reference on stack
                                code.iconst_m1();
                                code.ireturn();

                                // start <= bytecode index < end
                                code.exceptionCatch(
                                        start, end, handler,
                                        ClassDesc.of(
                                                "java.lang.ArithmeticException"));
                            });
                });

        var problems = cf.verify(bytes);
        if (!problems.isEmpty()) {
            throw new IllegalStateException(
                    "Invalid generated class: " + problems);
        }

        Path output = Path.of("out", "demo", "GeneratedOps.class");
        Files.createDirectories(output.getParent());
        Files.write(output, bytes);
        System.out.println("Generated " + output);
    }
}
```

Compile/run commands with **JDK 24+** in the directory containing `GenerateOps.java`:

```bash
javac --release 24 GenerateOps.java
java GenerateOps
javap -classpath out -c -v demo.GeneratedOps
```

`javap -c -v` displays the instructions, `Code`, `Exception table`, and `StackMapTable`. **No `--enable-preview`** because the Class-File API has been final since Java 24. If using `javac` from JDK 25/27 with `--release 24`, the generator code still depends only on APIs from JDK 24; the class **produced** by `ClassFile.of()` has the class version of the running builder/JDK, so verify the output bytecode version separately.

### 5.1. Testing Execution of the Generated Methods

Place **`CheckGeneratedOps.java`** next to `GenerateOps.java`:

```java
public class CheckGeneratedOps {
    public static void main(String[] args) {
        System.out.println(demo.GeneratedOps.nonNegative(-7));
        System.out.println(demo.GeneratedOps.nonNegative(5));
        System.out.println(demo.GeneratedOps.divideOrMinusOne(20, 4));
        System.out.println(demo.GeneratedOps.divideOrMinusOne(20, 0));
    }
}
```

Compile and run with **the same JDK that generated the class**:

```bash
javac -cp out -d out CheckGeneratedOps.java
java -Xverify:all -cp out CheckGeneratedOps
```

Expected output:

```text
0
5
5
-1
```

The value `-1` here is only an **illustrative convention**; it cannot distinguish a valid division yielding `-1`. In production APIs, choose a clear contract—such as throwing an exception, returning `OptionalInt`, or returning a dedicated result type with status. Moreover, the generated class **needs no constructor** because it is used only via `static` methods.

### 5.2. Step-by-Step in the `nonNegative` Branch

```text
bci 0:  iload_0       -> stack: [value]
bci 1:  ifge L_ok     -> pop value; if >= 0 jump to L_ok
         iconst_0     -> stack: [0]
         ireturn      -> return 0

L_ok:    iload_0      -> stack: [value]
         ireturn      -> return value
```

The BCIs shown are **illustrative**, not a guarantee of bytecode size/offsets emitted by every JDK version. What matters: **the entry to each branch has a consistent stack**, and every path ends with `ireturn` with exactly one `int` on the stack.

## 6. Exception Handlers: Protected Region, Exception Type, and Handler Entry Stack

The call:

```java
code.exceptionCatch(start, end, handler,
        ClassDesc.of("java.lang.ArithmeticException"));
```

creates an entry in `exception_table`, corresponding to:

| Field | Meaning |
| --- | --- |
| `start` | Start of the protected region, **inclusive** of the instruction here |
| `end` | End of the protected region, **exclusive** of the instruction here |
| `handler` | Entry point of the exception-handling code |
| `catchType` | Applicable exception type; `ArithmeticException` in this example |

That is, the code region is protected over the half-open range **`[start, end)`**. When an instruction in this range throws an exception matching the catch type, the JVM transfers control to `handler`.

**The stack upon entering a handler is not empty**: the JVM pushes the **caught exception reference** onto the operand stack; normal stack items from the preceding path are discarded. Since the example does not need the exception object, `code.pop()` removes this reference before pushing `-1` and calling `ireturn`.

If you want to store the exception for further handling, use an appropriate reference slot:

```java
// Snippet inserted at start of handler, replacing pop():
code.astore(2);  // store exception reference into local slot 2
```

This example assumes the `static int divideOrMinusOne(int, int)` method: slots 0 and 1 hold the two `int` parameters, leaving local slot 2 free. In an instance method, `this` occupies slot 0; if parameters include `long`/`double`, each takes two slots. Local slot accounting must be exact.

### 6.1. A Handler Is Not a `throws` Clause

- `exceptionCatch(...)` creates a **runtime control-flow path when an exception is thrown**.
- The `Exceptions` attribute in a class file describes **checked exceptions declared** on the method.
- They **do not replace one another**: declaring `throws` does not emit exception-catching code, and adding `exceptionCatch` is not a `throws` declaration.

`exceptionCatchAll(start, end, handler)` or an entry with an empty catch type catches any `Throwable`; use it only when you genuinely need `finally`-like semantics or cleanup. Avoid accidentally swallowing severe errors.

### 6.2. Multiple Catch Blocks and Precedence Order

A method can have multiple entries sharing a protected region. Handlers are evaluated by the JVM in `exception_table` order; **a broader handler can shadow a narrower handler** if placed first. For instance, catching `Exception` before `ArithmeticException` prevents the specialized handler from ever being chosen for arithmetic exceptions.

Define scope and order clearly, especially when transforming existing classes. `CodeBuilder.trying(tryBlock, catchesBuilder)` and `CatchBuilder.catching(...)` are structured options that reduce label and exception-table errors.

```java
code.trying(
    tryBlock -> {
        // Emit bytecode that may throw exceptions
    },
    catches -> catches.catching(
        ClassDesc.of("java.lang.ArithmeticException"),
        handlerBlock -> {
            // Upon entering handler, operand stack holds exception reference
            handlerBlock.pop();
            handlerBlock.iconst_m1().ireturn();
        }
    )
);
```

This snippet illustrates **builder syntax**; the `tryBlock` needs **real instructions** and complete control-flow logic when used in real code. In the complete example in Section 5, `exceptionCatch(...)` was chosen so learners can clearly see the three start/end/handler labels.

## 7. Stack Map Frames: The JVM Needs Types at Merge Points

`StackMapTable` is metadata inside the `Code` attribute that helps the verifier determine the **verification types** of local variables and the operand stack at control-flow points. It differs from:

- **The runtime operand stack**: data that instructions like `iload`, `idiv`, and `ireturn` manipulate at runtime.
- **Max stack / max locals**: resource size limits of the method.
- **Java `StackTraceElement`**: debugging info when an exception is thrown.
- **`StackMapTable`**: **type** state information at block entries so the verifier can prove type safety.

Examples in the two generated methods:

| Control Point | Conceptual Stack Before/After | What the Verifier Must Determine |
| --- | --- | --- |
| `nonNegative` target of `ifge` | Before `ifge` there is one `int`; on target entry stack is empty | Local slot 0 is `int`, no leftover values. |
| `ireturn` in each branch | One `int` on the operand stack | Return type matches descriptor `(I)I`. |
| Entry of `handler` | One exception reference pushed onto stack by JVM | Entry frame must describe a reference compatible with catch type, valid locals. |
| After `pop` in handler | Stack is empty | `iconst_m1` pushes `int` and `ireturn` uses the matching type. |

Visualized:

```mermaid
flowchart TD
    A["iload_0"] --> B{"ifge L_ok"}
    B -->|value < 0| C["iconst_0; ireturn"]
    B -->|value >= 0| D["L_ok (stack map target)"]
    D --> E["iload_0; ireturn"]
    F["iload_0; iload_1; idiv"] -->|normal| G["ireturn"]
    F -->|ArithmeticException| H["handler (exception reference on stack)"]
    H --> I["pop; iconst_m1; ireturn"]
```

### 7.1. Default Stack Map Generation/Reuse

`ClassFile.StackMapsOption` has three options:

| Option | Behavior | Recommendation |
| --- | --- | --- |
| **`STACK_MAPS_WHEN_REQUIRED` (default)** | Attempts to reuse existing stack maps if still compatible; otherwise generates new ones when needed. | **Choose as default** for most transformation tools. |
| `GENERATE_STACK_MAPS` | Forces stack map regeneration; may fail if the method cannot be analyzed. | Useful when deliberately changing control flow/exception tables; Section 5's example uses this. |
| `DROP_STACK_MAPS` | Does not generate stack maps automatically. For classes with branches/handlers to be valid, the user must supply frames when required. | **Use only when fully understanding verification rules and actively managing `StackMapTableAttribute`.** |

For modern class files (major version **50 and above**), the verifier uses type-checking via stack maps; branch targets and handlers usually require appropriate frame information. Frame generation/reuse is handled by the Class-File API, so most tools **should not manually compute `offset_delta` or hand-write individual `verification_type_info` entries**.

**Do not assume that merely creating a `Label` object makes the verifier accept the class.** Labels only mark positions; stack maps and operand stack/local types at those positions must still be compatible.

### 7.2. When Does Stack Map Generation Fail?

Some common causes:

- Unreachable bytecode (*unreachable/dead code*) after unconditional jumps, preventing frame analysis from inferring valid states.
- Legacy `jsr`/`ret` instructions generated or retained in incompatible class versions; this is an obsolete bytecode mechanism and **should not be used in new tools**.
- Transformations producing mismatched stack types at a merge point: one path leaves `int`, another leaves a reference.
- Misplaced handler regions, unbound targets, or catching an exception reference while handling it with opcodes expecting `int`.
- Generating stack maps for classes with types beyond the resolver's hierarchy lookup reach. With custom class loaders, supply an appropriate `ClassFile.ClassHierarchyResolverOption` to resolve subtype/supertype relations during frame generation.

`ClassFile.DeadCodeOption` helps handle certain forms of dead code (default `PATCH_DEAD_CODE`). **Do not treat this option as a cure-all for buggy code-generation algorithms**: maintaining clean structure and eliminating redundant instructions remains the tool author's responsibility.

### 7.3. Is Supplying Stack Maps Manually Necessary?

In special cases, you can read `Attributes.stackMapTable()` from `CodeAttribute` and supply a custom-controlled `StackMapTableAttribute`. However:

1. `StackMapTableAttribute` is metadata **dependent on labels and code offsets**.
2. Stack maps **are not traversed like ordinary instructions** in a `CodeModel` traversal; reading the attribute and editing `CodeElement`s are two distinct operations.
3. Retaining old frames after inserting/deleting branches or altering the exception table can render frames invalid.
4. `DROP_STACK_MAPS` is appropriate only if you build valid frames yourself; it must not be mistaken for "disabling JVM verification."

For modern programs, let `STACK_MAPS_WHEN_REQUIRED` or `GENERATE_STACK_MAPS` do the work and verify the result instead of manually manipulating frame tables as byte arrays.

## 8. Transforming Existing Classes: Keeping the Control-Flow Graph Consistent

*Instrumentation*, *coverage*, or *bytecode rewriting* tools typically read a `ClassModel`, apply `ClassTransform`/`CodeTransform`, and emit a new class.

A method can contain interconnected elements:

```text
CodeModel
  |
  +-- LabelTarget(L_start)
  +-- LoadInstruction / InvokeInstruction / BranchInstruction(L_exit)
  +-- LabelTarget(L_end)
  +-- ExceptionCatch(handler=L_catch, tryStart=L_start, tryEnd=L_end)
  +-- LabelTarget(L_catch)
  +-- ...
  +-- StackMapTableAttribute (read separately from CodeAttribute)
```

When transforming:

1. **Construct the control-flow graph** from instructions, label targets, and exception handlers; do not treat old BCI numbers as immutable constants.
2. **Preserve or rebind labels** for all live branches. If deleting a target, redirect branches to a valid target or remove the branch semantically.
3. **Update exception regions** when inserting instructions at the start/end of a `try`. Decide explicitly whether the new instruction should be caught; do not accidentally widen or narrow the region.
4. **Verify stack and locals** at all merge points and handler entries; always trace exception paths, not just the normal path.
5. **Generate/regenerate stack maps** via the Class-File API and review offset-dependent attributes/metadata, especially line numbers, local-variable ranges, and switch targets.
6. **Verify the output class**, run the code on the target JVM, and compare before/after behavior with test data.

In particular, **`ClassFile.verify(...)` is a static check**; it cannot substitute for the JVM loading the class and running tests. If a transformation alters runtime contracts, also test class linking and exception handling under the real classloader setup.

### 8.1. A Subtle Bug: Moving Branches While Keeping Old Handlers

Suppose before transformation we have:

```text
L_start:
  invoke service
  goto L_after
L_end:
L_catch:
  handle Exception
L_after:
  continue
```

If you insert a throwable instruction **just before `L_start`**, the new instruction is **outside** `[L_start, L_end)`. If you intended for it to be caught, you must move `L_start` before that instruction (or create a new protected region). Conversely, inserting an instruction **inside** the `try` region causes exceptions from the new instruction to be caught by the old handler even though they previously were not.

This is a **business semantics decision**, not merely an offset calculation or stack-map fix. Document it in tests to ensure intended behavior.

## 9. Comparing Verification and Inspection Tools

| Tool | What It Checks | Limitations |
| --- | --- | --- |
| `ClassFile.verify(byte[])` | Checks structural validity and detectable verification errors; returns a list of `VerifyError`. | Does not replace business testing, real runtime loading/linking, or checking dynamic dependencies. |
| `javap -c -v` | Views opcodes, BCIs, descriptors, exception table, `StackMapTable`, attributes. | An inspection tool; does not fix classes. |
| `java -Xverify:all ...` | Instructs the JVM to perform full verification on loaded classes. | Checks only classes actually loaded and still requires testing paths/exceptions. |
| Unit/integration tests | Validates branch and handler logic against inputs, exceptions, classloaders, and real configurations. | Does not replace reviewing bytecode/frames when writing a transformer. |
| Benchmarks/observability | Evaluates overhead of instrumentation/transformation on real applications. | Does not guarantee correctness if verification or logic is flawed. |

For Section 5's example, verify **semantics** as well:

- `nonNegative(-7) == 0`, `nonNegative(0) == 0`, and `nonNegative(5) == 5`.
- `divideOrMinusOne(20, 4) == 5` and `divideOrMinusOne(20, 0) == -1`.
- `ArithmeticException` from `idiv` is caught, while other exceptions are not silently turned into `-1`.
- The `Exception table` contains `java/lang/ArithmeticException` with appropriate `from`/`to`/`target` points.
- The new class's `StackMapTable` has the required frames at branch targets and handlers; the JVM raises no `VerifyError` when loading the class.

### 9.1. Choosing the Right JDK and Output Version

The `Class-File API` belongs to `java.base` since **JDK 24**, so programs **using the API** have a **24+** baseline. However, distinguish:

- **JDK running the generator**: determines available API version and default major class-file version during builds.
- **Generated class**: may require a specific major version when targeting a different runtime; verify with `javap -v` before publishing.
- **JDK running the generated class**: must support the major version and all APIs/dependencies referenced in the class.

If a product must run on Java 21, you cannot take a major-68 (Java 24) or major-69 (Java 25) class and feed it directly to a Java 21 JVM. Design the tool to set the target class-file version and ensure bytecode, frames, constant pool, and referenced APIs are all compatible. Using the Class-File API on a newer JDK **does not automatically make generated classes Java 21-compatible**.

## 10. Common Errors and Troubleshooting

| Symptom / Error | Common Cause | How to Handle |
| --- | --- | --- |
| `IllegalArgumentException` due to unbound label | `newLabel()` used as target without `labelBinding(...)`. | Bind exactly once in the appropriate builder; check all branch/handler targets. |
| Label bound multiple times | Reusing the same label for distinct locations. | Use a separate label per location, or reuse a label **only when at the exact same position**. |
| `VerifyError: Inconsistent stackmap frames` | Types or stack height mismatch across merging branches. | Analyze CFG and operand stack per branch; regenerate stack maps after transformation. |
| `VerifyError: Expecting a stackmap frame at branch target` | Missing or invalid frame at target. | Use default generation/`GENERATE_STACK_MAPS` and check opcodes and labels. |
| `VerifyError` at exception handler | Handler expects empty stack despite exception reference, or catch type/locals mismatch. | Start the handler expecting the exception on the stack; `pop` or `astore` with the right type. |
| Exception not caught | `[start, end)` region omits the throwing instruction, or catch type is incompatible. | Check `javap -v` and label positions; redesign protected region. |
| One catch handler "shadows" another | Broader catch entry precedes specialized catch entry. | Order handlers according to intended semantics. |
| Errors when changing JDK/classfile | Class major version exceeds runtime, resolver, or API capability. | Tie output version to target runtime; test on the exact JDK rather than relying on defaults. |
| Stack map generation fails | Dead code, legacy `jsr`/`ret`, or unresolvable hierarchy. | Remove unreachable code, supply an appropriate resolver, avoid generating legacy jumps in new code. |
| Tool runs on classpath only, parser cannot see type hierarchy | Stack map generator needs common supertype of two unloaded classes. | Configure `ClassHierarchyResolverOption` for the relevant dependencies/classloaders. |
| Using APIs from `jdk.internal.org.objectweb.asm` | Internal JDK dependency, encapsulation and low compatibility. | For a 24+ baseline, prefer official `java.lang.classfile`; evaluate external libraries only when clearly justified. |

Never use tricks that disable verification or strip `StackMapTable` as a "quick fix" for invalid bytecode: that hides the root cause and can cause the class to be rejected in other environments.

## 11. Applied Scenario: Transformer Adding Logging Before and After a Branch

Suppose a performance-monitoring agent wants to insert logging before return branches in computational methods. To do so safely, the design process should:

1. Read `ClassModel` and `CodeModel` of the target method, identifying `LabelTarget`s and handlers.
2. Place instrumentation **outside** or **inside** `try` regions based on desired exception semantics.
3. Preserve the value sitting on the operand stack before `ireturn`. To call a logger, save the return value into a dedicated local slot or use valid stack operations and then restore the stack.
4. If branches or handlers are moved, rebind labels and generate stack maps with matching types/targets.
5. Run `ClassFile.verify`, `javap -v`, and unit tests covering both success and exception paths.
6. Measure instrumentation overhead after verifying correctness. Calling a logger on hot paths can impact throughput even when bytecode is valid.

**Mental check:** Before transformation, a method might have `goto L_exit` jumping to a return block. After transformation, inserting logging at the top of `L_exit` ensures every branch jumping to that label logs. If logging is placed **after** an `ireturn` instruction, it never executes; the stack map generator may even flag it as unreachable. Exact label placement matters more than how decompiled source looks.

## 12. Exercises and Quality Checklist

1. Modify `nonNegative` into `absoluteOrZero`: test for negative values and negate, while defining an explicit policy for `Integer.MIN_VALUE` before using `Math.abs` to avoid overflow.
2. Add an `isZero(int)` method returning `1` if zero and `0` otherwise, using `ifeq` and two `ireturn` branches. Verify the stack is empty at the target.
3. Try removing `labelBinding(nonNegative)` in the generator example. Record the API error during class generation, then restore the label.
4. In `divideOrMinusOne`, replace `code.pop()` with `code.astore(2)`; verify the handler works. Then intentionally omit both ways of consuming the exception and observe why the stack is invalid before `ireturn`.
5. Move `start`/`end` to protect only `idiv` (instead of both load + div); confirm the result remains correct on division by 0 and inspect the `Exception table`.
6. Use `ClassFile.of(ClassFile.StackMapsOption.STACK_MAPS_WHEN_REQUIRED)` instead of `GENERATE_STACK_MAPS`; compare output and behavior, avoiding drawing performance conclusions from a tiny example alone.
7. Use `javap -v` to inspect major version, branch BCIs, exception table, and stack map frames. Note that these details can vary by JDK/generator.
8. Try building with JDK 25/27 while running the generated class on an older JDK: explain `UnsupportedClassVersionError` and how to set the target version properly.
9. Pick a method in your project containing `try/catch/finally`, and map out its `[start, end)` regions and jump paths before considering any bytecode transformation.

## 13. Official Sources and References

- [OpenJDK JEP 484 — Class-File API (JDK 24)](https://openjdk.org/jeps/484): final milestone and API scope.
- [Oracle JDK 24 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): models and default options.
- [Oracle JDK 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): `build`, `parse`, `verify`, options, and class-file versions.
- [Oracle JDK 24 — `CodeBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html): `newLabel`, `labelBinding`, branch opcodes, `trying`, `exceptionCatch`.
- [Oracle JDK 24 — `Label`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/Label.html): reading and binding labels.
- [Oracle JDK 24 — `ExceptionCatch`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/ExceptionCatch.html): exception table entry.
- [Oracle JDK 24 — `ClassFile.StackMapsOption`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html): default, generation, drop, verifier requirements.
- [Oracle JDK 24 — `StackMapTableAttribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/StackMapTableAttribute.html): stack map attribute and label dependencies.
- [Oracle JDK 27 — `CodeBuilder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html) and [`StackMapsOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html): cross-checking current APIs.
- [Java Virtual Machine Specification, §4.7.3 Code Attribute](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.7.3), [§4.7.4 StackMapTable](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.7.4), and [§4.10.1 Type Checking](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.10.1): verification foundations.

**Key takeaway:** `Label` describes a logical position; `BranchInstruction` and `ExceptionCatch` both point to these positions; `StackMapTable` describes types at key points so the JVM can verify the code. When generating or transforming bytecode, manage **labels, operand stack, handlers, and stack maps as an interconnected system**, let the Class-File API generate/reuse frames per its contract, then verify with `ClassFile.verify` and execute on the target JVM. The Class-File API **has been final since JDK 24** and remains relevant on newer JDKs.
