# ClassBuilder, MethodBuilder, and CodeBuilder

This lesson covers the three core builders of the Class-File API: **ClassBuilder**, **MethodBuilder**, and **CodeBuilder**. They form a chain from the class structure down to individual bytecode instructions, allowing you to generate a new `.class` file or rebuild an existing one using the standard JDK API.

Within the scope of the JAVA_VERSION_JAVA23 module, the key distinction to note is version status: the Class-File API was in preview in JDK 22 and JDK 23; JEP 484 promoted this API to a standard feature starting in JDK 24. Therefore, the examples in this lesson use the stable API of JDK 24 and later and cross-reference the Java SE 26 documentation. New code on JDK 24+ does not need to enable preview.

## 1. The Role of the Three Builders in the Class-File API

The Class-File API resides in the **java.base** module, with the primary packages:

- **java.lang.classfile**: class models, method models, builders, and transforms.
- **java.lang.classfile.attribute**: models for attributes in a class file.
- **java.lang.classfile.constantpool**: constant pool entries.
- **java.lang.classfile.instruction**: models for bytecode instructions.

The API supports three tasks directly related to `.class` files:

1. **Reading:** **ClassFile.parse(...)** parses a byte array or a path into a **ClassModel**.
2. **Generating:** **ClassFile.build(...)** or **buildTo(...)** creates a new class file through the builders.
3. **Transforming:** transforms receive an existing model and keep, drop, or replace the components to be processed.

Models and elements represent class file contents on the read side. They are immutable structures. Builders receive elements or callbacks on the write side to produce a new structure.

### Builder Flow

~~~mermaid
flowchart TD
    A["ClassFile.of().build(...)"] --> B["ClassBuilder"]
    B --> C["withMethod(...)"]
    C --> D["MethodBuilder"]
    D --> E["withCode(...)"]
    E --> F["CodeBuilder"]
    F --> G["JVM instructions and control flow"]
    G --> H["byte[] of the .class file"]
~~~

The three builders have different scopes:

| Builder | Scope of Responsibility | How to Obtain the Builder |
|---|---|---|
| **ClassBuilder** | Class header, access flags, superclass, interfaces, fields, and methods | Callback passed to **ClassFile.build(...)** |
| **MethodBuilder** | Components of a method, access flags, attributes, and code body | Callback passed to **ClassBuilder.withMethod(...)** |
| **CodeBuilder** | Contents of the Code attribute: bytecode instructions, labels, branches, try/catch blocks, and local variable information | Callback passed to **MethodBuilder.withCode(...)** |

You do not need to—and should not—instantiate builders yourself via constructors. The API provides the builder inside the callback corresponding to the structural level being built. Calls typically return the builder itself so they can be chained.

## 2. ClassBuilder: Building the Class Structure

**ClassBuilder** represents an entire class file. It is provided by **ClassFile.build(...)** or **ClassFile.buildTo(...)**.

Skeleton example for creating a class:

~~~java
ClassFile classFile = ClassFile.of();

byte[] bytes = classFile.build(
        ClassDesc.of("demo.Greeting"),
        classBuilder -> classBuilder
                .withFlags(ClassFile.ACC_PUBLIC)
                .withSuperclass(CD_Object)
);
~~~

The first parameter of **build** is a **ClassDesc** describing the class name. The callback receives a **ClassBuilder** to declare the class contents. The result of **build** is a byte array containing the class file.

Commonly used operations:

- **withFlags(...)**: sets the class access flags, such as **ACC_PUBLIC**, **ACC_FINAL**, or **ACC_INTERFACE**.
- **withSuperclass(...)**: declares the superclass.
- **withInterfaces(...)** or **withInterfaceSymbols(...)**: declares the implemented interfaces.
- **withField(...)**: adds a field; the callback can receive a **FieldBuilder** to declare additional attributes.
- **withMethod(...)**: adds a method and provides a **MethodBuilder** to configure the method.
- **withMethodBody(...)**: adds a method when only flags and a code body are needed; the callback receives a **CodeBuilder** directly.
- **withVersion(major, minor)**: sets the class file version when compatibility control is needed.
- **transformField(...)** and **transformMethod(...)**: adds a field or method transformed from an existing model.

There are two notable ways to add a method:

**Use withMethod(...)** when you need to configure the method at the **MethodBuilder** level, such as adding or transforming attributes outside the code body.

