# `CONSTANT_Dynamic` and the Need for Constant Materialization in Java 11+

## 1. The Problem: Constants Cannot Always Be Written Directly as Bytes

Starting with **Java 11**, the JVM supports **dynamic class-file constants**, often shortened to **`condy`**, per **JEP 309**. The core mechanism is the **`CONSTANT_Dynamic` (tag 17)** entry in the class file's constant pool. This entry describes **how to compute a value** when the JVM needs to use the constant, rather than having to embed all bytes/Java objects into the class file up front.

Here, "**constant materialization**" means **converting a symbolic constant description in the class file into a concrete runtime value**: it can be an integer, a `String`, a reference object, a `Class`, a `MethodHandle`, a `VarHandle`, or a value of another appropriate type. The JVM accomplishes this using a **bootstrap method**, verifies the result type, and **records the resolution result** for the corresponding entry.

Example use cases:

- A compiler needs to embed a **constant object according to language semantics**, whereas the traditional class-file constant pool can only directly represent a limited set of types.
- A JVM-hosted language runtime needs to create a value that is **computed only once when needed**, then reused in subsequent load instructions.
- A library/compiler wants to link symbolically to a `VarHandle`, an enum constant, a class mirror, or an auxiliary object constructed from **parameters available in the class file**.
- A bytecode generation system wants to describe value computation at the constant-pool level **instead of generating Java instruction sequences in `<clinit>` for every case**.

**There is no `condy` Java keyword** in ordinary application source code. This is a **class-file/JVM-level** capability, most useful for compilers, bytecode tools, JVM language runtimes, and bytecode analysts. You can **use Java 11 normally without manually creating `CONSTANT_Dynamic`**.

This feature is **not obsolete**: modern JVMs still support it, and newer class-file APIs also provide ways to model dynamic constants. This lesson focuses on Java 11 rules that remain valid today, without relying on unsupported internal APIs.

## 2. Distinguishing Three Kinds of "Constants" Often Conflated

| Mechanism | Example | When/Where the Value Is Created | Key Characteristics |
| --- | --- | --- | --- |
| Java **compile-time constant** | `static final int LIMIT = 100;`, `static final String LABEL = "ok";` | Constant expression value known at compile time; representable by traditional constant entries/attributes | Can be **inlined** by the compiler at use sites; no dynamic bootstrap needed. |
| **`static final` but not a constant variable** | `static final Object TOKEN = new Object();` | Initialization expression typically runs in the `<clinit>` of the declaring class when the class is initialized | Value is held in a **field**; object creation occurs at class initialization, not synonymous with condy. |
| **`CONSTANT_Dynamic` in the class file** | Constant-pool entry describing `bootstrap + name + field descriptor` | The JVM performs **resolution** via the bootstrap when the value needs to be loaded/resolved | The resolution result is reused for the **same symbolic constant-pool entry**. |

Do not infer that every `final` variable or every object created only once is a `CONSTANT_Dynamic`. Conversely, a value can be materialized via condy **without any `static final` field**.

Illustrative example—**does not generate condy from this syntax alone**:

```java
public class OrdinaryConstants {
    static final int ANSWER = 42;              // Compile-time constant.
    static final Object TOKEN = new Object();  // <clinit>, not condy.

    public static void main(String[] args) {
        System.out.println(ANSWER);
        System.out.println(TOKEN != null);
    }
}
```

This is a standalone Java program, but its purpose is only **conceptual comparison**. Run:

```bash
javac --release 11 OrdinaryConstants.java
java OrdinaryConstants
```

**Stdout:**

```text
42
true
```

To observe an **actual `CONSTANT_Dynamic`**, you need a class file with a tag 17 entry. The complete program in Section 6 creates that class file using standard Java APIs and tests it at runtime.

## 3. Why "Materialization" Is Needed Instead of Pre-Writing Values

A `.class` file is a **static description**: it contains bytecode, metadata, constant-pool entries, and attributes. It cannot directly embed an arbitrary object on the Java heap—such as a `VarHandle` bound to a field of a class—into a few bytes that the JVM understands as a "ready-made object".

