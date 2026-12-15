# Generating Classes with `ClassFile`, `ClassBuilder`, `MethodBuilder`, and `CodeBuilder`

## 1. Objectives and Support Status

The **Class-File API** is the JDK's standard API for **reading, generating, and transforming `.class` files** (Java bytecode) in the format specified by the Java Virtual Machine Specification (JVMS). In Java 24, this API was standardized via **JEP 484** and placed in packages `java.lang.classfile`, `java.lang.classfile.attribute`, `java.lang.classfile.constantpool`, and `java.lang.classfile.instruction` within module `java.base`.

In this topic, we will **generate a runnable class** using four components:

1. `ClassFile` initializes the read/write context and produces the `byte[]` of the class file.
2. `ClassBuilder` declares the class structure, access flags, superclass, and methods.
3. `MethodBuilder` declares the body/elements belonging to a method.
4. `CodeBuilder` emits JVM instructions for the method's `Code` attribute.

Real-world applications include: code-generation tools, frameworks needing dynamic class creation, bytecode analysis and transformation tools, build/compatibility checkers, and bytecode research tasks when upgrading JDKs. This is one area within the **`JAVA_VERSION_JAVA24`** module, alongside Stream Gatherers, virtual thread improvements, AOT, and post-quantum cryptography; each feature group must be evaluated individually for standardization status and usage scope.

> **Status as of 11/2026:** The Class-File API **has been official since Java 24** (JEP 484) and remains available in Java SE 25/26. **`--enable-preview` is not required** to use this API from JDK 24 onward. JDK 24 is a *non-LTS* release and has passed Oracle's standard update window; when building long-lived systems, prefer a supported JDK (such as JDK 25 LTS) while checking the output bytecode level of generated classes. Avoid using example code from old JEP 457/466/484 previews without checking the official `java.lang.classfile` API.

## 2. Understanding the Model: Class → Method → Bytecode

A `.java` file is **source code**; a `.class` file is the **binary format** that the JVM loads, verifies, and links. The Class-File API operates at the second layer; it does **not** compile arbitrary Java expressions into bytecode like `javac`.

```text
                  ClassFile.of().build(ClassDesc, handler)
                                    │
                                    ▼
                            ClassBuilder
                     (class name, flags, superclass)
                                    │
                           withMethod(...)
                                    ▼
                            MethodBuilder
                       (name, descriptor, flags)
                                    │
                              withCode(...)
                                    ▼
                             CodeBuilder
                  (aload, iload, iadd, invoke, return...)
                                    │
                                    ▼
                                byte[]
                                    │
                     verify → Files.write → .class
                                    │
                          java / javap / JVM
```

| Component | Responsibility | API Example |
| --- | --- | --- |
| `ClassFile` | Context for parse, generate, transform, and verify | `ClassFile.of().build(...)`, `verify(byte[])`, `parse(byte[])` |
| `ClassDesc` | Describes class names/types via standard symbols, avoiding manual JVM descriptor string concatenation | `ClassDesc.of("demo.GeneratedAdder")` |
| `ClassBuilder` | Builds class-level components | `withFlags(...)`, `withSuperclass(...)`, `withMethod(...)` |
| `MethodTypeDesc` | Precisely describes method parameter types and return type | `MethodTypeDesc.of(CD_int, CD_int, CD_int)` |
| `MethodBuilder` | Configures method contents/attributes; requests a CodeBuilder when the method has a body | `mb.withCode(code -> ...)` |
| `CodeBuilder` | Writes instruction sequence and controls operand stack/local variables | `iload(0)`, `iadd()`, `ireturn()` |
| `ClassModel` | Immutable model for reading back/traversing generated or existing classes | `ClassFile.of().parse(bytes)` |

Builders are **supplied by the API via lambdas**, never instantiated via `new ClassBuilder()` or `new CodeBuilder()`. Builders construct the class structure in nested layers: a class contains methods, a method contains a Code attribute, and Code contains bytecode instructions. This differs from manually manipulating byte arrays and constant pool tables.

## 3. Preparing JDK 24

The example uses **official JDK 24**. Check which JDK your terminal is actually using:

```bash
java -version
javac -version
```

