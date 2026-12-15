# `ClassFile.of()`, `parse()`, and `ClassModel`

A class file is the binary format used by the JVM to describe classes, interfaces, fields, methods, bytecode, and metadata. When you need to build dependency checkers, bytecode analyzers, or metadata readers without loading classes into the application, you can use the **Class-File API** in the `java.lang.classfile` package.

The starting point of the API is `ClassFile.of()`. From this context, call `parse(...)` to read a `.class` file into a `ClassModel`. The model then lets you access overall class information, lists of fields, methods, interfaces, version numbers, and child components.

## 1. Status and Location of the Class-File API

The Class-File API progressed through the following stages:

| JDK | JEP | Status |
| --- | --- | --- |
| JDK 22 | JEP 457 | First preview |
| JDK 23 | JEP 466 | Second preview |
| **JDK 24** | **JEP 484** | **Stable, no longer in preview** |
| JDK 25–27 | — | Stable API maintained and extended |

In JDK 27, the API resides in the `java.base` module, package `java.lang.classfile`. No additional dependencies, `--add-modules`, or `--enable-preview` flags are required to use the core class-file reading APIs.

Do not confuse the Class-File API with internal libraries or legacy tools. `java.lang.classfile` is a public API standardized since JDK 24. The examples in this lesson use JDK 27 APIs; similar code can be compiled with JDK 24 or later as long as it uses only methods present in that release.

## 2. Roles of `ClassFile`, `parse()`, and `ClassModel`

The three components relate as follows:

| Component | Role |
| --- | --- |
| `ClassFile` | Context providing parse, build, transform, and verify operations for class files; configurable via options |
| `ClassFile.of()` | Creates a context with default options |
| `ClassFile.parse(...)` | Reads class-file data from a `Path` or `byte[]` and constructs a model |
| `ClassModel` | Represents a parsed class file; provides accessors to read metadata and internal components |

Typical processing flow:

```mermaid
flowchart TD
    A[.class file or byte array] --> B[ClassFile.of]
    B --> C[ClassFile context]
    C --> D[parse Path or byte array]
    D --> E[ClassModel]
    E --> F[Metadata and version]
    E --> G[Fields and Methods]
    G --> H[CodeModel and CodeElement]
```

`ClassFile.of()` does not read any specific class. It creates a context for performing operations. Reading occurs when `parse(...)` is called.

## 3. Creating a Context with `ClassFile.of()`

To use default options:

```java
import java.lang.classfile.ClassFile;

ClassFile classFile = ClassFile.of();
```

`ClassFile` is a context that can be reused across multiple `parse` calls. The API also provides the overload `ClassFile.of(ClassFile.Option... options)`. Each option implements `ClassFile.Option`. You can change the options of an existing context with `withOptions(...)`, which returns another context with the selected configuration.

Options are useful when a tool needs to control how attributes, the constant pool, stack maps, or other parse/transform details are handled. For ordinary metadata inspection, `ClassFile.of()` is the right starting point. There is no need to configure every option unless you have specific requirements.

## 4. Reading a Class File with `parse(Path)`

If the class file is already on the filesystem, the overload taking `Path` is the most concise:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ReadClassFile {
    public static void main(String[] args) throws IOException {
        Path classPath = Path.of(args[0]);

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(classPath);

        System.out.println(model.thisClass().asInternalName());
    }
}
```

`parse(Path)` reads the file at the given path and returns a `ClassModel`. It can throw `IOException` if the file cannot be read. If the contents are not a valid class file or the version is unsupported by the current runtime, the API may throw `IllegalArgumentException`.

The path typically points to a `.class` file in an output directory, an extracted JAR folder, or a project's build directory. The Class-File API does not require the file to be on the classpath because it reads data directly from `Path`.

## 5. Reading from `byte[]` with `parse(byte[])`

When the data is already in memory, you can use the overload taking `byte[]`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("out/com/example/OrderService.class");
byte[] bytes = Files.readAllBytes(path);

ClassModel model = ClassFile.of().parse(bytes);
System.out.println(model.thisClass().asInternalName());
```

