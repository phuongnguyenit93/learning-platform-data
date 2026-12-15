# `ConstantBootstraps` and Built-in Bootstraps in Java 11

**Parent topic:** Dynamic Constants  
**Focus:** `java.lang.invoke.ConstantBootstraps` — built-in bootstrap methods for `CONSTANT_Dynamic`, JVM resolution mechanics, proper use of `Lookup`/`name`/`type`, static arguments, common errors, and appropriate use cases. This article focuses solely on knowledge **still applicable today** and APIs genuinely available in Java 11; examples are compiled with `javac --release 11`, without `jdk.internal.*` or unstable internal APIs.

Java 11 added `CONSTANT_Dynamic` (commonly called **condy**) via JEP 309. Unlike a constant represented directly in the constant pool by a pre-existing value, a dynamic constant is described by **a name, a field descriptor, a bootstrap method, and bootstrap arguments**. When the JVM needs the constant, it invokes the bootstrap to produce a value, checks its type, and retains the chosen value as a resolved constant in the run-time constant pool. This primarily serves **compilers, bytecode generators, JVM language runtimes, and infrastructure libraries**, rather than new syntax for application developers to replace every `static final`.

`ConstantBootstraps` is a public class in `java.lang.invoke`, providing built-in bootstraps such as `nullConstant`, `primitiveClass`, `enumConstant`, `getStaticFinal`, `invoke`, and `VarHandle` factories. Using these methods helps classfile-generating tools reduce custom bootstrap boilerplate and leverage `MethodHandles.Lookup` access checks.

## 1. Objectives

After this lesson you can:

1. Describe `CONSTANT_Dynamic` (tag **17**, class file major **55**) and how it differs from `CONSTANT_InvokeDynamic` (tag **18**).
2. Explain the roles of the `BootstrapMethods` attribute, `bootstrap_method_attr_index`, `CONSTANT_NameAndType`, field descriptors, and `ldc`/`ldc_w`/`ldc2_w`.
3. Understand the first three arguments passed by the JVM when resolving condy: `MethodHandles.Lookup`, `String name`, and `Class<?> type`; static arguments follow afterward.
4. List and apply **the exact built-in bootstraps of Java SE 11**: `nullConstant`, `primitiveClass`, `enumConstant`, both `getStaticFinal` overloads, `invoke`, `fieldVarHandle`, `staticFieldVarHandle`, and `arrayVarHandle`.
5. Distinguish calling `ConstantBootstraps.foo(...)` directly from **JVM resolution/caching** via a `CONSTANT_Dynamic` entry.
6. Predict errors caused by wrong descriptors, wrong enum names, missing/non-`final` fields, insufficient lookup access, wrong bootstrap return types, or thrown exceptions.
7. Run a pure Java 11 demo calling bootstraps directly and a demo **creating a real classfile** containing `CONSTANT_Dynamic` entries without internal libraries.
8. Design bootstraps that are safe when multiple threads run first-use concurrently: do not rely on "exactly-once" side effects under resolution contention.
9. Identify when to use condy versus `static final`, `enum`, `MethodHandle`, or simpler Java APIs.

## 2. At What Layer Do Dynamic Constants Operate?

A Java 11 class file can contain the structure:

```text
constant_pool:
  CONSTANT_Dynamic_info {
      u1 tag = 17
      u2 bootstrap_method_attr_index
      u2 name_and_type_index
  }

BootstrapMethods attribute:
  bootstrap_methods[bootstrap_method_attr_index]:
      bootstrap_method_ref  -> CONSTANT_MethodHandle
      bootstrap_arguments[] -> loadable constants

CONSTANT_NameAndType:
  name_index       -> symbolic constant name
  descriptor_index -> FIELD descriptor, e.g., Ljava/lang/String;
```

Before the value is used, the JVM resolves that symbolic reference, translates the descriptor to a `Class<?>`, and invokes the specified bootstrap:

```java
// Conceptual pseudocode, NOT a Java compiler statement emitting condy:
Object value = bootstrap(lookupForReferencingClass, name, expectedType,
                         resolvedStaticArg1, resolvedStaticArg2);
```

The data returned by the bootstrap must be compatible with the type declared in `CONSTANT_NameAndType`. After successful resolution, the JVM uses the **selected and cached** value for that symbolic constant entry. Therefore "dynamic" only means **the value is computed at runtime**, not "recomputed every time `ldc` executes".

### 2.1 Comparing Condy, `static final`, and `invokedynamic`

| Mechanism | Object Created / Resolved | How It Is Used | Properties |
|---|---|---|---|
| Literal `"hello"`, integer constant | Pre-existing value in pool | `ldc` | Needs no condy bootstrap |
| Java `static final` field | Field value governed by Java initialization / `ConstantValue` | `getstatic` or compiler-inlined literal | Class member, not implicitly `CONSTANT_Dynamic` |
| `CONSTANT_Dynamic` (tag 17) | **A value typed by a field descriptor** | `ldc`, `ldc_w`, `ldc2_w`, or bootstrap static argument | Resolved, chosen, and cached |
| `CONSTANT_InvokeDynamic` (tag 18) | **A `CallSite`** matching a method descriptor | `invokedynamic` | Links dynamic call site then invokes target |
| `MethodHandle` | Object representing method/field access | `invokeExact`, `invoke`, or static arg | Not a dynamic constant by itself unless placed in a condy entry |
| `VarHandle` | Object operating on a variable/field/array element | `get/set/compareAndSet` | Is a handle, not a snapshot of field data |

Key distinction: **`invokedynamic` resolves a `CallSite`**, whereas **`CONSTANT_Dynamic` resolves a value**. A string, enum, class mirror, `MethodHandle`, `VarHandle`, or other object can be a condy value if its descriptor/kind is valid. Do not label everything involving a bootstrap as `invokedynamic`.

### 2.2 Using `ldc`, `ldc_w`, or `ldc2_w`?

- `ldc` and `ldc_w` load a value from the constant pool (the difference is operand index width). For `CONSTANT_Dynamic` of reference type, `int`, `float`, or other single-slot values, use `ldc`/`ldc_w` appropriately.
- `ldc2_w` is dedicated to two-slot `long`/`double` dynamic constants.
- A dynamic constant descriptor is a **field descriptor** like `Ljava/lang/String;`, `Ljava/lang/Class;`, `I`, `J`; not a method descriptor `()Ljava/lang/Object;`. Method descriptors are used for referencing the bootstrap method itself.
- A condy entry can be used as a **static argument of another bootstrap**, forming nested structures. Avoid cycles in bootstrap args/constant resolution.

## 3. Resolution Flow

