# Bootstrap Methods, Static Arguments, and Result Types — Dynamic Constants in Java 11+

## 1. What Is a Dynamic Constant (CONSTANT_Dynamic)?

A **dynamic class-file constant**, commonly called **constant dynamic** or **condy**, is an entry in a classfile's *constant pool* whose value is computed by a **bootstrap method (BSM)** when the JVM **resolves** that constant reference. This mechanism was standardized in **JEP 309**, available since **Java 11** (classfile major version **55**), and still applies in modern JVMs.

Unlike a literal string or number written directly in the constant pool, a `CONSTANT_Dynamic` entry **does not store the final value up front**. Instead, it contains:

- **A bootstrap index** pointing to an entry in the `BootstrapMethods` class attribute.
- **A constant name** in `CONSTANT_NameAndType_info`.
- **A field descriptor** indicating the **expected resolved result type** (e.g., `I` for `int`; `Ljava/lang/String;` for `String`).

The JVM resolves the bootstrap method handle and the **static bootstrap arguments**, invokes the bootstrap, **verifies the return value**, and records the resolution result for that reference in the runtime constant pool.

The most important takeaway: **a bootstrap method is not a "start-the-whole-program" method**; it is a callback serving *dynamic linkage* of a specific constant-pool entry.

### Learning Objectives

1. Read the relationship among `CONSTANT_Dynamic`, `BootstrapMethods`, and `ldc`.
2. Correctly explain the three standard bootstrap parameters: `MethodHandles.Lookup`, `String name`, and `Class<?> type`.
3. Understand where **static arguments** are stored and how the JVM prepares them.
4. Distinguish the **result type described by the field descriptor** from the declared return type of the bootstrap method.
5. Recognize valid cases for reference types, primitive types, `null`, and cases throwing `BootstrapMethodError`.
6. Understand **resolution caching**, errors, access permissions, and multithreading effects.
7. Run a real Java 11 classfile containing `CONSTANT_Dynamic` — without confusing it with simply calling an ordinary Java method.

## 2. Classfile Structure: From Constant Pool to Bootstrap Method

### 2.1. CONSTANT_Dynamic_info (tag 17)

In **JVMS `4.4.10**, the entry has the form:

```text
CONSTANT_Dynamic_info {
    u1 tag;                           // = 17
    u2 bootstrap_method_attr_index;   // 0-based index in BootstrapMethods
    u2 name_and_type_index;           // Name + field descriptor
}
```

`bootstrap_method_attr_index` **is not a byte offset or a Java method name**; it is the index of an element in the `bootstrap_methods` array inside the class-level attribute.

`name_and_type_index` points to a `CONSTANT_NameAndType_info`, for example:

```text
Name: MESSAGE
Descriptor: Ljava/lang/String;

Name: COUNT
Descriptor: I
```

This is a **field descriptor**, not a **method descriptor**. The constant value can have a primitive type or a reference type, but **cannot have type `void`**.

### 2.2. BootstrapMethods Attribute

A classfile containing a `CONSTANT_Dynamic` or `CONSTANT_InvokeDynamic` entry must have **exactly one** class-level `BootstrapMethods` attribute; this attribute holds the table of bootstrap specifiers:

```text
BootstrapMethods:
  entry 0:
    bootstrap_method_ref   = MethodHandle(greeting)
    bootstrap_arguments    = ["hello:", 7]

  entry 1:
    bootstrap_method_ref   = MethodHandle(triple)
    bootstrap_arguments    = [7]

  entry 2:
    bootstrap_method_ref   = MethodHandle(wrongType)
    bootstrap_arguments    = []

  entry 3:
    bootstrap_method_ref   = MethodHandle(ConstantBootstraps.nullConstant)
    bootstrap_arguments    = []
```

**This is a diagram**, not full bytecode syntax. Each entry has:

```text
u2 bootstrap_method_ref;
u2 num_bootstrap_arguments;
u2 bootstrap_arguments[num_bootstrap_arguments];
```

`bootstrap_method_ref` points to `CONSTANT_MethodHandle_info`; `bootstrap_arguments` are **constant-pool indices of loadable constants**. The JVM resolves them and passes the **actual values** to the bootstrap method.

A single `BootstrapMethods` table can serve **multiple `CONSTANT_Dynamic` entries**, and entries can have differing numbers/types of static arguments. A classfile can use `CONSTANT_Dynamic` and `CONSTANT_InvokeDynamic` at the same time.

### 2.3. Overall Processing Flow

```text
Classfile major 55 (Java 11)
        |
        v
CONSTANT_Dynamic (tag 17)
    ├─ NameAndType: MESSAGE : Ljava/lang/String;
    └─ bootstrap_method_attr_index: 0
                   |
                   v
BootstrapMethods[0]
    ├─ MethodHandle -> CondyBootstrapDemo.greeting(...)
    └─ static arguments -> "hello:", 7
                   |
                   v
JVM resolution:
    (Lookup caller, "MESSAGE", String.class, "hello:", 7)
                   |
                   v
Bootstrap result: "hello:MESSAGE#7@CondyGenerated"
                   |
                   v
Check String type, cache resolution
                   |
                   v
