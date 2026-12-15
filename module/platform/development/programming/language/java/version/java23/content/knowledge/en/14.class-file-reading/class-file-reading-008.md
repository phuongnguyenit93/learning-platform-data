# Reading Names, Signatures, and Dependency References

When analyzing a compiled Java library, three categories of information are commonly needed: class and member names, field/method type signatures, and the classes or members referenced by bytecode. This information can be extracted directly from `.class` files without loading the classes into the JVM.

Java has a standard Class-File API in `java.lang.classfile` starting in JDK 24. This API was introduced in preview in Java 22 (JEP 457), continued in Java 23 (JEP 466), and finalized in Java 24 (JEP 484). Accordingly, the examples in this lesson use the stable API from JDK 24 onward, without needing `--enable-preview`. Code written for the Java 22/23 previews is of historical reference value only; use the target JDK's API signatures when consulting older examples.

## 1. Three Layers of Information in a Class File

A class file contains far more than a class name and a list of methods. To read names, signatures, and references, start with these three groups:

| Group | Where Stored in the Class File | Questions It Can Answer |
| --- | --- | --- |
| Identity and structure | `this_class`, `super_class`, `interfaces`, `field_info`, `method_info` | What is the class name, what does it extend, which interfaces does it implement, and what fields/methods does it have? |
| Signatures | Descriptors on fields/methods; `Signature` attribute when generic types exist | What is a field's type, what parameters and return type does a method have, and what generic types are declared? |
| References | Constant pool, bytecode instructions, and attributes | Which methods does bytecode invoke, which fields does it read/write, which types does it use, and what dynamic call sites exist? |

The API models these structures with types such as `ClassModel`, `FieldModel`, `MethodModel`, `CodeModel`, `ClassEntry`, `MemberRefEntry`, and instruction types. Models are immutable descriptions parsed lazily on access. This lets you read metadata without manually decoding offsets or constant pool indices in byte arrays.

## 2. Reading a Class File with `ClassFile`

