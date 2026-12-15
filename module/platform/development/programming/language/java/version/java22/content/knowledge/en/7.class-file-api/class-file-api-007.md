# Constant Pool, Constant Descriptors, and Symbolic References in Bytecode

The constant pool is a data table inside every Java class file. This table stores constant values and symbolic information needed by bytecode, such as class names, field names, method names, descriptors, strings, numbers, and dynamic linkage points. Instead of embedding memory addresses or object layouts at compile time, bytecode references entries in the constant pool by index. The JVM uses that information to load, resolve, and link classes, fields, methods, or call sites when needed.

The Class-File API provides a typed Java model for the constant pool. The API appeared in preview in JDK 22 through JEP 457, in a second preview in JDK 23 through JEP 466, and became an official API starting in JDK 24 through JEP 484. On JDK 24 and later, `java.lang.classfile` and `java.lang.classfile.constantpool` can be used without enabling preview. This article focuses on the current constant pool structure and how to read entries using the stable API.

## 1. Where is the constant pool in a class file?

A class file has a general structure consisting of a header, constant pool, access and superclass information, list of interfaces, fields, methods, and attributes. In the header, `constant_pool_count` indicates the upper bound of indices in the table. Valid entries start at index 1; index 0 is reserved to represent the absence of a reference.

Each constant pool entry begins with a `tag` byte indicating the entry kind, followed by structured data for that kind. Entries can reference other entries in the same table. For example, a method reference combines an entry describing the owning class with an entry holding the method's name and descriptor.

One detail of the class-file format to remember: `CONSTANT_Long` and `CONSTANT_Double` occupy two consecutive slots. The slot immediately following them cannot be used as an independent entry. Thus, constant pool indices are not a contiguous count of entries without gaps; `PoolEntry.width()` in the Class-File API tells you whether an entry occupies one or two slots.

## 2. Current groups of constant pool entries

The current class-file format defines 17 kinds of constant pool entries. They can be grouped by purpose as follows:

| Group | Entry kind | Meaning |
| --- | --- | --- |
| Text and names | `CONSTANT_Utf8` | Modified UTF-8 string used for names, descriptors, strings, and text data in the class file. |
| Numeric values | `CONSTANT_Integer`, `CONSTANT_Float`, `CONSTANT_Long`, `CONSTANT_Double` | Integer and floating-point values. `Long` and `Double` occupy two slots. |
| Types and strings | `CONSTANT_Class`, `CONSTANT_String` | Class/interface/array type references and string literals. |
| Member descriptors | `CONSTANT_NameAndType` | Name of a field or method together with its descriptor. |
| Member references | `CONSTANT_Fieldref`, `CONSTANT_Methodref`, `CONSTANT_InterfaceMethodref` | Symbolic reference to a field, class method, or interface method. |
| Method handles and method types | `CONSTANT_MethodHandle`, `CONSTANT_MethodType` | Describes a reference to a member and a method signature type. |
| Dynamic linkage | `CONSTANT_Dynamic`, `CONSTANT_InvokeDynamic` | Constant or call site produced via a bootstrap method. |
| Modules | `CONSTANT_Module`, `CONSTANT_Package` | Module and package names in class files containing module information. |

All of these entry kinds still appear in modern Java class files. Some kinds were added in later Java releases: method handle, method type, and invoke dynamic since Java 7; module and package since Java 9; dynamic constant since Java 11. When reading older class files, not every entry kind can appear because each kind is only valid from the class-file version that defined it.

`CONSTANT_Utf8` uses Modified UTF-8 per the class-file specification, not standard UTF-8 typically used when reading text files in applications. Therefore, when parsing a class file, let the Class-File API decode this entry instead of reading raw bytes and assuming an encoding.

## 3. Constant values and type descriptors

Not every entry in the constant pool is a value to be pushed directly onto the operand stack. Some entries are descriptors or building blocks for the JVM to look up a class or member. Three cases can be distinguished:

- **Loadable values:** numbers, strings, class literals, method handles, method types, and dynamic constants can be loaded by bytecode for use.
- **Symbolic descriptors:** class names, member names, descriptors, and references to other members; they help the JVM resolve linkages.
- **Bootstrap information:** method handles and accompanying arguments in `BootstrapMethods` used to produce dynamic constants or call sites.