First, it is necessary to **describe how to construct/look up the value**. JEP 309 allows a constant-pool entry to carry a **bootstrap method handle**, a **name**, a **field descriptor**, and optionally additional **static bootstrap arguments**. The JVM uses that information as a "recipe" to produce the value:

```text
CONSTANT_Dynamic in .class
   |  +-- name ("MESSAGE")
   |  +-- descriptor ("Ljava/lang/String;")
   |  +-- bootstrap method reference
   |  +-- static arguments (if any)
   v
JVM resolution:
   resolve method handle and arguments
   invoke bootstrap method
   check/convert result against field descriptor
   store resolved result for the entry
   |
   v
ldc / ldc_w / ldc2_w receives the runtime value
   |
   +-- reuse the resolved result when loading the same entry later
```

**This is a constant in terms of its linkage mechanism**, not a guarantee that the object is immutable in content. If the bootstrap returns a mutable `ArrayList`, subsequent loads can receive **the same object with mutated state**. When designing a bootstrap, prefer **immutable or effectively immutable values**, deterministic computation, and avoid side effects.

Another point: the condy description in the **constant pool** can exist before the value is materialized. Creating or loading a class **does not mean** all dynamic constants are created immediately. Resolution timing depends on usage demand and linking rules; the example in Section 6 shows that `bootstrap` has not run after defining the class, but runs when `ldc` is actually executed.

## 4. Structure of `CONSTANT_Dynamic_info` in the Class File

According to **JVMS `4.4.10**, the format is:

```text
CONSTANT_Dynamic_info {
    u1 tag;                          // 17
    u2 bootstrap_method_attr_index;  // 0-based index into BootstrapMethods
    u2 name_and_type_index;          // Points to CONSTANT_NameAndType_info
}
```

| Component | Meaning and Constraints |
| --- | --- |
| `tag = 17` | Distinguishes it from `CONSTANT_InvokeDynamic`, which uses tag `18`. |
| `bootstrap_method_attr_index` | Points to **an element** of the `bootstrap_methods` array in the `BootstrapMethods` class attribute; the index here is **0-based**, not a constant-pool index. |
| `name_and_type_index` | Points to a `CONSTANT_NameAndType_info` in the constant pool; contains the **constant name** and **field descriptor**. |
| `BootstrapMethods` | Each element contains `bootstrap_method_ref` pointing to a `CONSTANT_MethodHandle`, plus a list of `bootstrap_arguments` (which may be empty). |
| `field descriptor` | Describes the type of the **constant value**, such as `I`, `J`, `Ljava/lang/String;`, `Ljava/lang/Object;`. This is **not a method descriptor**. |

**Symbolic example**:

```text
#19 = Dynamic #0:#18  // bootstrap #0, name-and-type #18
#18 = NameAndType #16:#17
#16 = Utf8 "MESSAGE"
#17 = Utf8 "Ljava/lang/String;"
BootstrapMethods:
  0: REF_invokeStatic CondyMaterializationDemo.bootstrap(...)
```

`#19` is a 1-based **constant-pool index**, whereas `#0` in the dynamic notation is a 0-based **bootstrap methods table index**. The two indexing systems are different. The text above is a classfile reading diagram, not Java code.

For the JVM to recognize `CONSTANT_Dynamic`, **the class file major version must be at least 55**, corresponding to **Java 11**. Java 8 (major 52) cannot read class files containing this format; you cannot "enable condy" merely by running an older compiler or changing the source level.

### `ldc`, `ldc_w`, and `ldc2_w`

A `CONSTANT_Dynamic` is a **loadable constant**. The JVM can push the value onto the operand stack via:

- `ldc`: loads an entry using a constant-pool index that fits in a one-byte operand, for an appropriate value category.
- `ldc_w`: similar, but the constant-pool index uses two bytes.
- `ldc2_w`: used when the dynamic constant has type `long` (`J`) or `double` (`D`).

Do not pass `long`/`double` to a regular `ldc` and expect the verifier to adjust it automatically. Likewise, do not confuse `ldc #19` with `invokedynamic`: `ldc` needs **a value**, whereas `invokedynamic` needs **a call site** (typically a `CallSite` produced by the bootstrap).