```text
classfile version >=55
         |
constant_pool entry tag 17
         |
CONSTANT_NameAndType(name, FIELD descriptor)
         |
BootstrapMethods[0-based index]
         | -> bootstrap MethodHandle
         | -> static args (if any)
         v
JVM resolves lookup, name, Class<?> type, static args
         |
MethodHandle.invoke(adapted arguments)
         |
       +-----------------------+
       |                       |
  Valid result             Error / wrong-type value
       |                       |
  Pick & cache value      bootstrap resolution failure
       |                  BootstrapMethodError or Error
       v                       |
ldc returns cached value  next access hits cached error
```

**When does the bootstrap run?** According to Java SE 11 documentation, condy is resolved immediately before **first use**, such as when an `ldc` pushes it onto the operand stack or when it serves as a static argument to another bootstrap. Merely loading or defining the class is no reason to claim all condys have already run.

**How many times?** Along a sequential single-threaded path, once it succeeds, the same entry does not need bootstrapping again. However, if multiple threads encounter first-use concurrently, the JVM **may invoke the bootstrap multiple times**, then install only **one chosen result** into the pool; the other results are discarded. Thus bootstraps must not depend on "exactly-once" side effects, must not leak unreleasable resources on losing invocations, and must be concurrency-safe. Caching applies per **symbolic reference within the runtime constant pool / class loader context**, not a global cache across all classes.

**Errors are remembered too:** if resolution fails, subsequent accesses continue to fail per JVM rules; the bootstrap is not re-executed merely to "try its luck". Using a different class loader/class definition or fixing the program is another matter—not resetting an already-failed condy.

## 4. The First Three Bootstrap Arguments: `Lookup`, `name`, `type`

General signature of a condy bootstrap:

```java
public static Object bootstrap(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type,
        /* optional static arguments */) {
    // Return a value compatible with type.
}
```

This is an **illustrative signature template**: Java does not allow comma/commented parameter placeholders in a runnable class, so you must define a concrete class and return value. Built-in bootstraps use more specific return types where appropriate.

- `lookup`: lookup context associated with the class referencing the condy. Access permissions are enforced by JVM/`MethodHandles`, not a "superuser" token.
- `name`: symbolic constant name from `CONSTANT_NameAndType`; some bootstraps use it (e.g., enum/field name), while others intentionally ignore it.
- `type`: `Class<?>` representing the **requested result type** from the field descriptor, distinct from `invokedynamic`'s `MethodType`.
- `static arguments`: extra loadable constants stored in `BootstrapMethods`. Examples include the declaring class of a field, field element type, `MethodHandle` to invoke, numbers, strings, or nested resolved condys.
- The JVM has argument/return-type adaptation rules matching `MethodHandle.invoke`. Do not assume the Java compiler automatically "boxes" every mismatched descriptor; check the specific contract.

In a class file whose condy references `java.lang.invoke.ConstantBootstraps`, the owner of the BSM handle is `java/lang/invoke/ConstantBootstraps`, the method handle typically uses `REF_invokeStatic`, and the JVM descriptor uses `Ljava/lang/invoke/MethodHandles$Lookup;` for the first argument. In the BSM method reference type, `$` is the binary name separator of a nested class, not Java source import syntax.

## 5. The Complete Set of Built-in Bootstraps in Java SE 11

Per the Java 11 Javadoc, `ConstantBootstraps` has **eight `public static` method names**, of which `getStaticFinal` has two overloads, making **nine signatures**.

| Method | Produced Value | Essential Data |
|---|---|---|
| `nullConstant(lookup,name,type)` | `null` | `type` must be a reference type |
| `primitiveClass(lookup,name,type)` | Primitive `Class<?>` | `name` is a field descriptor like `I`; `type == Class.class` |
| `enumConstant(lookup,name,type)` | Enum constant | `name` is the exact enum name; `type` is the enum class |
| `getStaticFinal(lookup,name,type,declaringClass)` | Value of `static final` field | `name` field, `type` field type, `declaringClass` owning field |
| `getStaticFinal(lookup,name,type)` | Value of `static final` in inferred class | `type` is class owning constant of same type, or primitive wrapper |
| `invoke(lookup,name,type,handle,args...)` | Result of invoking `MethodHandle` | `handle` and static args must adapt to requested type |
| `fieldVarHandle(lookup,name,VarHandle.class,declaringClass,fieldType)` | Instance field `VarHandle` | Lookup has access and field has matching type |
| `staticFieldVarHandle(lookup,name,VarHandle.class,declaringClass,fieldType)` | Static field `VarHandle` | Lookup has access and field has matching type |
| `arrayVarHandle(lookup,name,VarHandle.class,arrayClass)` | Array element `VarHandle` | `arrayClass` is a valid array type |

Do not copy a method list from a newer Java Javadoc and assume **every API there exists in Java 11**. For instance, `ConstantBootstraps.explicitCast` exists in some later Java versions, yet is **not** in this Java SE 11 list; all `--release 11` code in this lesson uses strictly Java 11 APIs.

### 5.1 `nullConstant` — Creating a Typed Null Constant

Signature:

```java
public static Object nullConstant(
        MethodHandles.Lookup lookup, String name, Class<?> type)
```

It returns `null` when `type` is a reference type; it cannot produce null for `int`/`long`/`boolean`. This is how `null` is represented as a typed reference dynamic constant, not to be confused with the traditional `aconst_null` bytecode. Calling `nullConstant(..., int.class)` directly throws `IllegalArgumentException`; when it occurs during condy resolution, bootstrap resolution failure rules apply.

### 5.2 `primitiveClass` — `Class` Mirror from a Field Descriptor

`primitiveClass(lookup, "I", Class.class)` returns `int.class`; the name `"I"` is the JVMS type descriptor for primitive `int`, not the string `"int"`. Other common descriptors: `Z` (`boolean`), `B` (`byte`), `S` (`short`), `C` (`char`), `J` (`long`), `F` (`float`), `D` (`double`). The result has type `Class<?>`, so the matching condy descriptor is `Ljava/lang/Class;`.

Do not call `primitiveClass(..., "java.lang.Integer", Class.class)`; that is not a primitive field descriptor. For reference classes, ordinary class constants may be more appropriate.

### 5.3 `enumConstant` — Enum by Symbolic Name

`enumConstant(lookup, "SECONDS", TimeUnit.class)` returns `TimeUnit.SECONDS`. The name is case-sensitive and must match the **enum constant name**, not a display label. The bootstrap enforces enum type checks and accessibility rules; an invalid enum key does not fall back to any implicit default constant.

A dynamic constant can be used for an enum value when a bytecode generator wants to link by name and type. In ordinary Java code, writing `TimeUnit.SECONDS` directly is clearer and needs no condy.

### 5.4 `getStaticFinal` — Reading Exact Fields and Requiring `final`

Full form:

```java
ConstantBootstraps.getStaticFinal(
        lookup, "MARKER", String.class, Holder.class);
```

