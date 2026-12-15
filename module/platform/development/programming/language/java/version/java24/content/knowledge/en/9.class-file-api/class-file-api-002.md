# Class-File Structure and the java.lang.classfile Packages

> **Chapter:** Class-File API · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> This lesson explains the binary `.class` format according to the JVM Specification, how the four packages in `java.lang.classfile` map that format into models, builders, and transforms, along with examples of reading, analyzing, and generating bytecode. The selected techniques are **standard API since Java 24** and remain applicable on current JDKs. Other Java 24 mechanisms such as AOT, virtual threads, and post-quantum cryptography have their own scopes and are not part of the Class-File API.

## 1. From JEP 484 to a Still-Applicable Standard API

**JEP 484 — Class-File API** was finalized as a **standard API** in **JDK 24** after two previews. It provides a public library to **parse, generate, and transform class files** without relying on unsupported internal JDK bytecode parsers.

| Java Version | Class-File API Status | Compile and Runtime Requirements |
| --- | --- | --- |
| Java 22 — JEP 457 | First preview | Subject to Java 22 preview rules |
| Java 23 — JEP 466 | Second preview | Subject to Java 23 preview rules |
| **Java 24 — JEP 484** | **Final, standard API in `java.base`** | Use directly; `--enable-preview` **not** required |
| Java 25 and Java 27 | Continues as a standard API | Use directly with an appropriate JDK |

Sources: [Oracle, Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Java 24 Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html), and [Java 27 Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html).

**Practical usage value:** inventorying APIs and dependencies in `.class` files, analyzing compiled code, building CI checks, controlled dynamic class generation, transforming bytecode for instrumentation tools, or building static analysis software. `javap -v` remains useful for visual inspection, but the Class-File API is better suited when a program needs **typed queries and transformations**.

**Choosing a JDK for new work:** Java 24 is a **non-LTS** release whose standard support window ended in late 2026. You can learn the mechanics at the Java 24 milestone, but new tools should be developed on a supported JDK branch, such as **JDK 25 LTS**, while verifying the corresponding input/output bytecode versions.

## 2. What Does a `.class` File Contain?

Each class file is a stream of bytes representing **a class, interface, or module descriptor** per [JVMS §4](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html). The JVM reads multi-byte integers in **big-endian** order and uses `u1`, `u2`, and `u4` units representing 1-, 2-, and 4-byte **unsigned** quantities.

High-level structure:

```text
ClassFile {
    u4 magic;                         // 0xCAFEBABE
    u2 minor_version;
    u2 major_version;

    u2 constant_pool_count;
    cp_info constant_pool[constant_pool_count - 1];

    u2 access_flags;
    u2 this_class;
    u2 super_class;

    u2 interfaces_count;
    u2 interfaces[interfaces_count];

    u2 fields_count;
    field_info fields[fields_count];

    u2 methods_count;
    method_info methods[methods_count];

    u2 attributes_count;
    attribute_info attributes[attributes_count];
}
```

**Do not treat a `.class` file as a line-by-line printout of Java source code.** The compiler may emit synthetic methods, bridge methods, constructors, metadata, and instructions that differ from how the source code is written. Conversely, `module-info.class` also uses the class-file format but represents a **module descriptor**, not a regular application class.

### Meaning of the Fields

| Position | Field | Purpose |
| --- | --- | --- |
| 0–3 | `magic` | First four bytes `CA FE BA BE` identifying the format |
| 4–5 | `minor_version` | Minor version; can flag preview |
| 6–7 | `major_version` | Class-file version, e.g., Java 24 is **68** |
| After header | `constant_pool` | Symbol and constant table: class names, method names, descriptors, literals, dynamic constants |
| After constant pool | `access_flags` | Properties such as public, final, interface, abstract, module |
| Next | `this_class`, `super_class` | Indices into the constant pool describing this class and its superclass |
| Next | `interfaces` | List of direct interfaces |
| Next | `fields` | Field info and field attributes |
| Next | `methods` | Methods, descriptors, flags, attributes; may include bytecode in `Code` |
| End | `attributes` | Class-level metadata, e.g., `SourceFile`, `Record`, `NestMembers`, annotations |