`ClassFile` is the context providing parse, build, transform, and verify operations. To read a file from disk, use `ClassFile.of().parse(Path)`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ReadClassIdentity {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ReadClassIdentity <class-file>");
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Class-file version: "
                + model.majorVersion() + "." + model.minorVersion());

        model.superclass().ifPresentOrElse(
                parent -> System.out.println(
                        "Superclass: " + parent.asInternalName()),
                () -> System.out.println("Superclass: <none>"));

        System.out.println("Interfaces:");
        model.interfaces().forEach(type ->
                System.out.println("  " + type.asInternalName()));
    }
}
```

Compile and run on JDK 24 or later:

```bash
javac ReadClassIdentity.java
java ReadClassIdentity path/to/com/example/OrderService.class
```

`thisClass()` returns a `ClassEntry`; `asInternalName()` returns the JVM internal name, where `/` separates packages. For example, `com/example/OrderService` corresponds to the binary name `com.example.OrderService` in Java code. For the superclass, the API returns `Optional<ClassEntry>` because `java.lang.Object` and module descriptors have no regular superclass.

`majorVersion()` and `minorVersion()` report the class-file format version. To check the highest version supported by the running JDK, use `ClassFile.latestMajorVersion()` instead of maintaining a version-number table manually. `ClassFile.parse` throws `IOException` if the file cannot be read and may throw `IllegalArgumentException` when the data is malformed or the class-file version is unsupported by the runtime.

## 3. Reading Field Names, Method Names, and Descriptors

`ClassModel.fields()` returns a list of `FieldModel`s; `ClassModel.methods()` returns a list of `MethodModel`s. Both models expose names, access flags, and corresponding descriptors.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ReadMembers {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s%s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

`fieldName()` and `methodName()` return `Utf8Entry`; call `stringValue()` to get the string. `fieldType()` and `methodType()` also return `Utf8Entry`, whose content is the JVM descriptor rather than a formatted Java type name.

### Reading Descriptors

A descriptor is how the JVM represents the type of a field or method. It is critical for bytecode linking and differs from the generic signature stored in the `Signature` attribute.

| Notation | Type |
| --- | --- |
| `B` | `byte` |
| `C` | `char` |
| `D` | `double` |
| `F` | `float` |
| `I` | `int` |
| `J` | `long` |
| `S` | `short` |
| `Z` | `boolean` |
| `V` | `void` — used only as a method return type |
| `Lpkg/Type;` | Reference type, e.g. `Ljava/lang/String;` |
| `[` | Array, e.g. `[I` is `int[]`, `[Ljava/lang/String;` is `String[]` |

A method descriptor has the form `(parameters)return-type`. For example:

```text
find(Ljava/lang/String;I)Z
```

This descriptor describes a method taking `String` and `int`, and returning `boolean`. A method `public boolean find(String key, int limit)` has this descriptor. Descriptors do not record parameter names, modifiers like `public` or `static`, or generic type names.

Access flags are provided via `field.flags()`, `method.flags()`, and `model.flags()`. If you need to generate a report resembling a Java signature, combine access flags with the name and descriptor; do not infer modifiers from the descriptor alone.

## 4. Descriptors and Generic Signatures Are Not the Same

The Java compiler erases generic information from descriptors so the JVM links erased types (*type erasure*). If you need to know that a field was declared as `List<String>` rather than just `List`, read the `Signature` attribute.

For example:

```java
import java.util.List;

public class Catalog {
    private List<String> names;

    public List<String> findByPrefix(String prefix) {
        return names.stream()
                .filter(name -> name.startsWith(prefix))
                .toList();
    }
}
```

Field `names` has the descriptor `Ljava/util/List;`, whereas its generic signature is `Ljava/util/List<Ljava/lang/String;>;`. Method `findByPrefix` has the descriptor `(Ljava/lang/String;)Ljava/util/List;`; its generic signature additionally retains the `String` element type of `List`.

You can read this attribute using the built-in mapper:

```java
import java.lang.classfile.Attributes;

model.findAttribute(Attributes.signature())
        .ifPresent(signature -> System.out.println(
                "Class generic signature: "
                        + signature.signature().stringValue()));

for (FieldModel field : model.fields()) {
    field.findAttribute(Attributes.signature())
            .ifPresent(signature -> System.out.println(
                    field.fieldName().stringValue() + " generic signature: "
                            + signature.signature().stringValue()));
}

for (MethodModel method : model.methods()) {
    method.findAttribute(Attributes.signature())
            .ifPresent(signature -> System.out.println(
                    method.methodName().stringValue() + " generic signature: "
                            + signature.signature().stringValue()));
}
```

`SignatureAttribute.signature()` returns the raw generic signature string. When you need to analyze the generic structure, you can use `asClassSignature()`, `asMethodSignature()`, or `asTypeSignature()` instead of splitting the string manually. This attribute appears only when the construct has a generic signature worth storing; the absence of the attribute does not mean a field or method has no type.

Other attributes also carry type references. For example, `Attributes.exceptions()` reads the list of exceptions declared in `throws`; annotation attributes store annotation types and values; record attributes store record components; and `NestHost`, `NestMembers`, and `PermittedSubclasses` store relationships among classes. When writing a comprehensive dependency-analysis tool, do not rely solely on the instruction list.

## 5. Reading References in the Constant Pool

The constant pool is the table of constants and symbolic references used by the class file. It includes `ClassEntry` for type names, `FieldRefEntry` for field references, `MethodRefEntry` for class methods, `InterfaceMethodRefEntry` for interface methods, as well as entries for method handles, method types, dynamic constants, and call sites.

`ClassModel.constantPool()` returns a `ConstantPool`, which is an `Iterable<PoolEntry>`. You can iterate directly with a `for-each` loop; the iterator automatically skips unused indices (such as the second slot of a `long` or `double`), making it safer than looping over raw indices manually.

```java
import java.lang.classfile.ClassModel;
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.MemberRefEntry;
import java.lang.classfile.constantpool.PoolEntry;
import java.util.Set;
import java.util.TreeSet;

static void printConstantPoolReferences(ClassModel model) {
    Set<String> classNames = new TreeSet<>();
    Set<String> memberReferences = new TreeSet<>();

    for (PoolEntry entry : model.constantPool()) {
        if (entry instanceof ClassEntry classEntry) {
            classNames.add(classEntry.asInternalName());
        }

        if (entry instanceof MemberRefEntry memberRef) {
            memberReferences.add(describe(memberRef));
        }
    }

    System.out.println("Class entries:");
    classNames.forEach(name -> System.out.println("  " + name));

    System.out.println("Member references:");
    memberReferences.forEach(ref -> System.out.println("  " + ref));
}

static String describe(MemberRefEntry reference) {
    return reference.owner().asInternalName()
            + "." + reference.name().stringValue()
            + " " + reference.type().stringValue();
}
```

A `MemberRefEntry` consists of an owner and a `NameAndTypeEntry`; the API provides `owner()`, `name()`, and `type()` directly. For fields, `type()` is a field descriptor; for methods, it is a method descriptor. `FieldRefEntry`, `MethodRefEntry`, and `InterfaceMethodRefEntry` are all `MemberRefEntry` subtypes, so they can be handled uniformly.

`ClassEntry.asInternalName()` normally returns an internal name such as `java/util/List`. If the entry represents an array type, the returned value is an array descriptor, such as `[Ljava/lang/String;`. Do not assume every `ClassEntry` is a class name of the form `package/Class`.

Note: the constant pool may retain entries that are not directly used by any bytecode instruction. Therefore, the list above represents references recorded in the constant pool, not proof that every class is loaded or every method is executed.

## 6. Distinguishing Bytecode References from Constant Pool References

To determine which method actually contains a method call or field access, traverse the `CodeModel` of each method. `MethodModel.code()` returns `Optional<CodeModel>` because abstract methods and native methods do not have a regular bytecode body.

Two commonly used instruction types:

- `InvokeInstruction` models `invokevirtual`, `invokestatic`, `invokespecial`, and `invokeinterface`. It provides `owner()`, `name()`, `type()`, and `method()`.
- `FieldInstruction` models `getfield`, `putfield`, `getstatic`, and `putstatic`. It provides `owner()`, `name()`, `type()`, and `field()`.

```java
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;

static void printCodeReferences(MethodModel method) {
    method.code().ifPresent(code -> {
        String methodId = method.methodName().stringValue()
                + method.methodType().stringValue();

        for (CodeElement element : code) {
            if (element instanceof InvokeInstruction invoke) {
                System.out.printf("CALL %s in %s -> %s%n",
                        invoke.opcode(), methodId, describe(invoke.method()));
            } else if (element instanceof FieldInstruction field) {
                System.out.printf("FIELD %s in %s -> %s%n",
                        field.opcode(), methodId, describe(field.field()));
            }
        }
    });
}
```

The output reveals which source method contains calls or accesses to which target members. If the same method is invoked multiple times, instruction traversal shows every call site; the constant pool reference set usually records each unique entry once.

### Handling `invokedynamic` Separately

`invokedynamic` is unlike a static method call with a conventional owner/name/descriptor. It represents a dynamically computed call site linked via a bootstrap method. The Java compiler uses this mechanism for language features such as lambdas and string concatenation.

The Class-File API models this instruction with `InvokeDynamicInstruction`:

```java
import java.lang.classfile.instruction.InvokeDynamicInstruction;

if (element instanceof InvokeDynamicInstruction dynamic) {
    System.out.printf("INDY %s%s bootstrap=%s args=%s%n",
            dynamic.name().stringValue(),
            dynamic.type().stringValue(),
            dynamic.bootstrapMethod(),
            dynamic.bootstrapArgs());
}
```

The bootstrap method and bootstrap arguments help clarify how the call site is linked. If you scan only `InvokeInstruction`, your tool will miss `invokedynamic`. Similarly, `ConstantDynamicEntry` represents a dynamically computed constant; it is not a regular method call instruction.

## 7. Program Reporting Names, Signatures, and References

The following example combines the parts above into a standalone runnable program. It prints class identity, superclass, interfaces, fields, methods, generic signatures, constant pool references, and bytecode calls/accesses.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.Attributes;
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.MemberRefEntry;
import java.lang.classfile.constantpool.PoolEntry;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeDynamicInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;
import java.util.Set;
import java.util.TreeSet;

public class ClassFileReport {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFileReport <class-file>");
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        reportClass(model);
    }

    private static void reportClass(ClassModel model) {
        System.out.println("CLASS " + model.thisClass().asInternalName());
        System.out.printf("VERSION %d.%d%n",
                model.majorVersion(), model.minorVersion());

        model.superclass().ifPresent(parent ->
                System.out.println("EXTENDS " + parent.asInternalName()));

        model.interfaces().forEach(type ->
                System.out.println("IMPLEMENTS " + type.asInternalName()));

        model.findAttribute(Attributes.signature()).ifPresent(signature ->
                System.out.println("GENERIC " + signature.signature().stringValue()));

        for (FieldModel field : model.fields()) {
            System.out.printf("FIELD %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
            field.findAttribute(Attributes.signature()).ifPresent(signature ->
                    System.out.println("  GENERIC "
                            + signature.signature().stringValue()));
        }

        for (MethodModel method : model.methods()) {
            System.out.printf("METHOD %s%s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());

            method.findAttribute(Attributes.signature()).ifPresent(signature ->
                    System.out.println("  GENERIC "
                            + signature.signature().stringValue()));

            method.findAttribute(Attributes.exceptions()).ifPresent(exceptions ->
                    exceptions.exceptions().forEach(exception ->
                            System.out.println("  THROWS "
                                    + exception.asInternalName())));

            printCodeReferences(method);
        }

        printConstantPoolReferences(model);
    }

    private static void printConstantPoolReferences(ClassModel model) {
        Set<String> classes = new TreeSet<>();
        Set<String> members = new TreeSet<>();

        for (PoolEntry entry : model.constantPool()) {
            if (entry instanceof ClassEntry classEntry) {
                classes.add(classEntry.asInternalName());
            }
            if (entry instanceof MemberRefEntry memberRef) {
                members.add(describe(memberRef));
            }
        }

        System.out.println("CONSTANT-POOL CLASSES");
        classes.forEach(value -> System.out.println("  " + value));

        System.out.println("CONSTANT-POOL MEMBERS");
        members.forEach(value -> System.out.println("  " + value));
    }

    private static void printCodeReferences(MethodModel method) {
        method.code().ifPresent(code -> {
            String source = method.methodName().stringValue()
                    + method.methodType().stringValue();

            for (CodeElement element : code) {
                if (element instanceof InvokeInstruction invoke) {
                    System.out.printf("  CALL %s %s -> %s%n",
                            invoke.opcode(), source, describe(invoke.method()));
                } else if (element instanceof FieldInstruction field) {
                    System.out.printf("  FIELD %s %s -> %s%n",
                            field.opcode(), source, describe(field.field()));
                } else if (element instanceof InvokeDynamicInstruction dynamic) {
                    System.out.printf("  INDY %s%s bootstrap=%s args=%s%n",
                            dynamic.name().stringValue(),
                            dynamic.type().stringValue(),
                            dynamic.bootstrapMethod(),
                            dynamic.bootstrapArgs());
                }
            }
        });
    }

    private static String describe(MemberRefEntry reference) {
        return reference.owner().asInternalName()
                + "." + reference.name().stringValue()
                + " " + reference.type().stringValue();
    }
}
```

Compile and run:

```bash
javac ClassFileReport.java
java ClassFileReport path/to/com/example/Catalog.class
```

The program requires only JDK 24 or later. `ClassFileReport` does not use reflection, does not load `Catalog.class` into a class loader, and requires no external bytecode libraries.

## 8. Interpreting Dependency Analysis Results Correctly

A class-file report helps uncover symbolic references, but it does not automatically resolve an application's entire dependency graph. Distinguish the different types of findings:

| Information Source | Meaning | Limitations |
| --- | --- | --- |
| `thisClass`, `superclass`, `interfaces` | Direct structural relationships of the class | Does not reveal all classes used inside method bodies |
| Field/method descriptors | JVM types required for member declarations | Descriptors do not preserve erased generic types |
| `Signature` attribute | Generic types and type variables | May be absent; does not replace descriptors in JVM linking |
| `ClassEntry` in the constant pool | Type recorded as an entry in the class file | May include entries not executed by any instruction |
| `MemberRefEntry` | Symbolic reference to a field/method of an owner | Does not prove the owner exists on the runtime classpath or that the call executes |
| Bytecode instructions | Sites of method calls and field accesses encoded in code | Does not capture all dependencies via reflection, configuration, or resources outside the class file |
| `InvokeDynamicInstruction` and bootstrap | Dynamic call site and bootstrap metadata | Requires analyzing the bootstrap method and arguments to understand the linked target |

Some dependency sources may lie outside the `MemberRefEntry` list: class names constructed from strings and passed to `Class.forName`, provider names in `ServiceLoader`, XML/JSON configurations, class names in resources, module descriptors, or dependencies loaded by frameworks. To construct an application dependency graph, combine class-file analysis with the module path, classpath, resources, and deployment configuration.

The Class-File API also does not verify that a reference will resolve successfully in the runtime environment. It reads the binary representation and symbolic references; resolution also depends on class loaders, module readability, visibility, library versions, and the deployment environment.

## 9. Manual Cross-Checking with `javap`

When you need to cross-check your program's output, `javap` is the right JDK tool for quickly inspecting a class file:

```bash
javap -p -s -v path/to/com/example/Catalog.class
```

- `-p` displays private members as well.
- `-s` displays field and method descriptors.
- `-v` displays verbose details of the constant pool, attributes, and bytecode.

`javap` is suited for one-off manual inspection. The Class-File API is suited when you need to automatically scan many classes, generate reports, enforce architecture rules, or integrate analysis into build tools.

## 10. Version Status and References

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 457 | First preview |
| Java 23 | JEP 466 | Second preview; this was the status when the feature was introduced in this module |
| Java 24 | JEP 484 | Final API, no `--enable-preview` required |
| Java 25–27 | Java SE API | Stable API in `java.base` |

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview in JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — second preview in JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — API finalized in JDK 24.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — parse, build, transform, verify, and runtime-supported class-file versions.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — class name, superclass, interfaces, fields, methods, and constant pool.
- [FieldModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/FieldModel.html) — field name, descriptor, and access flags.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — method name, method descriptor, attributes, and code body.
- [ConstantPool — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html) — iterating entries and accessing the bootstrap method table.
- [MemberRefEntry — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/MemberRefEntry.html) — owner, member name, and descriptor.
- [InvokeInstruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html) — method references in bytecode.
- [FieldInstruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/FieldInstruction.html) — field references in bytecode.
- [InvokeDynamicInstruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeDynamicInstruction.html) — dynamic call sites and bootstrap metadata.
- [SignatureAttribute — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/SignatureAttribute.html) — generic signatures of classes, fields, methods, and record components.
- [JVM Specification, Chapter 4: The `class` File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html) — class file structure, descriptors, constant pool, and attributes.

When reading names, signatures, and dependency references on modern JDKs, start with `ClassModel` and member models; use descriptors for JVM types, the `Signature` attribute for generic metadata, the constant pool for symbolic references, and instruction traversal to locate where bytecode invokes or accesses members. This layered approach yields more accurate reports and avoids assuming that an entry in the constant pool is definitely an executed dependency.