Short form:

```java
ConstantBootstraps.getStaticFinal(
        lookup, "MAX_VALUE", int.class);
```

The short form works because a primitive `int` field can be looked up in its wrapper `Integer.class`, as in `Integer.MAX_VALUE`. The full form takes `declaringClass`, used when specifying the field-owning class explicitly. Both require finding a `static final` field matching access, name, and type; a non-`final` field can cause `IncompatibleClassChangeError`, a missing field can cause `NoSuchFieldError`, and insufficient access can cause `IllegalAccessError`.

Do not use `getStaticFinal` to read a field that changes over time. Remember that a successfully resolved condy value is **cached**; if the field holds a reference to a mutable object, the **reference** is retained while the object's contents can still mutate.

### 5.5 `invoke` — Invoking a `MethodHandle` with Static Arguments

`ConstantBootstraps.invoke(lookup, name, desiredType, handle, args...)` invokes a `MethodHandle` passed as a static argument and adapts the return type per API rules. This fits creating runtime values through a factory, such as immutable strings, immutable configuration objects, or once-computed method/field handles.

**Direct example:**

```java
MethodHandle mh = MethodHandles.lookup().findStatic(
        Demo.class, "buildLabel",
        MethodType.methodType(String.class));
Object value = ConstantBootstraps.invoke(
        MethodHandles.lookup(), "ignored", String.class, mh);
```

This is an **excerpt**; class `Demo` needs static method `buildLabel()` and imports. If the method handle cannot be adapted to the argument count/types, `WrongMethodTypeException` or `ClassCastException` may occur; the bootstrap can throw any `Throwable` thrown by the target invocation.

Do not use this bootstrap as a hook with mandatory side effects (sending email, writing DB, incrementing a business counter) because concurrent first-use can trigger multiple executions; the chosen bootstrap result is what the JVM caches, not rolled-back side effects.

### 5.6 `fieldVarHandle` — Handle for an Instance Field

`fieldVarHandle(lookup,"value",VarHandle.class,Holder.class,int.class)` returns a `VarHandle` to an instance field named `value` of type `int` in `Holder`. When used:

```java
VarHandle handle = ConstantBootstraps.fieldVarHandle(
        lookup, "value", VarHandle.class, Holder.class, int.class);
handle.set(holder, 42);
int current = (int) handle.get(holder);
```

This is an **excerpt** requiring `lookup`, an instantiated `holder`, and an accessible field that is not `final` if setting is desired. `VarHandle` is a type- and access-checked field-access path; if the handle is resolved as condy and cached, subsequent `get` calls still read **the current field value**, not a frozen snapshot.

### 5.7 `staticFieldVarHandle` — Handle for a Static Field

`staticFieldVarHandle(lookup,"counter",VarHandle.class,Holder.class,int.class)` returns a handle to a static field. Calling `set(18)` on a non-`final` field modifies the field. For `final` fields, mutating access modes may be restricted; do not try to bypass immutability merely because the handle came through condy.

Do not ignore concurrency/memory semantics: for shared fields, choose `getVolatile`, `setVolatile`, CAS, or the appropriate operation per the `VarHandle` contract; merely creating the handle **does not automatically make every access an atomic read-modify-write**.

### 5.8 `arrayVarHandle` — Handle to Array Elements

`arrayVarHandle(lookup,"ignored",VarHandle.class,int[].class)` returns a `VarHandle` for `int[]` elements. This bootstrap **ignores** the symbolic constant's name. When calling `arrayHandle.get(array,index)` or `set`, pass coordinates consisting of the array reference and element index. Bounds checks and component-type checks still apply.

### 5.9 Special Notes on `null`, Types, and Permissions

The Javadoc specifies that bootstrap methods in `ConstantBootstraps` generally throw `NullPointerException` if any non-nullable reference argument is `null`, except parameters explicitly documented as **unused** or nullable. Do not interpret `name="unused"` as a "magic value"; it is merely an illustrative name showing the method ignores it.

Bootstraps operating on fields/enums/`VarHandle` use **the `Lookup` supplied by the JVM** to enforce access control. Do not grant `MethodHandles.Lookup.IMPL_LOOKUP` or use deep reflection bypassing the module system; internal JDK APIs are unnecessary for this lesson.

## 6. Runnable Demo 1 — Calling All Java 11 Bootstraps Directly

This example demonstrates regular API usage before moving to class-file formats. It calls directly **all the main `ConstantBootstraps` signatures in Java 11**. Because they are invoked as ordinary Java methods, results do not automatically become `CONSTANT_Dynamic` and **are not JVM-cached per condy entry**; the goal is learning behaviors, names, types, and errors.

Save as **`ConstantBootstrapsDirectDemo.java`**:

```java
import java.lang.invoke.ConstantBootstraps;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.VarHandle;
import java.util.concurrent.TimeUnit;

public class ConstantBootstrapsDirectDemo {
    public static final class Holder {
        public static final String MARKER = "stable";
        public static int counter = 10;
        public int value = 7;
    }

    public static String shout(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        Object absent = ConstantBootstraps.nullConstant(
                lookup, "unused", String.class);
        System.out.println("null-reference=" + (absent == null));

        Class<?> primitive = ConstantBootstraps.primitiveClass(
                lookup, "I", Class.class);
        System.out.println("primitive-I=" + (primitive == int.class));

        TimeUnit unit = ConstantBootstraps.enumConstant(
                lookup, "SECONDS", TimeUnit.class);
        System.out.println("enum-seconds=" + (unit == TimeUnit.SECONDS));

        Object marker = ConstantBootstraps.getStaticFinal(
                lookup, "MARKER", String.class, Holder.class);
        Object max = ConstantBootstraps.getStaticFinal(
                lookup, "MAX_VALUE", int.class);
        System.out.println("static-final=" + marker);
        System.out.println("wrapper-primitive-final=" + max);

        MethodHandle method = lookup.findStatic(
                ConstantBootstrapsDirectDemo.class, "shout",
                MethodType.methodType(String.class, String.class));
        Object invoked = ConstantBootstraps.invoke(
                lookup, "unused", String.class, method, "java");
        System.out.println("invoke=" + invoked);

        VarHandle field = ConstantBootstraps.fieldVarHandle(
                lookup, "value", VarHandle.class, Holder.class, int.class);
        Holder holder = new Holder();
        field.set(holder, 13);
        System.out.println("instance-field=" + holder.value);

        VarHandle statik = ConstantBootstraps.staticFieldVarHandle(
                lookup, "counter", VarHandle.class, Holder.class, int.class);
        statik.set(18);
        System.out.println("static-field=" + Holder.counter);

        VarHandle array = ConstantBootstraps.arrayVarHandle(
                lookup, "ignored", VarHandle.class, int[].class);
        int[] items = {1, 2, 3};
        array.set(items, 1, 99);
        System.out.println("array-element=" + items[1]);

        try {
            ConstantBootstraps.nullConstant(lookup, "no", int.class);
            throw new AssertionError("Primitive null unexpectedly accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("primitive-null-rejected=true");
        }

        try {
            ConstantBootstraps.enumConstant(
                    lookup, "NOT_A_UNIT", TimeUnit.class);
            throw new AssertionError("Missing enum unexpectedly accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalid-enum-rejected=true");
        }

        try {
            ConstantBootstraps.getStaticFinal(
                    lookup, "counter", int.class, Holder.class);
            throw new AssertionError("Non-final field accepted");
        } catch (IncompatibleClassChangeError expected) {
            System.out.println("nonfinal-rejected=true");
        }
    }
}
```

