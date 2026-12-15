# Constant Pool and BootstrapMethods: How Dynamic Constants Are Linked in Java 11+

## 1. Why Would a "Constant" Need a Bootstrap Method?

When reading a `.class` file, we commonly see `constant_pool` entries for strings, numbers, class names, field/method references, and type descriptors. For ordinary static constants, the value is already in the class file or the JVM knows how to create it directly from metadata.

Starting with **Java 11**, **JEP 309 — Dynamic Class-File Constants** adds a new entry kind: **`CONSTANT_Dynamic_info`** (often abbreviated *condy*). Instead of writing the value directly, the class file records **a recipe for the JVM to compute the value via a bootstrap method** at the time the symbolic reference is resolved.

```text
Bytecode: ldc #19
        |
        v
constant_pool[#19] = CONSTANT_Dynamic
        |          name = GREETING
        |          descriptor = Ljava/lang/String;
        |          bootstrap_method_attr_index = 0
        v
ClassFile.attributes["BootstrapMethods"].bootstrap_methods[0]
        |
        +-- bootstrap_method_ref = MethodHandle to Bootstrap.make
        +-- static arguments = "item-", 17
        |
        v
JVM invoke bootstrap(Lookup, "GREETING", String.class, "item-", 17)
        |
        v
String value "item-GREETING:17" is resolved and placed onto the operand stack.
```

Two pieces of data must be understood together:

- **`constant_pool`** identifies a dynamic constant to compute, with a **name, type**, and a **bootstrap entry index**.
- **`BootstrapMethods`** is a **class-file-wide attribute** containing the list of **method handles** and **static arguments** for the JVM to perform bootstrapping.

The value can be a reference, a primitive, an object created at runtime, or an object like `VarHandle` if the bootstrap is designed appropriately. This does not mean the JVM automatically saves a new constant into **source code** or turns it into a `static final` field.

**Scope:** Java 11 JVMS structures (`CONSTANT_Dynamic` tag **17**, class-file major **55**) and APIs remain valid on current JDKs; nothing relies on old incubator mechanisms. The main exercise uses runnable Java 11 with `javac --release 11`, generates a class file containing condy itself, and inspects it with `javap -v`.

## 2. Distinguishing `constant_pool` in the File from the Run-Time Constant Pool

### 2.1. The Class-File Constant Pool Is a Numbered Table of Entries

General structure of `ClassFile`:

```text
ClassFile {
    u4 magic;              // 0xCAFEBABE
    u2 minor_version;
    u2 major_version;      // 55 when targeting Java 11
    u2 constant_pool_count;
    cp_info constant_pool[constant_pool_count - 1];
    u2 access_flags;
    u2 this_class;
    u2 super_class;
    u2 interfaces_count;
    ...
    u2 attributes_count;
    attribute_info attributes[attributes_count];
}
```

With `constant_pool_count = 23`, the table has **indices from 1 through 22** in an example using single-slot entries. **Index 0 is not used to reference a normal `cp_info`**. `constant_pool_count` is the number of entries plus 1 in terms of index space, not the number of bytes stored in the pool.

Special note: `CONSTANT_Long` and `CONSTANT_Double` occupy **two index slots** in the constant-pool table per the specification, even though the entry structure holds one value. The slot immediately following them cannot be referenced as an independent entry. Therefore, do not deduce the actual entry count blindly from `constant_pool_count - 1` while forgetting this rule.

In a class file, multi-byte integers `u2` and `u4` are stored **big-endian**. Fields `u1/u2/u4` are unsigned integers of size 1/2/4 bytes.

### 2.2. Run-Time Constant Pool

The JVM constructs a **run-time constant pool** corresponding to each loaded class or interface. It holds static values and **symbolic references** needing resolution: classes, fields, methods, method handles, dynamic constants, invokedynamic call sites, etc.

```text
Read class file → build run-time constant pool → resolve symbolic reference when needed
                                      |
                            Dynamic constant?
                                      |
                                      v
                       Select BSM + resolve static args
                                      |
                                      v
                         Invoke BSM, check type
                                      |
                                      v
                           Store resolution result
```

A JVM may perform certain resolutions earlier or later so long as observable JVMS semantics are preserved. For a dynamic constant, **do not assume the bootstrap runs merely because the program just loaded the class**. When an `ldc` actually demands an unresolved constant, the bootstrap executes as part of resolution.

### 2.3. Related Entry Types

| Constant-pool entry | Tag | Purpose |
| --- | ---: | --- |
| `CONSTANT_Utf8` | 1 | Stores names, descriptors, metadata strings |
| `CONSTANT_Integer` / `CONSTANT_Float` | 3 / 4 | Fixed primitive values |
| `CONSTANT_Long` / `CONSTANT_Double` | 5 / 6 | 64-bit values, occupying two CP slots |
| `CONSTANT_Class` | 7 | Symbolic class/interface/array type |
| `CONSTANT_String` | 8 | Ordinary string constant |
| `CONSTANT_Fieldref` | 9 | Symbolic reference to a field |
| `CONSTANT_Methodref` / `InterfaceMethodref` | 10 / 11 | Symbolic reference to a method |
| `CONSTANT_NameAndType` | 12 | Pairs a name with a descriptor |
| `CONSTANT_MethodHandle` | 15 | Handle describing how to access a field/method |
| `CONSTANT_MethodType` | 16 | Method type descriptor |
| **`CONSTANT_Dynamic`** | **17** | **Constant value computed via bootstrap at resolution** |
| **`CONSTANT_InvokeDynamic`** | **18** | **Call site linked via bootstrap** |
| `CONSTANT_Module` / `CONSTANT_Package` | 19 / 20 | Module/package metadata |

Both `CONSTANT_Dynamic` and `CONSTANT_InvokeDynamic` use **`BootstrapMethods`**, yet **they cannot substitute for one another**: one entry is for a **value**, the other for a **dynamic call**.

## 3. Binary Format of `CONSTANT_Dynamic_info`

Per JVMS `4.4.10`:

```text
CONSTANT_Dynamic_info {
    u1 tag;                         // 17
    u2 bootstrap_method_attr_index;
    u2 name_and_type_index;
}
```

The size of this entry in the pool is **5 bytes**, excluding the entries it points to.

| Field | Meaning | Example |
| --- | --- | --- |
| `tag` | Identifies entry kind | `17` = `CONSTANT_Dynamic` |
| `bootstrap_method_attr_index` | **0-based index** into the `bootstrap_methods[]` array of this class file's `BootstrapMethods` attribute | `0` means the first BSM entry |
| `name_and_type_index` | **Constant-pool index**, pointing to `CONSTANT_NameAndType_info` | `18` points to `GREETING:Ljava/lang/String;` |

**Crucial index trap:** the constant pool uses indices like `#19`, starting at 1; the bootstrap table uses a **zero-based index** like `0`. When `javap` prints:

```text
#19 = Dynamic #0:#18 // #0:GREETING:Ljava/lang/String;
```

then:

- `#19`: position of the **dynamic entry** in the constant pool.
- `#0`: position of the **first** BSM entry in the `BootstrapMethods.bootstrap_methods[]` array.
- `#18`: position of `NameAndType` in the constant pool.
- `GREETING`: logical name of the dynamic constant, **not the bootstrap method name**.
- `Ljava/lang/String;`: **field descriptor** specifying the expected result type.

### `name_and_type_index` Leads to a Field Descriptor, Not a Method Descriptor

A dynamic constant has a name and a **field descriptor**:

```text
#16 = Utf8       GREETING
#17 = Utf8       Ljava/lang/String;
#18 = NameAndType #16:#17  // GREETING:Ljava/lang/String;
#19 = Dynamic     #0:#18
```

A `CONSTANT_InvokeDynamic` uses the same 5-byte layout, except `NameAndType` must contain a **method descriptor**, such as `(Ljava/lang/String;)I`. That descriptor specifies a call-site signature, **not** the return type of a constant.

| Descriptor | Kind | Proper Use |
| --- | --- | --- |
| `Ljava/lang/String;` | Field descriptor | Condy returning `String` |
| `I` | Field descriptor | Condy returning `int` |
| `J` | Field descriptor | Condy returning `long` |
| `[B` | Field descriptor | Condy returning `byte[]` |
| `()Ljava/lang/String;` | Method descriptor | Java method or invokedynamic call site |
| `(II)I` | Method descriptor | Java method or invokedynamic call site |
| `V` | `void`, used only as a method return type | **Not** a valid condy field descriptor |

Condy can have a **reference value of `null`** when the descriptor is a reference type; do not confuse `null` with "no bootstrap result". With a primitive descriptor, the bootstrap must produce a value convertible to the required primitive; `null` is invalid.

### Bootstrap Code Is Not Stored Inside the `Dynamic` Entry

`CONSTANT_Dynamic_info` contains only **indices and metadata**. The Java body of the bootstrap method resides in another class/method, either a JDK library or custom application code. The link between the dynamic entry and code is formed via a **`CONSTANT_MethodHandle`** in `BootstrapMethods`.

## 4. `BootstrapMethods`: A Class-File-Level Attribute, Not a Method Body

Per JVMS `4.7.23`:

```text
BootstrapMethods_attribute {
    u2 attribute_name_index;
    u4 attribute_length;
    u2 num_bootstrap_methods;
    {
        u2 bootstrap_method_ref;
        u2 num_bootstrap_arguments;
        u2 bootstrap_arguments[num_bootstrap_arguments];
    } bootstrap_methods[num_bootstrap_methods];
}
```

### Meaning of Each Field

| Field | Type | Meaning |
| --- | --- | --- |
| `attribute_name_index` | `u2` | Constant-pool index of `CONSTANT_Utf8("BootstrapMethods")` |
| `attribute_length` | `u4` | Number of bytes in the **attribute payload**, excluding the 6-byte header |
| `num_bootstrap_methods` | `u2` | Number of entries in the BSM array |
| `bootstrap_method_ref` | `u2` | Constant-pool index that **must** point to a `CONSTANT_MethodHandle` |
| `num_bootstrap_arguments` | `u2` | Number of static arguments for this BSM entry |
| `bootstrap_arguments[]` | Array of `u2` | Each element is a constant-pool index pointing to a **loadable constant** |

`BootstrapMethods` can hold **multiple bootstrap specifiers**, and multiple dynamic constants or invokedynamic entries can point to **the same** BSM specifier. A dynamic constant does not need its own copy of the method handle if a class-file builder deduplicates valid entries.

### Attribute Count Requirement

If the constant pool contains **at least one `CONSTANT_Dynamic` or `CONSTANT_InvokeDynamic`**, the class file must contain **exactly one** `BootstrapMethods` attribute. The JVMS also specifies that a class file may have **at most one** attribute with that name.

Do **not** create a separate `BootstrapMethods` attribute per condy or per `invokedynamic`: multiple BSM entries reside inside **one attribute**.

### Size Calculation: Example with One BSM, Two Static Arguments

```text
num_bootstrap_methods = 1           // 2 bytes
  bootstrap_method_ref = #15        // 2 bytes
  num_bootstrap_arguments = 2       // 2 bytes
  bootstrap_arguments[0] = #21      // 2 bytes
  bootstrap_arguments[1] = #22      // 2 bytes

attribute_length = 2 + (2+2+2*2) = 10 bytes
total attribute bytes = 6-byte header + 10-byte payload = 16 bytes
```

**Note:** `attribute_length=10` in this example is not the size of the whole class file and does not include UTF8 metadata or method code referenced by constant-pool entries.

## 5. Cross-Reference Diagram: Constant Pool → BootstrapMethods → MethodHandle

An actual class file has these entries:

```text
Constant pool
 ├─ #1  Utf8                 GeneratedCondy
 ├─ #2  Class                #1
 ├─ #8  Utf8                 BootstrapMethods
 ├─ #9  Utf8                 CondyClassfileDemo$Bootstrap
 ├─ #10 Class                #9
 ├─ #11 Utf8                 make
 ├─ #12 Utf8                 (Lookup;String;Class;String;int)String  (*)
 ├─ #13 NameAndType          #11:#12
 ├─ #14 Methodref            #10.#13
 ├─ #15 MethodHandle         6:#14  // REF_invokeStatic
 ├─ #16 Utf8                 GREETING
 ├─ #17 Utf8                 Ljava/lang/String;
 ├─ #18 NameAndType          #16:#17
 ├─ #19 Dynamic              #0:#18
 ├─ #20 Utf8                 item-
 ├─ #21 String               #20
 └─ #22 Integer              17

ClassFile.attributes
 └─ BootstrapMethods
      └─ bootstrap_methods[0]
           bootstrap_method_ref = #15
           bootstrap_arguments  = [#21, #22]

Code of GeneratedCondy.value()
 └─ ldc #19
     └─ resolve Dynamic #19
         └─ bootstrap_methods[0]
             └─ MethodHandle #15 → Methodref #14 → make(...)
```

`(*)` The MethodHandle signature is abbreviated in the diagram; in the actual constant pool it is a **full JVM method descriptor**:

```text
(Ljava/lang/invoke/MethodHandles$Lookup;
 Ljava/lang/String;
 Ljava/lang/Class;
 Ljava/lang/String;
 I)Ljava/lang/String;
```

When written into the UTF8 constant-pool entry, the parts are **adjacent**, with no spaces or newlines:

```text
(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;Ljava/lang/Class;Ljava/lang/String;I)Ljava/lang/String;
```

There are two kinds of indices in the diagram to read carefully:

- `Dynamic #19` points to bootstrap **entry 0**, not directly to method `#0` in the constant pool.
- `BootstrapMethods.bootstrap_method_ref=#15` points to the **`MethodHandle`** constant-pool entry, not directly to `Methodref #14` (even though `MethodHandle #15` holds a reference to `#14`).

### What Does `REF_invokeStatic` Mean?

