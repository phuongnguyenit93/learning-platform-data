# Lazy Resolution and the `ldc` Instruction with Dynamic Constants (Java 11+)

**Parent topic: Dynamic constants.** Starting with Java 11, the JVM supports a new kind of constant-pool entry, `CONSTANT_Dynamic_info`, commonly shortened to **dynamic constant** or **condy** (JEP 309). Instead of always storing the value directly in the class file, this entry describes **how to compute the value via a bootstrap method**. When bytecode actually needs the value, the JVM resolves the reference and caches the result so subsequent uses do not recompute it. The `ldc`, `ldc_w`, and `ldc2_w` opcodes are the standard path to push the value from the run-time constant pool onto the operand stack.

The focus of this lesson is understanding precisely **where it is "lazy"**, **when the bootstrap is invoked**, **how results and errors are recorded**, and why a dynamic constant cannot be equated with a normal method call. All core mechanisms were introduced in Java 11 and remain valid on modern Java JVMs.

## 1. From Literals to Dynamic Constants

In ordinary Java:

```java
String label = "hello";
int number = 42;
Class<?> type = String.class;
```

The snippet above only illustrates source code; the compiler may select different bytecodes depending on the value and context. For example, `String "hello"` is typically loaded from the constant pool with `ldc`, while small integers may use `bipush` or `iconst_*`. **Not every constant in source becomes an `ldc` instruction**.

With a dynamic constant, the class file stores a **resolution recipe**, not the precomputed final value:

```text
Constant pool of a class (class file version 55+)
        |
        +-- CONSTANT_Dynamic_info
        |       bootstrap_method_attr_index
        |       name_and_type_index
        |
        +-- BootstrapMethods attribute
                |
                +-- bootstrap method handle
                +-- zero or more static bootstrap arguments

Bytecode: ldc #dynamic_constant
              |
              v
        resolve symbolic reference (when actually needed)
              |
              v
        invoke bootstrap method, check result type
              |
              v
        record result in run-time constant pool
              |
              v
        push value onto operand stack
```

What is new is that the value can be a **reference type** or a supported primitive type, not just traditional literals. For example, one can describe an immutable object, a `Class` mirror for a primitive type, an enum constant, or a `VarHandle` via a suitable bootstrap.

**Do not confuse:** `CONSTANT_Dynamic_info` is not an API that "turns `final` variables into lazily computed values" across all Java code. It is a **class-file/JVM structure**. Ordinary Java code typically has no direct syntax to declare "`CONSTANT_Dynamic`"; bytecode-generation tools or compilers/frameworks emit this entry.

## 2. Two Parts of a Dynamic Constant

A `CONSTANT_Dynamic_info` entry has:

1. **`bootstrap_method_attr_index`**: points to an entry in the class's `BootstrapMethods` attribute.
2. **`name_and_type_index`**: points to a `CONSTANT_NameAndType_info`, containing the *name* and **field descriptor** of the constant.

Illustrative example:

```text
#27 = Dynamic #0:FEATURE:Ljava/lang/String;

BootstrapMethods:
  0: REF_invokeStatic DemoBootstrap.make
       (Lookup, String, Class)Object
       Method arguments: (none)
```

This is a **structural illustration**, not `javap` output guaranteed to have exact indices. `#27` is a **constant-pool index**, whereas `#0` after `Dynamic` is a **bootstrap method index in the attribute**. The two numbers have different meanings.

The constant's **field descriptor** can be:

| Descriptor | Result Type |
| --- | --- |
| `Ljava/lang/String;` | `java.lang.String` |
| `Ljava/lang/Object;` | `java.lang.Object` |
| `I` | `int` |
| `J` | `long` |
| `D` | `double` |
| `Ljava/lang/invoke/VarHandle;` | `VarHandle` |

The bootstrap must return a value compatible with the described type. If the type is primitive, appropriate conversion/unboxing must take place; a value that cannot be converted to the requested type causes resolution to fail.

**Static bootstrap arguments** from the constant pool can be passed to the bootstrap. A static argument can also be **another dynamic constant**; if so, it must be resolved when the outer constant's bootstrap is prepared for invocation.

## 3. Role of `ldc`, `ldc_w`, and `ldc2_w`

All three opcodes in the "load constant" family reference an entry in the **run-time constant pool**, then push the value onto the operand stack. They are **not** used to write a result into a static field or directly call a business method.

| Bytecode | Opcode (hex) | Index Width | Valid Dynamic Constant Forms |
| --- | --- | --- | --- |
| `ldc` | `0x12` | 1 byte, index 0..255 | Values other than `long`/`double` |
| `ldc_w` | `0x13` | 2 bytes, index 0..65535 | Same type category as `ldc`; differs in **index** width |
| `ldc2_w` | `0x14` | 2 bytes, index 0..65535 | Dynamic constants with descriptor `J` or `D`, and numeric long/double |

**Two easy points to confuse:**

- The `w` in `ldc_w` stands for **wide constant-pool index**. It does **not** mean loading a 64-bit number. If the constant is `long` or `double`, the appropriate opcode is **`ldc2_w`**.
- A dynamic constant with descriptor `J` or `D` is invalid with `ldc`/`ldc_w`, even if the index fits in one byte. The constant's type and the reference width are two independent constraints.

### Operand Stack Illustration

```text
Before:  ...                (operand stack)
Bytecode: ldc #18           (#18 -> Dynamic name="LABEL", type=String)
After:    ..., "ready"

Before:  ...
Bytecode: ldc_w #300        (#300 -> Dynamic name="MODE", type=Object)
After:    ..., someObject

Before:  ...
Bytecode: ldc2_w #60        (#60 -> Dynamic name="COUNT", type=long)
After:    ..., 99L
```

