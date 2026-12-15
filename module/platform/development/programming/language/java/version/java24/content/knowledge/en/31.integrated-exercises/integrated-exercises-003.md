# Practice: Building a Tool to Read, Generate, and Transform Class Files with the Standard Class-File API

## 1. Context, Objectives, and JDK Versions

The **Java Class-File API** in package `java.lang.classfile` enables Java programs to **parse, generate, transform, and verify `.class` files** without manually decoding individual bytes according to the JVM Class File Format. Starting in **Java 24, JEP 484**, this API is **standardized** in module `java.base`.

This lesson belongs to the **Java 24 Integrated Practice** chapter of module `JAVA_VERSION_JAVA24`. You will build a small command-line tool named `ClassTool`, combining **working with bytes and `Path`, immutable class models, builders, transforms, bytecode verification, and test workflows**. The goal is to learn an API that remains valid **on newer JDKs**, without relying on older preview interfaces.

After completing this lesson, you will be able to:

1. Parse a `.class` file with `ClassFile.of().parse(...)` and report **internal class name, class-file major/minor version, fields, methods, and descriptors**.
2. Generate a standalone `.class` file using `ClassFile.of().build(...)`, `ClassDesc`, `MethodTypeDesc`, and `ClassBuilder.withMethodBody(...)`.
3. Use **`ClassTransform.dropping(...)`** to remove an eligible method from a class **without** manually adjusting constant pool indexes.
4. Check output with `ClassFile.verify(...)` and run the generated class with `java`/`javap`.
5. Ensure the generated class has **major version 68 (Java 24)** even when running the tool on a newer JDK.
6. Detect dangerous transforms (such as removing a method that is still called), prevent accidental overwrites, and distinguish **verifying class structure** from **testing runtime behavior**.
7. Design positive/negative test cases and concrete acceptance criteria for a bytecode-editing tool.

### 1.1. API Status: Formerly Preview, **Standard Starting in Java 24**

| JDK | Class-File API Status | Recommended Usage Today |
| --- | --- | --- |
| **Java 22 — JEP 457** | First preview | Relevant only for API history research |
| **Java 23 — JEP 466** | Second preview | **Do not** use old preview examples as production templates |
| **Java 24 — JEP 484** | **Standard API (finalized)** | Use `java.lang.classfile` directly, **no `--enable-preview` needed** |
| **Java 25–27** | Standard API continues to be provided | Follow target JDK contract; explicitly set class-file version when generating bytecode for JDK 24 |

The Class-File API is **not ASM** and requires no extra project dependencies for the examples below. `java.lang.classfile` lives in **`java.base`**, with subpackages `attribute`, `constantpool`, and `instruction`. Other libraries may still suit specific needs, but this lesson intentionally uses the **standard JDK API**.

**Module scope connection:** Java 24 also includes Stream Gatherers, AOT, virtual thread improvements, and new cryptographic capabilities. `ClassTool` focuses specifically on **class-file structure**; it does not measure virtual thread performance, enable AOT, or turn a program into "post-quantum cryptography." Each capability requires its own API and verification.

## 2. Background Required Before Editing `.class` Files

### 2.1. `.java` vs. `.class`

```text
         Java source
          Greeter.java
               |
          javac (compiler)
               |
               v
          Greeter.class
     +-----------------------+
     | magic: 0xCAFEBABE     |
     | version: major/minor  |
     | constant pool         |
     | access flags          |
     | this/super/interfaces |
     | fields                |
     | methods + Code        |
     | attributes            |
     +-----------------------+
               |
        JVM class loading
       linking / verifying
               |
               v
          Java bytecode
            executes
```

A `.class` file uses the **JVM binary format** (JVMS, Chapter 4). It holds a **constant pool** with entries pointing to class names, fields, methods, literals, and descriptors; **methods** contain attributes such as `Code`; many structures are inflated lazily **only when needed**.

The **Class-File API** represents elements using **immutable models** (`ClassModel`, `MethodModel`, `CodeModel`, `ClassElement`, etc.) and builds new classes through a **builder/transform pipeline**. This avoids manually maintaining `constant_pool_index`, branch offsets, stack maps, method byte lengths, and other low-level details.

### 2.2. Class-File Version Is Distinct from Tool Version

| Java | Major class-file version | Example |
| --- | ---: | --- |
| Java 21 | 65 | `javac --release 21` |
| Java 22 | 66 | From `javac --release 22` |
| Java 23 | 67 | From `javac --release 23` |
| **Java 24** | **68** | Target of this exercise |
| Java 25 | 69 | Default of JDK 25 compiler without `--release` |
| Java 26 | 70 | When producing bytecode with that JDK release |
| Java 27 | 71 | When producing bytecode with that JDK release |

In the `Class-File API`, **`ClassFile.JAVA_24_VERSION`** equals **68**, and `ClassBuilder.withVersion(major, minor)` sets the version of the **newly generated** class. In our example, setting **`withVersion(ClassFile.JAVA_24_VERSION, 0)`** creates a regular non-preview Java 24 class.

**Do not confuse:** `minor = 65535` marks a **class file using preview features** for a given major version; it is unnecessary for the standard Class-File API. Taking a version **69** (Java 25) class and merely changing its header to **68** does **not** guarantee JVM 24 can run it: version-specific constants, instructions, APIs, and verification rules may differ. Our example generates valid bytecode from scratch rather than "relabeling" arbitrary binaries.

### 2.3. Common Model Types

| Type | Role |
| --- | --- |
| `ClassFile` | Context and APIs `parse`, `build`, `transformClass`, `verify` |
| `ClassModel` | Immutable model of a parsed `.class` |
| `ClassBuilder` | Class generation: flags, supertype, methods, attributes |
| `MethodModel` | Method name, descriptor, flags, optional `CodeModel` |
| `CodeBuilder` | Emits bytecode instructions in order |
| `ClassTransform` | Chooses to **keep, replace, or drop** class elements |
| `ClassDesc` | Symbolic descriptor of a type name, e.g., `java.lang.String` |
| `MethodTypeDesc` | Symbolic descriptor of a method signature |
| `ClassFile.verify(byte[])` | Returns list of `VerifyError`s detected by the API's verifier |

Specifically, **`ClassModel.thisClass().asInternalName()`** returns an internal name with **`/`** separators, such as `lab/GeneratedDemo`; `ClassDesc.of("lab.GeneratedDemo")` accepts a **binary name** with **`.`** separators. Mixing up these two representations is a common error when manipulating bytecode.

## 3. Project Specification: `ClassTool`

You will build **one CLI program** with **four commands**:

| Command | Input | Output | Primary check |
| --- | --- | --- | --- |
| `generate <output.class>` | New output file path | Generates `lab.GeneratedDemo` with `main` and `debugFlag` | Version 68, valid methods/code |
| `inspect <input.class>` | Existing file path | Prints metadata/method names/descriptors | Class file parses cleanly |
| `strip-debug <input.class> <output.class>` | Generated file and new output path | Drops `debugFlag()I`, keeps `main` | Input matches demo class; debug method gone |
| `verify <input.class>` | Existing file path | Prints `VERIFY_OK` or errors | `ClassFile.verify` returns no errors |

### 3.1. Expected Directory Layout

```text
ClassTool.java
out/
  original/
    lab/
      GeneratedDemo.class      # has <init>, main, debugFlag
  clean/
    lab/
      GeneratedDemo.class      # has <init>, main; NO debugFlag
```

This is the **layout after the learner runs the practice commands**, not pre-created files. **The tool never overwrites files silently**: the new output path must not already exist. Both the original and transformed classes share the **same binary class name** (`lab.GeneratedDemo`), so they are placed in **separate classpath roots** to prevent ambiguity over which version the JVM loads.

### 3.2. Contract of the Generated Class

`lab.GeneratedDemo` has:

1. Public constructor `<init>()V` calling `Object`'s constructor.
2. `public static void main(String[] args)` printing a message.
3. `public static int debugFlag()` returning `7` for practicing method removal.

**`main` does not call `debugFlag`**, so in this **sample**, dropping `debugFlag` does not alter `main`'s runtime output. Do not turn "drop method by name" into a general-purpose obfuscator: deleting a method actually invoked elsewhere can cause `NoSuchMethodError`, `NoSuchMethodException` (via reflection), framework failures, or broken binary contracts.

## 4. Complete Source Code: `ClassTool.java`

Create **`ClassTool.java`** in a dedicated test directory with **JDK 24+**. The program uses only the JDK—no Gradle, Maven, or ASM required.

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;

public final class ClassTool {
    private static final ClassFile CF = ClassFile.of();
    private static final String INTERNAL_NAME = "lab/GeneratedDemo";

    private static final ClassDesc OBJECT = ClassDesc.of("java.lang.Object");
    private static final ClassDesc SYSTEM = ClassDesc.of("java.lang.System");
    private static final ClassDesc PRINT_STREAM =
        ClassDesc.of("java.io.PrintStream");

    private static final MethodTypeDesc VOID_METHOD =
        MethodTypeDesc.ofDescriptor("()V");
    private static final MethodTypeDesc MAIN_METHOD =
        MethodTypeDesc.ofDescriptor("([Ljava/lang/String;)V");

    private ClassTool() {}

    // 1) GENERATE: create a Java 24 (major 68), minor 0 class file.
    static byte[] generateBytes() {
        return CF.build(ClassDesc.of("lab.GeneratedDemo"), clb ->
            clb.withVersion(ClassFile.JAVA_24_VERSION, 0)
               .withFlags(ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER)
               .withMethodBody(
                   "<init>", VOID_METHOD, ClassFile.ACC_PUBLIC,
                   code -> code.aload(0)
                       .invokespecial(OBJECT, "<init>", VOID_METHOD)
                       .return_()
               )
               .withMethodBody(
                   "main", MAIN_METHOD,
                   ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                   code -> code.getstatic(
                               SYSTEM, "out", PRINT_STREAM
                           )
                       .ldc("Hello from Java 24 Class-File API")
                       .invokevirtual(
                           PRINT_STREAM, "println",
                           MethodTypeDesc.ofDescriptor(
                               "(Ljava/lang/String;)V"
                           )
                       )
                       .return_()
               )
               .withMethodBody(
                   "debugFlag", MethodTypeDesc.ofDescriptor("()I"),
                   ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                   code -> code.bipush(7).ireturn()
               )
        );
    }

    // 2) READ: parse and list file metadata.
    static void inspectBytes(byte[] bytes) {
        ClassModel model = CF.parse(bytes);
        System.out.println("class=" + model.thisClass().asInternalName());
        System.out.println("version=" + model.majorVersion()
            + "." + model.minorVersion());
        System.out.println("fields=" + model.fields().size());
        System.out.println("methods=" + model.methods().size());

        for (MethodModel method : model.methods()) {
            System.out.println("  " + method.methodName().stringValue()
                + method.methodType().stringValue()
                + " code=" + method.code().isPresent());
        }
    }

    // 3) VERIFY: reject outputs with detected bytecode errors.
    static void verifyBytes(byte[] bytes) {
        List<VerifyError> errors = CF.verify(bytes);
        if (!errors.isEmpty()) {
            for (VerifyError error : errors) {
                System.err.println("VERIFY_ERROR " + error);
            }
            throw new IllegalArgumentException(
                "Class verification failed: " + errors.size() + " error(s)"
            );
        }
        System.out.println("VERIFY_OK");
    }

    // 4) TRANSFORM: allow removing debugFlag only from the known demo class.
    static byte[] stripDebug(byte[] bytes) {
        ClassModel original = CF.parse(bytes);
        if (!INTERNAL_NAME.equals(original.thisClass().asInternalName())) {
            throw new IllegalArgumentException(
                "Only lab/GeneratedDemo is supported by this exercise"
            );
        }

        long count = original.methods().stream()
            .filter(method -> method.methodName().equalsString("debugFlag")
                && method.methodType().equalsString("()I"))
            .count();
        if (count != 1) {
            throw new IllegalArgumentException(
                "Expected exactly one debugFlag()I method, found " + count
            );
        }

        ClassTransform removeDebug = ClassTransform.dropping(
            element -> element instanceof MethodModel method
                && method.methodName().equalsString("debugFlag")
                && method.methodType().equalsString("()I")
        );
        byte[] changed = CF.transformClass(original, removeDebug);

        ClassModel output = CF.parse(changed);
        if (output.majorVersion() != original.majorVersion()
                || output.minorVersion() != original.minorVersion()) {
            throw new IllegalStateException("Class version changed");
        }
        if (output.methods().stream().anyMatch(
                method -> method.methodName().equalsString("debugFlag")
                    && method.methodType().equalsString("()I"))) {
            throw new IllegalStateException("debugFlag was not removed");
        }
        return changed;
    }

    // Create new output only; never silently overwrite existing learner files.
    private static void writeNew(Path output, byte[] bytes)
            throws IOException {
        Path parent = output.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.write(output, bytes, StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE);
        System.out.println("WROTE " + output.toAbsolutePath());
    }