## 5. Bootstrap Method: Signature, Parameters, and Result Type

For a dynamic constant, the parameter list supplied by the JVM to the bootstrap begins with:

```java
public static String bootstrap(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type) {
    return "value-for:" + name;
}
```

This is a **method snippet for illustration** that needs `import java.lang.invoke.MethodHandles` and placement inside a concrete class. The runnable program in Section 6 uses this signature.

The three "standard" parameters:

1. **`lookup`**: the `MethodHandles.Lookup` context of the class **containing `CONSTANT_Dynamic`**, used to enforce access rules.
2. **`name`**: the unqualified name from the `NameAndType` entry, e.g., `MESSAGE`.
3. **`type`**: the `Class<?>` describing the **field descriptor** of the result, e.g., `String.class` or `int.class`.

The bootstrap can accept **additional static arguments** declared in `BootstrapMethods`. The JVM resolves those arguments and passes them after the first three parameters. Arguments can be other loadable constants, including another `CONSTANT_Dynamic`; this enables **composition of constant descriptions**.

**The signature is invoked by the JVM via a method handle**, rather than a mechanism requiring "the method name to be `bootstrap`". The only requirement is that the bootstrap handle/parameters/result conform to the JVM contract. The name can differ and the bootstrap does not have to reside in the class containing the dynamic constant, though it must be accessible under the relevant lookup/linking/visibility rules.

The result is converted according to `type`. For example:

- With descriptor `Ljava/lang/String;`, the final value must be compatible with `String`; an `Integer` cannot become a `String`.
- With a primitive descriptor such as `I`, the JVM requires a value that can be converted/unboxed according to method-handle invocation rules; `null` is invalid.
- With a reference type, **`null` can be a valid dynamic constant**. The JDK provides the standard bootstrap `ConstantBootstraps.nullConstant` for this case.

If the bootstrap throws an exception that is not an `Error`, the JVM typically reports **`BootstrapMethodError`** wrapping the cause. If the bootstrap returns the wrong type (or `null` for a primitive), resolution also fails per the JVMS. Section 9 explains error handling and caching in detail.

## 6. Complete Java 11 Program: Creating a Real `CONSTANT_Dynamic` and Observing Materialization

**This demo is runnable and requires no external libraries or JDK internal APIs.** Because ordinary Java source provides no syntax to declare `CONSTANT_Dynamic` directly, the program uses `DataOutputStream` to generate **an in-memory version 55 class file** containing a `GeneratedCondy.value()` method with bytecode:

```text
0: ldc #19  // CONSTANT_Dynamic MESSAGE : java.lang.String
2: areturn
```

`GeneratedCondy` has no constructor because only the static method `value` is called. `bootstrap` resides in class `CondyMaterializationDemo`, creates a `String`, and increments a counter. The program loads the generated class via a custom `ClassLoader` and invokes `value()` **twice in succession**.