The values above are **hypothetical diagrams** to explain the mechanism. Only a properly constructed class file with a valid bootstrap can run; you cannot paste those three lines into a `.java` file and expect `javac` to understand them.

## 4. Lazy Resolution: When Is the Bootstrap Called?

The **Java SE 11 JVMS §5.4 (Linking)** specification places an important boundary:

> A symbolic reference to a dynamic constant **is not resolved** until (a) an `ldc`, `ldc_w`, or `ldc2_w` instruction referencing it is **executed**, or (b) a bootstrap method is invoked that needs it as a **static argument**.

This means:

1. **A loaded class** is not enough to force a dynamic constant's bootstrap to run.
2. **A verified/linked/initialized class** also does not mean every dynamic constant in its constant pool has been computed.
3. A method containing `ldc #C` in bytecode that has **never executed that instruction** does not automatically invoke the bootstrap for `C`.
4. If `C` is used indirectly as a static argument to another bootstrap, it can be resolved during **argument resolution**, even if no `ldc #C` directly ran yet.
5. After successful resolution, subsequent uses of the same **symbolic reference** from the run-time constant pool receive the stored result.

The JVMS permits varied linking strategies for other kinds of symbolic references. For **dynamic constants** specifically, the boundary of **not resolving eagerly before demand** is explicitly specified. Therefore, one should not loosely claim "the JVM can call a condy bootstrap whenever it wants".

### Timeline

```text
t0: load class containing CONSTANT_Dynamic #C
    -> no need to resolve C yet

t1: invoke a method that does not touch C
    -> still no need to resolve C

t2: first execution of ldc #C
    -> resolve bootstrap handle, name/type/static args
    -> invoke bootstrap, check result, record state

t3: next execution of ldc_w #C in the same class
    -> use the resolved result, do not re-invoke bootstrap

t4: execution of ldc #D with a different CONSTANT_Dynamic
    -> may need to invoke bootstrap separately for D
```

**Lazy resolution** differs from **lazy initialization of an object in code**. A bootstrap can create an object, but the cache here belongs to **a symbolic reference in the constant pool** (tied to the class and runtime representation), not a global singleton across all class loaders or across entries in different classes.

## 5. What Gets Cached and Cache Boundaries

The JVM records the outcome of resolving an entry:

- **Success:** subsequent references to the same entry receive **the exact same result entity**; the bootstrap does not re-run to produce a new value for them.
- **Failure:** subsequent resolution attempts also fail with **the same recorded error**, without retrying the bootstrap as a retry mechanism.
- **Two distinct entries:** even if they use the same bootstrap method, same name, or same descriptor type, they can still have **different** results and resolution lifecycles if they are two distinct symbolic references.
- **Two class loaders:** defining classes in separate loaders produces separate run-time constant pools; do not assume one loader's cache is JVM-wide.
- **`ldc` and `ldc_w`:** if both point to **the exact same constant-pool entry**, they share that entry's resolution state.
- **`invokedynamic` differs:** caching of a dynamically-computed call site is specified per *instruction site*, and must not be inferred as identical to `CONSTANT_Dynamic`. Both use `BootstrapMethods`, yet their purposes and linkage units differ.

### Contention When Multiple Threads Touch an Entry Simultaneously for the First Time

An important exception to saying "the bootstrap is called exactly once":

The JVMS allows **multiple threads to simultaneously begin resolving** the same unresolved symbolic reference. In that scenario, the bootstrap method can be **invoked concurrently multiple times**. The JVM selects the result of **one invocation** and publishes it consistently to the threads; the results of other invocations are discarded.

Therefore:

- Do not write a bootstrap with **non-repeatable side effects**, such as charging money, sending emails, or creating non-idempotent transactions.
- If the bootstrap uses global state, it needs **thread-safety** or explicit race protection.
- **Once a result or error has been selected and installed**, later resolutions do not re-execute the bootstrap.
- Sequential tests may observe `calls = 1` for an entry; **do not turn that observation into a strict contract for concurrent first-use**.

**Summary:** Caching is a guaranteed property; an *exactly-once side effect* of the bootstrap is **not**.

## 6. What Does the Bootstrap Method Receive?

For a dynamic constant with no static bootstrap arguments, the common pattern is:

```java
public static Object bootstrap(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type) {
    // Compute/look up the requested constant.
    return ...;
}
```

This is **illustrative code** (`...` should be replaced by an expression returning an actual value in an application). Three semantically required parameters:

| Parameter | Meaning |
| --- | --- |
| `lookup` | Context of the class referencing the dynamic constant, used for access control |
| `name` | Unqualified name of the dynamic constant, taken from `NameAndType` |
| `type` | `Class<?>` object of the result type required by the descriptor |

Any additional static bootstrap arguments are passed **after these three arguments** and are resolved in the order described by the constant pool / `BootstrapMethods`.

**The return type can be `Object`**, provided the actual value can be converted to the descriptor's type. For example, result type `String` needs a `String` (or `null`); type `long` needs an object/conversion valid for primitive `long`.

The JVM resolves the bootstrap handle before invoking it. Errors in class name, access rights, method type, static args, or reference cycles can cause linking to fail **before the bootstrap body runs**.

## 7. Simple Java 11 Example: Ordinary `ldc` Is Not Yet Condy

File **`PlainLdcDemo.java`**:

```java
public class PlainLdcDemo {
    public static void main(String[] args) {
        String message = "hello-ldc";
        long count = 1234567890123L;
        System.out.println(message);
        System.out.println(count);
    }
}
```

```bash
javac --release 11 -encoding UTF-8 PlainLdcDemo.java
java PlainLdcDemo
javap -c -p PlainLdcDemo
```

Stdout when running `java PlainLdcDemo`:

```text
hello-ldc
1234567890123
```

In the `javap -c` output, you will see bytecode similar to:

```text
ldc    #...    // String hello-ldc
ldc2_w #...    // long 1234567890123l
```

This example only illustrates **loading from the constant pool**. The `String` literal and `long` numeric constant here are **ordinary constants**, **not** `CONSTANT_Dynamic_info`. Running `javap -v` distinguishes `String`/`Long` tags from the `Dynamic` tag.

**Compilation note:** If you change `long` to `0L` or `1L`, `javac` may choose `lconst_0`/`lconst_1` instead of `ldc2_w`. Do not write tests depending on a specific opcode when the input is not fixed.

## 8. Real Example: Generating a Java 11 Class File Containing `CONSTANT_Dynamic`

**Because Java 11 provides no source syntax to write condy directly**, this section creates a minimal class file using standard Java SE APIs: `ByteArrayOutputStream` and `DataOutputStream`. It uses no internal ASM, requires no Maven dependencies, and needs no `--add-exports` flag.

The generator writes class **`GeneratedCondy`** (class-file version **55**, Java 11) with these methods:

| Method of GeneratedCondy | Instruction | Constant Pool | Expectation |
| --- | --- | --- | --- |
| `first()` | `ldc` | Dynamic `FIRST:String` | First use triggers bootstrap |
| `again()` | `ldc_w` | **Same FIRST entry** | Uses cached result |
| `second()` | `ldc_w` | Different Dynamic `SECOND:String` | Bootstrap runs for the new entry |
| `number()` | `ldc2_w` | Dynamic `LONG:long` | Produces `long` value 99 |
| `broken()` | `ldc_w` | Dynamic `BROKEN:String` | Bootstrap throws exception; failure is recorded |

All dynamic constants use **one bootstrap method** in the test program. The example is a *bytecode fixture* for learning the JVM, **not** a template for manually emitting classfiles in production.

