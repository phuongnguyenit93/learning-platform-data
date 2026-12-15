# The Bytecode Analysis Problem Using the JDK's Built-In API

A Java application may need to inspect a `.class` file to determine which class is declared, which methods exist, which APIs a method calls, which fields are read or written, or whether a class file has a version and structure compatible with the JDK in use. These needs arise in dependency analysis tools, library compatibility checkers, bytecode auditing, build plugins, and systems that inspect compiled code.

Previously, developers typically read bytecode using the `javap` command-line tool, parsed the binary format manually, or used an external bytecode library. The JDK now includes the standard `java.lang.classfile` API for reading, generating, and transforming class files. This API provides models for classes, methods, fields, attributes, the constant pool, and bytecode instructions, allowing programs to analyze structured data rather than manually handling raw bytes and constant pool indices.

**Current status:** The Class-File API is a final feature starting in Java 24 under JEP 484. Java 23 only included the second preview under JEP 466. On JDK 24 and later, including JDK 27, the API can be used without `--enable-preview`.

## 1. The Bytecode Analysis Problem

After compilation, Java code is represented in a `.class` file according to the JVM format. This file does not contain only a sequence of bytecode instructions. It also includes version information, access flags, superclass and interface names, fields, methods, a constant pool, and many metadata attributes.

A bytecode analysis tool may need to answer questions such as:

- What is this class's name, what class does it extend, and which interfaces does it implement?
- Which fields and methods does the class have? What is the descriptor of each method?
- Does a method have a bytecode body or is it abstract/native?
- Which other methods does a method invoke, and which fields does it access?
- What bootstrap method and bootstrap arguments does an `invokedynamic` instruction have?
- Which class file version was the file compiled for? Does the current runtime support that version?
- Does the file contain format errors or verification errors detectable by the API?

For example, when a new library is added to a project, a tool can scan its class files to report cross-class references. During a JDK upgrade, a compatibility tool can check class file major versions before passing them into a downstream pipeline.

## 2. Why Use the JDK's Built-In API?

There are three common ways to inspect compiled code:

| Approach | Best Suited When | Key Limitations |
| --- | --- | --- |
| `javap` | Quick inspection of a class's bytecode, descriptors, constant pool, or attributes | Text output meant for human reading; awkward as a programmatic data model |
| Java Reflection | Inspecting classes, fields, methods, and annotations already loaded in the JVM | Does not expose bytecode instruction lists; requires the class to be loadable and linkable in the current environment |
| Class-File API | Reading `.class` structures directly, traversing instructions, generating reports, or automating processing | Requires understanding the class-file model and handling cases such as custom attributes, invalid class files, or unsupported versions |

The Class-File API belongs to the `java.base` module, in the `java.lang.classfile` package and its `attribute`, `constantpool`, and `instruction` subpackages. Because it is a standard JDK API, applications do not need external dependencies solely to read basic class-file structures. The API is also updated alongside the class-file formats supported by the JDK.

This does not make all external bytecode libraries obsolete. A library such as ASM may still be appropriate if a project needs to support JDKs older than Java 24, relies on its own plugin ecosystem, or needs specialized capabilities. For new tools targeting JDK 24 or later with general class-file reading needs, the JDK's standard API is a natural starting point.

This API operates on binary files without loading the target class via a `ClassLoader` or executing code within that class. This is useful when analyzing artifacts that cannot run in the current environment or when only inspecting compiled structures.

## 3. The Class-File Reading Model

The primary entry point is `ClassFile`. Create a context with `ClassFile.of()`, then call `parse()` to obtain a `ClassModel`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

ClassModel model = ClassFile.of().parse(Path.of("build/classes/java/main/com/example/OrderService.class"));
```

`parse()` has two commonly used input forms:

- `parse(Path)`: reads a `.class` file directly from the filesystem and may throw `IOException` on I/O errors.
- `parse(byte[])`: reads class-file data already in memory, such as a byte array extracted from a JAR entry or another storage source.

`ClassModel` is the root model of a class file. From it, you can access individual parts on demand:

| Model or Accessor | Contents |
| --- | --- |
| `ClassModel.thisClass()` | Constant-pool entry describing the current class name |
| `ClassModel.superclass()` | Superclass, if present |
| `ClassModel.interfaces()` | Implemented interfaces |
| `ClassModel.flags()` | Access flags of the class |
| `ClassModel.majorVersion()` / `minorVersion()` | Class file format version |
| `ClassModel.fields()` | List of fields |
| `ClassModel.methods()` | List of methods |
| `ClassModel.attributes()` | Class-level attributes |
| `ClassModel.constantPool()` | Read-only view of the constant pool |

Child models extend the structural tree further:

```text
ClassModel
  |
  +-- FieldModel
  |     +-- field name, descriptor, flags, attributes
  |
  +-- MethodModel
  |     +-- method name, method descriptor, flags
  |     +-- CodeModel (if the method has a body)
  |           +-- CodeElement / Instruction
  |           +-- exception handlers
  |           +-- line numbers and debug metadata
  |
  +-- Class attributes
  +-- ConstantPool