Save as **`CondyMaterializationDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Method;
import java.util.concurrent.atomic.AtomicInteger;

public class CondyMaterializationDemo {
    private static final AtomicInteger BOOTSTRAP_CALLS = new AtomicInteger();

    public static String bootstrap(
            MethodHandles.Lookup lookup, String name, Class<?> type) {
        BOOTSTRAP_CALLS.incrementAndGet();
        if (type != String.class) {
            throw new IllegalArgumentException("Expected String");
        }
        return new String("value-for:" + name);
    }

    public static void main(String[] args) throws Exception {
        byte[] classBytes = generatedClassBytes();
        Class<?> generated = new BytecodeLoader().define(classBytes);
        Method value = generated.getMethod("value");

        System.out.println("classfileVersion=" +
                (((classBytes[6] & 0xff) << 8) | (classBytes[7] & 0xff)));
        System.out.println("beforeFirstLdc=" + BOOTSTRAP_CALLS.get());

        String first = (String) value.invoke(null);
        System.out.println("firstValue=" + first);
        System.out.println("afterFirstLdc=" + BOOTSTRAP_CALLS.get());

        String second = (String) value.invoke(null);
        System.out.println("secondValue=" + second);
        System.out.println("sameObject=" + (first == second));
        System.out.println("afterSecondLdc=" + BOOTSTRAP_CALLS.get());
    }

    private static byte[] generatedClassBytes() throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeInt(0xCAFEBABE);
        out.writeShort(0); out.writeShort(55);
        out.writeShort(20);  // 19 constant-pool entries, indexed 1..19

        utf(out, "GeneratedCondy");                        // #1
        tag2(out, 7, 1);                                    // #2 Class
        utf(out, "java/lang/Object");                       // #3
        tag2(out, 7, 3);                                    // #4 Class
        utf(out, "value");                                  // #5
        utf(out, "()Ljava/lang/String;");                   // #6
        utf(out, "Code");                                   // #7
        utf(out, "BootstrapMethods");                       // #8
        utf(out, "CondyMaterializationDemo");               // #9
        tag2(out, 7, 9);                                    // #10 Class
        utf(out, "bootstrap");                              // #11
        utf(out, "(Ljava/lang/invoke/MethodHandles$Lookup;" +
                "Ljava/lang/String;Ljava/lang/Class;)" +
                "Ljava/lang/String;");                     // #12
        tag22(out, 12, 11, 12);                             // #13 NameAndType
        tag22(out, 10, 10, 13);                             // #14 Methodref
        out.writeByte(15); out.writeByte(6); out.writeShort(14); // #15 MethodHandle REF_invokeStatic
        utf(out, "MESSAGE");                                // #16
        utf(out, "Ljava/lang/String;");                     // #17
        tag22(out, 12, 16, 17);                             // #18 NameAndType
        tag22(out, 17, 0, 18);                              // #19 Dynamic

        out.writeShort(0x0021); // ACC_PUBLIC | ACC_SUPER
        out.writeShort(2); out.writeShort(4); // this/super
        out.writeShort(0); // interfaces_count
        out.writeShort(0); // fields_count
        out.writeShort(1); // methods_count

        out.writeShort(0x0009); // value: public static
        out.writeShort(5); out.writeShort(6); // name/descriptor
        out.writeShort(1); // method attributes
        out.writeShort(7); // Code
        out.writeInt(15); // Code attribute length
        out.writeShort(1); out.writeShort(0); // max_stack, max_locals
        out.writeInt(3); // code_length
        out.writeByte(0x12); out.writeByte(19); // ldc #19
        out.writeByte(0xb0);                   // areturn
        out.writeShort(0); // exception table
        out.writeShort(0); // Code attributes

        out.writeShort(1); // class attributes
        out.writeShort(8); // BootstrapMethods
        out.writeInt(6); // attribute length
        out.writeShort(1); // num_bootstrap_methods
        out.writeShort(15); // bootstrap_method_ref
        out.writeShort(0); // num_bootstrap_arguments
        out.flush();
        return bytes.toByteArray();
    }

    private static void utf(DataOutputStream out, String s) throws Exception {
        out.writeByte(1);
        out.writeUTF(s);
    }

    private static void tag2(DataOutputStream out, int tag, int value)
            throws Exception {
        out.writeByte(tag);
        out.writeShort(value);
    }

    private static void tag22(
            DataOutputStream out, int tag, int first, int second)
            throws Exception {
        out.writeByte(tag);
        out.writeShort(first);
        out.writeShort(second);
    }

    private static final class BytecodeLoader extends ClassLoader {
        Class<?> define(byte[] bytes) {
            return defineClass(null, bytes, 0, bytes.length);
        }
    }
}
```

**Compile and run** with JDK 17+ (the APIs and classfile target are Java 11-compatible):

```bash
javac --release 11 CondyMaterializationDemo.java
java CondyMaterializationDemo
```

**Exact stdout:**

```text
classfileVersion=55
beforeFirstLdc=0
firstValue=value-for:MESSAGE
afterFirstLdc=1
secondValue=value-for:MESSAGE
sameObject=true
afterSecondLdc=1
```

