# Distinguishing `CONSTANT_Dynamic` (Dynamic Constant) and `invokedynamic` in the JVM (Java 11+)

## 1. Lesson Objectives

Two JVM features are easily confused because **both use a bootstrap method** and both defer linking/resolution until needed:

- **Dynamic constant (condy):** the `CONSTANT_Dynamic_info` entry in the *constant pool*. The JVM uses a bootstrap to produce **a value** of the declared type, and can then push that value onto the operand stack with `ldc`, `ldc_w`, or `ldc2_w`. Condy became standard in **Java 11**, per **JEP 309**.
- **Dynamic call site (indy):** the `CONSTANT_InvokeDynamic_info` entry in the constant pool referenced by the **`invokedynamic`** instruction. The JVM uses a bootstrap to produce **a `CallSite`**, linking the call instruction to a target `MethodHandle`. `invokedynamic` has existed since **Java 7**, per JSR 292, and remains widely used in modern JDKs.

**Quick mnemonic:** *condy resolves to data*, whereas *indy links to invocation behavior*. They share the bootstrap mechanism, yet **their outcomes, descriptor types, opcodes, and runtime characteristics are completely different**.

This lesson moves from concepts to an actual classfile, complete with a Java 11 program that **creates its own version 55 classfile** containing both tag 17 and tag 18, runs them, and verifies with `javap -v`. No ASM library, no network downloads, and no internal module flags are required.

**Current scope:** the JVMS rules for `CONSTANT_Dynamic`/`CONSTANT_InvokeDynamic`, `BootstrapMethods`, `CallSite`, and `MethodHandle` **still apply in newer JDKs**; nothing relies on legacy APIs or obsolete classfile structures.

## 2. First: What Is the Constant Pool?

A `.class` file contains the **`constant_pool`** table, whose entries represent class/method/field names, strings, numbers, methods, method handles, and information used for bytecode linkage. Some entries hold **static values**, while others are **symbolic references** requiring resolution.

Example:

```text
ClassFile:
  magic             0xCAFEBABE
  major_version     55 (Java 11)
  constant_pool:
      #1   Utf8 ...
      #... Class ...
      #... NameAndType ...
      #... MethodHandle ...
      #20  Dynamic       #0:greeting:Ljava/lang/String;
      #24  Dynamic       #0:answer:J
      #28  InvokeDynamic #1:calculate:(I)I
  methods:
      getString() : String   -> ldc_w #20; areturn
      getLong()   : long     -> ldc2_w #24; lreturn
      call(int)   : int      -> iload_0; invokedynamic #28; ireturn
  attributes:
      BootstrapMethods:
          0 -> bootstrap producing constant value
          1 -> bootstrap producing CallSite
```

This is a **simplified** structure, not directly compilable Java source. Section 8 provides a standalone generator and real `javap` output.

`ldc` loads a value from the constant pool. `invokedynamic` links a call site and then invokes its target. Both can trigger a bootstrap, but the goals of their bootstraps differ.

**Do not confuse:** the name "constant pool" does not mean every entry is a literal fixed when `javac` runs. For condy, the value can be **computed in the JVM at runtime** when resolution happens. For indy, the constant pool stores a **call-site descriptor** so the JVM can link the call instruction.

## 3. Core Comparison Table

| Criterion | Dynamic constant — condy | `invokedynamic` — indy |
| --- | --- | --- |
| Constant-pool tag | **`CONSTANT_Dynamic` = 17** | **`CONSTANT_InvokeDynamic` = 18** |
| Available since | **Java 11** (JEP 309, classfile 55.0) | **Java 7** (JSR 292, classfile 51.0) |
| Meaning | **A dynamically computed constant/value** | **A dynamically linked method call site** |
| `NameAndType` descriptor | **Field descriptor**, e.g., `Ljava/lang/String;`, `I`, `J` | **Method descriptor**, e.g., `(I)I`, `(Ljava/lang/String;)V` |
| Bootstrap parameter types | `(Lookup, String, Class<?>, ...)` | `(Lookup, String, MethodType, ...)` |
| Bootstrap return value | A **value** compatible with the constant type | A **`CallSite`** whose target matches the method type |
| Typical bytecode | `ldc`, `ldc_w`, `ldc2_w`; or static bootstrap argument | `invokedynamic` |
| Each bytecode execution | Pushes the **resolved value** back onto the operand stack | **Invokes** the target MethodHandle via the linked call site |
| State caching | The value chosen by resolution is **stable** for the corresponding symbolic reference | The **`CallSite`** linkage is retained; the target can be fixed or mutable depending on CallSite kind |
| Can accept primitives? | Yes: e.g., `int`, `long`, `double` | Method descriptor can accept/return primitives like normal methods |
| What is it used for? | Complex literals, constants from metadata, static bootstrap arguments | Lambdas, dynamic language dispatch, string concatenation, runtime linkage |
| Result description | `String`, `long`, `Class`, `MethodHandle`, ... | `MethodHandle` invocation returning according to the method descriptor |

**Specifically:** the name `CONSTANT_InvokeDynamic` has "CONSTANT" because it is a **constant-pool entry kind**, **not** because the call's result is a constant value. An `invokedynamic` instruction can return different results on each invocation, depending on inputs and target.

## 4. Two Classfile Structures: Similar Shape, Different Descriptor Kinds

Both `CONSTANT_Dynamic_info` and `CONSTANT_InvokeDynamic_info` consist of a tag, an index into `BootstrapMethods`, and a `NameAndType` index:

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

Although *the byte layout is similar*, `name_and_type_index` must point to different descriptors:

```text
Dynamic:
  name = "greeting"
  descriptor = "Ljava/lang/String;"    // FIELD descriptor

InvokeDynamic:
  name = "calculate"
  descriptor = "(I)I"                  // METHOD descriptor: int -> int
```

A field descriptor specifies a JVM data type (excluding `void`). A method descriptor specifies **a parameter list and a return type**. Therefore it is invalid to use `(I)I` for a `CONSTANT_Dynamic` or `Ljava/lang/String;` for a `CONSTANT_InvokeDynamic`.

A `BootstrapMethods` entry typically has:

```text
BootstrapMethods:
  bootstrap_method_ref    -> MethodHandle to bootstrap method
  bootstrap_arguments[]   -> 0 or more loadable constants
```

Key points to understand:

- **The bootstrap index is an index into the `BootstrapMethods` table, not directly a constant-pool index.**
- The bootstrap method handle can point to a suitable static method, commonly represented with `REF_invokeStatic` (reference kind 6).
- Multiple condy/indy entries can **reference the same `BootstrapMethods` entry**, yet they remain **distinct symbolic references**. If the same bootstrap is called for two condy entries, **the value is not a shared cache keyed by bootstrap name**.
- **Static bootstrap arguments** can pass additional loadable constants, including `CONSTANT_Dynamic`; the JVM resolves any required arguments per resolution rules before calling the associated bootstrap.

### 4.1. Why Does Classfile Version Matter?

`CONSTANT_Dynamic` is valid only in classfiles of **major version 55 or higher** (Java 11+). `CONSTANT_InvokeDynamic` has been valid since classfile **major 51** (Java 7+). Putting tag 17 in an older file version can trigger `ClassFormatError`/verification or loading failures depending on the case.

`javac --release 11` **has no Java source syntax to directly write** a `CONSTANT_Dynamic` line. To actively create condy, a compiler/tool must **emit bytecode/classfiles** (for instance ASM with a condy-supporting version, or a custom program generator). By contrast, `javac` automatically emits `invokedynamic` for lambdas and eligible string concatenation.

## 5. Bootstrap Method: Different Parameters and Return Values

### 5.1. Bootstrap for Condy

Common pattern:

```java
public static Object constantBootstrap(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type) {
    if (type == String.class && name.equals("greeting")) {
        return "hello-condy";
    }
    if (type == long.class && name.equals("answer")) {
        return Long.valueOf(42);
    }
    throw new IllegalArgumentException(name + " : " + type);
}
```

Three standard parameters:

1. **`Lookup`:** lookup capability in the context of the class containing the symbolic reference, with corresponding access permissions.
2. **`String name`:** logical name in `NameAndType`, e.g., `greeting` or `answer`.
3. **`Class<?> type`:** the declared constant value type. For descriptor `J`, `type == long.class`.

The bootstrap can receive additional static arguments after the first three parameters. The returned value must be compatible with the expected type; a reference constant can legitimately be `null` (per reference typing), whereas a primitive must have a compatible value for the JVM to convert/unbox according to resolution rules.

**There is no requirement that the bootstrap be a zero-argument function**; the defining markers of condy are **`Class<?>`** for the constant type and the returned **value**, not what the bootstrap method is named.

If the bootstrap throws an error, returns the wrong type, or causes invalid recursive resolution, resolution can fail, commonly surfacing as **`BootstrapMethodError`** or another `LinkageError` depending on the case. Do not assume all bootstrap failures are wrapped identically: the JVMS has specific rules for `Error` versus other exceptions.

### 5.2. Bootstrap for Indy

Corresponding pattern:

```java
public static CallSite callBootstrap(
        MethodHandles.Lookup lookup,
        String name,
        MethodType type) throws ReflectiveOperationException {
    MethodHandle target = lookup.findStatic(
            MyBootstrap.class, "twice", type);
    return new ConstantCallSite(target);
}
```

The snippet above is **illustrative** and requires defining `MyBootstrap.twice` and full imports; the program in Section 8 has a different runnable bootstrap using `MutableCallSite`.

Three standard parameters:

1. **`Lookup`:** access privileges of the call site's location.
2. **`String name`:** logical name of the call site.
3. **`MethodType type`:** method type of the call site, e.g., `(int)int` corresponding to descriptor `(I)I`.

The bootstrap **must return a `CallSite`** whose target is compatible with the `invokedynamic` descriptor. A `CallSite` wraps a `MethodHandle` and represents the linkage state of the call instruction. If the bootstrap merely returns a `String` or `Integer`, it violates the contract.

`CallSite` has important variants:

- **`ConstantCallSite`:** fixed target after creation, suitable when behavior never needs to change.
- **`MutableCallSite`:** target can be changed via `setTarget`; use `MutableCallSite.syncAll(...)` to establish visibility conditions for changes according to the specified mechanism.
- **`VolatileCallSite`:** target changes with volatile semantics suited to cases requiring different visibility.

**Do not confuse "constant" in `ConstantCallSite` with `CONSTANT_Dynamic`.** `ConstantCallSite` still represents **an invocation site**, merely with a stable target method handle; it does not produce a condy value.

## 6. Resolution Process, Caching, and Runtime Timing

### 6.1. Path of a Condy

```text
bytecode: ldc_w #CONSTANT_Dynamic
                   |
                   v
 symbolic reference unresolved?
                   |
                  Yes
                   |
          resolve bootstrap handle
          resolve static bootstrap args
          call BSM(Lookup, String, Class, ...)
                   |
          verify return value type
                   |
          select/cache one resolved value
                   |
                   v
          push value onto operand stack
```

