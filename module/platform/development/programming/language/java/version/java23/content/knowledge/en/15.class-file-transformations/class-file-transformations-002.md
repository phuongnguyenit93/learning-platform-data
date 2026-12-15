# Creating Simple Classes, Methods, and Instructions

The **Class-File API** is Java's standard API for reading, generating, and transforming Java class files directly from a Java program. The API resides in the **java.lang.classfile** package of the **java.base** module and was standardized in Java 24 via JEP 484. With JDK 24 and later, you can use this API without enabling preview features or adding external bytecode libraries.

Java 22 introduced the API as a first preview (JEP 457), Java 23 delivered a second preview (JEP 466), and Java 24 finalized the API. Therefore, experimental code written against the Java 22/23 preview must be updated to the final API signatures before being used in modern applications. This lesson focuses on creating a class file containing fields, a constructor, methods, and basic bytecode instructions.

## 1. What Is a Class File?

The javac compiler translates Java source code into class files. The JVM reads class files to load classes, link types, and execute bytecode.

A class file contains several sections:

| Component | Role |
|---|---|
| Magic number | Identifies the class file format with the value 0xCAFEBABE |
| Version | Major/minor version, specifying the class file format version |
| Constant pool | Stores constants, class names, field names, method names, descriptors, and references |
| Access flags | Describes whether the class is public, final, an interface, abstract, etc. |
| This class / super class | Name of the current class and its superclass |
| Fields | Field declarations along with their types and access flags |
| Methods | Constructor and method declarations |
| Attributes | Metadata such as Code, Signature, SourceFile, annotations, and debug information |

The Code section of a method contains the instructions executed by the JVM. For example, adding two integers is typically represented by instructions that load local variables, iadd, and ireturn.

The Class-File API operates on this class file structure. It does not compile Java source code, nor does it automatically load classes into the JVM. After generating a byte array or writing a `.class` file, your program can inspect, store, transform, or load the class using a class loader.

## 2. Version Status and Package

| JDK | JEP | Class-File API Status |
|---|---|---|
| Java 22 | JEP 457 | First preview |
| Java 23 | JEP 466 | Second preview |
| Java 24 | JEP 484 | Official, stable API |
| Java 25–27 | — | Continues as a stable API in java.lang.classfile |

Since Java 24, ClassFile, ClassBuilder, MethodBuilder, CodeBuilder, and the related models are no longer preview APIs. You do not need --enable-preview, --add-exports, or an incubator module to use them.

The examples in this lesson use JDK 24+ and the final API. Do not copy preview source code verbatim from JDK 22/23 because several types and methods were renamed, moved, or removed during finalization.

## 3. Core Models: ClassFile, Builders, and Models

The Class-File API has two main abstraction groups:

- **Builders** are used to create a class file or parts of one.
- **Models** are used to read and traverse an existing class file.

| API Type | Responsibility |
|---|---|
| ClassFile | Context for building, parsing, verifying, and transforming class files |
| ClassBuilder | Declares the class flags, superclass, fields, and methods |
| FieldBuilder | Creates fields and related metadata |
| MethodBuilder | Creates methods, flags, and method attributes |
| CodeBuilder | Emits instructions in order to form a method body |
| ClassModel | Read model of an entire class file |
| MethodModel | Read model of a method |
| CodeModel | Read model of the instructions in a Code attribute |

Builders are supplied by the API via callbacks. You do not need to instantiate ClassBuilder, MethodBuilder, or CodeBuilder yourself:

    ClassFile classFile = ClassFile.of();

    byte[] bytes = classFile.build(
            ClassDesc.of("demo.Simple"),
            classBuilder -> {
                classBuilder.withFlags(ClassFile.ACC_PUBLIC);
            });

ClassFile.of() creates a context with default options. build(...) takes a class name as a ClassDesc and a callback to configure the ClassBuilder; the result is a byte array containing the class file.

If you want to write directly to a file, use buildTo(Path, ClassDesc, Consumer<ClassBuilder>). If you already have a byte array, you can use Files.write(...).

## 4. Using Descriptors Instead of Raw Descriptor Strings

Class files store type names and method descriptors in JVM format. Rather than concatenating descriptor strings manually, the API uses types from java.lang.constant:

- ClassDesc describes a class or primitive type.
- MethodTypeDesc describes a method's return type and parameter list.
- ConstantDescs provides predefined descriptors such as CD_int, CD_void, CD_Object, INIT_NAME, and MTD_void.

