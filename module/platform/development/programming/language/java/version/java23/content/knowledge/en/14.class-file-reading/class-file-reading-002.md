# Hands-On Practice Using the Official `java.lang.classfile` API of Java 24 and Later

Starting from Java 24, the JDK provides the stable Class-File API in the `java.lang.classfile` package. This API enables programs to read, analyze, generate, and transform `.class` files according to the JVM model without manually decoding individual bytes or adding external libraries for common class-file tasks.

The Class-File API was in preview in Java 22 (JEP 457) and in second preview in Java 23 (JEP 466). JEP 484 finalized the API in Java 24. Therefore, the examples in this lesson use the stable API signatures from Java 24 onward; `--enable-preview` is not required. When maintaining Java 22/23 preview code, use the exact JDK of that preview release and enable `--enable-preview` at both compile and run time; migrate the code to the final API before using it on current JDKs.

## 1. Preparing the Environment

Check the JDK in use:

```bash
java -version
javac -version
```

To use `java.lang.classfile`, both the compiler and runtime must be Java 24 or later. The API resides in the core `java.base` module, so no Maven/Gradle dependencies or `--add-modules` flags are needed.

The Class-File API is designed for programmatic handling of `.class` file structures. The `javap` command-line tool remains useful for quick inspection of a single file; the Class-File API is suited for writing programs that analyze, validate, generate reports on, or transform bytecode using custom logic.

## 2. Understanding `.class` File Structure Before Reading

A `.class` file is binary data defined by the JVM specification, not a Java source file. Its high-level structure consists of:

| Component | Contents |
| --- | --- |
| `magic` | The `0xCAFEBABE` value identifying a class file |
| `minor_version`, `major_version` | Class file format version and preview status if applicable |
| `constant_pool` | Constants, class names, method names, descriptors, and symbolic references |
| `access_flags` | Flags such as `public`, `final`, `interface`, `abstract` |
| `this_class`, `super_class`, `interfaces` | Current class, superclass, and interfaces |
| `fields` | Field declarations and field attributes |
| `methods` | Method and constructor declarations and their attributes |
| `attributes` | Metadata such as `SourceFile`, annotations, `Signature`, `Record`, `NestMembers`, `PermittedSubclasses`, and others |

Common major versions:

| Java | Major version |
| --- | ---: |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Since Java 12, `minor_version = 65535` marks a class file compiled with a dependency on preview features of the corresponding release. `minor_version = 0` is the standard format. Do not assume a class file can run on the current JDK merely because it parses successfully; loading and execution also depend on bytecode version, APIs, and preview features.

## 3. The Reading Model of the Class-File API

The API organizes class files into models and elements:

- `ClassFile` is the context for parsing, verifying, building, or transforming class files. Create a default context with `ClassFile.of()`.
- `ClassModel` represents an entire class file. Metadata can be read through accessors such as `thisClass()`, `majorVersion()`, `fields()`, and `methods()`.
- `FieldModel` represents a field; `MethodModel` represents a method or constructor.
- `CodeModel` represents a method's bytecode body.
- `CodeElement` is an element within code, which may be an instruction or a pseudo-instruction such as labels, line numbers, and debug information.
- `Attribute` represents metadata attached to a class, field, method, or code.
- `ConstantPool` provides the entries referenced by bytecode and metadata.

Models can be accessed in two ways. Use accessors such as `model.methods()` when only a specific part of the structure is needed; use `Iterable` or `elementStream()` when traversing elements in order. This model lets you read only the parts you need instead of decoding the entire file manually.

## 4. Reading a Class File from a Path

`ClassFile.of().parse(Path)` is the direct way to read a `.class` file from disk. The following example prints the class name, bytecode version, superclass, interfaces, fields, and methods:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ClassFileInspector {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: ClassFileInspector <path-to-class-file>");
            return;
        }

        Path classPath = Path.of(args[0]);
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.println("Class: "
                + model.thisClass().asInternalName().replace('/', '.'));
        System.out.printf("Class-file version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        model.superclass().ifPresent(parent ->
                System.out.println("Superclass: "
                        + parent.asInternalName().replace('/', '.')));

        model.interfaces().forEach(type ->
                System.out.println("Interface: "
                        + type.asInternalName().replace('/', '.')));

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s %s %s%n",
                    field.flags().flags(),
                    field.fieldType().stringValue(),
                    field.fieldName().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s %s %s%n",
                    method.flags().flags(),
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

`methodType()` and `fieldType()` return JVM descriptors, not ordinary Java type syntax. For example, the descriptor `()V` means a method taking no parameters and returning `void`; `(I)Ljava/lang/String;` means taking an `int` and returning `java.lang.String`. When you need to work with symbolic descriptors, use `methodTypeSymbol()` or `fieldTypeSymbol()`.