`CONSTANT_MethodHandle_info` consists of `reference_kind` and `reference_index`. Value `reference_kind=6` corresponds to `REF_invokeStatic`, meaning the handle references an appropriate static method. With an ordinary bootstrap class:

```java
public static String make(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type,
        String prefix,
        int number) {
    return prefix + name + ":" + number;
}
```

The JVM resolves the method handle and invokes it while resolving the constant. Do not assume every method handle in every `BootstrapMethods` entry must be a static Java method: `MethodHandle` supports multiple reference kinds per the JVMS; **this example** uses `REF_invokeStatic` for clarity.

## 6. JVM Resolution Flow: What Does the Bootstrap Receive?

Per JVMS `5.4.3.6`, the JVM resolves the symbolic references serving the bootstrap, assembles the arguments, invokes the bootstrap method handle, and checks the result.

For a **dynamic constant**, the argument list is typically understood as:

```text
bootstrap(
    MethodHandles.Lookup lookup,  // Context of the class containing the constant
    String name,                  // Name from the condy's NameAndType
    Class<?> type,                // Type from the condy's field descriptor
    ...staticArguments            // Values from the BootstrapMethods entry
)
```

In the example:

```text
lookup.lookupClass() = GeneratedCondy.class
name                 = "GREETING"
type                 = String.class
static argument 1    = "item-"
static argument 2    = 17 (int)
```

The JVM invokes the bootstrap **with semantics equivalent to `MethodHandle.invokeWithArguments`** using those arguments. The method handle must accept those arguments or resolution can fail. In the example, the bootstrap signature matches directly:

```java
public static String make(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type,
        String prefix,
        int number)
```

### Meaning of `Lookup`

`lookup` carries the context of **the class containing the dynamic constant**, not a JVM-wide default context. Valid bootstrap functions can look up symbols/private members permitted for the caller.

**Do not treat `Lookup` as unconditional power.** It must respect module/package/access rules, security boundaries, and method handle resolution. A bootstrap wanting to access private members elsewhere still needs access rights under Java/JPMS.

### What Static Arguments Can a Dynamic Constant Use?

Each `bootstrap_arguments[]` element is an **index to a loadable constant** in the constant pool. In Java 11, common examples are:

- `CONSTANT_String`, `Integer`, `Long`, `Float`, `Double`;
- `CONSTANT_Class`, `CONSTANT_MethodType`, `CONSTANT_MethodHandle`;
- **Another `CONSTANT_Dynamic`**: allows a static argument to be computed dynamically first, creating **nested condy**.

You cannot simply put an arbitrary `CONSTANT_Fieldref` in the bootstrap arguments array and assume it is a loaded value; the JVM requires entries to belong to the loadable group per the JVMS.

For numeric constants, values are boxed appropriately when passed into the `Object[]` argument array of the bootstrap invocation. The number `17` from `CONSTANT_Integer` in the example is adapted to the `int number` parameter of the Java bootstrap method.

## 7. Lazy Resolution, Caching, and Concurrent Execution

### 7.1. "Dynamic" Does Not Mean Re-Running on Every Read

Once a constant resolves successfully, the resolution result **is bound to the constant-pool entry's symbolic reference**. Subsequent `ldc` instructions use that result without re-running the bootstrap like calling a function on every loop iteration.

```text
Create/load class GeneratedCondy
  └─ no need to resolve #19 yet

First execution of ldc #19
  ├─ resolve BSM and static args
  ├─ invoke make(...) → "item-GREETING:17"
  └─ install resolution value for #19

Subsequent execution of ldc #19
  └─ retrieve the already-resolved value
```

This is **caching per run-time constant-pool entry in the relevant class's context**, not a process-wide cache keyed merely by string name. Two different classes can declare two dynamic entries with the same name, yet they are two distinct symbolic references.

**Do not confuse:** `ldc #19` is not a call to `make()` on each run. It is an operation to **load a constant via a symbolic reference** that is already resolved or needs first-time resolution.

### 7.2. Resolution Races Across Multiple Threads

The JVMS allows multiple threads to **concurrently** attempt to resolve the same symbolic reference; the bootstrap method handle **may be invoked multiple times** when a race occurs. The JVM chooses **one** invocation's result as the shared visible resolution result; results from competing invocations may be discarded.

Therefore **do not claim the bootstrap strictly runs once on every JVM/thread**. The single-threaded example below yields `bootstrapCalls=1`, yet real production bootstraps should:

- avoid non-repeatable side effects (charging money, sending emails, non-idempotent DB writes);
- be safe when concurrency occurs;
- return semantically stable results;
- avoid depending on which thread executes the bootstrap first;
- avoid retaining references/secrets longer than necessary.

### 7.3. Resolution Timing and Class Initialization Are Separate Mechanisms

`Class.forName`, `ClassLoader.loadClass`, `MethodHandles.Lookup.defineClass`, `<clinit>`, and `ldc` relate to loading/linking/initialization under different rules.

**Do not** write documentation or tests based on the claim "as soon as a class file containing `Dynamic` is read, the BSM definitely runs". In the program in Section 10, defining the class and looking up `Method` did not cause the BSM to run; calling the method containing `ldc` triggered resolution in the experiment.

Similarly, a **bootstrap error** is not necessarily an `ExceptionInInitializerError` from a Java static initializer. It belongs to **resolution** of a constant-pool symbolic reference, even though it can occur during `<clinit>` execution if bytecode there uses condy.

## 8. Bytecode Instructions: `ldc`, `ldc_w`, and `ldc2_w`

The JVM does not need a new opcode named `condy`. Existing constant-loading instructions were extended to support `CONSTANT_Dynamic`:

| Bytecode instruction | When Used for a Dynamic Constant |
| --- | --- |
| `ldc index` | Load a constant whose type occupies one operand-stack slot from an 8-bit CP index |
| `ldc_w indexbyte1 indexbyte2` | Same as `ldc`, but with a 16-bit CP index |
| `ldc2_w indexbyte1 indexbyte2` | Load a two-slot `long` or `double` constant, including dynamic descriptors `J` or `D` |

Example:

```text
0: ldc #19 // Dynamic #0:GREETING:Ljava/lang/String;
2: areturn
```

`ldc #19` sits in the bytecode of method `value()`. The JVM knows the constant has type `String` from descriptor `Ljava/lang/String;`, and verifies that the bootstrap result is compatible with that type.

For a dynamic constant with descriptor `J`, `ldc2_w` must be used; do not use `ldc` for `long` and expect the verifier to fix it. For `int` (`I`) or reference types, use `ldc`/`ldc_w` appropriately.

### Why Must the Class File Know the Type Before the Bootstrap Runs?

The verifier must check the method's **operand stack types**. If `ldc` is declared to push a `String`, subsequent code can use `areturn` to return a `String`. Before runtime invokes the bootstrap, the verifier already has the symbolic constant's **type descriptor** to check the bytecode. If the bootstrap at runtime returns an object not convertible to `String`, resolution fails; the JVM does not silently rewrite the verified bytecode signature to a new type.

## 9. `CONSTANT_Dynamic` and `CONSTANT_InvokeDynamic`: Do Not Confuse Tag 17 with 18

