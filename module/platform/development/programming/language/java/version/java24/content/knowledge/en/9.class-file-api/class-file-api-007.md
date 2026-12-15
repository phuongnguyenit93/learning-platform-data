# Working with the Constant Pool, Descriptors, and Symbolic References Using the Class-File API

## 1. Objectives and Version Scope

When Java code is compiled, the program is not turned solely into bytecode instructions. The `.class` file also stores the **constant pool**: a table of constants and structured references to classes, fields, and methods, together with the information the JVM needs to link them at execution time. Understanding this table enables reading, analyzing, and generating class files accurately—especially when building dependency checkers, bytecode instrumentation, or class-transformation tools.

This lesson belongs to the **Class-File API** chapter of module `JAVA_VERSION_JAVA24`. Its scope focuses on three concepts:

1. **Constant pool:** `PoolEntry` items, indices, entry kinds, and how they reference one another.
2. **Descriptors:** type-description strings in JVM syntax and typed representations via `ClassDesc` and `MethodTypeDesc`.
3. **Symbolic references:** the *owner + name + descriptor* tuple identifying a field or method without loading the class that declares it.

**Current status:** The Class-File API was **standardized in Java 24 under JEP 484**, residing in `java.lang.classfile` alongside `java.lang.classfile.constantpool`, `.attribute`, and `.instruction`. This API continues to be supported in JDK 25–26, so the standard principles and examples below remain applicable. **`--enable-preview` is not required** when using the official API on JDK 24 and later. Do not confuse it with the preview iterations in JDK 22–23.

> **Choosing a JDK:** Java 24 is not an LTS release. When reproducing the exact API of that release, use JDK 24; when building new applications, select an appropriately maintained JDK such as JDK 25 LTS. Standardization of the feature does not mean implementation details or constant pool ordering will be identical across compilers and JDK versions.

In the modern Java ecosystem, this API is valuable for tools analyzing class files compiled from code using Stream Gatherers, virtual threads, AOT, or new cryptographic APIs; **observing a symbolic reference does not automatically guarantee runtime compatibility**. Combine it with testing on the target JDK.

## 2. Constant Pool Model in a `.class` File

### 2.1. What Does the Constant Pool Contain?

In the JVM class-file format, `constant_pool_count` specifies the upper bound of the constant table; **valid indices start at 1**, not 0. Each entry has a **tag** identifying its data kind.

Relevant entry kinds when analyzing references:

| JVM Entry Kind | Class-File API Interface | Meaning |
| --- | --- | --- |
| `CONSTANT_Utf8` | `Utf8Entry` | Names, type descriptors, and string data in *Modified UTF-8* |
| `CONSTANT_Class` | `ClassEntry` | Reference type (class, interface, or array), typically pointing indirectly to a `Utf8Entry` |
| `CONSTANT_NameAndType` | `NameAndTypeEntry` | Pair of **member name + descriptor string**, without an owner |
| `CONSTANT_Fieldref` | `FieldRefEntry` | Owner-qualified reference to a field |
| `CONSTANT_Methodref` | `MethodRefEntry` | Owner-qualified reference to a class method |
| `CONSTANT_InterfaceMethodref` | `InterfaceMethodRefEntry` | Owner-qualified reference to an interface method |
| `CONSTANT_MethodType` | `MethodTypeEntry` | Method descriptor not tied to a specific method |
| `CONSTANT_MethodHandle` | `MethodHandleEntry` | Method handle reference carrying a `reference kind` |
| `CONSTANT_String` | `StringEntry` | String constant referenced via a UTF-8 entry |
| `CONSTANT_Dynamic`, `CONSTANT_InvokeDynamic` | `ConstantDynamicEntry`, `InvokeDynamicEntry` | Associated with a bootstrap method, not equivalent to a normal method reference |

Example illustrating the entry structure a constructor call might use:

```text
#1  Utf8        java/lang/Object
#2  Class       #1
#3  Utf8        <init>
#4  Utf8        ()V
#5  NameAndType #3:#4
#6  Methodref   #2:#5

Methodref #6
  ├── owner        → Class #2 → java/lang/Object
  └── nameAndType  → #5
       ├── name    → <init>
       └── type    → ()V
```