Run:

```bash
javac --release 11 -encoding UTF-8 ConstantBootstrapsDirectDemo.java
java ConstantBootstrapsDirectDemo
```

**Verified compiled/run stdout:**

```text
null-reference=true
primitive-I=true
enum-seconds=true
static-final=stable
wrapper-primitive-final=2147483647
invoke=JAVA
instance-field=13
static-field=18
array-element=99
primitive-null-rejected=true
invalid-enum-rejected=true
nonfinal-rejected=true
```

**Explanation of key results:**

1. `null-reference=true` shows reference-typed null is supported; `primitive-null-rejected=true` illustrates primitives cannot be null.
2. `primitive-I=true`: name `I` is the primitive field descriptor for `int.class`. The bootstrap's result type is `Class.class`.
3. `enum-seconds=true`: `"SECONDS"` matches the exact enum constant of `TimeUnit`.
4. `static-final=stable` uses the overload with `declaringClass`; `wrapper-primitive-final=2147483647` uses the short overload to fetch `Integer.MAX_VALUE` via `int.class`.
5. `invoke=JAVA`: `MethodHandle` finds `shout(String)` via `MethodHandles.lookup().findStatic`, and the `invoke` bootstrap calls the handle with a static-like argument.
6. `instance-field`, `static-field`, and `array-element` show all three `VarHandle` factories return handles capable of accessing/updating writable targets.
7. `invalid-enum-rejected=true` and `nonfinal-rejected=true` show the API rejects mismatched enum names or non-final static fields.

**Do not infer** that this example tested lazy resolution. To verify laziness/caching, you must create **real** `CONSTANT_Dynamic` entries in a classfile.

## 7. Runnable Demo 2 — Creating a Java 11 Class File Containing Real `CONSTANT_Dynamic`

Normally Java source authors cannot write a `static final` declaration and choose `CONSTANT_Dynamic`/bootstrap. This is a **classfile/JVM mechanism**. Bytecode generators can emit tag 17 entries and the `BootstrapMethods` attribute. To keep the example standalone with no dependency on ASM or JDK internal APIs, the program below writes a small classfile using `DataOutputStream` and uses the public `MethodHandles.lookup().defineClass(byte[])` API available in Java 11.

### 7.1 What the Program Generates

Class `CondyGenerated263` is generated in memory with classfile **major 55** (Java 11). It has seven static methods:

| Method on Generated Class | Attached BSM | Behavior When Called |
|---|---|---|
| `nullValue()` | `ConstantBootstraps.nullConstant` | Returns reference `null` |
| `primitive()` | `ConstantBootstraps.primitiveClass` | Returns `int.class` from name `"I"` |
| `enumValue()` | `ConstantBootstraps.enumConstant` | Returns `TimeUnit.DAYS` |
| `staticFinal()` | `ConstantBootstraps.getStaticFinal` | Returns `Settings.LABEL` via `Class` static argument |
| `invokedValue()` | `ConstantBootstraps.invoke` | Calls `MethodHandle` `makeLabel`, receives string |
| `custom()` | `CondyClassFileDemo.customBootstrap` | Returns a new object and tests **cached identity** |
| `failure()` | `CondyClassFileDemo.failingBootstrap` | Throws exception, causing **`BootstrapMethodError`** and cached failure |

Each method above is emitted with the same bytecode pattern:

```text
ldc_w #constant_pool_index   // opcode 0x13
areturn                       // opcode 0xb0
```

`ldc_w` points to a **tag 17 entry**, not a `CONSTANT_String`. That entry points onward through `BootstrapMethods` to select the BSM and static arguments. The program uses `MethodHandles.lookup().defineClass` to define the class in the same package as the host class, then reflection calls each method. No Java `static final` field holds the generated condy values.

