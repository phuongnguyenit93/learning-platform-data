# Compiler and Bytecode Generation Library Applications — Java 11 Dynamic Constants

**Dynamic constants** (*dynamic class-file constants*, commonly called **condy**) are a JVM mechanism introduced in **Java 11 via JEP 309**. It adds the **`CONSTANT_Dynamic`, tag 17** entry to the constant pool of class-file version **55**. Rather than always writing the final value into the constant pool, a compiler or bytecode-generation library records **a description for the JVM to invoke a bootstrap method that produces the value when the constant is resolved**.

This feature is suited for **compiler backends, language runtimes, bytecode transformers, instrumentation, and dynamic class generation**. It neither introduces new Java source syntax like `dynamic const` nor converts every `final` variable into a dynamic constant.

**Core principle:** the constant is *computed dynamically at resolution*, yet the result is **cached per symbolic reference in the runtime constant pool**. It is not a getter re-running every time code reads the value. Bootstraps must have a clear contract, avoid business side effects, and be safe against concurrent resolution across threads.

This lesson uses only knowledge still applicable on modern JDKs. Sample code is compiled with `javac --release 11` and the **OW2 ASM 9.11.1** library released in October 2026. ASM is a public bytecode API, unlike the internal `jdk.internal.org.objectweb.asm` package that should not be depended upon.

## 1. Learning Objectives

After this lesson, you can:

1. Describe `CONSTANT_Dynamic` and why compilers/language runtimes need it.
2. Distinguish dynamic constants from literals, `static final`, `<clinit>`, and `invokedynamic`.
3. Understand `BootstrapMethods`, `CONSTANT_MethodHandle`, `CONSTANT_NameAndType`, names, and field descriptors.
4. State the exact bootstrap signature with `MethodHandles.Lookup`, `String`, `Class<?>`, plus static arguments.
5. Explain resolution timing, value caching, failure caching, and bootstrap concurrency.
6. Use Java 11 `ConstantBootstraps` or write custom bootstraps when needed.
7. Emit class files using ASM's `ClassWriter`, `Handle`, `ConstantDynamic`, and `visitLdcInsn`.
8. Use `javap -v` to verify class-file version 55, dynamic entries, and bootstraps.
9. Design IR/compiler emission, choose condy usage judiciously, and preserve it during bytecode transformation.
10. Recognize `BootstrapMethodError`, type mismatches, class loader issues, cycles, and untrusted bytecode input risks.

## 2. Why Does a Compiler Need a New Constant Kind?

Traditional constant pools store literals like `String`, numbers, symbolic class references, method handles, and method types. However, a compiler may wish to embed **a reference value created at runtime in the context of the class loader or linked class**, for example:

- An enum instance identified by name and enum type.
- A `VarHandle` pointing to a field/array with access checking.
- An immutable lookup table snapshotted per version of a generated class.
- An object representing metadata that can only be resolved once the runtime knows the type.
- A value creatable once on demand, instead of initializing eagerly in `<clinit>`.

Before condy, compilers typically emitted helper code, static fields, and dedicated initializers or recomputed inside methods. Java 11 allows expressing the value as a single entry in the constant pool and delegating linkage to the JVM:

```text
Compiler / bytecode generator
        |
        | ConstantDynamic(name, descriptor, bootstrap, arguments)
        v
CONSTANT_Dynamic in class file
        |
        | bytecode ldc / ldc_w / ldc2_w
        v
JVM resolves constant:
    1. Resolve bootstrap method handle and arguments
    2. Supply Lookup, name, Class type
    3. Invoke bootstrap
    4. Validate result type
    5. Record resolution
        |
        v
Subsequent uses: fetch the same resolved result
```

This is **late linking of a constant**, not "a constant that changes on every call".

## 3. Structure of `CONSTANT_Dynamic`