Both commands should report **24.x** if reproducing Java 24 specifically. The classes `ClassFile`, `ClassBuilder`, `MethodBuilder`, and `CodeBuilder` belong to `java.base`, so **no extra dependencies, special module `requires`, or compiler preview flags are needed** in a basic Java application running on JDK 24.

If a Maven/Gradle project is configured with `--release 21` or a JDK 21 compiler, the `java.lang.classfile` packages will not be available. Update the toolchain and release/target to the target JDK accepted by the project; changing only the IDE Project SDK may not suffice.

## 4. Getting Familiar with `ClassDesc` and `MethodTypeDesc`

The API uses *nominal descriptors* from `java.lang.constant` to express types in a class file:

```java
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;

ClassDesc generated = ClassDesc.of("demo.GeneratedAdder");
ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

// add(int, int) -> int
MethodTypeDesc addType = MethodTypeDesc.of(
        ConstantDescs.CD_int,
        ConstantDescs.CD_int,
        ConstantDescs.CD_int);

// main(String[]) -> void
MethodTypeDesc mainType = MethodTypeDesc.of(
        ConstantDescs.CD_void,
        ConstantDescs.CD_String.arrayType());
```

Note: this is an **illustrative snippet of variable declarations inside a method body**, not a standalone Java program.

| Symbol | Java Code | JVM Descriptor |
| --- | --- | --- |
| `ClassDesc.of("demo.GeneratedAdder")` | `demo.GeneratedAdder` | `Ldemo/GeneratedAdder;` |
| `ConstantDescs.CD_int` | `int` | `I` |
| `ConstantDescs.CD_void` | `void` | `V` |
| `ConstantDescs.CD_String.arrayType()` | `String[]` | `[Ljava/lang/String;` |
| `MethodTypeDesc.of(CD_int, CD_int, CD_int)` | `int add(int a, int b)` | `(II)I` |
| `MethodTypeDesc.of(CD_void, CD_String.arrayType())` | `void main(String[] args)` | `([Ljava/lang/String;)V` |

In `MethodTypeDesc.of(returnType, parameterTypes...)`, **the first argument is the return type**, and subsequent arguments are parameter types. For example, `(II)I` has **two** `I`s in parentheses as two parameters, and the trailing `I` is the result. A wrong descriptor is a classic cause of `NoSuchMethodError` or verifier errors when `invoke*` instructions use the wrong signature.

## 5. Generating a Complete Class Using All Four Builders

We will create a class **without writing `demo/GeneratedAdder.java` source**. The generated class will have:

- A default constructor `public GeneratedAdder()` calling `Object.<init>()`.
- A method `public static int add(int a, int b)` adding two integers via JVM instructions.
- `public static void main(String[] args)` calling `add(2, 3)` and printing the result.

Write **`GenerateAdder.java`** in your working directory:

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

import static java.lang.classfile.ClassFile.ACC_PUBLIC;
import static java.lang.classfile.ClassFile.ACC_STATIC;
import static java.lang.constant.ConstantDescs.CD_Object;
import static java.lang.constant.ConstantDescs.CD_String;
import static java.lang.constant.ConstantDescs.CD_System;
import static java.lang.constant.ConstantDescs.CD_int;
import static java.lang.constant.ConstantDescs.CD_void;
import static java.lang.constant.ConstantDescs.INIT_NAME;
import static java.lang.constant.ConstantDescs.MTD_void;

