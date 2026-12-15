# Traversing Fields, Methods, Attributes, and `CodeModel`

The Class-File API provides a Java model for reading the binary structure of `.class` files: class metadata, fields, methods, attributes, and bytecode instructions in method bodies. This API is well suited for building bytecode analyzers, dependency checkers, metadata auditors, or frameworks that need to read class files.

**The Class-File API is a stable API starting in Java 24 under JEP 484.** Java 22 (JEP 457) and Java 23 (JEP 466) were only the two preview stages. For current projects, use the `java.lang.classfile` package on JDK 24 or later; the examples in this lesson do not require `--enable-preview`.

## 1. Status by Version

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 457 – Class-File API | First preview. |
| Java 23 | JEP 466 – Class-File API | Second preview. |
| Java 24 | JEP 484 – Class-File API | Final, no longer in preview. |
| Java 25 and later | `java.lang.classfile` API | Continues as a standard JDK API. |

Do not reuse older preview examples without checking the API signatures. Context creation, class-model reading, and element traversal in this lesson use the finalized API from Java 24 onward.

## 2. How Data Is Organized: Models and Elements

The Class-File API represents a `.class` file as a tree of models and elements:

```text
ClassModel
├── metadata: class name, superclass, interfaces, version, flags
├── FieldModel
│   ├── field name, descriptor, flags
│   └── field attributes
├── MethodModel
│   ├── method name, descriptor, flags
│   ├── method attributes
│   └── CodeModel (if the method has a body)
│       ├── Instruction
│       ├── PseudoInstruction
│       └── code attributes / exception handlers
└── class attributes
```

Key types:

| Type | Role | Common Access Pattern |
| --- | --- | --- |
| `ClassFile` | Context to parse, build, transform, and verify class files | `ClassFile.of()` |
| `ClassModel` | Model of an entire class file | `ClassFile.parse(...)` |
| `FieldModel` | Model of a field | `ClassModel.fields()` |
| `MethodModel` | Model of a method or constructor | `ClassModel.methods()` |
| `AttributedElement` | Component that can hold attributes | `attributes()`, `findAttribute(...)` |
| `CodeModel` | Model of the `Code` attribute, i.e., a method's bytecode body | `MethodModel.code()` |
| `CodeElement` | An element inside `CodeModel` | Traversing `CodeModel` |
| `Instruction` | Executable bytecode instruction | `opcode()`, `sizeInBytes()` |
| `PseudoInstruction` | Metadata represented during code traversal | E.g., label, line number, local variable |

Models and elements are immutable descriptions. Models support both direct access through accessors and sequential traversal as a stream of elements.

## 3. Reading a Class File into `ClassModel`

`ClassFile.of()` creates a context with default options. You can parse from a `Path` or from a byte array:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(Path.of("build/classes/java/main/com/example/Order.class"));

System.out.println(model.thisClass().name().stringValue());
System.out.println("Version: " + model.majorVersion() + "." + model.minorVersion());
System.out.println("Superclass: " + model.superclass());
System.out.println("Fields: " + model.fields().size());
System.out.println("Methods: " + model.methods().size());
```

If you already have bytes, use `classFile.parse(bytes)`. `ClassModel.thisClass()` returns a constant pool entry describing the class name; internal names use `/`, such as `com/example/Order`.

`majorVersion()` and `minorVersion()` are class-file format versions, not directly written JDK release strings. For example, major version 68 corresponds to Java 24, 69 to Java 25, 70 to Java 26, and 71 to Java 27.

## 4. Traversing Fields with `FieldModel`

`ClassModel.fields()` returns a list of `FieldModel`s. Each field provides its name, descriptor, symbolic type, and access flags:

```java
import java.lang.classfile.FieldModel;
import java.lang.reflect.AccessFlag;