**Use withMethodBody(...)** when the method only needs access flags and code. This approach removes one callback nesting level because **ClassBuilder** provides **CodeBuilder** directly.

If low-level control over the constant pool is not needed, the overload taking **ClassDesc** is usually the right starting point. The overload taking **ClassEntry** and **ConstantPoolBuilder** is intended for cases where you need to control how the constant pool is created or shared.

## 3. MethodBuilder: Building a Method

**MethodBuilder** represents a method in a class file. Typically, this builder is obtained from **ClassBuilder.withMethod(...)**:

~~~java
classBuilder.withMethod(
        "calculate",
        MethodTypeDesc.of(CD_int, CD_int, CD_int),
        ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
        methodBuilder -> methodBuilder
                .withCode(codeBuilder -> codeBuilder
                        .iload(0)
                        .iload(1)
                        .iadd()
                        .ireturn())
);
~~~

In the call above:

- The method name is **calculate**.
- **MethodTypeDesc** describes a method taking two **int** parameters and returning **int**.
- **ACC_PUBLIC | ACC_STATIC** specifies that the method is public and static.
- The callback receives a **MethodBuilder**; **withCode(...)** in turn provides a **CodeBuilder** to emit instructions.

The method name and descriptor are passed to **withMethod(...)**. **MethodBuilder** is responsible for assembling the components of the method, not for renaming it or changing its descriptor.

Key operations:

- **withCode(...)**: builds the method body.
- **withFlags(...)**: sets the method's access flags.
- **transformCode(codeModel, codeTransform)**: creates the body by applying a transform to the code of another method.
- **with(...)** or **transform(...)**: integrates elements or transforms method components at a general level.

**Note on ACC_STATIC:** static status must be specified right in the **methodFlags** argument of **withMethod(...)**. Once the builder has been created, **MethodBuilder.withFlags(...)** does not allow changing the **ACC_STATIC** bit. Therefore, decide whether the method is static or an instance method before creating the builder.

Abstract or native methods do not have a Code attribute. For such methods, do not call **withCode(...)**; only declare the flags and required components.

## 4. CodeBuilder: Generating Method Bytecode

**CodeBuilder** builds the Code attribute—that is, the sequence of JVM instructions that the method will execute. This is the most direct manipulation layer among the three builders.

The methods of **CodeBuilder** typically have names close to the mnemonics in the JVM Specification. For example:

| Call | Meaning |
|---|---|
| **aload(0)** | Pushes the reference in local slot 0 onto the operand stack |
| **iload(0)** | Pushes the int value in local slot 0 onto the operand stack |
| **ldc("text")** | Pushes a constant onto the operand stack |
| **getstatic(owner, name, type)** | Reads a static field |
| **invokevirtual(owner, name, type)** | Invokes an instance method using virtual dispatch |
| **invokestatic(owner, name, type)** | Invokes a static method |
| **invokespecial(owner, name, type)** | Invokes a constructor or a method requiring invokespecial semantics |
| **iadd()** | Adds two int values on the operand stack |
| **ireturn()** | Returns an int value |
| **return_()** | Terminates a method with a void return type |

Chained calls follow the exact order in which bytecode is emitted. Element ordering in **CodeBuilder** directly affects the final result; changing the order can alter semantics or produce invalid bytecode.

### Operand Stack and Local Variables

When writing bytecode, you need to track two data areas for each method:

- **Operand stack:** where instructions load operands, perform computations, invoke methods, and take or place return values.
- **Local variable array:** where **this**, parameters, and local variables are stored by slot.

For an instance method, slot 0 is normally reserved for **this**; the first parameter starts at slot 1. For a static method, the first parameter starts at slot 0. **long** and **double** values occupy two slots. You should not assume a parameter's slot index always equals its parameter position.

**CodeBuilder.parameterSlot(index)** retrieves a parameter's slot according to the rules accounting for the receiver and two-slot types. **allocateLocal(TypeKind)** allocates a new slot for a local variable added when generating or transforming a method. The **loadLocal(...)** and **storeLocal(...)** instructions support operating by **TypeKind** when you do not want to pick a specific mnemonic.

### Branches, Labels, and Exception Handling Regions

For control flow, **CodeBuilder** provides higher-level constructs than wiring every branch manually:

- **ifThen(...)** and **ifThenElse(...)**: creates conditional branching structures.
- **block(...)**: creates a code block with start and end labels.
- **trying(...)**: creates try/catch structures and handlers.
- **branch(opcode, label)** or instructions such as **goto_(label)**: emits a branch to a marked position.