ldc_w -> resolved String
```

**The value from the bootstrap does not have to be a literal pre-stored in the classfile**. The bootstrap can return a reference or primitive matching the specified target type. However, value computation must obey security constraints, access permissions, determinism, and application error handling.

## 3. Contract of a Bootstrap Method for Constant Dynamic

### 3.1. The Three Standard Parameters

Typical form of a bootstrap method on Java 11:

```java
public static Object bootstrap(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type,
        Object... staticArgs) {
    // Compute/look up a result compatible with type.
    return /* value */;
}
```

This is an **illustrative signature snippet**, not a standalone program; the `return` part must be replaced with a validly typed value. **The first three arguments are supplied by the JVM**:

| Argument | Meaning | Example |
| --- | --- | --- |
| `lookup` | Lookup context of **the class containing the `CONSTANT_Dynamic` reference**, used for access checks when needed | `lookup.lookupClass() == CondyGenerated.class` |
| `name` | Constant name from `CONSTANT_NameAndType` | `"MESSAGE"` |
| `type` | `Class<?>` representing the **desired result type** from the *field descriptor* | `String.class`, `int.class`, `int[].class` |
| Remaining arguments | **Static arguments** listed by the classfile, in exact order | `"hello:"`, `7` |

**Java 11 JVMS note:** the first parameter of the method handle used to resolve a **dynamic constant** must have type `MethodHandles.Lookup`; otherwise resolution fails with `BootstrapMethodError`. The form above is a common convention; do not assume every bootstrap method must declare exact identical parameter types matching a single template: the invocation is prepared with `MethodHandle.invokeWithArguments` semantics, allowing appropriate type conversions or varargs handles.

An important difference when compared with `invokedynamic`: the third parameter of a **dynamic constant** bootstrap is `Class<?>`, whereas a **dynamic call site** bootstrap receives a `MethodType` describing the method signature. Do not take an `invokedynamic` bootstrap and use it for condy without checking how it receives arguments and what result type it returns.

### 3.2. Why Is `lookup.lookupClass()` Not the Class Declaring the Bootstrap?

Given a classfile `CondyGenerated` containing `ldc_w #MESSAGE`, the bootstrap method can live in a **different** class, such as `CondyBootstrapDemo.greeting`. However, `lookup` represents **the class performing constant-pool resolution** — namely `CondyGenerated`.

Example:

```java
public static String greeting(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type,
        String prefix,
        int number) {

    if (type != String.class) {
        throw new IllegalArgumentException("Expected String");
    }
    return prefix + name + "#" + number
            + "@" + lookup.lookupClass().getSimpleName();
}
```

The snippet above is a **method fragment** requiring `import java.lang.invoke.MethodHandles`; the full version is in Section 8. When the classfile contains constant name `MESSAGE` and static args `"hello:"` and `7`, it returns:

```text
hello:MESSAGE#7@CondyGenerated
```

Do not assume `lookup.lookupClass()` is `CondyBootstrapDemo.class` just because the bootstrap code is written in that class. When the bootstrap performs lookups or private access, Java modules and actual accessibility must still obey JVM rules; `Lookup` is not a "license to open every private member" in any class.

### 3.3. Must a Bootstrap Method Return `Object`?

**No.** A bootstrap can be declared to return `String`, `Integer`, or `Object`, provided the method handle invocation and **conversion of the result to the constant type** are valid.

Examples from the full program:

```java
public static String greeting(
        MethodHandles.Lookup lookup, String name,
        Class<?> type, String prefix, int number) {
    return prefix + name + "#" + number;
}

public static Object triple(
        MethodHandles.Lookup lookup, String name,
        Class<?> type, int base) {
    return Integer.valueOf(base * 3);
}
```

These snippets illustrate the idea; the actual methods in the demo also check the type and track call counts. The constant `COUNT:I` requests an **`int`**, yet the bootstrap returns an `Object` holding an `Integer`, and the JVM performs the appropriate conversion such as unboxing to yield `int`.

This is not an unchecked cast: if an object is returned that **cannot be converted to the requested type**, resolution must fail.

## 4. Static Arguments: Where Are They "Static" and When Are They Passed?

### 4.1. Static Does Not Mean Restricted to Primitives or `String`

**Static arguments** are determined by the **classfile constant pool**, unlike runtime arguments passed by application code when calling a Java method.

Entries usable as bootstrap arguments include **loadable constants**, such as:

- `CONSTANT_String`: strings.
- `CONSTANT_Integer`, `CONSTANT_Long`, `CONSTANT_Float`, `CONSTANT_Double`: numeric values, boxed/converted as appropriate for the method handle call.
- `CONSTANT_Class`: resolved `Class<?>` object.
- `CONSTANT_MethodType`: `MethodType`.
- `CONSTANT_MethodHandle`: `MethodHandle`.
- **Another `CONSTANT_Dynamic`**: the value of one dynamic constant can serve as a **static argument** to a subsequent dynamic constant.

Example:

```text
BootstrapMethods[0] arguments:
  #String("hello:")
  #Integer(7)
```

For a bootstrap whose last two parameters are `String prefix` and `int number`, the JVM can pass `"hello:"` and `7` respectively.

Do not confuse **"static arguments"** with a `static` field of a Java class. `static arguments` is classfile/BSM terminology, not a requirement that a Java field be declared `static`.

### 4.2. Order and Arity

The JVM assembles:

```text
[ lookup, name, type, staticArg0, staticArg1, ... ]
```

in the exact **order of bootstrap arguments** in the classfile. If the bootstrap declares:

```java
bootstrap(Lookup lookup, String name, Class<?> type,
          String prefix, int count)
```

but the classfile supplies `[7, "hello:"]` instead of `["hello:", 7]`, type conversion may fail. If arguments are missing or extra and not accepted by the method handle, resolution also fails.

Do not assume the JVM will convert `String` to `int` by parsing `"7"` for you. Valid conversions are those of `MethodHandle.invokeWithArguments`, not arbitrary deserialization.

### 4.3. A Dynamic Constant as a Static Argument: Nesting

A bootstrap argument can be **another `CONSTANT_Dynamic`**. When resolving the outer constant, the JVM must resolve the dependent arguments **before invoking the outer bootstrap**.

```text
OUTER : Ljava/lang/String;
  └─ static argument -> INNER : I
       └─ bootstrap INNER -> 21
  └─ bootstrap OUTER(..., 21) -> "result:21"
```