for (FieldModel field : model.fields()) {
    System.out.printf(
        "Field: %s %s, flags=%s%n",
        field.fieldType().stringValue(),
        field.fieldName().stringValue(),
        field.flags().flags()
    );

    if (field.flags().has(AccessFlag.STATIC)) {
        System.out.println("  static field");
    }
}
```

`fieldType()` returns a JVM descriptor, for example:

| Java Type | Field Descriptor |
| --- | --- |
| `int` | `I` |
| `boolean` | `Z` |
| `String` | `Ljava/lang/String;` |
| `byte[]` | `[B` |
| `String[][]` | `[[Ljava/lang/String;` |

If you prefer working with a symbolic type instead of decoding the descriptor manually, use `fieldTypeSymbol()`, which returns a `ClassDesc`.

`flags()` returns `AccessFlags`; you can obtain the set of `AccessFlag`s via `flags().flags()`, test a single flag via `has(...)`, or read the bit mask via `flagsMask()`. Access flags depend on location—class, field, or method—so do not infer Java modifiers from a bit without considering its context.

## 5. Traversing Methods with `MethodModel`

`ClassModel.methods()` returns both methods and constructors. A constructor's name in a class file is `<init>`; a static initializer's name is `<clinit>`.

```java
import java.lang.classfile.MethodModel;

for (MethodModel method : model.methods()) {
    System.out.printf(
        "Method: %s %s, flags=%s%n",
        method.methodName().stringValue(),
        method.methodType().stringValue(),
        method.flags().flags()
    );
}
```

`methodType()` is the JVM method descriptor, containing the parameter list and return type. For example:

```text
()V                              no parameters, returns void
(I)Z                             takes int, returns boolean
(Ljava/lang/String;)V            takes String, returns void
([Ljava/lang/String;)V           takes String[], returns void
```

`methodTypeSymbol()` returns a `MethodTypeDesc` for working symbolically. `MethodModel.code()` returns `Optional<CodeModel>` because abstract methods, native methods, and certain special methods have no `Code` attribute.

## 6. Traversing Attributes

Class files store a variety of metadata in attributes. Attributes can reside at the class, field, method, record component, or `Code` attribute level. Models implementing `AttributedElement` provide two primary ways to read them:

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.AttributedElement;

static void printAttributes(String owner, AttributedElement element) {
    for (Attribute<?> attribute : element.attributes()) {
        System.out.printf(
            "Attribute %s on %s%n",
            attribute.attributeName().stringValue(),
            owner
        );
    }
}
```

Call the helper for the class, fields, and methods:

```java
printAttributes("class", model);

for (FieldModel field : model.fields()) {
    printAttributes("field " + field.fieldName().stringValue(), field);
}

for (MethodModel method : model.methods()) {
    printAttributes("method " + method.methodName().stringValue(), method);
}
```

When you know the specific attribute type to read, use a mapper from `Attributes` with `findAttribute(...)`:

```java
import java.lang.classfile.Attributes;

model.findAttribute(Attributes.sourceFile())
    .ifPresent(attribute ->
        System.out.println("Source file: " + attribute.sourceFile().stringValue())
    );

model.findAttribute(Attributes.signature())
    .ifPresent(attribute ->
        System.out.println("Generic signature: " + attribute.signature().stringValue())
    );
```

`findAttribute(...)` returns an `Optional` because the attribute may not exist. For attribute types allowed to appear multiple times, use `findAttributes(...)` to get a list. Do not assume every class has `SourceFile`, `Signature`, annotations, or debug metadata.

Common attributes:

| Attribute | Meaning |
| --- | --- |
| `SourceFile` | Source file name recorded in the class file by the compiler. |
| `Signature` | Generic signature of a class, field, method, or record component. |
| `ConstantValue` | Initializer value of certain `static final` fields. |
| `Exceptions` | Exceptions declared in a `throws` clause. |
| `RuntimeVisibleAnnotations` | Annotations stored so the runtime can read them. |
| `MethodParameters` | Parameter name and flag metadata if emitted by the compiler. |
| `NestHost`, `NestMembers` | Nest relationship among classes. |
| `PermittedSubclasses` | Permitted subclasses of a sealed class or interface. |

## 7. Accessing a Method's `CodeModel`

`CodeModel` represents the body of the `Code` attribute: bytecode, the exception table, and related metadata. Obtain the model via `MethodModel.code()`:

```java
for (MethodModel method : model.methods()) {
    method.code().ifPresent(code -> {
        long instructionCount = code.elementStream()
            .filter(Instruction.class::isInstance)
            .count();

        System.out.printf(
            "%s: %d bytecode instructions, %d exception handlers%n",
            method.methodName().stringValue(),
            instructionCount,
            code.exceptionHandlers().size()
        );
    });
}
```

If you need values from the header of the `Code` attribute such as `max_stack`, `max_locals`, or the bytecode array length, read `CodeAttribute` via its mapper:

```java
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.Attributes;

for (MethodModel method : model.methods()) {
    method.findAttribute(Attributes.code()).ifPresent(codeAttribute -> {
        System.out.println("max_stack=" + codeAttribute.maxStack());
        System.out.println("max_locals=" + codeAttribute.maxLocals());
        System.out.println("code_length=" + codeAttribute.codeLength());
    });
}
```

`CodeModel` can be traversed directly. Element order in `CodeModel` is significant because it reflects positional order in the method body:

```java
import java.lang.classfile.CodeModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.classfile.instruction.FieldInstruction;

MethodModel method = model.methods().stream()
    .filter(candidate -> candidate.code().isPresent())
    .findFirst()
    .orElseThrow();
CodeModel code = method.code().orElseThrow();

for (CodeElement element : code) {
    if (element instanceof InvokeInstruction invoke) {
        System.out.printf(
            "CALL %s.%s%s%n",
            invoke.owner().name().stringValue(),
            invoke.name().stringValue(),
            invoke.type().stringValue()
        );
    } else if (element instanceof FieldInstruction field) {
        System.out.printf(
            "FIELD %s.%s:%s%n",
            field.owner().name().stringValue(),
            field.name().stringValue(),
            field.type().stringValue()
        );
    } else if (element instanceof Instruction instruction) {
        System.out.println(instruction.opcode());
    }
}
```

`InvokeInstruction` models method calls such as `invokevirtual`, `invokestatic`, `invokespecial`, or `invokeinterface`. `FieldInstruction` models field accesses such as `getfield`, `putfield`, `getstatic`, or `putstatic`. Both are `Instruction` subtypes, so check the specific types before the general `Instruction` branch.

## 8. `CodeElement` Is Not Always a Bytecode Instruction

When traversing `CodeModel`, not every element is an executable instruction. Besides `Instruction`, the API introduces `PseudoInstruction` to represent metadata or positions within code, such as:

- `LabelTarget`: a target position to which a branch may jump.
- `LineNumber`: mapping between a bytecode position and a source line number.
- `LocalVariable` and `LocalVariableType`: local variable metadata if the class file includes debug information.
- `ExceptionCatch`: an entry in the exception table.

Therefore, if you want to count bytecode instructions, filter with `Instruction.class::isInstance`; do not count every `CodeElement`. If you want to build a control-flow graph or analyze branch targets, retain labels and the relevant pseudo-instructions.

Some `Code` metadata also has dedicated access patterns:

- Line number and local variable metadata are exposed as elements inside `CodeModel`.
- `StackMapTable` is read explicitly via `code.findAttribute(Attributes.stackMapTable())` when needed.
- `CodeModel.exceptionHandlers()` returns the method's exception table.

Not every class file contains local variable names or line numbers. Compilers can omit debug information; in that case, the absence of the corresponding pseudo-instructions is normal.

## 9. Traversing an Entire Model as a Stream of Elements

When you need to process a class uniformly by structure, you can traverse `ClassModel` directly because it is an `Iterable<ClassElement>`:

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.ClassElement;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;

for (ClassElement element : model) {
    if (element instanceof FieldModel field) {
        System.out.println("FIELD " + field.fieldName().stringValue());
    } else if (element instanceof MethodModel method) {
        System.out.println("METHOD " + method.methodName().stringValue());
    } else if (element instanceof Attribute<?> attribute) {
        System.out.println("ATTRIBUTE " + attribute.attributeName().stringValue());
    }
}
```

Similarly, `FieldModel` and `MethodModel` are also compound elements and can be traversed with `elementStream()`, `elementList()`, or a `for` loop. Use accessors like `fields()` and `methods()` when you only need one kind of member; use element traversal when you want to handle multiple kinds of elements in a single pass.

## 10. Special Attributes and Unrecognized Attributes

Most standard attributes are represented by interfaces in `java.lang.classfile.attribute` and have corresponding mappers in `Attributes`. However, not all attributes appear as ordinary elements:

- `BootstrapMethods` is handled as part of the constant pool.
- `LineNumberTable`, `LocalVariableTable`, and `LocalVariableTypeTable` are exposed via pseudo-instructions in `CodeModel`.
- `StackMapTable` is accessed through the explicit attribute-reading API.

If you need the contents of `BootstrapMethods`, read the attribute explicitly via `model.findAttribute(Attributes.bootstrapMethods())`; do not expect it to appear as a `ClassElement` during tree traversal.

```java
import java.lang.classfile.attribute.Attributes;

model.findAttribute(Attributes.bootstrapMethods())
    .ifPresent(attribute -> System.out.println(attribute.bootstrapMethods()));
```

Attributes unrecognized by mappers are represented as `UnknownAttribute`; their contents can be read as a `byte[]`. If you need to interpret a tool- or framework-specific custom attribute, register an appropriate mapper via `ClassFile.AttributeMapperOption` or build a type based on `CustomAttribute`. Do not assume an unrecognized attribute can be safely discarded without affecting your class-file processing goals.

## 11. Complete Program: Printing Metadata and Bytecode Calls

The following example takes a path to a `.class` file and prints class, field, method, and attribute information along with method calls and field accesses in `CodeModel`:

```java
import java.io.IOException;
import java.lang.classfile.Attribute;
import java.lang.classfile.AttributedElement;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public final class ClassFileInspector {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: ClassFileInspector <file.class>");
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        System.out.println("Class: " + model.thisClass().name().stringValue());
        System.out.println("Version: " + model.majorVersion() + "." + model.minorVersion());
        printAttributes("class", model);

        for (FieldModel field : model.fields()) {
            System.out.printf(
                "FIELD %s %s %s%n",
                field.fieldType().stringValue(),
                field.fieldName().stringValue(),
                field.flags().flags()
            );
            printAttributes("field " + field.fieldName().stringValue(), field);
        }

        for (MethodModel method : model.methods()) {
            String name = method.methodName().stringValue();
            System.out.printf(
                "METHOD %s %s %s%n",
                name,
                method.methodType().stringValue(),
                method.flags().flags()
            );
            printAttributes("method " + name, method);
            method.code().ifPresent(code -> printCode(name, code));
        }
    }

    private static void printAttributes(String owner, AttributedElement element) {
        for (Attribute<?> attribute : element.attributes()) {
            System.out.printf(
                "  ATTRIBUTE %s on %s%n",
                attribute.attributeName().stringValue(),
                owner
            );
        }
    }

    private static void printCode(String methodName, CodeModel code) {
        long count = code.elementStream()
            .filter(Instruction.class::isInstance)
            .count();

        System.out.printf(
            "  CODE %s: %d instructions, %d exception handlers%n",
            methodName,
            count,
            code.exceptionHandlers().size()
        );

        for (CodeElement element : code) {
            if (element instanceof InvokeInstruction invoke) {
                System.out.printf(
                    "    CALL %s.%s%s%n",
                    invoke.owner().name().stringValue(),
                    invoke.name().stringValue(),
                    invoke.type().stringValue()
                );
            } else if (element instanceof FieldInstruction field) {
                System.out.printf(
                    "    FIELD %s.%s:%s%n",
                    field.owner().name().stringValue(),
                    field.name().stringValue(),
                    field.type().stringValue()
                );
            }
        }
    }
}
```

Compile with JDK 24 or later:

```bash
javac --release 24 ClassFileInspector.java
java ClassFileInspector build/classes/java/main/com/example/Order.class
```

When using JDK 25 or newer, `--release 24` keeps the program's minimum API baseline at Java 24. `--enable-preview` is not needed.

## 12. Notes on Lazy Parsing, Malformed Data, and Compatibility

The Class-File API parses on demand. `ClassFile.parse(...)` constructs a model without necessarily decoding all contents immediately. Some errors in corrupted class files only surface when accessing the corresponding field, method, attribute, or instruction.

- With `parse(Path)`, handle `IOException` for file-reading failures.
- For invalid files or class-file versions unsupported by the runtime, `IllegalArgumentException` may be thrown during `parse(...)` or during a subsequent accessor call.
- Because models are lazily inflated, do not assume a single `ClassModel` can be shared concurrently across multiple threads; manage access or parse separately as needed.
- When analyzing classes from untrusted sources, treat the entire model access phase as fallible; do not wrap only the `parse` call.
- A runtime supports only the class-file versions it understands. If you need to process classes compiled by a newer JDK, run the tool on a JDK that supports that version.

A class file is also not a complete copy of source code. Local variable names, line numbers, generic signatures, and certain annotations are present only if the compiler emitted the corresponding metadata. Synthetic methods, bridge methods, or compiler-generated constructors may also appear in the model.

## 13. When to Use the Class-File API vs. Other Tools?

- Use the **Class-File API** when a program needs structured reading, dependency analysis, attribute inspection, or bytecode processing in Java code.
- Use **`javap -v`** when you need a quick terminal inspection of a class file or manual debugging; it remains a valuable JDK tool.
- Use **Reflection** when you need information about already-loaded classes and runtime behavior. Reflection does not replace reading bytecode or attributes not surfaced in the reflection model.
- Use external bytecode libraries only when a project must support runtimes older than Java 24 or has specialized needs not covered by the standard API. Do not rely on internal copies of libraries bundled inside the JDK as a public API.

## References

- [JEP 484 – Class-File API](https://openjdk.org/jeps/484): official API starting in Java 24.
- [JEP 457 – Class-File API (Preview)](https://openjdk.org/jeps/457): first preview stage in Java 22.
- [JEP 466 – Class-File API (Second Preview)](https://openjdk.org/jeps/466): second preview stage in Java 23.
- [Java SE 27 API – `java.lang.classfile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): overview of models, elements, attributes, the constant pool, and lazy parsing.
- [Java SE 27 API – `ClassModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html): accessors for fields, methods, flags, versions, and attributes.
- [Java SE 27 API – `FieldModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/FieldModel.html) and [Java SE 27 API – `MethodModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html): metadata and traversal of fields and methods.
- [Java SE 27 API – `CodeModel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html): traversing instructions, pseudo-instructions, and exception handlers.
- [Java SE 27 API – `Attribute`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Attribute.html) and [Java SE 27 API – `Attributes`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Attributes.html): attribute mappers and reading standard attributes.
- [Oracle JVM APIs – Class-File API](https://docs.oracle.com/en/java/javase/24/vm/jvm-apis.html): immutable model principles, lazy parsing, and API architecture.