Per the Java Virtual Machine Specification (JVMS) `4.4.10:

```text
CONSTANT_Dynamic_info {
    u1 tag;                         // 17
    u2 bootstrap_method_attr_index;
    u2 name_and_type_index;
}
```

This is a **pseudo-structure of the class-file format**, not a Java program.

- `tag = 17` distinguishes a dynamic constant from literals and `invokedynamic`.
- `bootstrap_method_attr_index` points to an entry in the `BootstrapMethods` attribute.
- `name_and_type_index` points to `CONSTANT_NameAndType`, whose descriptor is a **field descriptor**, such as `Ljava/lang/String;` or `I`.
- `BootstrapMethods` stores a `CONSTANT_MethodHandle` reference and zero or more valid static arguments.
- Static args can be JVM-accepted constants, including other dynamic constants. **Self-referential cycles must not be created**.

Example entry used in this lesson:

```text
name: ENTRY
descriptor: Ljava/lang/String;
bootstrap: CondyAsmLab.bootstrap
static arguments: "item-", 7
```

In bytecode, the method simply needs an appropriate `ldc` to load the value. Even though the entry is named `ENTRY` in the file, Java source does not need an actual field named `ENTRY`.

### Tag, Version, and Load Instructions

| Component | Value | Explanation |
| --- | --- | --- |
| `CONSTANT_Dynamic` | **tag 17** | Dynamic constant |
| `CONSTANT_InvokeDynamic` | tag 18 | Dynamic call site |
| Java 11 class-file version | **55.0** | Requires a JVM supporting class version 55 |
| `ldc` / `ldc_w` | Loads constants of `int`, `float`, reference, ... | One- or two-byte pool index |
| `ldc2_w` | Loads `long` or `double` | Two-slot wide primitives |
| `BootstrapMethods` | Class attribute | Table of bootstrap specs |
| `CONSTANT_NameAndType` | Name + field descriptor | Identifies constant name and type |

**Do not use class version 52 (Java 8) with tag 17**; a Java 8 runtime cannot load class version 55 either. When targeting Java 11, pick ASM's `Opcodes.V11`.

## 4. How Does Condy Differ from `invokedynamic`?

Both mechanisms share the bootstrap idea yet carry different meanings:

| Comparison | `CONSTANT_Dynamic` | `invokedynamic` |
| --- | --- | --- |
| Linked entity | **A value** | **A call site** |
| Type in `NameAndType` | Field descriptor (`Ljava/lang/String;`, `J`) | Method descriptor (`(I)Ljava/lang/String;`) |
| Bootstrap type parameter | `Class<?>` | `MethodType` |
| Bootstrap return value | Value compatible with descriptor, can be `null` for references | Valid `CallSite`, must not be `null` |
| Consuming instruction | `ldc`/`ldc_w`/`ldc2_w` | `invokedynamic` |
| Application | Late-bound values | Invocation linkage (e.g., dynamic-language call sites) |

Do not confuse `ConstantBootstraps` with `LambdaMetafactory`: helpers for dynamic constants are not tools for creating `CallSite`s. For condy, a standard bootstrap's first three parameters are **`MethodHandles.Lookup`, `String`, `Class<?>`**; for `invokedynamic`, the third parameter is **`MethodType`**.

## 5. Resolution Lifecycle and Caching

Per JVMS `5.4.3.6, an unresolved symbolic reference for a dynamic constant is resolved when the JVM must use it, such as executing `ldc` or using it as a static argument for another bootstrap.

```text
Class defined
       |
       +-- Method containing ldc not yet run
       |       -> Condy may remain unresolved
       |
       +-- First time reaching ldc
               -> Resolve handle, descriptor, and static arguments
               -> Invoke bootstrap
               -> Validate type
               -> Store result or failure
               |
               +-- Subsequent times for same reference
                       -> Reuse stored result or failure
```

**Caching is per run-time constant-pool reference, not by string name.** Two classes in different loaders, or two distinct entries in the same class, do not automatically share a cache just for having the same name `"ENTRY"`.

### Is the Bootstrap Called Strictly Once?

**Not guaranteed in terms of side effects when concurrency is involved.** The JVM may allow multiple threads racing to resolve the same entry **to invoke the bootstrap concurrently**. One result is selected as the official resolution, while the other racing results are discarded.

This means:

- Bootstraps should be **deterministic** computations with as few side effects as possible.
- Never put payment processing, email sending, transaction ID issuance, or unsafe global state updates inside a bootstrap.
- If shared state exists, apply synchronization / thread safety.
- Sequential tests may show one call, yet **never assert `bootstrap counter == 1` as an invariant across concurrency tests**.

### What If the Bootstrap Fails?

If resolution fails because the bootstrap throws an ordinary exception, the JVM may report **`BootstrapMethodError`**. Resolution failures per symbolic reference are also remembered: subsequent uses of that reference do not simply re-run the bootstrap as a retry.

Therefore, **do not use condy for data that must be retried over a network** or continually changing feature flags. When config needs updates without reloading classes, use a state holder/service or an API with its own lifecycle.

### Can It Resolve to `null`?

Yes, for **reference types**. Java 11 includes `ConstantBootstraps.nullConstant`. For primitive descriptors `I` or `J`, `null` is not a valid result.

## 6. Bootstrap Method: Signature and Data Types

A simple bootstrap can be written as:

```java
public static String bootstrap(
        MethodHandles.Lookup lookup,
        String name,
        Class<?> type,
        String prefix,
        int number) {
    if (type != String.class) {
        throw new IllegalArgumentException("Unexpected type");
    }
    return prefix + number;
}
```

This is an **illustrative method placed inside a public class**, requiring `import java.lang.invoke.MethodHandles`; there is no `main`.

| Argument | Source | Meaning |
| --- | --- | --- |
| `lookup` | JVM | Lookup context of the class containing the constant, with access constraints |
| `name` | `CONSTANT_NameAndType` | Constant name, e.g., `ENTRY` |
| `type` | Field descriptor | `Class` representing the value type to produce |
| `prefix` | Bootstrap static arg | Compiler compile-time data |
| `number` | Bootstrap static arg | An integer supplied by the generator |

The bootstrap does not gain permission to read private members of every module. `Lookup` reflects the valid caller context; Java module access and method handle permissions are still enforced by the JVM.

