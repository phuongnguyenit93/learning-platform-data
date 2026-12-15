# Relationship Among Class Files, the Constant Pool, Descriptors, and Instructions

A `.class` file is the binary representation that the Java Virtual Machine (JVM) reads to load, link, verify, and execute a class, interface, or module. Inside the file, four components are closely interconnected: the **class file** holds the overall structure; the **constant pool** stores constants and symbolic references; **descriptors** specify the types of fields and methods; and **instructions** are bytecode operations that use those references to manipulate the operand stack, local variables, and objects.

This lesson uses the Java SE 27 JVM Specification and the current JDK 27 APIs. JDK 27 is the latest GA release at the time of writing; class files produced by JDK 27 have major version **71**. JDK 28 is still in Early Access, so it is not used as a release compatibility baseline. The Class-File API in `java.lang.classfile` has been stable since JDK 24 under JEP 484; enabling preview is not needed when reading class files with this API.

## 1. A Class File Is a Structured Binary Format

A `.class` file is not a textual copy of Java code. It is a byte stream structured according to the JVM Specification. Multi-byte values are stored in **big-endian** order: the most significant byte comes first.

Common numeric types in the specification:

- `u1`: 1-byte unsigned integer.
- `u2`: 2-byte unsigned integer.
- `u4`: 4-byte unsigned integer.

General structure of a class file:

~~~text
ClassFile {
    u4             magic;
    u2             minor_version;
    u2             major_version;
    u2             constant_pool_count;
    cp_info        constant_pool[constant_pool_count - 1];
    u2             access_flags;
    u2             this_class;
    u2             super_class;
    u2             interfaces_count;
    u2             interfaces[interfaces_count];
    u2             fields_count;
    field_info     fields[fields_count];
    u2             methods_count;
    method_info    methods[methods_count];
    u2             attributes_count;
    attribute_info attributes[attributes_count];
}
~~~

| Component | Role |
|---|---|
| `magic` | Format identifier, always `0xCAFEBABE` |
| `minor_version`, `major_version` | Class file format version |
| `constant_pool` | Table of constants, type names, member names, descriptors, and symbolic references |
| `access_flags` | Flags describing access permissions and properties of the class/interface |
| `this_class`, `super_class` | Constant pool indices describing the current class and superclass |
| `interfaces` | Direct interfaces implemented by the class |
| `fields` | Descriptions of fields declared in the class |
| `methods` | Descriptions of methods declared in the class |
| `attributes` | Additional metadata for the class, fields, methods, or code |

The first four bytes are always the magic number `CAFEBABE`. The JVM uses the major/minor version pair to determine the class file format and corresponding rules. The major version generally increments with each Java release:

| Java release | Class file major version |
|---|---:|
| Java 21 | 65 |
| Java 22 | 66 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

For class files from major version 56 onward, the minor version is normally `0`. The value `65535` indicates that the class file depends on preview features of that specific Java release. A preview class file must run on a JVM of that exact release with preview enabled; a preview class file from an older release does not become valid for a newer release simply by enabling preview.

### Overall Relationship Diagram

~~~mermaid
flowchart TD
    A["Class file"] --> B["Class metadata"]
    A --> C["Constant pool"]
    A --> D["Field_info and method_info"]
    D --> E["Descriptor"]
    D --> F["Attributes"]
    F --> G["Code attribute"]
    G --> H["Bytecode instructions"]
    H --> C
    C --> I["Class / field / method names / constants"]
    E --> C
    H --> J["Operand stack and local variables"]
~~~

The diagram shows that instructions do not embed full field names, method names, or data types as repeated strings. Instead, instructions typically reference the constant pool; entries in the constant pool connect names and descriptors to the corresponding class or member.

## 2. The Constant Pool: Where Referenced Information Lives

The constant pool is a table of entries indexed from **1** to `constant_pool_count - 1`. Index `0` is invalid. Each entry begins with a 1-byte `tag` identifying the type of information stored; the remainder depends on the tag.

JVM instructions use symbolic references in the constant pool rather than depending on the runtime memory layout of classes, objects, or arrays.

### Common Entry Types