```

`MethodModel.code()` returns `Optional<CodeModel>` because abstract or native methods have no `Code` attribute. When traversing bytecode, check for the absence of code rather than assuming every method has a body.

## 4. Reading Class Information and Method Lists

The following example reads basic metadata from a class file:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ClassSummary {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java ClassSummary <class-file>");
            return;
        }

        Path classPath = Path.of(args[0]);
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Version: " + model.majorVersion()
                + "." + model.minorVersion());

        model.superclass().ifPresent(parent ->
                System.out.println("Superclass: " + parent.asInternalName()));

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s%n", field.fieldName().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

`ClassEntry.asInternalName()` returns the JVM internal name, in which `/` separates packages. For example, `com/example/OrderService` corresponds to the binary name `com.example.OrderService`.

`methodType()` returns a method descriptor, such as `(Ljava/lang/String;I)Z`. The descriptor specifies parameter types and return type in JVM format; it is not a fully reconstructed Java signature. Generic information, if written to the class file, resides in a separate `Signature` attribute.

## 5. Traversing Bytecode for Method Calls and Field Accesses

A method body is represented by `CodeModel`. When iterating over `CodeModel`, each element is a `CodeElement`. You can check the element type to handle the instructions of interest.

Two instructions useful for dependency analysis are:

- `InvokeInstruction`: models method invocation instructions such as `invokevirtual`, `invokestatic`, `invokespecial`, and `invokeinterface`.
- `FieldInstruction`: models field read or write instructions such as `getfield`, `putfield`, `getstatic`, and `putstatic`.

The complete example below takes the path to a `.class` file, prints class metadata, and lists method invocations, field accesses, and `invokedynamic` call sites in each method:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeDynamicInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public class BytecodeInspector {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java BytecodeInspector <class-file>");
            return;
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        String className = model.thisClass().asInternalName().replace('/', '.');

        System.out.printf("Class: %s%n", className);
        System.out.printf("Class-file version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        model.superclass().ifPresent(parent ->
                System.out.println("Superclass: " + parent.asInternalName()));

        for (MethodModel method : model.methods()) {
            System.out.printf("%nMethod: %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());

            method.code().ifPresent(BytecodeInspector::printReferences);
        }
    }

    private static void printReferences(CodeModel code) {
        for (CodeElement element : code) {
            if (element instanceof InvokeInstruction call) {
                System.out.printf("  INVOKE %s.%s%s [%s]%n",
                        call.owner().asInternalName().replace('/', '.'),
                        call.name().stringValue(),
                        call.type().stringValue(),
                        call.opcode());

            } else if (element instanceof FieldInstruction field) {
                System.out.printf("  FIELD %s.%s:%s [%s]%n",
                        field.owner().asInternalName().replace('/', '.'),
                        field.name().stringValue(),
                        field.type().stringValue(),
                        field.opcode());

            } else if (element instanceof InvokeDynamicInstruction dynamic) {
                System.out.printf("  INVOKEDYNAMIC %s%s bootstrap=%s%n",
                        dynamic.name().stringValue(),
                        dynamic.type().stringValue(),
                        dynamic.bootstrapMethod());
            }
        }
    }
}
```

The program above only reads the class-file structure. It neither loads nor initializes the target class. Its output can be used to build dependency reports, locate callers of an API, or detect classes accessing another component's fields.

### Why Must `invokedynamic` Be Handled Separately?

`InvokeInstruction` does not represent the `invokedynamic` opcode. The API provides `InvokeDynamicInstruction` separately because it is a call site linked dynamically through a bootstrap method.

Lambda expressions, method references, and certain string concatenation expressions can compile to `invokedynamic`. When analyzing such cases, searching only for `InvokeInstruction` is insufficient. You can also inspect:

- `InvokeDynamicInstruction.name()` and `type()`: name and descriptor of the call site.
- `InvokeDynamicInstruction.bootstrapMethod()`: the bootstrap method.
- `InvokeDynamicInstruction.bootstrapArgs()`: the bootstrap arguments, which may contain method handles or other constant information.

The bootstrap method and arguments enable deeper analysis of how the JVM links the call site. Even so, do not treat every `invokedynamic` as a direct call to an application class; interpret the bootstrap metadata according to each kind of call site.

## 6. What Information Do the Constant Pool and Attributes Contain?