    private static void requireArgs(String[] args, int count) {
        if (args.length != count) {
            throw new IllegalArgumentException(
                "Usage: java ClassTool "
                    + "generate <output.class> | inspect <input.class> | "
                    + "strip-debug <input.class> <output.class> | "
                    + "verify <input.class>"
            );
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length == 0) {
            requireArgs(args, 2); // Triggers usage message.
        }

        switch (args[0]) {
            case "generate" -> {
                requireArgs(args, 2);
                byte[] bytes = generateBytes();
                verifyBytes(bytes);
                writeNew(Path.of(args[1]), bytes);
            }
            case "inspect" -> {
                requireArgs(args, 2);
                inspectBytes(Files.readAllBytes(Path.of(args[1])));
            }
            case "strip-debug" -> {
                requireArgs(args, 3);
                byte[] changed = stripDebug(
                    Files.readAllBytes(Path.of(args[1]))
                );
                verifyBytes(changed);
                writeNew(Path.of(args[2]), changed);
            }
            case "verify" -> {
                requireArgs(args, 2);
                verifyBytes(Files.readAllBytes(Path.of(args[1])));
            }
            default -> throw new IllegalArgumentException(
                "Unknown command: " + args[0]
            );
        }
    }
}
```

### 4.1. Why Is This Code Compatible Starting from Java 24?

- `ClassFile.of()`, `ClassModel`, `ClassTransform.dropping`, `ClassBuilder.withVersion`, and `withMethodBody` are all in the **standard JDK 24 API**.
- `ClassDesc` / `MethodTypeDesc` are officially supported **nominal descriptors**, rather than manually wiring raw constant-pool indexes.
- `JAVA_24_VERSION` equals **68** and `minor = 0` ensures the resulting class carries no "preview class file marker".
- The emitted instructions use only `aload`, `invokespecial`, `getstatic`, `ldc`, `invokevirtual`, `bipush`, `ireturn`, and `return_` — standard bytecode requiring no newer Java APIs/runtime.
- `Files.write(..., CREATE_NEW, WRITE)` protects output against **accidental overwrites**; learners wishing to rerun must pick a new path or delete the demo file explicitly after verifying.

**Do not run `strip-debug` against a real JAR/library without analyzing call graphs, reflection, frameworks, attributes, nested classes, and binary compatibility.** The tool intentionally restricts itself to the demo class generated by this lesson. In production code, retain originals, test after transforms, and bound inputs carefully.

## 5. Practicing the Four Commands on JDK 24 and Later

### 5.1. Preparing the Environment

Choose a **dedicated working directory**, such as `class-file-lab/`, and place `ClassTool.java` inside it. Verify:

```bash
java --version
javac --version
javap -help
```

**Requirement:** compiler and runtime from **JDK 24 or later**. Do not use `javac` from JDK 21/22/23 to compile `ClassTool` against the **standardized** Java 24 API.

With **JDK 24**:

```bash
javac ClassTool.java
```

With **JDK 25/26/27**, if you still want `ClassTool` itself to run on a **Java 24 runtime**, compile with:

```bash
javac --release 24 ClassTool.java
```

`--release 24` makes **`ClassTool.class` itself** use Java 24 APIs and class-file target. Meanwhile, **`withVersion(ClassFile.JAVA_24_VERSION, 0)`** makes the `lab.GeneratedDemo` class **generated by the tool** use class-file version 68. **These are two distinct things**, and both matter when building a tool on a newer JDK for deployment on JDK 24.

No `--enable-preview` is needed for the Class-File API on Java 24+. If another project uses preview language features, that is a separate choice and does not automatically make ordinary Java 24 bytecode a preview class.

### 5.2. Step 1 — Generate the Class File

```bash
java ClassTool generate out/original/lab/GeneratedDemo.class
```

Output looks like:

```text
VERIFY_OK
WROTE .../out/original/lab/GeneratedDemo.class
```

The tool creates `out/original/lab` if missing, then writes bytes. Because it uses **`CREATE_NEW`**, running the command again when the file already exists throws **`FileAlreadyExistsException`**. That is intentional to protect the original file.

**Do not choose arbitrary output names** like `some/library.jar`: the tool emits **a single class file**, not a ZIP/JAR. The `.class` extension helps readers identify the format, though Java does not validate file formats by extension alone.

### 5.3. Step 2 — Parse and Display Structure

```bash
java ClassTool inspect out/original/lab/GeneratedDemo.class
```

Expected output:

```text
class=lab/GeneratedDemo
version=68.0
fields=0
methods=3
  <init>()V code=true
  main([Ljava/lang/String;)V code=true
  debugFlag()I code=true
```

Reading each line:

- `class=lab/GeneratedDemo`: **internal name** of the Java class, using `/`.
- `68.0`: major **68 = Java 24**, minor **0 = no preview marker**.
- `fields=0`: the demo declares no fields of its own. `System.out` referenced by `main` is a **field of `java.lang.System`**, not of `lab.GeneratedDemo`.
- `methods=3`: includes **constructor** `<init>`. Constructors appear in `methods` in the class-file format, not as fields.
- `main([Ljava/lang/String;)V`: `[Ljava/lang/String;` is the descriptor for **`String[]`**, `V` is **void**.
- `debugFlag()I`: `I` is return type **`int`**; the method has a body since `code=true`.

Cross-checking independently with classic JDK tools remains valuable:

```bash
javap -classpath out/original -p lab.GeneratedDemo
javap -classpath out/original -c lab.GeneratedDemo
```

`javap -p` shows members of all access levels; `-c` prints bytecode instructions; `javap -v` inspects the **constant pool, flags, major/minor versions, and attributes** when needed.

### 5.4. Step 3 — Run the Generated Class Without `.java` Source

```bash
java -cp out/original lab.GeneratedDemo
```

Output:

```text
Hello from Java 24 Class-File API
```

Notes:

- **`-cp out/original`** is the **classpath root**, not `out/original/lab`.
- The launch binary name is **`lab.GeneratedDemo`**, not `lab/GeneratedDemo` and not a `.class` file path.
- The JVM **does not need `GeneratedDemo.java`**: the bytes already contain the full class and methods.
- Running successfully on a compatible JVM does not mean bytecode from arbitrary inputs is safe. This example runs a **class we explicitly generated ourselves**.

### 5.5. Step 4 — Transform the Class File

```bash
java ClassTool strip-debug \
    out/original/lab/GeneratedDemo.class \
    out/clean/lab/GeneratedDemo.class
```

**PowerShell note:** multi-line commands with `\` are **Bash** syntax, **not** PowerShell line continuation. On Windows, put it on **one line**:

```powershell
java ClassTool strip-debug out/original/lab/GeneratedDemo.class out/clean/lab/GeneratedDemo.class
```

Output:

```text
VERIFY_OK
WROTE .../out/clean/lab/GeneratedDemo.class
```

Compare:

```bash
java ClassTool inspect out/clean/lab/GeneratedDemo.class
javap -classpath out/clean -p lab.GeneratedDemo
```

Output of `inspect`:

```text
class=lab/GeneratedDemo
version=68.0
fields=0
methods=2
  <init>()V code=true
  main([Ljava/lang/String;)V code=true
```

Method count drops from **3 to 2**. `main` and the constructor are preserved. **`debugFlag()I` is gone**; that is a **change in the binary API surface**, even though our sample never calls it.

### 5.6. Step 5 — Verify and Run the Transformed Version

```bash
java ClassTool verify out/original/lab/GeneratedDemo.class
java ClassTool verify out/clean/lab/GeneratedDemo.class

java -cp out/clean lab.GeneratedDemo
```

Expected output:

```text
VERIFY_OK
VERIFY_OK
Hello from Java 24 Class-File API
```

**Do not skip running the transformed class.** `ClassFile.verify(...)` catches many class-file errors, but it cannot guarantee all dependencies exist, all branches execute properly, reflection calls remain valid, or the application is fully compatible.

### 5.7. Complete Command Sequence in Order

```bash
# In a new practice directory, with JDK 24+:
javac ClassTool.java
java ClassTool generate out/original/lab/GeneratedDemo.class
java ClassTool inspect out/original/lab/GeneratedDemo.class
java ClassTool verify out/original/lab/GeneratedDemo.class
java -cp out/original lab.GeneratedDemo

java ClassTool strip-debug \
    out/original/lab/GeneratedDemo.class \
    out/clean/lab/GeneratedDemo.class
java ClassTool inspect out/clean/lab/GeneratedDemo.class
java ClassTool verify out/clean/lab/GeneratedDemo.class
java -cp out/clean lab.GeneratedDemo

# Observe member differences:
javap -classpath out/original -p lab.GeneratedDemo
javap -classpath out/clean -p lab.GeneratedDemo
```

If using **Windows PowerShell**, run the `strip-debug` command on a single line as in Section 5.5; the remaining commands are identical. If an output file already exists, **do not delete directories indiscriminately**: check the exact file created by the exercise, then either pick a new output name or delete the specific demo file intentionally.

## 6. Design Analysis: Why Parse → Model → Transform → Build?

### 6.1. An API Built on Immutable Models

```text
    input .class bytes
           |
           v
    ClassFile.of().parse(bytes)
           |
           v
       ClassModel
    (immutable view, lazy)
           |
           +---- inspect ----------------------------------+
           |                                               |
           +---- ClassTransform.dropping(...)               |
                        |                                   |
                        v                                   |
               ClassFile.transformClass                      |
                        |                                   |
                        v                                   |
                 new byte[]                                  |
                        |                                   |
                        v                                   |
                ClassFile.verify(...)                        |
                        |                                   |
                        v                                   |
                 write new .class <-------------------------+
```

`ClassModel` is an **immutable view** of a class file; `ClassTransform` does not "mutate bytes in place" but drives the builder of a **new class file**. This design keeps transforms cleanly separated:

- **Input**: parsed model, still inspectable after transformation.
- **Predicate**: which elements to keep or drop.
- **Output**: fresh bytes emitted by the builder, ready to verify and write separately.

### 6.2. How Does `ClassTransform.dropping` Work?

Key excerpt:

```java
ClassTransform removeDebug = ClassTransform.dropping(
    element -> element instanceof MethodModel method
        && method.methodName().equalsString("debugFlag")
        && method.methodType().equalsString("()I")
);

byte[] changed = ClassFile.of().transformClass(
    ClassFile.of().parse(originalBytes), removeDebug
);
```

In this **illustrative excerpt**, `originalBytes` is a `byte[]` containing an existing valid class. `ClassTransform.dropping(predicate)` simply **omits class elements** for which `predicate` returns `true`; all other elements are **forwarded** to the builder.

**Why check both method name and descriptor?** Java supports **method overloading**. Matching `debugFlag` by name while ignoring the signature could delete multiple different overloads. Class files can also contain synthetic methods, bridge methods, or generic erasures; checking descriptor and flags prevents accidental API edits.

**Why call `equalsString(...)`?** Names in the constant pool are typically `Utf8Entry` instances. This method compares directly against a literal without always allocating a `String`, leveraging lazy inflation when scanning many class files.

### 6.3. Dropping an Element Means Not Calling `builder.with(element)`

To see `ClassTransform` as a "flat map" over class elements, you can write the same logic as a lambda:

```java
ClassTransform removeDebug = (builder, element) -> {
    if (element instanceof MethodModel method
            && method.methodName().equalsString("debugFlag")
            && method.methodType().equalsString("()I")) {
        // Do not forward method to builder: method is dropped.
        return;
    }
    builder.with(element); // Keep every other class element.
};
```

**Never forget `builder.with(element)`** for elements you intend to retain. If a lambda accidentally omits forwarding methods, fields, or attributes, the output can lose essential parts. `ClassTransform.dropping` is the **shorter, lower-risk** choice for this exercise.

### 6.4. Constant Pool and Metadata After Transformation

In the class-file model, method references, string literals, owner types, and descriptors reside in the **constant pool**. The builder may reuse or rewrite entries per `ConstantPoolSharingOption`. Consequently:

- **Do not** compare `original` and `clean` byte-for-byte claiming "only a few bytes were deleted"; layout, indexes, and the constant pool can change.
- **Do not** expect the transformed file to always shrink by the exact byte size of the removed method; some entries may remain under constant pool sharing policies.
- Validate **class model semantics**, method lists, attributes, bytecode verification, and runtime behavior.
- If you need fine-grained control over constant pools or custom attributes, read the `java.lang.classfile.constantpool` and `java.lang.classfile.attribute` Javadocs; avoid patching raw binaries with `ByteBuffer.putInt` at guessed offsets.

### 6.5. Generating Code and Managing Stack Maps

In `generateBytes`, the builder writes instructions via a fluent DSL:

```java
code.getstatic(SYSTEM, "out", PRINT_STREAM)
    .ldc("Hello from Java 24 Class-File API")
    .invokevirtual(PRINT_STREAM, "println",
        MethodTypeDesc.ofDescriptor("(Ljava/lang/String;)V"))
    .return_();
```

Logical bytecode:

```text
getstatic  java/lang/System.out : Ljava/io/PrintStream;
ldc        "Hello from Java 24 Class-File API"
invokevirtual java/io/PrintStream.println(Ljava/lang/String;)V
return
```

Before `invokevirtual`, the operand stack holds a `PrintStream` reference and a `String` matching the descriptor. After `println` returns `void`, the stack is empty again before `return`. The constructor `<init>` pushes `this` and calls `Object.<init>()V`; `debugFlag` uses `bipush(7)` followed by `ireturn`.

For complex classes with branches, exception handlers, stack maps, or local variables, **you cannot inject arbitrary bytecode** and ignore verification. The Class-File API provides builders and calculation helpers, yet the author must still **understand operand stack types, control flow, and JVM verification rules**.

## 7. Automated In-Memory Testing Without File I/O

Before wiring a tool into a pipeline processing many `.class` files, write a **known-answer regression test** verifying outputs via both `ClassFile` and **JVM class loading**.

Create `ClassToolSelfTest.java` **next to `ClassTool.java`** in your practice directory:

```java
import java.lang.classfile.ClassFile;

public final class ClassToolSelfTest {
    static class BytesLoader extends ClassLoader {
        Class<?> define(byte[] bytes) {
            return defineClass(null, bytes, 0, bytes.length);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of();
        byte[] before = ClassTool.generateBytes();
        check(cf.verify(before).isEmpty(), "generated bytecode invalid");

        var input = cf.parse(before);
        check(input.majorVersion() == 68, "not a Java 24 class");
        check(input.minorVersion() == 0, "unexpected preview marker");
        check(input.methods().size() == 3, "expected 3 methods");

        Class<?> original = new BytesLoader().define(before);
        check(((Integer) original.getMethod("debugFlag")
            .invoke(null)) == 7, "wrong debug method value");
        original.getMethod("main", String[].class)
            .invoke(null, (Object) new String[0]);

        byte[] after = ClassTool.stripDebug(before);
        check(cf.verify(after).isEmpty(), "transformed bytecode invalid");
        var output = cf.parse(after);
        check(output.majorVersion() == 68, "major version changed");
        check(output.methods().size() == 2, "method count changed badly");
        check(output.methods().stream().noneMatch(
            m -> m.methodName().equalsString("debugFlag")),
            "debug method still present");

        // Use a separate classloader because the binary name is identical but bytes differ.
        Class<?> cleaned = new BytesLoader().define(after);
        try {
            cleaned.getMethod("debugFlag");
            throw new AssertionError("debugFlag was not removed");
        } catch (NoSuchMethodException expected) {
            // Expected: method is gone in the transformed class.
        }
        cleaned.getMethod("main", String[].class)
            .invoke(null, (Object) new String[0]);

        try {
            ClassTool.stripDebug(after);
            throw new AssertionError("second stripping should fail");
        } catch (IllegalArgumentException expected) {
            // Expected: tool does not succeed silently when debugFlag()I is absent.
        }

        System.out.println("ALL_CLASS_TOOL_TESTS_PASSED");
    }
}
```

Run:

```bash
javac ClassTool.java ClassToolSelfTest.java
java ClassToolSelfTest
```

Output:

```text
Hello from Java 24 Class-File API
Hello from Java 24 Class-File API
ALL_CLASS_TOOL_TESTS_PASSED
```

In this test, `BytesLoader` intentionally defines **two classes with the same name in separate class loaders** to avoid duplicate-definition linkage errors in a single loader. **This is not a plugin sandbox architecture**: never load untrusted class files just to "see if they run." `ClassTool.inspectBytes` and `ClassFile.verify` work **without executing the class**; actually executing a class must happen in an intentionally isolated environment.

## 8. Advanced Extension: Injecting a Call into a Method Body with `CodeTransform`

Dropping a method at the class level is a simple transform. The Class-File API also supports **transforming the `Code` body** of a method via `CodeTransform` and `ClassTransform.transformingMethodBodies(...)`.

**Exercise:** insert `System.out.println("[instrumented]")` **at the start of `main`** while preserving all original instructions. Do not patch raw opcode bytes or guess constant pool slots.

Create `InstrumentMainDemo.java` **next to `ClassTool.java`**:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeBuilder;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeTransform;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

public final class InstrumentMainDemo {
    static class BytesLoader extends ClassLoader {
        Class<?> define(byte[] bytes) {
            return defineClass(null, bytes, 0, bytes.length);
        }
    }

    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of();
        byte[] original = ClassTool.generateBytes();

        CodeTransform addPrefix = new CodeTransform() {
            @Override
            public void atStart(CodeBuilder builder) {
                ClassDesc system = ClassDesc.of("java.lang.System");
                ClassDesc outType = ClassDesc.of("java.io.PrintStream");

                builder.getstatic(system, "out", outType)
                    .ldc("[instrumented]")
                    .invokevirtual(
                        outType, "println",
                        MethodTypeDesc.ofDescriptor(
                            "(Ljava/lang/String;)V"
                        )
                    );
            }

            @Override
            public void accept(CodeBuilder builder, CodeElement element) {
                builder.with(element); // Preserve ALL original code elements.
            }
        };

        ClassTransform instrumentMain =
            ClassTransform.transformingMethodBodies(
                method -> method.methodName().equalsString("main")
                    && method.methodType().equalsString(
                        "([Ljava/lang/String;)V"
                    ),
                addPrefix
            );

        byte[] changed = cf.transformClass(
            cf.parse(original), instrumentMain
        );

        if (!cf.verify(changed).isEmpty()) {
            throw new AssertionError("Invalid instrumented class");
        }

        // Load only trusted bytecode just generated by this exercise.
        Class<?> generated = new BytesLoader().define(changed);
        generated.getMethod("main", String[].class)
            .invoke(null, (Object) new String[0]);
    }
}
```

Run:

```bash
javac ClassTool.java InstrumentMainDemo.java
java InstrumentMainDemo
```

Output:

```text
[instrumented]
Hello from Java 24 Class-File API
```

### 8.1. Why Does This Injection Pattern Matter?

- `atStart(CodeBuilder)` prepends **opening instructions** to the `Code` stream.
- `accept(CodeBuilder, CodeElement)` runs for each code element; `builder.with(element)` retains the original elements.
- `ClassTransform.transformingMethodBodies(predicate, codeTransform)` targets only **methods matching the name and descriptor**. Constructor `<init>` and `debugFlag` remain untouched.
- `cf.transformClass(...)` produces new bytes; `cf.verify(...)` checks the output before use.

**Caution on complex cases:** prepending code to methods with labels, exception handlers, stack maps, `synchronized` blocks, constructors, branch targets, or debug metadata requires careful attention to **exact semantics**. `CodeTransform` structures the transformation, yet it does not guarantee logging will not leak secrets, alter timing, trigger recursive loops, or violate application contracts.

### 8.2. When Do You Need `ClassTransform.andThen(...)`?

When chaining multiple transformations, the API supports **composition**:

```java
// Independent variables in the same scope (illustrative):
ClassTransform pipeline = removeDebug.andThen(instrumentMain);
byte[] output = ClassFile.of().transformClass(
    ClassFile.of().parse(originalBytes), pipeline
);
```

Here `removeDebug` and `instrumentMain` are `ClassTransform`s built as in Sections 6.2 and 8; `originalBytes` is the input class `byte[]`. **This is a short snippet, not a standalone file.**

`andThen` streams output elements from the first transform directly into the second, avoiding intermediate class byte generation between stages. Still, ordering can change results—especially if two transforms both add/drop methods or modify the same method body. Document the order and test end-to-end.

## 9. Negative Testing and Edge Cases

A bytecode transformation tool must **fail loudly** on invalid input; it must never emit bytes from invalid classes or overwrite user artifacts.

| Scenario | Expected behavior of `ClassTool` | Why it matters |
| --- | --- | --- |
| `ClassTool` with no arguments | `IllegalArgumentException` showing usage | Does not silently run against default paths |
| Unknown command, e.g., `delete-all` | `IllegalArgumentException` | Prevents misparsed commands or unintended deletion |
| `generate` to an existing file | `FileAlreadyExistsException` | Protects original files |
| `inspect` on a non-existent path | `NoSuchFileException` / `IOException` | Accurately reports path errors |
| `inspect` on a non-`.class` file | `IllegalArgumentException` on parse/access, or format error | Distinguishes invalid input from missing API |
| `strip-debug` on `java/lang/String` or another class | `IllegalArgumentException` due to class name mismatch | Prevents modifying out-of-scope library classes |
| Second `strip-debug` on already-clean output | `IllegalArgumentException` because `debugFlag()I` is missing | Never silently treats a no-op transform as success |
| `verify` on bytes rejected by JVM | Parse/verify error, or non-empty `VerifyError` list | Blocks structurally invalid classes |
| Loading `.class` with major > JVM | Possible `UnsupportedClassVersionError` | A tool that builds does not mean older runtimes can load it |
| Deleting a method still called elsewhere | Possible `NoSuchMethodError`, `NoSuchMethodException`, or framework error | Never treat `verify` alone as proof of compatibility |

### 9.1. Retrying Transform on the Already-Clean Class

In the demo directory containing both `.class` files:

```bash
java ClassTool strip-debug \
    out/clean/lab/GeneratedDemo.class \
    out/clean-again/lab/GeneratedDemo.class
```

Expect an error similar to:

```text
java.lang.IllegalArgumentException:
    Expected exactly one debugFlag()I method, found 0
```

The failure occurs **before creating a new output file** because `stripDebug` checks the method count. Never treat a no-op command as successful when the contract requires **one debug method to be removed**.

### 9.2. Checking Version and Preview Markers Yourself

```bash
javap -v -classpath out/original lab.GeneratedDemo
```

In `javap`'s output look for:

```text
major version: 68
minor version: 0
```

If you see **major 69** when targeting Java 24, verify that `ClassFile.JAVA_24_VERSION` was passed to `ClassBuilder.withVersion`. If you see **minor 65535**, the class carries a **preview marker** and obeys preview JVM compatibility rules. This demo **does not require preview**.

### 9.3. Testing Command Order and Output Errors

```text
generate --> verify --> write original
inspect  --> parse --> print
strip    --> parse --> check class/method --> transform --> verify --> write new
verify   --> verify bytes --> print result
```

Note that `inspect` in this example only **parses and prints metadata**; it does not run `verify`. For thorough validation, combine **`inspect` + `verify`** or enforce common validation on input open. Systems handling untrusted class files also need **size limits, timeouts, path constraints, safe logging, exception boundaries**, and resource-usage controls.

## 10. Pitfalls When Scaling from Demo to Production Tool

### 10.1. Parsing Is Lazy; Corrupt Files May Fail Late

The Class-File API uses **lazy inflation**: `ClassFile.parse(bytes)` can return a `ClassModel` **without decoding every attribute or constant-pool entry yet**. Only when you access `model.methods()`, `method.methodTypeSymbol()`, annotations, or code bodies might a malformed entry throw `IllegalArgumentException`.

Therefore, **never treat "`parse()` did not throw" as proof of a completely valid file**. Depending on your use case, invoke `verify`, inspect the required elements, and handle errors explicitly. When batch-processing class files, log which file failed and preserve original inputs for investigation.

### 10.2. Class-File API Is Not a Java Decompiler

`inspectBytes` lists names, descriptors, and metadata. It **does not recover original `.java` source code**; local variable names may be stripped, comments are gone, and control flow is bytecode rather than clean source syntax. Use `javap -c -v` to inspect bytecode; decompilation is **a separate problem** involving legal and security considerations for third-party artifacts.

### 10.3. It Does Not Automatically Handle Every JAR

A `.jar` is a **ZIP container** that may hold:

- Many `.class` files across packages.
- `module-info.class`, `record`, `sealed`, or `nestmate` attributes.
- Multi-release classes under `META-INF/versions/<release>/...`.
- Resources, service provider metadata, and framework configurations.
- Digital signatures (`META-INF/*.SF`, `*.RSA`, `*.EC`) that become **invalid** once class bytes change.

**`ClassTool` handles a single `.class` file**, not a JAR transformer. Never pass a `.jar` path directly to `parse` expecting the API to unpack a ZIP. Supporting JARs requires using `JarFile`/`ZipFile` safely, guarding against path traversal (Zip Slip), aligning entry paths with class names, handling multi-release semantics and signed artifacts, and repackaging through an approved pipeline.

### 10.4. Security Risks When Loading Bytecode

**Critical:** reading/parsing `.class` files is not the same as executing them. Running `java -cp ...` or calling `ClassLoader.defineClass(...)` **loads code into the JVM** and can run initializers or methods. **Never execute untrusted `.class` files on a workstation or CI runner holding credentials** merely to see "if the verifier rejects them."

`ClassFile.verify` is **not a malware scanner**, sandbox, or proof that a class will not open network connections or read secrets. If you must test untrusted bytecode, isolate the process/container/VM with strict OS permissions and network policies; since **Java 24 permanently disabled the Security Manager (JEP 486)**, you cannot rely on a Security Manager policy to sandbox code inside the same JVM.

### 10.5. Binary Compatibility After Transformation Is Your Responsibility

Removing a method can break:

- **Direct invocations** from other classes.
- Reflection calls like `getMethod("debugFlag")`.
- Frameworks scanning methods by annotation, name, descriptor, or convention.
- Service providers, serialization hooks, generated proxies, and method handles.
- Debugging/monitoring tools relying on method names or line-number attributes.

In our demo class, **`main` never calls `debugFlag`**, so the output still runs. In production, you need **call-graph/binary-compatibility analysis, integration tests, and downstream JAR consumer checks**, not just a method-count test.

### 10.6. Resource Limits and File-Writing Safety

The sample uses `Files.readAllBytes(...)`, fine for small demo files but unbounded in size. If accepting uploads, you must:

1. Cap individual file sizes and total bytecode size per batch.
2. Never let users choose arbitrary output paths escaping an allowed directory; normalize paths, check symlinks, and enforce OS permissions.
3. Use **temporary file + atomic move** for transactional artifact updates in production workflows where supported by the filesystem.
4. Never overwrite installed JDK modules or live application classes in place.
5. Log class name, version, digest hash, transform rule, and verification status; avoid logging secrets embedded in bytecode/constant pools unnecessarily.
6. Never use `ClassLoader` on untrusted inputs just to inspect metadata.

**`CREATE_NEW`** is an appropriate safeguard in this exercise, though not a full transaction or file-locking system. Stricter file-handling permissions are needed in multi-user services.

## 11. When to Choose Class-File API, `javap`, or Another Tool?

| Goal | Tool / Approach |
| --- | --- |
| Quickly inspect flags, descriptors, and bytecode of one class | `javap -v`, `javap -c`, `javap -p` |
| Analyze many classes programmatically in Java | `ClassFile.parse(...)` + `ClassModel` |
| Generate a new class from symbolic descriptors | `ClassFile.build(...)` and builders |
| Drop/replace a class, method, or code element | `ClassTransform`, `MethodTransform`, `CodeTransform` |
| Verify class files before distribution | `ClassFile.verify(...)` **plus** JVM/runtime tests |
| Migrate Java source and refactor ASTs | Java compiler/tree API, IDE, or static analysis tools |
| Analyze JAR dependencies and missing classes | `jdeps` and build dependency tooling |
| Observe a running JVM | JFR, `jcmd`, logs, metrics; **distinct** from class-file editing tools |

The Class-File API can support build-time instrumentation or code generation, yet **it does not record JFR events** or replace runtime observability tools. Ask the right question: *do you want to transform an artifact before execution, or observe the JVM while it runs?*

## 12. Acceptance and CI Testing Workflow

### 12.1. Correctness Test Table

| ID | Test | Required outcome |
| --- | --- | --- |
| **T01** | `generateBytes()` returns valid bytes | `verify` returns an empty list |
| **T02** | Parse generated class | Internal name equals `lab/GeneratedDemo` |
| **T03** | Check version | `major=68`, `minor=0` |
| **T04** | Check members | Has `<init>()V`, `main([Ljava/lang/String;)V`, `debugFlag()I` |
| **T05** | Run original `main` | Prints `Hello from Java 24 Class-File API` |
| **T06** | `stripDebug` | No `debugFlag()I` left; methods go from 3 → 2 |
| **T07** | Verify transformed bytes | No `VerifyError` from `ClassFile.verify` |
| **T08** | Run clean `main` | Prints identical output as original |
| **T09** | Look up `debugFlag` on clean class via reflection | `NoSuchMethodException` |
| **T10** | Second strip | `IllegalArgumentException`, no new output written |
| **T11** | Write to existing output path | `FileAlreadyExistsException`, original bytes untouched |
| **T12** | Run on Java 24 runtime | Major-68 class executes if code/API dependencies match |

If you only have JDK 25/26/27, you can validate **T01–T11** on the current JDK, yet **do not claim T12 is proven** without running on an actual Java 24 runtime. Conversely, **actually running on JDK 24** for both the tool and generated class provides end-to-end verification for this module's version target.

### 12.2. CI Should Separate Three Verification Layers

```text
                   source ClassTool.java
                           |
                  javac --release 24
                           |
                      ClassTool.class
                           |
                      tool smoke test
                           |
            +--------------+---------------+
            |                              |
       generate bytes                 strip-debug
            |                              |
      major/minor=68.0                methods=2
            |                              |
           verify ------------------------ verify
            |                              |
         JVM load/run ------------------ JVM load/run
            |                              |
            +----------- PASS -------------+
```

- **Compile target:** `javac --release 24` proves the tool does not accidentally invoke APIs introduced after Java 24.
- **Class-file target:** `withVersion(ClassFile.JAVA_24_VERSION, 0)` ensures generated bytes carry the right major version.
- **Runtime verification:** run `ClassToolSelfTest` and smoke tests on a real Java 24 runtime if that is a supported deployment target.

Beyond these three layers, production CI must verify dependencies, bytecode loading, classpath/module-path resolution, security, and JDK upgrade paths. **Do not rely solely on `javap` or byte-size diffs.**

## 13. Self-Practice Exercises and Grading Criteria

### Exercise 1 — Inspect a `javac`-Compiled File

Write a small class yourself:

```java
public class BasicCalculator {
    public static int add(int a, int b) {
        return a + b;
    }
}
```

Compile in a **separate exercise directory**:

```bash
javac --release 24 BasicCalculator.java
java ClassTool inspect BasicCalculator.class
```

**Question:** How does `ClassTool.inspect` display the class name, version, method descriptors, and `code=true`?

**Suggested answer:** class name is `BasicCalculator`; class-file version **68.0**; has constructor `<init>()V` (generated by `javac` when none is declared) and method `add(II)I`. `add` takes **2 ints** and returns an **int**, not `()I`.

### Exercise 2 — Add a New Method Using the Builder

Update `generateBytes()` to also emit:

```java
// Add to the clb.withMethodBody(...) chain in your exercise program:
.withMethodBody(
    "answer", MethodTypeDesc.ofDescriptor("()I"),
    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
    code -> code.bipush(42).ireturn()
)
```

**Acceptance requirement:** `inspect` must list `answer()I`, `verify` must pass, and invoking `answer` via reflection must return `42`. Note `CodeBuilder.bipush` accepts a signed byte immediate in `-128..127`; trying `200` requires another instruction such as `sipush(200)`.

### Exercise 3 — Change Which Method Is Dropped

Add a `debugText()Ljava/lang/String;` method to the generated class, then update `ClassTransform.dropping` to drop only `debugText` and **keep `debugFlag()I`**.

**Requirement:** The predicate must match both **name** and **descriptor**. Tests must verify the method count and `main`'s runtime output.

### Exercise 4 — Test API Boundaries

Pass a text file `hello.txt` to `ClassTool.inspect`. Distinguish:

- File does not exist.
- Content is not a valid class file.
- Class major version exceeds what the JVM/tool supports.

**Hint:** `Files.readAllBytes` throws `IOException`; `ClassFile.parse` or model accessors throw `IllegalArgumentException` on invalid data. When **loading to execute**, an unsupported newer class version throws `UnsupportedClassVersionError`. Never write `catch (Exception ignored)` hiding all causes.

### Exercise 5 — Prove Class-File API Is Not a Sandbox

`ClassFile.verify` returns an empty list, yet the class's `main` calls `System.out.println`. What does that tell you?

**Answer:** The verifier checks structural and bytecode rules; it **does not judge application intent**, does not block permitted I/O, and does not replace OS isolation. A verified class can perform any action allowed to the Java process once executed.

### Exercise 6 — Two Class Loaders with the Same Binary Name

In `ClassToolSelfTest`, why use two instances of `BytesLoader` to load **two different versions** of `lab.GeneratedDemo`?

**Answer:** Within a `ClassLoader`, a class is uniquely identified by **(binary name, defining loader)**. Defining the same binary name twice in one loader causes a linkage error; separate loaders allow comparing both versions in tests without writing files.

### Exercise 7 — Instrumentation

Modify `InstrumentMainDemo` to print:

```text
[instrumented] lab.GeneratedDemo.main
Hello from Java 24 Class-File API
```

Then try applying `ClassTransform.transformingMethodBodies` to **all** methods with `Code`. Why must you carefully scope which methods receive the prefix?

**Hint:** Constructors, static initializers, native/abstract methods, exception handlers, and branch targets have distinct stack constraints. Injecting code indiscriminately can break bytecode validity, hurt performance, alter logging semantics, or leak data.

### Exercise 8 — Is the Clean Class Compatible with Every Application?

Another class calls `lab.GeneratedDemo.debugFlag()`. After you remove that method, `ClassFile.verify` on `GeneratedDemo` still returns an empty list. What errors can happen at runtime?

**Answer:** When the JVM resolves/executes the callsite, **`NoSuchMethodError`** can occur; reflective code can hit **`NoSuchMethodException`**. Verifying a **single class** does not replace **application-wide** binary compatibility analysis.

### Exercise 9 — Targeting Java 24 on JDK 25+

A team runs the tool on **JDK 25** and observes:

```text
ClassTool.class: major 69
lab/GeneratedDemo.class: major 68
```

Is there a contradiction? How do you make the tool itself run on a **Java 24** runtime?

**Answer:** No contradiction. `ClassTool.class` comes from `javac`, while `lab.GeneratedDemo.class` comes from `ClassFile.build`. Compile the tool with `javac --release 24 ClassTool.java` (on a JDK supporting target 24) while keeping `withVersion(ClassFile.JAVA_24_VERSION, 0)` for the generated class. Verify API/dependencies and smoke-test on a real Java 24 runtime.

### Exercise 10 — Designing a Safe JAR Transformer

If extending `ClassTool` to process a multi-class JAR, outline:

1. How to iterate entries and distinguish `.class` files from resources.
2. How to cross-check the ZIP entry path against `thisClass().asInternalName()`.
3. How to handle `META-INF/versions/...` in **multi-release JARs**.
4. How to bound output size, reject duplicate entries, and prevent **Zip Slip**.
5. How to handle signed JARs and re-signing workflows if needed.
6. How to ensure method references, annotations, frameworks, and module metadata stay intact.
7. How to prove every output passes verification and integration tests.

**Hint:** This is a design exercise—**never** casually rewrite signed library JARs in a real deployment. Signing, SBOMs, provenance, and dependency updates belong in controlled build pipelines.

### 13.1. Suggested Grading Rubric for Submissions

| Category | Max Points | Criteria |
| --- | ---: | --- |
| **Inspect/read** | 20 | Accurate name, version, method descriptors; clean invalid-file handling |
| **Generate class** | 20 | Standard binary name, major 68, working `main` and constructor |
| **Transform** | 20 | Drops only `debugFlag()I`, preserves `main` and version |
| **Verify/test** | 20 | `verify`, runtime execution, negative tests, and automated tests complete |
| **Safety and docs** | 10 | No overwrite, no untrusted class loading, clear scope explanation |
| **Advanced** | 10 | `CodeTransform` or pipeline tested with explained limitations |
| **Total** | **100** | Independently verifiable against T01–T12 |

## 14. Checklist Before Using the Class-File API in Production

```text
[ ] Use JDK 24+; java.lang.classfile is a standard API, no preview needed
[ ] Choose class-file major/minor target matching the target runtime
[ ] Parse inputs via ClassFile.of().parse(...) instead of patching raw indexes
[ ] Validate input size/path and class identity before transforming
[ ] Traverse ClassModel/MethodModel, distinguishing binary vs. internal names
[ ] Use MethodTypeDesc and ClassDesc rather than hand-concatenating descriptors
[ ] Ensure ClassTransform forwards all elements meant to be preserved
[ ] When dropping a method: check callers, overloads, reflection, ABI
[ ] When changing Code: verify stack maps, branches, and exception handlers
[ ] ClassFile.verify(output) produces zero errors
[ ] Run end-to-end tests on the exact target JDK/runtime/provider
[ ] Never use ClassLoader to probe untrusted bytecode inside the main JVM
[ ] Protect output paths and never silently overwrite artifacts
[ ] Account for signed JARs, multi-release JARs, JPMS, record/nest attributes
[ ] Retain originals and log transform rules/provenance for rollback
[ ] Read release notes/Javadoc when upgrading from Java 24 to JDK 25–27
```

## 15. Official References

- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484): **standardized API in Java 24** for parsing, generating, and transforming class files.
- [Oracle JDK 24 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): immutable models, lazy parsing, transformations, attributes, and examples.
- [Oracle JDK 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): `parse`, `build`, `transformClass`, `verify`, `JAVA_24_VERSION`.
- [Oracle JDK 24 — `ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html): `thisClass`, `majorVersion`/`minorVersion`, `methods`, and `fields`.
- [Oracle JDK 24 — `ClassBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassBuilder.html): `withVersion`, `withFlags`, `withMethodBody`.
- [Oracle JDK 24 — `CodeBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html): bytecode instruction builders, `getstatic`, `invokevirtual`, `bipush`, `return_`.
- [Oracle JDK 24 — `ClassTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html) and [`CodeTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeTransform.html): `dropping`, `transformingMethodBodies`, composition.
- [Oracle JDK 24 — `java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html): constant pool entries and lazy inflation notes.
- [Oracle JDK 24 — `java.lang.classfile.attribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html): attributes parsed, preserved, or transformed.
- [Oracle — JVM Specification Java SE 24, Chapter 4](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html): `.class` structure, constant pool, methods, attributes, and binary format.
- [Oracle JDK 24 — `javap` tool](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javap.html): tool for inspecting compiled classes, flags, disassembly, and constant pool.
- [Oracle JDK 27 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): cross-reference the standard API on newer JDKs; check `Since` tags before using new additions in code targeting Java 24.
- [OpenJDK JEP 457 — Class-File API (Preview)](https://openjdk.org/jeps/457) and [JEP 466 — Second Preview](https://openjdk.org/jeps/466): **for historical context only** prior to standardization, not recommended practice today.
- [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): why the Security Manager cannot be relied on to isolate untrusted bytecode on Java 24+.

**Summary:** Starting in **Java 24**, `java.lang.classfile` is a **standard API** to **parse → inspect → build → transform → verify** class files without an external bytecode library. In this practice exercise, `ClassTool` builds `lab.GeneratedDemo` at **major 68**, reads names and method descriptors, drops `debugFlag()I` cleanly via `ClassTransform.dropping`, verifies with `ClassFile.verify`, and runs both versions to prove `main` continues working. `CodeTransform` opens the door to method-body instrumentation. **Verifying valid bytes does not replace a security sandbox or regression tests**; production adoption requires preserving binary compatibility, metadata, target Java versions, and artifact provenance.