Save as **`CondyClassFileDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.InvocationTargetException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class CondyClassFileDemo {
    public static final AtomicInteger BOOTSTRAP_CALLS = new AtomicInteger();
    public static final AtomicInteger FAILURE_CALLS = new AtomicInteger();

    public static final class Settings {
        public static final String LABEL = "ready";
    }

    public static Object customBootstrap(
            MethodHandles.Lookup lookup, String name, Class<?> type) {
        BOOTSTRAP_CALLS.incrementAndGet();
        return new Object();
    }

    public static Object failingBootstrap(
            MethodHandles.Lookup lookup, String name, Class<?> type) {
        FAILURE_CALLS.incrementAndGet();
        throw new IllegalStateException("expected-failure");
    }

    public static String makeLabel() {
        return "made-by-handle";
    }

    interface Writer {
        void write(DataOutputStream out) throws IOException;
    }

    static byte[] binary(Writer writer) {
        try {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);
            writer.write(out);
            out.flush();
            return bytes.toByteArray();
        } catch (IOException error) {
            throw new IllegalStateException(error);
        }
    }

    static final class MethodInfo {
        final String name;
        final int constant;
        int nameIndex;

        MethodInfo(String name, int constant) {
            this.name = name;
            this.constant = constant;
        }
    }

    static final class ClassFile {
        final List<byte[]> cp = new ArrayList<>();
        final List<int[]> bootstraps = new ArrayList<>();
        final List<MethodInfo> methods = new ArrayList<>();

        int entry(Writer writer) {
            cp.add(binary(writer));
            return cp.size();
        }

        int utf8(String value) {
            return entry(out -> {
                out.writeByte(1);
                byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
                out.writeShort(bytes.length);
                out.write(bytes);
            });
        }

        int clazz(String binaryName) {
            int name = utf8(binaryName);
            return entry(out -> {
                out.writeByte(7);
                out.writeShort(name);
            });
        }

        int nameAndType(String name, String descriptor) {
            int n = utf8(name), d = utf8(descriptor);
            return entry(out -> {
                out.writeByte(12);
                out.writeShort(n);
                out.writeShort(d);
            });
        }

        int methodRef(String owner, String name, String descriptor) {
            int c = clazz(owner), nt = nameAndType(name, descriptor);
            return entry(out -> {
                out.writeByte(10);
                out.writeShort(c);
                out.writeShort(nt);
            });
        }

        int staticHandle(String owner, String name, String descriptor) {
            int ref = methodRef(owner, name, descriptor);
            return entry(out -> {
                out.writeByte(15);
                out.writeByte(6); // REF_invokeStatic
                out.writeShort(ref);
            });
        }

        int bootstrap(int handle, int... args) {
            int[] info = new int[args.length + 1];
            info[0] = handle;
            System.arraycopy(args, 0, info, 1, args.length);
            bootstraps.add(info);
            return bootstraps.size() - 1; // 0-based BootstrapMethods index
        }

        int dynamic(int bootstrap, String name, String descriptor) {
            int nt = nameAndType(name, descriptor);
            return entry(out -> {
                out.writeByte(17); // CONSTANT_Dynamic
                out.writeShort(bootstrap);
                out.writeShort(nt);
            });
        }

        void method(String name, int dynamicCpIndex) {
            methods.add(new MethodInfo(name, dynamicCpIndex));
        }

        byte[] build() {
            int self = clazz("CondyGenerated263");
            int parent = clazz("java/lang/Object");
            int codeName = utf8("Code");
            int bootsName = utf8("BootstrapMethods");
            int objectGetterDescriptor = utf8("()Ljava/lang/Object;");
            for (MethodInfo method : methods) {
                method.nameIndex = utf8(method.name);
            }
            byte[] bootstrapData = binary(out -> {
                out.writeShort(bootstraps.size());
                for (int[] bsm : bootstraps) {
                    out.writeShort(bsm[0]);
                    out.writeShort(bsm.length - 1);
                    for (int i = 1; i < bsm.length; i++) {
                        out.writeShort(bsm[i]);
                    }
                }
            });
            return binary(out -> {
                out.writeInt(0xCAFEBABE);
                out.writeShort(0);
                out.writeShort(55); // Java 11 class file
                out.writeShort(cp.size() + 1);
                for (byte[] item : cp) out.write(item);
                out.writeShort(0x0021); // public + super
                out.writeShort(self);
                out.writeShort(parent);
                out.writeShort(0); // interfaces
                out.writeShort(0); // fields
                out.writeShort(methods.size());
                for (MethodInfo method : methods) {
                    out.writeShort(0x0009); // public static
                    out.writeShort(method.nameIndex);
                    out.writeShort(objectGetterDescriptor);
                    out.writeShort(1); // one Code attribute
                    out.writeShort(codeName);
                    out.writeInt(16);
                    out.writeShort(1); // max_stack
                    out.writeShort(0); // max_locals
                    out.writeInt(4);
                    out.writeByte(0x13); // ldc_w
                    out.writeShort(method.constant);
                    out.writeByte(0xb0); // areturn
                    out.writeShort(0); // exception_table_length
                    out.writeShort(0); // code attributes_count
                }
                out.writeShort(1); // one class attribute
                out.writeShort(bootsName);
                out.writeInt(bootstrapData.length);
                out.write(bootstrapData);
            });
        }
    }

    static Object call(Class<?> cls, String method) throws Exception {
        return cls.getMethod(method).invoke(null);
    }

    public static void main(String[] args) throws Exception {
        ClassFile bytes = new ClassFile();
        String prefix = "java/lang/invoke/";
        String owner = prefix + "ConstantBootstraps";
        String bsmPrefix =
                "(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;"
                + "Ljava/lang/Class;";

        int bsmNull = bytes.bootstrap(bytes.staticHandle(
                owner, "nullConstant", bsmPrefix + ")Ljava/lang/Object;"));
        int bsmPrimitive = bytes.bootstrap(bytes.staticHandle(
                owner, "primitiveClass", bsmPrefix + ")Ljava/lang/Class;"));
        int bsmEnum = bytes.bootstrap(bytes.staticHandle(
                owner, "enumConstant", bsmPrefix + ")Ljava/lang/Enum;"));

        int bsmStaticFinal = bytes.bootstrap(bytes.staticHandle(
                owner, "getStaticFinal",
                bsmPrefix + "Ljava/lang/Class;)Ljava/lang/Object;"),
                bytes.clazz("CondyClassFileDemo$Settings"));

        int labelMethod = bytes.staticHandle(
                "CondyClassFileDemo", "makeLabel", "()Ljava/lang/String;");
        int bsmInvoke = bytes.bootstrap(bytes.staticHandle(
                owner, "invoke", bsmPrefix
                + "Ljava/lang/invoke/MethodHandle;"
                + "[Ljava/lang/Object;)Ljava/lang/Object;"),
                labelMethod);

        int bsmCustom = bytes.bootstrap(bytes.staticHandle(
                "CondyClassFileDemo", "customBootstrap",
                bsmPrefix + ")Ljava/lang/Object;"));
        int bsmFail = bytes.bootstrap(bytes.staticHandle(
                "CondyClassFileDemo", "failingBootstrap",
                bsmPrefix + ")Ljava/lang/Object;"));

        bytes.method("nullValue", bytes.dynamic(
                bsmNull, "UNUSED", "Ljava/lang/String;"));
        bytes.method("primitive", bytes.dynamic(
                bsmPrimitive, "I", "Ljava/lang/Class;"));
        bytes.method("enumValue", bytes.dynamic(
                bsmEnum, "DAYS", "Ljava/util/concurrent/TimeUnit;"));
        bytes.method("staticFinal", bytes.dynamic(
                bsmStaticFinal, "LABEL", "Ljava/lang/String;"));
        bytes.method("invokedValue", bytes.dynamic(
                bsmInvoke, "UNUSED", "Ljava/lang/String;"));
        bytes.method("custom", bytes.dynamic(
                bsmCustom, "TOKEN", "Ljava/lang/Object;"));
        bytes.method("failure", bytes.dynamic(
                bsmFail, "BROKEN", "Ljava/lang/Object;"));

        byte[] classFile = bytes.build();
        Class<?> generated = MethodHandles.lookup().defineClass(classFile);
        System.out.println("class-major=55");
        System.out.println("custom-calls-before-first-use="
                + BOOTSTRAP_CALLS.get());

        System.out.println("null-condy=" +
                (call(generated, "nullValue") == null));
        System.out.println("primitive-condy=" +
                (call(generated, "primitive") == int.class));
        System.out.println("enum-condy=" +
                (call(generated, "enumValue") == TimeUnit.DAYS));
        System.out.println("static-final-condy=" +
                call(generated, "staticFinal"));
        System.out.println("invoke-condy=" +
                call(generated, "invokedValue"));

        Object first = call(generated, "custom");
        Object second = call(generated, "custom");
        System.out.println("custom-same-reference=" + (first == second));
        System.out.println("custom-bootstrap-calls="
                + BOOTSTRAP_CALLS.get());

        for (int i = 0; i < 2; i++) {
            try {
                call(generated, "failure");
                throw new AssertionError("Invalid constant was accepted");
            } catch (InvocationTargetException expected) {
                if (!(expected.getCause() instanceof BootstrapMethodError)) {
                    throw expected;
                }
                System.out.println("failed-resolution-" + (i + 1)
                        + "=BootstrapMethodError");
            }
        }
        System.out.println("failure-bootstrap-calls="
                + FAILURE_CALLS.get());
    }
}
```