This is a **structural example**, not a guarantee that `javac` will assign these exact indices. Constant pool indices and entry order depend on the specific class file.

### 2.2. Indices, Tags, and Width

Standardized APIs:

- `ClassModel.constantPool()` returns a `ConstantPool`.
- `ConstantPool.size()` returns the **exclusive upper bound** of indices, not the actual element count.
- `ConstantPool.entryByIndex(i)` accesses an entry by index; `entryByIndex(i, Class<T>)` checks the expected type.
- `PoolEntry.index()` gives the index, `tag()` gives the entry kind, and `width()` gives the number of occupied slots.
- `ConstantPool` implements `Iterable<PoolEntry>`, so it can be iterated directly with `for-each`.

In particular, `LongEntry` and `DoubleEntry` **occupy two slots**. The slot immediately following them **is unusable**; calling `entryByIndex` on this empty slot can throw `ConstantPoolException`. Therefore, when you only need to list actual entries, **prefer `for (PoolEntry entry : pool)`** instead of assuming every integer from 1 to `size()-1` is valid.

Besides the constant pool, a class file has a **bootstrap methods** table for mechanisms like `invokedynamic` and *dynamic constants*. The API reads this table via `bootstrapMethodCount()` and `bootstrapMethodEntry(i)`. Do not reduce every `invokedynamic` case to a regular `MethodRefEntry`.

## 3. Descriptors: The JVM-Level Type Language

### 3.1. Distinguishing Binary Name, Internal Name, and Descriptor

These three representations serve different purposes:

| Concept | Example for `java.lang.String` | Where Used |
| --- | --- | --- |
| **Binary name** | `java.lang.String` | Ordinary class names in Java and reflection |
| **Internal name** | `java/lang/String` | Name inside `CONSTANT_Class` for a class/interface |
| **Field descriptor** | `Ljava/lang/String;` | Type representation in fields, method parameters, and return types |

For **array classes**, `ClassEntry` can hold an *array descriptor* directly such as `[I` or `[Ljava/lang/String;` rather than an ordinary class internal name.

### 3.2. Common Descriptor Notations

| Java Type | Descriptor | Explanation |
| --- | --- | --- |
| `boolean` | `Z` | Boolean |
| `byte` | `B` | Byte |
| `char` | `C` | Character |
| `short` | `S` | Short |
| `int` | `I` | Integer |
| `long` | `J` | Long |
| `float` | `F` | Float |
| `double` | `D` | Double |
| `void` | `V` | **Valid only for a method return type** |
| `java.lang.String` | `Ljava/lang/String;` | `L` + internal name + `;` |
| `int[]` | `[I` | One-dimensional |
| `java.lang.String[][]` | `[[Ljava/lang/String;` | Two-dimensional |

A **method descriptor** has the form:

```text
(<param-descriptor-1><param-descriptor-2>...)<return-descriptor>
```

Examples:

```text
()V
    → takes no parameters; returns void

(I)Ljava/lang/String;
    → takes int; returns String

([ILjava/lang/String;)Z
    → takes int[] and String; returns boolean
```

**Do not confuse descriptors with generic signatures.** For instance, `List<String>` typically has the field descriptor `Ljava/util/List;`; generic type information such as the `String` type argument may reside in a separate `Signature` attribute. JVM descriptors describe the **erased type** needed to link fields/methods; they do not represent the full generic types of source code.

### 3.3. Using `ClassDesc` and `MethodTypeDesc` Instead of Building Strings Manually

**Nominal descriptor** types in `java.lang.constant` have been stable API since before Java 24. They represent names/types symbolically and prevent many string-formatting bugs.

```java
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

public class DescribeTypes {
    public static void main(String[] args) {
        ClassDesc stringType = ClassDesc.of("java.lang.String");
        ClassDesc intArray = ClassDesc.ofDescriptor("[I");
        MethodTypeDesc methodType = MethodTypeDesc.ofDescriptor(
            "([ILjava/lang/String;)Z"
        );

        System.out.println(stringType.descriptorString());
        System.out.println(intArray.descriptorString());
        System.out.println(methodType.descriptorString());
        System.out.println(methodType.parameterCount());
    }
}
```

Output:

```text
Ljava/lang/String;
[I
([ILjava/lang/String;)Z
2
```

`ClassDesc.of("java.lang.String")` accepts a **binary name**, whereas `ClassDesc.ofDescriptor(...)` and `MethodTypeDesc.ofDescriptor(...)` accept a **JVM descriptor**. Mixing up `java.lang.String` and `Ljava/lang/String;` in these APIs is a common source of errors.

**Important limitation:** creating a `ClassDesc` or `MethodTypeDesc` **does not load classes and does not verify that the class actually exists on the classpath**. They are symbolic descriptions; verifying existence and linkability belongs to a separate phase.

## 4. Symbolic References: owner + name + type

### 4.1. References to Fields and Methods

A `MemberRefEntry` holds two linked components:

```text
MemberRefEntry
  ├── owner()       → ClassEntry
  └── nameAndType() → NameAndTypeEntry
        ├── name()  → Utf8Entry
        └── type()  → Utf8Entry (descriptor)
```

In the API, `MemberRefEntry` is the common superinterface of:

- `FieldRefEntry`: `typeSymbol()` returns `ClassDesc`.
- `MethodRefEntry`: `typeSymbol()` returns `MethodTypeDesc`.
- `InterfaceMethodRefEntry`: also uses `MethodTypeDesc` to describe the method.

Two convenience methods on `MemberRefEntry`, `name()` and `type()`, return `Utf8Entry`. When you want a string, call `stringValue()`; when you want the appropriate typed representation, use `typeSymbol()` on the specialized interface.

Example for the call `System.out.println("Hi")`:

```text
FieldRefEntry:
  owner = java/lang/System
  name  = out
  type  = Ljava/io/PrintStream;

MethodRefEntry:
  owner = java/io/PrintStream
  name  = println
  type  = (Ljava/lang/String;)V
```

A `NameAndTypeEntry` by itself **does not tell you which class owns the member**; the owner completes the reference. Likewise, two methods with the same name but different parameters are two distinct signatures, distinguished by their descriptors. `Fieldref` and `Methodref` follow different resolution rules under the JVM.

### 4.2. Member Declarations and Member References Are Two Different Things

Suppose a class declares `String label;` and also calls `String.length()`:

- `ClassModel.fields()` and `FieldModel.fieldName()/fieldType()` describe **fields declared in the class itself**.
- `ClassModel.methods()` and `MethodModel.methodName()/methodType()` describe **declared methods**.
- `FieldRefEntry` or `MethodRefEntry` in the constant pool describes **symbolic references** that bytecode may use.

A constant-pool reference **does not guarantee** that the target method/field exists, is accessible, or can be linked by the JVM. Nor does it necessarily appear as an active call in executable bytecode (an entry may be unused). At runtime, the JVM applies **resolution, access checks, and dynamic dispatch** rules depending on the instruction kind.

### 4.3. Why Not Use Only the Class Name as a Unique Key?

`java/lang/String` specifies a type, not a method; `println` specifies a name, not parameter types; and `(Ljava/lang/String;)V` specifies a method descriptor, not an owner. When matching references across class files, a useful analysis key is usually:

```text
(member-kind, owner-internal-name, member-name, descriptor)
```

For example `(METHOD, java/io/PrintStream, println, (Ljava/lang/String;)V)`. Beyond that 4-tuple, the opcode kind and JVM rules around interfaces, static/instance members, and dispatch can still affect the operation's meaning.

## 5. Hands-On Example: Reading the Constant Pool of a `.class` File

### 5.1. Creating a Sample Class

Create `Sample.java`:

```java
public class Sample {
    private final String message;

    public Sample(String message) {
        this.message = message;
    }

    public int length() {
        return message.length();
    }

    public static void main(String[] args) {
        System.out.println(new Sample("JDK 24").length());
    }
}
```

Compile:

```bash
javac Sample.java
```

This creates `Sample.class` for the next program to read. No preview flag, Maven, or Gradle is needed.

### 5.2. Tool to List Reference Entries