Both overloads serve the same purpose with different inputs:

| Overload | When to Use | Notable Errors |
| --- | --- | --- |
| `parse(Path)` | Reading a file directly from the filesystem | `IOException`, `IllegalArgumentException` |
| `parse(byte[])` | Data is already in memory from a network, archive, or other source | `IllegalArgumentException` |

For very large files or untrusted data, check the size before reading the whole input into a `byte[]` to avoid excessive memory consumption. If you only need to read an existing file, `parse(Path)` avoids manually reading a byte array in application code.

## 6. What Does `ClassModel` Represent?

`ClassModel` is an immutable model of a class file. It provides two access styles:

- **Random access:** calling accessors to retrieve exactly the needed information, such as `thisClass()`, `fields()`, or `methods()`.
- **Traversal:** iterating over `ClassElement`s in the structural order of the class file.

A class file can be viewed structurally as:

```text
ClassModel
├── Class metadata, version, flags, superclass, interfaces
├── FieldModel[]
│   └── Field attributes
└── MethodModel[]
    ├── Method metadata and attributes
    └── CodeModel (if the method has a Code attribute)
        └── CodeElement[] (instructions and pseudo-instructions)
```

`ClassModel` is not a Java object loaded into the JVM. It is a data model describing the contents of a class file, suited for reading or analyzing without executing the class.

## 7. Reading Class Name, Superclass, Interfaces, and Version

Commonly used accessors:

| Accessor | Information |
| --- | --- |
| `thisClass()` | Constant-pool entry describing the current class |
| `superclass()` | `Optional<ClassEntry>` describing the superclass |
| `interfaces()` | List of interfaces implemented by the class |
| `flags()` | Access flags of the class |
| `majorVersion()` | Major version of the class file |
| `minorVersion()` | Minor version of the class file |
| `isModuleInfo()` | Indicates whether the file is a module descriptor |

Example:

```java
static void printClassInfo(ClassModel model) {
    System.out.println("Class: " + model.thisClass().asInternalName());
    System.out.println("Version: " + model.majorVersion()
        + "." + model.minorVersion());

    model.superclass().ifPresent(superClass ->
        System.out.println("Superclass: " + superClass.asInternalName())
    );

    for (var implementedInterface : model.interfaces()) {
        System.out.println("Interface: "
            + implementedInterface.asInternalName());
    }

    System.out.println("Module descriptor: " + model.isModuleInfo());
}
```

`ClassEntry.asInternalName()` returns the JVM internal name, in which dots are replaced with forward slashes, such as `com/example/OrderService`. This is how names are represented in class files; if you need the Java source display name, replace `/` with `.`.

`superclass()` returns an `Optional` because some class files have no superclass, such as `java.lang.Object` or a module descriptor. Do not call `get()` blindly; use `ifPresent`, `orElse`, or check presence.

`majorVersion()` and `minorVersion()` are unsigned 16-bit values represented as `int`. JDK 27 supports class-file major versions up to 71; you can query the current runtime's limit with `ClassFile.latestMajorVersion()`. For class files using preview features from Java 12 onward, the special minor version is `ClassFile.PREVIEW_MINOR_VERSION` (`65535`).

## 8. Reading Fields with `FieldModel`

`ClassModel.fields()` returns a list of `FieldModel`s. Each field model exposes its name, type descriptor, and access flags:

```java
import java.lang.classfile.FieldModel;

static void printFields(ClassModel model) {
    for (FieldModel field : model.fields()) {
        System.out.printf(
            "Field: %s, descriptor: %s%n",
            field.fieldName().stringValue(),
            field.fieldType().stringValue()
        );
    }
}
```

`fieldName()` and `fieldType()` return `Utf8Entry` values from the constant pool. `stringValue()` converts the entry to a `String`. A field descriptor uses JVM format, which does not always match Java source syntax. For example:

| Java Type | Field Descriptor |
| --- | --- |
| `int` | `I` |
| `long` | `J` |
| `boolean` | `Z` |
| `java.lang.String` | `Ljava/lang/String;` |
| `int[]` | `[I` |