public class GenerateAdder {
    public static void main(String[] args) throws Exception {
        ClassDesc generated = ClassDesc.of("demo.GeneratedAdder");
        ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

        MethodTypeDesc constructorType = MTD_void;
        MethodTypeDesc addType =
                MethodTypeDesc.of(CD_int, CD_int, CD_int);
        MethodTypeDesc mainType =
                MethodTypeDesc.of(CD_void, CD_String.arrayType());
        MethodTypeDesc printlnIntType =
                MethodTypeDesc.of(CD_void, CD_int);

        ClassFile classFile = ClassFile.of();
        byte[] bytes = classFile.build(generated, cb -> cb
            .withVersion(ClassFile.JAVA_24_VERSION, 0)
            .withFlags(ACC_PUBLIC)
            .withSuperclass(CD_Object)

            // public GeneratedAdder() { super(); }
            .withMethod(INIT_NAME, constructorType, ACC_PUBLIC,
                mb -> mb.withCode(code -> code
                    .aload(0)
                    .invokespecial(CD_Object, INIT_NAME, MTD_void)
                    .return_()))

            // public static int add(int a, int b) { return a + b; }
            .withMethod("add", addType, ACC_PUBLIC | ACC_STATIC,
                mb -> mb.withCode(code -> code
                    .iload(0)
                    .iload(1)
                    .iadd()
                    .ireturn()))

            // public static void main(String[] args) {
            //     System.out.println(add(2, 3));
            // }
            .withMethod("main", mainType, ACC_PUBLIC | ACC_STATIC,
                mb -> mb.withCode(code -> code
                    .getstatic(CD_System, "out", printStream)
                    .iconst_2()
                    .iconst_3()
                    .invokestatic(generated, "add", addType)
                    .invokevirtual(printStream, "println", printlnIntType)
                    .return_()))
        );

        var errors = classFile.verify(bytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Invalid class: " + errors);
        }

        // Package name must match path under classpath root.
        Path output = Path.of("out", "demo", "GeneratedAdder.class");
        Files.createDirectories(output.getParent());
        Files.write(output, bytes);

        System.out.println("Generated: " + output);
        System.out.println("Byte count: " + bytes.length);

        // Re-parse to inspect class/method info at the API level.
        var parsed = classFile.parse(bytes);
        for (var method : parsed.methods()) {
            System.out.println("Method: "
                    + method.methodName().stringValue());
        }
    }
}
```

### Compiling and Running the Class Generator

```bash
javac --release 24 GenerateAdder.java
java GenerateAdder
```

With JDK 24 and `GenerateAdder.java` exactly as above, the program generates `out/demo/GeneratedAdder.class`, prints the byte count, and lists the method names `<init>`, `add`, and `main`. The exact byte count depends on how the builder encodes data and should not be hard-coded in tests.

Run the **newly generated class** with the classpath pointing to the `out` directory:

```bash
java -cp out demo.GeneratedAdder
```

Output:

```text
5
```

Distinction to note: `java GenerateAdder` runs **the bytecode-generating program**, whereas `java -cp out demo.GeneratedAdder` runs **the generated program**. The Class-File API returns a `byte[]` rather than loading the class into the JVM automatically. This example chooses to write a file and let the Java launcher load the class; if in-memory loading is needed, an appropriate class loading/defining mechanism must be used, paying attention to class loader scope, package name, and access permissions.

## 6. Anatomy of Each Builder in the Example

### 6.1. `ClassFile`: Starting and Finishing Construction

```java
ClassFile classFile = ClassFile.of();
byte[] bytes = classFile.build(
        ClassDesc.of("demo.GeneratedAdder"),
        classBuilder -> {
            // Declare the members of the class.
        });
```

`ClassFile.of()` creates a context with default options. `build(ClassDesc, Consumer<ClassBuilder>)` invokes the handler to populate the class structure and **returns a byte array**. The builder exists only during `build`; do not retain it for reuse in another build.

`ClassFile.of().build(...)` **does not write a file to disk**. To write directly, the API offers `buildTo(Path, ClassDesc, Consumer<ClassBuilder>)`; when you need to verify before writing, `build(...)` → `verify(bytes)` → `Files.write(...)` gives better control. Do not confuse `parse` (reading a class) with `build` (generating a class), or `transformClass` (modifying an existing class).

### 6.2. `ClassBuilder`: Name, Version, Flags, Superclass, and Methods

```java
cb.withVersion(ClassFile.JAVA_24_VERSION, 0)
  .withFlags(ClassFile.ACC_PUBLIC)
  .withSuperclass(ConstantDescs.CD_Object)
  .withMethod("add", addType,
              ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
              mb -> mb.withCode(...));