The type descriptor must match the result. A bootstrap returning `Integer` for descriptor `Ljava/lang/String;` is not "auto-stringified" by the JVM. A type mismatch can lead to `BootstrapMethodError`.

**Static args are not arbitrary Java objects**: values are represented via valid constant-pool forms. You cannot place a live `Socket`, `Thread`, or arbitrary instance into `BootstrapMethods` as though the class file stored heap objects directly.

## 7. Practical Applications in Compilers

### 7.1. Compiler for a JVM Language

A compiler backend can represent in its IR:

```text
Expression
  |
  +-- LiteralConstant(value, type)
  |
  +-- DynamicConstant(name, fieldDescriptor,
  |                   bootstrapHandle, staticArguments)
  |
  +-- RuntimeExpression(instructions)
```

When compiling:

1. **Literals** such as `42` or `"hello"`: use ordinary constants.
2. **Late-bound yet stable per class loader**: consider condy.
3. **Results needing per-request computation**: use runtime methods/bytecode.
4. **Operations with side effects**: never put logic inside a bootstrap.

For instance, enum instances or `VarHandle`s can be linked from runtime class/type metadata. Still, not every enum or `VarHandle` usage necessarily needs condy: the compiler must weigh cost, target type, and optimization potential.

### 7.2. Reducing Helper Methods and Static Initializers

When a compiler wants to embed an immutable object into a class, it can avoid emitting a `static final` field plus `<clinit>` code to initialize it. Condy lets the value description stay in the constant pool and compute when needed.

Do not promise a specific performance gain figure: `static final`, JIT, and lazy linkage have different trade-offs. The main advantage is **a clean representation/linkage model aligned with constant-pool semantics**.

### 7.3. Values Scoped to Class-Loader Identity

A compiler/plugin runtime operating across multiple class loaders may want a constant using the exact `Class<?>` and privileges of the generated class. The bootstrap uses `lookup.lookupClass()` to identify the caller, instead of capturing a value precomputed inside the build tool's JVM.

However, sharing the same binary name does not mean sharing the same class identity across different class loaders. Do not create a global cache keyed solely by class name string when results must be isolated per loader.

### 7.4. Constant Folding in the Right Places

If an expression can genuinely be computed at compile time without runtime dependence, fold it into a regular literal. If resolution per JVM type/loader is required, condy can be cleaner than embedding build-time objects or repeating helpers.

### 7.5. Instrumentation and Generated Runtimes

Bytecode libraries using condy to hold an immutable reference/configuration for generated code can be simpler than fields and getters. Yet it must never be used to "freeze" rotating API keys/secrets or business state requiring reloads. The cached object **can still be mutable**; condy caches the reference rather than making the object immutable.

## 8. `ConstantBootstraps` in Java 11

Java 11 provides `java.lang.invoke.ConstantBootstraps` with built-in bootstraps:

| Method | Meaning |
| --- | --- |
| `nullConstant` | Produces a `null` reference constant |
| `primitiveClass` | Retrieves the `Class` of a primitive type |
| `enumConstant` | Resolves an enum instance by name and type |
| `getStaticFinal` | Retrieves a static final field respecting access rules |
| `invoke` | Invokes a method handle to produce a constant |
| `fieldVarHandle` | Resolves a `VarHandle` for an instance field |
| `staticFieldVarHandle` | Resolves a `VarHandle` for a static field |
| `arrayVarHandle` | Resolves a `VarHandle` for an array |

These helpers save writing custom bootstraps yet **do not relax access checks**. `enumConstant` can fail if the enum name does not exist; `getStaticFinal` can fail if the field is missing, non-final, or inaccessible.

**Do not use newer-version APIs in source targeting Java 11.** Classes in `java.lang.constant` such as `DynamicConstantDesc` and `ConstantDescs` arrived in **Java 12 (JEP 334)** and do not exist in Java 11. In this lesson, **ASM's `org.objectweb.asm.ConstantDynamic`** is an external library class, not `java.lang.constant.DynamicConstantDesc`.

## 9. Choosing a Bytecode Generation Tool

Writing constant-pool structures, `BootstrapMethods`, `Code` attributes, stack frames, and offsets directly as byte arrays is error-prone. Use a maintained library or API:

| Tool | Strengths | Limitations |
| --- | --- | --- |
| **OW2 ASM** | Low-level bytecode visitor and generator, directly supports `ConstantDynamic` | Requires understanding descriptors, frames, and verifier |
| **Byte Buddy** | Higher-level class generation/instrumentation | Verify feature and version compatibility for target |
| **Standard Class-File API** (`java.lang.classfile`) | Standard JDK API since Java 24 (JEP 484) | **Not present in Java 11** |
| Writing class-file bytes manually | Useful for studying the JVMS | Not recommended for production |
| `jdk.internal.org.objectweb.asm` | **Should not be used** | Unstable internal API, encapsulated |

As of **November 7, 2026**, **OW2 ASM 9.11.1** has been released. With Maven:

```xml
<dependency>
    <groupId>org.ow2.asm</groupId>
    <artifactId>asm</artifactId>
    <version>9.11.1</version>
</dependency>
```