Both structures share the shape:

```text
CONSTANT_Dynamic_info {
    u1 tag;                         // 17
    u2 bootstrap_method_attr_index;
    u2 name_and_type_index;
}

CONSTANT_InvokeDynamic_info {
    u1 tag;                         // 18
    u2 bootstrap_method_attr_index;
    u2 name_and_type_index;
}
```

Yet they differ in **outcome**:

| Characteristic | Dynamic constant — tag 17 | Invokedynamic call site — tag 18 |
| --- | --- | --- |
| Meaning | Computes a **value** | Links a **`CallSite`** |
| `NameAndType` descriptor | **Field descriptor** `Ljava/lang/String;`, `I`, `J`, ... | **Method descriptor** `(I)Ljava/lang/String;`, ... |
| Third bootstrap context argument | `Class<?>` of the expected value type | `MethodType` describing the call site |
| Required return value | Value convertible to the dynamic field type | `CallSite` matching the method type |
| Primary bytecode | `ldc` / `ldc_w` / `ldc2_w` | `invokedynamic` |
| Uses same `BootstrapMethods` attribute? | Yes | Yes |

`invokedynamic` can also appear in bytecode from lambdas or Java compiler string concatenation. **The presence of `BootstrapMethods` in `javap -v` is not enough to conclude a class contains condy.** You must check whether the constant pool has a `Dynamic` tag 17 entry or only `InvokeDynamic` tag 18.

Conversely, if `javap -v` shows `Dynamic #0:NAME:Ljava/lang/String;`, trace the exact `BootstrapMethods[0]` entry and the related method bytecode/static arguments, rather than looking only at the `BootstrapMethods` label at the bottom of the output.

## 10. Complete Java 11 Program: Generating a Class File with a Real `CONSTANT_Dynamic`

Java 11 **supports condy in the JVM and class-file format**, yet **Java source has no direct syntax like `condy x = ...`**. `javac --release 11` does not automatically generate `CONSTANT_Dynamic` just because source declares `static final` or a string literal.

Therefore, to test the real **`ldc → Dynamic → BootstrapMethods`** path with no external libraries, the program below uses `DataOutputStream` to write a minimal class file having:

- class-file **major 55**, Java 11 compatible;
- constant-pool entries `#1..#22`, including `#19 = CONSTANT_Dynamic`;
- `bootstrap_method_attr_index=0`, `name_and_type_index=18`;
- `BootstrapMethods` with one entry, `MethodHandle #15`, two static arguments `#21 = "item-"` and `#22 = 17`;
- a method `public static String value()` with bytecode `ldc #19; areturn`;
- a Java static bootstrap method in class `CondyClassfileDemo.Bootstrap`;
- a second class with the same structure except constant name `BROKEN` to demonstrate cached bootstrap errors.

Every metadata byte value is explained in code. This is a **class-file fixture for learning**, not a production bytecode generator: in practice, use a compiler/ASM/bytecode library that supports condy and checks JVMS constraints.

### Complete Runnable Source: `CondyClassfileDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.concurrent.atomic.AtomicInteger;

public final class CondyClassfileDemo {
    public static final class Bootstrap {
        static final AtomicInteger SUCCESS_CALLS = new AtomicInteger();
        static final AtomicInteger FAILURE_CALLS = new AtomicInteger();

        public static String make(MethodHandles.Lookup lookup, String name,
                                  Class<?> type, String prefix, int number) {
            if (!lookup.lookupClass().getName().startsWith("Generated")
                    || type != String.class) {
                throw new IllegalArgumentException(
                        "Unexpected lookup or type");
            }
            if ("BROKEN".equals(name)) {
                FAILURE_CALLS.incrementAndGet();
                throw new IllegalStateException("bootstrap refused");
            }
            SUCCESS_CALLS.incrementAndGet();
            return prefix + name + ":" + number;
        }
    }

    private static void utf(DataOutputStream out, String value)
            throws Exception {
        out.writeByte(1);      // CONSTANT_Utf8 tag
        out.writeUTF(value);   // ASCII only in this fixture
    }

    private static void cpClass(DataOutputStream out, int utfIndex)
            throws Exception {
        out.writeByte(7);      // CONSTANT_Class tag
        out.writeShort(utfIndex);
    }

    private static void nameType(
            DataOutputStream out, int name, int descriptor)
            throws Exception {
        out.writeByte(12);     // CONSTANT_NameAndType tag
        out.writeShort(name);
        out.writeShort(descriptor);
    }