```

This is a **schematic snippet**: `...` stands in for the lambda body already shown in the complete program, and is not standalone compilable Java code.

**Key aspects:**

- `withVersion(ClassFile.JAVA_24_VERSION, 0)` produces a **major 68, minor 0** class file, corresponding to Java 24 with **no preview bytecode**. When running the generator on a newer JDK, setting the version explicitly prevents accidentally emitting bytecode targeting a newer release than intended. This **does not automatically guarantee** that the bytecode only references APIs available in Java 24; testing on the target runtime is still required.
- `withFlags(ACC_PUBLIC)` sets class-level access permissions. For multiple flags, use bitwise OR (`|`), not arbitrary addition of values.
- `withSuperclass(CD_Object)` specifies the superclass as `java.lang.Object`; a normal class must have a valid inheritance structure.
- `withMethod(name, MethodTypeDesc, flags, handler)` receives method metadata and provides a `MethodBuilder` via the lambda.
- **`ACC_STATIC` on a method must be decided when calling `withMethod(...)`**; you cannot switch between static and instance afterward via `MethodBuilder.withFlags(...)`.

If fields or interfaces are needed, `ClassBuilder` also offers `withField(...)` and `withInterfaces(...)`/`withInterfaceSymbols(...)`. Add them only when the task requires them, to avoid generating redundant attributes or conflicting bytecode.

### 6.3. `MethodBuilder`: Methods and the Code Attribute

```java
.withMethod("add", addType,
            ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
    mb -> mb.withCode(code -> code
        .iload(0)
        .iload(1)
        .iadd()
        .ireturn()))
```

The `mb` handler is a `MethodBuilder`. `mb.withCode(...)` provides a `CodeBuilder` to write the **Code** attribute, which holds the sequence of JVM instructions for that specific method. A **concrete** method requiring a body needs an appropriate `Code` attribute; for `abstract`/`native` methods, do not add `Code` as shown here.

If only access flags and a `Code` attribute are needed, `ClassBuilder` offers a shorthand syntax:

```java
// Written inside the ClassBuilder handler:
cb.withMethodBody(
    "five",
    MethodTypeDesc.of(CD_int),
    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
    code -> code.iconst_5().ireturn());
```

`withMethodBody(...)` is semantically equivalent to `withMethod(..., mb -> mb.withCode(...))` for simple examples. In this lesson, `withMethod` is used first to clearly show **MethodBuilder**'s role before shortening where appropriate.

### 6.4. `CodeBuilder`: Ordered Bytecode and the Operand Stack

**`CodeBuilder` emits JVM-level instructions**, not Java source expressions directly. Instruction order matters; the JVM uses an **operand stack** and **local variable slots**.

For the static method `add(int a, int b)`:

```text
Instruction Operand stack after        Meaning
------------------------------------------------------------
iload(0)    [a]                        Read parameter a at slot 0
iload(1)    [a, b]                     Read parameter b at slot 1
iadd()      [a + b]                    Add two ints, leaving one int
ireturn()   []                         Return the int result to caller
```

Because the method is `static`, **slot 0 is the first parameter**, with no `this`. Conversely, for the `<init>` constructor, `aload(0)` pushes **`this`** onto the stack, `invokespecial(Object, "<init>", "()V")` calls the superclass constructor, and `return_()` ends the `void` method.

**Instructions in `main`:**

| Instruction | Effect |
| --- | --- |
| `getstatic(CD_System, "out", printStream)` | Pushes `System.out` onto the stack |
| `iconst_2()` and `iconst_3()` | Pushes integer constants 2 and 3 onto the stack |
| `invokestatic(generated, "add", addType)` | Consumes two ints, calls `add`, pushes the int result onto the stack |
| `invokevirtual(printStream, "println", printlnIntType)` | Pops the `PrintStream` object and int result, calls `println(int)` |
| `return_()` | Ends `main` returning `void` |

**Pairs to remember:** `ireturn()` returns an `int` value; `return_()` is for `void`. `aload`/`iload` read reference/int values from the appropriate local slots. `invokestatic` is for static methods, `invokevirtual` is for instance methods like `PrintStream.println`, and `invokespecial` is appropriate for calling a superclass constructor. Wrong stack order, data types, or return instruction types are serious bytecode errors.

### 6.5. Constant Pool and Symbolic Names

When writing `getstatic`, `invokevirtual`, or `invokestatic` with `ClassDesc` and `MethodTypeDesc`, the builder can handle creating the corresponding **constant pool entries**. You do not need to manually write indices like `#12` or `#23` and fix them when adding methods.

Using `ClassDesc.of("java.io.PrintStream")` is more reliable than unvalidated manual concatenation of `java/io/PrintStream`. However, a **syntactically** valid descriptor does not prove that the target class or method **actually exists** at runtime; wrong owner, name, or descriptor can still cause the program to fail at link/run time.