### Complete File `CondyLazyDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.InvocationTargetException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class CondyLazyDemo {
    private static int calls;

    // Bootstrap method for GeneratedCondy's CONSTANT_Dynamic entries.
    public static Object bootstrap(
            MethodHandles.Lookup caller, String name, Class<?> type) {
        int n = ++calls;
        if ("BROKEN".equals(name)) {
            throw new IllegalArgumentException("demo bootstrap failure");
        }
        if ("LONG".equals(name)) {
            return Long.valueOf(99L);
        }
        return name + "#" + n;
    }

    static final class Pool {
        final List<byte[]> entries = new ArrayList<>();

        int add(byte[] bytes) {
            entries.add(bytes);
            return entries.size(); // Constant pool index starts at 1.
        }

        int utf(String value) throws IOException {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);
            out.writeByte(1);            // CONSTANT_Utf8
            out.writeUTF(value);         // Class-file modified UTF-8
            return add(bytes.toByteArray());
        }

        int twoShorts(int tag, int first, int second)
                throws IOException {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);
            out.writeByte(tag);
            out.writeShort(first);
            out.writeShort(second);
            return add(bytes.toByteArray());
        }

        int clazz(String internalName) throws IOException {
            return oneShort(7, utf(internalName)); // CONSTANT_Class
        }

        int oneShort(int tag, int index) throws IOException {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);
            out.writeByte(tag);
            out.writeShort(index);
            return add(bytes.toByteArray());
        }

        int nameType(String name, String descriptor)
                throws IOException {
            return twoShorts(12, utf(name), utf(descriptor));
        }

        int methodRef(int owner, int nameType) throws IOException {
            return twoShorts(10, owner, nameType);
        }

        int methodHandle(int methodRef) throws IOException {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);
            out.writeByte(15);           // CONSTANT_MethodHandle
            out.writeByte(6);            // REF_invokeStatic
            out.writeShort(methodRef);
            return add(bytes.toByteArray());
        }

        int dynamic(int bootstrapIndex, int nameType)
                throws IOException {
            return twoShorts(17, bootstrapIndex, nameType);
        }

        void writeTo(DataOutputStream out) throws IOException {
            out.writeShort(entries.size() + 1);
            for (byte[] entry : entries) {
                out.write(entry);
            }
        }
    }

    static void method(DataOutputStream out, int flags,
                       int name, int desc, int codeName,
                       int maxStack, int maxLocals, byte[] code)
            throws IOException {
        out.writeShort(flags);
        out.writeShort(name);
        out.writeShort(desc);
        out.writeShort(1);            // attributes_count = Code
        out.writeShort(codeName);
        out.writeInt(12 + code.length);
        out.writeShort(maxStack);
        out.writeShort(maxLocals);
        out.writeInt(code.length);
        out.write(code);
        out.writeShort(0);            // exception_table_length
        out.writeShort(0);            // Code.attributes_count
    }

    static byte[] generate() throws IOException {
        Pool pool = new Pool();

        int self = pool.clazz("GeneratedCondy");
        int object = pool.clazz("java/lang/Object");
        int code = pool.utf("Code");
        int bootstrapAttribute = pool.utf("BootstrapMethods");

        int initName = pool.utf("<init>");
        int voidDesc = pool.utf("()V");
        int objectInit = pool.methodRef(object,
                pool.nameType("<init>", "()V"));

        int support = pool.clazz("CondyLazyDemo");
        int supportMethod = pool.methodRef(support, pool.nameType(
                "bootstrap",
                "(Ljava/lang/invoke/MethodHandles$Lookup;"
                + "Ljava/lang/String;Ljava/lang/Class;)"
                + "Ljava/lang/Object;"));
        int handle = pool.methodHandle(supportMethod);

        // BootstrapMethods index is 0, distinct from CP index.
        int first = pool.dynamic(0,
                pool.nameType("FIRST", "Ljava/lang/String;"));
        int second = pool.dynamic(0,
                pool.nameType("SECOND", "Ljava/lang/String;"));
        int number = pool.dynamic(0, pool.nameType("LONG", "J"));
        int broken = pool.dynamic(0,
                pool.nameType("BROKEN", "Ljava/lang/String;"));

        int firstName = pool.utf("first");
        int againName = pool.utf("again");
        int secondName = pool.utf("second");
        int numberName = pool.utf("number");
        int brokenName = pool.utf("broken");
        int stringDesc = pool.utf("()Ljava/lang/String;");
        int longDesc = pool.utf("()J");

        if (first > 255) {
            throw new IOException("ldc index must fit one byte");
        }

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);

        out.writeInt(0xCAFEBABE);
        out.writeShort(0);            // minor_version
        out.writeShort(55);           // major_version: Java 11
        pool.writeTo(out);

        out.writeShort(0x0021);       // ACC_PUBLIC | ACC_SUPER
        out.writeShort(self);
        out.writeShort(object);
        out.writeShort(0);            // interfaces_count
        out.writeShort(0);            // fields_count
        out.writeShort(6);            // methods_count

        // public GeneratedCondy() { super(); }
        method(out, 0x0001, initName, voidDesc, code, 1, 1,
                new byte[] {
                        0x2a, (byte) 0xb7,
                        (byte) (objectInit >>> 8),
                        (byte) objectInit,
                        (byte) 0xb1
                });

        // first(): ldc #FIRST; areturn
        method(out, 0x0009, firstName, stringDesc, code, 1, 0,
                new byte[] {
                        0x12, (byte) first, (byte) 0xb0
                });

        // again(): ldc_w #FIRST; areturn (same CP entry)
        method(out, 0x0009, againName, stringDesc, code, 1, 0,
                new byte[] {
                        0x13, (byte) (first >>> 8),
                        (byte) first, (byte) 0xb0
                });

        // second(): ldc_w #SECOND; areturn
        method(out, 0x0009, secondName, stringDesc, code, 1, 0,
                new byte[] {
                        0x13, (byte) (second >>> 8),
                        (byte) second, (byte) 0xb0
                });

        // number(): ldc2_w #LONG; lreturn
        method(out, 0x0009, numberName, longDesc, code, 2, 0,
                new byte[] {
                        0x14, (byte) (number >>> 8),
                        (byte) number, (byte) 0xad
                });

        // broken(): ldc_w #BROKEN; areturn
        method(out, 0x0009, brokenName, stringDesc, code, 1, 0,
                new byte[] {
                        0x13, (byte) (broken >>> 8),
                        (byte) broken, (byte) 0xb0
                });

        // One bootstrap entry, no static bootstrap args.
        out.writeShort(1);            // class.attributes_count
        out.writeShort(bootstrapAttribute);
        out.writeInt(6);              // attribute_length
        out.writeShort(1);            // num_bootstrap_methods
        out.writeShort(handle);       // bootstrap_method_ref
        out.writeShort(0);            // num_bootstrap_arguments

        out.flush();
        return bytes.toByteArray();
    }

    static final class Loader extends ClassLoader {
        Loader() {
            super(CondyLazyDemo.class.getClassLoader());
        }

        Class<?> define(byte[] classFile) {
            return defineClass(
                    "GeneratedCondy", classFile, 0, classFile.length);
        }
    }

    static Object call(Class<?> type, String method) throws Exception {
        return type.getMethod(method).invoke(null);
    }

    static String brokenCall(Class<?> type) throws Exception {
        try {
            call(type, "broken");
            return "UNEXPECTED_SUCCESS";
        } catch (InvocationTargetException ex) {
            Throwable cause = ex.getCause();
            return cause.getClass().getSimpleName();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] classFile = generate();
        Files.write(Path.of("GeneratedCondy.class"), classFile);

        // Define class with custom loader without calling any ldc method.
        Class<?> generated = new Loader().define(classFile);
        System.out.println("after define: " + calls);

        System.out.println("first: " + call(generated, "first"));
        System.out.println("after first: " + calls);

        System.out.println("again: " + call(generated, "again"));
        System.out.println("after again: " + calls);

        System.out.println("second: " + call(generated, "second"));
        System.out.println("after second: " + calls);

        System.out.println("long: " + call(generated, "number"));
        System.out.println("after long: " + calls);

        System.out.println("broken 1: " + brokenCall(generated));
        System.out.println("after broken 1: " + calls);

        System.out.println("broken 2: " + brokenCall(generated));
        System.out.println("after broken 2: " + calls);
    }
}
```

Compile and run with JDK 11+:

```bash
javac --release 11 -encoding UTF-8 CondyLazyDemo.java
java CondyLazyDemo
javap -v -c -p GeneratedCondy
```

**Stdout of `java CondyLazyDemo`** in a sequential run on a JVMS-compliant JVM:

```text
after define: 0
first: FIRST#1
after first: 1
again: FIRST#1
after again: 1
second: SECOND#2
after second: 2
long: 99
after long: 3
broken 1: BootstrapMethodError
after broken 1: 4
broken 2: BootstrapMethodError
after broken 2: 4
```

The subsequent `javap` command prints bytecode and the constant pool; **it is not included in the fixed stdout above** because `javap -v` output is very long.

### Reading the Example Step by Step

- **After define: 0:** the class file has been created/defined, yet no instruction loading a dynamic constant has executed.
- **first: FIRST#1:** `ldc #FIRST` requests the value; the JVM invokes `CondyLazyDemo.bootstrap`, increments `calls` from 0 to 1, and returns a `String`.
- **again: FIRST#1:** `ldc_w` references **the exact same FIRST entry**, so the bootstrap does not run again. Different opcode, yet **the same constant-pool index**.
- **second: SECOND#2:** the SECOND entry is independent and resolved separately. Even with the same bootstrap method handle, it has a different name and its own cached value.
- **long: 99:** the LONG entry has descriptor `J`; it uses `ldc2_w` and `lreturn`. The bootstrap returns a valid `Long` from which the JVM obtains the primitive value.
- **broken 1:** the bootstrap throws `IllegalArgumentException`; because this is an exception rather than an `Error`, the JVM reports `BootstrapMethodError` during resolution.
- **broken 2:** the bootstrap is not called again; the chosen error was recorded for the same entry. `calls` remains 4.
- **Controlled ordering:** the program uses **a single thread** to execute the load instructions, so here the bootstrap call count is deterministic and easy to observe. Do not generalize this to an exactly-once guarantee under concurrency.

