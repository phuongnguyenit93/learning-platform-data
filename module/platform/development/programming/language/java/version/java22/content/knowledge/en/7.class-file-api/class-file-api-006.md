# Reading and Generating Bytecode Instructions, Labels, Branches, and Exception Regions

## Objective

The Class-File API enables Java programs to read, generate, and transform `.class` files without manually parsing individual bytes in the constant pool or calculating jump instruction offsets. When working with method bodies, the API provides two views:

- **Reading bytecode:** `CodeModel` represents a method's `Code` attribute. You traverse `CodeElement`s, including instructions, label targets, and exception table entries.
- **Generating bytecode:** `CodeBuilder` provides mnemonic factory methods such as `iload`, `ifge`, `goto_`, and `ireturn`, while allowing you to create and bind `Label`s to describe control flow.

The Class-File API appeared in JDK 22 as a preview in JEP 457, continued in preview in JDK 23 via JEP 466, and became an official API starting in JDK 24 via JEP 484. The examples in this article use the final API from JDK 24 onward, without requiring `--enable-preview`.

## Bytecode and method control flow

When compiling Java source, the compiler translates `if`, `else`, loops, and `try/catch` into components inside the method's `Code` attribute:

- **Instruction** is an executable JVM command, such as `ILOAD`, `IADD`, `IFGE`, `GOTO`, `IRETURN`.
- **Branch instruction** changes the execution position conditionally or transfers unconditionally to another location.
- **Label** marks a position in the instruction list. Jump instructions and exception handlers reference labels rather than manually calculating bytecode indices.
- **Exception table** describes the protected range of instructions and the handler location that receives an exception if a matching error occurs.
- **Pseudo-instruction** is a descriptive element such as a label target, exception handler, or debug metadata; they are not regular JVM instructions.

```text
MethodModel
    |
    +-- code(): Optional<CodeModel>
             |
             +-- CodeElement in order
             |      +-- Instruction
             |      +-- LabelTarget
             |      +-- ExceptionCatch
             |      +-- PseudoInstruction / Attribute
             |
             +-- exceptionHandlers(): List<ExceptionCatch>
```

The order of elements in `CodeModel` is meaningful. In particular, instruction order determines bytecode flow; do not reorder this list as though it were an unordered collection.

## Reading CodeModel and instructions

`ClassFile.of().parse(...)` reads a `.class` file into a `ClassModel`. From `ClassModel.methods()` you retrieve `MethodModel`s; methods with a body return `Optional<CodeModel>` via `code()`.

The following example prints opcodes, branches, and label targets in each method:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.BranchInstruction;
import java.lang.classfile.instruction.ExceptionCatch;
import java.lang.classfile.instruction.LabelTarget;
import java.nio.file.Path;

public class ReadMethodBytecode {
    public static void main(String[] args) throws IOException {
        ClassModel classModel = ClassFile.of().parse(Path.of(args[0]));

        for (MethodModel method : classModel.methods()) {
            System.out.println("Method: "
                    + method.methodName().stringValue()
                    + method.methodType().stringValue());

            method.code().ifPresent(code -> printCode(code));
        }
    }