## 7. Verifying Output: `verify`, `parse`, `javap`, and Running on the JVM

A complete verification workflow consists of **multiple checking layers**, each catching different classes of defects.

### 7.1. `ClassFile.verify(bytes)`

```java
var errors = ClassFile.of().verify(bytes);
if (!errors.isEmpty()) {
    throw new IllegalStateException(errors.toString());
}
```

`verify` returns a list of `VerifyError`; an empty list is a good sign regarding structure/bytecode. **It is not proof** that all external symbols exist, that program logic is correct, or that bytecode from untrusted sources is safe to run. Code generation tools still need behavioral tests and real-runtime tests.

### 7.2. `ClassFile.parse(bytes)`

```java
var model = ClassFile.of().parse(bytes);
System.out.println(model.thisClass().asSymbol());
for (var method : model.methods()) {
    System.out.println(method.methodName().stringValue());
}
```

The output must include **`<init>`**, **`add`**, and **`main`**. `ClassModel` is an immutable model supporting class/method/field traversal with much of its content parsed lazily. Note that successful parsing **does not mean** all bytecode has been verified by the JVM.

### 7.3. Using `javap` to Inspect the Generated Class File

```bash
javap -classpath out -p -c demo.GeneratedAdder
javap -classpath out -verbose demo.GeneratedAdder
```

`-c` displays method instructions, `-p` shows non-public members as well; `-verbose` shows **major version: 68** and constant pool/attribute structure. Locate `iadd` in `add` and `invokestatic` in `main` to confirm the generated code matches the described source logic.

### 7.4. Running on a Real JVM and Behavioral Testing

```bash
java -Xverify:all -cp out demo.GeneratedAdder
```

Expected result: **`5`**. `-Xverify:all` instructs the JVM to strictly verify loaded classes during startup; this is an extra check, not a replacement for behavioral tests. Run on at least **JDK 24** if you need to ensure major-68 class files execute on the target version.

## 8. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `package java.lang.classfile does not exist` | Compiling with JDK 23 or earlier, or `--release` below 24 | Select a JDK 24+ compiler/toolchain and appropriate release. |
| `UnsupportedClassVersionError` on major-68 class | Running the generated class on JDK 23 or older | Use JVM 24+ or rebuild targeting the desired version without using overly new APIs/class-file features. |
| `VerifyError` or errors from `verify(bytes)` | Stack types/order mismatch, wrong return type, invalid branch/stack map | Check each instruction against operand stack, method descriptor, and `javap` output; fix the code generator and regenerate. |
| `NoSuchMethodError`, `NoSuchFieldError` | Wrong owner, name, or descriptor of a referenced method/field | Check `MethodTypeDesc`, `ClassDesc`, target class API, and runtime dependencies. |
| `ClassNotFoundException` or `Could not find or load main class` | Wrong class-file location, classpath, or package name | For `demo.GeneratedAdder`, save as `out/demo/GeneratedAdder.class` and run `java -cp out demo.GeneratedAdder`. |
| `IllegalAccessError` | Bytecode references a member inaccessible from the execution context | Review access flags, package/module visibility, and JVM linking rules. |
| `IllegalArgumentException` during build | Unrepresentable structure, invalid name/descriptor/label, or severe consistency error | Use type-safe descriptors, check labels/flags, and inspect failure site; do not build bytecode from arbitrary strings. |
| JVM runs but returns wrong result | Structurally valid bytecode with faulty logic | Add behavioral tests for normal, boundary, and exception inputs; the bytecode verifier does not check business logic. |
| `main` not found | Missing `ACC_PUBLIC` or `ACC_STATIC`, or `main` descriptor is not `([Ljava/lang/String;)V` for the traditional launcher | Generate `public static void main(String[])` accurately and rerun. |

## 9. Notes on Compatibility, Performance, and Maintenance

### 9.1. Distinguishing the JDK Running the Generator from the Output Class File

Running the generator on JDK 25/26 **does not mean** the class file must carry major 69/70. `ClassBuilder.withVersion(ClassFile.JAVA_24_VERSION, 0)` specifies the **Java 24 output class-file format**; verify with `javap -verbose`. Conversely, compiling `GenerateAdder.java` with `javac --release 24` sets the target only for **the `GenerateAdder` class itself**, and does not automatically apply to byte arrays created by `ClassFile.build(...)` at runtime.