After successful resolution, subsequent `ldc_w` executions use the **resolved constant value** rather than re-running the bootstrap computation to create a new object on every `ldc`.

**Important regarding multithreading:** the JVMS allows two threads racing on resolution to run the bootstrap multiple times simultaneously; the JVM picks **one result** to install, and the others are discarded. Therefore, do not use a bootstrap with non-idempotent side effects under the assumption that "the bootstrap method runs exactly once across the JVM".

**Cache unit:** bound to the symbolic reference of a class/constant pool within its runtime context, **not** a JVM-wide shared value merely because the constant name or bootstrap code happens to match. Two classes with identical condy entries may resolve independently.

### 6.2. Path of an Indy

```text
bytecode: invokedynamic #CONSTANT_InvokeDynamic
                         |
                         v
             call site unlinked?
                         |
                        Yes
                         |
               resolve bootstrap handle
               resolve static bootstrap args
               call BSM(Lookup, String, MethodType, ...)
                         |
               check CallSite and type
               link CallSite to instruction
                         |
                         v
                CALL target MethodHandle
                         |
                subsequent calls: CALL target
                (no bootstrap each time)
```

An `invokedynamic` **does not invoke the bootstrap on every execution**; the bootstrap is used to **link the call site**, after which subsequent calls run the `CallSite`'s target. Under concurrency, racing bootstrap calls may occur and one result is chosen; avoid writing logic relying on **exactly-once side effects** in the bootstrap.

If the target is a `MutableCallSite`, `setTarget` can switch which function gets called on future dispatches; changing the target **does not require re-running the bootstrap**. The program in Section 8 demonstrates this.

### 6.3. Eager vs Lazy: Does It Always "Bootstrap on First Use"?

Conceptually, condy resolution happens when the symbolic reference is used and an indy call site is linked upon execution. A JVM may perform certain resolution steps eagerly as an implementation strategy, but **errors must be reported when reaching the symbolic reference under JVMS rules**. In typical observation on HotSpot, the bootstrap is called on first use.

Do not rely on absolute timing assumptions such as "once the class constructor has run, condy is definitely resolved" or "all bootstrap methods definitely run at class load". Each symbolic reference has its own resolution lifecycle.

## 7. Bytecode and Descriptors: A Side-by-Side Example

Suppose we need a `String` constant and a call site taking `int` and returning `int`:

```text
#20 = Dynamic      #0:greeting:Ljava/lang/String;
#28 = InvokeDynamic #1:calculate:(I)I
```

Instruction loading the constant:

```text
0: ldc_w          #20             // push String from condy
3: areturn
```

Instruction calling via indy:

```text
0: iload_0
1: invokedynamic  #28, 0          // call target with int argument
6: ireturn
```

**Instruction sizes:**

- `ldc` uses opcode + **1-byte constant-pool index**; `ldc_w` uses opcode + **2-byte index**. They load appropriate category 1 / reference types.
- `ldc2_w` uses opcode + **2-byte index**, dedicated to **`long`/`double`** constants (category 2). The demo includes a condy with descriptor `J` loaded via `ldc2_w`.
- `invokedynamic` uses opcode `0xba`, **2-byte constant-pool index + two zero bytes** per the JVM bytecode format. It performs a call with argument count/order and return type from the **method descriptor**.

**There is no separate opcode named `dynamic_constant`.** Condy is an **entry kind** used by constant-loading instructions. Conversely, `invokedynamic` is both a bytecode instruction name and associated with its own constant-pool entry kind.

### 7.1. When Does a Bootstrap Return `String` vs `CallSite`?

Condy example:

```java
// Condy BSM returns an Object compatible with the constant type.
// NameAndType: greeting:Ljava/lang/String;
return "hello-condy";
```

Indy example:

```java
// Indy BSM returns a CallSite containing the target MethodHandle.
// NameAndType: calculate:(I)I
return new MutableCallSite(methodHandleTarget);
```

They **cannot simply be swapped**: using an indy bootstrap for condy will not make a `CallSite` auto-execute like a method call; using a condy bootstrap for indy fails the `CallSite` contract.

## 8. Complete Java 11 Program: Generating and Executing Both `CONSTANT_Dynamic` and `invokedynamic`

**Why is a generator needed?** In Java 11, `javac` has no Java source syntax to specify `CONSTANT_Dynamic` directly. Thus, to actually **test condy**, you cannot just write `static final String S = makeString();` and call it condy: that can be field initialization in `<clinit>`, **not** constant-pool tag 17.

This example uses **`DataOutputStream`** to write a minimal classfile conforming to the JVMS structure, keeping the program **standalone without ASM/Byte Buddy/Internet**. It generates class `GeneratedCondyIndy` (classfile version **55**, Java 11) with three static methods:

- `getString() : String` loads `CONSTANT_Dynamic` with descriptor `Ljava/lang/String;` using `ldc_w`.
- `getLong() : long` loads `CONSTANT_Dynamic` with descriptor `J` using `ldc2_w`.
- `call(int) : int` uses `invokedynamic` with descriptor `(I)I`.

The condy bootstrap returns `"hello-condy"` or `Long.valueOf(42)`. The indy bootstrap returns a `MutableCallSite` initially pointing to `twice(int)`; after two calls, the program switches the target to `thrice(int)`.

**Scope warning:** a hand-written bytecode generator is for **teaching/testing**, not recommended for writing a manual classfile emitter in large production systems. In real systems, use a maintained, version-compatible bytecode generation library, or rely on the compiler.

### 8.1. File `DynamicVsInvokeDynamicDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.lang.invoke.CallSite;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.MutableCallSite;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class DynamicVsInvokeDynamicDemo {
    static int condyCalls = 0;
    static int indyCalls = 0;
    static MutableCallSite linkedSite;

    public static Object constantBootstrap(MethodHandles.Lookup lookup,
            String name, Class<?> type) {
        condyCalls++;
        if (type == String.class && name.equals("greeting")) {
            return "hello-condy";
        }
        if (type == long.class && name.equals("answer")) {
            return Long.valueOf(42);
        }
        throw new IllegalArgumentException(name + " : " + type);
    }

    public static CallSite callBootstrap(MethodHandles.Lookup lookup,
            String name, MethodType type) throws ReflectiveOperationException {
        indyCalls++;
        if (!name.equals("calculate") ||
                !type.equals(MethodType.methodType(int.class, int.class))) {
            throw new IllegalArgumentException(name + " : " + type);
        }
        linkedSite = new MutableCallSite(
                lookup.findStatic(DynamicVsInvokeDynamicDemo.class, "twice", type));
        return linkedSite;
    }

    public static int twice(int value) { return value * 2; }
    public static int thrice(int value) { return value * 3; }

    static final class Cp {
        final List<byte[]> values = new ArrayList<>();

        int add(int tag, int... fields) {
            try {
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                DataOutputStream out = new DataOutputStream(bytes);
                out.writeByte(tag);
                for (int field : fields) out.writeShort(field);
                values.add(bytes.toByteArray());
                return values.size();
            } catch (IOException error) {
                throw new AssertionError(error);
            }
        }

        int utf(String value) {
            try {
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                DataOutputStream out = new DataOutputStream(bytes);
                out.writeByte(1);
                out.writeUTF(value);
                values.add(bytes.toByteArray());
                return values.size();
            } catch (IOException error) {
                throw new AssertionError(error);
            }
        }

        int clazz(String internalName) {
            return add(7, utf(internalName));
        }

        int nat(String name, String descriptor) {
            return add(12, utf(name), utf(descriptor));
        }

        int methodref(int owner, String name, String descriptor) {
            return add(10, owner, nat(name, descriptor));
        }

        int mhStatic(int methodref) {
            try {
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                DataOutputStream out = new DataOutputStream(bytes);
                out.writeByte(15);
                out.writeByte(6); // REF_invokeStatic
                out.writeShort(methodref);
                values.add(bytes.toByteArray());
                return values.size();
            } catch (IOException error) {
                throw new AssertionError(error);
            }
        }

        int dynamic(int bootstrap, String name, String descriptor) {
            return add(17, bootstrap, nat(name, descriptor));
        }

        int indy(int bootstrap, String name, String descriptor) {
            return add(18, bootstrap, nat(name, descriptor));
        }

        void write(DataOutputStream out) throws IOException {
            out.writeShort(values.size() + 1);
            for (byte[] value : values) out.write(value);
        }
    }

    static void emitMethod(DataOutputStream out, int nameIndex,
                           int descriptorIndex, int codeName,
                           byte[] code, int maxStack, int maxLocals)
            throws IOException {
        out.writeShort(0x0009); // public static
        out.writeShort(nameIndex);
        out.writeShort(descriptorIndex);
        out.writeShort(1);
        out.writeShort(codeName);
        out.writeInt(12 + code.length);
        out.writeShort(maxStack);
        out.writeShort(maxLocals);
        out.writeInt(code.length);
        out.write(code);
        out.writeShort(0); // exception_table_length
        out.writeShort(0); // Code attributes_count
    }

    static byte[] makeClass() throws IOException {
        Cp cp = new Cp();
        int me = cp.clazz("GeneratedCondyIndy");
        int object = cp.clazz("java/lang/Object");
        int source = cp.clazz("DynamicVsInvokeDynamicDemo");
        int constMethod = cp.methodref(source, "constantBootstrap",
                "(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;Ljava/lang/Class;)Ljava/lang/Object;");
        int indyMethod = cp.methodref(source, "callBootstrap",
                "(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;Ljava/lang/invoke/MethodType;)Ljava/lang/invoke/CallSite;");
        int constHandle = cp.mhStatic(constMethod);
        int indyHandle = cp.mhStatic(indyMethod);
        int stringConstant = cp.dynamic(0, "greeting", "Ljava/lang/String;");
        int longConstant = cp.dynamic(0, "answer", "J");
        int dynamicCall = cp.indy(1, "calculate", "(I)I");
        int code = cp.utf("Code");
        int bootstrapMethods = cp.utf("BootstrapMethods");
        int getString = cp.utf("getString");
        int descString = cp.utf("()Ljava/lang/String;");
        int getLong = cp.utf("getLong");
        int descLong = cp.utf("()J");
        int call = cp.utf("call");
        int descCall = cp.utf("(I)I");

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeInt(0xCAFEBABE);
        out.writeShort(0);
        out.writeShort(55); // Java 11 classfile version
        cp.write(out);
        out.writeShort(0x0021); // ACC_PUBLIC, ACC_SUPER
        out.writeShort(me);
        out.writeShort(object);
        out.writeShort(0); // interfaces
        out.writeShort(0); // fields
        out.writeShort(3); // methods

        emitMethod(out, getString, descString, code,
                new byte[]{0x13, (byte)(stringConstant >>> 8),
                        (byte)stringConstant, (byte)0xb0}, 1, 0);
        emitMethod(out, getLong, descLong, code,
                new byte[]{0x14, (byte)(longConstant >>> 8),
                        (byte)longConstant, (byte)0xad}, 2, 0);
        emitMethod(out, call, descCall, code,
                new byte[]{0x1a, (byte)0xba, (byte)(dynamicCall >>> 8),
                        (byte)dynamicCall, 0, 0, (byte)0xac}, 1, 1);

        out.writeShort(1); // class attributes count
        out.writeShort(bootstrapMethods);
        out.writeInt(10); // 2 + 2*(method_ref + arguments_count)
        out.writeShort(2);
        out.writeShort(constHandle);
        out.writeShort(0);
        out.writeShort(indyHandle);
        out.writeShort(0);
        out.flush();
        return bytes.toByteArray();
    }

    public static void main(String[] args) throws Throwable {
        byte[] generated = makeClass();
        if (args.length == 1) {
            Files.write(Path.of(args[0], "GeneratedCondyIndy.class"), generated);
        }
        Class<?> clazz = MethodHandles.lookup().defineClass(generated);
        Method getString = clazz.getMethod("getString");
        Method getLong = clazz.getMethod("getLong");
        Method call = clazz.getMethod("call", int.class);

        System.out.println("classfile major: 55");
        System.out.println("first condy: " + getString.invoke(null));
        System.out.println("second condy: " + getString.invoke(null));
        System.out.println("long condy: " + getLong.invoke(null));
        System.out.println("condy BSM calls: " + condyCalls);

        System.out.println("first indy: " + call.invoke(null, 5));
        System.out.println("second indy: " + call.invoke(null, 6));
        System.out.println("indy BSM calls: " + indyCalls);
        MethodHandle triple = MethodHandles.lookup().findStatic(
                DynamicVsInvokeDynamicDemo.class, "thrice",
                MethodType.methodType(int.class, int.class));
        linkedSite.setTarget(triple);
        MutableCallSite.syncAll(new MutableCallSite[]{linkedSite});
        System.out.println("indy retargeted: " + call.invoke(null, 5));
        System.out.println("indy BSM after retarget: " + indyCalls);
    }
}
```

**Technical notes on the generator:**

- `Cp.add(17,...)` creates a tag 17 entry; `Cp.add(18,...)` creates tag 18. Each entry's `NameAndType` carries a field descriptor / method descriptor accordingly.
- `Cp.mhStatic` writes `CONSTANT_MethodHandle` tag 15 with reference kind `REF_invokeStatic=6`.
- `BootstrapMethods` has two entries: index 0 points to the constant bootstrap, index 1 points to the call-site bootstrap. Both the String condy and the long condy **share bootstrap entry 0, yet are two distinct constant-pool entries**.
- `emitMethod` emits a valid `Code` attribute for three **branch-free** methods, so this generator does not need to emit `StackMapTable`.
- `MethodHandles.lookup().defineClass(generated)` has existed since Java 9, defining a class in the same runtime package as the lookup class. The example places **both classes in the same unnamed package** with public bootstrap methods so access checks pass.
- The file `GeneratedCondyIndy.class` is written only if a directory path is passed via `args[0]`. Do not reuse the same class name when another class with that name is already defined in the same loader within a single JVM run.

### 8.2. Compile and Run

In the directory containing `DynamicVsInvokeDynamicDemo.java`, using JDK 11+:

```bash
javac --release 11 -encoding UTF-8 DynamicVsInvokeDynamicDemo.java
java DynamicVsInvokeDynamicDemo
```

**Verified exact stdout** (10 lines):

```text
classfile major: 55
first condy: hello-condy
second condy: hello-condy
long condy: 42
condy BSM calls: 2
first indy: 10
second indy: 12
indy BSM calls: 1
indy retargeted: 15
indy BSM after retarget: 1
```

**Why did it produce this output?**

1. **`classfile major: 55`**: the generator wrote the Java 11 major version.
2. **`first condy`/`second condy`**: two calls to `getString()` load **the same resolved value** of a single `CONSTANT_Dynamic` entry. The bootstrap does not create a new value on the second `ldc_w`.
3. **`long condy: 42`**: another entry with descriptor `J` is loaded using `ldc2_w`. The bootstrap returns `Long.valueOf(42)`, which the JVM resolves to a primitive `long` value.
4. **`condy BSM calls: 2`**: in this verified sequential run, one bootstrap call ran for the `greeting` entry and one for the `answer` entry. Despite sharing BSM index 0, they **do not share a cache keyed by bootstrap**.
5. **`first indy: 10`**: on first execution the call site is linked via the bootstrap; the initial target is `twice(int)`, which takes 5 and returns 10.
6. **`second indy: 12`**: invoking that target again with 6 yields 12. **The bootstrap does not run again** in this sequential invocation.
7. **`indy BSM calls: 1`**: one call site linked successfully in the single-threaded example.
8. **`indy retargeted: 15`**: `MutableCallSite.setTarget` + `MutableCallSite.syncAll` switches the target to `thrice(int)`, so argument 5 gives 15.
9. **`indy BSM after retarget: 1`**: changing the target **does not require re-running the bootstrap**, even though the call site's behavior changed.

**Do not generalize "the BSM is always called once" to multithreaded programs:** the specification allows concurrent bootstrap execution during resolution races; the JVM installs only one selected result. Thus, the bootstrap counter in the example illustrates **tested sequential behavior**, not a global exactly-once contract.

### 8.3. Verifying Bytecode with `javap -v`

For `javap` to read the generated class, create an **empty test directory** and pass its path to `main`. For example, running with a pre-created `demo-output` directory:

```bash
mkdir demo-output
java DynamicVsInvokeDynamicDemo demo-output
javap -v -p -classpath demo-output GeneratedCondyIndy
```

On Windows, create the directory with PowerShell `New-Item -ItemType Directory -Path demo-output` if it does not yet exist. The commands above illustrate usage in the directory containing the two compiled classes; `javap` typically lives in the same JDK distribution as `java` and `javac`.

**Verified excerpt from `javap -v`:**

```text
#20 = Dynamic            #0:#19   // #0:greeting:Ljava/lang/String;
#24 = Dynamic            #0:#23   // #0:answer:J
#28 = InvokeDynamic      #1:#27   // #1:calculate:(I)I

