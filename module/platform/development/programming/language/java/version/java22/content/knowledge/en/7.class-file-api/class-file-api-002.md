# The Role of java.lang.classfile in Analyzing, Generating, and Transforming Bytecode

## What problem does the Class-File API solve?

After compilation, Java code is stored in `.class` files. Each class file contains a binary structure defined by the JVM Specification, consisting of the class-file version, constant pool, class information, fields, methods, and attributes. Method bodies contain the bytecode instructions executed by the JVM.

When writing tools that analyze or modify bytecode, manually reading and writing this binary format is complex. A tool must handle constant pool indices, attribute lengths, jump instruction offsets, stack maps, class-file versions, and many other details.

The Class-File API in the `java.lang.classfile` package provides a structured Java model to:

- **Parse:** read `.class` files, traverse metadata, fields, methods, attributes, and bytecode.
- **Generate:** create new `.class` files using builders and strongly typed bytecode instructions.
- **Transform:** read an existing class, keep unchanged parts, drop or replace components that need modification, and write out a new class file.

This API is part of the `java.base` module, so no external library is needed just to perform basic class-file tasks.

The related packages are organized by responsibility:

- `java.lang.classfile`: models, builders, transforms, and primary orchestration APIs.
- `java.lang.classfile.attribute`: representations of class-file attributes.
- `java.lang.classfile.constantpool`: representations of entries in the constant pool.
- `java.lang.classfile.instruction`: representations of instructions and pseudo-instructions in a method body.

## Roadmap from Java 22 to the official API

| Version | JEP | Status | Significance |
|---|---|---|---|
| JDK 22 | JEP 457 – Class-File API | First preview | Introduced a standardized API for reading, writing, and transforming class files. |
| JDK 23 | JEP 466 – Class-File API (Second Preview) | Second preview | Continued refining the API before finalizing it in the platform. |
| JDK 24 | JEP 484 – Class-File API | Official | Finalized the API and made it a standard Java SE API. |
| JDK 25–27 | API in `java.lang.classfile` | Standard API | Continues to be maintained and extended alongside new class-file versions. |

Therefore, when building modern tools, use the official API from JDK 24 onward. In JDK 22 and 23, the Class-File API was still in preview; preview syntax from those two releases is not an appropriate foundation for new code that requires long-term maintenance.

## Three core abstraction groups

The Class-File API is designed around three groups of abstractions: model/element, builder, and transform.

| Group | Role | Examples |
|---|---|---|
| Model and element | Represent class-file content for reading and traversal | `ClassModel`, `MethodModel`, `CodeModel`, `InvokeInstruction` |
| Builder | Construct new class-file structures and bytecode | `ClassBuilder`, `MethodBuilder`, `CodeBuilder` |
| Transform | Select, keep, drop, or replace elements when producing a new class | `ClassTransform`, `MethodTransform`, `CodeTransform` |

Models and elements are immutable objects. They are loaded on demand (lazy), meaning the API does not need to parse all content immediately when creating a model. This approach allows tools to read only the parts they actually need.

A model can be traversed using accessors such as `ClassModel.methods()`, or as a stream of elements. For example, `ClassModel` contains class-level elements; `MethodModel` contains method-level elements; `CodeModel` represents a method body and its bytecode instructions.

## ClassFile as the main entry point

`ClassFile` is the context controlling class-file reading, generation, and transformation. Create a default context with:

~~~java
import java.lang.classfile.ClassFile;

ClassFile classFile = ClassFile.of();
~~~

The following main methods are available:

| Method | Purpose |
|---|---|
| `ClassFile.of()` | Creates a context with the default options. |
| `parse(byte[])` | Parses binary data into a `ClassModel`. |
| `parse(Path)` | Reads a class file directly from a path. |
| `build(ClassDesc, Consumer)` | Generates a new class file as a `byte[]`. |
| `buildTo(Path, ClassDesc, Consumer)` | Generates a class file directly to a file. |
| `transformClass(ClassModel, ClassTransform)` | Transforms a model into a new class file. |
| `verify(byte[])` / `verify(ClassModel)` | Verifies a class file and returns a list of verification errors. |

`ClassFile.of(options...)` allows tuning how attributes, debug information, stack maps, the constant pool, and other aspects are handled. Use options when you have specific requirements; the default configuration suits many common tasks.

## Parsing a class file

### Reading metadata, fields, and methods

