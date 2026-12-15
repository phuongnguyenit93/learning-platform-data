# Reading Class Bytes into ClassModel and Traversing Structure via the Element Model

A `.class` file contains many components of a Java program: class name, superclass, interfaces, fields, methods, attributes, constant pool, and the bytecode of each method. When building code analysis tools, dependency checkers, or bytecode readers, we need a way to access these components without manually decoding the JVM binary format.

The **Class-File API** provides a Java model for that structure. The API resides in the `java.lang.classfile` package; the `ClassFile.parse(...)` method parses class data into a `ClassModel`. From the root model, a program can directly access the field/method lists or traverse elements sequentially following the hierarchical structure of the class file.

The Class-File API appeared in preview in Java 22 under JEP 457, continued in preview in Java 23 under JEP 466, and became a stable API starting in Java 24 under JEP 484. This article uses the final API from Java 24 onward and current JDK documentation; it does not use preview APIs or internal packages without compatibility guarantees.

## 1. From class bytes to ClassModel

`ClassFile` is the starting point for reading a class file. Create a context with `ClassFile.of()`, then call `parse` with binary data or a file path:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(Path.of("out/com/example/Order.class"));
```

If the program already has data as a `byte[]`, it can be parsed as follows:

```java
import java.nio.file.Files;
import java.nio.file.Path;

byte[] classBytes = Files.readAllBytes(Path.of("Order.class"));
ClassModel model = ClassFile.of().parse(classBytes);
```

Two commonly used overloads:

| Method | Input | Possible errors |
| --- | --- | --- |
| `ClassFile.parse(byte[])` | Byte array containing a class file | `IllegalArgumentException` if the data is malformed or the class version is unsupported by the runtime |
| `ClassFile.parse(Path)` | Path to a `.class` file | `IOException` when reading the file; `IllegalArgumentException` if the class file is invalid or unsupported |

`ClassModel` is a model describing a class file. It is not an instance of the class being analyzed, and parsing does not mean loading or executing that class. Thus, tools can read metadata and bytecode from a file without calling `Class.forName` to initialize the class.

## 2. ClassModel as the root model of the class-file structure

A `ClassModel` provides accessors to quickly retrieve the parts commonly needed for analysis:

| Accessor | Information |
| --- | --- |
| `thisClass()` | Name of the class described in the file |
| `superclass()` | Superclass, if present |
| `interfaces()` | Implemented interfaces |
| `flags()` | Access flags of the class |
| `majorVersion()` | Major version of the class-file format |
| `minorVersion()` | Minor version of the class-file format |
| `fields()` | List of `FieldModel` |
| `methods()` | List of `MethodModel` |
| `constantPool()` | Constant pool model |
| `attributes()` | Class attributes |

Example reading overview information:

```java
System.out.println("Class: " + model.thisClass().asInternalName());
System.out.println("Major version: " + model.majorVersion());
System.out.println("Minor version: " + model.minorVersion());

model.superclass().ifPresent(parent ->
        System.out.println("Superclass: " + parent.asInternalName()));

model.interfaces().forEach(iface ->
        System.out.println("Interface: " + iface.asInternalName()));
```

`asInternalName()` returns the name in JVM internal format, where dots are replaced with slashes, such as `com/example/Order`. This is the name used inside the class file; if a user-facing display name is needed, the program can replace `/` with `.`.

## 3. Traversing fields and methods using accessors

If you only need to read the list of fields and methods, using `fields()` and `methods()` directly is the simplest approach.

```java
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;

static void printMembers(ClassModel model) {
    System.out.println("Fields:");
    for (FieldModel field : model.fields()) {
        System.out.printf("  %s : %s%n",
                field.fieldName().stringValue(),
                field.fieldType().stringValue());
    }

    System.out.println("Methods:");
    for (MethodModel method : model.methods()) {
        System.out.printf("  %s %s%n",
                method.methodName().stringValue(),
                method.methodType().stringValue());
    }
}
```

`FieldModel` describes a field, and `MethodModel` describes a method. The values of `fieldType()` and `methodType()` are descriptors in JVM format, such as `Ljava/lang/String;` or `(I)Ljava/lang/String;`. Descriptors describe types at the bytecode level, not pre-formatted Java type strings.

`MethodModel.code()` returns `Optional<CodeModel>` because not every method has a bytecode body. Abstract and native methods typically do not have a `Code` attribute. When needing to read bytecode, always check the `Optional` first:

```java
for (MethodModel method : model.methods()) {
    method.code().ifPresent(code -> {
        System.out.println("Method has bytecode: "
                + method.methodName().stringValue());
    });
}
```

## 4. Traversing a class via the element model

In addition to accessors, `ClassModel` is an `Iterable<ClassElement>` and a `CompoundElement<ClassElement>`. This allows traversing member elements in the structural order of the class file.

Elements can include `FieldModel`, `MethodModel`, and other kinds of attributes or components. Pattern matching can be used to handle specific types of interest:

```java
import java.lang.classfile.ClassElement;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;