This is a **dependency snippet** placed inside `<dependencies>` in `pom.xml`, not a complete Maven project. Only the core `asm` artifact is needed for the example below. In production, manage dependencies via Maven/Gradle, pin versions, and track security updates rather than downloading unmanaged JARs manually.

## 10. Complete Example: Generating `CONSTANT_Dynamic` with ASM

We will build a program **`CondyAsmLab.java`**, using ASM to emit class `CondyTarget` with static methods:

- `first` and `again` share condy `ENTRY`.
- `other` uses a separate condy `OTHER`.
- `broken` and `brokenAgain` share condy `BROKEN` whose bootstrap intentionally throws an error.
- `empty` uses `ConstantBootstraps.nullConstant`.

After writing the class file, the program loads it with a custom `ClassLoader`, invokes the methods via reflection, and prints the bootstrap call count. All logic runs with the Java 11 API + OW2 ASM 9.11.1.

Create file **`CondyAsmLab.java`**:

```java
import java.lang.invoke.MethodHandles;
import java.lang.reflect.InvocationTargetException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicInteger;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.ConstantDynamic;
import org.objectweb.asm.Handle;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

public final class CondyAsmLab {
    private static final AtomicInteger BOOTSTRAP_CALLS =
            new AtomicInteger();

    public static String bootstrap(
            MethodHandles.Lookup caller,
            String name, Class<?> type, String prefix, int number) {
        BOOTSTRAP_CALLS.incrementAndGet();
        if (type != String.class) {
            throw new IllegalArgumentException("unexpected type");
        }
        if ("BROKEN".equals(name)) {
            throw new IllegalArgumentException("invalid bootstrap argument");
        }
        return prefix + number + "@" + caller.lookupClass().getSimpleName();
    }

    private static void emitMethod(
            ClassWriter writer, String methodName, ConstantDynamic value) {
        MethodVisitor mv = writer.visitMethod(
                Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC,
                methodName, "()Ljava/lang/String;", null, null);
        mv.visitCode();
        mv.visitLdcInsn(value);
        mv.visitInsn(Opcodes.ARETURN);
        mv.visitMaxs(1, 0);
        mv.visitEnd();
    }

    private static byte[] generate() {
        ClassWriter writer = new ClassWriter(0);
        writer.visit(Opcodes.V11, Opcodes.ACC_PUBLIC | Opcodes.ACC_SUPER,
                "CondyTarget", null, "java/lang/Object", null);

        Handle bootstrap = new Handle(
                Opcodes.H_INVOKESTATIC, "CondyAsmLab", "bootstrap",
                "(Ljava/lang/invoke/MethodHandles$Lookup;"
                + "Ljava/lang/String;Ljava/lang/Class;"
                + "Ljava/lang/String;I)Ljava/lang/String;", false);

        ConstantDynamic primary = new ConstantDynamic(
                "ENTRY", "Ljava/lang/String;", bootstrap,
                "item-", Integer.valueOf(7));
        ConstantDynamic another = new ConstantDynamic(
                "OTHER", "Ljava/lang/String;", bootstrap,
                "other-", Integer.valueOf(9));
        ConstantDynamic broken = new ConstantDynamic(
                "BROKEN", "Ljava/lang/String;", bootstrap,
                "bad-", Integer.valueOf(0));

        Handle nullBootstrap = new Handle(
                Opcodes.H_INVOKESTATIC,
                "java/lang/invoke/ConstantBootstraps", "nullConstant",
                "(Ljava/lang/invoke/MethodHandles$Lookup;"
                + "Ljava/lang/String;Ljava/lang/Class;)Ljava/lang/Object;",
                false);
        ConstantDynamic nullValue = new ConstantDynamic(
                "EMPTY", "Ljava/lang/String;", nullBootstrap);

        emitMethod(writer, "first", primary);
        emitMethod(writer, "again", primary);
        emitMethod(writer, "other", another);
        emitMethod(writer, "broken", broken);
        emitMethod(writer, "brokenAgain", broken);
        emitMethod(writer, "empty", nullValue);
        writer.visitEnd();
        return writer.toByteArray();
    }

    private static final class LocalLoader extends ClassLoader {
        LocalLoader(ClassLoader parent) {
            super(parent);
        }

        Class<?> define(byte[] bytes) {
            return defineClass("CondyTarget", bytes, 0, bytes.length);
        }
    }

    private static Object call(Class<?> target, String name)
            throws Exception {
        return target.getMethod(name).invoke(null);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Output directory path required");
        }
        byte[] bytes = generate();
        Files.write(Path.of(args[0]).resolve("CondyTarget.class"), bytes);
        Class<?> target = new LocalLoader(
                CondyAsmLab.class.getClassLoader()).define(bytes);

        System.out.println("Bootstrap calls before first ldc: " +
                BOOTSTRAP_CALLS.get());
        System.out.println("First value: " + call(target, "first"));
        System.out.println("Bootstrap calls after first: " +
                BOOTSTRAP_CALLS.get());
        System.out.println("Same condy again: " + call(target, "again"));
        System.out.println("Bootstrap calls after same condy: " +
                BOOTSTRAP_CALLS.get());
        System.out.println("Different condy: " + call(target, "other"));
        System.out.println("Bootstrap calls after other: " +
                BOOTSTRAP_CALLS.get());
        System.out.println("Null condy is null: " +
                (call(target, "empty") == null));

        for (String name : new String[] {"broken", "brokenAgain"}) {
            try {
                call(target, name);
                System.out.println("Unexpected success");
            } catch (InvocationTargetException exception) {
                System.out.println(name + " failed: " +
                        exception.getCause().getClass().getSimpleName());
            }
        }
        System.out.println("Bootstrap calls at end: " +
                BOOTSTRAP_CALLS.get());
    }
}
```