This is a conceptual diagram, not bytecode in the demo program. Dependencies are resolved according to the classfile model, not by the JVM evaluating an arbitrary "Java expression".

Per **JVMS `5.4.3.6**, direct or indirect cycles among dynamic constants in bootstrap arguments **are not supported** and throw `StackOverflowError` per resolution rules. Therefore, never create a self-referential condy graph when building a classfile generator.

### 4.4. You Cannot Put an Arbitrary Object Directly into the Constant Pool

An arbitrary Java array, service instance, connection, or business object **cannot** be embedded verbatim into `bootstrap_arguments` as a classfile literal. The constant pool only accepts standard **loadable** structures; the bootstrap can **construct or look up the resulting object** when invoked, or receive the result of a dependent dynamic constant.

If large or arbitrary data needs to be supplied, consider designing the data source and classloader/caching constraints rather than stuffing runtime objects into the classfile.

## 5. Result Types and JVM Verification Rules

### 5.1. The Type in `CONSTANT_Dynamic` Is a Field Descriptor

Examples:

| Entry | Descriptor | JVM Passes for `type` Parameter | Valid Resolved Values |
| --- | --- | --- | --- |
| `MESSAGE` | `Ljava/lang/String;` | `String.class` | `String` or `null` |
| `COUNT` | `I` | `int.class` | A value convertible to `int` per JVMS |
| `ENABLED` | `Z` | `boolean.class` | Appropriate boolean value |
| `BUFFER` | `[B` | `byte[].class` | `byte[]` or `null` |
| `EMPTY` | `Ljava/lang/String;` | `String.class` | `null` is permitted |

**Descriptor `V` (`void`) is invalid** for a dynamic constant because `CONSTANT_Dynamic` uses a **field descriptor**.

The JVM **does not require** the name `COUNT` to have any semantic relationship to `int`; the name is metadata usable by bootstrap logic. The mandatory condition is that the **entry's target type** can accept the value returned by the bootstrap under resolution rules.

### 5.2. `Object` with Primitive Types

Code snippet:

```java
public static Object triple(MethodHandles.Lookup lookup,
                            String name, Class<?> type, int base) {
    if (type != int.class) {
        throw new IllegalArgumentException("Expected int");
    }
    return Integer.valueOf(base * 3);
}
```

The constant `COUNT:I` can receive value `21` from the bootstrap as an `Integer` thanks to appropriate method-handle/JVM conversion. When bytecode executes `ldc_w` for this entry, the JVM pushes **an `int`**, not a reference to `Integer`, onto the operand stack. This is verified by the `number()` method returning `int` in Section 8.

If `CONSTANT_Dynamic` has descriptor `J` (`long`) or `D` (`double`), loading the two-slot constant uses opcode `ldc2_w`, unlike `ldc`/`ldc_w` for one-slot constants such as `int` or references.

### 5.3. `null` Is Valid When `type` Is a Reference

`java.lang.invoke.ConstantBootstraps.nullConstant` in Java 11 has the signature:

```java
public static Object nullConstant(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type)
```

It can return `null` for a **reference type**. For instance, `EMPTY:Ljava/lang/String;` can resolve to `null`; this is a valid value for `String`. However, `null` **cannot** represent `int`, `boolean`, or another primitive; conversion to a primitive must fail with `BootstrapMethodError`.

This differs from `invokedynamic`: a call-site bootstrap must return a **non-null** `CallSite` with a matching `MethodType`, whereas a dynamic constant can legitimately resolve to `null` if its type is a reference type.

### 5.4. Returning the Wrong Type: `BootstrapMethodError`

If the constant expects `String` but the bootstrap returns `Integer`:

```java
public static Object wrongType(MethodHandles.Lookup lookup,
                               String name, Class<?> type) {
    return Integer.valueOf(99);
}
```

When the JVM checks/converts the result for `WRONG:Ljava/lang/String;`, the `Integer` value cannot become a `String`. Per **JVMS `5.4.3.6**, type conversion errors (such as `ClassCastException` or `NullPointerException` during unboxing) cause resolution to fail with **`BootstrapMethodError`**.

If the bootstrap itself throws an exception that is not an `Error`, the JVM normally wraps it in `BootstrapMethodError` with the corresponding cause. If the bootstrap itself throws an `Error`, the error rules differ: do not assume every `Error` is wrapped again.

**Do not catch `BootstrapMethodError` to continue a normal execution path with a dummy result**, as this typically indicates a linkage, classfile, or bootstrap configuration bug. Fix the root cause by checking the entry name, descriptor, method handle, and static arguments.

## 6. Resolution Timing, Caching, and Concurrency

### 6.1. Not Equivalent to a Static Initializer

`CONSTANT_Dynamic` is a **symbolic reference in the runtime constant pool**. It is resolved when the JVM needs the reference; the JVM may carry out linking/resolution steps per the specification, so **do not treat "the first method call" as an absolute schedule** across all JVMs.

It is **different** from `static { ... }` or ordinary `static final` field initialization via `<clinit>`. A class can be loaded, verified, or initialized without all of its dynamic constants necessarily being resolved. Observing bootstrap log ordering in a single run **must not** be relied on as an application initialization-order contract.

In the demo: after `MethodHandles.lookup().defineClass(bytes)`, the counters are `0/0`; calling `message()` and `number()` causes them to resolve. This is **an observed result of the tested runtime**, not a promise that every JVM defers until the exact same point.

### 6.2. Resolution Results Are Cached per Symbolic Reference

**JVMS `5.4.3** specifies: once a symbolic reference to a dynamic constant resolves successfully, subsequent uses of **that same reference in the runtime constant pool** obtain the same **resolved value**; it is not resolved from scratch again.

In the demo, calling `message()` twice for the same entry results in `greeting` running **once** along the sequential path; calling `number()` twice behaves similarly.

**Do not equate "each entry resolves once" with "the bootstrap method can only be called once in the entire program".** Multiple distinct constant-pool entries can share one bootstrap method; each entry still has its own resolution. Different classes or different classloaders have separate runtime constant pools.

### 6.3. Multiple Threads Can Invoke the Bootstrap Concurrently

A subtle point in **JVMS `5.4.3.6**: if multiple threads concurrently trigger resolution of a dynamic constant, the JVM **may invoke the bootstrap method handle concurrently multiple times** and then **choose one result** to install; the other results are discarded.

Therefore a bootstrap should:

- Avoid unsafe side effects, or use appropriate concurrency control / idempotency.
- Not treat an unsynchronized global counter as proof that the bootstrap strictly ran once.
- If returning a mutable object, define ownership, safe publication, and reference-sharing semantics.
- Avoid depending on resolution order between different entries.
- Not rely on unspecified internal runtime behavior to manage connections, transactions, or resources.

**This is not application-level memoization keyed by method name.** The cache belongs to the JVM's **symbolic reference**, so keeping a static field in the bootstrap class or calling the bootstrap directly has different semantics.

### 6.4. Resolution Failures Are Also Recorded

If a symbolic reference fails to resolve, subsequent attempts to reuse that reference continue to fail per the JVM mechanism; the JVM does not "retry the bootstrap until it succeeds". Do not expect changing runtime configuration and calling the same `ldc` again to fix a failed entry automatically.

In the demo, `invalid()` throws `BootstrapMethodError` due to the wrong result type. The example only tests the first error case; the cached failure rule is explained from the JVMS rather than inferred from a single console output line.

## 7. Comparison with Traditional Constants and `invokedynamic`

| Feature | Literal Constant / `ConstantValue` | `CONSTANT_Dynamic` | `CONSTANT_InvokeDynamic` |
| --- | --- | --- | --- |
| Purpose | Represent a pre-existing constant directly understood by the JVM | Compute **a value** at resolution | Compute **a call site** for dynamic invocation |
| Constant pool tag | `String`/`Integer`/`Class`... by kind | **17** | **18** |
| Name and type | Depends on entry kind | **Field descriptor** | **Method descriptor** |
| Bootstrap | Not needed for simple literals | Yes, returns value convertible to type | Yes, returns `CallSite` matching method type |
| Typical third parameter | No bootstrap | **`Class<?>`** | **`MethodType`** |
| Bytecode used | `ldc`, `getstatic`... by constant | `ldc`/`ldc_w`/`ldc2_w` and other loadable contexts | **`invokedynamic`** |
| Final value type | Constant/field type | Primitive, reference; `null` valid for reference | Non-null `CallSite`, matching method type |
| Result retention | Per traditional constant mechanics | Caches **resolution of symbolic reference** | Links **call site** per `invokedynamic` rules |

### 7.1. A Java Source Constant Variable Is Not Condy

In Java source:

```java
public static final int LIMIT = 10;
public static final String LABEL = "ready";
```

Values forming a **compile-time constant expression** have their own rules (JLS), and the compiler can inline literals into bytecode at use sites. This does not mean `javac` always generates `CONSTANT_Dynamic` for every `static final`. Nor does a `static final` field with a runtime initializer **automatically become condy** merely because it is not a compile-time constant.

**There is no simple Java 11 source syntax like `condy(...)` to declare `CONSTANT_Dynamic`**. Real condy occurrences typically come from compilers, bytecode tools, language runtimes, or classfile generators. In Java 11, you can use a library like an ASM version supporting tag 17 or construct the classfile per JVMS; this article uses a minimal generator so no dependency downloads are needed.

### 7.2. Why Not Use `invokedynamic` Instead?

`invokedynamic` links **method invocations** via a `CallSite`, suitable for call sites/dispatch whose target may vary. Condy solves the problem of **obtaining a value**, such as a `MethodHandle`, `VarHandle`, `Class`, enum, metadata descriptor object, or primitive.

Both use `BootstrapMethods`, yet **their return types must not be swapped**: a `String` condy does not return a `CallSite`; an `invokedynamic` bootstrap does not take `Class<?>` merely because the first three parameters look similar.

## 8. Runnable Java 11 Program: Creating `CONSTANT_Dynamic` and Testing Bootstraps

The following example is standalone, **uses no JDK internal APIs**, and downloads no ASM or external libraries. It builds a minimal version 55 classfile using `DataOutputStream`, loads that class via `MethodHandles.Lookup.defineClass`, and uses reflection to invoke four methods containing `ldc_w` for four dynamic constants.

**Tested cases:**

1. `MESSAGE:Ljava/lang/String;` uses bootstrap `greeting(Lookup, String, Class, String, int)` with static args `"hello:"` and `7`. Result is a `String`.
2. `COUNT:I` uses bootstrap `triple(Lookup, String, Class, int)`, receiving static arg `7` and returning `Integer(21)` for the JVM to convert to `int`.
3. `EMPTY:Ljava/lang/String;` uses `ConstantBootstraps.nullConstant` with **0 static args** and returns a valid `null`.
4. `WRONG:Ljava/lang/String;` uses a bootstrap intentionally returning `Integer(99)`, rejected by the JVM with `BootstrapMethodError`.
5. Calls the two valid constants again on one thread and verifies the bootstrap **is not called again on subsequent use**.

**Scope note:** the generator emits just the structure needed for the example (small static methods, no branches, simple constant pool, classfile version 55). It is **not a production classfile generation library**: it does not deduplicate constant-pool entries, does not validate all JVMS limits, and does not support all opcodes/attributes/types. When generating production bytecode, use a maintained tool supporting the target Java version.

### 8.1. Complete Code — `CondyBootstrapDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public class CondyBootstrapDemo {
    private static int textCalls;
    private static int numberCalls;
    private static int badCalls;

    public static String greeting(MethodHandles.Lookup lookup, String name,
                                  Class<?> type, String prefix, int number) {
        textCalls++;
        if (type != String.class) {
            throw new IllegalArgumentException("Expected String");
        }
        return prefix + name + "#" + number
                + "@" + lookup.lookupClass().getSimpleName();
    }

    public static Object triple(MethodHandles.Lookup lookup, String name,
                                Class<?> type, int base) {
        numberCalls++;
        if (type != int.class || !name.equals("COUNT")) {
            throw new IllegalArgumentException("Expected COUNT:int");
        }
        return Integer.valueOf(base * 3);
    }

    public static Object wrongType(MethodHandles.Lookup lookup, String name,
                                   Class<?> type) {
        badCalls++;
        return Integer.valueOf(99); // Wrong type for a String constant.
    }

    private static class Pool {
        final ByteArrayOutputStream data = new ByteArrayOutputStream();
        final DataOutputStream out = new DataOutputStream(data);
        int count = 1;

        int utf(String value) throws Exception {
            int index = count++;
            out.writeByte(1);
            out.writeUTF(value);
            return index;
        }

        int clazz(String internalName) throws Exception {
            int n = utf(internalName), index = count++;
            out.writeByte(7);
            out.writeShort(n);
            return index;
        }

        int nameType(String name, String descriptor) throws Exception {
            int n = utf(name), t = utf(descriptor), index = count++;
            out.writeByte(12);
            out.writeShort(n);
            out.writeShort(t);
            return index;
        }

        int string(String value) throws Exception {
            int u = utf(value), index = count++;
            out.writeByte(8);
            out.writeShort(u);
            return index;
        }

        int integer(int value) throws Exception {
            int index = count++;
            out.writeByte(3);
            out.writeInt(value);
            return index;
        }

        int methodRef(String owner, String name, String descriptor)
                throws Exception {
            int c = clazz(owner), n = nameType(name, descriptor);
            int index = count++;
            out.writeByte(10);
            out.writeShort(c);
            out.writeShort(n);
            return index;
        }

        int staticHandle(int methodRef) throws Exception {
            int index = count++;
            out.writeByte(15);
            out.writeByte(6); // REF_invokeStatic
            out.writeShort(methodRef);
            return index;
        }

        int dynamic(int bootstrapIndex, String name, String fieldDescriptor)
                throws Exception {
            int n = nameType(name, fieldDescriptor);
            int index = count++;
            out.writeByte(17); // CONSTANT_Dynamic
            out.writeShort(bootstrapIndex);
            out.writeShort(n);
            return index;
        }
    }

    private static void addMethod(DataOutputStream out, int nameIndex,
                                  int descriptorIndex, int codeIndex,
                                  int dynamicIndex, int returnOpcode)
            throws Exception {
        byte[] code = new byte[] {
            0x13, (byte) (dynamicIndex >>> 8),
            (byte) dynamicIndex, (byte) returnOpcode
        }; // ldc_w <constant-pool-index>; areturn / ireturn

        out.writeShort(0x0009);  // public static
        out.writeShort(nameIndex);
        out.writeShort(descriptorIndex);
        out.writeShort(1);       // One Code attribute
        out.writeShort(codeIndex);
        out.writeInt(12 + code.length);
        out.writeShort(1);       // max_stack
        out.writeShort(0);       // max_locals
        out.writeInt(code.length);
        out.write(code);
        out.writeShort(0);       // exception_table_length
        out.writeShort(0);       // Code attributes
    }

    private static byte[] generate() throws Exception {
        Pool cp = new Pool();
        int self = cp.clazz("CondyGenerated");
        int object = cp.clazz("java/lang/Object");
        int codeAttribute = cp.utf("Code");
        int bootstrapAttribute = cp.utf("BootstrapMethods");

        String head = "(Ljava/lang/invoke/MethodHandles$Lookup;"
                + "Ljava/lang/String;Ljava/lang/Class;";

        int greetingHandle = cp.staticHandle(cp.methodRef(
                "CondyBootstrapDemo", "greeting",
                head + "Ljava/lang/String;I)Ljava/lang/String;"));
        int numberHandle = cp.staticHandle(cp.methodRef(
                "CondyBootstrapDemo", "triple",
                head + "I)Ljava/lang/Object;"));
        int badHandle = cp.staticHandle(cp.methodRef(
                "CondyBootstrapDemo", "wrongType",
                head + ")Ljava/lang/Object;"));
        int nullHandle = cp.staticHandle(cp.methodRef(
                "java/lang/invoke/ConstantBootstraps", "nullConstant",
                head + ")Ljava/lang/Object;"));

        int prefix = cp.string("hello:");
        int seven = cp.integer(7);

        int message = cp.dynamic(0, "MESSAGE", "Ljava/lang/String;");
        int count = cp.dynamic(1, "COUNT", "I");
        int invalid = cp.dynamic(2, "WRONG", "Ljava/lang/String;");
        int nullable = cp.dynamic(3, "EMPTY", "Ljava/lang/String;");

        int nameMessage = cp.utf("message");
        int refString = cp.utf("()Ljava/lang/String;");
        int nameNumber = cp.utf("number");
        int refInt = cp.utf("()I");
        int nameInvalid = cp.utf("invalid");
        int nameNullable = cp.utf("nullable");

        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        out.writeInt(0xCAFEBABE);
        out.writeShort(0);       // minor version
        out.writeShort(55);      // Java 11 classfile
        out.writeShort(cp.count);
        out.write(cp.data.toByteArray());
        out.writeShort(0x0021);  // ACC_PUBLIC | ACC_SUPER
        out.writeShort(self);
        out.writeShort(object);
        out.writeShort(0);       // interfaces
        out.writeShort(0);       // fields
        out.writeShort(4);       // methods

        addMethod(out, nameMessage, refString,
                codeAttribute, message, 0xB0);
        addMethod(out, nameNumber, refInt,
                codeAttribute, count, 0xAC);
        addMethod(out, nameInvalid, refString,
                codeAttribute, invalid, 0xB0);
        addMethod(out, nameNullable, refString,
                codeAttribute, nullable, 0xB0);

        out.writeShort(1);       // One class-level attribute
        out.writeShort(bootstrapAttribute);
        out.writeInt(24);        // 2 + (8 + 6 + 4 + 4)
        out.writeShort(4);       // Four bootstrap entries

        out.writeShort(greetingHandle);
        out.writeShort(2);
        out.writeShort(prefix);
        out.writeShort(seven);

        out.writeShort(numberHandle);
        out.writeShort(1);
        out.writeShort(seven);

        out.writeShort(badHandle);
        out.writeShort(0);

        out.writeShort(nullHandle);
        out.writeShort(0);
        out.flush();
        return buffer.toByteArray();
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        byte[] code = generate();

        // Write classfile to current directory for javap inspection.
        Files.write(Path.of("CondyGenerated.class"), code);
        Class<?> generated =
                MethodHandles.lookup().defineClass(code);

        check(textCalls == 0 && numberCalls == 0,
                "Bootstrap called too soon");
        System.out.println("before resolution = "
                + textCalls + "/" + numberCalls);

        Method message = generated.getMethod("message");
        String first = (String) message.invoke(null);
        String second = (String) message.invoke(null);
        check(Objects.equals(first,
                        "hello:MESSAGE#7@CondyGenerated")
                        && first == second
                        && textCalls == 1,
                "Text constant not cached");
        System.out.println("text result = " + first);
        System.out.println("text bootstrap calls = " + textCalls);

        Method number = generated.getMethod("number");
        int n1 = (Integer) number.invoke(null);
        int n2 = (Integer) number.invoke(null);
        check(n1 == 21 && n2 == 21 && numberCalls == 1,
                "Primitive constant not resolved");
        System.out.println("int result = " + n1);
        System.out.println("int bootstrap calls = " + numberCalls);

        check(generated.getMethod("nullable").invoke(null) == null,
                "Reference-typed constant may be null");
        System.out.println("null reference = true");

        Method bad = generated.getMethod("invalid");
        boolean rejected = false;
        try {
            bad.invoke(null);
        } catch (InvocationTargetException error) {
            rejected = error.getCause()
                    instanceof BootstrapMethodError;
        }
        check(rejected && badCalls == 1,
                "Wrong return type not rejected");
        System.out.println("wrong type rejected = true");
        System.out.println("ALL CHECKS PASSED");
    }
}
```

This program **does not create a `CondyGenerated` constructor** because all four defined methods are `public static`, and no instance needs to be created. `MethodHandles.Lookup.defineClass(bytes)` is available in Java 11; the generated class shares the appropriate package and class loader with the lookup. The demo uses the default package to avoid package configuration; using the default package is **not** recommended for production code.

**Compile and run commands:**

```bash
javac --release 11 CondyBootstrapDemo.java
java CondyBootstrapDemo
```

**Verified output with a Java 11 classfile:**

```text
before resolution = 0/0
text result = hello:MESSAGE#7@CondyGenerated
text bootstrap calls = 1
int result = 21
int bootstrap calls = 1
null reference = true
wrong type rejected = true
ALL CHECKS PASSED
```

**Note:** class `CondyBootstrapDemo` has Java source and is compiled with `javac --release 11`; class `CondyGenerated` is **dynamically generated bytecode** written out as `CondyGenerated.class` in the **working directory** for inspection. The demo uses Java 11+ runtime and needs no external libraries. Delete `CondyGenerated.class` after inspection if not needed. The generated class has a fixed name: run each execution in a fresh JVM, without attempting to call `defineClass` twice with the same name in one loader.

### 8.2. Verifying with `javap`

Run after the `java` command:

```bash
javap -v -p CondyGenerated
```

In the verified output, `javap` displays:

```text
major version: 55
...
#41 = Dynamic            #0:#40         // #0:MESSAGE:Ljava/lang/String;
#45 = Dynamic            #1:#44         // #1:COUNT:I
#49 = Dynamic            #2:#48         // #2:WRONG:Ljava/lang/String;
#53 = Dynamic            #3:#52         // #3:EMPTY:Ljava/lang/String;
...
0: ldc_w         #41                 // Dynamic #0:MESSAGE:Ljava/lang/String;
...
0: ldc_w         #45                 // Dynamic #1:COUNT:I
...
BootstrapMethods:
  ...