Run (no `--add-exports` or external libraries needed):

```bash
javac --release 11 -encoding UTF-8 CondyClassFileDemo.java
java CondyClassFileDemo
```

**Verified stdout:**

```text
class-major=55
custom-calls-before-first-use=0
null-condy=true
primitive-condy=true
enum-condy=true
static-final-condy=ready
invoke-condy=made-by-handle
custom-same-reference=true
custom-bootstrap-calls=1
failed-resolution-1=BootstrapMethodError
failed-resolution-2=BootstrapMethodError
failure-bootstrap-calls=1
```

**Reading the results step by step:**

1. `class-major=55`: the classfile uses Java 11 version, where `CONSTANT_Dynamic` begins to be accepted by the JVM.
2. `custom-calls-before-first-use=0`: `defineClass` alone has not run the custom bootstrap of entry `TOKEN`.
3. The five results `null-condy` through `invoke-condy` sequentially prove the built-in BSMs are genuinely used by the JVM to resolve constants via the classfile.
4. `custom-same-reference=true` proves two calls to `custom()` return references to **the same object selected and retained in the runtime constant pool**. This is not two object allocations.
5. `custom-bootstrap-calls=1` is the result of **sequential testing**. In a multithreaded test running first-use concurrently, the JDK/JVMS permits the bootstrap to run more than once before picking one result; do not treat 1 as a contract for all thread schedules.
6. `failed-resolution-1/2=BootstrapMethodError`: the bootstrap threw `IllegalStateException`, and resolution turned it into a bootstrap error at the call site. After failure, the same entry is not automatically retried.
7. `failure-bootstrap-calls=1` proves repeating the call twice **sequentially** does not re-invoke the failed bootstrap. This is the state remembered by the JVM for that entry.

### 7.2 Analyzing the Class File Structure in the Demo

`ClassFile.entry(...)` adds a CP item and returns a **1-based** index. `ClassFile.bootstrap(...)` adds an entry to `BootstrapMethods` and returns a **0-based** index. This is an easy spot for off-by-one errors:

```text
constant_pool indexes:        1, 2, 3, ...
BootstrapMethods array index: 0, 1, 2, ...
```

`methodRef(owner,name,descriptor)` creates a `CONSTANT_Methodref`; `staticHandle` attaches `MethodHandle` kind **6 = REF_invokeStatic**; `dynamic` creates tag **17** holding the bootstrap index and `NameAndType`; `method` emits short `ldc_w + areturn` code.

`BootstrapMethods` is a **class-level** attribute, not a per-method attribute. Its payload is `u2 num_bootstrap_methods` followed by records holding `u2 bootstrap_method_ref`, `u2 num_bootstrap_arguments`, and the list of CP indices for static arguments.

For `getStaticFinal`, the demo passes `Settings.class` as **a static argument** from `CONSTANT_Class`. For `invoke`, the static argument is a `CONSTANT_MethodHandle` pointing to `makeLabel()`. This is how a bytecode generator assembles custom constants without defining a separate Java bootstrap per pattern.

**Scope note on the byte writer:** this hand-written classfile assembler is strictly for **explaining the mechanism and testing**: it intentionally omits full modified UTF-8, exception tables, complex stack map frames, interfaces, annotations, module metadata, or production classfile cases. Do not turn it into a production bytecode framework. Use a maintained bytecode library that understands the classfile level and has proper verifier tests; avoid `jdk.internal.org.objectweb.asm` as it is not a public API.

### 7.3 Why Can't the Demo Be Replaced by `static final`?

`static final String LABEL = "ready";` is typically represented by the Java compiler as a compile-time constant and may be inlined. It is **not synonymous** with `ConstantDynamic`. The demo explicitly constructs `CONSTANT_Dynamic` in the pool so the JVM invokes the bootstrap at resolution time. Thus observing `CondyClassFileDemo` directly tests the **JEP 309** feature, not merely a simulated helper method.

### 7.4 Relationship with Class Loaders

`defineClass` binds the generated class to the permitted lookup/package/module context. Two different classes or two different class loaders have **separate runtime constant pools**, so "caching a constant" is not "a JVM-wide singleton". Never use condy as a place to stash tokens/secrets assuming anything else, since the value can persist for the lifetime of the class loader.

## 8. Common Errors and Exceptions

| Situation | Root Cause | Action Required |
|---|---|---|
| `nullConstant` with `int.class` | Primitives cannot take null | Use a reference descriptor or another type |
| `primitiveClass` with `"int"` | Wrong field descriptor | Use `"I"`, `"J"`, ... per JVMS |
| `primitiveClass` requests result other than `Class.class` | Type contract violation | Use descriptor `Ljava/lang/Class;` |
| `enumConstant` with wrong name | Missing enum constant / wrong case | Use exact constant name |
| `getStaticFinal` missing field | Name/`declaringClass`/field type mismatch | Check type descriptor and owner |
| `getStaticFinal` non-`final` field | BSM only accepts `static final` fields | Use `VarHandle` or regular field-reading code |
| `getStaticFinal` inaccessible field | Lookup lacks permission | Respect module/package access; do not break encapsulation |
| `invoke` with wrong arguments | Handle cannot adapt argument types/count | Check `MethodType` and static args |
| `fieldVarHandle` wrong owner/type | Target field not found | Check declaring class and field descriptor |
| `staticFieldVarHandle` on instance field | Wrong access form | Use `fieldVarHandle` for instance fields |
| `arrayVarHandle` with non-array class | Wrong kind | Pass an array `Class`, e.g., `int[].class` |
| Condy returns object incompatible with descriptor | JVM type validation fails | BSM must return the requested type |
| BSM throws `RuntimeException` | Resolution failure, typically `BootstrapMethodError` | Fix bootstrap; do not expect auto-retry on same CP entry |
| Bootstrap recursion / self-reference | Resolution cycle | Remove circular dependencies among dynamic constants |
| Loading classfile 55 on pre-Java 11 JVM | Unsupported version | Run on Java 11+ |
| Assuming every bootstrap strictly runs once | Concurrent first-use can invoke multiple BSMs | Design idempotent/safe side effects |
| Condy value is a mutable object | Cached reference does not mean immutable state | Return immutable objects or control ownership |
| Storing state in a BSM singleton | Reuse across classloaders causes cache mix-up | Bind ownership to runtime context |