The current JVM Specification defines 17 constant pool entry kinds:

| Entry Type | Contents |
|---|---|
| `CONSTANT_Utf8` | Names, descriptors, attribute names, and metadata strings |
| `CONSTANT_Integer`, `CONSTANT_Float` | 32-bit integer and floating-point constants |
| `CONSTANT_Long`, `CONSTANT_Double` | 64-bit integer and floating-point constants |
| `CONSTANT_Class` | Class/interface name or array type descriptor |
| `CONSTANT_String` | String literal constant |
| `CONSTANT_Fieldref` | Symbolic reference to a field |
| `CONSTANT_Methodref` | Symbolic reference to a class method |
| `CONSTANT_InterfaceMethodref` | Symbolic reference to an interface method |
| `CONSTANT_NameAndType` | Pair of member name and descriptor |
| `CONSTANT_MethodHandle` | Method handle |
| `CONSTANT_MethodType` | Method descriptor used for method handles and dynamic invocation |
| `CONSTANT_Dynamic` | Dynamically computed constant via a bootstrap method |
| `CONSTANT_InvokeDynamic` | Dynamically linked call site via a bootstrap method |
| `CONSTANT_Module` | Module name |
| `CONSTANT_Package` | Package name |

Entries often reference other entries. For example:

- `CONSTANT_Class` references a `CONSTANT_Utf8` containing the class's internal name.
- `CONSTANT_Fieldref` contains a `class_index` and a `name_and_type_index`.
- `CONSTANT_Methodref` also contains a class and a name-and-type, but its descriptor must be a method descriptor.
- `CONSTANT_NameAndType` links a member's name with its descriptor.

### Example: A Field Reference

Suppose a class has a field:

~~~java
private int value;
~~~

A portion of the constant pool can represent the symbolic link as follows:

~~~text
CONSTANT_Fieldref
    class_index
        -> CONSTANT_Class
            -> "demo/Meter"
    name_and_type_index
        -> CONSTANT_NameAndType
            name       -> "value"
            descriptor -> "I"
~~~

`CONSTANT_Fieldref` does not contain the memory address of the field. It describes which field is referenced by owning class, name, and descriptor. The JVM resolves this reference during linking/resolution when needed.

### Two Caveats When Reading the Constant Pool

**Long and double indices occupy two slots.** A `CONSTANT_Long` or `CONSTANT_Double` entry occupies two positions in the constant pool index table; the immediately following position cannot be used as an independent entry. Therefore, do not assume every consecutive index corresponds to a readable entry.

**`CONSTANT_Utf8` uses Modified UTF-8.** Strings in the constant pool use the Modified UTF-8 variant defined by the JVM Specification, which cannot always be interpreted directly by a standard UTF-8 decoder. Do not parse the bytes of this entry manually assuming standard UTF-8.

## 3. Descriptors: How Class Files Describe Data Types

A descriptor is a string describing the type of a field or method. Descriptors are stored as strings in the constant pool, typically via `CONSTANT_Utf8`.

A descriptor is not the field name or method name. `CONSTANT_NameAndType` stores the name and descriptor as two separate parts.

### Field Descriptors

A field descriptor represents the type of a field. Basic notations:

| Descriptor | Java Type |
|---|---|
| `B` | `byte` |
| `C` | `char` |
| `D` | `double` |
| `F` | `float` |
| `I` | `int` |
| `J` | `long` |
| `S` | `short` |
| `Z` | `boolean` |
| `Lpkg/Type;` | Reference type |
| `[T` | Array of the type with descriptor `T` |

Examples:

| Java Declaration Type | Field Descriptor |
|---|---|
| `int` | `I` |
| `long` | `J` |
| `String` | `Ljava/lang/String;` |
| `int[]` | `[I` |
| `String[]` | `[Ljava/lang/String;` |
| `String[][]` | `[[Ljava/lang/String;` |

Class names in descriptors use internal form: dots between packages and classes are replaced with forward slashes. For example, `java.lang.String` becomes `java/lang/String`.

### Method Descriptors

A method descriptor has the structure:

~~~text
(ParameterDescriptor*)ReturnDescriptor
~~~