    private static void printCode(CodeModel code) {
        for (CodeElement element : code) {
            if (element instanceof LabelTarget target) {
                System.out.println("  label target: " + target.label());
            } else if (element instanceof BranchInstruction branch) {
                System.out.println("  branch: " + branch.opcode()
                        + " -> " + branch.target());
            } else if (element instanceof Instruction instruction) {
                System.out.println("  instruction: " + instruction.opcode());
            }
        }

        for (ExceptionCatch handler : code.exceptionHandlers()) {
            String catchType = handler.catchType()
                    .map(type -> type.asInternalName())
                    .orElse("<catch all>");

            System.out.println("  exception range: "
                    + handler.tryStart() + " .. " + handler.tryEnd()
                    + ", handler=" + handler.handler()
                    + ", type=" + catchType);
        }
    }
}
```

Run with the path to a compiled class file, for example:

```shell
javac -g Sample.java
javac ReadMethodBytecode.java
java ReadMethodBytecode Sample.class
```

Important types in the example:

| Type | Meaning |
|---|---|
| `CodeModel` | Model of a method body; traversable as an `Iterable<CodeElement>`. |
| `CodeElement` | Root type of elements appearing in a method body. |
| `Instruction` | Executable JVM command; `opcode()` returns the mnemonic as an `Opcode`. |
| `BranchInstruction` | Instruction with a jump target; `target()` returns the destination `Label`. |
| `LabelTarget` | Pseudo-instruction marking the position represented by a `Label`. |
| `ExceptionCatch` | Entry in the exception table; contains `tryStart`, `tryEnd`, `handler`, and `catchType`. |

`CodeModel` also provides `exceptionHandlers()` to read the exception table directly. In the streaming representation, an exception entry also appears as a `CodeElement` pseudo-instruction.

### A Label is not a fixed bytecode offset

`Label` is a marker for a position in the instruction list. When reading a class file, a label corresponds to a bytecode index (BCI) in the `Code` attribute. When building or transforming code, labels allow referencing positions without manually calculating BCIs.

When traversing `CodeModel`, `LabelTarget` indicates the label corresponding to the current position. When generating code, `CodeBuilder.newLabel()` creates an unbound label; `labelBinding(label)` binds the label at the current position. Each label must be bound exactly once in the `CodeBuilder` where it is used.

Do not store a BCI and assume it remains valid after bytecode transformation. Adding or removing instructions can shift offsets. During transformations, preserve and manage labels according to the Class-File API model.

## Common branch types

`CodeBuilder` has factory methods matching JVM mnemonics. Commonly used ones include:

| Factory method | Condition or behavior |
|---|---|
| `ifeq(label)` | Jumps if the `int` value on the operand stack equals 0. |
| `ifne(label)` | Jumps if the `int` value is non-zero. |
| `iflt(label)`, `ifge(label)` | Jumps if the `int` is less than 0 or greater than/equal to 0. |
| `if_icmplt(label)`, `if_icmpge(label)` | Compares two `int`s on the stack and jumps based on less-than or greater-than/equal-to. |
| `ifnull(label)`, `ifnonnull(label)` | Jumps depending on whether a reference is `null`. |
| `goto_(label)` | Unconditional jump. Named `goto_` because `goto` is a Java keyword. |
| `tableswitch(...)`, `lookupswitch(...)` | Branches on an `int` value across contiguous or sparse key sets. |

Conditional branches consume operands according to the opcode's rules. Therefore, when generating bytecode, precisely track which values are on the operand stack before each branch instruction.

## Generating bytecode with CodeBuilder

`ClassFile.of().build(...)` creates a new class file. `ClassBuilder.withMethodBody(...)` is a concise way to add a method with a body; the last parameter takes a `Consumer<CodeBuilder>` to emit instructions.

Example of method `abs(int)` constructed with a conditional branch:

```java
Label nonNegative = code.newLabel();

code.iload(0)
    .ifge(nonNegative)
    .iload(0)
    .ineg()
    .ireturn()
    .labelBinding(nonNegative)
    .iload(0)
    .ireturn();
```

Explanation:

1. `iload(0)` pushes the first parameter onto the operand stack.
2. `ifge(nonNegative)` jumps to the label if the value is greater than or equal to 0; this instruction pops the value just pushed to test it.
3. If the condition is false, `iload(0)` reloads the parameter, `ineg()` negates it, and `ireturn()` returns the result.
4. `labelBinding(nonNegative)` binds the current position for the non-negative branch; the code loads the parameter and returns it as-is.

For `static` methods, slot `0` is the first parameter. For instance methods, slot `0` is normally reserved for `this`, so the first parameter starts at slot `1`. `long` and `double` occupy two local variable slots.

## Creating loops with labels and goto

A `for` or `while` loop is typically represented by a loop-start label, a condition-checking branch, and a backward jump to the loop start.

Example creating `sumTo(int n)` to compute the sum from 1 to `n`:

```java
Label loop = code.newLabel();
Label done = code.newLabel();

code.iconst_0().istore(1)       // sum = 0
    .iconst_1().istore(2)       // i = 1
    .labelBinding(loop)
    .iload(2)
    .iload(0)
    .if_icmpgt(done)            // exit if i > n
    .iload(1)
    .iload(2)
    .iadd()
    .istore(1)                  // sum += i
    .iinc(2, 1)                 // i++
    .goto_(loop)
    .labelBinding(done)
    .iload(1)
    .ireturn();