Example:

    ClassDesc className = ClassDesc.of("demo.GeneratedMath");
    ClassDesc intType = ConstantDescs.CD_int;

    MethodTypeDesc noArgumentsReturnsInt =
            MethodTypeDesc.of(ConstantDescs.CD_int);

    MethodTypeDesc takesTwoIntsReturnsInt =
            MethodTypeDesc.of(
                    ConstantDescs.CD_int,
                    ConstantDescs.CD_int,
                    ConstantDescs.CD_int);

MethodTypeDesc.of(returnType, parameterTypes...) takes the return type first, followed by the parameter types. The descriptor for a method taking two int parameters and returning int corresponds to the JVM representation (II)I.

Using descriptors lets the API validate types when building structures, reducing errors from typos in names or descriptors.

## 5. Complete Example: Creating a Class with a Field, Constructor, and Methods

We will generate the class demo.GeneratedMath with a structure equivalent to the following Java code:

    package demo;

    public class GeneratedMath {
        private int value;

        public GeneratedMath(int value) {
            this.value = value;
        }

        public int value() {
            return value;
        }

        public static int twice(int number) {
            return number * 2;
        }

        public static int add(int left, int right) {
            return left + right;
        }
    }

The class file is generated directly using the Class-File API:

    import java.lang.classfile.ClassFile;
    import java.lang.classfile.ClassModel;
    import java.lang.classfile.MethodModel;
    import java.lang.constant.ClassDesc;
    import java.lang.constant.ConstantDescs;
    import java.lang.constant.MethodTypeDesc;
    import java.util.List;

    public class GenerateMath {
        private static final ClassDesc GENERATED_MATH =
                ClassDesc.of("demo.GeneratedMath");

        public static void main(String[] args)
                throws ReflectiveOperationException {
            ClassFile classFile = ClassFile.of();

            byte[] classBytes = classFile.build(
                    GENERATED_MATH,
                    classBuilder -> classBuilder
                            .withVersion(ClassFile.JAVA_24_VERSION, 0)
                            .withFlags(
                                    ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER)
                            .withSuperclass(ConstantDescs.CD_Object)
                            .withField(
                                    "value",
                                    ConstantDescs.CD_int,
                                    ClassFile.ACC_PRIVATE)
                            .withMethodBody(
                                    ConstantDescs.INIT_NAME,
                                    MethodTypeDesc.of(
                                            ConstantDescs.CD_void,
                                            ConstantDescs.CD_int),
                                    ClassFile.ACC_PUBLIC,
                                    code -> code
                                            .aload(0)
                                            .invokespecial(
                                                    ConstantDescs.CD_Object,
                                                    ConstantDescs.INIT_NAME,
                                                    ConstantDescs.MTD_void)
                                            .aload(0)
                                            .iload(1)
                                            .putfield(
                                                    GENERATED_MATH,
                                                    "value",
                                                    ConstantDescs.CD_int)
                                            .return_())
                            .withMethodBody(
                                    "value",
                                    MethodTypeDesc.of(ConstantDescs.CD_int),
                                    ClassFile.ACC_PUBLIC,
                                    code -> code
                                            .aload(0)
                                            .getfield(
                                                    GENERATED_MATH,
                                                    "value",
                                                    ConstantDescs.CD_int)
                                            .ireturn())
                            .withMethodBody(
                                    "twice",
                                    MethodTypeDesc.of(
                                            ConstantDescs.CD_int,
                                            ConstantDescs.CD_int),
                                    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                    code -> code
                                            .iload(0)
                                            .iconst_2()
                                            .imul()
                                            .ireturn())
                            .withMethodBody(
                                    "add",
                                    MethodTypeDesc.of(
                                            ConstantDescs.CD_int,
                                            ConstantDescs.CD_int,
                                            ConstantDescs.CD_int),
                                    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                    code -> code
                                            .iload(0)
                                            .iload(1)
                                            .iadd()
                                            .ireturn()));

            List<VerifyError> errors = classFile.verify(classBytes);
            if (!errors.isEmpty()) {
                throw new IllegalStateException(errors.toString());
            }

            class ByteArrayLoader extends ClassLoader {
                Class<?> define(byte[] bytes) {
                    return defineClass(
                            "demo.GeneratedMath",
                            bytes,
                            0,
                            bytes.length);
                }
            }

            Class<?> generatedClass =
                    new ByteArrayLoader().define(classBytes);
            Object instance =
                    generatedClass.getConstructor(int.class).newInstance(21);

            System.out.println("value = "
                    + generatedClass.getMethod("value").invoke(instance));
            System.out.println("twice(21) = "
                    + generatedClass.getMethod("twice", int.class)
                            .invoke(null, 21));
            System.out.println("add(21, 5) = "
                    + generatedClass.getMethod("add", int.class, int.class)
                            .invoke(null, 21, 5));

            inspectMethods(classFile, classBytes);
        }

        private static void inspectMethods(
                ClassFile classFile,
                byte[] classBytes) {
            ClassModel model = classFile.parse(classBytes);

            for (MethodModel method : model.methods()) {
                System.out.println(
                        method.methodName().stringValue()
                                + method.methodType().stringValue());

                method.code().ifPresent(code ->
                        code.forEach(element ->
                                System.out.println("    " + element)));
            }
        }
    }