Create `InspectPool.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.ConstantPool;
import java.lang.classfile.constantpool.MemberRefEntry;
import java.lang.classfile.constantpool.PoolEntry;
import java.nio.file.Files;
import java.nio.file.Path;

public class InspectPool {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: java InspectPool.java <path-to-class>"
            );
        }

        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        ClassModel model = ClassFile.of().parse(bytes);
        ConstantPool pool = model.constantPool();

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Constant pool size: " + pool.size());

        for (FieldModel field : model.fields()) {
            System.out.printf(
                "Declared field: %s : %s%n",
                field.fieldName().stringValue(),
                field.fieldType().stringValue()
            );
        }

        for (MethodModel method : model.methods()) {
            System.out.printf(
                "Declared method: %s %s%n",
                method.methodName().stringValue(),
                method.methodType().stringValue()
            );
        }

        for (PoolEntry entry : pool) {
            if (entry instanceof MemberRefEntry ref) {
                System.out.printf(
                    "#%-4d tag=%d  %s.%s : %s%n",
                    entry.index(),
                    entry.tag(),
                    ref.owner().asInternalName(),
                    ref.name().stringValue(),
                    ref.type().stringValue()
                );
            } else if (entry instanceof ClassEntry cls) {
                System.out.printf(
                    "#%-4d class %s%n",
                    cls.index(),
                    cls.asInternalName()
                );
            }
        }
    }
}
```

Run with **JDK 24 or newer**:

```bash
java InspectPool.java Sample.class
```

You will see `Sample`'s declarations (such as field `message : Ljava/lang/String;` and method `length ()I`) alongside constant pool references to `java/lang/Object.<init>()V`, `java/lang/String.length()I`, `java/lang/System.out:Ljava/io/PrintStream;`, etc.

**Do not match the entire output as a fixed "snapshot"**: `javac` may emit different entries and order them differently depending on version, compiler options, or code edits. Verify only expected semantic properties such as owner, name, descriptor, and entry kind.

Notable details in the code:

- `ClassFile.of().parse(byte[])` constructs `ClassModel` **without loading the class for execution**.
- `model.thisClass().asInternalName()` extracts the internal name from `ClassEntry`.
- `field.fieldType()` and `method.methodType()` return descriptors as `Utf8Entry`; you can use `field.fieldTypeSymbol()` and `method.methodTypeSymbol()` when typed representations are desired.
- `for (PoolEntry entry : pool)` avoids accessing unusable empty slots after `LongEntry`/`DoubleEntry`.
- `MemberRefEntry.owner()/name()/type()` provide direct data for building dependency inventory tools.

### 5.3. Checking Exactly Which Instructions Use a Reference

Seeing a `MethodRefEntry` in the constant pool does not suffice to prove it is called. To inspect **actual bytecode**, use `CodeModel` and instruction models. Add the following method to a class-file reader program (and invoke it after obtaining `model`):

```java
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;

static void showReferencedMembers(ClassModel model) {
    for (MethodModel method : model.methods()) {
        method.code().ifPresent(code -> {
            for (CodeElement element : code) {
                if (element instanceof InvokeInstruction call) {
                    System.out.printf(
                        "%s: invoke %s.%s %s%n",
                        method.methodName().stringValue(),
                        call.owner().asInternalName(),
                        call.name().stringValue(),
                        call.type().stringValue()
                    );
                } else if (element instanceof FieldInstruction field) {
                    System.out.printf(
                        "%s: field %s.%s %s%n",
                        method.methodName().stringValue(),
                        field.owner().asInternalName(),
                        field.name().stringValue(),
                        field.type().stringValue()
                    );
                }
            }
        });
    }
}
```

**This is an illustrative method snippet** that must be placed inside a Java class with the imports at the top of the file; it is not a standalone program. `InvokeInstruction` applies to normal method calls; `invokedynamic` has its own model and is not listed by this `InvokeInstruction` branch. Depending on your needs, analyze other instruction types as well.

## 6. Using Symbolic Descriptors When Creating New References

Do not manually build byte arrays or concatenate `CONSTANT_Utf8`, `CONSTANT_Class`, `NameAndType`, and `Methodref` entries to describe a method. The Class-File API provides **`ConstantPoolBuilder`**, which creates and reuses the corresponding entries from typed descriptors.

Illustrative example showing **how to describe references**, before building a full class file:

```java
import java.lang.classfile.constantpool.ConstantPoolBuilder;
import java.lang.classfile.constantpool.FieldRefEntry;
import java.lang.classfile.constantpool.MethodRefEntry;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

public class BuildSymbols {
    public static void main(String[] args) {
        ConstantPoolBuilder pool = ConstantPoolBuilder.of();

        FieldRefEntry out = pool.fieldRefEntry(
            ClassDesc.of("java.lang.System"),
            "out",
            ClassDesc.of("java.io.PrintStream")
        );

        MethodRefEntry println = pool.methodRefEntry(
            ClassDesc.of("java.io.PrintStream"),
            "println",
            MethodTypeDesc.ofDescriptor("(Ljava/lang/String;)V")
        );

        System.out.println(
            out.owner().asInternalName() + "." +
            out.name().stringValue() + " : " +
            out.typeSymbol().descriptorString()
        );
        System.out.println(
            println.owner().asInternalName() + "." +
            println.name().stringValue() + " : " +
            println.typeSymbol().descriptorString()
        );
    }
}
```

Output:

```text
java/lang/System.out : Ljava/io/PrintStream;
java/io/PrintStream.println : (Ljava/lang/String;)V
```

`ConstantPoolBuilder.of()` creates a standalone builder. Factories such as `fieldRefEntry(ClassDesc, String, ClassDesc)` and `methodRefEntry(ClassDesc, String, MethodTypeDesc)` create or reuse corresponding entries. **Creating `FieldRefEntry` and `MethodRefEntry` alone does not generate bytecode that calls the method**: producing a runnable class file also requires configuring the class, methods, instructions, stack/locals, and other required attributes.

When using `ClassFile.build(...)` or `ClassFile.transformClass(...)` to create or transform a class, the class-file builder has a corresponding `constantPool()`; normally you should let it **automatically manage constant-pool entries** from symbolic descriptors. When reusing existing entries while transforming a `ClassModel`, the API provides `ConstantPoolBuilder.of(ClassModel)` and pool-sharing options. Avoid copying an **index `#n` from a source class file** and assuming it still points to the same entry in the target class file.

## 7. Performance, Safety, and Analysis Limits

### 7.1. On-Demand Parsing

The Class-File API is designed so that models of entries read from a class file are **lazily initialized/parsed (*lazy*)**. The contents of a `PoolEntry` may not be fully decoded or validated when `parse(byte[])` returns.

If a `.class` file is corrupted, `IllegalArgumentException` or exceptions related to constant pool structure may only surface **when accessing an entry** or calling `asSymbol()`/`stringValue()`. Thus, a successful `parse` **does not mean the entire file has been validated**.

When scanning large numbers of class files:

- Access only the data actually needed; do not decode every `Utf8Entry` just to find one name.
- When filtering by name, `Utf8Entry.equalsString("target")` is preferable to decoding a `String` via `stringValue()` and then comparing, per the API guidelines.
- Handle errors **per file** and log the offending path/class so a single corrupted class file does not abort an entire batch unintentionally.
- For untrusted external data, enforce size, time, and read-scope limits; never load or execute class-file code merely for symbolic analysis.

### 7.2. Symbolic References Are Not Equivalent to Runtime Linkage

A `ClassDesc` or `MemberRefEntry` can describe a name that does not exist in the current runtime. The Class-File API reads/writes structure; **JVM class loading, resolution, verification, and access checks** are separate stages. Do not conclude from an entry's presence that a program will definitely launch on another JDK, has all required modules, or passes access controls.

Cases that make dependency analysis harder:

- **Reflection:** code holding class names in string literals may load classes at runtime without any corresponding `MethodRefEntry`.
- **Dynamic invocation:** `InvokeDynamicEntry` and the bootstrap methods table carry call-site information that differs from ordinary method invocations.
- **Generic signatures:** the `Signature` attribute stores generic info beyond type-erased field/method descriptors.
- **ABI changes:** a method keeping the same name but changing parameters or return type yields a different descriptor, leading to potential runtime linkage errors.
- **Class-file transformation:** adding or removing constant pool entries can shift indices; bytecode manipulation should let builder APIs handle references.

### 7.3. When to Use Class-File API, `javap`, or Reflection?