```

Here:

- Slot `0` holds parameter `n`.
- Slot `1` holds local variable `sum`.
- Slot `2` holds local variable `i`.
- `loop` is the target of the backward branch after each iteration.
- `done` is the branch target when the termination condition is met.

This is a loop using `int` variables; if `n` is too large, the sum can overflow just like regular Java `int` addition. When a wider range is needed, use `long` locals and the appropriate `lload`, `ladd`, `lstore`, and `lreturn` instructions.

## Creating exception handlers

In a `.class` file, `try/catch` is stored in the exception table of the `Code` attribute. An entry describes:

- `tryStart`: start of the protected instruction region.
- `tryEnd`: end of the protected instruction region; this is an exclusive boundary (not including the instruction at the end position).
- `handler`: start position of the exception-handling block.
- `catchType`: exception type to catch; an empty value means catch all exceptions and errors.

`CodeBuilder.exceptionCatch(start, end, handler, catchType)` adds an entry with a specific catch type. `exceptionCatchAll(start, end, handler)` adds a catch-all entry.

When the JVM transfers control to a handler, the exception object is placed on the operand stack. The handler must consume or store that object using `pop`, `astore`, or an appropriate instruction before proceeding with further operations.

Example creating `safeDivide(int a, int b)`. On division by 0, the method catches `ArithmeticException` and returns `-1`:

```java
Label tryStart = code.newLabel();
Label tryEnd = code.newLabel();
Label handler = code.newLabel();

code.labelBinding(tryStart)
    .iload(0)
    .iload(1)
    .idiv()
    .ireturn()
    .labelBinding(tryEnd)
    .labelBinding(handler)
    .pop()                       // discard ArithmeticException from operand stack
    .iconst_m1()
    .ireturn()
    .exceptionCatch(
            tryStart,
            tryEnd,
            handler,
            ClassDesc.of("java.lang.ArithmeticException"));
```

The normal path ends at `ireturn`. If `idiv` throws `ArithmeticException`, the JVM looks up the matching entry in the exception table and transfers to `handler`; `pop()` discards the exception object and returns `-1`.

When multiple exception handlers have overlapping protected regions, the order of entries in the exception table matters: the JVM picks the first matching handler. Order entries according to the intended catch order, from specific types to more general types if needed.

## Complete example: generating a class with branches, loops, and try/catch

The following program creates `GeneratedFlow.class` with three static methods:

- `abs(int)`: creates an `ifge` branch.
- `sumTo(int)`: creates a loop using `Label`, `if_icmpgt`, and `goto_`.
- `safeDivide(int, int)`: creates an exception table to catch `ArithmeticException`.

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

import static java.lang.constant.ConstantDescs.CD_Object;
import static java.lang.constant.ConstantDescs.CD_int;

public class GenerateControlFlowClass {
    private static final int PUBLIC_STATIC =
            ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC;

    public static void main(String[] args) throws Exception {
        ClassDesc generatedClass = ClassDesc.of("GeneratedFlow");

        byte[] bytes = ClassFile.of().build(generatedClass, classBuilder ->
                classBuilder
                        .withVersion(ClassFile.JAVA_24_VERSION, 0)
                        .withFlags(ClassFile.ACC_PUBLIC | ClassFile.ACC_FINAL)
                        .withSuperclass(CD_Object)

                        .withMethodBody(
                                "abs",
                                MethodTypeDesc.of(CD_int, CD_int),
                                PUBLIC_STATIC,
                                code -> {
                                    var nonNegative = code.newLabel();

                                    code.iload(0)
                                        .ifge(nonNegative)
                                        .iload(0)
                                        .ineg()
                                        .ireturn()
                                        .labelBinding(nonNegative)
                                        .iload(0)
                                        .ireturn();
                                })

                        .withMethodBody(
                                "sumTo",
                                MethodTypeDesc.of(CD_int, CD_int),
                                PUBLIC_STATIC,
                                code -> {
                                    var loop = code.newLabel();
                                    var done = code.newLabel();

                                    code.iconst_0().istore(1)
                                        .iconst_1().istore(2)
                                        .labelBinding(loop)
                                        .iload(2)
                                        .iload(0)
                                        .if_icmpgt(done)
                                        .iload(1)
                                        .iload(2)
                                        .iadd()
                                        .istore(1)
                                        .iinc(2, 1)
                                        .goto_(loop)
                                        .labelBinding(done)
                                        .iload(1)
                                        .ireturn();
                                })

                        .withMethodBody(
                                "safeDivide",
                                MethodTypeDesc.of(CD_int, CD_int, CD_int),
                                PUBLIC_STATIC,
                                code -> {
                                    var tryStart = code.newLabel();
                                    var tryEnd = code.newLabel();
                                    var handler = code.newLabel();

                                    code.labelBinding(tryStart)
                                        .iload(0)
                                        .iload(1)
                                        .idiv()
                                        .ireturn()
                                        .labelBinding(tryEnd)
                                        .labelBinding(handler)
                                        .pop()
                                        .iconst_m1()
                                        .ireturn()
                                        .exceptionCatch(
                                                tryStart,
                                                tryEnd,
                                                handler,
                                                ClassDesc.of("java.lang.ArithmeticException"));
                                })
        );

        Files.write(Path.of("GeneratedFlow.class"), bytes);
    }
}
```

