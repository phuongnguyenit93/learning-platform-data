# Reading ClassModel, FieldModel, MethodModel, and CodeModel

## 1. Objectives and Class-File API Status

This lesson belongs to the **Class-File API** chapter of module `JAVA_VERSION_JAVA24`. Upon completion, you will be able to use the standard Java API to read `.class` files, navigate from `ClassModel` to `FieldModel`, `MethodModel`, and then `CodeModel`, extract names, descriptors, flags, and opcodes, while understanding bytecode version limits and lazy parsing.

> **Current Status (11/2026):** JDK 24 standardized the Class-File API under **JEP 484**, following two previews in JDK 22 (JEP 457) and 23 (JEP 466). This API continues to exist in JDK 25, 26, and subsequent releases. **`--enable-preview` is not required** to use `java.lang.classfile` classes on JDK 24 and later. JDK 24 is a non-LTS release whose regular update cycle has ended; new production projects should use a vendor-supported JDK, such as JDK 25 LTS. When maintaining code dependent on JDK 24, keep a compatibility test suite matching the exact version in use.

In the context of learning Java 24 capabilities, class-file reading tools help inspect the bytecode of programs using Stream Gatherers, virtual threads, or new APIs. Analyzing a class file does not automatically enable AOT, alter cryptographic mechanisms, or transform running classes: the APIs in this lesson only **read static structure**.

## 2. Four Model Layers to Distinguish

A `.class` file contains the constant pool, class metadata, a list of fields, a list of methods, and attributes. The standard API represents these parts using immutable **models** that can be traversed sequentially or accessed via accessors.

```text
.class (as byte[])
  |
  v
ClassFile.of().parse(Path / byte[])
  |
  v
ClassModel
  |-- thisClass(), flags(), majorVersion(), constantPool()
  |-- fields() --> FieldModel [0..n]
  |                 |-- fieldName(), fieldType()
  |                 `-- flags(), attributes()
  |
  `-- methods() --> MethodModel [0..n]
                    |-- methodName(), methodType()
                    |-- flags(), attributes()
                    `-- code(): Optional<CodeModel>
                                  |-- Instruction
                                  |-- PseudoInstruction / metadata
                                  `-- exceptionHandlers()
```

| Model | Meaning | Representative APIs |
|---|---|---|
| `ClassModel` | Describes an entire class file | `thisClass()`, `majorVersion()`, `minorVersion()`, `fields()`, `methods()`, `constantPool()` |
| `FieldModel` | Describes a field of the class | `fieldName()`, `fieldType()`, `fieldTypeSymbol()`, `flags()` |
| `MethodModel` | Describes a method/constructor at the JVM level | `methodName()`, `methodType()`, `methodTypeSymbol()`, `code()` |
| `CodeModel` | Models the bytecode body of a method | `elementStream()`, `for` loop, `exceptionHandlers()` |
| `CodeAttribute` | A form of `CodeModel` reflecting the `Code` attribute read from a class file | `codeLength()`, `maxStack()`, `maxLocals()`, `codeArray()` |

`ClassModel`, `FieldModel`, `MethodModel`, `CodeModel`, `Instruction`, and `CodeElement` belong to `java.lang.classfile`; `CodeAttribute` belongs to `java.lang.classfile.attribute`; `InvokeInstruction` belongs to `java.lang.classfile.instruction`.

**Note:** `CodeModel` does not directly expose `maxStack()` or `maxLocals()` in JDK 24. Those methods live on `CodeAttribute`. Distinguishing the two interfaces early avoids many errors when writing tools.

## 3. Creating a Sample Class File

Create `SampleTarget.java`:

```java
public class SampleTarget {
    private final int offset = 7;

    public int add(int value) {
        return value + offset;
    }

    public static void main(String[] args) {
        System.out.println(new SampleTarget().add(5));
    }
}
```

First verify that both `java --version` and `javac --version` report **24**, then run:

```bash
javac -d out SampleTarget.java
java -cp out SampleTarget
```

The output is `12`, and the class file to read is at `out/SampleTarget.class`. If compiled with JDK 24 defaults, this file has **major version 68**, typically with minor version `0`. To compare using the tools bundled with the JDK:

```bash
javap -p -c out/SampleTarget.class
javap -verbose out/SampleTarget.class
```

`javap` is useful for manual inspection; when you need structured results, searching, testing, or statistics across thousands of class files, the Class-File API lets you write analysis programs directly.

## 4. ClassModel: Reading Class Name, Version, and Members

How to open a `.class` file on JDK 24:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ClassHeader {
    public static void main(String[] args) throws IOException {
        ClassModel model = ClassFile.of()
                .parse(Path.of("out/SampleTarget.class"));

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.printf("Version: %d.%d%n",
                model.majorVersion(), model.minorVersion());
        System.out.println("Flags: " + model.flags().flags());
        System.out.println("Fields: " + model.fields().size());
        System.out.println("Methods: " + model.methods().size());
    }
}
```

`ClassFile.of()` creates a default read/write context; `parse(Path)` reads the class file and returns a `ClassModel`. If the data is already in memory, you can use `ClassFile.of().parse(byte[])` without writing to disk.

The APIs have distinct meanings:

- `thisClass()` returns a `ClassEntry` from the constant pool. `asInternalName()` produces the JVM-form name, e.g., `org/example/Service`, differing from the Java name `org.example.Service`. You can use `asSymbol()` to obtain a `ClassDesc`.
- `majorVersion()`/`minorVersion()` describe the **class-file format**, not the JVM version running the tool. Java 21 corresponds to major `65`, Java 24 to `68`, and Java 25 to `69`.
- `flags()` returns `AccessFlags`; `flags().flags()` is a set of `AccessFlag`, and `flags().has(AccessFlag.PUBLIC)` tests a specific flag.
- `fields()`/`methods()` return the lists of fields/methods **declared in the class file**, not automatically including members inherited from superclasses.
- `superclass()` returns `Optional<ClassEntry>`; some classes have no superclass, such as `java.lang.Object`.
- `constantPool()` provides a read-only view of the constant pool, parsed on demand.

**The Class-File API does not call `Class.forName` and does not run static initializers** of the analyzed class. This is especially useful when inspecting bytecode of libraries that cannot yet be executed in the current environment.

## 5. FieldModel: Field Name, Descriptor, and Flags

Given a `ClassModel model` variable, iterate directly:

```java
for (FieldModel field : model.fields()) {
    String name = field.fieldName().stringValue();
    String descriptor = field.fieldType().stringValue();

    System.out.printf("Field %s : %s; flags=%s%n",
            name, descriptor, field.flags().flags());
}
```

`fieldName()` and `fieldType()` return constant pool `Utf8Entry` values; calling `.stringValue()` extracts the string. If you need a structured type representation without loading classes, use `fieldTypeSymbol()`, which returns a `ClassDesc`.

Common JVM field descriptors:

| Descriptor | Java Type |
|---|---|
| `I` | `int` |
| `J` | `long` |
| `Z` | `boolean` |
| `D` | `double` |
| `Ljava/lang/String;` | `String` |
| `[I` | `int[]` |
| `[Ljava/lang/String;` | `String[]` |

The `offset` field in the example has descriptor `I` and flags `PRIVATE`, `FINAL`.

**Descriptors and generic signatures are not identical.** A `List<String>` field typically has descriptor `Ljava/util/List;` due to type erasure; detailed generic info may reside in the `Signature` attribute. Use `attributes()` or `findAttribute(...)` with the appropriate attribute type when reading generics/annotations; do not infer them from a single descriptor string.

## 6. MethodModel: Method Descriptor and Optional<CodeModel>

Reading the method list:

```java
for (MethodModel method : model.methods()) {
    System.out.printf("Method %s%s; flags=%s%n",
            method.methodName().stringValue(),
            method.methodType().stringValue(),
            method.flags().flags());

    if (method.code().isPresent()) {
        System.out.println("  has Code");
    } else {
        System.out.println("  no Code");
    }
}
```

`methodName()` and `methodType()` also return `Utf8Entry`. `methodTypeSymbol()` returns a `MethodTypeDesc` when a symbolic descriptor is desired.

| Java Code | JVM Name | Descriptor |
|---|---|---|
| Constructor `SampleTarget()` | `<init>` | `()V` |
| `int add(int value)` | `add` | `(I)I` |
| `void main(String[] args)` | `main` | `([Ljava/lang/String;)V` |

The part inside `(...)` represents parameters; the trailing part is the return type (`V` corresponds to `void`). A static initializer is represented as `<clinit>` if present in the class file.

**Why is `code()` Optional?** `abstract` or `native` methods have no `Code` attribute, so `method.code()` returns `Optional.empty()`. Regular methods and constructors have bytecode. Never call `method.code().get()` without checking; use `ifPresent`, `isEmpty`, or `orElseThrow` after checking.

## 7. CodeModel: Traversing Bytecode Instead of Decoding byte[] Manually

`CodeModel` represents the contents of the `Code` attribute as `CodeElement` items. Among them:

- `Instruction` is an executable JVM instruction: `ILOAD_1`, `IADD`, `GETFIELD`, `INVOKEVIRTUAL`, `IRETURN`, etc.
- `PseudoInstruction` and auxiliary elements can represent jump targets/labels, source line info, local variables, or exception metadata.
- `exceptionHandlers()` returns the method's table of catch regions.

Example counting opcodes:

```java
method.code().ifPresent(code -> {
    int count = 0;

    for (CodeElement element : code) {
        if (element instanceof Instruction instruction) {
            count++;
            System.out.println("  " + instruction.opcode());
        }
    }

    System.out.println("instructionCount = " + count);
    System.out.println("exceptionHandlers = "
            + code.exceptionHandlers().size());
});
```

When only the instruction count is needed:

```java
long count = code.elementStream()
        .filter(element -> element instanceof Instruction)
        .count();
```

Here `code` is a `CodeModel` obtained from `method.code()`; do not use the second snippet outside that context. **The number of `CodeElement` instances differs from the number of `Instruction` instances**, and the instruction count also differs from the **byte** length of the bytecode because an instruction can be longer than one byte.

### Reading Invocations

`InvokeInstruction` represents JVM calls such as `INVOKESTATIC`, `INVOKEVIRTUAL`, `INVOKESPECIAL`, and `INVOKEINTERFACE`:

```java
for (CodeElement element : code) {
    if (element instanceof InvokeInstruction call) {
        System.out.printf("Call %s.%s %s%n",
                call.owner().asInternalName(),
                call.name().stringValue(),
                call.type().stringValue());
    }
}
```

When analyzing `SampleTarget`, you can observe the `<init>` constructor, the `add` method, and `PrintStream.println`. Note that `invokedynamic` uses `InvokeDynamicInstruction`, which is distinct from `InvokeInstruction`. Building a comprehensive call graph also requires accounting for dynamic linking, reflection, native calls, and calls that cannot be determined solely from static bytecode.

### When to Use CodeAttribute?

`CodeAttribute` (not `CodeModel` in general) provides accessors reflecting the `Code` structure read from the file:

```java
if (code instanceof CodeAttribute attr) {
    System.out.printf("bytes=%d maxStack=%d maxLocals=%d%n",
            attr.codeLength(), attr.maxStack(), attr.maxLocals());
}
```

- `codeLength()` is the number of **bytes** in the code instructions.
- `maxStack()` is the maximum number of operand stack slots.
- `maxLocals()` is the maximum number of local variable array slots.
- `codeArray()` returns the raw instruction bytes if low-level binary handling is truly needed.

Prefer reading `Instruction` via the model to avoid manually computing opcode sizes, branch offsets, and constant pool references from a `byte[]`.

## 8. Complete Program Reading All Four Models

Save as `InspectClassFile.java` alongside `SampleTarget.java`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.CodeAttribute;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public class InspectClassFile {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java InspectClassFile <path-to-class-file>");
            return;
        }

        ClassModel clazz = ClassFile.of().parse(Path.of(args[0]));
        System.out.println("Class: " + clazz.thisClass().asInternalName());
        System.out.printf("Version: %d.%d%n",
                clazz.majorVersion(), clazz.minorVersion());
        System.out.println("Class flags: " + clazz.flags().flags());

        for (FieldModel field : clazz.fields()) {
            System.out.printf("Field %s : %s; flags=%s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue(),
                    field.flags().flags());
        }

        for (MethodModel method : clazz.methods()) {
            System.out.printf("Method %s%s; flags=%s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue(),
                    method.flags().flags());

            if (method.code().isEmpty()) {
                System.out.println("  <no Code attribute>");
                continue;
            }

            CodeModel code = method.code().orElseThrow();
            int instructionCount = 0;

            for (CodeElement element : code) {
                if (element instanceof Instruction instruction) {
                    instructionCount++;
                    System.out.println("  " + instruction.opcode());
                }
                if (element instanceof InvokeInstruction invocation) {
                    System.out.printf("    call %s.%s %s%n",
                            invocation.owner().asInternalName(),
                            invocation.name().stringValue(),
                            invocation.type().stringValue());
                }
            }

            System.out.println("  instructionCount=" + instructionCount);
            System.out.println("  handlers=" + code.exceptionHandlers().size());

            if (code instanceof CodeAttribute attr) {
                System.out.printf("  bytes=%d maxStack=%d maxLocals=%d%n",
                        attr.codeLength(), attr.maxStack(), attr.maxLocals());
            }
        }
    }
}
```

Use JDK 24 (no preview needed):

```bash
javac -d out SampleTarget.java InspectClassFile.java
java -cp out InspectClassFile out/SampleTarget.class
```

Output looks like (long opcode lists abbreviated):

```text
Class: SampleTarget
Version: 68.0
Class flags: [PUBLIC, SUPER]
Field offset : I; flags=[PRIVATE, FINAL]
Method <init>()V; flags=[PUBLIC]
  ...
Method add(I)I; flags=[PUBLIC]
  ...
Method main([Ljava/lang/String;)V; flags=[PUBLIC, STATIC]
  ...
```

This is an **illustrative example**: the printed order of `Set<AccessFlag>`, exact opcodes, instruction counts, and debug metadata depend on the compiler and compiler flags. Descriptors, method names, and major version from files compiled with default JDK 24 are more reliable points of comparison.

You can continue running it against `out/InspectClassFile.class` or any `.class` file whose format is supported by the JDK in use. On Windows PowerShell/CMD, if a path contains spaces, enclose the file path in double quotes.

## 9. Element Traversal or Accessors?

Both approaches are official JDK 24 APIs:

**Accessors** — useful when you only care about fields and methods:

```java
for (FieldModel f : clazz.fields()) {
    System.out.println(f.fieldName().stringValue());
}
for (MethodModel m : clazz.methods()) {
    System.out.println(m.methodName().stringValue());
}
```

**Element traversal** — useful when analyzing a wider range of elements:

```java
for (ClassElement element : clazz) {
    switch (element) {
        case FieldModel f ->
            System.out.println("field " + f.fieldName().stringValue());
        case MethodModel m ->
            System.out.println("method " + m.methodName().stringValue());
        default -> { }
    }
}
```

`ClassModel` is an `Iterable<ClassElement>`, `MethodModel` is an `Iterable<MethodElement>`, and `CodeModel` is an `Iterable<CodeElement>`. You can also use `elementStream()` and Stream pipelines for filtering and statistics. Pattern matching in this example was already a standard Java feature prior to JDK 24 and does not require preview.

## 10. Performance, Errors, and Practical Limits

Models are **immutable** in the public API and support **lazy parsing**. This means a successful `parse(...)` **does not guarantee** that all attributes or instructions are valid: when accessing deeper into `FieldModel`, `MethodModel`, or `CodeModel`, the parser may still throw `IllegalArgumentException`. Because data is parsed on demand, Oracle also notes that sharing the same model across multiple threads is not inherently thread-safe.

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `NoSuchFileException` or `IOException` | Wrong path, not yet compiled, or lacking read permissions. | Check files in the `out` directory and access permissions. |
| `IllegalArgumentException` when parsing or traversing deeply | Corrupted class file or version higher than the JDK can read. | Use a matching JDK, log the failing file, and do not assume `parse` validated all data. |
| `method.code()` is empty | `abstract` or `native` method has no bytecode. | Handle `Optional.empty()`. |
| `code.maxStack()` does not compile | The method belongs to `CodeAttribute`, not `CodeModel`. | Check `code instanceof CodeAttribute attr` before calling. |
| `CodeElement` count differs from actual opcode count | Includes pseudo-instructions and metadata. | Count only `element instanceof Instruction`. |
| Local variable names or source line numbers missing | Class file lacks debug info or traversal options omit metadata. | Try `javac -g`, `javap -v`, and inspect `ClassFile.Option` settings. |
| Descriptor does not show `List<String>` | Generic type erasure; details may be in the `Signature` attribute. | Read the appropriate attributes. |
| Running code on an older JDK reports missing `java.lang.classfile` | API is standard only from JDK 24. | Use JDK 24+ or a bytecode analysis solution compatible with older baselines. |

In tools reading untrusted files, limit input size, file count, runtime, and memory. Do not load or execute a class file merely to inspect metadata. To inspect classes **already loaded at runtime**, reflection (`Class.getDeclaredMethods()`, etc.) is usually more appropriate; conversely, reflection does not let you traverse opcodes like the Class-File API does.

Third-party libraries such as ASM remain valuable for projects with legacy compatibility requirements; however, starting from Java 24, new tools can choose the **standard Class-File API** without depending on internal JDK APIs like `jdk.internal.org.objectweb.asm`.

## 11. Exercises and Checklist

1. Add a field `private String name;` to `SampleTarget`, recompile, and find the descriptor `Ljava/lang/String;`.
2. Add a method `static long multiply(long a, long b)`, predict the descriptor `(JJ)J`, and verify it using the program.
3. Create an interface with an `abstract` method; observe `MethodModel.code().isEmpty()`.
4. Count the `INVOKEVIRTUAL`, `INVOKESPECIAL`, and `INVOKESTATIC` opcodes in bytecode; explain why this statistic is not yet a complete call graph.
5. Compile `SampleTarget` with `javac --release 21 -d out21 SampleTarget.java`, read major version **65**, and compare with **68** of JDK 24.
6. Use JDK 25 or later to parse a class file of that same version; explain the difference between the **tool's** version and the **target file's** version.

**Completion checklist:**

- [ ] Know `ClassFile.of().parse(Path)` and `parse(byte[])`.
- [ ] Distinguish `ClassModel`, `FieldModel`, `MethodModel`, and `CodeModel`.
- [ ] Read names, descriptors, flags, and class-file version.
- [ ] Properly handle `Optional<CodeModel>` and methods lacking `Code`.
- [ ] Distinguish `Instruction` from other `CodeElement` types.
- [ ] Know that `maxStack`, `maxLocals`, and `codeLength` belong to `CodeAttribute`.
- [ ] Understand lazy parsing, errors that may surface on deep access, and thread-safety limits.
- [ ] Run the examples on JDK 24+ **without enabling preview**.

## Official References

1. [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) — standard Class-File API since Java 24.
2. [Oracle JDK 24 — JVM APIs](https://docs.oracle.com/en/java/javase/24/vm/jvm-apis.html) — immutable, tree, and lazy parsing principles.
3. [Oracle JDK 24 — Package java.lang.classfile](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — guide to reading models and elements.
4. [Oracle JDK 24 — ClassFile](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — parsing from Path or byte array.
5. [Oracle JDK 24 — ClassModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html) — class name, version, fields, and methods.
6. [Oracle JDK 24 — FieldModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/FieldModel.html) — field name/type/flags.
7. [Oracle JDK 24 — MethodModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodModel.html) — method descriptor and Optional code.
8. [Oracle JDK 24 — CodeModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeModel.html) — method body contents.
9. [Oracle JDK 24 — CodeAttribute](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/CodeAttribute.html) — codeLength, maxStack, maxLocals.
10. [Oracle JDK 24 — InvokeInstruction](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html) — method calls in bytecode.
11. [Oracle JDK 26 — Package java.lang.classfile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html) — API continues to be supported in newer JDKs.
