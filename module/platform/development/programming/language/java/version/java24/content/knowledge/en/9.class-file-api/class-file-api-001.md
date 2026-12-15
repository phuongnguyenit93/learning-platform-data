# JEP 484: Class-File API Becomes a Standard API in Java 24

## 1. Why Is JEP 484 Important?

**JEP 484 — Class-File API** officially brings an API for **parsing, generating, and transforming Java `.class` files** into the Java SE 24 platform. Starting from Java 24, bytecode analysis tools, class-generation libraries, dependency checkers, instrumentation tools, and build systems can directly use the public APIs in `java.lang.classfile` instead of manually parsing every byte of the class-file format.

This knowledge remains relevant today: `java.lang.classfile` has been a **standard API since Java 24** and is still present in the JDK 27 API specification. `--enable-preview` is not required to use the **official Class-File API**, even though Java 24 has *other* features in preview. When writing code to run on newer JDKs, always check the Javadoc of the **target version**, as auxiliary types and methods may continue to evolve after Java 24.

### Status by Version

| Java | Stage | Implications for Use |
| --- | --- | --- |
| Java 22 | **JEP 457 — First Preview** | Experimental API available, not yet a stable contract |
| Java 23 | **JEP 466 — Second Preview** | Continued design refinement and feedback |
| **Java 24** | **JEP 484 — Final/standard** | Officially provided in the `java.base` module, no preview required |
| **Java 25, 26, 27** | **Still a standard API** | Continues to be provided; check the target release Javadoc for API changes/additions |

This lesson belongs to the **Class-File API** chapter of the Java 24 module. After completing it, you can:

1. Explain the difference between the **`.class` format specification in JVMS** and the **Class-File API library**.
2. Identify the `ClassFile`, `ClassModel`, `MethodModel`, `CodeModel`, builder, transform, and constant pool components.
3. Write JDK 24 code to **parse** a `.class` file and inspect field/method names and the class-file version.
4. **Generate** a real class file and **transform** a class using `ClassTransform`, then verify the result.
5. Assess risks regarding versions, verification, custom attributes, and compatibility when upgrading bytecode-processing tools.