```

The **specific constant pool indices** like `#41` and `#45` may change if the generator or tool is modified; **do not** treat them as a stable API. What to look at is:

- `major version: 55` → Java 11-compatible classfile.
- `Dynamic` → genuine constant-pool tag **17**, not a fake name string.
- `#0:MESSAGE:Ljava/lang/String;` and `#1:COUNT:I` → bootstrap index, name, and **field descriptor**.
- `ldc_w` → bytecode loading the dynamic constant. For descriptor `I`, `ireturn` returns the primitive result.
- `BootstrapMethods:` → table of method handles and static arguments used by the JVM during resolution.

### 8.3. Why Does the Example Also Test a Type Mismatch?

If you only wrote a bootstrap and **called `greeting(...)` directly in `main`**, the program would test string concatenation logic but **would not prove the `CONSTANT_Dynamic` mechanism works**.

Here, the classfile has real `CONSTANT_Dynamic` entries, `ldc_w` bytecode, the `BootstrapMethods` attribute, BSM method handles, and static arguments. When `invalid()` loads `WRONG:Ljava/lang/String;`, **the JVM** checks the type itself and throws `BootstrapMethodError`; the application does not manually write `throw new BootstrapMethodError(...)`. This demonstrates **this is a JVM contract**, not merely a Java function convention.

