# Class-File API: from JEP 457 to the official API in JDK 24

The Class-File API is Java's standard API for reading, generating, and transforming `.class` files. This feature first appeared in preview in JDK 22 through JEP 457, continued to be refined in JDK 23, and became an official API starting in JDK 24 through JEP 484. When developing modern applications, learn and use the standardized API version from JDK 24 onward; the JDK 22 preview is only of historical significance for understanding how the feature evolved.

The API resides in the `java.lang.classfile` package of the `java.base` module, so no external libraries need to be added and preview does not need to be enabled when using the official release. The API provides a structured model for a class file, builders for generating class files, and transforms for modifying the required parts of an existing class file.

## 1. Why does Java need the Class-File API?

After compilation, Java source code is converted into bytecode and stored in `.class` files. The JVM reads this structure to load, link, and execute the class. A class file does not just contain bytecode instructions. It also contains the format version, constant pool, access flags, superclass name, list of interfaces, fields, methods, and many attributes describing additional information.

Java development tools often need to read or modify class files to perform tasks such as:

- Dependency analysis: determining which classes' methods a class calls or whose fields it accesses.
- Bytecode generation: creating proxy implementation classes, adapters, framework code, or compiler intermediate code.
- Instrumentation: adding logging instructions, timing measurements, metrics collection, or behavior checks.
- Code analysis and verification: detecting API usage, checking bytecode structure, or finding unwanted calls.
- Class-file processing in build tools, agents, and development tools.

Before the Class-File API, developers often had to handle the binary format manually or rely on external bytecode libraries. Handling bytes manually is error-prone because the constant pool uses cross-linked indices, instructions have varying lengths, jump instructions reference positions in the code array, and many attributes depend on other structures. Changing just one part may require the tool to update a great deal of related information.

Reflection addresses a different need: inspecting information of a class already loaded by the JVM. Reflection does not provide a model for directly reading and writing the entire class-file structure, nor is it a tool for generating or transforming bytecode. The Class-File API works directly with the class-file representation, making it suitable for compilers, build tools, bytecode processors, and Java agents.

## 2. From JEP 457 to the stable API

The Class-File API evolved through three main milestones:

| JDK Version | JEP | Status | Significance |
| --- | --- | --- | --- |
| JDK 22 | [JEP 457](https://openjdk.org/jeps/457) | First preview | Introduced the API for reading, generating, and transforming class files. |
| JDK 23 | [JEP 466](https://openjdk.org/jeps/466) | Second preview | Continued refining the design and API based on feedback from the first preview. |
| JDK 24 | [JEP 484](https://openjdk.org/jeps/484) | Official | Standardized the Class-File API as a Java SE API. |

A key point to remember when studying a Java 22 module is: **JEP 457 is the starting point of the feature, but the API to use today is the final version from JDK 24**. During the two preview stages, the names and signatures of several components changed. Therefore, do not take JDK 22 preview examples and assume they will still compile against the final API.

From JDK 24 onward:

- Use the `java.lang.classfile` package and its subpackages.
- `--enable-preview` is not required to use the Class-File API.
- No third-party dependency is needed just to have an API for basic class-file reading, generation, and transformation.
- You can target this API when compiling with `--release 24` or a newer release.

Source code that needs to run on JDK 22 cannot use the final API of JDK 24. If an older JDK must be supported, choose a bytecode solution compatible with that baseline. This article focuses on how to use the final API in modern Java.

## 3. What tasks does the Class-File API solve?

The API provides three main groups of operations:

| Operation | Common entry point | Result |
| --- | --- | --- |
| Reading and parsing | `ClassFile.of().parse(...)` | A `ClassModel` representing the class-file structure. |
| Generating new | `ClassFile.of().build(...)` or `buildTo(...)` | A new byte array or `.class` file. |
| Transforming | `ClassFile.of().transformClass(...)` | A new class file after applying the transform. |

In addition, `ClassFile.verify(...)` supports checking a class file and returns a list of `VerifyError` instances if errors are detected within the API's verification scope.

A typical workflow looks like this:

```text
.class file / byte[]
        |
        v
ClassFile.of().parse(...)
        |
        v
    ClassModel
        |
        +----> Traverse model and elements for analysis
        |
        +----> ClassTransform / MethodTransform / CodeTransform
        |                  |
        |                  v
        |            Corresponding Builder
        |                  |
        +------------------+
                           v
                    new class file byte[]
                           |
                           v
                     Write out .class
```

## 4. Core concepts

### 4.1. `ClassFile`: the working context

`ClassFile` is the main entry point for reading, generating, transforming, and verifying class files. Standard initialization:

```java
ClassFile classFile = ClassFile.of();
```

`ClassFile.of()` creates a context with the default options. When you need to handle custom attributes, class hierarchy information, or choices related to bytecode generation, you can pass the appropriate `ClassFile.Option` instances to `ClassFile.of(...)` or create a new context using `withOptions(...)`.

### 4.2. Model and Element

A model represents a meaningful structure in a class file. Common models include:

| Model | Represented content |
| --- | --- |
| `ClassModel` | The entire class file. |
| `FieldModel` | A field. |
| `MethodModel` | A method or constructor. |
| `CodeModel` | The content of a method's `Code` attribute. |

Models can also be traversed as a stream of `Element`s. For example, `ClassModel` provides `ClassElement`s; `MethodModel` provides `MethodElement`s; `CodeModel` provides `CodeElement`s. Instructions such as calling a method or accessing a field are represented by specialized elements, such as `InvokeInstruction` and `FieldInstruction`.

There are two common traversal approaches:

- Direct access via accessors such as `classModel.methods()` or `classModel.fields()` when the kind of data to retrieve is already known.
- Traversing the element sequence or using `elementStream()` when multiple kinds of structures need to be processed sequentially.

Models and elements are immutable descriptors. The API creates them lazily: the data of a part of a class file is only parsed when that part is accessed. This avoids having to process the entire class file if a tool only cares about a few components. In return, format errors may only surface when the corresponding accessor is called, rather than immediately at `parse(...)` time.

### 4.3. Builder

A builder is used to create a class file or reconstruct part of a class-file structure. Common builders include:

- `ClassBuilder`: builds the class structure.
- `MethodBuilder`: builds a method.
- `CodeBuilder`: emits instructions inside a method body.

The API passes the builder into a lambda, so you normally do not instantiate builders yourself. Calls on a builder can be chained to describe the structure to be created.

### 4.4. Transform

A transform describes how to process a sequence of elements: keep, drop, or replace elements. The API provides transforms at multiple levels:

- `ClassTransform`: modifies elements at the class level.
- `MethodTransform`: modifies elements at the method level.
- `CodeTransform`: modifies elements inside a method body.

Transforms can be composed or lifted from a lower level to a higher level. For example, a `CodeTransform` can be applied to the bodies of all methods via `ClassTransform.transformingMethodBodies(...)`.

### 4.5. Descriptors instead of hand-concatenated descriptor strings

The Class-File API uses nominal descriptor types in `java.lang.constant`, notably:

- `ClassDesc`: describes a class type.
- `MethodTypeDesc`: describes a method's return type and parameter list.

Descriptors help represent Java types structurally and reduce errors compared to manually concatenating class names or method descriptors in JVM format. When building class files, prefer these descriptors in APIs that support them.

## 5. Reading and listing information from a class file

The following example reads a `.class` file, then prints the class name, fields, and methods. `parse(Path)` is suitable when the class file already resides on the filesystem.

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class InspectClassFile {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: InspectClassFile <path-to-class-file>");
        }

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(Path.of(args[0]));

        System.out.println("Class: " + model.thisClass().asInternalName());

        model.fields().forEach(field ->
                System.out.println("Field: " + field.fieldName().stringValue()));

        model.methods().forEach(method ->
                System.out.println("Method: " + method.methodName().stringValue()));
    }
}
```

Compile with JDK 24 or later:

```bash
javac --release 24 -d out src/InspectClassFile.java
```

Run the program and pass the path to a class file:

```bash
java -cp out InspectClassFile target/classes/com/example/OrderService.class
```

`ClassModel` also provides accessors to read access flags, superclass, interfaces, constant pool, and attributes. When you only need the list of methods or fields, using the corresponding accessor is more readable than traversing all elements.

## 6. Analyzing classes referenced in bytecode

A practical use case is finding the classes that a method uses through method calls and field accesses. The following code traverses from the class down to each method, and then down to `CodeModel` to collect the owners of the corresponding instructions:

```java
import java.lang.classfile.ClassElement;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.util.HashSet;
import java.util.Set;

public class FindBytecodeDependencies {
    public static Set<ClassDesc> findDependencies(ClassModel classModel) {
        Set<ClassDesc> dependencies = new HashSet<>();

        for (ClassElement classElement : classModel) {
            if (classElement instanceof MethodModel method) {
                for (MethodElement methodElement : method) {
                    if (methodElement instanceof CodeModel code) {
                        for (CodeElement codeElement : code) {
                            switch (codeElement) {
                                case InvokeInstruction instruction ->
                                        dependencies.add(
                                                instruction.owner().asSymbol());
                                case FieldInstruction instruction ->
                                        dependencies.add(
                                                instruction.owner().asSymbol());
                                default -> {
                                    // Ignore other instruction types.
                                }
                            }
                        }
                    }
                }
            }
        }

        return dependencies;
    }
}
```

The example illustrates how to walk from high-level structures down to instructions. The result is the set of classes appearing in method call or field access instructions. If a tool needs a complete dependency analysis, it must also examine other reference sources such as superclass, interfaces, field types, parameter types, return types, annotations, bootstrap methods, and related attributes.

## 7. Generating a new class file

Builders allow you to generate a class file by describing the class, methods, and instructions. The following example generates `Hello.class` with a default constructor and a `main` method that prints a line to the console.

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

import static java.lang.constant.ConstantDescs.*;

public class GenerateHelloClass {
    public static void main(String[] args) throws IOException {
        ClassDesc hello = ClassDesc.of("Hello");
        ClassDesc system = ClassDesc.of("java.lang.System");
        ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

        MethodTypeDesc noArgsVoid = MethodTypeDesc.of(CD_void);
        MethodTypeDesc mainType = MethodTypeDesc.of(
                CD_void, CD_String.arrayType());
        MethodTypeDesc printlnType = MethodTypeDesc.of(CD_void, CD_String);

        byte[] bytes = ClassFile.of().build(hello, classBuilder ->
                classBuilder.withFlags(ClassFile.ACC_PUBLIC)
                        .withMethodBody(
                                INIT_NAME,
                                noArgsVoid,
                                ClassFile.ACC_PUBLIC,
                                code -> code.aload(0)
                                        .invokespecial(CD_Object, INIT_NAME, noArgsVoid)
                                        .return_())
                        .withMethodBody(
                                "main",
                                mainType,
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                code -> code.getstatic(system, "out", printStream)
                                        .ldc("Hello from Class-File API")
                                        .invokevirtual(
                                                printStream, "println", printlnType)
                                        .return_()));

        Files.write(Path.of("Hello.class"), bytes);
    }
}
```

Compile and run the class-generating program:

```bash
javac --release 24 -d out src/GenerateHelloClass.java
java -cp out GenerateHelloClass
java -cp . Hello
```

`ClassFile.of().build(...)` returns a byte array. If you want to write the class file directly via the API, you can use `buildTo(Path, ClassDesc, Consumer<ClassBuilder>)`. The example above creates the constructor by loading `this`, calling `Object`'s constructor, and returning. The `main` method retrieves `System.out`, loads the string, calls `PrintStream.println`, and finishes.

This is an example of generating bytecode directly. When generating class files for real applications, ensure that descriptors, access flags, instruction ordering, data types on the operand stack, jump labels, and related attributes conform to the JVM Specification.

## 8. Transforming a class file with `ClassTransform`

In many tools, you only want to change a few elements and leave the rest unchanged. `ClassTransform` supports this pattern. The following example removes methods whose names start with `debug`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;

public class RemoveDebugMethods {
    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: RemoveDebugMethods <input.class> <output.class>");
        }

        ClassFile classFile = ClassFile.of();
        ClassModel original = classFile.parse(Path.of(args[0]));

        ClassTransform removeDebugMethods = ClassTransform.dropping(
                element -> element instanceof MethodModel method
                        && method.methodName().stringValue().startsWith("debug"));

        byte[] transformed = classFile.transformClass(
                original, removeDebugMethods);

        Files.write(Path.of(args[1]), transformed);
    }
}
```

`ClassTransform.dropping(...)` takes a predicate to decide which elements to drop. The API can also create transforms using a lambda `(builder, element) -> ...`, where `builder.with(element)` forwards the current element to the output when you want to keep it. Not calling `builder.with(element)` means the transform does not emit that element to the output.

The example above is only safe when the removed methods are no longer called by other parts of the program, or the tool has handled the dependent calls. Successfully producing a byte array does not prove that the class preserves its behavior or can link successfully in every context.

### Combining `CodeTransform` at the instruction level

When you need to process bytecode inside methods, use `CodeTransform`. The code snippet below illustrates how to inspect method invocation instructions, preserve the current instruction, and lift the transform to the class level. The logic inside the `if` block is where analysis or emitting replacement instructions goes:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.instruction.InvokeInstruction;

// classModel is the model parsed from the input class file.
CodeTransform codeTransform = (builder, element) -> {
    if (element instanceof InvokeInstruction invocation) {
        // Perform processing based on the method invocation instruction.
        // New instructions can be emitted to the builder here.
    }

    builder.with(element); // Keep the current instruction.
};

ClassTransform classTransform =
        ClassTransform.transformingMethodBodies(codeTransform);

byte[] transformed = ClassFile.of().transformClass(classModel, classTransform);
```