**Why use a custom class loader?** We generate bytecode and call `defineClass` directly without referencing `GeneratedCondy` in source. `GeneratedCondy.class` is written out so `javap` can inspect it. When running `java CondyLazyDemo` in a writable directory, you will see the file created; therefore run in a **test directory** and do not overwrite files of the same name in another project.

### Knowing What `javap` Will Show

In `javap -v -c -p GeneratedCondy`, look for:

```text
major version: 55
...
Dynamic    #0:FIRST:Ljava/lang/String;
Dynamic    #0:SECOND:Ljava/lang/String;
Dynamic    #0:LONG:J
Dynamic    #0:BROKEN:Ljava/lang/String;
...
public static java.lang.String first();
    ldc ...
...
public static java.lang.String again();
    ldc_w ...
...
public static long number();
    ldc2_w ...
...
BootstrapMethods:
    ... CondyLazyDemo.bootstrap ...
```

This is a **formatting excerpt**, not a full fixed output with `#N` indices. Check the essential metadata: `Dynamic` tag, bootstrap index, descriptor, opcode, and class-file version. `javap` only **reads bytecode**; it does not execute the program's bootstraps.

## 9. Why Did the Example Build a Class File Manually Instead of Having `javac` Emit Condy?

Learners easily write a Java class containing:

```java
static final String VALUE = expensive();
```

and think `VALUE` is a dynamic constant. In reality, that expression usually executes during **class initialization** (`<clinit>`) and stores into a static field. It is **not** a `CONSTANT_Dynamic_info` entry just because it involves computation.

Comparison:

| Trait | Static field initialized by code | Dynamic constant / condy |
| --- | --- | --- |
| Where the value lives | Static field of the class | Resolved symbolic reference value in the run-time constant pool |
| Computation point | During class initialization if that code path runs | When the entry is requested by an `ldc*` instruction or bootstrap argument |
| Representation | `putstatic` / `getstatic` and initialization bytecode | `CONSTANT_Dynamic_info` and `BootstrapMethods` |
| Cache | Class field | Resolution state of the constant-pool entry |
| Error case | `ExceptionInInitializerError` may relate to `<clinit>` | `BootstrapMethodError` and linking/resolution errors per JVMS |
| How to inspect | `javap -c -v` shows `<clinit>`/fields | `javap -c -v` shows `Dynamic`/`BootstrapMethods` |

**Also do not equate `condy` with `invokedynamic`:** `invokedynamic` computes a **`CallSite`** to determine the call target, whereas `CONSTANT_Dynamic` computes a **constant value** pushed onto the stack. They share the bootstrap mechanism at the JVM level, yet serve different purposes.

Constant-describing APIs like `java.lang.constant.DynamicConstantDesc` and `ConstantDesc` were added in **Java 12** and **do not exist in the Java 11 API**. They can be used when writing bytecode tools on newer JDKs, while the core of condy is a **Java 11 classfile feature**. Do not put `import java.lang.constant.DynamicConstantDesc` in a program compiled with `javac --release 11`.

## 10. Failure Path: Exceptions, Type Mismatch, and Retries

Dynamic constant resolution has three conceptual stages:

1. **Preparation:** resolve the bootstrap handle, determine name and result type, resolve static args.
2. **Bootstrap invocation:** pass `Lookup`, `String name`, `Class<?> type`, and additional args to the method handle.
3. **Result checking:** convert the result to the type described by the field descriptor and record success or failure.

| Situation | Outcome |
| --- | --- |
| Bootstrap returns a `String` for a `String` descriptor | Resolution succeeds |
| Bootstrap returns `Long.valueOf(99)` for descriptor `J` | Valid conversion to `long`, succeeds |
| Bootstrap returns the wrong type, cannot cast/unbox | `BootstrapMethodError` |
| Bootstrap returns `null` when the descriptor is a reference | Can be a valid `null` constant |
| Bootstrap returns `null` for a primitive | `BootstrapMethodError` because it cannot be unboxed |
| Bootstrap throws a checked/unchecked exception not extending `Error` | JVM wraps into `BootstrapMethodError`, records failure |
| Bootstrap throws an `Error` | Resolution fails with that `Error` |
| A static bootstrap arg cyclically depends on the dynamic constant itself | Resolution failure, per JVMS possibly `StackOverflowError` |
| Same entry used after failure | Replays **the recorded error**, does not auto-retry bootstrap |
| Another entry even using the same bootstrap | Has its own resolution state |