**Official foundational references:** [JEP 484](https://openjdk.org/jeps/484), [Java SE 24 API — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html), [Java SE 24 API — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [JVMS 24, Chapter 4](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html).

## 2. What Does the API Do and Not Do?

A `.class` file is not Java source code. It contains the **class file format** specified by JVMS: magic number, major/minor version, constant pool, access flags, class/superclass, interfaces, fields, methods, and attributes. The bytecode of each method with a body resides in the `Code` attribute.

```mermaid
flowchart LR
    A[Java source .java] -->|javac| B[Class file .class]
    B -->|ClassFile.parse| C[ClassModel]
    C -->|read| D[Fields / Methods / Attributes]
    C -->|transformClass| E[New .class bytes]
    F[ClassBuilder + CodeBuilder] -->|ClassFile.build| E
    E -->|verify / run tests| G[Check validity and behavior]
```

Three main tasks:

| Task | Core API | Application Examples |
| --- | --- | --- |
| **Parse / inspect** | `ClassFile.parse(...)`, `ClassModel`, `FieldModel`, `MethodModel`, `CodeModel` | Inventorying methods, reading flags and class-file versions, finding bytecode operations |
| **Generate** | `ClassFile.build(...)`, `ClassBuilder`, `MethodBuilder`, `CodeBuilder` | Generating adapters, proxies, serializers, or code for frameworks or build tools |
| **Transform** | `ClassFile.transformClass(...)`, `ClassTransform`, `MethodTransform`, `CodeTransform` | Instrumentation, rewriting method bodies, filtering elements, or analyzing/rewriting bytecode |

**Clarifying boundaries:** The Class-File API does not compile Java source into bytecode (that is the role of compilers like `javac`), does not automatically load or execute generated classes, does not determine whether a class is compatible with the target runtime, and does not verify business semantics. It also does not replace all needs for ASM/Byte Buddy across every ecosystem: those libraries may still offer their own DSLs, plugins, and support levels, which should be compared by use case.

The feature resides in **`java.base`**, with the following public packages:

- [`java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): Core API and models/builders/transforms.
- [`java.lang.classfile.attribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html): Class-file attributes.
- [`java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html): Constant pool entries and builders.
- [`java.lang.classfile.instruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/package-summary.html): Modeling of `Code` attribute instructions.

These packages are **public API**. With JDK 24, you do not need `--add-exports`, `--add-opens`, `--add-modules`, or importing `jdk.internal.org.objectweb.asm` to call them. If an application has a `module-info.java`, the `java.base` module is read by default under JPMS rules.

## 3. Architecture: Model, Element, Builder, Transform

### 3.1. `ClassFile` Is the Entry Point

`ClassFile` is a **sealed interface** that provides a context for class-file operations. Some key calls matching the **exact JDK 24 Javadoc**:

```java
ClassFile cf = ClassFile.of();
ClassModel model = cf.parse(bytes);         // read from byte[]
ClassModel fromDisk = cf.parse(path);       // read from Path; throws IOException
byte[] generated = cf.build(classDesc, cb -> { /* configure builder */ });
byte[] rewritten = cf.transformClass(model, transform);
var errors = cf.verify(generated);          // List<VerifyError>
```

`ClassFile.of(...)` also accepts options to customize class parsing/writing, such as handling unknown attributes, debug info, stack maps, constant-pool sharing, and class hierarchy resolvers. For basic examples, start with `ClassFile.of()` using defaults to minimize errors.

### 3.2. Models Are Immutable Structures, Parsed on Demand

`ClassModel` represents a class file. Sub-models such as `FieldModel`, `MethodModel`, and `CodeModel` provide fields, methods, and bytecode respectively. Models have an **immutable interface** and use **lazy parsing**: accessing `methods()` does not force parsing every instruction of every method.

| Component | What to Read | Notes |
| --- | --- | --- |
| `ClassModel.thisClass()` | Class name as a `ClassEntry` | Can call `.asInternalName()` or `.asSymbol()` |
| `ClassModel.majorVersion()` / `minorVersion()` | Class-file version | Java 24 uses major **68**; preview class files have minor **65535** |
| `ClassModel.fields()` | List of `FieldModel` | Fields have a name, descriptor, flags, and attributes |
| `ClassModel.methods()` | List of `MethodModel` | Includes bytecode constructors named `<init>` |
| `MethodModel.code()` | `Optional<CodeModel>` | `abstract`/`native` methods typically have no `Code` attribute |
| `ClassModel.constantPool()` | `ConstantPool` | References are stored across various entry types with different tags |

In addition to list-based access, you can use `for (ClassElement e : model)` or `model.elementStream()` to iterate sequentially over elements. Those `ClassElement` instances may be `MethodModel`, `FieldModel`, or attributes. When descending into `MethodModel`/`CodeModel`, use `MethodElement`/`CodeElement` accordingly.

**Important note when writing tools:** `parse(...)` may complete before malformed data deeper in the class file is touched. Therefore, `IllegalArgumentException` can also occur **after** the `parse` call, when code accesses fields, methods, attributes, or instructions. The JDK 24 Javadoc also notes that lazy models **may not be thread-safe**; do not share a `ClassModel` undergoing lazy inflation across multiple worker threads without an appropriate synchronization strategy.

### 3.3. Builders Produce Bytes; Transforms Modify Streams of Elements

In contrast to models, builders describe what to write: `ClassBuilder`, `MethodBuilder`, `CodeBuilder`. The `with...` methods and `CodeBuilder` instruction methods work with nominal descriptors from `java.lang.constant` such as `ClassDesc` and `MethodTypeDesc`.

A `ClassTransform` is a function that takes a **builder** and each **`ClassElement`**: for each element, it can pass it through unchanged (`builder.with(element)`), drop it, or replace it with new elements. Similar transforms exist at the method and code levels (`MethodTransform`, `CodeTransform`) and can be composed. The API also optimizes by sharing/copying the constant pool during transformation, though it does not guarantee that every transformation produces valid output on its own.

## 4. Example 1 — Reading Class Name, Fields, Methods, and Version on JDK 24

Create `Sample.java`:

```java
public class Sample {
    private int count = 2;

    private void debug() { // Intentionally uncalled: used for the transformation example
        System.out.println("debug only");
    }

    public int doubleCount() {
        return count * 2;
    }

    public static void main(String[] args) {
        System.out.println(new Sample().doubleCount());
    }
}
```

Compile on **JDK 24**:

```bash
java --version
javac --version
javac --release 24 Sample.java
java Sample
```

Sample application output: `4`. Now write the `InspectClass24.java` tool:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class InspectClass24 {
    public static void main(String[] args) throws Exception {
        Path source = Path.of(args.length == 0 ? "Sample.class" : args[0]);
        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(source);

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.printf("Version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        for (FieldModel f : model.fields()) {
            System.out.println("Field: " + f.fieldName().stringValue());
        }
        for (MethodModel m : model.methods()) {
            System.out.println("Method: " + m.methodName().stringValue()
                    + " " + m.methodType().stringValue());
        }

        var errors = classFile.verify(model);
        System.out.println("Verification errors: " + errors.size());
        errors.forEach(System.out::println);
    }
}
```

Execute:

```bash
javac --release 24 InspectClass24.java
java InspectClass24 Sample.class
```

You will see type `Sample`, `Version: 68.0`, field `count`, methods `<init>`, `debug`, `doubleCount`, `main` (with descriptors), and `Verification errors: 0` for the valid class file just created. Line order depends on the order of components in the `.class` file. `methodType().stringValue()` is a **JVM descriptor**, such as `()I` for a method returning `int`; it is not a Java signature string with fully qualified type names.

You can compare with the standalone JDK tool:

```bash
javap -p -v Sample.class
```

`javap` is a way to inspect externally; `ClassFile.parse` is suitable when you need to integrate analysis logic into a Java tool or framework. Note that this example **does not load or execute the bytecode** of `Sample.class` when parsing.

### Handling Untrusted Data

When a `.class` file comes from an external source, do not only wrap `parse(...)` in a `try/catch`:

```java
try {
    ClassModel model = ClassFile.of().parse(untrustedBytes);
    // Accessors here can still throw IllegalArgumentException due to lazy parsing
    model.methods().forEach(m -> System.out.println(m.methodName().stringValue()));
} catch (IllegalArgumentException malformed) {
    System.err.println("Invalid class file or unsupported by runtime: "
            + malformed.getMessage());
}
```

In a real application, add input size limits, file count controls, read permissions, and `IOException` handling when reading from a `Path`. `ClassFile` is not a sandbox mechanism for running untrusted code.

## 5. Example 2 — Generating a Class File with `main()` Using the Standard API

The next example creates `GeneratedHello.class` entirely via builders. There is no need to manually assemble `0xCAFEBABE`, instruction offsets, or constant pool indices.

Create `GenerateHello24.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

public class GenerateHello24 {
    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of();

        ClassDesc generatedClass = ClassDesc.of("GeneratedHello");
        ClassDesc system = ClassDesc.of("java.lang.System");
        ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

        MethodTypeDesc mainType = MethodTypeDesc.of(
                ConstantDescs.CD_void, ConstantDescs.CD_String.arrayType());
        MethodTypeDesc printlnType = MethodTypeDesc.of(
                ConstantDescs.CD_void, ConstantDescs.CD_String);

        byte[] bytes = cf.build(generatedClass,
                cb -> cb.withFlags(ClassFile.ACC_PUBLIC)
                        .withMethodBody(ConstantDescs.INIT_NAME,
                                ConstantDescs.MTD_void,
                                ClassFile.ACC_PUBLIC,
                                code -> code.aload(0)
                                        .invokespecial(ConstantDescs.CD_Object,
                                                ConstantDescs.INIT_NAME,
                                                ConstantDescs.MTD_void)
                                        .return_())
                        .withMethodBody("main", mainType,
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                code -> code.getstatic(system, "out", printStream)
                                        .ldc("Hello Class-File API")
                                        .invokevirtual(printStream, "println", printlnType)
                                        .return_()));

        var errors = cf.verify(bytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Invalid generated class: " + errors);
        }
        Files.write(Path.of("GeneratedHello.class"), bytes);
        System.out.println("Generated " + bytes.length + " bytes");
    }
}
```

Test on JDK 24:

```bash
javac --release 24 GenerateHello24.java
java GenerateHello24
java GeneratedHello
javap -c GeneratedHello
```

Output when running the generated class:

```text
Hello Class-File API
```

Explanation of key parts:

- `ClassDesc` and `MethodTypeDesc` express **class names, return types, and parameters** using structurally validated objects, instead of error-prone manual JVM descriptor string concatenation.
- `withMethodBody("<init>", ...)` generates the default constructor, with `aload(0)`, `invokespecial Object.<init>()`, and `return_()`.
- `withMethodBody("main", ...)` generates `public static void main(String[] args)`, reads `System.out`, pushes the string onto the operand stack (`ldc`), invokes `PrintStream.println`, and returns.
- The builder produces **bytes**; `Files.write` is the step that writes them to a file. **Creating a file** is different from **loading a class or invoking `main`**, so running `java GeneratedHello` is still required to test the execution path.

`ClassFile.of().build(...)` targets by default the **class-file version supported by the current JDK**. On JDK 24, a newly generated class file typically has major version **68**. When running the same generator on JDK 27, the default output may have major version **71** and will not run on JDK 24. You can configure `.withVersion(...)` when targeting an older version, but changing the version header alone **does not guarantee** that the bytecode, attributes, and API references are compatible with the older runtime. You must verify validity and test on the target JDK.

## 6. Example 3 — Transforming a `.class` File via `ClassTransform`

This is a **controlled academic** example: removing the uncalled private method `debug()` from `Sample` in Section 4. Deleting a method that is still being called may yield a parseable class file, but the application can fail with `NoSuchMethodError` at runtime; only operate on a **copy of the test file**.

Write `StripDebug24.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;