0: ldc_w         #20              // Dynamic #0:greeting:Ljava/lang/String;
0: ldc2_w        #24              // Dynamic #0:answer:J
1: invokedynamic #28,  0         // InvokeDynamic #1:calculate:(I)I
```

Constant-pool index numbers depend on **the generator in use**, not fixed JVM IDs. **Inspecting the entry kind, descriptor, and opcode** is the real goal.

In the full output, there is a `BootstrapMethods:` section listing bootstrap 0 pointing to `DynamicVsInvokeDynamicDemo.constantBootstrap` and bootstrap 1 pointing to `DynamicVsInvokeDynamicDemo.callBootstrap`. This proves the classfile truly contains both condy and indy, rather than merely simulating them with ordinary Java calls.

**Environment note:** the class generator writes a file into the directory you specify; create a separate lab directory and do not overwrite production classes. If `args[0]` is omitted, the example only calls `defineClass` and runs in memory, creating no `GeneratedCondyIndy.class` file on disk.

## 9. Comparison with Ordinary Java Source and What `javac` Emits

### 9.1. `static final` Does Not Automatically Mean Condy

```java
static final String NAME = expensiveComputation();
```

In Java source, this value may be computed during **class initialization (`<clinit>`)** and stored in a **static field**, depending on syntax and compiler. This is **not automatically** a `CONSTANT_Dynamic` in the constant pool.

Differences:

| Case | Where Does the Data Live? | When Is It Processed? |
| --- | --- | --- |
| `static final String S = "abc";` with a compile-time constant expression | May have `ConstantValue`/string constant inlined by `javac` | Compile-time constant mechanics, not condy |
| `static final String S = helper();` | Static field, assigned in `<clinit>` | Class initialization runs field assignment |
| `CONSTANT_Dynamic` | **Constant pool entry**, resolved via bootstrap | When the symbolic reference is used/resolved |
| `CONSTANT_InvokeDynamic` | **Constant pool entry describing a call site** | When the `invokedynamic` instruction links |

Do not equate `final` with `CONSTANT_Dynamic`. A condy also **creates no field** unless bytecode explicitly includes logic to store the resolved value into a separate field.

### 9.2. Lambdas Typically Use `invokedynamic`

Ordinary Java code:

```java
import java.util.function.IntUnaryOperator;

