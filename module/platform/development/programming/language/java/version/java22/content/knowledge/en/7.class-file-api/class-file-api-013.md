# Practice Lab: Method Statistics, Simple Class Generation, and Post-Transformation Verification

The Class-File API allows Java programs to read, generate, and transform `.class` files using typed models. Instead of manually parsing bytes, computing offsets, or writing raw bytecode instructions, you work with `ClassModel`, `MethodModel`, `ClassBuilder`, `CodeBuilder`, and transforms. These tools are useful when building bytecode analyzers, quality-checking tools, code generators, or class-file processing plugins.

The Class-File API was introduced in preview in JDK 22 (JEP 457), continued in preview in JDK 23 (JEP 466), and became an official API starting in JDK 24 (JEP 484). As of JDK 27, the `java.lang.classfile` package remains part of the standard `java.base` module; the APIs used in this lab are stable and do not require `--enable-preview` or incubator modules. Therefore, the examples below use the official API from JDK 24 onward while remaining compatible with JDK 27.

## 1. Objectives and preparation

After this practice lab, you will be able to:

1. Read a `ClassModel` and gather statistics on the count, kind, and status of methods in a class file.
2. Use `ClassFile.build` and `CodeBuilder` to generate a simple Java class.
3. Use `ClassFile.transformClass` and `ClassTransform` to add a method to an existing class.
4. Use `ClassFile.verify` to detect verification errors, then load and invoke the transformed class to verify runtime behavior.

Environment requirement: JDK 24 or later. The examples use the standard API in `java.base`, requiring no external dependencies and no preview flags.

| Milestone | Class-File API status | Usage configuration |
| --- | --- | --- |
| JDK 22 — JEP 457 | First preview | Only use when studying historical code; requires JDK 22 preview enabled. |
| JDK 23 — JEP 466 | Second preview | Requires JDK 23 preview enabled. |
| JDK 24 — JEP 484 | Official API | No preview needed; `java.lang.classfile` package belongs to `java.base`. |
| JDK 25–27 | Standard API | Used directly in modern Java applications and tools. |

Do not compile JDK 22 preview class files and reuse them as normal artifacts on newer JDKs. When upgrading a project from preview, recompile from source with the target JDK and remove `--enable-preview` if the project no longer uses any other preview features.

## 2. Exercise 1: gathering method statistics in a class file

`ClassFile.parse(Path)` reads a `.class` file and returns a `ClassModel`. From this model, `methods()` provides a list of `MethodModel`s. Each method model has a name, descriptor, access flags, and `code()` to check whether the method has a bytecode body.

Commonly useful statistics include:

- Total number of declared methods.
- Number of constructors (`<init>`) and class initializers (`<clinit>`).
- Number of `public`, `private`, `protected`, and `static` methods.
- Number of `abstract` and `native` methods, and number of methods with a `Code` attribute.
- Name and descriptor of each method.

### Practice code

Create the file `MethodStatistics.java`:

```java
import java.io.IOException;
import java.lang.classfile.AccessFlag;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;
import java.util.List;

public class MethodStatistics {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java MethodStatistics <class-file>");
            return;
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        List<MethodModel> methods = model.methods();

        long constructors = count(methods, "<init>");
        long classInitializers = count(methods, "<clinit>");
        long publicMethods = countFlag(methods, AccessFlag.PUBLIC);
        long privateMethods = countFlag(methods, AccessFlag.PRIVATE);
        long protectedMethods = countFlag(methods, AccessFlag.PROTECTED);
        long staticMethods = countFlag(methods, AccessFlag.STATIC);
        long abstractMethods = countFlag(methods, AccessFlag.ABSTRACT);
        long nativeMethods = countFlag(methods, AccessFlag.NATIVE);
        long methodsWithCode = methods.stream()
                .filter(method -> method.code().isPresent())
                .count();

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Major version: " + model.majorVersion());
        System.out.println("Total methods: " + methods.size());
        System.out.println("Constructors: " + constructors);
        System.out.println("Class initializers: " + classInitializers);
        System.out.println("Public: " + publicMethods);
        System.out.println("Private: " + privateMethods);
        System.out.println("Protected: " + protectedMethods);
        System.out.println("Static: " + staticMethods);
        System.out.println("Abstract: " + abstractMethods);
        System.out.println("Native: " + nativeMethods);
        System.out.println("Methods with Code: " + methodsWithCode);

        System.out.println("\nMethod details:");
        for (MethodModel method : methods) {
            System.out.printf("%s %s flags=%s hasCode=%s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue(),
                    method.flags().flags(),
                    method.code().isPresent());
        }
    }

    private static long count(List<MethodModel> methods, String name) {
        return methods.stream()
                .filter(method -> method.methodName().stringValue().equals(name))
                .count();
    }

    private static long countFlag(List<MethodModel> methods, AccessFlag flag) {
        return methods.stream()
                .filter(method -> method.flags().has(flag))
                .count();
    }
}
```

Compile and run:

```bash
javac MethodStatistics.java
java MethodStatistics path/to/SomeClass.class
```

`methodType()` returns the descriptor as a string, such as `(Ljava/lang/String;I)Z`. `flags().has(AccessFlag.STATIC)` checks an access flag without manually manipulating bit masks. `code().isPresent()` distinguishes methods with a bytecode body from methods lacking a `Code` attribute, such as abstract or native methods.

Notes when reading the output:

- `<init>` is an instance constructor; `<clinit>` is a class initializer generated by the compiler when the class requires static initialization.
- Some methods are generated by the compiler, such as bridge or synthetic methods. If statistics should reflect only programmer-declared APIs, also filter out `AccessFlag.BRIDGE` and `AccessFlag.SYNTHETIC`.
- Statistical groups can overlap. A `public static` method counts toward both the public and static groups; do not sum those groups to derive the total method count.
- The `Code` attribute may be absent on abstract/native methods. Do not assume every method has bytecode to traverse.

### Extension exercises

1. Add statistics counting methods with `synchronized`, `final`, `bridge`, and `synthetic` flags.
2. Print only public, non-static methods to find the class's instance API.
3. Count only methods that are neither constructors nor synthetic.
4. Traverse `CodeModel` to count instructions if bytecode complexity analysis is needed; distinguish `Instruction` from pseudo-instructions used for labels and debug information.

## 3. Exercise 2: generating a simple class with ClassBuilder

To generate a class file, use `ClassFile.of().build(ClassDesc, handler)`. The handler receives a `ClassBuilder`, from which you declare access flags, superclass, fields, and methods. For methods with a body, `withMethodBody` takes a name, `MethodTypeDesc`, access flags, and a `CodeBuilder` handler.

The next example generates the class `lab.GeneratedAnswer` with a `public static int answer()` method returning `42`.

### Practice code

Create the file `GenerateClass.java`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