If you need a symbolic type representation, `fieldTypeSymbol()` returns a `ClassDesc`. This is a good choice when building type-analysis tools instead of parsing descriptor strings manually.

## 9. Reading Methods with `MethodModel`

`ClassModel.methods()` returns a list of `MethodModel`s. You can read the method name, parameter/return descriptor, and check whether the method has a bytecode body:

```java
import java.lang.classfile.MethodModel;

static void printMethods(ClassModel model) {
    for (MethodModel method : model.methods()) {
        System.out.printf(
            "Method: %s%s, hasCode=%s%n",
            method.methodName().stringValue(),
            method.methodType().stringValue(),
            method.code().isPresent()
        );
    }
}
```

`methodType()` returns the JVM descriptor of the method. For example, `(Ljava/lang/String;I)Z` represents a method taking a `String` and an `int`, returning `boolean`. You can use `methodTypeSymbol()` to obtain a `MethodTypeDesc` instead of working with raw descriptor strings.

`code()` returns `Optional<CodeModel>`:

- Regular methods have a bytecode body and therefore typically have a `CodeModel`.
- `abstract` or `native` methods have no `Code` attribute, so `code()` is empty.

Do not assume every method has bytecode. Constructors and the static initializer `<clinit>` are special methods in the class file; they also appear in the methods list.

## 10. From `MethodModel` to `CodeModel`

When you need to inspect a method's bytecode, obtain `CodeModel` from `MethodModel.code()`:

```java
static void inspectMethodCode(MethodModel method) {
    method.code().ifPresent(code -> {
        System.out.println("Exception handlers: "
            + code.exceptionHandlers().size());

        code.forEach(element ->
            System.out.println(element.getClass().getSimpleName())
        );
    });
}
```

`CodeModel` models a method's `Code` attribute. It is a `CompoundElement<CodeElement>` that can be traversed in order; element order matters because bytecode is a sequence of instructions and related metadata. Instructions are read as `CodeElement`s and can be classified using pattern matching or `instanceof` against specific instruction interfaces.

Class-file parsing is lazy. Instruction contents may only be decoded when the caller accesses the corresponding elements. This avoids processing all bytecode when a tool only needs class names, fields, or method names.

## 11. Complete Example: Reading a Class File