static void inspectElements(ClassModel model) {
    for (ClassElement element : model) {
        switch (element) {
            case FieldModel field -> System.out.println(
                    "Field: " + field.fieldName().stringValue());
            case MethodModel method -> System.out.println(
                    "Method: " + method.methodName().stringValue());
            default -> {
                // Other element types do not need to be handled in this example.
            }
        }
    }
}
```

This traversal style is suitable when a tool wants to handle multiple kinds of class-file components in the same loop. If only fields or methods are needed, the accessors in the previous section are clearer and more direct.

## 5. Deep traversal from class to method bytecode

The Class-File API organizes models in a hierarchical structure:

```mermaid
flowchart TD
    A[ClassModel] --> B[ClassElement]
    B --> C[FieldModel]
    B --> D[MethodModel]
    B --> E[Class attributes]
    D --> F[MethodElement]
    F --> G[CodeModel]
    F --> H[Method attributes]
    G --> I[CodeElement]
    I --> J[Instruction]
    I --> K[Debug and pseudo elements]
```

`MethodModel` is also a `CompoundElement`, so its `MethodElement`s can be traversed. `CodeModel` models the `Code` attribute and contains `CodeElement`s. Instructions are represented by types in the `java.lang.classfile.instruction` package.

Example listing method invocation instructions across all methods of a class:

```java
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;

static void printMethodCalls(ClassModel model) {
    for (MethodModel method : model.methods()) {
        method.code().ifPresent(code -> {
            for (CodeElement element : code) {
                if (element instanceof InvokeInstruction call) {
                    String owner = call.owner().asInternalName();
                    String name = call.name().stringValue();
                    String descriptor = call.type().stringValue();

                    System.out.printf("%s -> %s.%s%s%n",
                            method.methodName().stringValue(),
                            owner,
                            name,
                            descriptor);
                }
            }
        });
    }
}
```

`InvokeInstruction` describes a method call instruction such as `invokevirtual`, `invokestatic`, `invokespecial`, or `invokeinterface`. From the instruction, the program can obtain the owning class/interface, the method name, and the call descriptor.

Not every `CodeElement` is an executable instruction. A code model can also contain supporting elements such as labels, source line information, and debug metadata. If you are only analyzing bytecode instructions, check specific types such as `InvokeInstruction` or `Instruction` instead of assuming every element is an opcode.

## 6. Traversing elements using elementStream

`CompoundElement`s provide `elementStream()`, `elementList()`, `forEach(...)`, and an iterator. You can use the Stream API to combine traversal with filtering, mapping, or collecting results.

Example counting instructions across all methods that have a bytecode body:

```java
import java.lang.classfile.instruction.Instruction;

long instructionCount = model.methods().stream()
        .flatMap(method -> method.code().stream())
        .flatMap(code -> code.elementStream())
        .filter(Instruction.class::isInstance)
        .count();

System.out.println("Instruction count: " + instructionCount);
```

`Optional.stream()` converts `Optional<CodeModel>` into a stream of 0 or 1 element. Therefore, methods without code automatically contribute no elements to the pipeline.

The next example collects classes referenced by method invocation instructions:

```java
import java.lang.classfile.MethodModel;
import java.util.LinkedHashSet;
import java.util.Set;
import java.lang.classfile.instruction.InvokeInstruction;

Set<String> dependencies = new LinkedHashSet<>();

for (MethodModel method : model.methods()) {
    method.code().ifPresent(code -> {
        code.elementStream()
                .filter(InvokeInstruction.class::isInstance)
                .map(InvokeInstruction.class::cast)
                .map(call -> call.owner().asInternalName())
                .forEach(dependencies::add);
    });
}

