# Lazy Parsing, Immutable Models, and Handling Malformed Class Files

> **Scope: Java 24 Class-File API.** Starting in **JDK 24, JEP 484** makes the API for reading, generating, and transforming class files in `java.lang.classfile` a **standard feature** of Java SE; `--enable-preview` is not required. This lesson explains **lazy parsing**, the meaning of **immutable models**, and how to **detect, classify, and handle corrupted class files** when building bytecode inspection tools. The principles still apply on newer JDKs (Java 25/26 Javadocs continue to describe lazy inflation and errors at accessors). As of **29/11/2026**, JDK 24 is past its regular update cycle; use a supported JDK to run tools in production, such as a **JDK 25 LTS** distribution still receiving patches.

## 1. What Is the Class-File API Used For?

A `.class` file contains the binary format specified by the **Java Virtual Machine Specification (JVMS) — Chapter 4**: class-file version, constant pool, class info, fields, methods, attributes, bytecode, stack map frames, and more.

Java 24 provides the **Class-File API** to manipulate this format through a standardized model:

- **Reading and analyzing:** converting class-file bytes into a `ClassModel` to traverse its structure.
- **Generating:** constructing class files using the corresponding builders.
- **Transforming:** reading original elements, choosing what to keep or replace, and emitting bytes for a new class.
- **Verifying:** using `ClassFile.verify(...)` to collect verification errors at the class/bytecode level.

Main packages:

| Package | Contents |
| --- | --- |
| `java.lang.classfile` | `ClassFile`, `ClassModel`, `MethodModel`, `FieldModel`, `CodeModel`, elements, builders, and transforms |
| `java.lang.classfile.attribute` | Attribute types for classes, methods, fields, code, and read/write rules |
| `java.lang.classfile.constantpool` | `ClassEntry`, `Utf8Entry`, and constant pool entries |
| `java.lang.classfile.instruction` | Models for bytecode instructions and pseudo-instructions |

The API was introduced in Java 22–23 in preview and **finalized in Java 24** via **JEP 484**. Do not copy examples from older preview iterations verbatim when the final Javadoc changed signatures or rules. Always look up the API for the **exact target JDK**.

### Distinguishing from Runtime Loading/Programming

`ClassFile.of().parse(bytes)` **analyzes binary data**; it does not create an instance of the class in the class file and **does not run `main` or `<clinit>`** of that class. This makes it well-suited for static analysis tools. It also **does not completely replace** class loading, linkage, JVM verification, or system security policies.

## 2. API Model: Element, Model, Builder, Transform

When reading bytes, the API returns a **model tree**:

```mermaid
flowchart TD
    B["class bytes / Path"] --> P["ClassFile.of().parse(...)"]
    P --> C["ClassModel"]
    C --> F["FieldModel"]
    C --> M["MethodModel"]
    C --> A["Attributes / Constant Pool"]
    M --> CM["CodeModel (if present)"]
    CM --> I["Bytecode instructions"]
    C -.->|"Immutable Elements"| T["Builders / ClassTransform"]
    T --> NB["new class bytes"]
```

`ClassModel` is the **root** of a class model. `fields()` and `methods()` provide direct access to what is needed; traversing `ClassModel` as an `Iterable<ClassElement>` fits when inspecting a heterogeneous stream of elements. `MethodModel.code()` returns `Optional<CodeModel>` because `abstract` or `native` methods may lack a `Code` attribute.

**Element/model** structures represent parsed data through an immutable interface. **Builders** provide operations for writing a new class. **Transforms** connect an input model to an output builder. This approach allows reusing old elements in a transformation without mutating an existing `ClassModel`.

| Concept | Role | Nature |
| --- | --- | --- |
| `ClassFile` | Context for parse/build/transform/verify with options | Entry point for class-file operations |
| `ClassModel` | Accesses version, name, fields, methods, attributes | Immutable data model whose contents are parsed on demand |
| `FieldModel`, `MethodModel` | Reads names, descriptors, flags, and attributes | Sub-elements/models |
| `CodeModel` | Traverses instructions, exception tables, and code components | May be instantiated/decoded lazily |
| `ClassBuilder` and related builders | Writes new structures | Stateful construction model |
| `ClassTransform` | Filters/converts elements when writing a new class | No need to mutate the parsed class |

## 3. What Is Lazy Parsing?