The example above was **compiled with `javac --release 11` and run successfully on OpenJDK 24**, matching all seven lines of stdout. It sends no HTTP requests, makes no network connections, and writes no class file to disk: `GeneratedCondy` exists only in the memory of the running process.

### Exact Explanation of Why Materialization Occurs Only When Needed

1. `DataOutputStream` produces a big-endian binary class file conforming to the JVMS: magic `0xCAFEBABE`, minor `0`, major `55`.
2. `#19` is a `CONSTANT_Dynamic`: tag `17`, bootstrap index `0`, `NameAndType #18` having `MESSAGE:Ljava/lang/String;`.
3. `#15` is `CONSTANT_MethodHandle`, `reference_kind=6` corresponding to `REF_invokeStatic`; it points to `CondyMaterializationDemo.bootstrap(...)`.
4. The `BootstrapMethods` attribute has one entry, pointing to method handle `#15` with **no additional static arguments**.
5. The static method `GeneratedCondy.value()` contains only `ldc #19` then `areturn`. `ldc` requires the JVM to resolve `#19` if it is not yet resolved.
6. After `defineClass(...)` and `getMethod("value")`, `BOOTSTRAP_CALLS` is still 0 in this example. The first `value.invoke(null)` call causes the JVM to invoke the bootstrap to produce `"value-for:MESSAGE"`.
7. The second call to **the same method and the same entry `#19`** uses the already-resolved result; `BOOTSTRAP_CALLS` remains 1 and `first == second` is `true`, meaning the exact same object reference.
8. `new String(...)` inside the bootstrap intentionally creates a new object rather than merely returning a string literal. Thus the identity comparison `==` demonstrates reuse of the materialized object itself, not merely string interning.

**Test scope caveat:** the example runs sequentially on a single thread. It proves that the bootstrap **does not run again after an entry has successfully resolved**. In a situation where **multiple threads concurrently resolve for the first time**, the JVMS allows **the bootstrap to run multiple times competitively** and picks one shared result; do not generalize `BOOTSTRAP_CALLS==1` into an absolute guarantee across all multithreaded races.

### Is This a "Recommended" Way to Write Bytecode?

No. Writing constant-pool indices manually with `DataOutputStream` is solely for learning **the real format and JVM behavior**, allowing it to run even when only public Java 11 APIs are available. In real bytecode-generation projects, use the **official class-file API available in the appropriate JDK** (e.g., `java.lang.classfile` from JDK 24+) or a well-maintained bytecode tool. Do **not** depend long-term on `jdk.internal.*`/internal ASM APIs just because the current machine happens to run with `--add-exports`.

## 7. Resolution Timing, Caching, Errors, and Thread Contention