Run the class-generating program:

```shell
javac GenerateControlFlowClass.java
java GenerateControlFlowClass
```

Then create a program calling the generated methods:

```java
public class RunGeneratedFlow {
    public static void main(String[] args) {
        System.out.println(GeneratedFlow.abs(-7));
        System.out.println(GeneratedFlow.sumTo(5));
        System.out.println(GeneratedFlow.safeDivide(20, 0));
    }
}
```

Run:

```shell
javac RunGeneratedFlow.java
java RunGeneratedFlow
javap -c -v GeneratedFlow
```

Program output:

```text
7
15
-1
```

`javap -c -v` displays bytecode, branch offsets, and the exception table so you can verify them against the labels and handlers you created. `javap` is a class-file inspection tool; the class generation above is performed with the Class-File API.

## Stack maps and bytecode validity

A method with branches or exception handlers needs consistent operand stack and local variable states at control-flow merge points. The JVM uses `StackMapTable` to support type verification in bytecode.

By default, the Class-File API uses `StackMapsOption.STACK_MAPS_WHEN_REQUIRED`: it generates stack maps or reuses existing data if compatible. When manually generating or transforming bytecode, keep control flow valid so stack map generation succeeds.

`DROP_STACK_MAPS` is only suitable when the program supplies the required `StackMapTable` itself. If code has branches or exception handlers and stack maps are dropped without providing a corresponding table, the class file may fail JVM verification.

Points to check when generating bytecode:

- Every label referenced by a branch or exception table must be bound exactly once in the same `CodeBuilder`.
- Merging branches must have compatible operand stack types.
- Handlers must handle the exception object present on the operand stack.
- Local variable slots must have the right type and index; `long` and `double` occupy two slots.
- Instructions must leave a stack shape matching the subsequent path and the method's return type.
- The `tryStart` to `tryEnd` region must cover the exact instructions to be protected.
- Do not create branches to invalid positions or leave dead code that causes stack map generation to fail.

After generating the file, you can use `javap -c -v` to inspect the structure, then load the class and invoke its methods in a test program. The Class-File API helps construct and check class structures; it does not replace testing program behavior.

## Choosing the right approach for writing bytecode

| Need | Approach |
|---|---|
| Create a simple branch | Use factory methods such as `ifeq`, `ifge`, `if_icmpgt`, `goto_`. |
| Create loops or complex control flow | Use `newLabel`, `labelBinding`, and branch instructions to control positions. |
| Create standard `if/else` | You can use `CodeBuilder.ifThen`, `ifThenElse` at a higher abstraction level. |
| Register exact exception handling regions | Use `exceptionCatch` or `exceptionCatchAll` with start, end, and handler labels. |
| Read existing bytecode | Traverse `CodeModel` and classify `Instruction`, `BranchInstruction`, `LabelTarget`, `ExceptionCatch`. |
| Transform existing bytecode | Use `CodeTransform`/`CodeBuilder.transforming` and preserve relationships between branch targets, labels, and exception ranges. |

For code generated from Java source, manual bytecode generation is usually unnecessary. The Class-File API is useful when building compilers, agents, instrumentation, analysis tools, or libraries that need to generate and transform class files at a low level.

## References

### JEPs

- [JEP 457 — Class-File API (Preview, JDK 22)](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview, JDK 23)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API (JDK 24)](https://openjdk.org/jeps/484)

### Java SE API

- [Java SE 27 API — `CodeModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html)
- [Java SE 27 API — `CodeElement`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeElement.html)
- [Java SE 27 API — `CodeBuilder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [Java SE 27 API — `Label`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Label.html)
- [Java SE 27 API — `BranchInstruction`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/BranchInstruction.html)
- [Java SE 27 API — `ExceptionCatch`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/ExceptionCatch.html)
- [Java SE 27 API — `ClassFile.StackMapsOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html)
- [Java Virtual Machine Specification — The `Code` Attribute](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.7.3)
- [Java Virtual Machine Specification — Instructions](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-6.html#jvms-6.5)
