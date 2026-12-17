# Constant Pool, Class Names, Fields, Methods, and Descriptors

A `.class` file does not contain only bytecode instructions. It also stores class names, field names, method names, data types, string constants, and symbolic references to other components. Most of this information is organized in the **constant pool**. Bytecode and many class file attributes reference entries in this table by index.

When reading a class file, you must distinguish three things that frequently appear side by side:

- **Name:** identifier of a class, field, or method, such as `com/example/Order`, `total`, `calculate`.
- **Descriptor:** representation of a field's data type or a method's type signature in JVM syntax, such as `J`, `Ljava/lang/String;`, `(ID)Z`.
- **Constant pool entry:** a table entry storing a name, descriptor, or link to a class/field/method, such as `CONSTANT_Fieldref` or `CONSTANT_Methodref`.

These three concepts are fundamental to understanding how the JVM links bytecode with actual classes and members. They also help in reading `javap -v` output and explaining `NoSuchFieldError`, `NoSuchMethodError`, `IncompatibleClassChangeError`, and many other linkage errors.

## 1. What Does a Class File Store?

A class file is a structured binary format defined by the Java Virtual Machine Specification. A typical class file contains these main sections:

1. Magic number `0xCAFEBABE`.
2. Class file version: minor version and major version.
3. Constant pool.
4. Access flags and information about the current class, superclass, and interfaces.
5. List of fields.
6. List of methods.
7. Attributes of the class, fields, methods, or code.

Simplified diagram:

~~~mermaid
flowchart TD
    A["Class file"] --> B["Magic + version"]
    B --> C["Constant pool"]
    C --> D["Access flags + this_class + super_class"]
    D --> E["Interfaces"]
    E --> F["Fields"]
    F --> G["Methods"]
    G --> H["Class attributes"]
    C -. "referenced index" .-> F
    C -. "referenced index" .-> G
    C -. "referenced index" .-> H
~~~

The constant pool precedes field and method declarations because subsequent sections frequently need to reference names, descriptors, classes, strings, and other constants described in the table. Bytecode inside the `Code` attribute also uses constant pool indices.

Not every value appearing at runtime is pre-stored in the constant pool. This table holds the constants and symbolic references needed by the class file; values computed from inputs, heap state, or method results are still produced at runtime.

## 2. What Is the Constant Pool?

The constant pool is a table of typed entries. Each entry begins with a tag specifying how to interpret the subsequent payload. An entry can store a numeric value directly, a byte string, or an index referencing another entry within the same table.

For example, a bytecode instruction calling the method `calculate` may reference a `CONSTANT_Methodref` entry. That entry in turn points to:

- A `CONSTANT_Class` describing the class owning the method.
- A `CONSTANT_NameAndType` describing the method name and descriptor.

`NameAndType` further points to two `CONSTANT_Utf8` entries storing the name and descriptor. Thus, the class file represents relationships via indices rather than repeating full strings in every instruction.

### 2.1. Constant Pool Indices

The `constant_pool_count` field indicates the number of slots in the table, including the unused slot 0. Valid entries are indexed from 1 to `constant_pool_count - 1`.

A special point: `CONSTANT_Long` and `CONSTANT_Double` occupy two consecutive slots in the table. The second slot is reserved and does not hold an independent entry. Consequently, the indices of entries following a long or double constant skip a number.

Illustrative example:

~~~text
constant_pool_count = 8

Index 1: CONSTANT_Utf8       "com/example/Invoice"
Index 2: CONSTANT_Class      name_index = 1
Index 3: CONSTANT_Utf8       "invoiceId"
Index 4: CONSTANT_Utf8       "J"
Index 5: CONSTANT_NameAndType
        name_index = 3
        descriptor_index = 4
Index 6: CONSTANT_Long      9000000000
Index 7: slot reserved by CONSTANT_Long
~~~

This is solely an example to illustrate indexing; a real class file can contain other entries and the entry order does not necessarily match the example.

Do not assume indices have fixed meanings across compilations. When source code or the compiler changes, the order and number of entries can change. Always read the reference relationships within the specific class file being analyzed.

## 3. Common Constant Pool Entry Types