public class LambdaExample {
    public static void main(String[] args) {
        IntUnaryOperator increment = n -> n + 1;
        System.out.println(increment.applyAsInt(4));
    }
}
```

With the standard Java 11 compiler, lambdas are backed by `invokedynamic` and a bootstrap involving **`LambdaMetafactory`**. This is an example of **linking behavior**, not a constant that precomputes `int 5`. `IntUnaryOperator.applyAsInt(4)` is still executed when called.

To inspect the bytecode with standard tools:

```bash
javac --release 11 LambdaExample.java
javap -v -c LambdaExample
```

Look for `InvokeDynamic` and `BootstrapMethods` in `javap`. Java source does not need to contain an `invokedynamic` keyword directly: **the compiler emits the corresponding bytecode**.

### 9.3. String Concatenation Can Also Use Indy

Starting in Java 9, `javac` commonly uses an `invokedynamic` + **`StringConcatFactory`** strategy for string concatenation expressions, rather than necessarily building a manual `StringBuilder` in bytecode. This is a linkage strategy for string evaluation; **it does not mean concatenation results are cached like a condy**.

Do not assume a single codegen strategy across all JDKs/compilers/flags. To determine whether a specific classfile uses condy or indy, **run `javap -v` on the actual file**.

## 10. Performance and Why Both Mechanisms Exist

### 10.1. Why Does Condy Exist?

Before `CONSTANT_Dynamic`, many complex constant constructs had to be initialized via code in `<clinit>` or helper fields. **Dynamic constants** give the JVM a direct representation: a constant-pool entry that can **be computed from a bootstrap** and reused wherever the constant needs to be loaded.

This is useful for:

- Compilers/code generators wanting to express literals that cannot be stored as ordinary static constant-pool entries.
- Creating constants that depend on `Lookup` context, name, type, and static arguments.
- Producing metadata/handle/value constants used as bootstrap arguments.
- Reusing the resolved value, avoiding recomputing the same bootstrap operation on each `ldc`.

**Do not promise it is always faster than a static field**: first-time bootstrap cost, class loading, caching, JIT, escape analysis, and access patterns all have an effect. Use reliable profiling/benchmarking if performance is the goal.

### 10.2. Why Does Indy Exist?

`invokedynamic` provides a flexible call site for:

- **Lambda expressions** in Java.
- **Dynamic languages** or dispatch that may depend on runtime types.
- **String concatenation** under compiler/JDK strategies.
- Mechanisms operating via `MethodHandle` and `CallSite`.

The JVM can optimize a call site after it is linked; with `MutableCallSite` or `VolatileCallSite`, the target can even change within the corresponding contract and visibility rules.

**Do not claim `invokedynamic` is always slow just because it says "dynamic"**: once linked, the JIT can optimize, inline, or make appropriate assumptions. Nor should all indy usages be considered a dynamic-language feature: lambdas and string concatenation in modern Java use it.

### 10.3. A `CallSite` Is Not a Function Result Cache

If the target of `invokedynamic` is:

```java
static int twice(int x) { return x * 2; }
```

Calling the call site with `5` returns `10`, and with `6` returns `12`. If the target switches to `thrice`, the same call site with `5` returns `15`. Thus **the `CallSite` is linked/cached**, **not the return value of each invocation**. This is the most fundamental difference from a resolved constant.

## 11. Common Mistakes and How to Spot Them

| Misconception / Issue | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| "Condy and indy both produce constants in a similar way" | Indy produces a `CallSite` for dispatch, not a constant value replacing call results | Distinguish *value resolution* from *call-site linkage* |
| "Both tags have the same number since both use bootstraps" | `CONSTANT_Dynamic=17`, `CONSTANT_InvokeDynamic=18` | Read `javap -v` |
| "Condy uses descriptor `(I)I`" | Condy `NameAndType` must have a **field descriptor** | Use `I`, `J`, `Ljava/lang/String;`, ... |
| "Indy uses descriptor `Ljava/lang/String;`" | Indy needs a **method descriptor** | Use `()Ljava/lang/String;` or `(I)I` |
| "Condy has its own opcode" | It is a constant-pool entry | Load with `ldc`/`ldc_w`/`ldc2_w` |
| "Indy is loaded via `ldc`" | `invokedynamic` is an invocation instruction | Use opcode `invokedynamic` |
| "A condy bootstrap must return `CallSite`" | Condy needs a value compatible with its declared type | Return `String`/`Long`/appropriate object |
| "An indy bootstrap can return `String`" | The JVM requires a `CallSite` | Return `ConstantCallSite`/`MutableCallSite`, ... |
| "An indy BSM runs on every method call" | The BSM is for linking, not used as the per-call target | Track target invocations separately |
| "A condy BSM is always called once across all threads" | Resolution races can produce multiple bootstrap invocations | Have no side effects depending on exactly-once |
| "Two condys sharing a BSM share the same resolved value" | Caching is tied to symbolic reference, not BSM name | Observe the two CP entries in the demo |
| "Changing a `MutableCallSite` target forces the JVM to re-run the bootstrap" | The CallSite is already linked; its target can change | Use `setTarget` + `syncAll`, no re-bootstrap |
| "`static final` means condy" | Can be a field and `<clinit>` | Inspect the actual classfile with `javap -v` |
| "`invokedynamic` is a new feature added in Java 11" | Exists since Java 7; condy is new in Java 11 | Distinguish versions 51 and 55 |
| "`javac` has `CONSTANT_Dynamic` syntax in Java source" | No direct declaration syntax exists | Requires a bytecode tool/generator |
| "The constant pool cannot contain anything needing resolution" | Symbolic references legitimately require resolution | Distinguish literals, symbolic refs, and `BootstrapMethods` |
| "BSM errors always have the exact same type and message" | `BootstrapMethodError` and `LinkageError` have specific rules | Inspect cause and JVMS; do not hardcode messages |
| "Learning condy requires internal JVM APIs" | Not necessary | Build a standard version 55 classfile as in the demo, or use a bytecode generation library |

## 12. Linkage Errors, Bootstrap Side Effects, and Safety

### 12.1. When a Bootstrap Returns an Invalid Result

Common mistakes in tool-generated classfiles:

- A condy bootstrap returns `String` when the dynamic constant descriptor is `J` (long).
- An indy bootstrap returns `null` or a non-`CallSite` object.
- A `CallSite` has a target whose `MethodType` does not match descriptor `(I)I`.
- The bootstrap method handle is inaccessible or static arguments are invalid.
- The classfile uses tag 17 with a major version below 55.
- A bootstrap mixes up `Class<?>` and `MethodType` in the third parameter.
- Another bootstrap raises an error during resolution, leading to `BootstrapMethodError`/`LinkageError`.

A classfile can **compile/emit bytes successfully** and still be **rejected by the JVM at load or resolution time** for violating format or linkage rules. Any bytecode generator needs real execution tests, not just `javap`.

### 12.2. Avoiding Side Effects in Bootstraps

A bootstrap can run while the JVM is performing resolution, and multithreaded races may occur. Therefore:

- Prefer **deterministic** bootstraps that do not depend on volatile state or blocking I/O.
- Do not place logic like sending payments, writing to databases, or allocating non-idempotent resources under the belief it is "guaranteed to run once".
- If using an external cache, use proper synchronization / thread-safe primitives.
- Watch out for recursion when condy/indy entries use one another as static bootstrap arguments, as this can create a **resolution cycle** and bootstrap failure.
- Do not log sensitive data from a bootstrap. It can run in a class-loading/linking context and affect startup or first-invocation behavior.

### 12.3. Linkage and Security

`MethodHandles.Lookup` carries access rights in the caller's context; bootstraps must obey visibility/access rules and not attempt to bypass encapsulation with internal APIs or indiscriminate `setAccessible(true)`. `defineClass` in the example is only allowed to define a class in **the same package as the lookup class** and within the appropriate class loader—it does not permit arbitrarily defining classes in any package.

In real applications, bytecode coming from untrusted sources must be treated as **executable code** once loaded/verified. Never run an unverified classfile merely because the constant pool looks like data.

## 13. Review Questions

**Question 1.** What tag does `CONSTANT_Dynamic` have, and since which Java version?  
**Answer:** **17**, since **Java 11**, classfile major **55**.

**Question 2.** What tag does `CONSTANT_InvokeDynamic` have, and which instruction uses it?  
**Answer:** **18**, paired with **`invokedynamic`**; introduced in Java 7.

**Question 3.** Is a condy descriptor a field descriptor or a method descriptor?  
**Answer:** **Field descriptor**, e.g., `Ljava/lang/String;` and `J`.

**Question 4.** Is an indy descriptor a field descriptor or a method descriptor?  
**Answer:** **Method descriptor**, e.g., `(I)I`.

**Question 5.** Why does the String condy use `ldc_w` while the long condy uses `ldc2_w` in the demo?  
**Answer:** Because `String` is a reference/category 1 type whereas `long` is category 2, requiring `ldc2_w`.

**Question 6.** Does a condy bootstrap receive `Class<?>` or `MethodType` as its third parameter?  
**Answer:** **`Class<?>`** for the constant value type. An indy bootstrap receives **`MethodType`** for the call site.

**Question 7.** Why do two calls to `getString()` not increment `condyCalls` twice?  
**Answer:** They reference the same already-resolved condy constant-pool entry; the value is reused.

**Question 8.** Why is `condyCalls` equal to 2 after `getLong()`?  
**Answer:** `getLong()` uses a **second condy entry**. Same bootstrap function, but a separate symbolic reference.

**Question 9.** Why do two calls `call(5)`/`call(6)` not make `indyCalls` become 2?  
**Answer:** The BSM is used to **link the call site**, not invoked on each target dispatch.

**Question 10.** Why does `call(5)` switch from 10 to 15 while `indyCalls` remains 1?  
**Answer:** An already-linked `MutableCallSite` can be retargeted via `setTarget` + `syncAll`; no re-bootstrap occurs.

**Question 11.** Is Java source `static final S = makeS()` automatically a condy?  
**Answer:** No. It may be initialized in `<clinit>`/a field. Verify with `javap`.

**Question 12.** Can a bootstrap run multiple times when multiple threads race on resolution?  
**Answer:** Yes. The JVM must select one result to install, but it does not guarantee all racing bootstrap invocations are prevented before running.

## 14. Checklist When Analyzing a Real Classfile

- [ ] Does `javap -v` show **`Dynamic` (tag 17)** or **`InvokeDynamic` (tag 18)**?
- [ ] Is the `NameAndType` of `Dynamic` a **field descriptor**, and that of `InvokeDynamic` a **method descriptor**?
- [ ] Does the bytecode use **`ldc`/`ldc_w`/`ldc2_w`** or **`invokedynamic`**?
- [ ] Which method handle does `BootstrapMethods` point to, and what static args are present?
- [ ] Does the condy bootstrap accept `Lookup,String,Class` and return a value of the right type?
- [ ] Does the indy bootstrap accept `Lookup,String,MethodType` and return a `CallSite` with a properly typed target?
- [ ] Is there any **exactly-once** bootstrap assumption under multithreading? If so, fix the logic.
- [ ] Is a target's return value being confused with constant caching?
- [ ] If generating condy, is the classfile major version **>=55**?
- [ ] Have you actually **loaded and run** the bytecode rather than only seeing `javap` parse it?
- [ ] Are current JVM/JDK APIs being used without relying on internal `sun.*` classes?
- [ ] Does the test suite cover first use, subsequent use, and—if needed—retargeting the `CallSite`?

## 15. Summary and Official References

**Summary:**

- **Dynamic constant:** `CONSTANT_Dynamic` (tag **17**), since **Java 11**, uses a **field descriptor**, its bootstrap produces a **value** compatible with `Class<?>`, and the JVM loads it via **`ldc`/`ldc_w`/`ldc2_w`** and reuses the resolved value.
- **Invokedynamic:** `CONSTANT_InvokeDynamic` (tag **18**) + opcode **`invokedynamic`**, since Java 7, uses a **method descriptor**, and its bootstrap produces a **`CallSite`** with a `MethodHandle` target. Each instruction execution **calls the target**, not the bootstrap; with `MutableCallSite`, the target can change.
- Both use the **`BootstrapMethods` attribute** and method handles; **sharing a bootstrap spec does not mean sharing a resolved value**.
- **Bootstraps are not guaranteed to run exactly once under contention**; side effects must be controlled.
- Java source **has no direct syntax** for condy; a compiler/bytecode generator is needed. Lambdas and string concatenation can use `invokedynamic`.
- The real Java 11 test program verified classfile major 55, `Dynamic` #20/#24, `InvokeDynamic` #28, `ldc_w`/`ldc2_w`/`invokedynamic`, and call-site retargeting results.

**Official references still applicable:**

1. [Java SE 11 JVMS `4.4.10 — CONSTANT_Dynamic and CONSTANT_InvokeDynamic](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.4.10).
2. [Java SE 11 JVMS `5.4.3.6 — Resolution of Dynamic Constants and Call Sites](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3.6).
3. [Java SE 11 JVMS `6.5 — ldc, ldc_w, ldc2_w, invokedynamic](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-6.html).
4. [JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309).
5. [Oracle Java 11 — java.lang.invoke package](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/package-summary.html).
6. [Oracle Java 11 — CallSite](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/CallSite.html).
7. [Oracle Java 11 — MutableCallSite](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MutableCallSite.html).
8. [Oracle Java 26 JVMS `4 — Classfile structures](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html).