If the class file is already in memory as a `byte[]`, you can use the `parse(byte[])` overload:

```java
byte[] bytes = java.nio.file.Files.readAllBytes(classPath);
ClassModel modelFromBytes = ClassFile.of().parse(bytes);
```

Both overloads produce the same `ClassModel` type; choose the method based on where the data resides.

## 5. Compiling a Sample Class and Running the Reader

Create the file `src/demo/Greeter.java`:

```java
package demo;

public class Greeter {
    private final String prefix;

    public Greeter(String prefix) {
        this.prefix = prefix;
    }

    public String greet(String name, int count) {
        return prefix + ", " + name + " x" + count;
    }
}
```

Place `ClassFileInspector.java` in `src/`, then compile both files with JDK 24 or later:

```bash
javac -d out src/demo/Greeter.java src/ClassFileInspector.java
```

Run the class-file reader:

```bash
java -cp out ClassFileInspector out/demo/Greeter.class
```

Exact output depends on the JDK used to compile, but it will include the class name `demo.Greeter`, the corresponding major version, superclass `java.lang.Object`, field `prefix`, the constructor, and the `greet` method along with their descriptors.

## 6. Reading Bytecode Inside Each Method

`MethodModel.code()` returns `Optional<CodeModel>` because not every method has a bytecode body. Abstract or native methods typically do not have a `Code` attribute. For methods that have code, iterate over `CodeElement` and process only elements that are `Instruction`s:

```java
import java.lang.classfile.CodeElement;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;

static void printInstructions(MethodModel method) {
    method.code().ifPresent(code -> {
        System.out.println("Bytecode of "
                + method.methodName().stringValue() + ":");

        for (CodeElement element : code) {
            if (element instanceof Instruction instruction) {
                System.out.println("  " + instruction.opcode());
            }
        }
    });
}
```

`Instruction.opcode()` returns the `Opcode` enum; the enum names correspond to JVM mnemonics such as `ALOAD`, `INVOKEVIRTUAL`, `GETFIELD`, `INVOKEDYNAMIC`, or `ARETURN`. `CodeModel` can also contain pseudo-instructions, so do not cast every `CodeElement` to `Instruction`.

You can call `printInstructions(method)` inside the loop iterating over `model.methods()` from the previous example to view the bytecode of each method. The instruction sequence is a JVM-level representation; it does not recover verbatim Java expressions or local variable names if debug metadata is absent from the class file.

## 7. Finding Referenced Classes and Methods

A dependency analysis application can search for method calls and field accesses in code. `InvokeInstruction` models regular method invocation instructions such as `invokevirtual`, `invokestatic`, and `invokeinterface`; `FieldInstruction` models field access instructions:

```java
import java.lang.classfile.CodeElement;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.util.Set;
import java.util.TreeSet;

static Set<String> referencedMembers(ClassModel model) {
    Set<String> references = new TreeSet<>();

    for (MethodModel method : model.methods()) {
        method.code().ifPresent(code -> {
            for (CodeElement element : code) {
                if (element instanceof InvokeInstruction call) {
                    references.add(call.owner().asInternalName()
                            + "." + call.name().stringValue()
                            + call.type().stringValue());
                } else if (element instanceof FieldInstruction field) {
                    references.add(field.owner().asInternalName()
                            + "." + field.name().stringValue()
                            + ":" + field.type().stringValue());
                }
            }
        });
    }

    return references;
}
```

This snippet returns the list of references appearing in the instructions of the inspected class. It is not a complete dependency list for the entire application: classes may be loaded via reflection, `ServiceLoader`, configuration, resources, or `invokedynamic`. The `invokedynamic` instruction is modeled separately by `InvokeDynamicInstruction`, not `InvokeInstruction`; if you need to analyze lambdas or string concatenation, inspect the bootstrap method and related entries in the constant pool as well.

## 8. Reading the Constant Pool and Attributes

The constant pool contains entries such as UTF-8 strings, classes, string literals, numbers, method references, field references, method handles, and dynamic constants. `ClassModel.constantPool()` returns a `ConstantPool`, which can be traversed as an `Iterable<PoolEntry>`:

```java
import java.lang.classfile.constantpool.PoolEntry;

model.constantPool().forEach(entry ->
        System.out.printf("#%d tag=%d width=%d%n",
                entry.index(), entry.tag(), entry.width()));
```

`index()` is the entry's index in the constant pool; `tag()` indicates the entry type per the class-file format; `width()` is the number of slots the entry occupies. `long` and `double` entries occupy two slots, so do not assume consecutive indices always correspond to usable entries.

Attributes are read via `AttributedElement`. For example, `SourceFile` gives the source file name used to compile the class:

```java
import java.lang.classfile.Attributes;

model.findAttribute(Attributes.sourceFile())
        .ifPresent(source -> System.out.println(
                "Source file: " + source.sourceFile().stringValue()));
```

Not every class file contains `SourceFile`; compilers or bytecode-processing tools may strip debug attributes. `findAttribute(...)` returns an `Optional`, so handle the case where the attribute is absent. You can use `attributes()` to inspect the list of attributes or the mappers in `Attributes` to read specific metadata types.

## 9. Verifying Class Files and Handling Malformed Data

The API provides a `verify` method to check a class file and return a list of `VerifyError` instances:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;

static void verifyClassFile(Path classPath) throws IOException {
    var errors = ClassFile.of().verify(classPath);

    if (errors.isEmpty()) {
        System.out.println("Class file verification passed");
    } else {
        errors.forEach(System.err::println);
    }
}
```

`verify` is useful when building bytecode validation tools or build pipelines. Its result does not replace application behavioral testing, runtime dependency checks, or business rule validation.

`parse(Path)` can throw `IOException` if the file cannot be read and `IllegalArgumentException` if the file is malformed or has a version unsupported by the runtime. Parsing is performed lazily on demand; consequently, `IllegalArgumentException` may also surface only when calling an accessor or traversing a specific element. For untrusted input files, handle errors at the reading boundary and avoid assuming that merely creating a `ClassModel` means all contents have been validated.

The class model is immutable but lazily inflated; the API documentation notes that the model may not be thread-safe. Do not share the same model across multiple threads during initial access without proper synchronization. When processing many files in parallel, parse each file independently in its own task.

## 10. Comparison with `javap` and External Bytecode Libraries

| Tool | Strengths | When to Use |
| --- | --- | --- |
| `javap -v -c -p` | Quick terminal inspection of metadata, constant pool, access flags, bytecode, and attributes | Investigating a single class file or manual debugging |
| `java.lang.classfile` | Standard JDK API, typed models, selective traversal, parse/verify/build/transform | Writing analyzers, automated checks, build tools, or bytecode processing |
| ASM and specialized bytecode libraries | Rich ecosystem, support for older JDKs, and dedicated abstractions | Projects needing compatibility prior to JDK 24 or deeply tied to that ecosystem |

Example of inspecting a class file with the command-line tool:

```bash
javap -v -c -p out/demo/Greeter.class
```

The Class-File API does not make `javap` or ASM obsolete. For new programmatic tasks on JDK 24+, consider the standard API first; if a project must run on older JDKs or requires specific features of a library, choosing that library remains reasonable.

## 11. Practice Exercises

1. Compile `Greeter.java` and run `ClassFileInspector` to print the class name, superclass, fields, and methods.
2. Print `majorVersion()` and `minorVersion()`; cross-check the major version against the JDK used for compilation.
3. Traverse `MethodModel.code()` and count the number of instructions in each method. Skip `CodeElement`s that are not `Instruction`s.
4. Use `InvokeInstruction` and `FieldInstruction` to list referenced classes and members.
5. Read the `SourceFile` attribute and handle the case where the class file lacks this attribute.
6. Call `ClassFile.of().verify(path)` on a valid class file, then observe how the program reports errors when given a non-class file or a truncated file.
7. Use `javap -v -c -p` to cross-check the output against your own program.

## 12. Key Takeaways for Adoption

- Use `java.lang.classfile` from Java 24 onward; it is a stable API and does not require enabling preview.
- Do not copy Java 22/23 preview examples verbatim; API signatures were finalized in Java 24.
- Choose a JDK capable of reading the target class file version. An older runtime may fail to parse class files produced by a newer release.
- Traverse `CodeElement`s by specific type; not every element in `CodeModel` is an executable instruction.
- Read JVM descriptors properly; do not confuse descriptors with Java type names displayed in source code.
- Do not treat the list of `InvokeInstruction`s as all dependencies, because `invokedynamic`, reflection, and dynamic class loading require separate analysis.
- Parsing a class file does not mean loading or executing that class. Analyzing bytecode alone does not run the class's static initializer.
- For analyzers processing many files, account for lazy parsing, file sizes, malformed class files, and input resource limits.

## References

- [Class-File API — Java SE 27 Package Summary](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): model for reading class files, traversing models, and inspecting instructions.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): `of`, `parse`, `verify`, `build`, and `transformClass`.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html): class metadata, fields, methods, superclass, interfaces, and constant pool.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html): method name, descriptor, flags, and `code()`.
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html): traversing `CodeElement`s in bytecode order.
- [Instruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Instruction.html): opcode and instruction size.
- [ConstantPool — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html): accessing the constant pool and bootstrap method table.
- [Attributes — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Attributes.html): mappers for standard attributes.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484): finalization in Java 24.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466): second preview stage in Java 23.
- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457): first preview stage in Java 22.