public class GenerateClass {
    public static void main(String[] args) throws IOException {
        ClassFile classFile = ClassFile.of();
        ClassDesc className = ClassDesc.of("lab.GeneratedAnswer");

        byte[] bytes = classFile.build(className, builder -> builder
                .withVersion(ClassFile.JAVA_24_VERSION, 0)
                .withFlags(ClassFile.ACC_PUBLIC
                        | ClassFile.ACC_FINAL
                        | ClassFile.ACC_SUPER)
                .withSuperclass(ClassDesc.of("java.lang.Object"))
                .withMethodBody(
                        "answer",
                        MethodTypeDesc.ofDescriptor("()I"),
                        ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                        code -> code.loadConstant(42).ireturn()));

        Path output = Path.of("build/generated/lab/GeneratedAnswer.class");
        Files.createDirectories(output.getParent());
        Files.write(output, bytes);

        System.out.println("Generated: " + output.toAbsolutePath());
        System.out.println("Class bytes: " + bytes.length);
    }
}
```

Compile and run using JDK 24 or later:

```bash
javac GenerateClass.java
java GenerateClass
```

The generated class has class-file version 68 (Java 24) via `withVersion(ClassFile.JAVA_24_VERSION, 0)`. Setting the version explicitly ensures a tool running on a newer JDK still produces artifacts for the chosen target version, instead of accidentally emitting class files with the runtime's newest major version. If you want to target JDK 25, 26, or 27, choose the corresponding version constant and ensure the deployment runtime supports that version.

`loadConstant(42)` pushes an `int` constant onto the operand stack, and `ireturn()` returns the `int` to the caller. `CodeBuilder` automatically selects the appropriate instruction to encode the constant and emits the necessary code; you do not need to write opcodes or calculate bytecode lengths manually.

The example class only has a static method, so it does not declare a constructor. A class file is not required to have a constructor; this class can be loaded and its static methods invoked, though it cannot be instantiated with `new` without an appropriate constructor.

You can quickly inspect the generated class file with the JDK tool:

```bash
javap -p -c build/generated/lab/GeneratedAnswer.class
```

The output should show the `public static int answer()` method with bytecode loading the value 42 and returning.

### Extension exercises

1. Add a `public static String label()` method returning `"generated"` using `loadConstant("generated")` and `areturn()`.
2. Add a `public static final int VERSION` field and an appropriate `ConstantValue` attribute.
3. Generate two methods with different descriptors, then use Exercise 1 to gather statistics on the generated class file.
4. Try setting the class-file version to JDK 25 and observe the major version in the statistics output.

## 4. Exercise 3: transforming a class and verifying after transformation

`ClassFile.transformClass(ClassModel, ClassTransform)` creates a new class file from an input model. A transform can forward old elements, drop elements, or add new elements. `ClassTransform.endHandler` is useful when you want to keep the traversed content intact and append a component at the end of the transformation.

In this exercise, we read `GeneratedAnswer.class`, add a `public static int twiceAnswer()` method returning `84`, verify the new byte array with `ClassFile.verify`, re-parse it, and load the class to call the newly added method.

### Practice code

Create the file `TransformAndVerify.java`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class TransformAndVerify {
    public static void main(String[] args)
            throws IOException, ReflectiveOperationException {
        ClassFile classFile = ClassFile.of();
        Path input = Path.of("build/generated/lab/GeneratedAnswer.class");
        Path output = Path.of("build/transformed/lab/GeneratedAnswer.class");

        ClassModel original = classFile.parse(input);

        byte[] transformed = classFile.transformClass(
                original,
                ClassTransform.endHandler(builder -> builder.withMethodBody(
                        "twiceAnswer",
                        MethodTypeDesc.ofDescriptor("()I"),
                        ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                        code -> code.loadConstant(84).ireturn())));

        List<VerifyError> errors = classFile.verify(transformed);
        if (!errors.isEmpty()) {
            errors.forEach(System.err::println);
            throw new IllegalStateException("Generated class has verification errors");
        }

        ClassModel transformedModel = classFile.parse(transformed);
        boolean methodExists = transformedModel.methods().stream()
                .anyMatch(method -> method.methodName()
                        .stringValue().equals("twiceAnswer"));
        if (!methodExists) {
            throw new IllegalStateException("twiceAnswer was not added");
        }

        Files.createDirectories(output.getParent());
        Files.write(output, transformed);

        Class<?> generatedClass = new GeneratedClassLoader().define(transformed);
        int answer = (int) generatedClass.getMethod("answer").invoke(null);
        int twiceAnswer = (int) generatedClass.getMethod("twiceAnswer").invoke(null);

        if (answer != 42 || twiceAnswer != 84) {
            throw new AssertionError("Unexpected method result");
        }

        System.out.println("Verification: PASS");
        System.out.println("answer() = " + answer);
        System.out.println("twiceAnswer() = " + twiceAnswer);
        System.out.println("Transformed class: " + output.toAbsolutePath());
    }

    static final class GeneratedClassLoader extends ClassLoader {
        Class<?> define(byte[] bytes) {
            return defineClass(null, bytes, 0, bytes.length);
        }
    }
}
```