Fields such as `constant_pool_count` and `fields_count` are **element counts**, not arbitrary byte offsets. Constant pool entries have variable lengths; specifically, `CONSTANT_Long` and `CONSTANT_Double` occupy **two constant pool indices** per the specification. Therefore, `constant_pool_count - 1` is the number of addressable *slots*, not necessarily the directly countable number of constant pool objects.

### Java 24 Header and Preview

```text
CA FE BA BE 00 00 00 44 ...     => valid magic, minor 0,     major 68
CA FE BA BE FF FF 00 44 ...     => valid magic, minor 65535, major 68
```

- **`68.0`** is a regular Java 24 class file (or output targeting `--release 24`).
- **`68.65535`** is bytecode bound to *Java 24 preview features*. Only a **Java 24 JVM** may load it with `--enable-preview` enabled; Java 25+ JVMs cannot load it even with preview enabled. This is a **class-file format rule**, not an instruction to enable preview when **using the Class-File API**.
- **`69.0`** is a Java 25 class file; Java 24 JVMs do not support it. Version **70** corresponds to Java 26, and **71** to Java 27.

These numbers are available in `ClassFile.JAVA_24_VERSION` (68) and `ClassFile.PREVIEW_MINOR_VERSION` (65535). Being able to parse a `.class` file does not mean the target JVM can execute it; version checks, verifier checks, libraries, and runtime testing still need to be performed separately.

Sources: [JVMS 24 §4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.1), [`ClassFile` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html).

## 3. The Four Packages Making Up the Class-File API

All belong to the **`java.base` module** and are public API as of Java 24. The parent package and three subpackages have clear responsibilities:

| Package | Representative Types | Responsibility |
| --- | --- | --- |
| **`java.lang.classfile`** | `ClassFile`, `ClassModel`, `FieldModel`, `MethodModel`, `CodeModel`, `ClassBuilder`, `CodeBuilder`, `ClassTransform`, `Attributes` | Entry point, class/method models, building, and transforming |
| **`java.lang.classfile.attribute`** | `SourceFileAttribute`, `CodeAttribute`, `RuntimeVisibleAnnotationsAttribute`, `RecordAttribute`, `ModuleAttribute`, `StackMapTableAttribute` | Models for individual `attribute_info` attributes |
| **`java.lang.classfile.constantpool`** | `ConstantPool`, `ConstantPoolBuilder`, `ClassEntry`, `Utf8Entry`, `MethodRefEntry`, `NameAndTypeEntry`, `InvokeDynamicEntry` | Accessing and building constant pool entries |
| **`java.lang.classfile.instruction`** | `InvokeInstruction`, `FieldInstruction`, `BranchInstruction`, `ConstantInstruction`, `ReturnInstruction`, `ExceptionCatch` | Representing bytecode instructions and certain pseudo-instructions inside a method body |

Besides these four packages, **`java.lang.constant`** (public API available since Java 12) is commonly used alongside them via `ClassDesc`, `MethodTypeDesc`, `MethodHandleDesc`, and nominal descriptors. For example, `ClassDesc.of("demo.Example")` provides a structured and validated class name at build time rather than directly manipulating encoded strings in the constant pool.

`java.lang.constant` is **not a subpackage of `java.lang.classfile`**. Keep this distinction in mind when reading Javadocs and declaring imports.

### Relationship Between Binary Format and API Model