**Lazy parsing** (*lazy inflation*) means **the API defers interpreting many parts of the binary file until the program actually requests them**. For example, a tool that only reads the class name and method list might not need to decode every instruction in the `Code` attribute, every annotation, or every symbolic descriptor in the constant pool.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;

ClassModel model = ClassFile.of().parse(bytes);
System.out.println(model.thisClass().asInternalName());
System.out.println(model.methods().size());
```

The operations above require structural metadata; they **do not require traversing the bytecode** of every method.

Conversely:

```java
model.methods().forEach(method ->
        method.code().ifPresent(code ->
                code.forEach(instruction -> System.out.println(instruction))
        )
);
```

When the program accesses `CodeModel` and its instructions, previously unparsed data gets decoded. **There is no guarantee** that all accessors have the same cost or that implementations follow an exact parsing schedule; benchmark on the actual JDK.

### How Does Lazy Parsing Differ from "Partial File Reading"?

Distinguish clearly:

- **Reading bytes:** `ClassFile.parse(byte[])` accepts an existing byte array; `parse(Path)` may perform I/O to read the file's data.
- **Interpreting bytes:** many structures, attributes, and constant-pool entries are constructed/decoded **on demand**, instead of parsing everything in a single pass.
- **Validating contents:** unaccessed data may **not yet have had errors detected**.

Therefore, lazy parsing does **not** mean streaming data from disk in constant memory. Do not claim `parse(Path)` avoids reading the whole file, nor treat `parse(bytes)` as "fully read and valid."

### Why Is Lazy Parsing Useful?

In tools analyzing thousands of class files, we often only need class names, method names, and a few attributes. Lazy parsing avoids unnecessary work. However, deeper structures are evaluated only when requested; **CPU cost and error timing can shift to the model traversal step**.

## 4. Immutable Models: Benefits and Limits

**Class-file elements** and parsed models expose an **immutable interface**: there is no operation to change `methodName`, delete a field, or update an instruction **directly on the original `ClassModel` object**. This model fits controlled analysis and transformation:

1. Parse bytes into a `ClassModel`.
2. Traverse elements to keep, drop, or replace.
3. Pass selected elements into a builder/transform.
4. Receive a **new class-file byte array**.
5. Parse and verify the output before feeding it to the next pipeline stage.

**Immutable does not automatically mean thread-safe.** The Java 24/25/26 Javadocs state explicitly that models may **not be safe for concurrent access** because initialization/inflation happens lazily. A model with a read-only API can still hold **internal caches** populated on first access.

Usage rules:

- **Prefer owning each `ClassModel` within a single task/thread** while traversing lazy data.
- To process many class files in parallel, assign **different class files to separate tasks**, each parsing and traversing its own model.
- To share results across threads, **copy metadata into dedicated DTOs/records** that have been fully read and validated. Immutable records/lists created for sharing differ from a lazy `ClassModel`.
- Do not assume that "calling `methods()` once" warmed up the entire model tree. Attributes, constant-pool entries, and instructions may still be unaccessed.
- To modify a class file, **use builders/transforms**, never attempt to mutate caches/models.

### Example of Snapshotting Data for Sharing

```java
record MethodInfo(String name, String descriptor) {}

static java.util.List<MethodInfo> snapshotMethods(
        java.lang.classfile.ClassModel model) {
    return model.methods().stream()
            .map(method -> new MethodInfo(
                    method.methodName().stringValue(),
                    method.methodType().stringValue()))
            .toList();
}
```

`MethodInfo` is a record holding two `String`s, and the list from `toList()` is unmodifiable. Once completed successfully on one thread, this result is far more suitable to share with reporting steps. However, `snapshotMethods` itself **can throw** when accessing names or descriptors from a corrupted class file, so it must stay within exception-handling scope.

## 5. Complete Example: Reading Only Class Info and Method List

Create **`ClassFileInspector.java`**:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ClassFileInspector {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java ClassFileInspector <path-to-class>");
            System.exit(2);
        }

        Path input = Path.of(args[0]);
        try {
            ClassFile api = ClassFile.of();
            ClassModel model = api.parse(input);

            // The reads below MAY trigger lazy parsing errors.
            System.out.println("Class: " + model.thisClass().asInternalName());
            System.out.println("Version: " + model.majorVersion()
                    + "." + model.minorVersion());
            System.out.println("Fields: " + model.fields().size());

            for (MethodModel method : model.methods()) {
                System.out.printf("Method: %s %s%n",
                        method.methodName().stringValue(),
                        method.methodType().stringValue());
            }
        } catch (IOException e) {
            System.err.println("Unable to read file: " + input);
            System.err.println(e.getMessage());
            System.exit(3);
        } catch (IllegalArgumentException e) {
            System.err.println("Invalid or unsupported class file: " + input);
            System.err.println(e.getMessage());
            System.exit(4);
        }
    }
}
```