## 9. Built-in `ConstantBootstraps` in JDK 11

Java 11 provides `java.lang.invoke.ConstantBootstraps` — a standard set of bootstrap methods that compilers/tools can use when describing condy:

| Method | Role |
| --- | --- |
| `nullConstant(Lookup, String, Class<?>)` | Produces `null` for a reference-typed constant |
| `primitiveClass(Lookup, String, Class<?>)` | Produces a `Class` mirror for a primitive type by descriptor |
| `enumConstant(Lookup, String, Class<E>)` | Looks up an enum constant by name and enum type |
| `getStaticFinal(...)` | Retrieves a static final field value per appropriate rules |
| `invoke(...)` | Invokes a method handle with specified arguments to produce a result |
| `fieldVarHandle(...)` | Creates a `VarHandle` for an instance field |
| `staticFieldVarHandle(...)` | Creates a `VarHandle` for a static field |
| `arrayVarHandle(...)` | Creates a `VarHandle` for an array element |

**Do not assume every version of `ConstantBootstraps` has the exact same set of methods**: when targeting Java 11, consult the **Java 11** Javadoc. For example, `explicitCast` appears in newer JDK APIs; do not write code calling it and claim it compiles with `--release 11`.

For `nullConstant`, the classfile example in Section 8 actually uses a `CONSTANT_MethodHandle` pointing to the JDK method; there is no need to write a custom bootstrap for the `null` case.