Use `ClassFile.parse` to turn binary file data into a `ClassModel`. From the model, you can retrieve the class-file version, flags, superclass, interfaces, fields, methods, and attributes.

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws Exception {
        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(Path.of(args[0]));

        System.out.println("Major version: " + model.majorVersion());
        System.out.println("Minor version: " + model.minorVersion());
        System.out.println("Fields:");

        for (FieldModel field : model.fields()) {
            System.out.println("  " + field.fieldName().stringValue());
        }

        System.out.println("Methods:");

        for (MethodModel method : model.methods()) {
            System.out.println(
                "  " + method.methodName().stringValue()
                    + method.methodType().stringValue()
            );
        }
    }
}
~~~

This example is useful when building:

- Tools that list a library's public API.
- Reports on which Java version a class file was compiled with.
- Tools that check whether a class has methods or fields following a naming convention.
- Class structure analyzers prior to packaging or deployment.

`MethodModel.code()` returns `Optional<CodeModel>`. An abstract or native method may not have a bytecode body, so you need to handle the case where code is absent.

### Analyzing calls and dependencies

A tool can traverse instructions in `CodeModel` to find classes that a method calls. For example, finding method call instructions and printing the name of the class that owns the method:

~~~java
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;

for (MethodModel method : model.methods()) {
    method.code().ifPresent(code -> {
        for (CodeElement element : code) {
            if (element instanceof InvokeInstruction invocation) {
                System.out.println(
                    method.methodName().stringValue()
                        + " calls "
                        + invocation.owner().asInternalName()
                        + "."
                        + invocation.name().stringValue()
                );
            }
        }
    });
}
~~~

This traversal can be extended to:

- Build a dependency graph between classes.
- Find where a specific API is called.
- Detect usage of a method banned in a project.
- Analyze reflection calls, `invokedynamic`, field accesses, or object creation operations.
- Produce bytecode reports for optimization or security auditing tools.

`CodeModel` preserves element ordering because bytecode instruction order determines how the JVM executes. When analyzing, distinguish real instructions from pseudo-instructions used for metadata such as line numbers or local variables.

## Generating a new class file

### ClassBuilder and CodeBuilder

Generate a class file with `ClassFile.build` or `buildTo`. The API provides builders for each structural level:

- `ClassBuilder`: flags, superclass, interfaces, fields, and methods.
- `MethodBuilder`: flags, descriptor, and method attributes.
- `CodeBuilder`: bytecode instructions, labels, exception handlers, and code metadata.

Example creating a class with a static `answer()` method returning the integer 42:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

public class GenerateClass {
    public static void main(String[] args) throws Exception {
        ClassFile classFile = ClassFile.of();

        byte[] bytes = classFile.build(
            ClassDesc.of("example", "GeneratedAnswer"),
            builder -> builder
                .withVersion(ClassFile.JAVA_24_VERSION, 0)
                .withFlags(ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER)
                .withSuperclass(ClassDesc.of("java.lang.Object"))
                .withMethodBody(
                    "answer",
                    MethodTypeDesc.of(ConstantDescs.CD_int),
                    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                    code -> code.ldc(42).ireturn()
                )
        );

        Path output = Path.of("out/example/GeneratedAnswer.class");
        Files.createDirectories(output.getParent());
        Files.write(output, bytes);
    }
}
~~~

In this example:

1. `ClassDesc` describes the class name as a symbolic descriptor.
2. `withVersion` sets major version 68, corresponding to Java 24 class files, so the generated class can run on Java 24 and later.
3. `withFlags` marks the class as public and sets the `ACC_SUPER` flag.
4. `withSuperclass` declares `java.lang.Object`.
5. `withMethodBody` creates the `answer()I` method, meaning no parameters and returning `int`.
6. `ldc(42)` pushes the constant 42 onto the operand stack; `ireturn()` returns that value.

If you want to generate a class compatible with a specific JVM version, choose the appropriate major/minor version and only use structures and instructions supported by that version. Do not assume that a class file generated by a newer JDK will run on an older runtime.

### Why is CodeBuilder useful?

`CodeBuilder` provides methods named after JVM instruction mnemonics, such as:

| Method | Corresponding bytecode | Effect |
|---|---|---|
| `aload(0)` | `aload_0` or corresponding form | Loads a reference from a local variable onto the stack. |
| `ldc(value)` | `ldc` / wide form when needed | Loads a constant from the constant pool. |
| `invokevirtual(...)` | `invokevirtual` | Invokes an instance method. |
| `invokestatic(...)` | `invokestatic` | Invokes a static method. |
| `ireturn()` | `ireturn` | Returns an int value. |
| `return_()` | `return` | Completes a void method. |