Run after completing Exercise 2:

```bash
javac TransformAndVerify.java
java TransformAndVerify
```

Expected output:

```text
Verification: PASS
answer() = 42
twiceAnswer() = 84
```

There are three different verification levels here:

1. **Structural checking via `ClassFile.verify`.** The API returns a list of `VerifyError`s; an empty list means no verification errors were found in the class file according to the API's checks.
2. **Re-parsing via `ClassFile.parse`.** Confirms the new class file contains the `twiceAnswer` method and metadata can be accessed after transformation.
3. **Loading and invoking via the JVM.** `GeneratedClassLoader` defines the class from the byte array, and then reflection invokes both static methods and checks the actual results.

Do not treat `verify()` as sole proof that the class will definitely run properly in every environment. Linkage errors with dependencies, class loaders, access permissions, or logical behavior may only surface when loading or executing. For bytecode generation and transformation tools, combine class-file verification, post-parse API checks, and runtime tests on the target JDK.

### Extension exercises

1. Instead of adding a new method, transform the `answer()` method to return `100` and verify the result after loading the class.
2. Transform only the method named `answer`, keeping remaining methods unchanged using `ClassTransform.transformingMethods` or `ClassTransform.transformingMethodBodies`.
3. Try creating a method with a descriptor that mismatches its return bytecode, and observe the error during build or verification.
4. Try adding a reference to a class not present on the runtime class path to distinguish structural verification errors from runtime linkage errors.

## 5. Choosing the right API in a Class-File tool

| Need | Primary API |
| --- | --- |
| Read a class file from a path | `ClassFile.parse(Path)` |
| Traverse class metadata | `ClassModel` |
| Traverse methods, descriptors, and flags | `ClassModel.methods()`, `MethodModel` |
| Generate a new class file | `ClassFile.build(ClassDesc, Consumer)` |
| Build a method body | `ClassBuilder.withMethodBody`, `CodeBuilder` |
| Transform a parsed class | `ClassFile.transformClass`, `ClassTransform` |
| Transform specific methods or code | `ClassTransform.transformingMethods`, `ClassTransform.transformingMethodBodies`, `MethodTransform`, `CodeTransform` |
| Verify a class file | `ClassFile.verify(byte[])`, `verify(ClassModel)`, or `verify(Path)` |

The Class-File API models class-file components using immutable objects and strongly typed builders. Use the API's descriptors and factory methods to describe classes, methods, and instructions; avoid manually concatenating bytes or hard-coding constant pool indices without a special requirement. When transforming, change only the necessary elements and let the API handle rebuilding related structures such as the constant pool, offsets, and stack maps.

## 6. Practice summary

- Use `ClassModel` and `MethodModel` to analyze class files without manually reading binary structures.
- Use `AccessFlag` for typed access flag inspection; use `methodType()` to retrieve descriptors.
- Use `ClassFile.build`, `ClassBuilder`, and `CodeBuilder` to create new class files.
- Use `ClassFile.transformClass` and `ClassTransform` to transform existing class files.
- Use `ClassFile.verify` before writing or loading a new byte array, then re-verify with parsing and runtime tests.
- On JDK 24 and later, the Class-File API is a stable API; no preview flags or incubator modules are needed.

## References

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview in JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — second preview in JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — finalized API in JDK 24.
- [ClassFile, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — parsing, building, transforming, verifying, and class-file versions.
- [ClassModel, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — class model and method list.
- [MethodModel, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — method name, descriptor, flags, and code.
- [ClassBuilder, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassBuilder.html) — building classes and methods.
- [CodeBuilder, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html) — generating bytecode instructions.
- [ClassTransform, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html) — transforming class components.
- [Java SE 27 API: java.lang.classfile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — official Class-File API package.