### 10.1. Compile and Run on Linux or macOS

```sh
curl -fL -o asm-9.11.1.jar https://repo.maven.apache.org/maven2/org/ow2/asm/asm/9.11.1/asm-9.11.1.jar
javac --release 11 -encoding UTF-8 -cp asm-9.11.1.jar CondyAsmLab.java
java -cp ".:asm-9.11.1.jar" CondyAsmLab .
```

The `.` path is the directory where `CondyTarget.class` is written. On Linux/macOS, the classpath separator is `:`.

### 10.2. Compile and Run with PowerShell on Windows

```powershell
Invoke-WebRequest -UseBasicParsing -Uri "https://repo.maven.apache.org/maven2/org/ow2/asm/asm/9.11.1/asm-9.11.1.jar" -OutFile "asm-9.11.1.jar"

javac --release 11 -encoding UTF-8 -cp ".\asm-9.11.1.jar" CondyAsmLab.java
java -cp ".;.\asm-9.11.1.jar" CondyAsmLab .
```

Windows uses `;` as the classpath separator. In production, use a dependency manager instead of downloading JARs manually.

### 10.3. Exact Stdout

```text
Bootstrap calls before first ldc: 0
First value: item-7@CondyTarget
Bootstrap calls after first: 1
Same condy again: item-7@CondyTarget
Bootstrap calls after same condy: 1
Different condy: other-9@CondyTarget
Bootstrap calls after other: 2
Null condy is null: true
broken failed: BootstrapMethodError
brokenAgain failed: BootstrapMethodError
Bootstrap calls at end: 3
```

**Verified:** `javac --release 11` with ASM 9.11.1 compiles cleanly; the JDK runs the program and prints those exact lines. `javap -v` also confirms the generated class has major version 55, `Dynamic`, `BootstrapMethods`, and `ldc`.

### 10.4. Why Do These Results Matter?

**Count = 0 before `ldc`.** Creating `ConstantDynamic` in the generator and defining `CondyTarget.class` only builds metadata; the bootstrap has not necessarily run.

**`first` makes count = 1.** The JVM resolves `ENTRY`, passing `name="ENTRY"`, `type=String.class`, and static args `"item-"` and `7`. `caller.lookupClass()` shows the generated class is `CondyTarget`, so the result is `item-7@CondyTarget`.

**`again` keeps count = 1.** Both methods emit `ldc` referencing the same dynamic constant entry and reuse the resolution result. It is not "one bootstrap per method".

**`other` makes count = 2.** `OTHER` is a different entry; its bootstrap runs independently for the first time and returns `other-9@CondyTarget`.

**`empty` returns `null`.** `ConstantBootstraps.nullConstant` handles the valid reference constant without incrementing our custom bootstrap's counter.

**`broken` makes count = 3.** The bootstrap throws `IllegalArgumentException`, which the JVM wraps into `BootstrapMethodError`. `Method.invoke` wraps the error in `InvocationTargetException`, so the sample code reads `exception.getCause()`.

**`brokenAgain` does not increment count.** Resolution failure for the same entry is remembered; calling it again does not recompute.

**Test limitation:** execution is sequential, giving deterministic counter results as shown. When multiple threads race on initial resolution, the bootstrap can be invoked concurrently; therefore never design side effects around the demo's counter numbers.

### 10.5. Meaning of ASM APIs in the Code

- `ClassWriter` emits the class file; `writer.visit(Opcodes.V11, ...)` sets Java 11 version.
- `Handle` with `H_INVOKESTATIC` describes a reference to a `public static` bootstrap, matching owner/name/descriptor.
- `new ConstantDynamic(...)` builds a metadata object for the constant-pool dynamic entry, **not yet producing the final result**.
- `visitLdcInsn(value)` tells ASM to emit bytecode loading that constant.
- `visitMaxs(1,0)` fits **an ultra-short method that only pushes one reference and returns**; do not copy these numbers blindly to complex methods.
- `LocalLoader.define` defines the class in its own class loader; the runtime pool and resolution belong to the defined class.
- Because the example never instantiates `CondyTarget`, the generated class needs no public constructor; when generating normal application classes, define constructors/methods according to their contracts.

## 11. Using `javap -v` to Inspect the Constant Pool

After running `CondyAsmLab`, `CondyTarget.class` can be inspected:

```sh
javap -v -p CondyTarget
```

If the file is in another directory, add `-classpath` pointing to the directory containing the class file.

Signs to look for:

```text
major version: 55
...
Dynamic #...:ENTRY:Ljava/lang/String;
Dynamic #...:OTHER:Ljava/lang/String;
Dynamic #...:BROKEN:Ljava/lang/String;
Dynamic #...:EMPTY:Ljava/lang/String;
...
BootstrapMethods:
    ... REF_invokeStatic CondyAsmLab.bootstrap
        arguments: "item-", 7
    ... REF_invokeStatic java.lang.invoke.ConstantBootstraps.nullConstant
...
public static java.lang.String first();
    ldc #...  // Dynamic ENTRY:Ljava/lang/String;
    areturn
```

This is an **illustrative excerpt**, not verbatim output with fixed indices. `javap` normally displays many other details; index numbers and formatting vary by JDK.

Inspecting `javap` alone only proves the class file **contains condy metadata**. It does not prove the bootstrap was invoked — you must **run the method using `ldc`** to observe resolution. Verify both bytecode structure and runtime behavior.

## 12. Reading/Transforming Condy with a Bytecode Visitor

When writing a bytecode analysis library, `MethodVisitor.visitLdcInsn` can receive `ConstantDynamic`, not just `String`, `Integer`, `Long`, `Type`, etc.

Partial example of a class extending `MethodVisitor`:

```java
@Override
public void visitLdcInsn(Object value) {
    if (value instanceof ConstantDynamic) {
        ConstantDynamic dynamic = (ConstantDynamic) value;
        String name = dynamic.getName();
        String descriptor = dynamic.getDescriptor();
        Handle bootstrap = dynamic.getBootstrapMethod();
        int count = dynamic.getBootstrapMethodArgumentCount();
        // Inspect metadata; do not invoke bootstrap during mere analysis.
    }
    super.visitLdcInsn(value);
}
```

This is **only a method snippet** requiring the rest of the visitor class and ASM imports, not copy-pasteable as a standalone Java file. When transforming:

1. Do not replace `ConstantDynamic` with a literal placeholder.
2. Preserve bootstrap handles and args when not altering semantics.
3. If renaming classes/methods/types, update owners/descriptors/static args consistently.
4. Check nested dynamic constants and prevent cycles.
5. Re-emit the class file with the right version.
6. Verify the result with the JVM bytecode verifier and runtime tests.

**Do not invoke bootstraps during bytecode scanning.** A bootstrap is executable code; a metadata-only analyzer must never trigger side effects or load untrusted classes just to "find out the final value".

## 13. `static final`, `<clinit>`, `invokedynamic`, and Condy

| Mechanism | How Is the Value Created? | Meaning |
| --- | --- | --- |
| Literal `ldc "hello"` | Ordinary string literal / constant pool | Known data |
| `static final int X = 7` | Compile-time constant, may be inlined | Java source constant |
| `static final Foo F = new Foo()` | Code inside `<clinit>` | Field initialized during class initialization |
| **`CONSTANT_Dynamic`** | Bootstrap at runtime resolution | Late-bound constant, then cached |
| `invokedynamic` | Bootstrap links a `CallSite` | Dynamic invocation behavior |
| Ordinary method | Executes every time called | Values that vary over time |

**Do not assume every `static final` becomes condy.** `javac --release 11` does not automatically convert every Java constant expression into a dynamic constant. Emitting condy is the responsibility of a compiler or bytecode generator.

Condy is typically useful when a value is a runtime-linked constant; an ordinary CRUD application does not need it to replace `static final` or factory methods.

## 14. Cases Where You Should NOT Use Condy

- **Continuously changing feature flags / remote config:** resolution caching prevents automatic refreshing.
- **Secret keys / credentials requiring rotation:** a cached reference lacks a proper security rotation lifecycle.
- **Any operation with side effects:** bootstraps do not guarantee concurrency-wide exactly-once invocation.
- **Payments / order creation:** do not perform business transactions during linkage.
- **Code required to run on JVMs older than 11:** class version 55 is unsupported.
- **Values varying per request/user/session:** use runtime computation, not a class-constant cache.
- **Uncontrolled shared mutable objects:** caching the reference does not make the object immutable.
- **Untrusted third-party bytecode:** analyze metadata without loading or executing.
- **Cases where a simple literal suffices:** condy is not a mandatory optimization.

## 15. Error Handling, Access Control, and Compatibility

### `BootstrapMethodError` and Other Failures

Condy resolution can fail due to:

- Unresolvable bootstrap method handle.
- Bootstrap having incompatible signature or arguments.
- Bootstrap throwing an exception at runtime.
- Return value not convertible to the field descriptor type.
- Static argument class failing to load or forming a cycle.
- Incorrect class loader or module visibility.
- Corrupted bytecode version, stack, or descriptor.

Some failures surface as `BootstrapMethodError`, yet **not every linkage failure is necessarily wrapped into this type**. You may see `NoClassDefFoundError`, `IllegalAccessError`, `VerifyError`, `UnsupportedClassVersionError`, or `StackOverflowError` depending on the cause.