```mermaid
flowchart TD
    A["Bytes of .class per JVMS §4"] --> B["ClassFile.of().parse(bytes / Path)"]
    B --> C["ClassModel (class information)"]
    C --> D["FieldModel"]
    C --> E["MethodModel"]
    C --> F["Class-level Attributes"]
    C --> G["ConstantPool"]
    E --> H["CodeModel via Code attribute"]
    E --> I["Method-level Attributes"]
    D --> J["Field-level Attributes"]
    H --> K["CodeElement / Instruction"]
    H --> L["Attributes and pseudo-instructions"]
    G --> M["PoolEntry / ClassEntry / Utf8Entry ..."]
```

The tree structure lets tools read only the needed parts: getting method names does not require decoding every bytecode instruction; finding method calls only requires descending into `CodeModel`.

## 4. Entry Point: `ClassFile`, `ClassModel`, and Layered Traversal

From Java 24 onward, start with `ClassFile.of()`. This context provides:

- **`parse(byte[])` and `parse(Path)`** → `ClassModel`.
- **`build(ClassDesc, builderLambda)`** or `buildTo(...)` → creates a new class file.
- **`transformClass(ClassModel, ClassTransform)`** → produces bytes after transformation.
- **`verify(ClassModel)`, `verify(byte[])`, `verify(Path)`** → list of verification errors; empty when no errors are detected.
- **`withOptions(...)`** → customizes parse/write/transform policies when needed.

A `ClassModel` can be accessed in two ways:

**Selective access** via `thisClass()`, `majorVersion()`, `minorVersion()`, `flags()`, `interfaces()`, `fields()`, `methods()`, `attributes()`, `constantPool()`.

**Element traversal** via the `Iterable<ClassElement>` interface, e.g., using `for (ClassElement element : model)` and branching on `instanceof FieldModel`, `MethodModel`, etc. Similarly, `MethodModel` is a collection of `MethodElement`; `CodeModel` is a sequence of `CodeElement` in exact bytecode order.

### Immutable Model, Lazy Decoding

The Javadoc describes `ClassModel` as an **immutable model**, yet many parts are **lazily parsed**. This has two important consequences:

1. Reading method names usually does not force the API to decode every instruction; this suits scanning many files in CI.
2. Malformed files can cause **`IllegalArgumentException` to be thrown when calling an accessor**, not necessarily when `parse` is called. The Javadoc also warns that **lazy models may not be thread-safe**; do not share the same model across uncontrolled concurrent accesses merely because its interface is immutable.

For untrusted inputs, limit file sizes, handle exceptions along the data-reading path, and analyze in an environment that does not execute code. Parsing **is not `ClassLoader.defineClass`**, and does not run `main`, constructors, or static initializers of the inspected class.

Sources: [package `java.lang.classfile` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html), [`ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html).

## 5. Practice: Reading Structure and Finding Calls from `.class`

### 5.1. Creating a Simple Class as Input

Create `DemoTarget.java`:

```java
public class DemoTarget {
    private final int base;

    public DemoTarget(int base) {
        this.base = base;
    }

    public int plus(int value) {
        return Math.addExact(base, value);
    }
}
```

Compile using **javac JDK 24 or newer**:

```text
java -version
javac -version
javac --release 24 -d out DemoTarget.java
javap -v out/DemoTarget.class
```

`javap -v` is for visual comparison: you will see `major version: 68`, `minor version: 0`, constant pool, fields, methods, and instructions. When using JDK 25+, `--release 24` restricts the class-file target and API to the Java 24 milestone; it does not mean the system's default runtime is Java 24.

### 5.2. Reading with the Standard API

Create `InspectClassFile.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public class InspectClassFile {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java InspectClassFile path/to/X.class");
        }

        var api = ClassFile.of();
        ClassModel model = api.parse(Path.of(args[0]));

        System.out.println("Class: " + model.thisClass().asSymbol().displayName());
        System.out.printf("Version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        if (model.minorVersion() == ClassFile.PREVIEW_MINOR_VERSION) {
            System.out.println("Warning: class depends on preview features of this release");
        }

        for (FieldModel field : model.fields()) {
            System.out.println("Field: " + field.fieldName().stringValue());
        }

        for (MethodModel method : model.methods()) {
            System.out.printf("Method: %s %s%n",
                    method.methodName().stringValue(),
                    method.methodTypeSymbol().descriptorString());

            method.code().ifPresent(code -> {
                for (CodeElement element : code) {
                    if (element instanceof InvokeInstruction call) {
                        System.out.printf("  invokes: %s.%s%n",
                                call.owner().asSymbol().displayName(),
                                call.name().stringValue());
                    }
                }
            });
        }

        var errors = api.verify(model);
        System.out.println("Verification errors: " + errors.size());
    }
}
```

Run:

```text
javac --release 24 InspectClassFile.java
java InspectClassFile out/DemoTarget.class
```

Example output (exact ordering is determined by the compiler):

```text
Class: DemoTarget
Version: 68.0
Field: base
Method: <init> (I)V
  invokes: java.lang.Object.<init>