### 8.1 JVM Error Handling

If a bootstrap throws a non-`Error` exception, the JVM may wrap it into `BootstrapMethodError` per resolution rules. If the thrown error already subclasses `Error`, it may be thrown directly as that error kind. Other initial resolution errors also follow JVMS rules; do **not** write a catch block relying on a single Java exception class for every classfile error.

Even more importantly, note the **persistence of a resolved error**: if the first bootstrap fails, subsequent uses of that same symbolic reference entry continue to fail, rather than "self-healing" simply because an environment variable or config file changed. That is why BSMs should be designed stably with minimal dependence on transient conditions.

### 8.2 Security and Access Control

`MethodHandles.Lookup` describes the resolving class's context, including access privileges. A bootstrap must not arbitrarily bypass private fields, module boundaries, or export policies. All external inputs to a bytecode generator must be validated: class owner, descriptor, bootstrap method handle, args, recursion depth, and total classfile size.

Never use `ConstantBootstraps.invoke` to call a method handle with significant side effects like remote I/O, session creation, or ledger writes. Resolution errors are cached; concurrent first-use can make extra calls; and bootstrap execution happens on the constant-loading path, making request latency unpredictable.

## 9. Which Built-in Bootstrap Should You Choose in Practice?

| Tool / Runtime Need | Bootstrap to Consider | Reason |
|---|---|---|
| Typed null constant in CP | `nullConstant` | Returns null reference per descriptor |
| Primitive `Class` mirror when name has descriptor | `primitiveClass` | Avoids building a custom `"I"`/`"J"` dispatcher |
| Enum constant by symbolic name | `enumConstant` | Checks enum type + name |
| Public/protected accessible `static final` value | `getStaticFinal` | Field-based resolution, access checks |
| Result of a factory `MethodHandle` | `invoke` | Produces value once per condy result |
| Cached handle to an instance field | `fieldVarHandle` | Caches handle; field value stays live |
| Cached handle to a static field | `staticFieldVarHandle` | Avoids repeated lookups when handle is genuinely needed |
| Cached handle to array elements | `arrayVarHandle` | Uses handle by component type |
| Complex constant unsupported by built-ins | Custom bootstrap (very carefully) | Control output type, caching, side effects |

In ordinary business applications, writing `TimeUnit.SECONDS`, `Integer.MAX_VALUE`, `Class<?> cls = int.class`, or calling ordinary methods is usually clearer. `CONSTANT_Dynamic` is worth learning for **bytecode weaving, compilers, code generation, dynamic-language runtimes, ahead-of-time tooling**, or debugging modern classfiles.

If a codebase simply needs a `MethodHandle` or `VarHandle` for an ordinary field, it can call `MethodHandles.lookup().findVarHandle`/`findStaticVarHandle` directly in Java source without creating condy.

## 10. Performance, Caching, and Side Effects

**There is no guarantee that "condy is always faster than a static field".** There is first-time resolution, bootstrap invocation, and type-checking overhead; afterward, the JVM can use the cached value. Any benefit must be benchmarked in the real compiler/runtime context.

Distinguish:

- **Lazy linking**: the bootstrap runs when the constant is needed, not eager init of everything.
- **Result caching**: the same resolved entry reuses its value.
- **Error caching**: resolution errors are also retained per JVM rules.
- **Concurrency**: before a winning result is chosen, multiple bootstrap calls can happen. Never use a BSM for once-only business side effects.
- **Mutability**: a cached `VarHandle` or mutable reference can still observe/mutate state; it is not "deeply immutable".
- **Class-loader scope**: each class has its own runtime pool; do not mistake per-caller or per-classloader caching for JVM-wide caching.

If a constant depends on time, live config, network, or rotating secrets, caching for the lifetime of the class loader can produce **stale state**. In such cases, an ordinary field/service lookup with explicit lifecycle management fits better than condy.

### 10.1 Can Bootstraps Be Nested?

Yes. `BootstrapMethods.bootstrap_arguments[]` can contain another loadable `CONSTANT_Dynamic` entry; the JVM must resolve those static arguments before invoking the outer bootstrap. This allows constructing structured constant graphs, though cyclic dependencies cause resolution failure. Avoid nesting when unnecessary; add tests to catch recursion and type mismatches.

### 10.2 Debugging the Mechanism

When a real classfile exists on disk, use `javap -v SomeClass.class` to view `Constant pool`, `Dynamic` tags, `BootstrapMethods`, and `ldc` code. In the second demo, the class is generated **in memory**, so there is no `CondyGenerated263.class` file on disk automatically for `javap -v`. To inspect it, you can modify the demo to write `classFile` to a file in a test directory before `defineClass`; do not confuse that file with a source class emitted by `javac`.

Do not assume Java code:
```java
static final String X = compute();
```
creates `CONSTANT_Dynamic`. Verify with `javap -v`; ordinary field initialization typically involves `<clinit>`, not tag 17.

## 11. Testing and QA

| Test Case | Outcome to Verify |
|---|---|
| `null` for reference | `nullConstant` returns `null` |
| `null` for primitive | Explicitly rejected |
| Primitive descriptor `I` | Returns `int.class` |
| Exact enum name | Returns the right enum constant |
| Nonexistent enum | `IllegalArgumentException` on direct call |
| `static final` field | Returns the right value |
| Non-`final` field | Rejected |
| `MethodHandle` invocation | Returns properly typed result |
| Instance `VarHandle` | Gets/sets instance field |
| Static `VarHandle` | Gets/sets static field |
| Array `VarHandle` | Gets/sets array element |
| Classfile major 55 | Loader accepts tag 17 |
| Condy null/primitive/enum/staticFinal/invoke | Built-in bootstraps invoked by real JVM |
| Lazy custom bootstrap | Counter has not incremented before first-use |
| Cached result | Two `ldc`s of same CP entry return same reference |
| Failure caching | Two accesses to same entry fail without re-calling bootstrap in sequential test |
| Type mismatch | Bootstrap returning type incompatible with field descriptor fails resolution |
| Missing BSM | Bytecode lacking valid `BootstrapMethods` fails verifier/linkage |
| Recursive static arguments | Clean error path, does not hang indefinitely |
| Multiple threads first-use | Does not rely on exactly-once side effects |
| Classloader isolation | Two classes/loaders have independent runtime pools |

In the demo, `BOOTSTRAP_CALLS == 1` on the sequential path is an intentional observation, not a concurrency contract. Production tests should also run concurrent cases with a latch, yet must **not** assert "the BSM must run strictly once" under a race.

## 12. Common Misconceptions