For example, the Java statements:

```java
String label = "ready";
int retryLimit = 3;
long timeout = 30_000L;
```

may cause the compiler to place entries representing the string and numbers into the constant pool. A string literal is represented by `CONSTANT_String` pointing to `CONSTANT_Utf8`. For numbers, the compiler may embed constants directly in instructions such as `iconst_3`, `bipush`, or `sipush`, or use a numeric entry in the constant pool and load it with `ldc`/`ldc_w`. `long` and `double` do not have many directly embedded forms; aside from `lconst_0`, `lconst_1`, `dconst_0`, and `dconst_1`, other values are typically loaded with `ldc2_w`.

Class literals such as `String.class` are also represented by a `CONSTANT_Class` and can be loaded with `ldc`. `CONSTANT_Class` is not only for class literals; it is also used as a reference type in instructions such as `new`, `checkcast`, `instanceof`, and in member references.

## 4. Symbolic references: class, member, name, and descriptor

A symbolic reference describes a member by its identity rather than containing a direct pointer to memory or machine code. For member references, the constant pool typically combines two components:

```text
Fieldref / Methodref / InterfaceMethodref
    ├── ClassEntry: owning class or interface
    └── NameAndTypeEntry
          ├── Utf8Entry: member name
          └── Utf8Entry: descriptor
```

For example, a method reference can be understood as:

```text
java/io/PrintStream.println:(Ljava/lang/String;)V
```

It identifies the owning class `java/io/PrintStream`, the method name `println`, and the descriptor `(Ljava/lang/String;)V`. The descriptor states that the method accepts a `String` and returns `void`. The JVM uses this information during resolution to locate the matching member according to JVM rules, access control, and class loaders.

### Field and method descriptors

A descriptor is the class-file-level type representation. Common notations:

| Java Type | Descriptor |
| --- | --- |
| `boolean` | `Z` |
| `byte` | `B` |
| `char` | `C` |
| `short` | `S` |
| `int` | `I` |
| `float` | `F` |
| `long` | `J` |
| `double` | `D` |
| `String` | `Ljava/lang/String;` |
| `int[]` | `[I` |
| `String[][]` | `[[Ljava/lang/String;` |

A method descriptor has the form `(parameters...)return-type`. For example:

```text
(Ljava/lang/String;I)Z
```

means the method takes `String` and `int` and returns `boolean`. For constructors, the name in the constant pool is `<init>` and the descriptor still describes the parameters along with return type `V`.

### Three kinds of member references

| Entry | References | Common bytecode |
| --- | --- | --- |
| `Fieldref` | Field of a class or a type described as a class | `getfield`, `putfield`, `getstatic`, `putstatic` |
| `Methodref` | Method of a class | `invokevirtual`, `invokestatic`, `invokespecial` according to the corresponding rules |
| `InterfaceMethodref` | Method of an interface | `invokeinterface`; some forms of `invokestatic` or `invokespecial` on interfaces can also reference this kind |

For example, `getstatic` does not embed the field name directly as text. Its operand is an index to a `Fieldref`. From this entry, the JVM determines the owning class, field name, and descriptor, and then performs resolution. Similarly, `invokevirtual` uses a symbolic reference to a method; choosing the final implementation is also subject to dynamic dispatch based on the receiver's actual class.

## 5. MethodHandle, MethodType, and dynamic linkage

`CONSTANT_MethodHandle` describes a handle to a field or method. It contains a reference kind, indicating how to access or invoke the member, together with a reference to an appropriate `Fieldref`, `Methodref`, or `InterfaceMethodref`. `CONSTANT_MethodType` stores a method descriptor and is represented in the API by `MethodTypeDesc`.

These two entry kinds form the foundation for mechanisms such as `java.lang.invoke` and bootstrap methods. They also appear in class files generated by the compiler for lambda expressions, method references, and constructs requiring flexible call sites.

### CONSTANT_Dynamic and CONSTANT_InvokeDynamic