    private static byte[] build(
            String className, String constantName) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);

        out.writeInt(0xCAFEBABE);
        out.writeShort(0);     // minor_version
        out.writeShort(55);    // major_version = Java 11
        out.writeShort(23);    // constant_pool_count: #1..#22

        utf(out, className);                        // #1
        cpClass(out, 1);                            // #2
        utf(out, "java/lang/Object");               // #3
        cpClass(out, 3);                            // #4
        utf(out, "value");                          // #5
        utf(out, "()Ljava/lang/String;");           // #6
        utf(out, "Code");                           // #7
        utf(out, "BootstrapMethods");               // #8
        utf(out, "CondyClassfileDemo$Bootstrap");    // #9
        cpClass(out, 9);                            // #10
        utf(out, "make");                           // #11
        utf(out, "(Ljava/lang/invoke/MethodHandles$Lookup;"
                + "Ljava/lang/String;Ljava/lang/Class;"
                + "Ljava/lang/String;I)Ljava/lang/String;"); // #12
        nameType(out, 11, 12);                      // #13

        out.writeByte(10);                          // #14 Methodref
        out.writeShort(10);
        out.writeShort(13);

        out.writeByte(15);                          // #15 MethodHandle
        out.writeByte(6);                           // REF_invokeStatic
        out.writeShort(14);

        utf(out, constantName);                     // #16
        utf(out, "Ljava/lang/String;");             // #17
        nameType(out, 16, 17);                      // #18

        out.writeByte(17);                          // #19 Dynamic
        out.writeShort(0);                          // BSM entry 0
        out.writeShort(18);                         // NameAndType #18

        utf(out, "item-");                          // #20
        out.writeByte(8);                           // #21 String
        out.writeShort(20);

        out.writeByte(3);                           // #22 Integer
        out.writeInt(17);

        out.writeShort(0x0021); // class flags PUBLIC|SUPER
        out.writeShort(2);      // this_class
        out.writeShort(4);      // super_class
        out.writeShort(0);      // interfaces_count
        out.writeShort(0);      // fields_count

        out.writeShort(1);      // methods_count
        out.writeShort(0x0009); // method flags PUBLIC|STATIC
        out.writeShort(5);      // name: value
        out.writeShort(6);      // descriptor: ()Ljava/lang/String;
        out.writeShort(1);      // method attributes_count
        out.writeShort(7);      // "Code"
        out.writeInt(15);       // Code attribute_length
        out.writeShort(1);      // max_stack
        out.writeShort(0);      // max_locals
        out.writeInt(3);        // code_length
        out.writeByte(0x12);   // ldc
        out.writeByte(19);     // #19 Dynamic
        out.writeByte(0xB0);   // areturn
        out.writeShort(0);     // exception_table_length
        out.writeShort(0);     // Code attributes_count

        out.writeShort(1);     // class attributes_count
        out.writeShort(8);     // "BootstrapMethods"
        out.writeInt(10);      // attribute_length
        out.writeShort(1);     // num_bootstrap_methods
        out.writeShort(15);    // bootstrap_method_ref #15
        out.writeShort(2);     // num_bootstrap_arguments
        out.writeShort(21);    // "item-"
        out.writeShort(22);    // Integer 17

        out.flush();
        return buffer.toByteArray();
    }

    private static Method load(
            String className, String constantName) throws Exception {
        byte[] bytes = build(className, constantName);
        Files.write(Paths.get(className + ".class"), bytes);
        Class<?> defined = MethodHandles.lookup().defineClass(bytes);
        return defined.getMethod("value");
    }

    public static void main(String[] args) throws Exception {
        Method ok = load("GeneratedCondy", "GREETING");
        System.out.println(
                "afterDefineCalls=" + Bootstrap.SUCCESS_CALLS.get());
        System.out.println("first=" + ok.invoke(null));
        System.out.println("second=" + ok.invoke(null));
        System.out.println(
                "bootstrapCalls=" + Bootstrap.SUCCESS_CALLS.get());

        Method broken = load("GeneratedBroken", "BROKEN");
        for (int i = 1; i <= 2; i++) {
            try {
                broken.invoke(null);
                System.out.println("unexpectedSuccess=" + i);
            } catch (InvocationTargetException ex) {
                System.out.println("failure" + i + "=" +
                        ex.getCause().getClass().getSimpleName());
            }
        }
        System.out.println("failedBootstrapCalls=" +
                Bootstrap.FAILURE_CALLS.get());
    }
}
```

**Compile and run:**

```bash
javac --release 11 CondyClassfileDemo.java
java CondyClassfileDemo
```

Note: running this creates **`GeneratedCondy.class` and `GeneratedBroken.class` in the working directory** for inspection. Run in a dedicated practice directory, and do not leave generated class files inside production build outputs/JARs.

**Verified stdout on a JDK supporting class-file version 55:**

```text
afterDefineCalls=0
first=item-GREETING:17
second=item-GREETING:17
bootstrapCalls=1
failure1=BootstrapMethodError
failure2=BootstrapMethodError
failedBootstrapCalls=1
```

### What Do the Results Prove?

1. `afterDefineCalls=0`: in this run, `Lookup.defineClass(bytes)` and reflection method lookup did not by themselves cause the dynamic constant to resolve.
2. `first=item-GREETING:17`: when `value()` executes `ldc #19`, the JVM invokes `Bootstrap.make` with `name=GREETING`, `type=String.class`, and the two static arguments. The bootstrap returns the derived string.
3. `second=item-GREETING:17`: the second call receives the result of the same symbolic reference.
4. `bootstrapCalls=1`: in **this sequential test**, the succeeding bootstrap executed only once for that constant-pool entry.
5. `failure1/2=BootstrapMethodError`: the bootstrap of a different dynamic constant intentionally threw `IllegalStateException`; the JVMS handles this as a bootstrap resolution failure, observed through reflection as `BootstrapMethodError`.
6. `failedBootstrapCalls=1`: retrying the same failed constant **does not re-invoke the bootstrap**, instead observing the recorded failure.
7. The two generated classes are **two separate classes** with separate constant-pool entries, even though their binary structure is identical. One class's resolution cache does not automatically carry over to the other class.

**Do not generalize** from `bootstrapCalls=1` to a guarantee that a bootstrap always runs strictly once in a multithreaded environment. If multiple threads concurrently attempt to resolve an unresolved entry, the JVMS allows multiple invocations and picks one result.

### Why Is the Bytecode Still Valid Even Without a Constructor in the Generated Class?

This fixture class only needs a **`public static String value()`** method; it is never meant to be instantiated. A class file can be loaded and have its static method invoked even without declaring an instance constructor `<init>`. This is merely a minimal test design; production codegen typically includes other metadata/methods.

### Why Does `DataOutputStream.writeUTF` Still Work in the Example?

Class-file `CONSTANT_Utf8` uses **modified UTF-8**. `DataOutputStream.writeUTF` writes modified UTF-8 with a two-byte length prefix, which works for the **short ASCII strings** in this fixture. When writing a real generator, you must enforce JVMS constant-pool limits and encoding, properly handling Unicode, lengths, and duplicate indices; it is best to use a modern classfile library rather than copying this minimal emitter.

## 11. Inspecting with `javap -v`: Looking at Both Ends of the Reference

After running `java CondyClassfileDemo`:

```bash
javap -v GeneratedCondy.class
javap -c GeneratedCondy.class
javap -v GeneratedBroken.class
```

On PowerShell:

```powershell
javap -v GeneratedCondy.class
javap -v GeneratedBroken.class
```

**Verified excerpt of `javap -v` output:**

```text
major version: 55
...
#15 = MethodHandle       6:#14   // REF_invokeStatic CondyClassfileDemo$Bootstrap.make:...
#19 = Dynamic            #0:#18  // #0:GREETING:Ljava/lang/String;
#21 = String             #20     // item-
#22 = Integer            17
...
0: ldc #19                        // Dynamic #0:GREETING:Ljava/lang/String;
...
BootstrapMethods:
  0: #15 REF_invokeStatic CondyClassfileDemo$Bootstrap.make:...
    Method arguments:
      #21 item-
      #22 17
```

The `...` markers in the excerpt indicate **omitted `javap` lines to focus on the key information**, not the tool's complete stdout. The `java` command above is the source of the program's full stdout. Different `javap` versions may print `Method arguments:` or line formatting slightly differently, while the underlying indices and relationships remain identical.

### How to Trace Backwards

1. At `ldc #19`, look up `constant_pool[#19]`.
2. Read `#19 = Dynamic #0:#18`.
3. Follow `#18 = NameAndType` to get name `GREETING` and descriptor `Ljava/lang/String;`.
4. Take **bootstrap entry 0** in `BootstrapMethods` near the bottom of `javap -v`.
5. Go to `bootstrap_method_ref #15`, then `#15 MethodHandle 6:#14`.
6. Follow `#14 Methodref` to identify the bootstrap's class/method and JVM descriptor.
7. Read the list of static arguments `#21`, `#22`.
8. Match with execution: `Lookup, String, Class, "item-", 17` → resulting `String`.

**Do not confuse `#0` in `Dynamic #0:#18` with constant-pool index 0**, because `#0` here is the **`BootstrapMethods` table index**.

## 12. Built-in Bootstrap Helpers in Java 11: `ConstantBootstraps`

JDK 11 introduced `java.lang.invoke.ConstantBootstraps` — a set of static bootstrap methods useful for dynamic constants, for example:

| Method | Purpose |
| --- | --- |
| `nullConstant(Lookup, String, Class<?>)` | Returns `null` for an appropriate reference type |
| `primitiveClass(Lookup, String, Class<?>)` | Obtains the `Class` corresponding to a primitive descriptor |
| `enumConstant(Lookup, String, Class<E>)` | Looks up an enum constant by name/type |
| `getStaticFinal(...)` | Retrieves a static final field value per API rules |
| `invoke(...)` | Invokes a `MethodHandle` and returns its result |
| `fieldVarHandle(...)` | Creates a `VarHandle` for an instance field |
| `staticFieldVarHandle(...)` | Creates a `VarHandle` for a static field |
| `arrayVarHandle(...)` | Creates a `VarHandle` for array component access |

These methods can be specified as bootstraps in `BootstrapMethods` when signatures and static arguments match. For instance, `enumConstant` receives `name` and `type` from the condy to look up a valid enum value.

**Calling the Java method directly**:

```java
Object value = ConstantBootstraps.nullConstant(
        MethodHandles.lookup(), "unused", String.class);
System.out.println(value == null); // true
```

is an API helper demo, **not** a demo of the JVM resolving a `CONSTANT_Dynamic`. To actually have condy, the constant pool must contain tag 17 and a proper bootstrap link; Section 10 built a real example.

Do not assume members of `ConstantBootstraps` skip permission checks or can read arbitrary private members: `Lookup` and algorithm-specific constraints still apply. When `getStaticFinal` is used, class initialization and field access policies can be part of its behavior; it must not be viewed as "reading raw bytes" from the constant pool.

## 13. Nested Condy: A Static Argument Can Be Another Dynamic Constant

An entry's `BootstrapMethods.bootstrap_arguments[]` can reference another `CONSTANT_Dynamic`, for instance:

```text
Dynamic #30 = OUTER (descriptor: String)
  bootstrap[2] static args:
    #29 = Dynamic INNER (descriptor: String)

JVM resolves OUTER:
  resolve static arg #29 (INNER) first
  invoke OUTER's bootstrap with the resolved INNER value
```

This mechanism enables composing complex constant structures from intermediate dynamically computed values. However:

- Do not assume nested constants have arbitrary resolution ordering: the JVMS specifies resolving static arguments in order as listed.
- If a `CONSTANT_Dynamic` references **itself** (directly or indirectly) in its static-argument chain, the JVMS does not permit resolution to complete normally.
- For such a cycle, Java 11 JVMS specifies **`StackOverflowError`** at the point where the cyclic reference must be resolved again. Do not arbitrarily claim every cycle always produces `BootstrapMethodError`.
- A cycle caused by bootstrap code itself trying to read back the constant currently being resolved can also produce recursive calls and stack overflow.

**Do not view condy as a dependency injection container** with automatic cycle detection, rollback, or cross-application-scope caching. It is a JVM linkage mechanism with specific rules and must be used carefully.

## 14. Errors and Type Checking: Why Running Bootstrap Code Successfully Does Not Guarantee a Valid Constant

### 14.1. Bootstrap Returns the Wrong Type

Suppose a dynamic entry declares `Ljava/lang/String;`, yet the bootstrap returns `Integer.valueOf(7)`. The JVM must validate/convert the result to the declared type. If conversion fails with `ClassCastException` or `NullPointerException`, resolution fails with `BootstrapMethodError` per the JVMS.

```text
CONSTANT_Dynamic:
   name="MESSAGE"
   descriptor="Ljava/lang/String;"

Bootstrap returns Integer(7)
   ↓
Cannot convert result to String
   ↓
BootstrapMethodError
```

With primitive descriptor `J`, the bootstrap must return a value convertible to `long` under method-handle conversion rules, and cannot return `null`.

With a reference descriptor, the bootstrap can return `null` if the value's contract allows `null`. For example, `ConstantBootstraps.nullConstant` is designed for that case.

### 14.2. Bootstrap Throws an Exception

If the bootstrap throws **an exception that is not a subclass of `Error`**, the JVMS wraps it into `BootstrapMethodError`. If the bootstrap invocation throws an `Error`, the JVMS can let that `Error` itself report the resolution failure per specification rules. Errors occurring prior to invoking the bootstrap (method handle resolution, static argument resolution, loading constraints, etc.) can surface as other linkage errors.

Full example from Section 10:

```text
Bootstrap.make(..., name="BROKEN", ...)
    throws IllegalStateException
         ↓
    BootstrapMethodError when resolving Dynamic
```

Not every condy error is a "Java compiler bug"; many stem from method handles, static arguments, type descriptors, or classpath version mismatches.

### 14.3. Errors Are Cached

Per the JVMS, a symbolic reference that fails to resolve retains that failure for subsequent resolution attempts; for a dynamic constant, the bootstrap **does not re-run automatically to try to rescue** that same entry.

Therefore, if a bootstrap depends on external data unavailable on the first attempt, calling `ldc` again later once the data becomes available can still receive the exact same error. **Do not use condy to fetch continually changing configuration, expiring tokens, or real-time prices** if fresh updates are desired; the value or error bound to the entry must be treated as a fixed resolution outcome.

### 14.4. Other Errors You May Encounter

| Error | Typical Situation | What to Check |
| --- | --- | --- |
| `ClassFormatError` | Malformed class-file bytes, constant pool, or attribute structure | Check `major_version`, tags, counts, lengths, indices |
| `UnsupportedClassVersionError` | Runtime too old to understand class file major 55 | Run on JDK 11+; do not load Java 11 class files on Java 8 |
| `VerifyError` | Opcode and descriptor/operand-stack types mismatch | Check `ldc` vs `ldc2_w`, verifier types, method `Code` |
| `NoSuchMethodError` / `IllegalAccessError` | Bootstrap method ref missing or inaccessible | Compare CP `Methodref`, method descriptor, module/class loader |
| `BootstrapMethodError` | Bootstrap exception, invalid return-type conversion, ... | Check cause, method handle, argument list, and expected type |
| `StackOverflowError` | Cycle when condy resolves itself per JVMS `5.4.3.6` | Analyze static-argument dependency graph |
| Other `LinkageError` | Failure resolving a dependent symbolic reference | Check runtime artifacts, versions, providers |

**Do not catch `Throwable` and swallow the error to continue blindly with a "default constant".** With linkage-broken class files, fail clearly and report an actionable cause.

## 15. Cost, Concurrency, and Safety When Using Condy

### 15.1. Bootstrap Code Executes During Linkage

A bootstrap method is not harmless metadata. It is **executable Java code** running in the resolution context. If a class file comes from an untrusted source, loading/executing it can trigger bootstrap side effects. Do not treat a JAR as "only constant data" when it holds method handles or executable binary code.

Keep bootstrap methods:

- deterministic and side-effect-free whenever possible;
- free of unnecessary network/database access;
- free of long blocking that stalls the first thread needing the constant;
- validating inputs/name/type and access scope;
- free of secrets/tokens in static args or output logs;
- safe when multiple threads invoke them concurrently during first resolution;
- without a self-made process-global cache when constants need isolation by class loader/module.