| Misconception | Reality |
|---|---|
| `ConstantBootstraps` is new syntax for `const` | No; it is a public bootstrap-method utility class for condy classfiles |
| `CONSTANT_Dynamic` is identical to `invokedynamic` | Condy produces a value; indy produces a `CallSite` |
| Calling `nullConstant` directly already creates condy | No; a tag 17 / `BootstrapMethods` entry is needed for JVM resolution/caching |
| Condy means recomputing on every `ldc` | No; the resolved result is cached |
| A BSM always runs strictly once | It can be invoked multiple times under concurrent resolution |
| A failing BSM retries next time | Resolution errors are recorded |
| `name` never matters | Enum/field BSMs depend on `name`; some other BSMs ignore it |
| Condy's `type` is `MethodType` | It is `Class<?>` from the field descriptor |
| `getStaticFinal` reads any static field | Requires `static final` |
| A `VarHandle` constant makes the field immutable | Caches the handle, **does not** freeze the field value |
| Any `Class<?>` can replace primitive descriptors | `primitiveClass` requires names like `"I"`, `"J"`, ... |
| `getStaticFinal` can bypass private access | `Lookup` still undergoes access checks |
| Field descriptor and bootstrap method descriptor are the same | They are two distinct descriptors |
| Using `jdk.internal.org.objectweb.asm` is a stable solution | It is an internal API with no compatibility guarantee |
| A Java 10 runtime can use classfile 55 | No; Java 11+ is required |
| The illustrative classfile byte writer is production-ready | No; a standard parser/writer, validation, and maintained tooling are required |
| Using condy cache is safe for dynamic config | Can become stale, hard to reload; proper lifecycle management is needed |
| Every `ConstantBootstraps` method in newer JDKs exists in Java 11 | Always verify against exact Javadoc / `--release 11` |

## 13. Self-Practice Exercises with Answers

**Exercise 1.** What constant pool tag does `CONSTANT_Dynamic` have, and which class-file major version first supports it?  
**Answer:** tag `17` and classfile major `55` (Java 11).

**Exercise 2.** What three parameters does the JVM pass to a condy bootstrap?  
**Answer:** caller's `MethodHandles.Lookup`, `String name` from `NameAndType`, `Class<?> type` from the field descriptor; followed by static arguments if any.

**Exercise 3.** What result is returned by `primitiveClass(lookup,"I",Class.class)`?  
**Answer:** `int.class`. The name `"int"` is not a valid primitive field descriptor for this bootstrap.

**Exercise 4.** Can `nullConstant` be used to create an `int` constant equal to `0`?  
**Answer:** no. `nullConstant` returns `null` for reference types; primitive types are rejected.

**Exercise 5.** How does `enumConstant(lookup,"SECONDS",TimeUnit.class)` differ from `TimeUnit.valueOf("SECONDS")`?  
**Answer:** both identify the enum constant, yet `enumConstant` has the bootstrap signature serving condy; calling it directly in Java does not create a dynamic constant.

**Exercise 6.** In the full form of `getStaticFinal`, what is the `declaringClass` parameter for?  
**Answer:** specifies the class declaring the `static final` field to look up by name and type. If the field is missing, non-final, or inaccessible, the appropriate error occurs.

**Exercise 7.** `fieldVarHandle` resolves as condy once, and the field is set from `7` to `13`. What does a subsequent `VarHandle.get` read?  
**Answer:** it reads the current field value `13`; the cache retains the **handle reference**, not a snapshot of `7`.

**Exercise 8.** A custom bootstrap returns a new object on each call. Do two `ldc`s of the same resolved CP entry yield two different objects?  
**Answer:** after successful resolution, they use the exact same value selected/cached by the JVM. Under a race there can be multiple initial bootstrap executions, yet the JVM picks one result.

**Exercise 9.** The bootstrap throws `IllegalStateException` on first resolution; what will callers observe?  
**Answer:** resolution typically produces `BootstrapMethodError` wrapping the exception; subsequent uses of that entry continue failing without re-invoking the bootstrap sequentially.

**Exercise 10.** To push a `Long` value of type `J` onto the stack via condy, should you use `ldc_w` or `ldc2_w`?  
**Answer:** `ldc2_w` for two-slot `long`/`double` dynamic constants.

**Exercise 11.** Can a static argument be another condy?  
**Answer:** yes. The JVM resolves nested dynamic constants before invoking the bootstrap containing that argument; resolution cycles must be avoided.

**Exercise 12.** Can `ConstantBootstraps.invoke` invoke a method handle that creates a secret token during bootstrap?  
**Answer:** technically it can invoke a suitable method handle, yet you **should not** treat condy as a place to store secrets or run important side effects; resolution can race and the value remains cached for the classloader's lifetime.

**Exercise 13.** Why should ordinary Java applications typically not use condy to replace enum literals?  
**Answer:** low-level compilers/runtimes need bytecode emission features; writing `TimeUnit.SECONDS` directly is clear, maintainable, and avoids complex linkage overhead.

**Exercise 14.** You write `static final String LABEL = "ready";`, run `javap -v`, and see no tag 17. Is that abnormal?  
**Answer:** no. Ordinary Java source field constants do not require the compiler to emit `CONSTANT_Dynamic`.

## 14. Official References

- [Java SE 11 — ConstantBootstraps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/ConstantBootstraps.html): table of built-in methods, signatures, types, and errors.
- [Java SE 11 — java.lang.invoke package](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/package-summary.html): resolution and bootstrap invocation, concurrency/caching/errors.
- [Java SE 11 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access control, `defineClass`, method/`VarHandle` lookup.
- [Java SE 11 — MethodHandle](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandle.html): adaptation and invocation.
- [Java SE 11 — VarHandle](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/VarHandle.html): get/set, atomic access modes, and memory semantics.
- [JVMS SE 11 — `4.4.10`](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.4.10): structure of `CONSTANT_Dynamic_info`.
- [JVMS SE 11 — `4.7.23`](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.23): `BootstrapMethods` attribute.
- [JVMS SE 11 — `5.4.3.6`](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3.6): dynamic constant/call-site resolution, failures, and caching.
- [JVMS SE 11 — `6.5 ldc family`](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-6.html#jvms-6.5.ldc): how constants are loaded.
- [JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309): background and motivation for adding condy to Java 11.

**Conclusion:** `ConstantBootstraps` is the set of built-in bootstraps **genuinely available on Java 11** enabling the JVM to resolve `CONSTANT_Dynamic` to `null`, primitive `Class` mirrors, enums, field constants, factory results, or `VarHandle`s. The value selected by the JVM is cached per constant-pool entry; resolution errors are similarly persistent. In application code, prefer clear Java syntax; in compilers and bytecode tooling, choose the right built-in method, descriptor, bootstrap arguments, lookup permissions, and first-use/concurrency handling to produce safe, testable dynamic constants that remain appropriate on modern Java.