Compile and run with **JDK 24 or newer** (adjust `--release` to match the JDK used):

```sh
javac --release 24 ClassFileInspector.java
java ClassFileInspector ClassFileInspector.class
```

Expected output includes the name `ClassFileInspector`, the class version, and methods such as `<init>` and `main`. **No preview is required** for `java.lang.classfile` from Java 24 onward.

### What Is Notable in This Code?

- `ClassFile.of().parse(input)` can throw `IOException` on file access and `IllegalArgumentException` when structure or version is unsupported.
- **All reads of `thisClass()`, `fields()`, `methods()`, `methodName()`, and `methodType()` are inside `try`**, because data errors may surface only at these accessors.
- `methodType().stringValue()` returns a **JVM descriptor** (e.g., `([Ljava/lang/String;)V`), not a Java source representation. If a symbolic type is needed, `methodTypeSymbol()` is available; descriptor conversion can also uncover invalid data.
- `majorVersion()` gives the class-file format version; **major 68 corresponds to Java 24**. Do not equate the file version with the JDK vendor release or security support level.

This is a **metadata-listing tool**; it cannot conclude the class file is completely valid: due to lazy parsing, a corrupted `Code` attribute that was not touched may remain undetected.

## 6. Diving Into Bytecode: Understanding Late Failure Points

To inspect method calls in bytecode, traverse `CodeModel` and filter `InvokeInstruction`. Standalone helper snippet (can be added to `ClassFileInspector`):

```java
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;

static void printInvocations(ClassModel model) {
    for (MethodModel method : model.methods()) {
        method.code().ifPresent((CodeModel code) -> {
            for (var element : code) {
                if (element instanceof InvokeInstruction invoke) {
                    System.out.printf("%s -> %s%n",
                            method.methodName().stringValue(),
                            invoke.owner().asInternalName());
                }
            }
        });
    }
}
```

This is a **method snippet with imports to place inside a class**, not a standalone runnable Java file. `code()` returns `Optional<CodeModel>` and is empty for methods without a code body.

For instance, an `InvokeInstruction` might be iterated, yet calling `invoke.owner().asInternalName()` can throw `IllegalArgumentException` if the instruction points to an invalid constant-pool index. Similarly, `ClassEntry.asSymbol()` validates class names/descriptors and uncovers previously unchecked data.

Therefore, **do not catch errors only around `parse(...)` and assume all subsequent accessors are safe**. In tools handling external files, error-handling scope should cover the entire requested analysis pass.

### Traversing Only When Needed

```java
for (MethodModel method : model.methods()) {
    if (method.methodName().equalsString("main")) {
        // Only read code deeply when the target method is found.
        method.code().ifPresent(code -> {
            long invokeCount = code.elementStream()
                    .filter(InvokeInstruction.class::isInstance)
                    .count();
            System.out.println("Direct call count: " + invokeCount);
        });
    }
}
```

`Utf8Entry.equalsString("main")` avoids allocating unnecessary `String` objects for non-matching entries. Understanding the full semantics of every instruction still requires interpreting operands and related constant-pool references.

## 7. Handling Malformed Class Files: Distinguishing 4 Issue Categories

| Category | Common Symptoms | Handling Path |
| --- | --- | --- |
| **I/O** | File missing, permission denied, read/disk failure | `IOException` on `parse(Path)` / `verify(Path)` |
| **Malformed or unsupported format/version** | Bad header, truncated, invalid constant pool index, class version unknown to JDK | `IllegalArgumentException` in `parse(...)` **or subsequent accessors** |
| **Bytecode verification errors** | Inconsistent stack map, operand stack, control flow, or bytecode structure | `ClassFile.verify(...)` may return a list of `VerifyError` |
| **Constraints beyond class-file syntax** | Missing runtime dependencies, class loader/module access, deployment policies | Test actual integration/loader; parse and verify do not guarantee success |

Depending on structure, a problem can surface at multiple steps. Do not enforce a rule like "if `parse` succeeds, `verify` is guaranteed empty," nor claim all format errors appear only in `verify`.

### Late Data Errors Due to Lazy Parsing