### 15.2. Object Values Can Be Mutable

`CONSTANT_Dynamic` is "constant" in the sense that **the resolution result is reused**, not that a returned object is **immutable**.

If a bootstrap returns a mutable object, subsequent loads of the same entry can receive **the exact same reference** to that object; mutating its state can affect other call sites. If an application needs a constant safe for sharing, return an immutable object / appropriate value type or ensure the API does not expose mutable state.

### 15.3. Caching Is per Symbolic Reference, Not by Name

Two entries with the same name and descriptor in **two different class files** do not necessarily share a resolution value. Class loaders and runtime class identity also matter. Therefore, never assume "any `GREETING` in the JVM only bootstraps once".

### 15.4. Tooling Compatibility

Bytecode tools, obfuscators, shrinkers, shading tools, and instrumentation agents must:

- understand the appropriate class-file major version;
- preserve `CONSTANT_Dynamic` tag 17;
- preserve or properly update `BootstrapMethods` and CP indices;
- keep method handles and BSM descriptors consistent after renaming/repackaging;
- never delete a BSM entry still referenced by a dynamic or invokedynamic entry;
- avoid introducing cycles or out-of-range indices when editing the CP.

With ASM, use a version supporting **`ConstantDynamic`** and Java 11 bytecode or newer; do not follow old ASM tutorials that only understand `invokedynamic`. Modern JDKs add class-file APIs for newer versions, yet **do not use APIs absent from Java 11** if the build target is `javac --release 11`.

## 16. When Is Condy Useful, and When Should You Use Normal Fields/Source Code?

| Need | Usually Suitable Mechanism | Reason |
| --- | --- | --- |
| String or numeric literal known at compile time | Java literal / `static final` in source as appropriate | Easy to understand; handled directly by the compiler |
| An immutable object computed per class-level linkage and reused | `CONSTANT_Dynamic` via a compiler/bytecode generator | JVM manages resolution and caching |
| A call needing one-time dynamic linkage into a call site | `invokedynamic` | BSM returns a `CallSite`, not a value constant |
| Configuration changing at runtime | Config service, field/holder with explicit lifecycle | Resolved condy results do not auto-refresh |
| Expiring credentials/tokens | Secret/token provider | Should not be embedded in CP static args or cached as an immutable constant |
| Lambdas / dynamic language interoperability | Compiler/runtime framework | No need to write binary CP manually |
| Debugging class-file instrumentation | `javap -v` + classfile-aware tool | Accurately inspects metadata and call sites |
| Generating arbitrary class files for production | Maintained, tested bytecode generator | Avoids bugs in `constant_pool_count`, lengths, indices, verifier |

In most ordinary Java applications, you **do not have to write `CONSTANT_Dynamic` yourself**. It serves compilers, libraries, and runtime tooling that want to express constants difficult or awkward to encode directly in the traditional CP. Knowing how it works is especially helpful when reading `javap -v`, debugging `BootstrapMethodError`, building bytecode instrumentation, or studying JVM design.

## 17. Quick Workflow for Reading a Class File with `BootstrapMethods`

Use:

```bash
javap -v -p ExampleClass
javap -c -p ExampleClass
```

In the output:

1. Check `major version`: condy requires a class-file version supporting Java 11 (major 55+) and a sufficiently new runtime.
2. Search `Constant pool:` for `Dynamic` (tag 17) or `InvokeDynamic` (tag 18).
3. For each `Dynamic`, record its **CP index**, **BSM index**, and **NameAndType index**.
4. Follow `NameAndType` to its name and **field descriptor**.
5. Go to `BootstrapMethods:` and locate the **exact zero-based BSM index**.
6. Follow `bootstrap_method_ref` to the related `MethodHandle` and `Methodref/InterfaceMethodref`.
7. Record the **static argument CP indices** and each value's data type.
8. In method code, find `ldc`, `ldc_w`, or `ldc2_w` pointing to the dynamic entry.
9. On runtime errors, compare the expected type with the BSM result; check nested dependencies, cycles, and post-repackage metadata.
10. Note the class loader/module and actual JAR path so you do not inspect the wrong artifact.

**Distinguish two views:** `javap -v` reveals **class-file metadata**; running `java` reveals **runtime results**. `javap` does not invoke bootstraps, so it cannot prove a bootstrap returns a valid value solely from a `Dynamic #...` line.

## 18. Common Misconceptions

| Misconception | Correct Explanation |
| --- | --- |
| `constant_pool` only stores literal values | It also stores symbolic references and dynamic entries needing resolution |
| `CONSTANT_Dynamic` is a method called on every `ldc` | It is a **value** resolved and reused |
| `CONSTANT_Dynamic` is tag 18 | False; tag is **17**, `invokedynamic` is **18** |
| `bootstrap_method_attr_index=0` is CP index 0 | False; it is the **BSM table index** |
| A condy `NameAndType` holds a method descriptor | False; it holds a **field descriptor** |
| `BootstrapMethods` is only for `invokedynamic` | False; it is also used for `CONSTANT_Dynamic` |
| Each dynamic constant has its own `BootstrapMethods` attribute | False; a class file has **one attribute** holding a table of entries |
| `bootstrap_method_ref` points directly to a `Methodref` | False; it points to a **`MethodHandle`** CP entry |
| Static arguments are Java variables passed when calling `ldc` | False; they are **loadable CP entries** specified in the attribute |
| Java source `static final` automatically means condy | False; `javac` may use `ConstantValue`, `ldc` literals, or `<clinit>` |
| Java 11 has a `condy` keyword | No; condy is a classfile/JVM mechanism |
| `ldc` can load a `long` dynamic constant | No; category-2 `J/D` uses `ldc2_w` |
| The bootstrap must return a `CallSite` | True only for **`invokedynamic`**; condy returns a type-compatible **value** |
| A condy bootstrap is guaranteed to run strictly once | Under races the JVM may invoke it multiple times and pick one result |
| If a bootstrap fails the first time, the second call retries it | Resolution failure is recorded; BSM is not auto-retried |
| A condy must have a non-null `Object` reference | A reference condy can be `null` when its type permits |
| Every cyclic condy produces `BootstrapMethodError` | Per JVMS `5.4.3.6`, a resolution dependency cycle yields `StackOverflowError` |
| Modifying a system property in the bootstrap auto-refreshes condy | Resolution caching does not auto-update with external properties |
| Seeing `BootstrapMethods` proves condy is used | It might only have `InvokeDynamic` from lambdas/string concat |
| `getDeclaredMethods()` on a class inspects CP tags | Reflection does not replace a class-file parser |
| Reusing one BSM across two classes means one shared cache | Resolution is per symbolic reference of each runtime class |
| Calling `ConstantBootstraps.nullConstant(...)` directly tests condy | No; it requires CP tag 17 and the JVM linkage path |
| Condy bypasses module/private access restrictions | `Lookup` and method-handle access remain subject to JVM rules |
| Java 8 can run major 55 class files | No; an older runtime rejects unsupported class-file versions |

## 19. Self-Check Questions (with Answers)