The list of parameter descriptors is enclosed in parentheses. The return descriptor immediately follows the closing parenthesis. If the method returns void, the return descriptor is `V`.

Examples:

| Java Signature | Method Descriptor |
|---|---|
| `void run()` | `()V` |
| `int size()` | `()I` |
| `boolean contains(String value)` | `(Ljava/lang/String;)Z` |
| `long add(int a, long b)` | `(IJ)J` |
| `String format(String name, int count)` | `(Ljava/lang/String;I)Ljava/lang/String;` |

For instance methods, the `this` reference is passed implicitly during method invocation and **does not appear in the method descriptor**. Descriptors describe only the declared parameters and return type.

For example, the method:

~~~java
public int add(int delta) {
    return value + delta;
}
~~~

has the descriptor `(I)I`: it takes an `int` and returns an `int`.

### A Descriptor Is Not a Generic Signature

Java generics undergo type erasure when representing methods/fields in descriptors. Generic metadata can be stored separately in the `Signature` attribute.

For example:

~~~java
private List<String> names;
~~~

The field's descriptor is:

~~~text
Ljava/util/List;
~~~

The generic signature can additionally represent the type argument:

~~~text
Ljava/util/List<Ljava/lang/String;>;
~~~

Therefore, when reading descriptors, you cannot deduce full generic type arguments from the descriptor string alone. Check the `Signature` attribute if you need the generic information stored in the class file.

## 4. Instructions: Bytecode Using the Constant Pool and Descriptors

An instruction is a JVM operation stored in `code[]` inside a method's `Code` attribute. Each instruction has an opcode and may have operands.

Some instruction groups:

| Group | Examples | Role |
|---|---|---|
| Load/store | `aload`, `iload`, `astore`, `istore` | Read/write local variables |
| Constant | `iconst_1`, `bipush`, `ldc` | Push constants onto the operand stack |
| Field access | `getfield`, `putfield`, `getstatic`, `putstatic` | Read/write fields |
| Invocation | `invokevirtual`, `invokespecial`, `invokestatic`, `invokeinterface`, `invokedynamic` | Invoke a method or call site |
| Arithmetic | `iadd`, `isub`, `imul`, `idiv` | Arithmetic computation |
| Branch | `ifeq`, `if_icmpge`, `goto`, `tableswitch` | Control execution flow |
| Return | `ireturn`, `areturn`, `return` | Return a result or exit a method |

Instructions can reference the constant pool in several ways:

- `ldc` can load a constant from the constant pool.
- `getfield` and `putfield` use a field reference, typically `CONSTANT_Fieldref`.
- `invokevirtual`, `invokestatic`, and `invokespecial` use a method reference.
- `invokeinterface` uses an interface method reference.
- `invokedynamic` uses `CONSTANT_InvokeDynamic` to describe a dynamically linked call site.

Branch instructions typically use relative offsets to identify the target instruction. Some instructions take a local variable index or an immediate value as an operand. Therefore, bytecode is a structured sequence of instructions with byte offsets, not a list of Java statements.

### Instructions Operate on the Operand Stack

Each time a method is invoked, the JVM creates a frame containing a local variable array and an operand stack. Instructions pop operands from the stack, perform an operation, and push the result back onto the stack.

For example, the snippet:

~~~java
int result = left + right;
~~~

can compile to a sequence of instructions of the form:

~~~text
iload_1
iload_2
iadd
istore_3
~~~

Meaning:

1. `iload_1` pushes the local variable at slot 1 onto the operand stack.
2. `iload_2` pushes the local variable at slot 2 onto the operand stack.
3. `iadd` pops two `int` values from the stack, adds them, and pushes the result back.
4. `istore_3` pops the result from the stack and stores it in local slot 3.

Actual slot indices depend on the method, parameters, local variables, and how the compiler allocates local variables. `long` and `double` occupy two slots in the local variable array.

## 5. End-to-End Example: From Java Source to Class File

Create a simple class to see the relationship among field descriptors, method descriptors, constant pool references, and bytecode.

~~~java
package demo;

public final class Meter {
    private int value;