### 9.1. Why Shouldn't You Write a Custom Bootstrap for Everything?

Custom bootstrap methods are useful when the result must be computed from metadata, lookup context, or combined complex logic. However, if the requirement is simply `null`, an enum, a primitive class mirror, a `VarHandle`, or accessing a static final field, the standard bootstraps usually involve **less code and fewer mistakes**.

Using a custom BSM requires attention to:

- Access permissions of the method handle and lookup.
- Types and number of static arguments.
- First-time resolution cost.
- Possible repeated invocations when multiple threads resolve the same reference.
- Mutable results being cached and shared.
- Type mismatch error handling and exceptions.

Do not use a BSM as an arbitrary global constructor opening files/network/transactions whenever a class loads; resolution timing and concurrency are unsuitable for many application lifecycle tasks.

## 10. Common Errors and Diagnostics

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `BootstrapMethodError` as soon as `ldc` executes | Bootstrap returned wrong type, lacked access, or had mismatched signature/config | Inspect cause, descriptor, method handle, static args, and access rights |
| Third parameter is not what was expected | Confused condy's `Class<?>` with invokedynamic's `MethodType` | For `CONSTANT_Dynamic`, use `Class<?> type` |
| `MethodType` passed instead of `Class<?>` | Used a call-site bootstrap model | Distinguish tag 17 and 18, field descriptor vs method descriptor |
| `ClassCastException`/`BootstrapMethodError` on result type | Value cannot be converted to the descriptor | Return the matching reference or primitive wrapper |
| `null` used for an `int` constant | Primitives do not accept null | Choose an appropriate numeric value; null is for references only |
| `NoSuchMethodError` or MethodHandle error | Bootstrap method owner/name/descriptor mismatch | Use the exact method descriptor, validate classfile |
| `IllegalAccessError` | JVM denies the bootstrap handle from referencing the needed method | Check visibility/module/nest and proper `Lookup` context |
| JVM rejects classfile | Missing `BootstrapMethods`, invalid index/tag/field descriptor/attribute length | Read JVMS `4.4.10/`4.7.23, inspect with `javap -v` |
| Bootstrap runs a different number of times than expected | Multiple CP entries, multiple loaders, or concurrency | Cache is per symbolic reference; bootstrap side effects must be safe |
| Constant not resolved when expected | Resolution timing is not an application scheduler | Do not rely on BSM timing to run startup tasks |
| Same bootstrap used, yet not the same value | Different name/type/static args or different classloader | Distinguish runtime constant-pool references |
| Cycle among dynamic arguments | INNER depends back on OUTER | Avoid dependency cycles; the JVMS may throw `StackOverflowError` |
| Demo calls bootstrap directly without seeing a Dynamic entry | No `CONSTANT_Dynamic` created in the classfile | Use a bytecode tool/classfile generator and view with `javap -v` |
| `ldc_w` used for `long`/`double` dynamic constant | Wrong opcode for a two-slot type | Use `ldc2_w` with `J`/`D` |
| Classfile major 52 used while containing tag 17 | Version does not support condy | Choose classfile major 55+ for Java 11 |
| Compile-time `static final` mistaken for condy | `ConstantValue`, `<clinit>`, and condy are distinct mechanisms | Inspect the real classfile with `javap -v` |