To target a Java 24 JVM, constrain **class-file format, instructions, and all APIs referenced by the bytecode**; test on a real JDK 24. When generating classes from a newer JDK, do not assume new features unsupported by Java 24 are available even if the output header says `major 68`.

### 9.2. When to Choose the API Instead of `javac`?

- Choose **`javac`** to compile regular Java source code and build standard applications.
- Choose the **Class-File API** when you need to construct classes dynamically, analyze/transform existing classes, or generate bytecode for frameworks, tooling, or instrumentation.
- For problems needing only reflection, method handles, or calling existing APIs, generating a new class may be unnecessary; prefer the simplest testable and maintainable approach.
- If an existing bytecode library is already in use, evaluate migration effort and specialized features before replacing everything. A standard JDK API reduces risk from class-file format shifts across JDK releases, but does not automatically port external library logic.

### 9.3. Generating a Class Does Not Mean Loading Arbitrary Classes Is Safe

Do not load classes from untrusted `byte[]` inputs and execute them in the same application without proper isolation and validation. `ClassFile.verify` is only one step of validation. If generating code in production, you must also manage namespaces, class loaders, permissions, loaded class count, memory consumption, and the lifecycle of dynamic classes.

### 9.4. Stack Maps and Complex Control Flow

With `if/else`, loops, exception branches, switch tables, or code emitted across multiple blocks, maintaining valid operand stacks and jump targets is much harder than in the `add` example. The API provides `CodeBuilder.block(...)`, label APIs, options for stack map frames, and class hierarchy resolution. **Do not manually hand-craft stack-map bytes based on assumptions** when the builder handles them; check resolver configuration if target classes reference types living only in specialized classloaders.

## 10. Self-Check Exercises and Checklist

1. **Change constants:** In the generated `main`, replace `iconst_2()` and `iconst_3()` with `iconst_4()` and `iconst_5()`. Predict output **9**; run `java -cp out demo.GeneratedAdder` to confirm.
2. **Create a new method:** Use `withMethodBody("five", MethodTypeDesc.of(CD_int), ACC_PUBLIC | ACC_STATIC, code -> code.iconst_5().ireturn())`; run `javap -p -c` and confirm `five()` exists. Note that creating the method alone does not make `main` call it.
3. **Test a stack error:** Temporarily omit `iload(1)` in `add`; observe where build/verify or the JVM reports the error, then restore it. Never run invalid bytecode in production.
4. **Change package name:** Change the class to `ClassDesc.of("school.math.Adder")` and save to `out/school/math/Adder.class`; run `java -cp out school.math.Adder`.
5. **Change target:** Using JDK 25, generate major 68 and inspect with `javap -verbose`; restate why `--release 24` on the generator and `withVersion(...)` on the generated class are two separate configurations.

**Completion checklist:**

- [ ] Using a JDK supporting the Class-File API (**Java 24+**), without enabling preview just for this API.
- [ ] Distinguish the roles of `ClassFile`, `ClassBuilder`, `MethodBuilder`, and `CodeBuilder`.
- [ ] Correctly write `ClassDesc`/`MethodTypeDesc`, method flags, constructor, and `main`.
- [ ] Understand operand stack order and the difference between `ireturn()` and `return_()`.
- [ ] Generated `out/demo/GeneratedAdder.class`, `verify` reports zero errors, and `javap` reports major **68**.
- [ ] Executed the generated class printing **5** on a Java 24 JVM.
- [ ] When upgrading to a newer JDK, re-verify the API, class-file target, and actual runtime.

## Official Documentation

- [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484): feature standardized in Java 24.
- [Oracle Java SE 24 — `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): model/builder architecture, examples generating a constructor and `main`, and inspecting class files.
- [Oracle Java SE 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): `of`, `build`, `buildTo`, `parse`, `verify`, and class version constants.
- [Oracle Java SE 24 — `ClassBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassBuilder.html): `withVersion`, `withFlags`, `withSuperclass`, `withMethod`, `withMethodBody`.
- [Oracle Java SE 24 — `MethodBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodBuilder.html) and [`CodeBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html): creating `Code` attributes and JVM instructions.
- [Oracle Java SE 26 — `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html): verifying continued API support on newer JDKs.