A condy entry is treated as a **symbolic reference** in the run-time constant pool. When loading is needed, the JVM performs resolution per **JVMS `5.4.3.6**.

### 7.1. When Resolution Succeeds

**The result is bound to the exact symbolic constant-pool entry**, not a JVM-wide cache keyed by string name. For the same entry:

- First use requiring the value: the JVM resolves via the bootstrap if the entry is unresolved.
- Subsequent uses: the resolution result already exists, so the bootstrap does not need to run again.
- If the result is an object reference, subsequent loads of the same entry refer to the same selected object; that object **can be mutable**, so code must not assume the data is automatically immutable.
- A different class, a different class loader, or a different dynamic entry with a similar "recipe" **does not automatically share the same instance**. The identity unit of the constant pool is tied to the class/runtime context, not merely the constant's name.

**Resolution may occur earlier than the point you measure in a given test**, depending on how the JVM loads/links/verifies, though resolution errors must be reported at the point where the reference is used according to the JVMS. The right mental model is **on-demand, per-entry-state resolution**, without requiring a bootstrap to run at a fixed timestamp or on a fixed thread.

### 7.2. The Bootstrap Method Can Be Invoked Concurrently

This is a critical detail to grasp:

> If two threads simultaneously attempt to resolve an unresolved entry, the JVM **may invoke the bootstrap on both threads**; the JVM selects **one** result to install for the threads, while the other results may be discarded.

Therefore:

- Do **not** put side effects in a bootstrap such as placing an order, billing, sending an email, or incrementing a business counter under the assumption that it is guaranteed "exactly once".
- If the bootstrap uses shared state, design it to be thread-safe, handling races and idempotency of the initialization step itself.
- Do not rely on thread ordering or the number of times the bootstrap is invoked during races. What the JVM guarantees is that **the selected resolution value is installed and used stably** for the entry once it succeeds.

### 7.3. When Resolution Fails

- If the bootstrap throws an `Error`, that error may be used as the failure result of resolution.
- If the bootstrap throws another exception, resolution may fail with `BootstrapMethodError` having the original exception as its cause.
- If the bootstrap returns a result that cannot be converted to the field descriptor type (for example, `String` when `int` is required, or `null` for a primitive), the JVM reports an error according to bootstrap resolution rules.
- If a constant A depends on A itself through the static bootstrap arguments list (directly or indirectly), the JVM must fail according to circular dependency rules, potentially with `StackOverflowError`. Do not create a cycle and expect the JVM to return a `null` placeholder.
- **Once a symbolic condy entry has failed to resolve**, subsequent uses **continue to fail**; the bootstrap is not re-run just to try again. Therefore, do not design a bootstrap around an external service that might become available "on the second try".

Avoid catching `BootstrapMethodError` and silently pretending a valid default constant exists. In a compiler/runtime, this is usually a linkage/recipe-definition error that needs clear diagnostics with class, dynamic name, expected type, bootstrap signature, and cause chain. Do not print or expose secret data in logs.

## 8. How Does `CONSTANT_Dynamic` Differ from `CONSTANT_InvokeDynamic`?

The two entries have similar-looking bytecode structures, but **do not share the same meaning**:

| Characteristic | `CONSTANT_Dynamic` | `CONSTANT_InvokeDynamic` |
| --- | --- | --- |
| Constant-pool tag | **17** | **18** |
| Introduced in | Java 11 / class file major 55 | Since Java 7 / class file major 51 |
| `NameAndType` part | **Field descriptor** (value type) | **Method descriptor** (call-site type) |
| Bootstrap objective | Produce a **constant value** compatible with the type | Produce a **`CallSite`** with a matching method type |
| Consuming instruction | `ldc`, `ldc_w`, `ldc2_w`, or as a static bootstrap argument | `invokedynamic` instruction |
| Linkage outcome | A resolved primitive or reference value | A call site for performing invocations |

For example, `StringConcatFactory` or dynamic call-site mechanisms belong to the `invokedynamic` topic and do not prove a class file contains `CONSTANT_Dynamic`. If you see both in the same class, you must inspect the **tag, descriptor, and instruction** to tell them apart.

A dynamic constant can also serve as a **static bootstrap argument of another condy or of an invokedynamic**, enabling materialization of configuration data/objects needed to link a call. This allows expressing composable "constant creation recipes", while still requiring care to avoid dependency cycles.

## 9. Standard JDK Bootstraps: `ConstantBootstraps`

Java 11 includes the `java.lang.invoke.ConstantBootstraps` class to support several kinds of dynamically computed values. Not every application needs to write its own custom bootstrap.

| Bootstrap in Java 11 | Value Created or Looked Up |
| --- | --- |
| `nullConstant(lookup, name, type)` | A `null` value for a **reference type**. |
| `primitiveClass(lookup, name, type)` | Primitive `Class` mirror by descriptor, e.g., `"I"` for `int.class`. |
| `enumConstant(lookup, name, type)` | The enum constant with the corresponding name. |
| `getStaticFinal(...)` | Value of a described static final field, with appropriate access checks. |
| `fieldVarHandle(...)` | `VarHandle` accessing an instance field. |
| `staticFieldVarHandle(...)` | `VarHandle` for a static field. |
| `arrayVarHandle(...)` | `VarHandle` for accessing array elements. |
| `invoke(...)` | Invokes a described method handle with appropriate arguments to return a value. |

**Do not misunderstand:** calling `ConstantBootstraps.nullConstant(...)` directly as a Java method **does not automatically create** a `CONSTANT_Dynamic` entry in the class file. To apply the constant-resolution mechanism, the class file must **reference the bootstrap via `CONSTANT_Dynamic` and `BootstrapMethods`**.

Example **illustrating a direct call** to understand the contract, not a condy-generating program:

```java
Object absent = ConstantBootstraps.nullConstant(
        MethodHandles.lookup(), "ANY", String.class);