**When errors occur, inspect the deeper cause:** `BootstrapMethodError.getCause()`, stack traces, and the underlying exception from the BSM typically pinpoint wrong argument counts, lookup errors, or incompatible results. Never swallow `LinkageError`/`BootstrapMethodError` and continue business logic with an arbitrary "safe default" without evaluating the consequences.

## 11. Checklist for Writing or Reviewing a Bootstrap Method

1. **Identify the entry kind:** `CONSTANT_Dynamic` (tag 17), not `CONSTANT_InvokeDynamic` (tag 18).
2. **Name and descriptor:** `CONSTANT_NameAndType` has a valid **field descriptor**, not a method descriptor.
3. **BSM handle:** points to a method/constructor resolvable by the JVM with appropriate access permissions.
4. **Leading arguments:** `MethodHandles.Lookup` for the caller class, `String name`, `Class<?> type`. Verify the exact passed type.
5. **Static args:** consist solely of loadable constants, passed in exact order; may include dependent condy entries.
6. **Data conversion:** handle `int`, `long`, `boolean`, reference types, and `null` per the descriptor; never return the wrong class.
7. **No cycles:** mutually dependent constants must not form a self-referential cycle.
8. **Do not abuse side effects:** resolution caches results, yet the bootstrap can execute concurrently across threads.
9. **Security:** do not use `Lookup` to bypass access control or expose secrets arbitrarily as cached constants.
10. **Diagnostics:** use `javap -v -p` to inspect `Dynamic`, `MethodHandle`, and `BootstrapMethods`.
11. **Java 11 compatibility:** classfile major 55 and APIs genuinely present since Java 11; do not mix newer JDK `java.lang.classfile` APIs into `--release 11` builds.
12. **Real testing:** execute actual `ldc` instructions, verifying results, wrong-type failures, and resolution behavior where needed.