Method: plus (I)I
  invokes: java.lang.Math.addExact
Verification errors: 0
```

`MethodModel.code()` returns `Optional<CodeModel>` because **abstract/native** methods have no `Code` method body. `InvokeInstruction` models ordinary calls such as `invokestatic`, `invokevirtual`, and `invokespecial`; **`invokedynamic` has its own model**, so a tool searching for all calls must also handle `InvokeDynamicInstruction` and bootstrap metadata depending on its purpose.

The scan above inventories **calls present in bytecode**; it does not deduce which calls actually execute at runtime, nor does it include dependencies such as parameter types, annotations, or reflection.

## 6. Constant Pool: Storing Structure Instead of Computing Indices Manually

The constant pool is not a free-form `Map<String,Object>`. Entries per JVMS have **tags and reference relationships**:

| Entry Group | Example | Meaning |
| --- | --- | --- |
| `Utf8Entry` | `"DemoTarget"`, `"plus"`, `"(I)I"` | Names and descriptors encoded in the class file |
| `ClassEntry` | `java/lang/Object` | Reference type description in the class file |
| `NameAndTypeEntry` | `plus:(I)I` | Name and type of a field/method |
| `MethodRefEntry`, `FieldRefEntry` | `Math.addExact:(II)I` | Symbolic reference to a member |
| `IntegerEntry`, `StringEntry`... | Literal constants | Data used in code or metadata |
| `MethodHandleEntry`, `MethodTypeEntry`, `InvokeDynamicEntry`, `ConstantDynamicEntry` | Dynamic linking | Supports lambdas, dynamic call sites, and dynamic constants |

For example, the method descriptor `(II)I` has **two `int` parameters and an `int` return**, while `(I)V` takes one `int` parameter and returns `void`. `Ljava/lang/String;` denotes the reference type `String`; `[I` is an `int[]` array. These are **JVM descriptors**, not Java generic declaration syntax; generic types are usually described separately by the `Signature` attribute.

Interfaces like `ClassEntry` and `MethodRefEntry` can return a **symbolic descriptor**; for example, `call.owner().asSymbol()` is a `ClassDesc`. Prefer accessing via models and `ClassDesc`/`MethodTypeDesc`. When creating new files, the builder can create or reuse appropriate entries in `ConstantPoolBuilder`; users generally do not need to assign constant pool indices manually.

### Selective Reading to Save Overhead

`Utf8Entry.equalsString("work")` can compare by name **without always converting the entry to a String**. For tools scanning many classes:

```java
// Assume method is a MethodModel obtained from ClassModel.
boolean isStaticWork =
        (method.flags().flagsMask() & ClassFile.ACC_STATIC) != 0
        && method.methodName().equalsString("work");
```

Prefer checking access flags first, then checking the name, and only then reading deeper. However, a **malformed constant pool can throw an exception when accessed lazily**, so invalid data must be handled according to the tool's validation policy.

Sources: [package `java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html), [JVMS §4.4](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.4).