**Do not use `BootstrapMethodError` as a business error to be retried endlessly.** If a bootstrap relies on an unstable external system, the first failure can **poison** the entry for that lifecycle. Condy is better suited for values that can be **stably** computed from metadata and appropriate runtime state, not API queries that might lose network connectivity on each use.

### Null and Primitives

`ConstantBootstraps.nullConstant(...)` has existed since Java 11 to represent a reference constant with value `null`. This case **differs** from a bootstrap returning `null` for a primitive descriptor, because primitives do not accept `null`.

Because `ldc` can push `null` onto the stack when that is a reference condy result, do not assume every `ldc` always returns a non-null reference.

## 11. `ConstantBootstraps` in JDK 11

Java 11 provides the `java.lang.invoke.ConstantBootstraps` class with built-in bootstraps:

| Method | Purpose |
| --- | --- |
| `nullConstant(Lookup,String,Class<?>)` | Reference `null` constant |
| `primitiveClass(Lookup,String,Class<?>)` | Obtain primitive `Class` mirror by descriptor |
| `enumConstant(Lookup,String,Class<E>)` | Obtain an enum constant by name |
| `getStaticFinal(...)` | Read a valid static final field |
| `invoke(...)` | Invoke a `MethodHandle` to compute a result |
| `fieldVarHandle(...)` | Look up a `VarHandle` for an instance field |
| `staticFieldVarHandle(...)` | Look up a `VarHandle` for a static field |
| `arrayVarHandle(...)` | Look up a `VarHandle` for an array element |

These methods **can be called directly** from Java, yet a direct call is just an **ordinary method invocation**. They actually act as *bootstraps of a dynamic constant* when referenced via class-file metadata and resolved by the JVM.

### Separate Demo: Calling the API Without Pretending to Create Condy

File **`ConstantBootstrapsApiDemo.java`**:

```java
import java.lang.invoke.ConstantBootstraps;
import java.lang.invoke.MethodHandles;

public class ConstantBootstrapsApiDemo {
    enum Mode { FAST, SAFE }

    public static void main(String[] args) {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        Class<?> intType =
                ConstantBootstraps.primitiveClass(
                        lookup, "I", Class.class);

        Mode mode = ConstantBootstraps.enumConstant(
                lookup, "FAST", Mode.class);

        Object absent = ConstantBootstraps.nullConstant(
                lookup, "NOT_USED", String.class);

        System.out.println("primitive: " + (intType == int.class));
        System.out.println("enum: " + (mode == Mode.FAST));
        System.out.println("null: " + (absent == null));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 ConstantBootstrapsApiDemo.java
java ConstantBootstrapsApiDemo
```

```text
primitive: true
enum: true
null: true
```

This is a demo of **built-in bootstrap methods**, **not** an example triggering `ldc #Dynamic`. `CondyLazyDemo` is the one that creates a classfile with real dynamic constants. Distinguish these two kinds of demos so you do not draw wrong conclusions about caching/laziness merely from calling Java methods directly.

## 12. Separating Levels of "Laziness": Class Loading, Init, Bootstrap, and JIT

| Layer | What Happens | Why It Is Not the Same Behavior |
| --- | --- | --- |
| **Class loading** | Reading/defining the class file and constant pool | Does not force computing all dynamic constants |
| **Verification/preparation** | Verifying format, preparing fields | Not equivalent to running bootstraps of unused condys |
| **Class initialization** | Running `<clinit>`, assigning static fields | Can run arbitrary logic, yet is a separate mechanism |
| **Dynamic constant resolution** | Computing and caching a CP symbolic reference's value | Triggered when `ldc*` or a bootstrap arg requires it |
| **JIT optimization** | May optimize execution once semantics are established | Must not break observable JVM resolution boundaries |
| **Application lazy field** | Code defers object creation via supplier/holder | Does not create `CONSTANT_Dynamic_info` unless bytecode is emitted |

**Not everything containing the word "constant" is deeply immutable.** A bootstrap can return a **mutable object**; the JVM caches the reference, yet the contents inside the object can change via application code. Hence "constant" here refers to **the entry's resolution result**, not a guarantee that the object is immutable or thread-safe.

If a bootstrap creates a shared data structure, use an immutable object or establish a clear synchronization policy. Avoid using condy to conceal dangerous side effects just because the value appears to be computed once.

## 13. Static Bootstrap Arguments Can Also Use Condy

A `BootstrapMethods` entry can declare a list of static args. Conceptual example:

```text
#18 = Dynamic #0:BASE:Ljava/lang/String;
#23 = Dynamic #1:DERIVED:Ljava/lang/String;

BootstrapMethods:
  0 -> bootstrapBase()
  1 -> bootstrapDerived(staticArg = #18)
```

If the JVM needs `#23` before `#18`:

1. The JVM begins resolution of `#23`.
2. To invoke `bootstrapDerived`, it must **resolve staticArg `#18`**.
3. Resolving `#18` may invoke `bootstrapBase` **right then**.
4. Once `#18` has a value, `bootstrapDerived` receives that value to compute `#23`.
5. Later, an independent `ldc #18` uses the already-cached result of `#18`.