## 12. Self-Check Exercises

**Question 1.** In `CONSTANT_Dynamic_info`, what is `bootstrap_method_attr_index` used for?  
**Answer:** It selects an entry in the class-level `BootstrapMethods.bootstrap_methods[]`, from which the JVM locates the method handle and static args.

**Question 2.** Why does `COUNT:I` differ from `MESSAGE:Ljava/lang/String;`?  
**Answer:** `I` is the field descriptor for `int`, whereas `Ljava/lang/String;` is for the reference type `String`. The `type` received by the BSM is `int.class` and `String.class` respectively, and the return value must be convertible to that type.

**Question 3.** What are the three conventional leading parameters of a condy bootstrap?  
**Answer:** `MethodHandles.Lookup lookup`, `String name`, and `Class<?> type`. Static arguments follow in exact classfile order.

**Question 4.** Why can static arg `7` be passed to a BSM accepting `int base`?  
**Answer:** The JVM resolves the numeric constant and the method handle invocation performs the appropriate conversions, including boxing/unboxing as needed.

**Question 5.** Is `String nullConstant(...)` the JDK 11 declaration?  
**Answer:** No. `ConstantBootstraps.nullConstant` returns `Object`, which can be `null`; the JVM checks it against the dynamic constant's reference type.

**Question 6.** What happens if a BSM returns `Integer` for a constant with descriptor `Ljava/lang/String;`?  
**Answer:** It cannot be converted to `String`, so resolution fails with `BootstrapMethodError`.

**Question 7.** A bootstrap increments `textCalls` once across two `ldc` calls; does it therefore always run strictly once in all environments?  
**Answer:** No. With multiple threads resolving concurrently, the BSM may be invoked multiple times, though the JVM chooses and caches one result per symbolic reference. Multiple entries/classloaders also have separate resolutions.

**Question 8.** Can a condy take another `CONSTANT_Dynamic` as a static argument?  
**Answer:** Yes. The JVM resolves the dependent dynamic constant first. However, cycles among dynamic constants are not supported.

**Question 9.** Is `CONSTANT_Dynamic` another name for `invokedynamic`?  
**Answer:** No. Condy produces a **value** with a field descriptor; `invokedynamic` produces a **`CallSite`** with a method descriptor.

**Question 10.** Why might code containing `static final String NAME = "X";` not be condy?  
**Answer:** This is typically a Java compile-time constant needing no BSM. To confirm condy, inspect the classfile for `CONSTANT_Dynamic` (tag 17) and `BootstrapMethods`.

## 13. Summary

```text
CONSTANT_Dynamic (tag 17)
  ├─ bootstrap index -> BootstrapMethods entry
  │     ├─ MethodHandle (BSM)
  │     └─ Static args (String/int/Class/MethodHandle/condy...)
  └─ NameAndType
        ├─ name  : MESSAGE
        └─ field descriptor : Ljava/lang/String;
                  |
                  v
  BSM(lookup, "MESSAGE", String.class, ...staticArgs)
                  |
                  v
        BSM result -> JVM type check/conversion
                  |
                  v
        cache resolution / error per symbolic reference
                  |
                  v
        ldc, ldc_w (or ldc2_w for J/D)
```

**Three points to remember:**

- **The bootstrap method** is the code computing the constant value during JVM resolution; the first argument uses the referencing class's `Lookup`, followed by **name**, **target type**, and **static args**.
- **Static arguments** are **loadable constants specified in `BootstrapMethods`**, resolved and passed in order; they do not automatically become fields of a Java class.
- **The result type** is determined by **the field descriptor of `CONSTANT_Dynamic`**, not solely by the return type declared in the BSM. Wrong-type results fail resolution; valid results are recorded for that reference.

For Java 11+, `CONSTANT_Dynamic` remains a useful classfile mechanism for compilers, language runtimes, and tooling. Ordinary Java application developers **do not need to construct condy manually** unless emitting bytecode, yet understanding BSMs and result types helps read stack traces, analyze `javap`, and diagnose linkage errors accurately.

### Official References Still Applicable

- [OpenJDK JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309)
- [Java SE 11 — JVMS `4.4.10: CONSTANT_Dynamic_info and CONSTANT_InvokeDynamic_info](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.4.10)
- [Java SE 11 — JVMS `4.7.23: BootstrapMethods attribute](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.23)
- [Java SE 11 — JVMS `5.4.3.6: Dynamically-Computed Constant and Call Site Resolution](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3.6)
- [Java SE 11 — java.lang.invoke.ConstantBootstraps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/ConstantBootstraps.html)
- [Java SE 11 — java.lang.invoke.MethodHandles.Lookup.defineClass](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Java SE 11 — java.lang.invoke package summary: bootstrap method invocation](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/package-summary.html)
- [Java SE 25 — JVMS `5.4.3.6: dynamic constant mechanism remains specified](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html#jvms-5.4.3.6)