`CONSTANT_Dynamic` and `CONSTANT_InvokeDynamic` do not pre-store a final value or fixed call target the way ordinary constants do. They reference a bootstrap method in the `BootstrapMethods` attribute and a `NameAndType`:

- `CONSTANT_Dynamic` represents a constant computed when the JVM resolves the entry, according to a field descriptor.
- `CONSTANT_InvokeDynamic` represents a call site created when the JVM resolves the entry, according to a method descriptor.

For example, lambda expressions are typically represented by the compiler using `invokedynamic` combined with a bootstrap method such as `LambdaMetafactory`. String concatenation in modern class files can also use `invokedynamic` and a corresponding bootstrap method. These are compiler and class-file implementation details; you should not rely on a fixed bytecode sequence to recognize every lambda or string concatenation.

With `CONSTANT_Dynamic`, the `ldc` instruction can trigger resolution and push the bootstrapped value onto the stack. With `CONSTANT_InvokeDynamic`, the `invokedynamic` instruction uses the call site linked by the bootstrap to perform the call. Therefore, when reading the constant pool, also inspect the bootstrap methods table to fully understand dynamic references.

## 6. Reading the constant pool with the Class-File API

The official Class-File API from JDK 24 lives in the `java.base` module, packages `java.lang.classfile` and `java.lang.classfile.constantpool`. `ClassFile.parse(byte[])` parses a byte array into a `ClassModel`; `ClassModel.constantPool()` provides a read-only view of the constant pool.

The following example reads a `.class` file, traverses the entries, and prints key symbolic information:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.ConstantPool;
import java.lang.classfile.constantpool.MemberRefEntry;
import java.lang.classfile.constantpool.NameAndTypeEntry;
import java.lang.classfile.constantpool.PoolEntry;
import java.lang.classfile.constantpool.StringEntry;
import java.lang.classfile.constantpool.Utf8Entry;
import java.nio.file.Files;
import java.nio.file.Path;

public class ConstantPoolInspector {
    public static void main(String[] args) throws IOException {
        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        ClassModel classModel = ClassFile.of().parse(bytes);
        ConstantPool constantPool = classModel.constantPool();

        System.out.println("Class: " + classModel.thisClass().asInternalName());

        for (PoolEntry entry : constantPool) {
            String detail = describe(entry);
            System.out.printf("#%-4d tag=%-2d width=%d %s%n",
                    entry.index(), entry.tag(), entry.width(), detail);
        }
    }

    private static String describe(PoolEntry entry) {
        if (entry instanceof Utf8Entry utf8) {
            return "UTF8 " + utf8.stringValue();
        }
        if (entry instanceof StringEntry stringEntry) {
            return "STRING " + stringEntry.stringValue();
        }
        if (entry instanceof ClassEntry classEntry) {
            return "CLASS " + classEntry.asInternalName();
        }
        if (entry instanceof NameAndTypeEntry nameAndType) {
            return "NAME_AND_TYPE " + nameAndType.name().stringValue()
                    + " : " + nameAndType.type().stringValue();
        }
        if (entry instanceof MemberRefEntry memberRef) {
            return "MEMBER_REF " + memberRef.owner().asInternalName()
                    + "." + memberRef.name().stringValue()
                    + " : " + memberRef.type().stringValue();
        }
        return "tag=" + entry.tag();
    }
}
```

Run the example on JDK 24 or later with the path to a class file:

```bash
javac ConstantPoolInspector.java
java ConstantPoolInspector path/to/Example.class
```

`PoolEntry.index()` is the index in the constant pool, `tag()` is the tag per the class-file format, and `width()` is the number of slots the entry occupies. `Utf8Entry.stringValue()` returns the decoded content. `ClassEntry.asInternalName()` returns the class name in internal form, such as `java/lang/String`. `MemberRefEntry` allows inspecting the owning class, member name, and descriptor.

The constant pool is read lazily: entry contents are only expanded when needed. Therefore, errors from invalid class-file data may surface when accessing an entry rather than immediately at the `parse` call. When only text comparison is needed, the API provides methods such as `Utf8Entry.equalsString(String)` to avoid unnecessary conversion of the entire entry to a `String`.

### Accessing by index

When a bytecode operand supplies a constant pool index, `entryByIndex` can be used to retrieve the entry. If the expected entry kind is known in advance, the overload taking a `Class<T>` parameter performs a type check:

```java
var pool = classModel.constantPool();
PoolEntry entry = pool.entryByIndex(12);