A **Label** marks a position in the instruction stream. You can obtain labels from **startLabel()** or **endLabel()**, or create one with **newLabel()** and bind its position with **labelBinding(...)**. An unbound label or a label bound more than once will cause building to fail. Labels read from an old model also do not automatically become bound labels in a new builder.

With **Opcode** imported from **java.lang.classfile.Opcode**, here is an example of creating a method that checks whether an integer is positive:

~~~java
classBuilder.withMethod(
        "isPositive",
        MethodTypeDesc.of(CD_boolean, CD_int),
        ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
        methodBuilder -> methodBuilder.withCode(codeBuilder -> codeBuilder
                .iload(0)
                .ifThenElse(
                        Opcode.IFGT,
                        thenCode -> thenCode.iconst_1().ireturn(),
                        elseCode -> elseCode.iconst_0().ireturn()
                ))
);
~~~

The **iload(0)** instruction pushes the parameter onto the stack. **ifThenElse(Opcode.IFGT, ...)** checks whether that value is greater than 0, then emits one of the two branches. The true branch returns 1, and the false branch returns 0. This approach expresses branching structure clearly while the API takes responsibility for creating the necessary labels and jump instructions.

## 5. Complete Example: Generating the Greeting Class

The following example generates the class **demo.Greeting** with a default constructor and a **main** method. The class file is set to the Java 24 version so it can run on JDK 24 and later.

~~~java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static java.lang.constant.ConstantDescs.*;

public class GenerateGreeting {

    public static void main(String[] args) throws Exception {
        ClassFile classFile = ClassFile.of();

        ClassDesc systemType = ClassDesc.of("java.lang.System");
        ClassDesc printStreamType = ClassDesc.of("java.io.PrintStream");

        MethodTypeDesc mainDescriptor =
                MethodTypeDesc.of(CD_void, CD_String.arrayType());
        MethodTypeDesc printlnDescriptor =
                MethodTypeDesc.of(CD_void, CD_String);

        byte[] classBytes = classFile.build(
                ClassDesc.of("demo.Greeting"),
                classBuilder -> classBuilder
                        .withVersion(ClassFile.JAVA_24_VERSION, 0)
                        .withFlags(ClassFile.ACC_PUBLIC)
                        .withSuperclass(CD_Object)
                        .withMethod(
                                INIT_NAME,
                                MTD_void,
                                ClassFile.ACC_PUBLIC,
                                methodBuilder -> methodBuilder.withCode(codeBuilder ->
                                        codeBuilder
                                                .aload(0)
                                                .invokespecial(
                                                        CD_Object,
                                                        INIT_NAME,
                                                        MTD_void)
                                                .return_())
                        )
                        .withMethod(
                                "main",
                                mainDescriptor,
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                methodBuilder -> methodBuilder.withCode(codeBuilder ->
                                        codeBuilder
                                                .getstatic(
                                                        systemType,
                                                        "out",
                                                        printStreamType)
                                                .ldc("Hello from Class-File API")
                                                .invokevirtual(
                                                        printStreamType,
                                                        "println",
                                                        printlnDescriptor)
                                                .return_())
                        )
        );

        List<VerifyError> errors = classFile.verify(classBytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Class file verification failed: " + errors);
        }

        Path output = Path.of("out", "demo", "Greeting.class");
        Files.createDirectories(output.getParent());
        Files.write(output, classBytes);
    }
}
~~~

In the example:

1. **ClassFile.of()** creates a context with the default options.
2. **build(...)** starts building the class and provides a **ClassBuilder**.
3. **withVersion(...)**, **withFlags(...)**, and **withSuperclass(...)** configure the class information.
4. **withMethod(...)** creates the constructor and **main**; each callback receives a **MethodBuilder**.
5. **withCode(...)** transitions to the **CodeBuilder** layer to emit instructions.
6. **verify(...)** checks the class file and returns a list of **VerifyError** instances. An empty list means no verification errors were found.
7. **Files.write(...)** writes the byte array to a path matching the class name.

After compiling and running the generator program, you can run the generated class with:

~~~shell
java -cp out demo.Greeting
~~~

Output:

~~~text
Hello from Class-File API
~~~

The example clearly illustrates the role of each builder: **ClassBuilder** defines the class, **MethodBuilder** defines each method, and **CodeBuilder** creates the instructions inside a method.