Expected output:

    value = 21
    twice(21) = 42
    add(21, 5) = 26

This example uses JDK 24+; the class file is set to the Java 24 version using JAVA_24_VERSION (major version 68). When targeting an older runtime, you must choose a major version suitable for the target runtime and only use bytecode structures supported by that version.

## 6. Walking Through Each Part of the Example

### Creating the Context and Class Name

    ClassFile classFile = ClassFile.of();
    ClassDesc className = ClassDesc.of("demo.GeneratedMath");

ClassFile holds options related to reading and generating class files. ClassDesc describes the class name in packaged binary form; the API automatically converts it to internal form in the constant pool when writing.

### Setting Version and Access Flags

    .withVersion(ClassFile.JAVA_24_VERSION, 0)
    .withFlags(ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER)
    .withSuperclass(ConstantDescs.CD_Object)

withVersion(major, minor) selects the class file format version. The example chooses the Java 24 major version so the generated class does not require a newer format.

withFlags(...) sets the class access flags. ACC_PUBLIC allows public access; ACC_SUPER is a standard flag on modern class files. withSuperclass(...) declares java.lang.Object as the superclass.

Do not confuse the class file version with the API version used to generate the class. A program can run the Class-File API on JDK 27 yet emit a class file at Java 24 version to remain compatible with a Java 24 runtime.

### Creating a Field

    .withField(
            "value",
            ConstantDescs.CD_int,
            ClassFile.ACC_PRIVATE)

withField(name, descriptor, flags) creates a field named value of type int with private access. For a field that needs annotations, a constant value, or other attributes, use the overload taking a FieldBuilder callback.

### Creating a Constructor

In a class file, a constructor is a special method named `<init>`. It has no return type in the Java source sense; the JVM descriptor for a constructor taking an int parameter is `(I)V`.

    .withMethodBody(
            ConstantDescs.INIT_NAME,
            MethodTypeDesc.of(
                    ConstantDescs.CD_void,
                    ConstantDescs.CD_int),
            ClassFile.ACC_PUBLIC,
            code -> code
                    .aload(0)
                    .invokespecial(
                            ConstantDescs.CD_Object,
                            ConstantDescs.INIT_NAME,
                            ConstantDescs.MTD_void)
                    .aload(0)
                    .iload(1)
                    .putfield(
                            GENERATED_MATH,
                            "value",
                            ConstantDescs.CD_int)
                    .return_())

In an instance constructor:

- Slot 0 holds this.
- Slot 1 holds the value parameter.
- aload(0) pushes the this reference onto the operand stack.
- invokespecial(Object, `<init>`, ()V) calls the superclass constructor.
- aload(0) and iload(1) prepare the object reference and the field value.
- putfield(...) assigns the value to the value field.
- return_() terminates the constructor without returning a value.

Instruction order is critical. CodeBuilder emits bytecode in the exact order of your calls; it does not infer Java source intent to reorder expressions.

### Creating a Getter

    .withMethodBody(
            "value",
            MethodTypeDesc.of(ConstantDescs.CD_int),
            ClassFile.ACC_PUBLIC,
            code -> code
                    .aload(0)
                    .getfield(
                            GENERATED_MATH,
                            "value",
                            ConstantDescs.CD_int)
                    .ireturn())

The method value() takes no parameters and returns int. aload(0) loads this, getfield(...) reads the field, and ireturn() returns the int value sitting on top of the operand stack.

### Creating a Static Method

    .withMethodBody(
            "twice",
            MethodTypeDesc.of(
                    ConstantDescs.CD_int,
                    ConstantDescs.CD_int),
            ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
            code -> code
                    .iload(0)
                    .iconst_2()
                    .imul()
                    .ireturn())

The method twice(int) is static, so slot 0 is the first parameter with no this reference. Instruction sequence:

| Instruction | Effect |
|---|---|
| iload(0) | Pushes the int parameter onto the operand stack |
| iconst_2() | Pushes the constant 2 onto the stack |
| imul() | Pops two ints from the top of the stack, multiplies them, and pushes the result |
| ireturn() | Returns the int result |

Similarly, add(int, int) loads both parameters with iload(0) and iload(1), executes iadd(), and returns with ireturn().

## 7. Two Ways to Create a Method: withMethod and withMethodBody

ClassBuilder provides two common ways:

| API | When to Use |
|---|---|
| withMethod(name, methodType, flags, handler) | When you need to configure the method builder and extra attributes such as annotations or exception metadata |
| withMethodBody(name, methodType, flags, codeHandler) | When you only need access flags and the bytecode body; the API creates a CodeBuilder directly |

For simple methods that only contain instructions, withMethodBody(...) is more concise. If you need to configure additional method metadata, use withMethod(...) and then call MethodBuilder.withCode(...).

## 8. Saving the Class File to Disk

If you want to write the class file instead of loading it directly from a byte array, you can do the following:

The file-saving snippet needs imports for java.nio.file.Files and java.nio.file.Path.

    Path output = Path.of("out/demo/GeneratedMath.class");
    Files.createDirectories(output.getParent());

    classFile.buildTo(
            output,
            GENERATED_MATH,
            classBuilder -> {
                // Configure ClassBuilder as in the build(...) example
            });

Or use Files.write(output, classBytes) after calling build(...). The output path should match the binary name of the class when placed on the classpath, such as demo/GeneratedMath.class.

Afterward, you can inspect it using the JDK tool:

    javap -v -c out/demo/GeneratedMath.class

javap -v displays metadata and the constant pool; javap -c displays the generated bytecode. This is a useful way to compare the instruction sequence in CodeBuilder with the final bytecode.

## 9. Reading Back a Class File with ClassModel

The Class-File API can read a class file from a byte array or a Path:

    ClassModel model = classFile.parse(classBytes);

    for (FieldModel field : model.fields()) {
        System.out.println(
                "Field: " + field.fieldName().stringValue());
    }

    for (MethodModel method : model.methods()) {
        System.out.println(
                "Method: "
                        + method.methodName().stringValue()
                        + method.methodType().stringValue());
    }

ClassModel is an immutable model describing a class file. You can access its members via fields(), methods(), attributes(), or iterate over the stream of ClassElement items.

Methods that have a body provide an Optional<CodeModel>:

    for (MethodModel method : model.methods()) {
        method.code().ifPresent(code -> {
            System.out.println("Code for " + method.methodName());
            code.forEach(System.out::println);
        });
    }

CodeModel contains CodeElement items in bytecode order. Some elements are instructions; others are metadata or pseudo-instructions related to debug information and labels.

The Class-File API reads lazily: the model may not decode the entire class file contents immediately upon parse. When an element is accessed, the API parses the required portion. Consequently, errors from corrupted class file data may surface on an accessor call rather than directly at the parse(...) call. Lazy models should also not be assumed safe for concurrent sharing across threads.

## 10. Verifying a Class File Before Use

Builders validate format representation limits, such as table sizes or values outside the range supported by the class file format. However, you should not treat build(...) returning a byte array as proof that every instruction sequence is semantically valid.

ClassFile.verify(...) returns a list of verification errors:

    List<VerifyError> errors = classFile.verify(classBytes);

    if (errors.isEmpty()) {
        System.out.println("Class file verification passed");
    } else {
        errors.forEach(System.err::println);
    }

In addition to the verify API, load the class in a test environment and invoke the generated methods. The JVM performs bytecode verification when loading and linking classes. Execution testing catches issues that metadata inspection or structural checks cannot confirm.

Common errors:

| Error | Cause | Resolution |
|---|---|---|
| VerifyError | Invalid operand stack, data types, or control flow | Check load/operator/return ordering and branches |
| NoSuchMethodError or linkage error | Method reference points to a nonexistent name or descriptor | Cross-check MethodTypeDesc and the owning class |
| NoSuchFieldError | getfield/putfield references the wrong field | Check the name, type, and owner class |
| ClassFormatError | Invalid class file structure or version | Check class version, flags, and emitted data |
| IllegalArgumentException from the API | Unrepresentable input or malformed structure during build | Review descriptors, flags, labels, and instructions |
| UnsupportedClassVersionError | Runtime is older than the class file version | Generate the class file at a version compatible with the target runtime |

## 11. Things to Remember When Writing Bytecode