dependencies.forEach(System.out::println);
```

This is dependency analysis at the method-call instruction level. For a complete dependency analysis of a class, you also need to inspect `FieldInstruction`, field/method descriptor types, superclass, interfaces, annotations, constant pool, and other instruction types that can reference types.

## 7. Complete example: building a class-file reader tool

The following program takes a path to a `.class` file, parses it into a `ClassModel`, and prints the class name, format version, fields, methods, and instruction count in each method.

```java
// ClassInspector.java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.Instruction;
import java.nio.file.Path;

public class ClassInspector {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassInspector <class-file-path>");
        }

        Path classPath = Path.of(args[0]);
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.printf("Class-file version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            long count = method.code()
                    .map(code -> code.elementStream()
                            .filter(Instruction.class::isInstance)
                            .count())
                    .orElse(0L);

            System.out.printf("  %s %s | instructions=%d%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue(),
                    count);
        }
    }
}
```

Assuming `Sample.class` already exists, you can compile and run the tool using JDK 24 or later:

```bash
javac --release 24 -d out Sample.java
javac ClassInspector.java
java ClassInspector out/Sample.class
```

Example output:

```text
Class: Sample
Class-file version: 68.0
Fields:
  name : Ljava/lang/String;
Methods:
  <init> (Ljava/lang/String;)V | instructions=3
  getName ()Ljava/lang/String; | instructions=2
  main ([Ljava/lang/String;)V | instructions=5
```

The instruction count and output depend on the compiled source code. Abstract or native methods can have an instruction count of 0 because they have no `CodeModel`.

## 8. Understanding how ClassModel and elements are parsed

Models and elements in the Class-File API are immutable descriptions of class-file structures. The API uses a hierarchical model and supports on-demand (lazy) parsing: creating a `ClassModel` does not necessarily decode the entire class file immediately. When accessing `fields()`, `methods()`, attributes, or code, the corresponding section is processed.

This allows tools to read only what they need. For example, if you only need to list method names, you do not need to traverse every bytecode instruction. If you need to count method calls, the program then drills into `CodeModel`.

Lazy parsing also has several consequences:

- Corrupted class-file data may only throw `IllegalArgumentException` when the program accesses the malformed structural section, rather than immediately at the `parse` call.
- `ClassModel` and child models are not guaranteed to be thread-safe simply because they are immutable models. Do not share a model undergoing lazy inflation across multiple threads without appropriate synchronization or handling.
- Traversing `CodeModel` preserves the order of elements in the code attribute. This order is important when analyzing execution flow and instruction positions.

If you build a tool that accepts class files from untrusted sources, handle parse errors both during model creation and when reading accessors. Do not assume data is valid just because `parse` returns successfully.

## 9. Element model and direct access: which to choose?

| Goal | Suitable approach |
| --- | --- |
| Quickly get class name, version, superclass | Accessors on `ClassModel` |
| List fields and methods | `fields()` and `methods()` |
| Handle multiple kinds of class-level components | Traverse `ClassModel` as `Iterable<ClassElement>` |
| Read metadata of a method | Accessors on `MethodModel` |
| Read method bytecode | `MethodModel.code()` then traverse `CodeModel` |
| Filter or collect multiple element types | `elementStream()` |
| Analyze calls or field accesses | Traverse `CodeElement`, filter `InvokeInstruction` or `FieldInstruction` |

Start with accessors when you know the exact data you need to retrieve. Switch to element traversal when you need to handle multiple structure types or want to build an analysis pipeline. When diving into code, distinguish executable instructions from pseudo/debug elements of `CodeModel`.

## 10. Things to avoid when reading class files

- Do not manually slice byte arrays by offsets and constant pool indices when the Class-File API already provides corresponding models. The class-file format has many structures and changes across JVM versions.
- Do not use internal packages such as `jdk.internal.org.objectweb.asm` in new tools. These are internal APIs with no compatibility guarantees.
- Do not continue using the `jdk.incubator.classfile` package or preview examples from Java 22/23 for current code. Use the final `java.lang.classfile` from Java 24.
- Do not assume every method has bytecode; check `MethodModel.code()` before traversing.
- Do not assume every `CodeElement` is an instruction; filter by the interface or instruction type to analyze.
- Do not treat parsing a class file as full verification of program correctness or a guarantee that the class can run successfully in every class loader.

## 11. References

- [JEP 457 — Class-File API (Preview in Java 22)](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API (Final in Java 24)](https://openjdk.org/jeps/484)
- [Package java.lang.classfile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html)
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html)
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html)
- [CompoundElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CompoundElement.html)