| Purpose | Suitable Tool |
| --- | --- |
| Quickly inspect bytecode and constant pool for learning or debugging | `javap -v Sample.class`, `javap -c Sample` |
| Scan many `.class` files in bulk for descriptors, owners, opcodes | Class-File API |
| Generate or transform class files with a typed model | Class-File API with builders and transforms |
| Inspect members **already loaded** and reflected by the runtime | Reflection (`Class`, `Method`, `Field`) |
| Evaluate compatibility/linkage on the target runtime | Compile, test, and run on the target JDK; combine with class-file analysis when needed |

Avoid depending on **internal JDK classes** (such as the ASM library shaded in `jdk.internal.*`) as they are not stable public APIs. Tools already using external libraries such as ASM can keep using maintained versions where appropriate; the Class-File API is the standard choice in JDK 24+ for many corresponding tasks.

## 8. Hands-On Exercises and Expected Results

1. **Read structure:** compile `Sample.java`, run `javap -v Sample.class`, then run `InspectPool.java`. Locate the `ClassEntry` for `java/lang/Object`, the `MethodRefEntry` for `String.length()I`, and the `FieldRefEntry` for `System.out`. Compare owner, name, and descriptor without relying on specific indices.
2. **Distinguish descriptors:** write `ClassDesc.of("java.util.List").descriptorString()` and `ClassDesc.ofDescriptor("[[I").descriptorString()`. Predict `Ljava/util/List;` and `[[I` respectively.
3. **Method descriptor:** use `MethodTypeDesc.ofDescriptor("(ILjava/lang/String;)V")`; verify `parameterCount() == 2` and `void` return type.
4. **Test overloading:** create two overloads `calculate(int)` and `calculate(long)` in one class. Confirm different method descriptors (`(I)...` vs `(J)...`) and identical method names.
5. **Analyze instructions:** place `showReferencedMembers(model)` in a utility class and inspect the `invokevirtual` instruction for `String.length` and `getstatic` for `System.out`.
6. **Evaluate errors:** try reading an arbitrary non-`.class` file, catch exceptions at the scan layer, and output a message containing the filename; never call `defineClass` or load a class solely to inspect its constant pool.

**Self-check hints:** `String` in a descriptor must be enclosed in `L...;`; `int` has code `I`; method descriptors must have parameter parentheses. `NameAndTypeEntry` does not contain an owner; `MemberRefEntry` pairs an owner with name/type. `ConstantPool.size()` is the index upper bound rather than the true entry count. `FieldRefEntry.typeSymbol()` returns `ClassDesc`, whereas `MethodRefEntry.typeSymbol()` returns `MethodTypeDesc`.

## 9. Official References for Cross-Checking

- [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484): standardized API in Java 24, goals and design.
- [Oracle JDK 24 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): how to parse, build, transform, symbolic information, lazy parsing.
- [Oracle JDK 24 — `java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html): `PoolEntry`, reading and creating entries, `ConstantPoolBuilder`, notes on UTF-8 strings and exceptions.
- [Oracle JDK 24 — `ConstantPool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html): `size()`, `iterator()`, `entryByIndex()`, and unusable indices.
- [Oracle JDK 24 — `MemberRefEntry`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/MemberRefEntry.html), [`NameAndTypeEntry`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/NameAndTypeEntry.html): owner/name/descriptor structure.
- [Oracle JDK 24 — `ClassDesc`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/constant/ClassDesc.html), [`MethodTypeDesc`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/constant/MethodTypeDesc.html): typed descriptor manipulation.
- [Oracle JDK 24 — `InvokeInstruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html) and [`FieldInstruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/FieldInstruction.html): linking bytecode instructions to member references.
- [Oracle JDK 26 — Class-File API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html): verifying presence and usage in modern JDKs.
- [Java Virtual Machine Specification — Chapter 4, Class File Format](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html): constant pool format, internal names, field/method descriptors, and symbolic references.

**Key takeaway:** `PoolEntry` stores class-file structure; `ClassDesc`/`MethodTypeDesc` provide symbolic type representations; `MemberRefEntry` binds **owner + name + descriptor**. Analyzing them with the Class-File API enables reading and transforming bytecode without manually decoding every byte or loading referenced classes.