A class file may be structurally intact enough for `parse(bytes)` to construct a `ClassModel`. Yet annotations, code attributes, constant pool entries, or symbolic names are only decoded when the program actually requests them.

That leads to two distinct implementation needs:

- **Metadata inspection tools:** can traverse the needed fields and return partial results **if business policy permits**, while flagging failed parts. Do not treat unread sections as verified.
- **Tools validating inputs before transforming, publishing, or loading:** must traverse all parts requiring validation, call `verify`, and test the real consumption pipeline; **reject inputs on serious errors**.

Error-handling rules must never turn into "catch everything and ignore": besides `IllegalArgumentException` from malformed class files, the program itself can have **bugs**. Always log the **file path, reading step, error type, and continue/fail policy**.

## 8. `ClassFile.verify(...)`: Use for Its Intended Purpose, Do Not Overpromise

The official Java 24 API has these overloads:

```java
List<VerifyError> verify(byte[] bytes);
List<VerifyError> verify(ClassModel model);
List<VerifyError> verify(Path path) throws IOException;
```

Use `verify` to collect verification errors detected by the API. An empty list means **no verification errors were detected within the current verification scope**; it does not prove the bytecode is safe against all attacks, free of linkage errors, or compatible with every runtime.

A utility to check a class file before accepting it into a pipeline:

```java
import java.io.IOException;
import java.lang.VerifyError;
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class ClassFileVerifier {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java ClassFileVerifier <class-file>");
            System.exit(2);
        }

        Path path = Path.of(args[0]);
        ClassFile api = ClassFile.of();

        try {
            List<VerifyError> problems = api.verify(path);

            if (!problems.isEmpty()) {
                System.err.println("Found " + problems.size() + " verification error(s):");
                for (VerifyError problem : problems) {
                    System.err.println(" - " + problem.getMessage());
                }
                System.exit(1);
            }

            System.out.println("No verification errors detected.");
        } catch (IOException e) {
            System.err.println("Error reading file: " + path + ": " + e.getMessage());
            System.exit(3);
        } catch (IllegalArgumentException e) {
            System.err.println("Invalid class file or unsupported version: "
                    + path + ": " + e.getMessage());
            System.exit(4);
        }
    }
}
```

**Compile/run (JDK 24+):**

```sh
javac --release 24 ClassFileVerifier.java
java ClassFileVerifier ClassFileVerifier.class
```

`VerifyError` here is **`java.lang.VerifyError`**, a subtype of `LinkageError`; the `verify(...)` method **returns a list** of these objects so tools can report them. Do not confuse that mechanism with the JVM directly **throwing** `VerifyError` when loading a class at runtime.

In practice, `verify` may need to read deeper than a report that merely lists class/method names, so it has a different cost. In CI pipelines with many class files, consider **verifying only high-trust artifacts** or splitting fast scans from full verification.

### Policy for a Batch Containing Corrupted Classes

```text
ClassFile A.class  -- read & verify succeeded --> ACCEPT
ClassFile B.class  -- format/verify error ------> REJECT, report file + cause
ClassFile C.class  -- I/O error ----------------> bounded RETRY or REPORT
```

Deciding whether to continue reading other class files or abort the entire batch depends on the tool's contract; never silently swallow a corrupted file when the product promises to check all artifacts.

## 9. Special Case: Corrupted Attributes

Attributes such as annotations, signatures, source metadata, or debug information are modeled in `java.lang.classfile.attribute`. The Javadoc confirms **attribute contents are decoded on access**. An attribute may reference an invalid constant-pool entry; hence errors may appear when accessing the attribute or its values.

Example using `findAttribute`:

```java
import java.lang.classfile.AttributedElement;
import java.lang.classfile.Attributes;
import java.lang.classfile.attribute.RuntimeVisibleAnnotationsAttribute;

static void printAnnotations(AttributedElement element) {
    element.findAttribute(Attributes.runtimeVisibleAnnotations())
            .map(RuntimeVisibleAnnotationsAttribute::annotations)
            .ifPresent(annotations -> {
                for (var annotation : annotations) {
                    System.out.println(annotation.className().stringValue());
                }
            });
}
```

This is a snippet to place inside a class, not a standalone runnable file. The error detection point may be right at `findAttribute`, `annotations()`, or `annotation.className().stringValue()`.

**The right policy depends on each attribute kind.** Per JVMS, there are malformed annotation attributes that the JVM is required to **silently ignore**. In tools checking JVM compatibility, you can catch `IllegalArgumentException` at the **scope of that attribute** and flag/skip as specified. This **does not mean ignoring all errors** in `Code`, the constant pool, or metadata required for execution.