This snippet is a structural skeleton demonstrating how transforms compose; it does not yet modify the instruction. When replacing an instruction, emit the new instructions in the right order and do not keep the old instruction if the goal is replacement. You must also ensure that operand stack values, return types, exception handlers, jump labels, and method metadata remain valid.

## 9. Verifying results and points to watch out for

The Class-File API makes working with class files more structured, but it does not automatically infer the business semantics of a transformation. Some points to note when using it in real tools:

### 9.1. Class-file parsing is lazy

`ClassFile.parse(...)` creates the model first; many parts of the data are only read when the corresponding accessor is called. Therefore, a malformed class file might allow `parse(...)` to succeed but throw `IllegalArgumentException` when traversing a field, method, instruction, or attribute containing invalid data. Error handling should wrap the entire model access process, not just the `parse(...)` call.

Lazily parsed models should also not be shared concurrently across multiple threads by default. If parallel processing is needed, design model lifetimes and data access according to the API's thread-safety requirements.

### 9.2. The class-file version must be supported by the runtime

The runtime can only read class-file versions supported by the current implementation. If the input was compiled by a JDK newer than the runtime running the tool, `parse(...)` may throw `IllegalArgumentException`. You can use `ClassFile.latestMajorVersion()` to find the latest major version supported by the current runtime.