The following example takes the path to a `.class` file and reads its metadata, fields, and methods using `ClassModel` accessors:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public final class ClassFileInspector {

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: ClassFileInspector <path-to-class-file>"
            );
        }

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(Path.of(args[0]));

        printClassInfo(model);
        printFields(model);
        printMethods(model);
    }

    private static void printClassInfo(ClassModel model) {
        System.out.printf("Class: %s%n",
            model.thisClass().asInternalName());
        System.out.printf("Version: %d.%d%n",
            model.majorVersion(), model.minorVersion());

        model.superclass().ifPresent(superClass ->
            System.out.println("Extends: " + superClass.asInternalName())
        );

        model.interfaces().forEach(type ->
            System.out.println("Implements: " + type.asInternalName())
        );
    }

    private static void printFields(ClassModel model) {
        for (FieldModel field : model.fields()) {
            System.out.printf("Field: %s %s%n",
                field.fieldName().stringValue(),
                field.fieldType().stringValue());
        }
    }

    private static void printMethods(ClassModel model) {
        for (MethodModel method : model.methods()) {
            System.out.printf("Method: %s%s, hasCode=%s%n",
                method.methodName().stringValue(),
                method.methodType().stringValue(),
                method.code().isPresent());
        }
    }
}
```

Compile and run with JDK 27:

```bash
javac ClassFileInspector.java
java ClassFileInspector out/com/example/OrderService.class
```

The Class-File API belongs to `java.base`, so `--add-modules` is not required. Nor is `--enable-preview`, since the API has been stable since JDK 24.

## 12. Parsing Is Lazy: Handling Errors Properly

The Class-File API reads content on demand (*on-demand parsing*). A call to `parse(...)` may succeed in creating a `ClassModel`, yet an accessor called later may still encounter corrupted data and throw `IllegalArgumentException`.

Common exceptions:

| Error | Cause |
| --- | --- |
| `IOException` | Unable to read file, path does not exist, or filesystem error when using `parse(Path)` |
| `IllegalArgumentException` | Invalid file, corrupted structure, or class-file version unsupported by the runtime; may occur during parsing or when accessing the model |
| `NoSuchFileException` | Input file does not exist; this is a subtype of `IOException` |

For data from external sources, do not assume a successful `parse` means all nested structures are valid. Wrap both the parse step and model/element access in error handling, and enforce input size limits and source validation.

## 13. `ClassModel` Is Not a Class Loaded into the JVM

Reading a class file and loading a class are two distinct operations:

| Class-File API | Class Loading |
| --- | --- |
| Reads binary structure into a `ClassModel` | JVM defines the class inside a `ClassLoader` |
| Does not execute the inspected class's static initializer | Class initialization may run `<clinit>` when initialization conditions are met |
| Does not create instances of the inspected class | Instances can be created after the class is loaded and initialized |
| Suited for bytecode analysis, metadata inspection, and tooling | Suited for program execution |

Do not use `Class.forName(...)` just to inspect metadata if you do not need to load the class. Class loading can trigger resolution and initialization in ways that a class-file analysis tool does not intend. For reading structure, `ClassFile.of().parse(...)` is the direct approach.

Parsing is also not equivalent to full bytecode verification as performed by the JVM verifier. The Class-File API provides dedicated `verify(...)` methods when you need to check a class file using the API's verifier; merely reading metadata should not be treated as proof that the class will execute successfully on every JVM.

## 14. When Should You Use `ClassFile.of()` and `ClassModel`?

Suitable scenarios:

- Inspecting class files generated by a compiler or bytecode generator.
- Reading class names, superclasses, interfaces, fields, methods, and versions.
- Building dependency reports or compatibility-checking tools.
- Analyzing methods with a `Code` attribute and traversing bytecode as needed.
- Writing static analysis, instrumentation, or tooling that works directly with class-file structures.

If you only need a quick terminal view of bytecode, `javap -verbose` remains convenient. If you need structured programmatic processing in Java, the Class-File API provides typed models and accessors without requiring manual constant-pool or byte-offset parsing.

## 15. Class-File Reading Workflow

1. Identify the `.class` file to analyze and verify the data source.
2. Create a context with `ClassFile.of()`; add options only when you have specific needs.
3. Call `parse(Path)` for files on the filesystem or `parse(byte[])` when data is already in memory.
4. Use `ClassModel` to read the class name, superclass, interfaces, flags, and version.
5. Traverse `fields()` and `methods()` when member information is needed.
6. For methods with bytecode, check `code()` before reading `CodeModel`.
7. Traverse instructions only when the task requires method-body analysis; leverage lazy parsing to avoid unnecessary work.
8. Handle `IOException` and `IllegalArgumentException` across both parsing and accessor calls because data may be decoded on demand.
9. If bytecode verification is required, use the dedicated `verify` functionality; do not treat obtaining a `ClassModel` as full proof of executability.

`ClassFile.of()` creates the context for working with class files, `parse(...)` converts binary data into a `ClassModel`, and `ClassModel` provides structured access to classes, fields, methods, and bytecode. This is a standard API, stable since JDK 24 and built into JDK 27, well suited for tooling and bytecode analysis without loading or running the inspected class.

## References

- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `of()`, `parse(Path)`, `parse(byte[])`, options, versions, and parse errors.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — class model, metadata, version, fields, methods, superclass, and interfaces.
- [FieldModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/FieldModel.html) — field name, descriptor, flags, and attributes.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — method name, descriptor, flags, and `code()`.
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — model of the `Code` attribute and `CodeElement` order.
- [ClassEntry — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ClassEntry.html) — internal name, symbolic descriptor, and constant-pool entry.
- [Utf8Entry — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/Utf8Entry.html) — constant-pool strings and `stringValue()`.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — made the Class-File API standard in JDK 24.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — preview history in JDK 23.