    public Meter(int value) {
        this.value = value;
    }

    public int add(int delta) {
        value += delta;
        return value;
    }
}
~~~

Compile with JDK 27:

~~~shell
javac --release 27 -d out src/demo/Meter.java
~~~

Use `javap` to inspect the structure and bytecode:

~~~shell
javap -classpath out -p -s -c -v demo.Meter
~~~

Options:

- `-p`: show non-public members as well.
- `-s`: show field and method descriptors.
- `-c`: show bytecode instructions.
- `-v`: show verbose information, including the constant pool and attributes.

Part of the constructor's disassembly might look like:

~~~text
public demo.Meter(int);
  descriptor: (I)V
  Code:
     0: aload_0
     1: invokespecial #1
     4: aload_0
     5: iload_1
     6: putfield      #7
     9: return
~~~

And the `add` method might look like:

~~~text
public int add(int);
  descriptor: (I)I
  Code:
     0: aload_0
     1: dup
     2: getfield      #7
     5: iload_1
     6: iadd
     7: putfield      #7
    10: aload_0
    11: getfield      #7
    14: ireturn
~~~

Specific constant pool indices and offsets depend on the compiler, compiler version, debug information, and components included in the class file. When reading actual output, use the entries shown in the `Constant pool` section of that same `javap` invocation.

Key links can be interpreted as follows:

| Instruction | Constant Pool Entry | Related Descriptor |
|---|---|---|
| `invokespecial` in constructor | `CONSTANT_Methodref` to `java/lang/Object.<init>` | `()V` |
| `putfield` | `CONSTANT_Fieldref` to `demo/Meter.value` | `I` |
| `getfield` | Same field reference `demo/Meter.value` | `I` |
| `iadd` | No constant pool entry needed | Two `int` operands on the stack |
| `ireturn` | No constant pool entry needed | Method descriptor returns `I` |

Reading each instruction alongside the constant pool reveals the relationships:

1. Descriptor `(I)I` states that method `add` accepts and returns an `int`.
2. `aload_0` pushes the current object reference onto the stack.
3. `getfield` uses the field reference in the constant pool; descriptor `I` tells the JVM the type of the value being read.
4. `iload_1` loads the `delta` parameter from a local slot.
5. `iadd` computes the sum on the operand stack.
6. `putfield` reuses the field reference to write the `int` value back to the object.
7. `ireturn` returns an `int` matching the method's descriptor.

The example shows that descriptors are type information shared between member declarations and instruction references. The constant pool holds symbolic links, while instructions determine what operations are performed on those values.

## 6. The `Code` Attribute and Related Metadata

A method's bytecode resides in the `Code` attribute belonging to `method_info`. A `Code` attribute contains:

| Component | Meaning |
|---|---|
| `max_stack` | Maximum depth of the operand stack in the method |
| `max_locals` | Number of local variable slots allocated for the method |
| `code_length`, `code[]` | Length and sequence of bytecode instructions |
| `exception_table` | `try`/`catch` regions and handler positions |
| `attributes` | Additional code metadata |

`abstract` or `native` methods have no `Code` attribute. Regular methods with a bytecode body must have exactly one `Code` attribute.

Other attributes also provide essential information when analyzing class files:

- `StackMapTable`: stack map frames used in bytecode verification.
- `LineNumberTable`: mapping from bytecode offsets to source line numbers for debugging.
- `LocalVariableTable`: names and scopes of local variables if the compiler recorded debug information.
- `Signature`: generic signature information.
- `Exceptions`: checked exceptions declared on a method.
- `RuntimeVisibleAnnotations` and `RuntimeInvisibleAnnotations`: annotations stored in the class file.
- `BootstrapMethods`: bootstrap methods used by `CONSTANT_Dynamic` and `CONSTANT_InvokeDynamic`.
- `Record`, `PermittedSubclasses`, and `Module`: metadata for records, sealed classes, and modules.

Not all metadata is required to be present in every class file. For example, local variable names are usually present only when the compiler is configured to emit debug information; do not assume source variable names always appear in bytecode.

## 7. `invokedynamic` and Modern Dynamic References

The constant pool stores more than static class, field, method names, and constants. The current format also includes:

- `CONSTANT_MethodHandle` and `CONSTANT_MethodType` to describe method handles and method types.
- `CONSTANT_Dynamic` to represent a constant computed via a bootstrap method.
- `CONSTANT_InvokeDynamic` to represent a dynamically linked call site.

`invokedynamic` allows the JVM to link a call site through a bootstrap method described in the `BootstrapMethods` attribute. This mechanism is used in modern language and compiler features such as lambda expressions and string concatenation.

Remember when reading bytecode: a Java expression that looks like a normal method call may compile to `invokedynamic`. Not all behavior is represented by `invokevirtual` or `invokestatic`.

Do not infer source-code semantics solely from opcode names. Trace the entry in the constant pool, descriptor, bootstrap method, and associated arguments.

## 8. Reading Class Files with the Current Class-File API

Since JDK 24, `java.lang.classfile` is the standard API for parsing, inspecting models, transforming, and generating class files. This API was a preview in JDK 22 and JDK 23, and was finalized under JEP 484 in JDK 24. On JDK 27, it can be used directly without enabling preview.

Example reading a class file with `ClassFile.parse(Path)`:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ReadMeterClass {

    public static void main(String[] args) throws Exception {
        ClassFile classFile = ClassFile.of();
        ClassModel model =
                classFile.parse(Path.of("out/demo/Meter.class"));

        System.out.println("Class: "
                + model.thisClass().asInternalName());

        System.out.printf("Class version: %d.%d%n",
                model.majorVersion(),
                model.minorVersion());

        System.out.println("Fields:");
        model.fields().forEach(field ->
                System.out.printf("  %s : %s%n",
                        field.fieldName().stringValue(),
                        field.fieldType().stringValue())
        );

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());

            method.code().ifPresent(code ->
                    code.forEach(element ->
                            System.out.println("    " + element)
                    )
            );
        }

        System.out.println("Constant pool:");
        model.constantPool().forEach(entry ->
                System.out.printf("  #%d tag=%d %s%n",
                        entry.index(),
                        entry.tag(),
                        entry)
        );
    }
}
~~~

The API models the components of a class file:

| API Model | Class-File Component |
|---|---|
| `ClassModel` | The entire class file |
| `FieldModel` | A field |
| `MethodModel` | A method |
| `CodeModel` | A method's `Code` attribute |
| `Instruction` | A bytecode instruction |
| `ConstantPool` | Entries in the constant pool |
| `ClassEntry`, `FieldRefEntry`, `MethodRefEntry` | Symbolic references in the constant pool |

`ClassModel` is an immutable model of the class file. `MethodModel.code()` returns `Optional<CodeModel>` because abstract or native methods have no code body. `CodeModel` allows traversing `CodeElement`s in the exact order they appear in the code model. The constant pool is read on demand; accessors may detect invalid data when an entry is first accessed.

The constant pool traversal example above uses the iterator provided by the API. This automatically skips unused slots, such as the second slot of a `long` or `double`, avoiding the mistake of treating every numeric index as an independent entry.

### When to Use `javap` vs. the Class-File API?

| Need | Suitable Tool |
|---|---|
| Quick inspection of descriptors, constant pool, attributes, and bytecode | `javap -v -c -s` |
| Writing a tool to analyze multiple class files | `ClassFile.parse` and `ClassModel` |
| Finding methods by name/flags and reading descriptors | `ClassModel.methods()`, `MethodModel` |
| Programmatically traversing instructions | `MethodModel.code()` and `CodeModel` |
| Reading field/method references or bootstrap metadata | `ConstantPool` and entries in `java.lang.classfile.constantpool` |
| Checking bytecode before further processing | `ClassFile.verify(...)` |

If you only need to inspect information for debugging, `javap` is usually faster and easier to use. When you need to build an analyzer, transformer, or class-file validation tool, the Class-File API avoids writing a custom binary parser and managing constant pool structures manually.

## 9. Distinguishing Format Checking, Verification, and Resolution

A class file that is valid at the byte level does not guarantee that every reference in it can be successfully used at runtime.