In a build pipeline, choose a JDK to run the tool that is compatible with the input and output class-file versions. Do not assume that the API running on JDK 24 will be able to read every class file generated by later JDK releases.

### 9.3. Attributes may depend on changing structures

A class file contains many attributes, including standard attributes and tool- or platform-specific attributes. The API provides mappers for standard attributes and allows registering an `AttributeMapper` to read/write custom attributes.

When transforming a class file, some attributes depend on the constant pool or labels in bytecode, so the API can update them. Other attributes depend on structures that the API does not fully track. If you modify a class, method, field, or code, determine which attributes remain valid. Options such as `ClassFile.AttributesProcessingOption` let you decide how to handle attributes whose correctness cannot be guaranteed after transformation.

### 9.4. Stack maps and class hierarchy information

When generating or transforming bytecode, the JVM requires appropriate metadata, including stack map frames where required. The Class-File API provides stack map processing options and `ClassHierarchyResolver` to supply class hierarchy information when needed.

The default resolver may not be suitable for environments with custom class loaders, agents, or classes not yet accessible through the system class loader. In those cases, provide an appropriate resolver instead of assuming the system can look up every class.

### 9.5. Verifying the class file

You can use the `verify(...)` API to request class-file verification:

```java
ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(Path.of("Hello.class"));

var errors = classFile.verify(model);
if (!errors.isEmpty()) {
    errors.forEach(System.err::println);
    throw new IllegalStateException("Generated class file is invalid");
}
```