A cautious approach:

```java
try {
    printAnnotations(method);
} catch (IllegalArgumentException invalidAnnotation) {
    // Only ignore if the attribute kind and JVMS policy allow it.
    System.err.println("Invalid annotation metadata: "
            + invalidAnnotation.getMessage());
}
```

In security analyzers, also record the **confidence level of the report**. Reporting "class has 0 annotations" is not the same as "class has corrupted annotations that the tool could not read." If performing a JVMS-permitted skip, the report must explicitly state which metadata was skipped.

## 10. Immutable Models and Non-Destructive Transformation

To modify bytes, create a new class file via builders/transforms. Illustrative example dropping methods named `debug`, following the official pattern in the Javadoc:

```java
import java.lang.classfile.ClassElement;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;

// byte[] bytes already read from a trusted source.
ClassFile api = ClassFile.of();
ClassModel source = api.parse(bytes);

byte[] transformed = api.build(source.thisClass().asSymbol(), builder -> {
    for (ClassElement element : source) {
        if (!(element instanceof MethodModel method
                && method.methodName().equalsString("debug"))) {
            builder.with(element);
        }
    }
});
```

This pattern keeps unfiltered elements and generates **a new `byte[]`**; `source` is not modified in place. However, this is **not** an unconditional recipe for every production class file:

- Changing methods can affect **linkability** of code calling that method; other references must be checked.
- When building a new class, you must consider **class version, attributes, constant pool, stack maps, and consistency** after transformation.
- **Builders do not automatically validate all semantic inconsistencies** when receiving elements; `IllegalArgumentException` can occur at build time on serious contradictions.
- Run `verify(transformed)` and retest on the target JDK. For changes affecting public APIs, also test dependent applications.

This example explains **read-side immutability and producing new output**. For real projects, `ClassFile.transformClass(source, transform)` and dedicated `ClassTransform` implementations usually express modification logic more clearly.

## 11. Lazy Parsing Cost: Choosing the Right Analysis Level

| Tool Goal | Data Needed | Performance / Accuracy Considerations |
|---|---|---|
| List classes in a JAR | Header, class name, version | Usually no need to traverse every `CodeModel`; errors surface mostly in read sections |
| Public API report | Access flags, field/method names/descriptors, some attributes | Selective reads; validate descriptors when accuracy is required |
| Detect calls to sensitive packages | Traverse `CodeModel`, `InvokeInstruction`, constant pool | More expensive; must handle invalid operands and references |
| Annotation statistics | Runtime-visible/invisible annotations per policy | Decode corresponding attributes; do not skip silently if full report is required |
| Block potentially corrupted class files | Inspect required structures and `verify` | Do not rely solely on `parse` succeeding |
| Instrumentation / transformation | Elements, builders, transforms, verify, and runtime tests | Pay special attention to stack maps, class version, and compatibility info |

Some tips:

- **Filter before deep decoding:** check `method.flags().flagsMask()` then `methodName().equalsString("work")` before reading `methodTypeSymbol()` or `code()`, if searching for a specific method.
- **Do not parse all code when only metadata is needed:** let lazy parsing save time and CPU properly.
- **Bound resources for untrusted input:** class-file/JAR size, total entry count, execution time, heap usage, and tool thread count; lazy parsing does not replace these quotas.
- **Read each class file independently for parallelism:** avoid sharing the same lazy `ClassModel` across workers.
- **Measure on real data:** a class file with a huge constant pool/annotations can be expensive at a different accessor than a simple class file; do not promise a fixed speedup.

## 12. What Error Cases Should Testing Cover?

| Case | How to Create Test Input | Expected Result |
|---|---|---|
| Valid — metadata | Class freshly compiled by `javac` | Reads name, version, fields/methods accurately |
| Valid — deep code | Class with many methods/calls | Traversing `CodeModel` and instructions throws no error |
| Missing file | Invalid path | Reports `IOException`, preserving clear path info |
| Bad magic/header | Non-class-file bytes | Reports invalid input; does not proceed as valid class |
| Truncated class | Truncate bytes of a class copy | Reports error early or late depending on structure; no unhandled crash |
| Unsupported version | Class file built by a newer JDK than the analyzer supports | Do not misclassify as corrupted content; report unsupported version and recommend newer JDK |
| Invalid constant pool | Fixture deliberately containing invalid index or tag | Error may happen in `parse` or accessor; must be recorded |
| Invalid instruction | Fixture with invalid opcode/operand reference | Deep traversal or `verify` detects error within API scope |
| Corrupted attribute | Annotation/signature fixture with malformed payload | Apply JVMS rule for that attribute; report skipped metadata if any |
| Cross-thread sharing | Lazy access from multiple threads | Design must avoid relying on thread-safety not guaranteed by the API |
| Post-transform | Verify, compare metadata, and run application tests | New bytes are valid and dependent behaviors remain unbroken |