`CodeBuilder` handles many bytecode representation details such as selecting instruction forms, managing labels, and supporting stack map generation based on options. The order of method calls on the builder is the order of instructions in the method.

## Transforming an existing class file

### ClassTransform: keep, drop, or replace elements

A common task is reading a class, removing a group of methods, and writing out a new class file. For example, removing internal methods whose names start with `debug`:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;

ClassFile classFile = ClassFile.of();

ClassModel original = classFile.parse(Path.of("Service.class"));

ClassTransform removeDebugMethods = ClassTransform.dropping(
    element -> element instanceof MethodModel method
        && method.methodName().stringValue().startsWith("debug")
);

byte[] transformed =
    classFile.transformClass(original, removeDebugMethods);

Files.write(Path.of("Service-transformed.class"), transformed);
~~~

`ClassTransform.dropping(predicate)` forwards the remaining elements and drops those matching the predicate. If more complex logic is needed, you can write a custom transform to call `builder.with(element)`, drop elements, or emit replacement elements.

Only remove a method when you have verified that no code still needs to call it, or when it is an intentional API change. Removing a method that is still referenced by another class can cause linkage errors at runtime.

### CodeTransform: modifying instructions inside a method

You can transform more deeply at the bytecode level. For example, redirecting static calls from `example/OldLogger` to `example/NewLogger`, keeping the method name and descriptor unchanged:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.constant.ClassDesc;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.classfile.instruction.Opcode;
import java.nio.file.Path;

ClassFile classFile = ClassFile.of();
ClassModel original = classFile.parse(Path.of("Service.class"));

CodeTransform redirectLoggerCalls = (builder, element) -> {
    if (element instanceof InvokeInstruction invocation
            && invocation.opcode() == Opcode.INVOKESTATIC
            && invocation.owner().asInternalName()
                .equals("example/OldLogger")) {

        builder.invokestatic(
            ClassDesc.of("example", "NewLogger"),
            invocation.name().stringValue(),
            invocation.typeSymbol(),
            invocation.isInterface()
        );
    } else {
        builder.with(element);
    }
};

ClassTransform transformMethods =
    ClassTransform.transformingMethodBodies(redirectLoggerCalls);

byte[] rewritten =
    classFile.transformClass(original, transformMethods);
~~~

Changing the owner is only valid when `example/NewLogger` has a static method with the same name and a descriptor compatible with the original method. The transform modifies the instruction; it does not automatically create the target logger class or verify the business logic of the replacement method.

In this example:

- `CodeTransform` receives each `CodeElement` and a `CodeBuilder`.
- When encountering an `invokestatic` instruction calling the old class, the transform emits a new instruction calling the replacement class.
- Unrelated elements are forwarded via `builder.with(element)`.
- `ClassTransform.transformingMethodBodies` applies the code transform to method bodies while preserving other elements.

Multiple transforms can be composed using `andThen`. For example, a transform that changes the owner of a method call can run before a transform that adds logging. Because of the shared builder/element model, a code-level transform can be lifted to the method or class level.

## How does the Class-File API support tools?

| Tool type | How the API is used | Result |
|---|---|---|
| Static analyzer | Parse model, traverse fields, methods, attributes, and instructions | Structural reports, dependencies, and bytecode rules |
| Code generator | Use ClassBuilder, MethodBuilder, CodeBuilder | Generate class files from metadata or configuration |
| Bytecode instrumentation | Use CodeTransform and ClassTransform | Inject logging, tracing, metrics, or checks |
| Framework proxy / adapter | Generate or transform classes from interfaces and method descriptors | Create implementations at runtime or build time |
| Migration tool | Find and replace specific invocations or bytecode structures | Transform classes according to migration rules |
| Build-time optimizer | Analyze and transform necessary parts of classes | Produce pre-processed artifacts before execution |

The API can also be used in Java agents, compilers, frameworks, or build tools. Choosing when to process depends on the goal: analyze at build time to catch errors early, generate classes at runtime for flexible implementations, or transform classes before the JVM loads them.

## Constant pool, attributes, and options

### Constant pool

The constant pool contains symbolic representations referenced by bytecode, such as class names, method names, descriptors, string literals, and method handles.

`ClassModel.constantPool()` provides a read-only view. When generating or transforming a class, `ClassBuilder` provides `ConstantPoolBuilder` to add necessary entries. In typical tasks, let the builder manage constant pool indices instead of manually editing byte offsets or binary indices.

When transforming a class, by default the API may share the original constant pool to avoid parsing and rewriting unchanged parts. This can be adjusted using `ClassFile.ConstantPoolSharingOption` when there is a specific reason, such as wanting to drop many unreferenced entries.