This is an explanatory diagram, not runnable Java/asm commands. It explains why saying "condy is only lazy until its own direct `ldc`" is **incomplete**: bootstrap arguments are also a specified trigger path.

**Preventing loops:** If `#18` in turn depends on `#23` via static args, the JVM cannot produce a valid result by resolving cyclically forever. The JVMS requires detecting/throwing `StackOverflowError` in self-dependency cases, rather than returning a dummy value or looping infinitely as normal behavior.

## 14. Caching Across Two Class Loaders

Suppose:

```text
Loader A -> GeneratedCondy.class -> runtime constant pool A -> #FIRST
Loader B -> GeneratedCondy.class -> runtime constant pool B -> #FIRST
```

Defining the class twice through two different loaders creates **two separate `Class` objects**, with corresponding resolution-state areas. Thus, each side can invoke the bootstrap separately for `#FIRST` when first needed.

This is relevant to:

- Tests running the same bytecode defined via different loaders.
- Frameworks using plugins / reloadable classloaders.
- Container applications running multiple modules/tenants with separate loaders.
- Bytecode tools comparing two copies of a class even with the same binary name.

**Do not use a shared `static int counter` in the bootstrap class to prove VM-wide caching**: that counter is just an observer variable in the bootstrap class. Condy caching remains the per-entry resolution state of the defined class, which does not necessarily share the same lifecycle as the counter.

When running the demo with a newly generated class from another loader, the bootstrap can run again for the `FIRST` entry in the new class, even while the original bootstrap class remains loaded and its counter has not been reset.

## 15. Testing Correctness: What Should Be Checked?

| Scenario | Expectation |
| --- | --- |
| Define class without executing `ldc #C` | Bootstrap for `#C` has not been triggered by direct `ldc` |
| First execution of `ldc #C` | Resolution produces a value or reports an error |
| Next execution of `ldc_w #C` | Uses the same result/error of entry `#C` |
| Touch a different entry `#D` | Resolves `#D` separately when needed |
| `ldc2_w` with descriptor `J`/`D` | Pushes valid `long`/`double` value |
| BSM throws a non-`Error` exception | Receives `BootstrapMethodError` |
| Same failed entry invoked again | Does not re-run bootstrap as a retry |
| Bootstrap returns wrong-typed result | Resolution fails |
| BSM returns `null` for a reference | Can succeed with `null` value |
| BSM returns `null` for a primitive | Resolution fails |
| Static argument is condy `#A` | `#A` is resolved before passing into outer bootstrap |
| Two threads touch same unresolved entry | **Multiple** concurrent BSM invocations may occur; one result is chosen |
| Two class loaders define identical bytes | Each class has its own resolution state |

`CondyLazyDemo` verifies most basic cases **sequentially on one thread**, using a real classfile. For concurrency, do **not** assert "bootstrap was called exactly once" in multithreaded tests: the JVMS permits more than one invocation under contention.

### Self-Running Assertions to Catch Regressions

Checks can be added to `CondyLazyDemo.main` after each milestone (this is an **illustrative snippet**, not a standalone file):

```java
if (calls != 0) {
    throw new AssertionError("Condy resolved before use");
}

String firstValue = (String) call(generated, "first");
if (!"FIRST#1".equals(firstValue) || calls != 1) {
    throw new AssertionError("First lazy resolution failed");
}

String againValue = (String) call(generated, "again");
if (firstValue != againValue || calls != 1) {
    throw new AssertionError("Cached constant not reused");
}
```

Here `firstValue != againValue` compares **the same object reference**, because both loads refer to the same already-resolved entry. If different entries are chosen whose bootstrap returns two `String`s with equal contents, reference identity between the two entries must not be expected.

**Placement note:** When inserting tests, place them **right after defining the class and before the `main` print output**, or create a separate test program; do not insert them at the end of `main` after everything has run and assert `calls == 0`. The snippet illustrates the rule rather than instructing you to copy the block verbatim at the end of the file.

## 16. Common Pitfalls

| Mistake | Consequence | Correct Understanding |
| --- | --- | --- |
| "At class load time, the bootstrap of every condy runs" | Misunderstands lazy resolution | Only when `ldc*` or a static argument needs it |
| "A bootstrap method is called strictly once VM-wide" | Wrong about multiple entries, loaders, threads | Cached per symbolic reference; concurrency can call multiple times |
| "`ldc_w` loads `long`/`double`" | Confuses index width with value type | `long`/`double` use `ldc2_w` |
| "Any `static final` is `CONSTANT_Dynamic`" | Confuses class init with constant-pool resolution | Check with `javap -v` |
| "Condy is the same as `invokedynamic`" | Wrong about result and linkage unit | Condy computes a value; `invokedynamic` computes a `CallSite` |
| "A failing bootstrap will be retried by the JVM next time" | Failure is cached, retries are futile | Fix class/runtime, do not rely on retries |
| "Because of caching, BSM side effects happen exactly once" | Races can duplicate side effects | BSM must be thread-safe and side-effect-safe |
| "A dynamic constant must return an immutable object" | Runtime only caches the value/reference | Design immutable objects yourself if needed |
| "A primitive condy can return `null`" | Cannot unbox `null` | Return a valid wrapper/compatible value |
| "Use `DynamicConstantDesc` on Java 11" | That API is Java 12+ | Java 11 uses classfiles/bytecode or compatible APIs |
| "Running `javap` already triggers the bootstrap" | `javap` reads the classfile without running code | Executing the class triggers resolution |
| "Internal ASM can be used without restriction on any JDK" | Unstable and hits module encapsulation | Use official and compatible classfile APIs/libraries |
| "Condy cache is global by constant name" | Different classes/loaders have distinct pools | Scoped by class and symbolic reference |