## 6. Using Builders During Class File Transformation

The three builders also serve as the target sink for transformations, rather than being used solely to create classes from scratch.

Typical workflow:

1. Use **ClassFile.parse(...)** to read a byte array into a **ClassModel**.
2. Select the class, method, or code model to modify.
3. Use **ClassFile.transformClass(...)**, **ClassBuilder.transformMethod(...)**, or **MethodBuilder.transformCode(...)** to apply a transform at the appropriate level.
4. The corresponding builder receives elements that are kept, dropped, or replaced.
5. Obtain the resulting byte array, verify it, and write it to a file or pass it to the next processing step.

The transform levels correspond to the structures being modified:

| Transformation Scope | Related API |
|---|---|
| Entire class | **ClassFile.transformClass(...)**, **ClassTransform** |
| Field or method in a class | **ClassBuilder.transformField(...)**, **ClassBuilder.transformMethod(...)** |
| Code of a method | **MethodBuilder.transformCode(...)**, **CodeTransform** |

If you only need to insert a few instructions into existing code, leverage **CodeModel** and **CodeTransform** to preserve unrelated instructions and metadata. When you need an extra local slot, allocate an appropriate slot and avoid overwriting slots already used by the original method.

## 7. Checkpoints When Using the Builders

**Descriptors must match the bytecode.** **ClassDesc** describes a class or field type; **MethodTypeDesc** describes a method's return type and parameter list. Prefer these descriptors instead of manually concatenating JVM descriptor strings. For example, **ClassDesc.of("java.lang.String")** describes String and **CD_String.arrayType()** describes a String array. Symbolic descriptors let the API choose how to write constant pool entries properly and validate formatting as soon as the descriptor is created.

**Access flags must be consistent.** A static method requires **ACC_STATIC** directly in the **withMethod(...)** call. The method kind, descriptor, access flags, and code body must be compatible with one another. A method with a non-void return type needs an appropriate return instruction; a constructor must initialize its superclass before using the instance according to JVM rules.

**The operand stack must be balanced along every execution path.** Each instruction consumes or produces values on the stack. Valid branches must have compatible stack states at merge points. Calling the wrong load, invoke, or return instruction can produce a class file that fails verification.

**Labels must be bound properly.** Branches, exception handlers, and certain metadata reference labels. A label used to emit a new class file must be bound in the right **CodeBuilder**; do not reuse a label in a way that causes it to be bound multiple times.

**The class file version must match the target runtime.** If you generate a class file on a newer JDK but deploy on an older runtime, set an appropriate major version with **withVersion(...)**. Only target a lower version when the generated structures and bytecode are actually compatible with that version.

**Stack map frames and the class hierarchy must be handled properly.** By default, **ClassFile.StackMapsOption.STACK_MAPS_WHEN_REQUIRED** allows the API to reuse compatible stack maps or generate stack maps when needed. Generation can fail if the code has structures where a valid stack state cannot be determined, such as unreachable code. For classes referencing types outside the system class loader's classpath, consider configuring an appropriate **ClassHierarchyResolver** instead of relying on the default resolver.

**Verification does not replace runtime testing.** **ClassFile.verify(...)** is useful for catching verification errors in a class file. You still need to test loading and executing the class in the actual class loader, module, and deployment environment, because linkage or runtime dependency issues may only appear when the class is loaded or executed.

## 8. When to Choose Each Builder?

- Choose **ClassBuilder** when you need to create a new class, add fields or methods, set the superclass or interfaces, or assemble transformed components into a class file.
- Choose **MethodBuilder** when you need to create a method with a specific descriptor and flags, add or process method attributes, or replace the code of an existing method.
- Choose **CodeBuilder** when you need to write instructions, manipulate the operand stack, work with local variables, or create branches, labels, or exception handlers.
- Choose **withMethodBody(...)** when a method only needs flags and code; choose **withMethod(...)** when you need method-level control via **MethodBuilder**.

You can think of the three builders as three levels of the same hierarchy: a class contains methods, a method contains code, and code contains a sequence of JVM instructions. Choosing the right level keeps class file generation or transformation focused on the exact scope that needs to change.

## References

- [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484)
- [Package java.lang.classfile — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html)
- [ClassBuilder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassBuilder.html)
- [MethodBuilder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/MethodBuilder.html)
- [CodeBuilder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [ClassFile — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassFile.StackMapsOption — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html)