**Operand stack and local variable slots**

Bytecode operates on the operand stack. Before calling an instruction, know how many values and what types it will pop from the stack, and what result it will push back. For instance methods, slot 0 is reserved for this; for static methods, slot 0 is the first parameter.

**Opcodes must match the data type**

Some examples:

| Type | Load | Return |
|---|---|---|
| int / boolean / byte / short / char | iload | ireturn |
| long | lload | lreturn |
| float | fload | freturn |
| double | dload | dreturn |
| object/reference | aload | areturn |
| void | — | return_ |

You cannot use ireturn() for a method whose descriptor returns String. The type in the descriptor, the opcode, and the value on the operand stack must all be compatible.

**Method flags must be set when creating the method**

ACC_STATIC determines parameter slots and how the method is invoked. With the withMethod(...) overload, the static bit must be set in methodFlags; it cannot be changed inside the MethodBuilder callback.

**Constructors must call a superclass constructor**

For normal constructors, you must call the superclass constructor via invokespecial before using instance fields. If you generate a constructor for a class whose superclass is not Object, the owner and descriptor references must point to the appropriate constructor of that superclass.

**The class file version must be appropriate**

Some common major versions:

| Java | Major version |
|---|---:|
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

For example, withVersion(ClassFile.JAVA_24_VERSION, 0) produces a class file with major version 68. Do not generate a version newer than the target runtime if the class needs to be loaded on that runtime.

## 12. When Should You Use the Class-File API?

| Tool | Appropriate Role |
|---|---|
| javap | Inspecting class file structure and bytecode; mainly for manual inspection |
| Reflection | Working with already-loaded classes; does not read or arbitrarily modify standalone class files |
| Class-File API | Reading, generating, and transforming class files using the standard API shipped with the JDK |
| ASM or other bytecode libraries | Suitable when you need to support JDKs older than Java 24 or specialized features in that library's ecosystem |

The Class-File API is especially useful for build tools, agents, frameworks, bytecode analyzers, instrumentation, and code generators that want a public API maintained by the JDK. For simple class or method generation, there is no need to serialize byte arrays manually in the class file format.

ASM remains a valid, widely used third-party library. The existence of the Class-File API does not mean every project must replace ASM immediately; choose based on the minimum JDK your product supports, transformation requirements, and existing ecosystem.

## 13. Workflow for Creating a Class File

1. Choose the class name and target version using ClassDesc and an appropriate version.
2. Create a context with ClassFile.of().
3. Use build(...) or buildTo(...) to obtain a ClassBuilder.
4. Set class flags, superclass, and fields.
5. Create constructors and methods with withMethodBody(...) or withMethod(...).
6. Write each instruction in the exact order using CodeBuilder.
7. Call verify(...) to retrieve any verification errors.
8. Re-parse with ClassFile.parse(...) to inspect metadata if needed.
9. Load and run the class in tests; use javap -v -c to observe the bytecode when needed.

## 14. History and Compatibility

- Java 22: Class-File API appeared in preview under JEP 457.
- Java 23: API updated in a second preview under JEP 466.
- Java 24: JEP 484 standardized the API.
- Java 25–27: uses the stable java.lang.classfile package; no preview flag required.

If a project still runs on JDK 23, the API in that JDK remains a preview feature and requires --enable-preview for both compilation and execution. For new production code, target JDK 24+ and use the final API signatures.

## 15. References

1. [JEP 484: Class-File API](https://openjdk.org/jeps/484) — standardization of the Class-File API in Java 24.
2. [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — Java 23 preview round.
3. [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview in Java 22.
4. [Oracle Java SE 27 — java.lang.classfile package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — models, builders, reading, generating, transforming, and verifying class files.
5. [Oracle Java SE 27 — ClassFile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — build, buildTo, parse, verify, and options.
6. [Oracle Java SE 27 — ClassBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassBuilder.html) — class flags, fields, methods, superclass, and version.
7. [Oracle Java SE 27 — CodeBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html) — factories for emitting bytecode instructions.
8. [Oracle Java SE 27 — MethodBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodBuilder.html) — creating method bodies and method metadata.
9. [Oracle Java SE 27 — MethodModel](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — reading method descriptors, flags, and CodeModel.
10. [Oracle Java SE 27 — CodeModel](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — traversing instructions and elements in the Code attribute.
11. [Oracle Java SE 27 — ConstantDescs](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/constant/ConstantDescs.html) and [MethodTypeDesc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/constant/MethodTypeDesc.html) — symbolic descriptors for classes, primitives, and methods.