Class<?> primitive = ConstantBootstraps.primitiveClass(
        MethodHandles.lookup(), "I", Class.class);
```

The snippet above requires importing `ConstantBootstraps` and `MethodHandles`. `absent == null` and `primitive == int.class`. The `ConstantBootstraps` methods provided by the JDK are designed for constant linkage, not as a Java-source API to "cache every method call".

**API version note:** Java 11 does not include all utilities from newer JDKs. If a project must compile on Java 11, check the Javadoc for the exact target version instead of copying a newer method available only on modern JDKs.

## 10. Modern Perspective: Nominal Descriptions and Safe Bytecode Generation

Alongside classfile tag 17 from Java 11, the JDK added **public APIs** to describe constants at a nominal level:

- **`java.lang.constant.DynamicConstantDesc`** (since Java 12): describes a **dynamic constant recipe** (`bootstrap + name + type + args`) as a Java object. This is a descriptor/model, **not yet** a materialized result in a `.class` file.
- **`java.lang.constant.ConstantDesc`** (Java 12+): interface for nominal descriptors that can be resolved in a lookup context. Calling `resolveConstantDesc(...)` reflectively has its own contract; **do not equate that with the JVM caching the result of a constant-pool entry**.
- **`java.lang.classfile.constantpool.ConstantDynamicEntry`** and the `java.lang.classfile` API (JDK 24+): models condy entries when reading, creating, or transforming class files using the official API.

**Environment recommendation:** if the product runs on Java 11, bytecode targeting Java 11 can still contain `CONSTANT_Dynamic`; use a compiler or bytecode library that supports the corresponding JDK/classfile target. If the tooling itself runs on JDK 24+, the Class-File API is the appropriate official choice. Distinguish **the JDK running the bytecode generator tool** from **the target JDK that will load the class file**.

For example, a bytecode generator running on JDK 24 can certainly emit a major 55 class file for Java 11 if it follows the format properly, but you **must not** put direct `java.lang.classfile` calls into source intended to compile with `javac --release 11`.

## 11. Common Mistakes and How to Fix Them

| Misconception / Error | Consequence | Correct Approach |
| --- | --- | --- |
| Thinking `CONSTANT_Dynamic` is a Java keyword | Searching for nonexistent source syntax | Understand it is **tag 17 in the class file**; use a compiler/bytecode generator. |
| Thinking `static final Object X = new Object()` creates condy automatically | Confusing class initialization with constant-pool resolution | Inspect `javap -v` or actual bytecode. |
| Thinking every dynamic constant runs its bootstrap immediately at class load | Materialization may not be needed yet | Observe resolution when the value is used; do not rely on timestamps. |
| Thinking the bootstrap is guaranteed to run **exactly once** even under thread contention | The JVM may invoke it concurrently multiple times | Design bootstraps to be thread-safe and avoid side effects. |
| Thinking bootstrap results are automatically immutable | A reference value can point to a mutable object | Prefer immutable objects and do not mutate shared objects. |
| Confusing tag **17** with tag **18** | Misreading descriptors/instructions | Condy produces a value; invokedynamic produces a call site. |
| Putting a **method descriptor** in condy `NameAndType` | Invalid classfile structure / verification failure | Use a **field descriptor**. |
| Confusing the `BootstrapMethods` index with a constant-pool index | Pointing to the wrong bootstrap | Distinguish 0-based bootstrap index from 1-based CP index. |
| Returning a wrong type or `null` for a primitive | Bootstrap resolution fails | Ensure compatibility with the field descriptor. |
| Thinking a bootstrap can rely on the network and retry after failing | Resolution failure may be cached | Keep bootstraps deterministic, free of side effects and transient services. |
| Creating a dependency cycle among dynamic constants | Can cause `StackOverflowError` | Do not create cycles in static bootstrap args. |
| Running a major 55 class file on Java 8 | Older JVM does not understand the new classfile/tag | Run on JDK 11+ with the proper version target. |
| Using `jdk.internal.org.objectweb.asm` in production to emit condy | Internal API is not a public contract | Use a maintained bytecode tool or the Class-File API on a suitable JDK. |
| Thinking `DynamicConstantDesc` (Java 12+) exists on Java 11 | Compilation error | Separate the Java 11 JVM API from the nominal descriptor API added in Java 12. |
| Thinking constants with the same name share a cache across class loaders | Caching is per entry / runtime context | Do not use constant names as system-wide cache keys. |

## 12. Self-Check Questions

**Question 1:** Starting from which Java version does the JVM understand `CONSTANT_Dynamic`? What are the constant-pool tag and minimum major class-file version?

**Answer:** Java **11**, tag **17**, classfile major **55**.

**Question 2:** Does `CONSTANT_Dynamic` return a value or a `CallSite`?

**Answer:** **A value** (primitive or reference) matching a **field descriptor**. `CallSite` belongs to `CONSTANT_InvokeDynamic` and the `invokedynamic` instruction.

**Question 3:** What are the three common leading parameters received by a dynamic constant bootstrap?

**Answer:** `MethodHandles.Lookup` (caller context), `String` (name), `Class<?>` (type per the field descriptor), optionally followed by additional static bootstrap arguments.

**Question 4:** Why is `beforeFirstLdc=0` while `afterFirstLdc=1` in the demo?

**Answer:** The class has only been defined, and the program has not yet loaded the dynamic constant. When `ldc #19` executes for the first time, the JVM resolves the entry and invokes the bootstrap.