**1.** What is the tag of `CONSTANT_Dynamic`? And which Java version introduced it?

**Answer:** **17**, introduced under JEP 309 in **Java 11**, class-file major **55**.

**2.** What fields does `CONSTANT_Dynamic_info` have?

**Answer:** `u1 tag`, `u2 bootstrap_method_attr_index`, `u2 name_and_type_index` — 5 bytes total.

**3.** Where does `bootstrap_method_attr_index=0` point?

**Answer:** The first entry in `BootstrapMethods.bootstrap_methods[]` of **the same `ClassFile`**, not CP index 0.

**4.** What kind of descriptor does a condy's `name_and_type_index` point to?

**Answer:** A `CONSTANT_NameAndType` containing a **field descriptor** (e.g., `Ljava/lang/String;`, `I`, `J`), not a method descriptor.

**5.** What CP entry type does `BootstrapMethods.bootstrap_method_ref` point to?

**Answer:** `CONSTANT_MethodHandle_info`. The `MethodHandle` has a reference kind and reference index to the corresponding method/field.

**6.** What is the rule for the presence of the `BootstrapMethods` attribute?

**Answer:** A class with at least one `CONSTANT_Dynamic` or `CONSTANT_InvokeDynamic` must have **exactly one** `BootstrapMethods` attribute. A class file may have at most one attribute of that kind.

**7.** If the attribute has one bootstrap method with two static arguments, how many bytes long is its payload?

**Answer:** `u2 count` (2) + `u2 method ref` (2) + `u2 args count` (2) + two `u2` indices (4) = **10 bytes**. The six-byte header is excluded from `attribute_length`.

**8.** What are the values of static arguments `#21` and `#22` in the demo?

**Answer:** `#21 = CONSTANT_String "item-"`, `#22 = CONSTANT_Integer 17`. They are the fourth and fifth arguments after the three JVM-supplied context arguments.

**9.** What first three arguments does the JVM supply to a standard condy bootstrap?

**Answer:** `MethodHandles.Lookup` for the caller context, `String` constant name, and `Class<?>` declared value type.

**10.** Which bytecode should a condy returning `String` use in the demo?

**Answer:** `ldc #19`; the `String` result is pushed onto the stack and then `areturn` runs. If the descriptor were `J`/`D`, `ldc2_w` would be used.

**11.** Why is `afterDefineCalls=0` in the demo?

**Answer:** `Lookup.defineClass` defined the class, yet the demo had not executed `ldc #19` to resolve the constant. That is an observation of the run, not a reason to rely on eager/lazy class initialization outside the contract.

**12.** Is `bootstrapCalls=1` guaranteed on every multithreaded runtime?

**Answer:** No. Concurrent resolution can invoke the BSM multiple times; the JVM installs the result of one invocation onto the shared symbolic reference.

**13.** What happens if the bootstrap returns `Integer` while the condy descriptor is `Ljava/lang/String;`?

**Answer:** The result cannot be converted to `String`; dynamic constant resolution fails, typically with `BootstrapMethodError` caused by `ClassCastException` per the JVMS.

**14.** If the bootstrap throws `IllegalStateException`, will the next `ldc` call retry?

**Answer:** No. The resolution error is recorded; the demo reports `BootstrapMethodError` twice while `FAILURE_CALLS=1`.

**15.** Can a reference condy evaluate to `null`?

**Answer:** Yes, if the descriptor is a **reference type** and the bootstrap legitimately returns `null`; `ConstantBootstraps.nullConstant` illustrates this. For primitive types, `null` is invalid.

**16.** Does `BootstrapMethods` guarantee the class uses `CONSTANT_Dynamic`?

**Answer:** No. The attribute is also used for `CONSTANT_InvokeDynamic`. You must inspect CP entries and bytecode.

**17.** Can a nested condy be used as a static argument?

**Answer:** Yes. The JVM resolves arguments in order before invoking the outer BSM; self-referential cycles are disallowed and can lead to `StackOverflowError` as specified by the JVMS.

**18.** Why should you not use a bootstrap to read an expiring access token?

**Answer:** Resolution results/errors are cached per CP entry and do not auto-refresh when the token rotates; there is also the risk of exposing secrets in bytecode/logs.

**19.** What is the main difference between `CONSTANT_Dynamic` and `CONSTANT_InvokeDynamic`?

**Answer:** Tag 17 produces **a value** with a field descriptor, loaded via `ldc`; tag 18 produces a **`CallSite`** with a method descriptor, used with `invokedynamic`.

**20.** How can you tell the class-file example truly uses condy rather than just calling a normal Java bootstrap method?

**Answer:** Use `javap -v` to confirm `#19 = Dynamic #0:#18`, `BootstrapMethods[0]` pointing to the `MethodHandle`, and `value()` containing `ldc #19`. Runtime testing shows the bootstrap executes during resolution rather than user code calling `Bootstrap.make` directly.

## 20. Official References Still Applicable

- [OpenJDK JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309): introduces `CONSTANT_Dynamic` in Java 11, aimed at extending the constant pool and bootstrap linkage.
- [Java SE 11 JVMS `4.1 — ClassFile](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.1): `ClassFile`, version, constant pool, attributes.
- [Java SE 11 JVMS `4.4.10 — CONSTANT_Dynamic/InvokeDynamic](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.4.10): tags 17/18, `bootstrap_method_attr_index`, `name_and_type_index`.
- [Java SE 11 JVMS `4.7.23 — BootstrapMethods](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.23): binary attribute format, method handle, static arguments, multiplicity.
- [Java SE 11 JVMS `5.4.3.6 — Resolution](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3.6): BSM invocation, context args, conversion, caching, concurrent resolution, and cycles.
- [Java SE 11 JVMS `6.5 — ldc/ldc_w/ldc2_w](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-6.html): instruction types, dynamic constant loading, and category-two values.
- [Oracle Java SE 11 — ConstantBootstraps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/ConstantBootstraps.html): standard helpers for dynamically-computed constants.
- [Oracle Java SE 11 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): caller context, `defineClass`, access rules.
- [Oracle Java SE 11 — MethodHandle](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandle.html): method-handle invocation and argument adaptation.
- [Java SE 26 JVMS `4.4.10 and `4.7.23](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html): confirms condy and `BootstrapMethods` remain in current JVMs; not legacy technology.
- [Oracle Java SE 11 — javap](https://docs.oracle.com/en/java/javase/11/tools/javap.html): inspecting CP, attributes, and method code with `-v`, `-c`, `-p`.

**Takeaway:** `CONSTANT_Dynamic` **tag 17** does not hold a pre-baked value; it holds **BSM table index + NameAndType**. `BootstrapMethods` resides in **class-file attributes**, holding the **`MethodHandle` and static arguments**. The JVM resolves them per the JVMS and installs a value/error for the symbolic reference; subsequent `ldc` instructions read the linked result. Keep **constant-pool indices** distinct from **`BootstrapMethods` indices**, **field descriptors** from **method descriptors**, and condy's **value bootstrap** from invokedynamic's **`CallSite` bootstrap**.