| Phase | What It Checks | Example Errors |
|---|---|---|
| Format checking | Magic number, version, table structures, constant pool indices, attribute lengths, and descriptor syntax | Index pointing outside the constant pool, truncated file, malformed descriptor |
| Bytecode verification | Instruction structure, types on the operand stack, local variables, branch targets, and stack maps | Incompatible stack types at a merge point, instruction operating on the wrong type |
| Resolution/linking | Resolving symbolic references to actual classes, fields, or methods, and enforcing access rules | Referenced method not found or illegal member access |
| Execution | Executing instructions in the runtime context | Exceptions from program logic, data errors, or failures from invoked services |

Format checking only ensures that references and descriptors have valid shapes. It does not verify that a mentioned field or method actually exists in the specified class. Deeper checks occur during verification and resolution.

`StackMapTable` assists the bytecode verifier by describing the type state of local variables and the operand stack at corresponding offsets. It is not a copy of source code or a list of instructions; it is metadata supporting bytecode safety verification.

## 10. Common Mistakes When Reading Class Files

- **Confusing a constant pool index with a byte offset in the file:** an index is a logical table index; you cannot use an index directly as a byte offset because entries have varying lengths.
- **Assuming the constant pool starts at index 0:** index 0 is invalid; entries start at 1.
- **Ignoring slots of `long` and `double`:** these two entry kinds occupy two slots, leaving the next slot unused.
- **Confusing descriptors with generic signatures:** descriptors reflect types after type erasure; generic metadata may reside in the `Signature` attribute.
- **Assuming method descriptors include `this`:** the receiver of an instance method is passed implicitly and does not appear in the descriptor.
- **Confusing internal class names with Java source names:** class names in the constant pool use `/`, such as `java/lang/String`.
- **Assuming all source variable names exist in the class file:** `LocalVariableTable` is a debug attribute and may not be generated.
- **Assuming all method calls are `invokevirtual`:** constructors, static methods, interface methods, and dynamic call sites have dedicated instructions.
- **Assuming format checking confirms member existence:** format checking only checks structure and symbolic reference well-formedness; resolution performs the deeper linking step.
- **Manually parsing bytecode assuming fixed instruction lengths:** instructions have varying operand lengths; some switch instructions also include offset-dependent padding.

## 11. Workflow for Reading a Class File

You can apply the following sequence when analyzing an unfamiliar class file or investigating compatibility errors:

1. Identify the file source and target runtime; check major/minor versions.
2. Use `javap -v -c -s -p` to view the class structure, constant pool, descriptors, and instructions.
3. Identify the class name, superclass, interfaces, access flags, fields, and methods.
4. For each field/method, read its `name_index` and corresponding descriptor.
5. For instructions with constant pool operands, follow the entries to determine the class, member, name, and descriptor.
6. Inspect the `Code` attribute, exception table, `StackMapTable`, and debug attributes as needed.
7. Distinguish format errors, verification errors, and resolution errors before concluding the root cause.
8. If automation is needed, use the Class-File API stabilized in JDK 24 rather than relying on the JDK 22/23 preview APIs.

## 12. Review Checklist

- [ ] Correctly identified major/minor versions and whether the runtime supports that format.
- [ ] Understood the magic number, `ClassFile` structure, and role of the constant pool.
- [ ] Read constant pool entries by tag and traced chained references across entries.
- [ ] Accurately recognized field descriptors and method descriptors.
- [ ] Distinguished descriptors from the generic `Signature` attribute.
- [ ] Traced instruction operands back to the constant pool, local slots, or branch offsets.
- [ ] Understood the `Code` attribute, operand stack, local variables, and `StackMapTable`.
- [ ] Distinguished format checking, verification, and resolution.
- [ ] Used `javap` for manual inspection and the stable Class-File API for automated reading tools.
- [ ] Avoided relying on JDK 22/23 preview APIs for new code.

## References

- [Java Virtual Machine Specification — Java SE 27, Chapter 4: The class File Format](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html)
- [Java Virtual Machine Specification — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/index.html)
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html)
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html)
- [ConstantPool — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html)
- [JEP 457 — Class-File API (Preview)](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484)