**Do not retry the same constant-pool entry expecting the bootstrap to re-run after failure.** The runtime has already recorded the resolution error for that reference. Fix the generated class/metadata/bootstrap and retest using an appropriate class definition/loader.

### Class Loaders and Modules

The bootstrap is invoked with a `Lookup` tied to the class holding the symbolic reference. A generated class in a plugin loader might not see the bootstrap owner if dependencies reside in another loader. Check:

- Are the bootstrap owner and method accessible from the generated class's context?
- Are package/internal class names in `Handle` accurate?
- Does the method descriptor match `Lookup`, `String`, `Class`, and args?
- Are module reads/exports and class-loader delegation aligned?
- Is a private/package-private bootstrap accidentally referenced from another runtime package?

Do not use `--add-opens` or JDK internal reflective bypasses as a default fix for broken class-loader setups.

### Concurrency and Immutability

When a bootstrap has side effects, multiple threads can execute the same bootstrap before the JVM commits a resolution value. Prefer pure functions / deterministic results, or apply explicit synchronization and idempotent initialization when needed.

If a bootstrap returns an `ArrayList`, the object can still be modified: only **the reference** is the cached constant result, not the object's internal state becoming immutable. Usually return immutable objects or read-only APIs.

### Cycles in Static Dynamic Arguments

If A uses B as a static argument and B uses A, the resolution cycle is invalid and can cause `StackOverflowError`. Compilers can detect cycles in the IR prior to emitting bytecode; do not leave the JVM as the sole line of defense against invalid compiler input.

## 16. QA Matrix for Compiler/ASM and Production Testing

| Test | Expected Outcome |
| --- | --- |
| Java 11 target | Generated class has `major version: 55` |
| Using `ConstantDynamic` | Constant pool has `Dynamic` entry tag 17 |
| Bootstrap handle/args | `BootstrapMethods` has correct owner, descriptor, and static args |
| Method containing `ldc` not yet called | Bootstrap not yet invoked in demo |
| Two methods sharing an entry | Subsequent use receives the resolved result |
| Two distinct entries | Independent resolutions |
| Standard `nullConstant` bootstrap | Reference constant can be `null` |
| Bootstrap throws `IllegalArgumentException` | JVM throws `BootstrapMethodError` per contract |
| Reusing failed reference | Does not recompute bootstrap as retry |
| Bootstrap returns wrong type | Resolution rejected |
| `long` or `double` condy | Uses `ldc2_w`, matching stack type |
| Nested condy static args | Dependencies resolve cleanly with no cycle |
| Two separate class loaders | Independent runtime identities and caches |
| Concurrent first use | Does not rely on invocation counter strictly equaling 1 |
| Bytecode visitor encounters `ConstantDynamic` | Preserves metadata and remaps accurately |
| JVM 8 running class version 55 | Unsupported |
| Bootstrap invisible across module/loader | Error reported, access checks not bypassed |
| Untrusted class-file input | Parses metadata only, does not execute bootstrap |

For thorough QA, combine:
- **Compiler IR unit tests**: type checking, valid descriptors, and dependency graph.
- **Bytecode inspection**: `javap -v` or ASM `ClassReader`.
- **Runtime linkage tests**: define/load classes and invoke methods.
- **Negative tests**: wrong types, invalid bootstrap handles, cycles, class-loader conflicts.
- **Concurrency tests**: thread-safe bootstraps and consistent cached results.
- **Build validation**: bytecode verifier, artifact packaging, target JVMs.

## 17. Common Misconceptions

1. **"Condy varies on every read."** False: it is dynamic at resolution, and the resolved value is cached.
2. **"Both condy and invokedynamic return a CallSite."** False: only `invokedynamic` uses `CallSite`.
3. **"A condy bootstrap receives MethodType."** False: the third parameter is typically `Class<?>`; `MethodType` is for call sites.
4. **"Same name ENTRY means same constant cache."** False: cached per runtime constant-pool reference.
5. **"A bootstrap is always called strictly once."** False under thread races.
6. **"Retrying a failed resolution will recover."** False: a failed symbolic reference keeps failing.
7. **"Condy automatically keeps objects immutable."** False: a cached reference can point to a mutable object.
8. **"Any Java object can be placed in static args."** False: only valid constant-pool forms.
9. **"Java 11 has `java.lang.constant.DynamicConstantDesc`."** False: that API arrived in Java 12.
10. **"Source `static final` automatically emits condy."** False: a compiler or bytecode library must emit the entry.
11. **"Java 8 can run condy classes if built with a newer ASM."** False: the JVM itself must understand the class-file version and tag.
12. **"Libraries can rely on JDK internal ASM."** Not recommended: internal APIs have no stability guarantee.
13. **"`visitLdcInsn` only receives primitives/strings."** False: it also receives `ConstantDynamic`.
14. **"`javap` proves the bootstrap has run."** False: it only inspects metadata.
15. **"Payment operations can be placed in a bootstrap."** False: side effects are not guaranteed exactly-once.
16. **"Use condy to refresh environment variables."** False: resolution caching does not auto-update.
17. **"No need to check descriptors/frames because ASM creates them automatically."** False: the generator must enforce type/verifier constraints.
18. **"Condy can bypass private/module access."** False: the JVM still enforces access checks.
19. **"A nested condy cycle is just a warning."** False: it causes severe resolution failure.
20. **"Any bootstrap can return null for any type."** False: `null` is valid only for reference types.

