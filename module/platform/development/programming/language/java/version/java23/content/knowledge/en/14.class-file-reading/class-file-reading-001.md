# Status of the Class-File API: Second Preview in Java 23, Final from Java 24

The Class-File API is the standard library for reading, generating, and transforming Java `.class` files. This API is notable among the library and tooling enhancements around Java 23 because it provides a structured model for bytecode, the constant pool, fields, methods, and attributes. An important update when studying this topic is that preview status applies only to Java 23: the API became a final, official API starting in Java 24 and remains present in JDK 27.

When reading older documentation or source code, distinguish examples written for the Java 23 preview from how the stable API is used today. The examples in this lesson use the standardized API, require JDK 24 or later, and do not need preview features enabled.

## 1. History and Current Status

The Class-File API evolved through three main milestones:

| JDK Version | JEP | Status | Significance |
| --- | --- | --- | --- |
| Java 22 | [JEP 457](https://openjdk.org/jeps/457) | First preview | Introduced the API for parsing, generating, and transforming class files into the JDK for community feedback. |
| Java 23 | [JEP 466](https://openjdk.org/jeps/466) | Second preview | Continued refining the design prior to standardization. This is the status referenced in the lesson title. |
| Java 24 | [JEP 484](https://openjdk.org/jeps/484) | Final | The API was finalized and became a stable part of Java SE. |
| Java 25, 26, and 27 | Java SE API | Standard API | Available as a regular core library on these JDKs. |

As of JDK 27, `java.lang.classfile.ClassFile` is still documented as introduced in version 24 (`Since: 24`). Therefore, the practical baseline today is **JDK 24 or later**. New source code running on these JDKs does not need `--enable-preview` for the Class-File API.

During Java 23, the API was still in preview. Compiling and running preview code required enabling `--enable-preview` on the exact corresponding JDK version. Do not treat those preview examples as the default configuration for new projects. If a project must run on JDK 23, consult the Java 23 documentation and accept the preview constraints; if you can target JDK 24 or later, use the official API.

## 2. Why Read `.class` Files?

The `javac` compiler translates Java source code into `.class` files. These files store a representation understood by the JVM rather than the verbatim original source code. A class file typically contains the following components:

| Component | Contents |
| --- | --- |
| Magic number | Four bytes identifying the class file format, with the value `0xCAFEBABE`. |
| Version | Major and minor versions, indicating the class file format version and certain special states such as preview. |
| Constant pool | Constants and symbolic references used by bytecode, such as class names, method names, descriptors, strings, and numeric values. |
| Class declaration | Access flags, current class, superclass, and interfaces. |
| Fields and methods | Names, descriptors, access flags, and associated attributes. |
| Attributes | Metadata such as annotations, generic signatures, debug information, exceptions, and method bytecode bodies. |

For methods with a body, the `Code` attribute contains the bytecode instructions, stack and local variable limits, the exception handler table, and related metadata. This is the data that bytecode analysis or instrumentation tools need to access.

Reading class files is useful in scenarios such as:

- Analyzing actual dependencies referenced in bytecode, including dependencies that cannot be fully inferred from source-level imports alone.
- Inspecting methods, fields, annotations, generic signatures, or the bytecode version of a compiled library.
- Building quality-check, compatibility-check, or pre-release artifact auditing tools.
- Developing frameworks, agents, or instrumentation tools that need to read and potentially transform bytecode.
- Analyzing class files without loading the classes into the JVM as reflection requires.

## 3. What Problem Does the Class-File API Solve?

Before a standard API existed, Java tools often relied on external bytecode libraries or parsed the binary format manually. Handling class files manually requires detailed knowledge of constant pool structures, attributes, descriptors, opcodes, branch labels, and format changes across Java versions. Maintaining a custom reader or writer becomes difficult as the JVM introduces new structures.

The Class-File API brings that capability into the JDK. The API resides in the `java.base` module, with the following main packages:

| Package | Role |
| --- | --- |
| `java.lang.classfile` | Class file models, elements, builders, transforms, and core read/write operations. |
| `java.lang.classfile.attribute` | Models for class file attributes. |
| `java.lang.classfile.constantpool` | Models for constant pool entries. |
| `java.lang.classfile.instruction` | Models for bytecode instructions and pseudo-instructions. |

The API provides three interconnected capabilities:

1. **Parsing:** converting a byte array or a `.class` file path into a traversable, queryable model.
2. **Building:** generating class files through strongly typed builders.
3. **Transforming:** reading a class file, retaining the needed parts, modifying or removing selected parts, and producing a new class file.

The API does not require the class to be loaded or initialized. This is a key difference from reflection: reflection operates on classes already loaded by the JVM, whereas the Class-File API operates directly on the class file representation. Consequently, the API is well suited for static analysis, build tools, and library processing before an application runs.

## 4. Data Model: Models, Elements, and Instructions

The core idea of the API is representing class file structures as models and elements rather than forcing developers to compute offsets in byte arrays manually.

- `ClassFile` is the context providing parse, build, transform, and verify operations. `ClassFile.of()` creates a context with default options.
- `ClassModel` represents a class file. Major parts can be accessed via methods such as `fields()`, `methods()`, `interfaces()`, `flags()`, `majorVersion()`, and `minorVersion()`.
- `FieldModel` represents a field; `MethodModel` represents a method. Each model provides metadata and its corresponding child elements.
- `CodeModel` represents a method body, i.e., the `Code` attribute. Its `CodeElement`s can be traversed in encounter order.
- Types such as `InvokeInstruction`, `FieldInstruction`, and `BranchInstruction` describe specific groups of bytecode instructions. Pseudo-instructions represent labels, line numbers, local variables, or exception handler ranges.

For example, to find which classes a method invokes, a program can iterate over methods, obtain `CodeModel`, and filter for `InvokeInstruction`. To analyze field accesses, it can look for `FieldInstruction`. This traversal preserves the relationship between classes, methods, and the instructions inside each method.

The Class-File API also uses descriptor types from `java.lang.constant`, such as `ClassDesc` and `MethodTypeDesc`, to represent class names and method types in a structured form. This reduces reliance on manually concatenated descriptor strings and makes build and transform operations clearer.

An important characteristic to remember is that models are parsed lazily on demand. `ClassModel` is an immutable description of a class file, but internal parts are only parsed when accessed. Therefore, format errors may surface when calling an accessor rather than necessarily at `parse` time. The API documentation also notes that lazily inflated models may not be thread-safe for concurrent access across multiple threads; do not assume a single model can be safely shared across threads without proper synchronization.

## 5. Reading Metadata of a Class File

The example below reads a class file from a path and prints its format version, list of fields, and list of methods. The code uses the stable API available from JDK 24 onward.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ReadClassFile {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ReadClassFile <path-to-class-file>");
        }

        Path classPath = Path.of(args[0]);
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.printf("Class-file version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s%n", field.fieldName().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s%n", method.methodName().stringValue());
        }
    }
}
```

Assuming the class to inspect has been compiled to `out/com/example/Order.class`, you can run the program with JDK 24 or later:

```bash
javac ReadClassFile.java
java ReadClassFile out/com/example/Order.class
```

`ClassFile.of().parse(Path)` reads directly from a file path. If the program already has a byte array, you can use the `parse(byte[])` overload. Both return a `ClassModel` for accessing metadata.

The example also prints the major and minor versions. Constants such as `ClassFile.JAVA_23_VERSION` and `ClassFile.JAVA_24_VERSION` help map major versions to Java releases when compiling with JDK 24; constants for newer Java releases are added in each corresponding JDK, such as `JAVA_27_VERSION` introduced in JDK 27. Avoid maintaining your own version-number table if the program can use the constants already provided in the target JDK. When you need to know the highest major version supported by the current runtime, call `ClassFile.latestMajorVersion()`.

## 6. Reading Invocation Instructions in Bytecode

Metadata tells you which methods exist; `CodeModel` lets you inspect method bodies. The following example prints the target class and method of each method invocation instruction in a class file:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public class ListInvocations {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        for (MethodModel method : model.methods()) {
            method.code().ifPresent(code -> {
                for (CodeElement element : code) {
                    if (element instanceof InvokeInstruction invoke) {
                        System.out.printf("%s -> %s.%s%n",
                                method.methodName().stringValue(),
                                invoke.owner().asInternalName(),
                                invoke.name().stringValue());
                    }
                }
            });
        }
    }
}
```

`MethodModel.code()` returns `Optional<CodeModel>` because abstract or native methods do not have a regular bytecode body. Using `ifPresent` handles that case without assuming every method has a `Code` attribute.

`InvokeInstruction` models method invocation instructions such as `invokevirtual`, `invokestatic`, `invokespecial`, and `invokeinterface`. The `invokedynamic` instruction has its own model, `InvokeDynamicInstruction`, so it must be handled separately if your goal is to catalog all call sites. Similarly, field accesses are modeled by `FieldInstruction`; you cannot infer all dependencies solely by looking for method invocations.

## 7. When to Use `javap` vs. the Class-File API?

The JDK still provides `javap` for quickly inspecting class file contents from the command line. For example:

```bash
javap -p -c -v out/com/example/Order.class
```

Where:

- `-p` shows private members as well.
- `-c` disassembles the bytecode instructions of methods.
- `-v` displays verbose information such as the constant pool and attributes.

`javap` is suitable when you need to manually inspect a class or diagnose a difference in bytecode. The Class-File API is suitable when you need to turn that inspection into program logic: scanning many classes, generating reports, filtering instructions, enforcing rules, or automatically transforming class files.

The two tools serve different workflows and complement each other. Use `javap` to quickly observe an artifact, then use the Class-File API when you need to automate the analysis.

## 8. Verification and Limitations to Know

The Class-File API provides `verify` to check a class file and return a list of `VerifyError` instances. For example:

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class VerifyClassFile {
    public static void main(String[] args) throws Exception {
        List<VerifyError> errors = ClassFile.of().verify(Path.of(args[0]));

        if (errors.isEmpty()) {
            System.out.println("No verification errors found.");
        } else {
            errors.forEach(System.err::println);
        }
    }
}
```

When adopting the API in real-world tools, keep these points in mind:

1. **The class file version must be supported by the runtime.** `parse` may throw `IllegalArgumentException` if the file is malformed or uses a class file version newer than what the running JDK supports. Use `ClassFile.latestMajorVersion()` to check the limit of the current runtime; when processing newer bytecode, upgrade the JDK or use a tool that supports that format.
2. **Errors can appear during traversal.** Because parsing is lazy, successfully creating a `ClassModel` does not guarantee that every attribute and constant pool entry is valid. Accessors may throw `IllegalArgumentException` upon encountering corrupted data.
3. **Custom attributes require proper interpretation.** Unrecognized attributes may be exposed as `UnknownAttribute`. If you need to read the custom structure of an attribute, configure `AttributeMapperOption` and implement the corresponding mapper.
4. **Verification does not replace the full testing process.** Verification results help detect class file errors, but the application still needs behavioral testing, library compatibility checks, and testing under actual runtime conditions.
5. **Generating or transforming bytecode requires understanding JVM semantics.** Builders help produce structurally well-formed output, but the author is still responsible for ensuring valid instruction logic, jump labels, exception handlers, and stack maps. For class hierarchies not available on the system class loader, generating stack maps or verifying may require configuring `ClassHierarchyResolverOption`.

The Class-File API has been a standard library since Java 24, but that does not mean every project should remove external bytecode libraries. If your library must run on JDKs prior to 24, is deeply integrated with ASM, or needs specific ecosystem compatibility, continue evaluating those libraries against your actual requirements. For new tools targeting JDK 24 or later, the standard API is a strong choice because it is built into the JDK and requires no extra dependencies just to parse, build, or transform class files.

## 9. How to Adopt It in Modern Java Projects

When adding class-file processing to a project, you can follow this workflow:

1. Define the goal: metadata inspection only, instruction analysis, verification, or class-file transformation.
2. Determine the minimum JDK the application must support. Use the stable API directly when the minimum is Java 24 or later.
3. Start with `ClassFile.of().parse(Path)` or `parse(byte[])`, then access only the models and attributes you need.
4. If analyzing bytecode, traverse `MethodModel.code()` and classify `CodeElement`s by instruction type; handle `InvokeDynamicInstruction` separately if cataloging call sites.
5. If writing or transforming classes, use the corresponding builder or transform, validate the output with `ClassFile.verify`, and test on the target runtime environment.
6. For custom attributes or non-standard class hierarchies, configure mappers and resolvers rather than assuming the default options suit every artifact.

Do not choose the Class-File API merely because a project uses Java 23. The reason to adopt it today is that the project runs on JDK 24 or later and needs to process class files using a stable core API. Java 23 is significant in the API's development history: it was the second preview before JEP 484 finalized it in Java 24.

## 10. References

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview in JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — second preview in JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — API finalized in JDK 24.
- [Package `java.lang.classfile` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — model for reading, traversing, generating, and transforming class files.
- [Interface `ClassFile` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `parse`, `build`, `transformClass`, `verify` operations, and version limits.
- [Package `java.lang.classfile.instruction` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/package-summary.html) — instruction and pseudo-instruction types.
- [The `javap` Command — JDK 27 Tool Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — syntax and options for inspecting class files.
- [JVM Specification, Chapter 4: The `class` File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html) — specification of the class file format.