## 17. Applying to Real Code

For most Java backend applications, you **do not need to craft `CONSTANT_Dynamic`** by hand. Instead:

1. **Let compilers/toolchains generate valid bytecode** if building a framework or runtime.
2. In classfile-processing tools, recognize `CONSTANT_Dynamic_info` (tag 17) and the `BootstrapMethods` attribute when analyzing/transforming; do not drop metadata.
3. If writing a custom bootstrap, use a signature compatible with `Lookup,String,Class<?>` and additional static args, and validate results against the descriptor.
4. Avoid side effects, network I/O, or non-deterministic state when the bootstrap runs; error caching makes stability critical.
5. Handle concurrency when a class is first used by multiple threads.
6. Do not assume `javac` will emit condy for a `final` expression, lambda, or static initializer in your source.
7. Check classfile version: `CONSTANT_Dynamic_info` requires **Java 11 / major 55+**. Older runtimes cannot load Java 11 classfiles.
8. Use `javap -v -c -p` on built artifacts when diagnosing opcodes and bootstrap metadata, instead of guessing from source.
9. When upgrading the JDK, check compatibility of bytecode tooling, classloaders, and bootstraps, without relying on internal JDK packages.
10. If the goal is simply lazy initialization of an application object, use standard Java-source patterns (holder, supplier, lazy field) rather than writing condy bytecode manually.

From Java 12 onward, the `java.lang.constant` family helps represent **nominal descriptors** of constants for convenient manipulation by bytecode tools. A call to `DynamicConstantDesc.resolveConstantDesc(...)` simulates resolution via reflection and, per its documentation, **does not cache the result like the JVM runtime constant pool**. So on newer JDKs, also avoid equating "resolving a descriptor via API" with "executing `ldc` on a JVM-managed entry".

## 18. Self-Check

**Question 1.** A classfile contains `CONSTANT_Dynamic #C` in the constant pool, yet code has not reached `ldc #C` and no bootstrap needs it as an argument. Must the BSM have run already?

**Question 2.** Do `ldc #C` and `ldc_w #C` in the same class share the cached value?

**Question 3.** A dynamic constant has descriptor `J` (`long`). Is `ldc_w` valid if the index is small?

**Question 4.** If the bootstrap fails on first attempt with `IllegalArgumentException`, will the JVM re-run the bootstrap next time?

**Question 5.** Two entries `#C` and `#D` share the same bootstrap method. Can we conclude they are a single constant?

**Question 6.** If two threads race to resolve `#C` at the same time, are bootstrap side effects guaranteed to run once?

**Question 7.** Writing `static final String X = factory();` in Java 11 means `javac` definitely emits `CONSTANT_Dynamic`?

**Question 8.** Is `DynamicConstantDesc` available since Java 11 or Java 12?

**Question 9.** Can a dynamic constant be resolved before its direct `ldc` if it is a static argument of another bootstrap?

**Question 10.** If condy caches a reference to a mutable object, does that object automatically become immutable?

**Answers:**

1. **No.** The JVMS requires not resolving prior to direct/indirect demand as described.
2. **Yes**, if pointing to the same symbolic reference/constant-pool entry.
3. **No.** Descriptor `J` uses `ldc2_w`.
4. **No.** The resolution failure is recorded; non-`Error` exceptions are typically wrapped in `BootstrapMethodError`.
5. **No.** Caching is tied to the entry/reference; two entries can have different values and resolution times.
6. **No.** Multiple bootstrap invocations can occur concurrently; the JVM picks one result.
7. **No.** Normally that is static field initialization via `<clinit>`.
8. **Java 12**; condy classfile support started in Java 11.
9. **Yes.** Resolving static bootstrap arguments is a valid trigger source.
10. **No.** The reference value is cached, yet the internal state of a mutable object is not "frozen" by the JVM.

## 19. Conclusion

- **`CONSTANT_Dynamic_info` (tag 17, Java 11)** describes how to compute a constant value via a bootstrap method.
- **`ldc`/`ldc_w`** are used for eligible values other than `long`/`double`; **`ldc2_w`** is used for `long`/`double`.
- **Lazy resolution is a specification requirement:** a dynamic constant is not resolved before an `ldc*` executes or a bootstrap needs it as a static argument.
- Results **or errors** are recorded per constant-pool symbolic reference; subsequent uses do not need to re-invoke the bootstrap.
- **Concurrent multiple bootstrap executions can occur** when threads race on an unresolved entry, so do not rely on exactly-once side effects.
- A dynamic constant is not synonymous with `static final`, `invokedynamic`, `DynamicConstantDesc.resolveConstantDesc()`, or deep immutability.

## Official References

- [OpenJDK JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309).
- [Java SE 11 — JVMS §4.4.10: CONSTANT_Dynamic_info](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.4.10).
- [Java SE 11 — JVMS §4.7.23: BootstrapMethods attribute](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.23).
- [Java SE 11 — JVMS §5.4.3: Resolution and §5.4.3.6: Dynamic Constant Resolution](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3.6).
- [Java SE 11 — JVMS §6.5: ldc, ldc_w, ldc2_w](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-6.html#jvms-6.5.ldc).
- [Java SE 11 — ConstantBootstraps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/ConstantBootstraps.html).
- [Java SE 12 — java.lang.constant (descriptor API added after Java 11)](https://docs.oracle.com/en/java/javase/12/docs/api/java.base/java/lang/constant/package-summary.html).