## 18. Practice Exercises

**Exercise 1 — Reading bytecode:** Run `CondyAsmLab.java` and inspect `javap -v -p CondyTarget`. Point out `tag=17`, `BootstrapMethods`, `ldc`, and the type descriptor of `ENTRY`.

**Exercise 2 — Per-entry caching:** Explain why `first` and `again` do not increment the counter again, whereas `other` does. Change a static arg of `another` and observe the result.

**Exercise 3 — Bootstrap errors:** Call `broken` twice and read the count. Why should you not retry a symbolic reference that already failed resolution? Note that `InvocationTargetException` is merely a reflection wrapper.

**Exercise 4 — Result types:** Change the descriptor from `Ljava/lang/String;` to `Ljava/lang/Integer;` while keeping the bootstrap returning a `String`. Predict `BootstrapMethodError` and how to verify it in a negative test.

**Exercise 5 — Standard bootstraps:** Use `ConstantBootstraps.enumConstant` for an enum you define yourself, with the enum type's descriptor. Compare with `nullConstant` in the example.

**Exercise 6 — Same source, two loaders:** Use two separate `ClassLoader`s to define two classes with the same binary name and bytes. Explain whether runtime identity and resolution caches are independent.

**Exercise 7 — Concurrency:** Have two threads invoke the method containing `ldc` nearly simultaneously. Assert callers receive the value settled by the JVM; do **not** assert the bootstrap invocation count strictly equals 1.

**Exercise 8 — Transformer:** Write an ASM `MethodVisitor` that detects `ConstantDynamic` in `visitLdcInsn`, prints its name/descriptor/bootstrap args **without invoking the bootstrap**, and re-emits bytecode preserving semantics.

**Exercise 9 — Compiler IR:** Choose literal / condy / runtime expression representations for: fixed string, linked `VarHandle`, enum instance, feature flag, rotating secret, and order creation. Explain each choice.

### Completion Checklist

- [ ] Understand **JEP 309** and `CONSTANT_Dynamic` since Java 11.
- [ ] Remember tag **17**, class-file version **55**, `BootstrapMethods`, and field descriptors.
- [ ] Distinguish condy from `invokedynamic` and `static final`.
- [ ] Know bootstraps take `Lookup, String, Class` and optional static args.
- [ ] Know Java 11 `ConstantBootstraps` versus `java.lang.constant` introduced later.
- [ ] Run `CondyAsmLab.java` with ASM 9.11.1 and `--release 11`.
- [ ] Verify `javap -v`, stdout, and failure handling.
- [ ] Understand resolution caching, failure caching, and bootstrap races.
- [ ] Design compilers/bytecode transformers so condy metadata is not lost.
- [ ] Avoid using condy for business side effects, realtime config, or rotating secrets.

## 19. Official References Still Applicable

1. [JEP 309 — Dynamic Class-File Constants](https://openjdk.org/jeps/309): goals and Java 11 feature.
2. [JVMS Java 11 — `4.4.10](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.4.10): `CONSTANT_Dynamic_info` and `CONSTANT_InvokeDynamic_info`.
3. [JVMS Java 11 — `4.7.23](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-4.html#jvms-4.7.23): `BootstrapMethods` attribute.
4. [JVMS Java 11 — `5.4.3.6](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-5.html#jvms-5.4.3.6): resolution, static args, result validation, errors, and concurrency.
5. [JVMS Java 11 — `ldc`](https://docs.oracle.com/javase/specs/jvms/se11/html/jvms-6.html#jvms-6.5.ldc): runtime constant loading instructions.
6. [Java SE 11 — ConstantBootstraps](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/ConstantBootstraps.html): standard bootstraps available since Java 11.
7. [Java SE 11 — java.lang.invoke](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/package-summary.html): constant/call-site resolution.
8. [OW2 ASM](https://asm.ow2.io/) and [ASM ConstantDynamic API](https://asm.ow2.io/javadoc/org/objectweb/asm/ConstantDynamic.html): emitting/reading dynamic constants.
9. [OW2 ASM release notes](https://asm.ow2.io/versions.html) and [Maven Central ASM](https://central.sonatype.com/artifact/org.ow2.asm/asm): confirming version 9.11.1.
10. [JEP 334 — JVM Constants API](https://openjdk.org/jeps/334): `java.lang.constant` from Java 12.
11. [JEP 484 — Class-File API](https://openjdk.org/jeps/484): standard class-file tools since JDK 24, not Java 11.

**Summary:** `CONSTANT_Dynamic` allows compilers and bytecode libraries to express a constant that the JVM resolves via a bootstrap when needed. Use ASM or a maintained bytecode API, target version 55+, keep name/descriptor/bootstrap/static args consistent, and verify with both `javap` and runtime tests. Resolution caching is valuable for late-bound constants, yet **does not** turn condy into continually mutating state or guarantee exactly-once side effects.