public class StripDebug24 {
    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of();
        ClassModel input = cf.parse(Path.of("Sample.class"));

        ClassTransform removeDebug = ClassTransform.dropping(element ->
                element instanceof MethodModel method
                        && method.methodName().stringValue().equals("debug"));

        byte[] modified = cf.transformClass(input, removeDebug);
        var errors = cf.verify(modified);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Invalid transform: " + errors);
        }

        // The class name inside the bytes is STILL Sample; this is just a file for inspection.
        Files.write(Path.of("SampleStripped.class"), modified);

        ClassModel result = cf.parse(modified);
        System.out.println("Methods after transform:");
        result.methods().forEach(method ->
                System.out.println(method.methodName().stringValue()));
    }
}
```

Compile and test:

```bash
javac --release 24 StripDebug24.java
java StripDebug24
java InspectClass24 SampleStripped.class
```

The final method list **no longer contains `debug`**; the other methods are still listed. `SampleStripped.class` is the **filename of the copy** and **does not change the internal class name** (`thisClass()` is still `Sample`); you cannot run `java SampleStripped` as if a new Java class had been created. To deploy a genuinely new class, you must also account for internal names, paths, classloaders, signatures, and links with other classes.

`ClassTransform.dropping(...)` is a concise way to filter out an element. When you need to replace instructions, you can use `CodeTransform` attached to a `MethodTransform`/`ClassTransform`; when only analyzing, there is no need to transform bytes. The Java 24 Javadoc describes this model as an element-stream transformation: **keep, drop, or replace** each part, with default constant-pool sharing optimization.

## 7. Verifying Correctness: `verify` Does Not Replace Runtime Testing

`ClassFile.verify(...)` returns a `List<VerifyError>`; an empty list means **no verification errors were detected by the API's verifier**. It is useful after `build` and `transformClass`, but it **does not** prove that every class will load successfully in a real application environment or that business behavior remains correct.

A useful verification workflow:

1. **Verify bytes:** `ClassFile.of().parse(...)`, read `majorVersion()`/`minorVersion()`, then call `verify(...)` on the result.
2. **Inspect structure:** check methods, fields, constant pool, and key attributes; cross-check with `javap -v` when needed.
3. **Verify dependency resolution:** code may reference classes/methods not present on the runtime classpath/module path. `verify` cannot substitute for loading/linking in the target system.
4. **Test behavior:** run unit/integration tests with the real classloader, libraries, module path, and JDK. For instrumentation, test `StackMapTable`, exception handlers, lambdas/invokedynamic, records/nestmates/sealed classes, and real-world edge-case classes.
5. **Test version compatibility:** run the tool and generated classes on all JDKs in the support matrix, not only inside the author's IDE.

**Common errors or false assumptions:**

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| `package java.lang.classfile does not exist` | Using JDK 21/23 or compiling with `--release` below 24 | Use JDK 24+ with `--release 24` or higher, or keep an appropriate bytecode library for older runtimes |
| `NoSuchMethodError` when running a Class-File API tool | Compiled against a newer JDK, but runtime lacks a method added after Java 24 | Pin the runtime JDK, check `@since` in the target Javadoc, and build with the appropriate `--release` |
| `UnsupportedClassVersionError` | Class file has a major version higher than the target JVM, e.g., 68 running on Java 21 | Lower the target validly or recompile/regenerate classes compatible with the target JVM |
| `IllegalArgumentException` after `parse` returned a model | Lazy parsing detected a malformed class file while traversing deeper into the model | Wrap the entire traversal in `try/catch`; validate sources and bound input |
| `ClassFile.verify(...)` reports stack map, label, or instruction errors | Generation/transformation logic violates JVMS constraints | Check `CodeBuilder`, control flow, stack maps, and class hierarchy resolver |
| Transformed file fails to run despite empty `verify` | Dropped a still-called method, missing dependency class, or changed signature | Check runtime linkage and regression tests; do not rely solely on verifier error count |
| Lost or unexpected custom attributes | Unknown attribute or one depending on modified offsets/constant pool | Check `AttributeMapper`, `AttributesProcessingOption`, and attribute retention policies |
| Processing a newer-JDK class fails on a JDK 24 tool | The JDK 24 tool does not support the newer class-file major version format | Upgrade the JDK running the tool or restrict inputs to supported class-file versions |

### Two Technical Considerations When Transforming Bytecode

**Constant pool and attributes:** The Class-File API maintains references via constant-pool entries and supports pool sharing during transforms to optimize speed and byte copying. Do not manually edit constant-pool indices in a `byte[]`. Custom or unrecognized attributes may require an `AttributeMapper` and an appropriate `ClassFile.AttributesProcessingOption` policy; dropping an attribute can alter debug data, tooling, or framework behavior.

**Stack maps and class hierarchy:** When modifying control flow or instructions, stack-map generation depends on bytecode constraints and class relationship information. Options `ClassFile.StackMapsOption` and `ClassFile.ClassHierarchyResolverOption` can affect accuracy. In agents or environments with custom classloaders, the default resolver may not see the entire class hierarchy. Do not disable stack maps just to bypass verifier errors without understanding class-file version requirements.

## 8. Practical Applications and Tooling Decisions

| Practical Need | Suitability of Class-File API | What to Measure / Test |
| --- | --- | --- |
| Scanning artifacts for classes/methods/descriptors | Very suitable | Speed on large JARs, malformed class files, supported versions |
| Generating classes for frameworks/serialization | Suitable | Bytecode verification, classloader, caching, and memory |
| Instrumenting methods for metrics/tracing | Suitable, but requires bytecode knowledge | Control flow, exception handlers, stack maps, target JDK/framework |
| Editing specialized attributes or constant pool | Suitable with proper mappers/options | Unknown attributes, information preservation, and compatibility |
| Replacing all of ASM/Byte Buddy in a large product | Case-dependent, not automatic | Migration cost, existing plugins, API DSL, performance, test quality |
| Compiling `.java` source to `.class` | Use a compiler, not directly this API's job | `javac` version, `--release`, dependencies, and annotation processing |

Capabilities such as **Stream Gatherers, Class-File API, virtual threads no longer pinning on `synchronized` locks, AOT class loading/linking, and ML-KEM/ML-DSA** are all notable JDK 24 highlights, but **they do not depend on one another**. Using `ClassFile` to build a bytecode reader does not automatically enable AOT, post-quantum cryptography, or alter virtual-thread scheduling behavior; each has its own configuration and testing mechanisms.

## 9. Compatibility When Upgrading JDKs

### 9.1. Distinguishing API Version from Class-File Version

Two versions are easily confused:

- **API version:** your tool calls `java.lang.classfile.ClassFile` and methods available on the running JDK. The standard API is present from **Java 24**; methods introduced later still require checking `@since`.
- **Data version:** each `.class` has a **major/minor version** per JVMS. JDK 24 has class major **68**; JDK 25 = **69**, JDK 26 = **70**, JDK 27 = **71**. Tools running on an older JDK may fail to read newer class files.

A `.class` file using a Java 24 preview feature may have **minor version 65535** (for example `68.65535`) and is only processed by the matching JVM of that same release with preview enabled. That is a property **of the class file containing preview bytecode**; it does **not** mean `java.lang.classfile` itself is preview: the Class-File API has been final since Java 24.

### 9.2. When Building a Tool on a Newer JDK That Must Support Java 24

In a CI pipeline, you can compile tool sources on a newer JDK with `--release 24` **if the target compiler still supports that release**, and confirm no Class-File APIs added after Java 24 are used. However, the `.class` data **generated** by the tool still needs its **class-file version** specified and tested separately: `--release 24` affects the **tool's own code**, not automatically forcing every output of `ClassFile.build(...)` to become `.class` 68 when the tool runs on another JDK.

If multiple JDK versions must be supported, document the matrix clearly:

| Component | Must Declare |
| --- | --- |
| JDK compiling the tool | E.g., `javac 27` with `--release 24` |
| JDK running the tool | E.g., Java 24 or Java 27; this **determines** the default API and class version |
| **Input** class-file version | E.g., major 61/65/68; must not exceed the running JDK's parser capability |
| **Output** class-file version | E.g., major 68 and minor 0 if genuinely supporting Java 24 |
| JDK running the **generated class** | Test on the target JVM, do not rely solely on `verify` |
| Library APIs/modules referenced by bytecode | Do they exist on the target runtime and reside on the classpath/module path? |

### 9.3. Appropriate Upgrade Path Today

Because Java 24 is **not an LTS release**, when deciding on a production runtime you should check which JDK releases are currently vendor-supported and meet system requirements. Most logic built on the standard Class-File API can move forward to compiling/testing with a newer JDK; however, you must review API changes, new class-file attributes/instructions, and supported JDKs. Avoid using `sun.*`, `jdk.internal.*`, or internal bytecode APIs as a long-term solution; adopting the public `java.lang.classfile` classes provides a standardized foundation from Java 24 onward.

## 10. Practice Checklist and References

When doing exercises or applying the Class-File API to a tool/framework:

1. Confirm `java --version`, `javac --version`, and target `--release` are **24 or higher**; the standard Class-File API does not require `--enable-preview`.
2. Confirm you are reading the **Javadoc of the target JDK**, not using a JDK 27 method in an example advertised to run on JDK 24.
3. Read `.class` files via `ClassFile.parse`, inspect `ClassModel.thisClass()`, `majorVersion()`, and only the data actually needed.
4. Generate or transform via public builders/transforms; prefer `ClassDesc`/`MethodTypeDesc` over manipulating raw offsets or constant-pool indices.
5. Call `ClassFile.verify` on outputs, then run `javap` and regression tests on the exact target JVM, classloader, and module path.
6. For untrusted input, handle `IOException`, `IllegalArgumentException` from lazy parsing, size limits, and unrecognized attributes.
7. When migrating JDKs, check the versions of the **tool**, **input class files**, **output class files**, **execution runtime**, and update the list of bytecode library dependencies.

### Official Sources

1. [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) — standardization decision in JDK 24; check [JEP 457](https://openjdk.org/jeps/457) and [JEP 466](https://openjdk.org/jeps/466) for preview history.
2. [Java SE 24 & JDK 24 API — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — detailed documentation on parsing, generating, transforming, builders, attributes, and constant pool.
3. [JDK 24 API — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [`ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html), [`ClassTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html), [`ClassBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassBuilder.html) — exact method signatures for version 24.
4. [JVMS Java SE 24, Chapter 4 — The Class File Format](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) — `.class` structure, major/minor version, constant pool, and bytecode constraints.
5. [JDK 24 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms Class-File API as a standard API in release 24.
6. [Java SE 27 & JDK 27 API — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — cross-check current API status after Java 24; when using JDK 25–27, open that release's Javadoc to verify added methods.