// When index 12 is known to be a method reference:
var methodRef = pool.entryByIndex(12,
        java.lang.classfile.constantpool.MethodRefEntry.class);
System.out.println(methodRef.owner().asInternalName());
System.out.println(methodRef.name().stringValue());
System.out.println(methodRef.type().stringValue());
```

Index `12` here is just an example. Actual indices must come from bytecode operands or previously read entries. Index 0, out-of-bounds indices, or the unused slot after a `LongEntry`/`DoubleEntry` are invalid. Do not assume an index always refers to the same entry across different compilations.

## 7. Building and transforming the constant pool with the API

When creating class files, in most cases you do not need to manually add individual entries or compute indices. Class-File API builders accept symbolic information such as `ClassDesc`, `MethodTypeDesc`, names, and descriptors; `ConstantPoolBuilder` automatically creates or reuses appropriate entries.

`ConstantPoolBuilder` provides read and write access to the constant pool under construction. Adding entries is append-only and idempotent: new indices increase monotonically, while a call to create an equivalent entry may return an existing entry. When transforming a class file, the API also has a mechanism to share the constant pool from the original class to reuse data and avoid unnecessary copying.

Prefer factory methods that accept typed symbolic information instead of manually assembling `Utf8Entry`, `ClassEntry`, and `NameAndTypeEntry`. This lets the API validate types and descriptors while avoiding errors from referencing wrong indices. Work directly with low-level entries only when reading for class-file analysis or when explicit control over constant pool structure is truly required.

An important principle when transforming is not to treat constant pool indices as stable identifiers. Builders may add, reuse, or convert equivalent entries; the generated class file may have different indices from the input while preserving semantics. Reference entries through API objects or symbolic descriptors; do not hard-code indices in application logic.

## 8. Precautions when analyzing bytecode

1. **Do not confuse UTF-8 with string literals.** A `Utf8Entry` can be a class name, field name, descriptor, attribute text, or the backing content for a `StringEntry`; not every UTF8 entry is a Java string loaded at runtime.
2. **Do not confuse symbolic references with object references.** `Fieldref` and `Methodref` describe members to be resolved; they do not contain instance addresses or native code addresses.
3. **Do not assume contiguous indices.** `Long` and `Double` occupy two slots; the subsequent index is left unused. Index 0 is also invalid.
4. **Read descriptors together with the owner.** A name like `get` or `valueOf` is not enough to identify a method; both the owning class and the method descriptor are needed.
5. **Follow bootstrap methods when encountering dynamic entries.** `Dynamic` and `InvokeDynamic` cannot be fully understood from `NameAndType` alone; you must inspect the bootstrap method table and arguments.
6. **Do not assume stable ordering or indices after transformation.** Use the Class-File API and typed entries instead of manual byte-offset manipulation when there is no special reason to do so.
7. **Handle untrusted class files carefully.** Parsing may uncover structural errors incrementally during lazy access. Analysis tools should handle exceptions and resource limits when reading input files of unknown origin.

The constant pool is the linking layer between bytecode and Java entities described by names and descriptors. Understanding entry structures and symbolic reference relationships helps with reading bytecode, analyzing dependencies, building inspection tools, or transforming class files. For modern applications, the Class-File API from JDK 24 onward is a typed and safer approach than manually parsing class-file bytes.

## References

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview in JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — second preview in JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — finalized API in JDK 24.
- [Class-File API, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html) — model for parsing, building, and transforming class files.
- [ConstantPool, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html) — reading the constant pool by index.
- [PoolEntry, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/constantpool/PoolEntry.html) — entry tag, index, and width.
- [Constant pool package, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html) — entry types and reading/writing the constant pool.
- [JVM Specification, Chapter 4: The class File Format](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html) — constant pool format and class-file structures.