## 7. Attributes: Where Annotations, Records, Modules, and Metadata Live

Besides structural fields, `attribute_info` provides additional information at the **class**, **field**, **method**, **Code**, and certain nested levels. Important examples today:

| Attribute | Location / Meaning | API Type |
| --- | --- | --- |
| `Code` | Bytecode body of non-abstract/non-native methods | `CodeAttribute`; traversed as `CodeModel` |
| `SourceFile` | Source file name when provided by the compiler | `SourceFileAttribute` |
| `RuntimeVisibleAnnotations` | Annotations readable at runtime | `RuntimeVisibleAnnotationsAttribute` |
| `Signature` | Generic signature supplementing the JVM descriptor | `SignatureAttribute` |
| `Record` | Record components | `RecordAttribute` |
| `PermittedSubclasses` | Permitted subclasses of a sealed class | `PermittedSubclassesAttribute` |
| `Module` | Module metadata in `module-info.class` | `ModuleAttribute` |
| `StackMapTable` | Frame information supporting bytecode verification | `StackMapTableAttribute` |

Read a specific attribute via `AttributedElement.findAttribute(...)` with a mapper from `Attributes`:

```java
import java.lang.classfile.Attributes;
import java.lang.classfile.ClassFile;
import java.lang.classfile.attribute.SourceFileAttribute;
import java.nio.file.Path;

public class ReadSourceFile {
    public static void main(String[] args) throws Exception {
        var model = ClassFile.of().parse(Path.of(args[0]));
        model.findAttribute(Attributes.sourceFile())
                .map(SourceFileAttribute::sourceFile)
                .ifPresent(entry -> System.out.println(entry.stringValue()));
    }
}
```

`SourceFile` is **optional** metadata; if absent, the `Optional` is empty. For annotations, records, sealed classes, and modules, apply the same pattern using the **appropriate mapper** from `Attributes` and the corresponding specialized attribute type.

**Caution during transformation:** not every attribute can be kept verbatim when bytecode or the constant pool changes. Some attributes contain code offsets, constant pool indices, labels, or relational structures; you must choose a keep/drop/regenerate policy based on the API contract. `BootstrapMethodsAttribute` and `StackMapTableAttribute` have special handling and should not be assumed to always appear as ordinary elements during tree traversal.