`verify(...)` returns a list of `VerifyError`s and does not replace testing in a real runtime environment. After transforming bytecode, you should still load the class in the intended class loader and run tests for critical code paths. Structural checks cannot prove that a transformation preserves business logic.

### 9.6. Do not confuse the Class-File API with Reflection or ClassLoader

The Class-File API operates on the class-file representation. It does not load classes into the JVM, does not execute bytecode, and does not replace `ClassLoader`, Reflection, or Java Instrumentation. These components can work together in a tool: an agent receives class-loading events, the Class-File API parses or transforms the byte array, and the agent returns the processed byte array according to the Instrumentation contract.

## 10. When should you use the Class-File API?

The Class-File API is well-suited when an application or tool needs to work directly with class-file structures on modern JDKs:

| Need | Approach |
| --- | --- |
| Read class name, fields, methods, and attributes | `ClassFile.parse(...)`, then access `ClassModel`. |
| Find method calls or field accesses | Traverse `MethodModel`, `CodeModel`, and instruction elements. |
| Generate a new class or method | Use `ClassFile.build(...)`, `ClassBuilder`, and `CodeBuilder`. |
| Remove or modify some components | Use `ClassTransform`, `MethodTransform`, or `CodeTransform`. |
| Handle custom attributes | Register an appropriate `AttributeMapper`. |
| Check class file after transformation | Use `ClassFile.verify(...)` and test loading/running the class. |

The standard API in the JDK reduces the need for external library dependencies for common class-file operations. However, the ecosystem of external bytecode libraries remains valuable when a project needs to support older JDKs, integrate with specific tools, or already depends on those libraries' abstractions. Choose based on the JDK baseline, compatibility requirements, and project maintainability.

## 11. Recommended practice workflow

When building a tool to read or transform class files, you can proceed in the following order:

1. **Determine the JDK baseline**: if using the final API, choose JDK 24 or later for compiling and running the tool.
2. **Read the class file**: use `ClassFile.of().parse(Path)` or `parse(byte[])`.
3. **Choose the right traversal scope**: use model accessors if you only need metadata; traverse elements if you need to handle multiple structure types.
4. **Build small, focused transforms**: separate class-, method-, and code-level handling according to the level of change.
5. **Preserve unrelated elements**: when writing custom transforms, pass through elements to keep using `builder.with(element)`.
6. **Check attributes and metadata**: pay attention to custom attributes, stack maps, jump labels, and class hierarchy.
7. **Verify and test the output**: use `verify(...)`, load the class in the target environment, and run tests.

Designing transforms around small, incremental changes makes it easier to check impact and isolate bugs compared to rewriting an entire class file with manual byte manipulation.

## 12. Key takeaways

- JEP 457 introduced the Class-File API into JDK 22 as a preview; JEP 466 was the second preview in JDK 23; JEP 484 standardized the API in JDK 24.
- For modern Java, use the final API in `java.lang.classfile` from JDK 24 onward. Do not treat JDK 22 preview code as the standard for the current API.
- `ClassFile` is the entry point; `ClassModel` and `Element` are used for reading; builders are used for generation; transforms are used to modify class files.
- `ClassDesc` and `MethodTypeDesc` represent type information nominally, making class-file construction clearer.
- Parsing is lazy; handle errors when accessing models and pay attention to class-file version, attributes, and class hierarchy.
- After generating or transforming bytecode, verify and test it in a real runtime environment.

## References

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview in JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — second preview in JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — API standardized in JDK 24.
- [Package `java.lang.classfile` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html) — current models, builders, transforms, attributes, and options.
- [Interface `ClassFile` — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — `of`, `parse`, `build`, `transformClass`, and `verify` methods from the final release.