The tag identifies the entry type. The table below summarizes the important types in modern class files:

| Entry | Main Content | Role |
|---|---|---|
| `CONSTANT_Utf8` | Byte sequence in Modified UTF-8 | Stores names, descriptors, attribute names, and symbolic strings. |
| `CONSTANT_Integer` | 32-bit integer value | Integer constant. |
| `CONSTANT_Float` | 32-bit float value | Floating-point constant. |
| `CONSTANT_Long` | 64-bit integer value | Long constant; occupies two indices. |
| `CONSTANT_Double` | 64-bit double value | Double constant; occupies two indices. |
| `CONSTANT_Class` | `name_index` | Class, interface, or array type name. |
| `CONSTANT_String` | `string_index` | String constant referencing a Utf8 entry. |
| `CONSTANT_Fieldref` | `class_index`, `name_and_type_index` | Symbolic reference to a field. |
| `CONSTANT_Methodref` | `class_index`, `name_and_type_index` | Symbolic reference to a class method. |
| `CONSTANT_InterfaceMethodref` | `class_index`, `name_and_type_index` | Symbolic reference to an interface method. |
| `CONSTANT_NameAndType` | `name_index`, `descriptor_index` | Pairs a member name with a descriptor. |
| `CONSTANT_MethodHandle` | `reference_kind`, `reference_index` | Describes a method handle pointing to a field or method. |
| `CONSTANT_MethodType` | `descriptor_index` | Describes a method type. |
| `CONSTANT_Dynamic` | bootstrap index and NameAndType | Constant computed/linked via a bootstrap method. |
| `CONSTANT_InvokeDynamic` | bootstrap index and NameAndType | Dynamic call site, commonly used for lambdas and string concatenation. |
| `CONSTANT_Module` | `name_index` | Module name in module-related class files. |
| `CONSTANT_Package` | `name_index` | Package name in module-related class files. |

Tags are defined by the class file specification. Some tags only appear in class files of Java versions supporting the corresponding feature; not every class file has all entry types.

### 3.1. CONSTANT_Utf8

`CONSTANT_Utf8` stores byte strings used for class names, field names, method names, descriptors, attribute names, and various other symbolic strings. Strings are encoded in **Modified UTF-8**, which is not always identical to standard UTF-8.

An entry has the conceptual structure:

~~~text
tag = CONSTANT_Utf8
length = byte length of the string
bytes = Modified UTF-8 content
~~~

The length is stored in a 2-byte field. Therefore, the length limit of a Utf8 entry is measured in encoded bytes, not the number of Unicode characters visible to a reader.

Names and descriptors in class files are usually ASCII strings and easy to read. However, when parsing names with special characters or Unicode strings, keep Modified UTF-8 rules in mind to decode them properly.

### 3.2. CONSTANT_Class and Internal Names

`CONSTANT_Class` holds a `name_index` pointing to a `CONSTANT_Utf8`. This entry describes a class or interface. For ordinary reference types, the name is stored in internal name form, using forward slashes `/` to separate packages:

| Form commonly seen in Java | Internal name in class file |
|---|---|
| `java.lang.String` | `java/lang/String` |
| `com.example.OrderService` | `com/example/OrderService` |
| `java.util.Map.Entry` | `java/util/Map$Entry` |

Nested classes typically contain a `$` in their binary name. Dot-separated names visible in Java syntax are not always the exact strings written directly in the constant pool.

For array types, the name in `CONSTANT_Class` can be an array descriptor, such as `[I` for `int[]` or `[Ljava/lang/String;` for `String[]`.

### 3.3. CONSTANT_String and String Constants

`CONSTANT_String` points to a `CONSTANT_Utf8` containing the string content. Bytecode instructions like `ldc` can use the index of a `CONSTANT_String` to push the string constant onto the operand stack.

A `CONSTANT_String` entry is not the complete runtime representation of a `java.lang.String` object. It is class file data that the JVM uses to create or access the string constant according to runtime rules.

### 3.4. CONSTANT_Fieldref, Methodref, and InterfaceMethodref

These three entries describe member references:

- `CONSTANT_Fieldref`: references a field.
- `CONSTANT_Methodref`: references a class method or constructor.
- `CONSTANT_InterfaceMethodref`: references an interface method.

All three entries contain two indices:

- `class_index`: points to a `CONSTANT_Class` identifying the owning class/interface.
- `name_and_type_index`: points to a `CONSTANT_NameAndType` describing the name and descriptor.

Example reference relationship:

~~~text
CONSTANT_Methodref #18
  class_index = #7
  name_and_type_index = #24

CONSTANT_Class #7
  name_index = #8
  Utf8 #8 = "com/example/Order"

CONSTANT_NameAndType #24
  name_index = #25
  descriptor_index = #26
  Utf8 #25 = "calculateTotal"
  Utf8 #26 = "(I)J"
~~~

The entry above can be read as: method `calculateTotal` of class `com.example.Order`, taking an `int` and returning a `long`.

This is a **symbolic reference**. It is not yet a machine address of the method or a fixed offset inside an object. The JVM resolves the reference according to class loading and linking rules when needed.

### 3.5. NameAndType

`CONSTANT_NameAndType` pairs two pieces of information:

- `name_index`: field or method name.
- `descriptor_index`: corresponding descriptor.

A method name alone is insufficient to identify an overload. For example, a class can have:

~~~java
void setValue(int value)
void setValue(String value)
~~~

Both methods share the name `setValue`, but their descriptors differ:

~~~text
(I)V
(Ljava/lang/String;)V
~~~

Therefore, NameAndType distinguishes members by the pair of name and descriptor.

### 3.6. MethodHandle, MethodType, and InvokeDynamic

`CONSTANT_MethodHandle` represents a handle to a field or method along with a reference kind. `CONSTANT_MethodType` represents a method's descriptor. These entries are used in the method handle mechanism and dynamic invocation.

`CONSTANT_InvokeDynamic` combines a bootstrap method with a NameAndType to describe a dynamically linked call site. Lambda expressions and certain modern string concatenation strategies can generate bytecode using `invokedynamic`.

The class file has a class-level `BootstrapMethods` attribute describing bootstrap methods and bootstrap arguments. The JVM uses this information when linking the call site. Therefore, when reading an `InvokeDynamic` entry, trace the corresponding bootstrap method instead of looking solely at the method name in NameAndType.

`CONSTANT_Dynamic` also uses the bootstrap mechanism to produce a dynamic constant. Unlike `InvokeDynamic`, which describes a call site, `Dynamic` describes a constant value resolved via dynamic linking.

## 4. Class Names: Internal Name and Binary Name

In Java source code, developers write class names with dots:

~~~java
package com.example.billing;

public class InvoiceService {
}
~~~

The fully qualified name in Java is `com.example.billing.InvoiceService`. In the constant pool, `CONSTANT_Class` normally points to a Utf8 entry containing the internal name:

~~~text
com/example/billing/InvoiceService
~~~

Some reading rules:

- Slashes `/` separate packages in an internal name.
- Nested classes typically use `$` in their binary name.
- Array types are represented by array descriptors, not ordinary class names.
- `module-info` is a special class related to module descriptors; module class files can contain `CONSTANT_Module` and `CONSTANT_Package` entries.

Do not confuse internal names with file paths. The two concepts often correspond closely on the classpath, but a class loader can load classes from JARs, module images, networks, or custom sources.

## 5. Field Names and Field Descriptors

A field in a class file contains information such as access flags, name index, descriptor index, and a list of attributes.

Example:

~~~java
public class Account {
    private long accountId;
    public String owner;
    public static final int MAX_RETRY = 3;
}
~~~

The corresponding descriptors:

| Field | Descriptor | Meaning |
|---|---|---|
| `accountId` | `J` | `long` |
| `owner` | `Ljava/lang/String;` | Reference to `java.lang.String` |
| `MAX_RETRY` | `I` | `int` |

A field's descriptor describes only the field's type; it does not contain the field name. The name resides in another Utf8 entry and is paired with the descriptor via `CONSTANT_NameAndType` when referenced.

If a field is an eligible compile-time constant, the compiler may record its value in a `ConstantValue` attribute. This attribute is neither a descriptor nor a kind of NameAndType; it is a field attribute pointing to the appropriate constant entry in the constant pool.