Sources: [`java.lang.classfile.attribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html), [`Attributes`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/Attributes.html).

## 8. Instructions: Where Real JVM Instructions Are Modeled

`MethodModel` describes a method; when a method has code, `CodeModel` describes a sequence of **`CodeElement`**. These include real instructions and **pseudo-instructions** supporting labels, line numbers, exception handlers, or debug info.

| Type in `instruction` | Bytecode Form | Purpose |
| --- | --- | --- |
| `InvokeInstruction` | `invokestatic`, `invokevirtual`, `invokeinterface`, `invokespecial` | Analyzing direct method calls |
| `FieldInstruction` | `getfield`, `putfield`, `getstatic`, `putstatic` | Analyzing field accesses |
| `BranchInstruction` | Conditional/unconditional jumps | Modeling branches, typically referencing a `Label` |
| `ConstantInstruction` | `ldc` or opcode constant loads | Analyzing literals in code |
| `ReturnInstruction` | `ireturn`, `areturn`, `return`... | Method termination |
| `ExceptionCatch`, `LabelTarget`, `LineNumber` | Pseudo-instructions / metadata | Modeling catch regions, jump targets, line mappings |

Example iterating instructions by type:

```java
method.code().ifPresent(code -> {
    for (var element : code) {
        if (element instanceof java.lang.classfile.instruction.InvokeInstruction i) {
            System.out.println("Call: " + i.owner().asSymbol().displayName()
                    + "." + i.name().stringValue());
        }
    }
});
```

This is **reading** bytecode. Replacing instructions must go through **`CodeBuilder` and appropriate transforms** to preserve valid structure. Do not insert or delete raw bytes at arbitrary offsets, as doing so can break branch targets, exception tables, stack maps, constant pool references, or position-dependent attributes.

Sources: [`java.lang.classfile.instruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/package-summary.html), [`CodeModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeModel.html).

## 9. Generating Class Files with Builders Instead of Assembling Bytes

The Class-File API provides builders for classes, fields, methods, and code. The example below **creates a class containing only a static method** returning 42, without directly manipulating the constant pool; useful in code/bytecode generation tools.

Create `GenerateAnswer.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

public class GenerateAnswer {
    public static void main(String[] args) throws Exception {
        byte[] bytes = ClassFile.of().build(
                ClassDesc.of("demo.Answer"),
                builder -> builder
                        .withFlags(ClassFile.ACC_PUBLIC)
                        .withMethodBody(
                                "answer",
                                MethodTypeDesc.ofDescriptor("()I"),
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                code -> code.bipush(42).ireturn()));

        Path output = Path.of("out", "demo", "Answer.class");
        Files.createDirectories(output.getParent());
        Files.write(output, bytes);

        var errors = ClassFile.of().verify(bytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Invalid class: " + errors);
        }
        System.out.println("Wrote: " + output);
    }
}
```

Compile and run on **JDK 24** (or a newer JDK that provides the API):

```text
javac --release 24 GenerateAnswer.java
java GenerateAnswer
javap -verbose -classpath out demo.Answer
```

`MethodTypeDesc.ofDescriptor("()I")` means a **zero-argument method returning `int`**. `bipush(42)` pushes the number 42 onto the operand stack; `ireturn()` returns an `int`. The result has the method `public static int answer()`. This minimal example intentionally omits an instance constructor; if instance instantiation is needed, a valid constructor must also be built.

**Output version:** by default, the builder targets the class-file version matching the **JDK running the bytecode generator**, not automatically the `--release` used to compile the generator tool. If running `GenerateAnswer` on JDK 27, **check the `major/minor`** of the generated file; do not assume it is `68` just because the generator program was compiled with `--release 24`. When a tool needs to emit bytecode for an older Java version, configure the version explicitly via the corresponding API, use only instructions/attributes supported by the target JVM, and test compatibility.

Sources: [`ClassFile.build`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [`ClassBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassBuilder.html), [`CodeBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html).

## 10. Transforming Class Files with `ClassTransform`

For bytecode modification tasks, create a `ClassModel` and apply a `ClassTransform`. Example for testing: **remove methods named `debugInternal`**, keeping other elements. This operation **produces a new copy**; it does not overwrite the input file.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;

public class RemoveDebugMethods {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java RemoveDebugMethods input.class output.class");
        }

        var api = ClassFile.of();
        var model = api.parse(Path.of(args[0]));
        var transform = ClassTransform.dropping(
                element -> element instanceof MethodModel method
                        && method.methodName().equalsString("debugInternal"));

        byte[] updated = api.transformClass(model, transform);

        var errors = api.verify(updated);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Verification error: " + errors);
        }

        Path output = Path.of(args[1]);
        if (output.getParent() != null) {
            Files.createDirectories(output.getParent());
        }
        Files.write(output, updated);
    }
}
```

```text
javac --release 24 RemoveDebugMethods.java
java RemoveDebugMethods out/DemoTarget.class out/DemoTargetCopy.class
javap -p out/DemoTargetCopy.class
```

Because `DemoTarget` does not have a `debugInternal` method, the copy above **loses no methods**; this is a safe way to test the transform operation before applying it to a test class that has `debugInternal`. When testing with other classes, you must also review **call relationships**: deleting a method referenced by another method can lead to `NoSuchMethodError` at runtime. `verify` checks class-file conditions, not that the application preserves behavior or binary compatibility with all libraries.

`ClassTransform.dropping(...)` applies only to **ClassElement**; to change inside a method body, use **`MethodTransform`/`CodeTransform`** and the `ClassTransform.transformingMethodBodies(...)` factory when appropriate. `ClassTransform.andThen(...)` supports composing multiple transformation steps.

### Three Very Important Policies When Transforming

1. **Constant pool sharing:** by default, the original file's pool can be reused to reduce work; if many elements are dropped, consider a pool-rebuilding policy. Do not assume the transformed file will have an identical constant pool or preserve old entry ordering.
2. **Unrecognized attributes:** you must know the keep/drop policy during transformation, because data referencing offsets or the pool can become invalid. You can configure `ClassFile.AttributesProcessingOption`; custom attributes require a contract-compliant mapper.
3. **Stack maps, branch labels, frame computation:** builders have supporting facilities, but an appropriate class hierarchy resolver is still needed when referencing classes not on the system class loader; after generation, use the verifier and test class loading on the target runtime.

Sources: [`ClassTransform` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html), [package guide — transforming classfiles](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html).

## 11. Choosing a Tool: `javap`, Class-File API, or External Libraries?

| Need | Suitable Tool | Why |
| --- | --- | --- |
| Quickly inspect a `.class` file while debugging | `javap -v`, `javap -c` | Fast, built into the JDK |
| Traverse many classes and check names/descriptors/instructions in Java code | **Class-File API** | Standard API, typed model, lazy parsing |
| Generate or transform class files in an application requiring long-term maintenance | **Class-File API** | Public builders and transforms since JDK 24 |
| Application must compile and run on JDK 21 | Public bytecode library supporting Java 21 or upgrade JDK | Java 21 **does not have** `java.lang.classfile` |
| Must verify quality of generated classes | `ClassFile.verify` + target JVM tests | Verifier is a necessary step, not sufficient to confirm all behaviors |
| Need to work with multi-class JARs | Iterate `.class` entries in ZIP/JAR, accounting for multi-release entries | A JAR does not have a single major/minor version |

**Do not build new solutions on `jdk.internal.org.objectweb.asm` or `jdk.internal.*` packages.** These are internal components with no public API stability guarantee. At the same time, the Class-File API is not intended to replace `java.lang.reflect` for interacting with **already-loaded objects/classes**; the two APIs solve different problems.

### Build and Deployment

- **Maven:** use JDK 24+ for the compiler/toolchain; set `maven.compiler.release=24` if the product calls this API and the minimum deployment level is Java 24. Do not enable preview just for using the Class-File API.
- **Gradle:** use a Java toolchain supporting Java 24+, configure `options.release.set(24)` when targeting Java 24. Check Gradle version compatibility with the JDK running the daemon; the [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html) is the authoritative reference.
- **CI:** record the **JDK executing the tool**, **input major/minor**, **output major/minor**, preview policy, artifact checksums, and minimum runtime required to execute generated classes.
- **Module system:** `java.lang.classfile` belongs to `java.base`, requiring no incubator modules or `--add-exports` JVM flags to call the public API; modular applications may specify `requires java.base;` though `java.base` is read by default.

## 12. Testing and Issues to Recognize

| Situation | Symptom | How to Handle |
| --- | --- | --- |
| Compiling with JDK 21 | `package java.lang.classfile does not exist` | Select a Java 24 or higher compiler/toolchain |
| Input file has major version newer than parser supports | `IllegalArgumentException` during parse/accessor | Run the tool on a JDK that understands that class-file format |
| File uses Java 24 preview | `major=68, minor=65535` | Header can be parsed, but running the class requires the exact JVM 24 with `--enable-preview` |
| Malformed file | Parse or accessor throws an error | Catch exceptions, log source name, bound scanning scope |
| Method missing `Code` | `MethodModel.code()` is empty | Normal for abstract/native methods; handle the `Optional` |
| Transform breaks branches/stack maps | `verify` reports errors or JVM rejects loading | Review labels, bytecode, descriptors, hierarchy resolver |
| Transform drops a method still being called | Runtime `NoSuchMethodError` | Check ABI and integration tests; verifier does not replace dependency checks |
| Running on JDK 27 generates classes higher than expected | `javap -v` shows major greater than 68 | Explicitly configure class-file target, inspect output rather than assuming from tool compiler target |
| Parsing `module-info.class` as a regular class | Missing expected superclass/methods | Use `ClassModel.isModuleInfo()`, handle `ModuleAttribute` |

### Recommended Test Matrix

- [ ] Standard Java 24 class `68.0`: parse, list fields/methods, verify.
- [ ] Class with `SourceFile`, `Signature`, record, sealed class, or annotation metadata.
- [ ] Abstract/native methods without `Code`; regular methods with `Code`.
- [ ] Bytecode with `invokestatic`, `invokevirtual`, `invokedynamic`, and dynamic constants.
- [ ] Java 24 preview class `68.65535` if the tool needs to recognize preview policies.
- [ ] Truncated class, invalid constant pool index, or malformed descriptor; must not cause the processing pipeline to lose control.
- [ ] Pass-through transform and element-dropping/modifying transform; check verifier, metadata, and runtime linkage.
- [ ] Regular JAR and **multi-release JAR**: select the class variant matching the target Java version.
- [ ] Test execution on the **actual JDK that will be used**; distinguish successful parsing from successful loading/execution.

## 13. Review Questions

**1. Why does the Class-File API in JDK 24 not require `--enable-preview`?** Because JEP 484 became **final** in Java 24; the preview requirement belonged to the earlier JDK 22/23 milestones.

**2. How do `ClassModel` and `ClassBuilder` differ?** `ClassModel` is an immutable/lazy read model of a class file; `ClassBuilder` accepts elements to generate a new class file. `ClassTransform` connects the read and write streams.

**3. Why is `constant_pool_count - 1` not simply the count of Java entry objects?** The constant pool is an indexed binary structure where `Long`/`Double` take two slots per the JVM Specification; entries may also be decoded on demand.

**4. Will a `68.65535` class file run on a Java 27 JVM if preview is enabled?** No. Preview bytecode is tied to the **exact release** it was compiled for, namely Java 24 in this example.

**5. Does `ClassFile.verify(bytes)` returning an empty list mean the class is safe and fully compatible?** No. You still must verify dependencies, business behavior, class hierarchy, module/classpath, loadability, and security conditions.

## Official References

1. [JVMS Java 24 — `4.1 The ClassFile Structure`](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.1), [`4.4 Constant Pool`](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.4), [`4.7 Attributes`](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.7): bytecode format specification.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms Class-File API as a standard API from JEP 484.
3. [Javadoc Java 24 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): package documentation with parse, build, and transform examples.
4. [Javadoc Java 24 — `java.lang.classfile.attribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html): attribute models.
5. [Javadoc Java 24 — `java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html): constant pool and lazy parsing mechanism.
6. [Javadoc Java 24 — `java.lang.classfile.instruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/package-summary.html): bytecode model interfaces.
7. [Javadoc Java 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [`ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html), [`ClassTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html): parse/build/verify/transform methods.
8. [Javadoc Java 27 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): confirms the packages remain public API as of late 2026.
9. [JEP 484 — Class-File API](https://openjdk.org/jeps/484): standardization milestone; [JEP 457](https://openjdk.org/jeps/457) and [JEP 466](https://openjdk.org/jeps/466) cover preview history prior to Java 24.

> **Guiding principle:** A class file is a binary structure defined by the JVM Specification; the four `java.lang.classfile` packages provide models, builders, and transforms to manipulate it via a standard API. When building new tools, choose a still-maintained JDK, check the **version and validity of output bytecode**, and keep runtime testing and application compatibility checks in your release workflow.