### Attributes

Attributes can appear on classes, fields, methods, and code. Standard attributes have dedicated models in the `java.lang.classfile.attribute` package. Unrecognized attributes may be represented as `UnknownAttribute`; for custom formats, an `AttributeMapper` can be registered via `ClassFile` options.

If a tool needs to preserve framework metadata, configure the appropriate mapper. If only standard metadata matters, the built-in mappers are usually sufficient.

### Processing options

`ClassFile.of(ClassFile.Option...)` lets you configure:

- How original attributes or attributes that cannot be verified after transformation are handled.
- The class hierarchy resolver when generating stack maps.
- Whether to share the constant pool from the original class.
- How dead code, dead labels, and short jumps are handled.
- Whether to traverse debug elements and line numbers.
- How stack maps are generated.

These options matter for specialized tools, but do not need to be reconfigured in every application. Keep the defaults unless there is a clear requirement regarding performance, compatibility, or class-file content.

## Verifying a class file after generation or transformation

Builders check many representation constraints, such as whether values fit the data types in the class-file format. However, the API does not automatically perform every semantic consistency check during build or transform. An invalid instruction sequence or an unbound label can still cause the build to fail or produce an invalid class.

You can ask the API to verify a class file:

~~~java
import java.util.List;

List<VerifyError> errors = classFile.verify(transformed);

if (!errors.isEmpty()) {
    throw new IllegalStateException(
        "Invalid class file: " + errors
    );
}
~~~

Beyond verification, a tool should:

1. Check that the output class file is written to the right path with the right version.
2. Load the class in the corresponding test environment if it is intended to run on the JVM.
3. Run tests for the transformed methods.
4. Inspect attributes and metadata that must be preserved.
5. Ensure transforms handle unknown elements intentionally.

If a transform only cares about one group of instructions, keep the other elements using `builder.with(element)`. If a transform must understand and process every instruction, have a clear strategy when encountering new elements added by future JDKs. Do not silently drop components the tool does not yet understand.

## Limitations to understand properly

- The Class-File API operates on `.class` files and bytecode structures; it is not a Java source code compiler API.
- The API does not execute bytecode. Successfully generating a class file does not mean the program inside has correct logic.
- Models are lazily parsed; deep access may uncover format errors later. Models are also not guaranteed to be thread-safe.
- Due to lazy parsing, accessors can throw `IllegalArgumentException` when encountering a malformed class file in the section being read.
- Building or transforming does not replace verification, testing, and checking class linkability.
- Changing method descriptors, field descriptors, invocations, or class hierarchy can break binary compatibility with other compiled code.
- When processing class files from untrusted sources, treat parse errors and resource limits as part of the tool's design.

## Choosing abstractions by task

| Task | Primary components |
|---|---|
| Read class metadata | `ClassFile.parse`, `ClassModel` |
| Traverse fields and methods | `FieldModel`, `MethodModel` |
| Analyze instructions | `CodeModel`, `CodeElement`, `Instruction` |
| Generate a new class | `ClassFile.build`, `ClassBuilder` |
| Generate a method | `MethodBuilder` |
| Generate bytecode | `CodeBuilder` |
| Drop or replace class components | `ClassTransform` |
| Transform a method | `MethodTransform` |
| Transform instructions | `CodeTransform` |
| Verify results | `ClassFile.verify` |

## Which Java version to use

- JDK 22 introduced the Class-File API in preview under JEP 457.
- JDK 23 continued preview under JEP 466.
- JDK 24 finalized the API under JEP 484; this is the first version with the official API.
- Use JDK 24 or later for new examples and applications based on the standard API.
- With the official API from JDK 24 onward, `--enable-preview` is not required.
- Java SE 27 documentation continues to document core abstractions such as `ClassFile`, `ClassModel`, `ClassBuilder`, `ClassTransform`, and `CodeModel` introduced since version 24.

## References

- [JEP 457 – Class-File API (Preview in JDK 22)](https://openjdk.org/jeps/457)
- [JEP 466 – Class-File API (Second Preview in JDK 23)](https://openjdk.org/jeps/466)
- [JEP 484 – Class-File API (Final in JDK 24)](https://openjdk.org/jeps/484)
- [Package java.lang.classfile – Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html)
- [ClassFile – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [ClassBuilder – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassBuilder.html)
- [ClassTransform – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html)
- [CodeModel – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html)
- [CodeBuilder – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [CodeTransform – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeTransform.html)