Do not create faulty data by editing live deployed classes. Use **dedicated test fixtures**, and never place corrupted data on the production classpath. If an error occurs at runtime, capture the **location and provenance of the artifact** for investigation.

## 13. Feature Status and Upgrade Plan

| Capability | Java 24 | Java 25/26+ | Notes |
| --- | --- | --- | --- |
| `ClassFile.of().parse(...)` and `ClassModel` | **Final (JEP 484)** | Remains official API | No preview needed |
| Lazy parsing | Clearly described in package Javadoc | Java 25/26 Javadoc continues to describe | Errors can occur at accessors |
| Immutable element model | Design principle | Continues to apply | Not thread-safe by default |
| `ClassFile.verify(...)` | API returns verification errors | Continues to exist | Does not replace runtime, linkage/security tests |
| ClassFile transform/build | Official API | Continues to exist | Test output against target class version/JDK |
| JDK 24 runtime for new production | Past regular update cycle | Should migrate to a maintained JDK | Prefer patched LTS releases |

**When upgrading from JDK 24**, a safe path is: use the finalized API instead of old preview examples → select a patched JDK → recompile the tool for the target JDK → run valid and malformed fixture suites → verify transformed classes → run classloading/integration tests in the target environment.

If a tool reads a **class file newer** than its JDK, the class may be rejected for an **unsupported version**; this differs from a corrupted class file. `ClassFile.latestMajorVersion()` checks the maximum major version supported by the running runtime's API. JDK 24 uses **major 68**; bytecode analysis systems must upgrade their JDK/toolchain to understand newer formats when inputs advance in version.

## 14. Adoption Checklist

- [ ] Confirmed **Class-File API is a final feature since Java 24**, without unnecessarily enabling preview.
- [ ] Every element read from a class file is treated as an **immutable model**; all changes go through builders/transforms.
- [ ] Understood **lazy parsing**: read only what is needed, but any accessor can uncover invalid data.
- [ ] Do not assume a lazy `ClassModel` is **safe for multi-threaded sharing**.
- [ ] Handle `IOException` when reading Paths and `IllegalArgumentException` around **the entire traversal process**.
- [ ] Distinguish **unsupported version** files from genuinely **malformed** files.
- [ ] Define clearly when deep reading/verification is required and when partial reporting is allowed.
- [ ] Skip malformed attributes only when **JVMS and business requirements permit**, recording this in reports.
- [ ] For transformed classes, run `verify` alongside linkage/runtime tests on the target JDK.
- [ ] Run the tool on a maintained JDK and enforce resource limits on untrusted inputs.

## Official References

- [JEP 484 — Class-File API](https://openjdk.org/jeps/484) — final API in Java 24, model/builder/transform approach.
- [Java SE 24 — Class-File API package](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — lazy parsing, immutable model, thread-safety warning, and traversal examples.
- [Java SE 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — `parse(Path)`, `parse(byte[])`, `verify`, `build`, `transformClass`, versions.
- [Java SE 24 — `ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html) — `thisClass`, `fields`, `methods`, `majorVersion`/`minorVersion`.
- [Java SE 24 — `MethodModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodModel.html) — `methodName`, `methodType`, `code`.
- [Java SE 24 — Class-File Attributes](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html) — lazy attributes, `IllegalArgumentException`, certain invalid annotations must be ignored per JVMS.
- [Java SE 24 — Constant Pool](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html) — lazy decoding, `equalsString`, and descriptor validation.
- [Java SE 24 — Bytecode Instructions](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/package-summary.html) — lazy instruction inflation, errors when reading operands.
- [Java SE 25 — `ClassFile` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html) — confirms the API remains standard and late-access error semantics.
- [Java SE 26 — Class-File API package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html) — checks lazy and immutability rules on newer JDKs.
- [JVMS §4 — The Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html) — binary structure and class-file rules.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — selecting a supported JDK line for deployment.