## 6. Field Descriptor Syntax

Field descriptors have a concise syntax constructed from type symbols:

| Java Type | Descriptor |
|---|---|
| `boolean` | `Z` |
| `byte` | `B` |
| `char` | `C` |
| `short` | `S` |
| `int` | `I` |
| `long` | `J` |
| `float` | `F` |
| `double` | `D` |
| `void` | `V` (used only in the return type position of a method descriptor) |
| Reference type | `Linternal/name;` |
| Array | `[` followed by the element type descriptor |

Examples:

~~~text
Ljava/lang/String;       String
Ljava/util/List;         List
Lcom/example/Order;      com.example.Order
[I                       int[]
[[D                      double[][]
[Ljava/lang/String;      String[]
[[Ljava/lang/Long;       Long[][]
~~~

Each array dimension adds one `[`. Reference types start with `L`, use the internal name, and end with a semicolon `;`.

There is no valid field descriptor for `void`. The `V` descriptor is used solely as the return type of a method returning no value.

## 7. Method Names and Method Descriptors

A method in a class file has:

- Access flags, such as `public`, `private`, `static`, `abstract`.
- `name_index` pointing to the Utf8 containing the method name.
- `descriptor_index` pointing to the Utf8 containing the method descriptor.
- Attributes such as `Code`, `Exceptions`, `Signature`, `RuntimeVisibleAnnotations`.

Example:

~~~java
public class Converter {
    public long parseAndScale(String text, int factor) {
        return Long.parseLong(text) * factor;
    }
}
~~~

Method descriptor:

~~~text
(Ljava/lang/String;I)J
~~~

General syntax:

~~~text
(parameter-descriptor*)return-descriptor
~~~

Meaning:

1. Opening parenthesis `(`.
2. Descriptors of each parameter, concatenated sequentially in declaration order.
3. Closing parenthesis `)`.
4. Descriptor of the return type.

Examples:

| Java Signature | Method Descriptor |
|---|---|
| `void run()` | `()V` |
| `int add(int a, int b)` | `(II)I` |
| `String find(long id)` | `(J)Ljava/lang/String;` |
| `boolean check(String s, int n)` | `(Ljava/lang/String;I)Z` |
| `void accept(String[] values)` | `([Ljava/lang/String;)V` |
| `double convert(int[] values, double rate)` | `([ID)D` |

### 7.1. Descriptors Do Not Contain Parameter Names

Parameter names such as `text`, `factor`, or `values` are not in the method descriptor. They may appear in the `MethodParameters` or `LocalVariableTable` attributes if the compiler generates the corresponding information.

Therefore, when viewing `javap -v`, the descriptor answers questions about parameter and return types; `MethodParameters` or `LocalVariableTable` can provide parameter names.

### 7.2. Descriptors Do Not Contain Generic Types

Generic types undergo type erasure in descriptors. For example:

~~~java
public List<String> names()
public List<Integer> ids()
~~~

Both methods have the descriptor:

~~~text
()Ljava/util/List;
~~~

Generic information may be stored in the `Signature` attribute, but `Signature` does not replace the descriptor used for bytecode linking. This is why two methods cannot overload based solely on differing generic type arguments after type erasure.

### 7.3. Special Method Names

Two common special names:

- `<init>`: instance initialization method (constructor). Its descriptor has return type `V`, such as `()V` or `(Ljava/lang/String;)V`.
- `<clinit>`: class initialization method, used by the JVM for static initialization. Its descriptor is always `()V`.

In Java source code, constructors do not declare a return type and share the class name. In a class file, constructors are represented by the special name `<init>`. The `<clinit>` method is generated by the compiler from static initializers and static blocks; developers do not declare this method directly.

## 8. How Do Descriptors, Signatures, and the Exceptions Attribute Differ?

The following items serve distinct purposes:

| Component | Description |
|---|---|
| Field descriptor | JVM type of a field. |
| Method descriptor | Parameter types and return type of a method. |
| `Signature` attribute | Additional generic information preserved after type erasure. |
| `Exceptions` attribute | List of checked exceptions declared on the source-level method. |
| `MethodParameters` attribute | Parameter names and flags if saved by the compiler. |
| `LocalVariableTable` | Local variable info for debugging if emitted by the compiler. |
| `RuntimeVisibleAnnotations` / `RuntimeInvisibleAnnotations` | Annotations stored in the class file according to retention policy. |

For example, the method:

~~~java
public <T extends Number> T first(List<T> values) throws IOException
~~~

has an erased descriptor:

~~~text
(Ljava/util/List;)Ljava/lang/Number;
~~~

The `Signature` attribute can store the corresponding generic information; `Exceptions` stores `java.io.IOException`. Do not merge these pieces of information into a single descriptor.

## 9. How Does Bytecode Use the Constant Pool?

Many bytecode instructions directly reference the constant pool:

| Bytecode | Common Purpose | Referenced Entry Types |
|---|---|---|
| `ldc`, `ldc_w` | Pushes a category 1 constant or string constant onto the operand stack | Integer, Float, String, Class, MethodHandle, MethodType, category 1 Dynamic, etc., depending on version |
| `ldc2_w` | Pushes a category 2 constant onto the operand stack | Long, Double, or category 2 Dynamic |
| `getfield`, `putfield` | Reads/writes an instance field of an object | Fieldref |
| `getstatic`, `putstatic` | Reads/writes a static field | Fieldref |
| `invokevirtual` | Invokes an instance method via virtual dispatch | Methodref |
| `invokestatic` | Invokes a static method | Methodref or InterfaceMethodref per class file rules |
| `invokespecial` | Invokes a constructor, private method, or special call | Methodref or InterfaceMethodref per class file rules |
| `invokeinterface` | Invokes a method via an interface | InterfaceMethodref |
| `invokedynamic` | Invokes a dynamic call site | InvokeDynamic |
| `new`, `anewarray`, `checkcast`, `instanceof` | Creates an object, creates a reference array, or checks a type | Class |

The instruction contains an index, not the full name and descriptor. At execution time, the JVM can resolve symbolic references and cache the result for subsequent use. Details of caching and optimization are implementation-dependent.

## 10. Complete Example: Tracing a Method Call

Consider the Java code:

~~~java
package com.example;

public class Order {
    private long total;

    public Order(long total) {
        this.total = total;
    }

    public long addTax(int percent) {
        return total + total * percent / 100;
    }

    public static void main(String[] args) {
        Order order = new Order(120_000L);
        System.out.println(order.addTax(10));
    }
}
~~~

Compile:

~~~bash
javac -g -d out src/com/example/Order.java
~~~

Inspect the constant pool, fields, methods, and bytecode:

~~~bash
javap -classpath out -v -p com.example.Order
~~~

In the output, you can find these sections:

- `this_class`: `CONSTANT_Class` entry for `com/example/Order`.
- `super_class`: entry for `java/lang/Object`.
- Constant pool: related Utf8, Class, NameAndType, Fieldref, Methodref, String, and numeric entries.
- `private long total`: field name `total`, descriptor `J`.
- `<init>(J)V`: constructor taking one long, returning void.
- `addTax(I)J`: method taking int and returning long.
- `main([Ljava/lang/String;)V`: method taking a String array and returning void.

When reading the bytecode of `addTax`, you can see `getfield` referencing the Fieldref for `total:J`. The constructor bytecode can use `putfield` to write `total`. The `main` bytecode can use `new`, `invokespecial` to call the constructor, and then `invokevirtual` to call `addTax`.

Specific constant pool indices in the output may vary by compiler and JDK version. Trace the indices shown by `javap` in the actual compiled file.

## 11. Reading `javap -v` Output

A section of the output typically looks like:

~~~text
Constant pool:
   #1 = Methodref          #2.#3
   #2 = Class              #4
   #3 = NameAndType        #5:#6
   #4 = Utf8               java/lang/Object
   #5 = Utf8               <init>
   #6 = Utf8               ()V
~~~

You can trace it as follows:

1. `#1` is a Methodref containing `class_index = #2` and `name_and_type_index = #3`.
2. `#2` is a Class pointing to `#4`, named `java/lang/Object`.
3. `#3` is a NameAndType pointing to `#5` and `#6`.
4. `#5` is the name `<init>`; `#6` is the descriptor `()V`.
5. Therefore, `#1` references the no-argument constructor of `java.lang.Object`.

The columns in `javap` output are a human-readable display; the actual class file stores binary structures and corresponding indices.

### Useful `javap` Commands

~~~bash
# Print detailed constant pool, attributes, and bytecode
javap -v -p -classpath out com.example.Order

# View only disassembled bytecode
javap -c -p -classpath out com.example.Order

# View public signatures of a class
javap -s -classpath out com.example.Order

# View method descriptors
javap -s -p -classpath out com.example.Order
~~~

`-v` (verbose) is the most useful option when inspecting the constant pool and attributes. `-s` shows internal type signatures/descriptors. `-c` disassembles bytecode. `-p` includes private members.

## 12. Constant Pool and the Linking Process

The constant pool in a class file stores symbolic references. When the JVM loads and links a class, these references are verified and resolved according to JVM rules. Linking can be understood as three steps:

- **Verification:** checks structural and bytecode validity.
- **Preparation:** allocates structures for static variables and assigns default values.
- **Resolution:** converts symbolic references into references usable at runtime.

The JVM may defer some resolution until a reference is actually used. Therefore, linkage errors might only surface when the program enters a specific branch calling a method or accessing a field.

### Errors Commonly Related to Names and Descriptors

| Error | General Meaning | Possible Causes |
|---|---|---|
| `NoSuchFieldError` | Field referenced by bytecode is not found | Runtime loaded a class version missing the field or with a mismatched descriptor. |
| `NoSuchMethodError` | Method referenced by bytecode is not found | Runtime library has a different version, or method name/descriptor changed. |
| `IncompatibleClassChangeError` | Member usage is incompatible with the loaded definition | Field/method changed between static and instance, class/interface changed, or incompatible structural change. |
| `IllegalAccessError` | Member exists but cannot be accessed under runtime access rules | Access modifiers or class hierarchy changed between compile time and runtime. |
| `VerifyError` | Bytecode fails verification checks | Invalid bytecode or incompatible with dependent class definitions. |

When encountering linkage errors, inspect all of the following together:

1. Which class was compiled against and which class is actually loaded at runtime.
2. Internal class names, member names, and descriptors in the constant pool.
3. Classpath/module path and JAR versions.
4. Which class loader loaded each class.
5. API changes between compile-time and runtime versions.

Do not check only the method name. Two methods with the same name but different descriptors are two distinct references in bytecode.

## 13. Common Misconceptions

- **The constant pool does not store only numbers and strings.** It also contains class names, member names, descriptors, method handles, and dynamic references.
- **Internal names are not identical to dot-separated source names.** Packages are separated by `/`; nested classes typically use `$`.
- **Descriptors do not contain method names.** They describe only parameters and the return type; NameAndType pairs the name with the descriptor.
- **Descriptors do not contain generic type arguments.** Generic information may reside in the `Signature` attribute.
- **Parameter names do not belong to the method descriptor.** Names may be stored in separate debug attributes.
- **Constant pool indices are not stable across builds.** Never use indices from an older output to interpret a new class file.
- **Symbolic references are not machine addresses.** The JVM must resolve them according to linking and class-loading rules.
- **Heap String objects are not stored verbatim in CONSTANT_String.** The class file stores an entry referencing a Utf8; the runtime creates or accesses the value per JVM rules.

## Summary

The constant pool is the class file's table of constants and symbolic references. `CONSTANT_Class` describes classes using internal names; `CONSTANT_Fieldref`, `CONSTANT_Methodref`, and `CONSTANT_InterfaceMethodref` link classes to members; `CONSTANT_NameAndType` pairs names and descriptors. A field descriptor describes a single type, while a method descriptor describes a parameter list along with a return type.

When you need to understand which member a bytecode instruction accesses, take the index used by the instruction, follow the constant pool entries, and read the internal class name, member name, and descriptor. This approach turns `javap -v` output from a confusing list of indices into a linkage map between bytecode and class structure.