The constant pool stores references and constants used by the class file. The API provides a read-only view via `ClassModel.constantPool()`. Common entries include:

| Entry | Role |
| --- | --- |
| `Utf8Entry` | UTF-8 strings referenced by the class file, such as names, descriptors, and string constants |
| `ClassEntry` | Class or reference type name |
| `NameAndTypeEntry` | Name and descriptor of a member |
| `FieldRefEntry` | Reference to a field of a class or interface |
| `MethodRefEntry` | Reference to a class method |
| `InterfaceMethodRefEntry` | Reference to an interface method |
| `MethodHandleEntry` | Method handle used in structures such as bootstrap arguments |
| `DynamicEntry` / `InvokeDynamicEntry` | Dynamic constant or dynamically linked call site |

Attributes provide additional metadata at the class, field, method, or `Code` attribute level. For example:

- `Signature`: generic signature information.
- `RuntimeVisibleAnnotations` and `RuntimeInvisibleAnnotations`: annotations stored in the class file.
- `Exceptions`: list of checked exceptions declared in method metadata.
- `LineNumberTable`: mapping from bytecode positions to source line numbers if the compiler emitted debug information.
- `LocalVariableTable`: names and types of local variables if debug information is present.
- `StackMapTable`: metadata used for bytecode verification.
- `BootstrapMethods`: bootstrap methods and arguments for dynamic call sites.

Many attributes are modeled as dedicated models or elements. Some attributes are tightly coupled to other structures—for example, `BootstrapMethods` is accessed through the constant pool, while line-number and local-variable metadata are exposed while traversing `CodeModel`.

Do not assume every `.class` file has local variable names or source line numbers. Compilers may omit debug attributes, or packaging tools may strip them. Bytecode analysis must rely on metadata actually present in the file.

## 7. Reading Class Files in a JAR

In real projects, class files usually reside inside JAR archives rather than a standalone directory. You can use `JarFile` to obtain the byte array of a `.class` entry and pass it to `ClassFile.parse(byte[])`:

```java
import java.io.InputStream;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

Path jarPath = Path.of("libs/application.jar");
String entryName = "com/example/OrderService.class";

try (JarFile jar = new JarFile(jarPath.toFile())) {
    JarEntry entry = jar.getJarEntry(entryName);
    if (entry == null) {
        throw new IllegalArgumentException("Class not found: " + entryName);
    }

    try (InputStream input = jar.getInputStream(entry)) {
        byte[] bytes = input.readAllBytes();
        ClassModel model = ClassFile.of().parse(bytes);
        System.out.println(model.thisClass().asInternalName());
    }
}
```

To scan an entire JAR, iterate over `JarFile.entries()`, filter entries whose names end with `.class`, and parse each byte array. Handle `module-info.class` separately because it is a module descriptor rather than a regular application class; you can check this via `ClassModel.isModuleInfo()`.

For multi-release JARs, the same class may have multiple versions under `META-INF/versions/`. When analyzing, decide whether your goal is to inspect all packaged variants or only the version a specific runtime would select.

## 8. Checking Versions and Class-File Errors

A class file has a major version and a minor version. The major version identifies the format generated by the compiler; for example, major version 67 corresponds to Java 23, 68 to Java 24, 69 to Java 25, 70 to Java 26, and 71 to Java 27.

For class files using preview features of a Java release, the minor version can carry the special value `65535` (from major version 56 onward). When analyzing artifacts, read both major and minor versions; looking only at the major version can miss signs that a file depends on preview features.

You can read these two values from the model:

```java
System.out.printf("major=%d, minor=%d%n",
        model.majorVersion(), model.minorVersion());
```

Or query the highest major version supported by the current runtime:

```java
int supportedMajor = ClassFile.latestMajorVersion();
System.out.println("Latest supported major version: " + supportedMajor);
```

On JDK 27, `ClassFile.JAVA_27_VERSION` has the value 71. Do not assume every JDK can read class files compiled by a newer JDK; `parse()` throws `IllegalArgumentException` if the file is malformed or has a version unsupported by the current runtime.

The Class-File API also provides `verify()` to obtain a list of `VerifyError`s detected by the API:

```java
var verificationErrors = ClassFile.of().verify(Path.of("Target.class"));

if (verificationErrors.isEmpty()) {
    System.out.println("No verification errors detected.");
} else {
    verificationErrors.forEach(System.err::println);
}
```

This is an additional check. Finding no errors does not prove the application will run properly in every environment: dependency linking, module access permissions, input data, and runtime behavior still need separate verification.

### Error Handling During Parsing

Two error categories commonly need handling:

- `IOException`: unable to read the path or entry from the storage source.
- `IllegalArgumentException`: malformed class file or a version unsupported by the runtime.

Parsing is performed on demand (*lazy parsing*). Therefore, some corrupted data is detected only when the program calls the corresponding accessor, not necessarily on the `parse()` line itself. When building a tool that scans multiple files, establish per-file error-handling boundaries so one corrupted artifact does not halt the entire report.

Models and elements have immutable representations, yet data is inflated gradually upon access. Do not assume an incompletely traversed `ClassModel` can be used concurrently by multiple threads; if parallel processing is needed, split work by file and parse separate models per task.

## 9. When to Use `javap`, Reflection, or the Class-File API?

`javap` remains a built-in JDK tool and is very convenient for manual inspection. For example:

```shell
javap -p -c -v build/classes/java/main/com/example/OrderService.class
```

- `-p`: displays private members as well.
- `-c`: displays method bytecode.
- `-v`: displays verbose details such as the constant pool, flags, and attributes.

When you just need a quick answer to a question, `javap` is usually enough. When you need to repeat analysis across hundreds or thousands of class files, export JSON reports, enforce internal rules, or integrate into a build pipeline, the Class-File API is more convenient because it returns strongly typed models.

Reflection is appropriate when querying objects or classes already loaded in the JVM, such as calling `getDeclaredMethods()` or reading runtime annotations. Reflection does not provide the bytecode instruction sequence of methods. If the goal is to inspect unloaded `.class` files, analyze opcodes, or construct reference graphs from bytecode, the Class-File API is the better choice.

## 10. Limitations to Consider in Dependency Analysis

The example in Section 5 detects method calls, field accesses, and `invokedynamic` appearing in `CodeModel`. This is a useful set of information, but it is not the entire dependency set of an application.

A reference can appear in the constant pool, annotations, generic signatures, bootstrap arguments, class literals, or other metadata without being represented by an ordinary `InvokeInstruction` or `FieldInstruction`. Code using reflection, `ServiceLoader`, string-configured class names, or classes generated at runtime can also create dependencies that static bytecode analysis cannot reliably infer.

The Class-File API reads references recorded in the file, but seeing a `ClassEntry` or method reference does not prove that the class or method exists and is linkable in the target runtime. Assessing runnability requires combining the actual classpath/module path, class loaders, access permissions, and testing in the deployment environment.

Therefore, define your analysis goal clearly:

- If you only look for direct calls inside method bodies, traversing `InvokeInstruction` is a reasonable starting point.
- If you need field-access relationships, include `FieldInstruction`.
- If you need to analyze lambdas, method references, or dynamic call sites, inspect `InvokeDynamicInstruction`, bootstrap methods, and bootstrap arguments.
- If you need to analyze annotations, generic types, modules, or records, read the corresponding attributes and models.
- If you need a complete application-level dependency graph, combine multiple class files, packaging metadata, runtime configuration, and dynamic class-loading mechanisms.

Do not label the result of a simple instruction scan a complete dependency graph. Clearly state the collection rules and which kinds of references the tool does not cover.

## 11. Getting Started with the Class-File API

On JDK 24 or later, you can compile the `BytecodeInspector` example with the stable API without enabling preview:

```shell
javac --release 24 BytecodeInspector.java
java BytecodeInspector build/classes/java/main/com/example/OrderService.class
```

If compiling with JDK 27, you can still use `--release 24` to restrict the API surface to Java 24. If the program is compiled and run on JDK 27 by default, the API remains stable and does not require `--enable-preview`.

Feature history:

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 457 | First preview |
| Java 23 | JEP 466 | Second preview |
| Java 24 | JEP 484 | Final, no preview flag required |
| Java 25 and later | — | Continues as a stable API |

If you must maintain a program running on JDK 23, remember that the Class-File API was still in preview in that release and required enabling preview at both compile and run time. For new tools targeting JDK 24 or later, use the finalized API and do not copy imports, signatures, or examples from older preview releases without checking current documentation.

## References

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — initial introduction in Java 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — changes in the Java 23 preview.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — API standardized in Java 24.
- [Package `java.lang.classfile` (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — model for reading class files, traversing models, and inspecting the constant pool.
- [ClassFile (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `of`, `parse`, `verify`, class-file versions, and processing options.
- [ClassModel (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — class metadata, fields, methods, and version.
- [MethodModel (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — method descriptor, flags, and `CodeModel`.
- [CodeModel (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — traversing instructions and elements of the `Code` attribute.
- [InvokeInstruction (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html), [FieldInstruction](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/FieldInstruction.html), and [InvokeDynamicInstruction](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeDynamicInstruction.html) — instruction types commonly used when analyzing references.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — JDK 27 release details and GA status.