**Question 5:** Why is `sameObject=true` in the demo? Are all Java strings the same instance?

**Answer:** No. The two `ldc` loads of **the same already-resolved condy entry** use the same object selected by the JVM. The bootstrap intentionally uses `new String(...)` to distinguish this from string interning.

**Question 6:** When two threads resolve concurrently for the first time, can the bootstrap be observed being called more than once?

**Answer:** **Yes.** The JVM may execute the bootstrap concurrently and select one result published to the threads; therefore, bootstraps should not have non-repeatable side effects.

**Question 7:** If the bootstrap throws an exception on the first attempt and resolution fails, does a subsequent `ldc` automatically re-run the bootstrap to "try its luck"?

**Answer:** **No.** Resolution failure of a symbolic reference is recorded; subsequent uses report the corresponding error rather than retrying the bootstrap.

**Question 8:** Must `static final` and condy appear together?

**Answer:** No. `static final` is a Java source field/modifier and class-initialization mechanism; `CONSTANT_Dynamic` is a class-file entry loaded by constant-loading bytecode.

**Question 9:** If using `DynamicConstantDesc` on JDK 24, does that descriptor object by itself prove the JVM has cached the value of a `CONSTANT_Dynamic`?

**Answer:** No. `DynamicConstantDesc` is a nominal description (since Java 12). Only when it is used to emit an actual classfile entry and the JVM resolves that entry under the condy contract does constant-pool resolution caching occur.

**Key takeaway:** **`CONSTANT_Dynamic` (tag 17, Java 11/classfile 55)** is a recipe to **materialize a value at resolution**: `bootstrap method handle + name + field descriptor + optional static arguments`. An `ldc` instruction can trigger resolution, the JVM checks the type, and it **reuses the result for the same entry**. Do not confuse it with `static final`, `<clinit>`, or `invokedynamic`. In bootstraps, avoid side effects, handle concurrency and errors carefully, and use bytecode tools/public APIs appropriate for the target JDK.

**Official references:** [OpenJDK — JEP 309: Dynamic Class-File Constants](https://openjdk.org/jeps/309); [JVMS Java SE 11 — `4.4.10, CONSTANT_Dynamic](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.4.10); [JVMS Java SE 11 — `5.4.3.6, resolution and bootstrap](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3.6); [Java SE 11 — ConstantBootstraps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/ConstantBootstraps.html); [Java SE 24 — ConstantDynamicEntry](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/ConstantDynamicEntry.html).
